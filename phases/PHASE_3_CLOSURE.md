# Phase 3 -- Initial Assessment Engine Closure

**Project:** Growwise  
**Status:** Implemented, audited, fixed, and verified.  
**Alembic Head Revision:** `35cdce4fb5f6`

---

## 1. Phase Goal

Build a deterministic, multi-track initial assessment engine that evaluates a learner's baseline knowledge across **common engineering fundamentals** and **technology-path-specific skills**, persists historical question snapshots and answers in PostgreSQL, and produces an actionable initial skill gap report without LLM-generated questions or scoring.

---

## 2. Database Models, Relationships, and Migrations

### 2.1 Career Hierarchy & Question Bank (`backend/app/models/catalog.py`)

```text
CareerField (1) ──< (N) TechnologyPath
CareerField (1) ──< (N) CareerFieldSkill (N) >── (1) Skill
TechnologyPath (1) ──< (N) TechnologyPathSkill (N) >── (1) Skill
Skill (1) ──< (N) Topic
Skill (1) ──< (N) Question (N) >── (1) Topic
```

- **`career_fields`**: `id`, `slug` (unique, indexed), `name` (unique), `description`, `is_active`.
- **`technology_paths`**: `id`, `career_field_id` (FK -> `career_fields.id`), `slug`, `name`, `description`, `is_active`; unique `(career_field_id, slug)`.
- **`skills`**: canonical skill catalog (`id`, `slug` unique, `name` unique, `description`, `is_active`). Shared skills such as `Python` are defined once and linked to multiple technology paths (`Python + FastAPI` and `Python + Django`) without duplication.
- **`career_field_skills`**: links common/core skills to a `CareerField` (`career_field_id`, `skill_id`, `is_core`, `display_order`); unique `(career_field_id, skill_id)`.
- **`technology_path_skills`**: links stack-specific skills to a `TechnologyPath` (`technology_path_id`, `skill_id`, `display_order`); unique `(technology_path_id, skill_id)`.
- **`topics`**: `id`, `skill_id` (FK -> `skills.id`), `slug`, `name`, `description`, `display_order`; unique `(skill_id, slug)`.
- **`questions`**: `id`, `skill_id`, `topic_id`, `question_type` (`mcq` | `objective`), `difficulty` (`beginner` | `intermediate` | `advanced`), `prompt`, `options` (`JSON`), `correct_answer`, `accepted_answers` (`JSON`), `explanation`, `is_active`, `created_at`.

### 2.2 Student Profile Integration (`backend/app/models/student_profile.py`)

- Added nullable `career_field_id` (FK -> `career_fields.id`) and `technology_path_id` (FK -> `technology_paths.id`) to `student_profiles`.
- Preserved `career_goal` as a descriptive free-text field and `experience_level` (`Beginner` / `Intermediate` / `Advanced`).

### 2.3 Assessment Persistence (`backend/app/models/assessment.py`)

- **`assessments`**: `id`, `user_id` (FK -> `users.id`), `career_field_id`, `technology_path_id`, `experience_level`, `attempt_number`, `status` (`in_progress` | `submitted` | `abandoned`), `total_questions`, `correct_count`, `score_percentage`, `started_at`, `submitted_at`.
  - Enforces `uq_assessments_active_track` partial unique index on `(user_id, career_field_id, technology_path_id) WHERE status = 'in_progress'` (PostgreSQL and SQLite).
- **`assessment_questions`**: `id`, `assessment_id`, `question_id` (FK -> `questions.id`, `ondelete="RESTRICT"`), `skill_id`, `topic_id`, `skill_scope` (`common` | `path_specific`), `order_index`, `question_type`, `difficulty`, plus immutable historical snapshots (`prompt_snapshot`, `options_snapshot`, `correct_answer_snapshot`, `accepted_answers_snapshot`, `explanation_snapshot`). Unique `(assessment_id, question_id)` and `(assessment_id, order_index)`.
- **`student_answers`**: `id`, `assessment_id`, `assessment_question_id`, `submitted_answer`, `is_correct`, `answered_at`; unique `(assessment_id, assessment_question_id)`.
- **`skill_assessment_results`**: `id`, `assessment_id`, `skill_id`, `skill_scope`, `total_questions`, `correct_count`, `score_percentage`, `proficiency_band`, `is_gap`; unique `(assessment_id, skill_id)`.

### 2.4 Alembic Migration Chain

1. `273cbceeec97` — `create users table`
2. `96215bc6971e` — `add student profiles and authentication fields`
3. `34a2b7dedd53` — `add career catalog and assessment engine tables`
4. `35cdce4fb5f6` *(head)* — `add partial unique index for active in_progress assessments`

### 2.5 Seeded Catalog (`backend/app/db/seed_assessment_catalog.py`)

Idempotent seed populates:
- `1` Career Field (`Backend Engineering`)
- `4` Technology Paths (`Python + FastAPI`, `Python + Django`, `JavaScript + Node.js + Express`, `Java + Spring Boot`)
- `19` Skills (`6` common + stack-specific, with `Python` shared across FastAPI & Django)
- `38` Topics
- `57` curated questions (`3+` per skill spanning `beginner`, `intermediate`, and `advanced`)

---

## 3. Assessment Selection & Difficulty Distribution

Implemented in `backend/app/services/assessment_service.py`:

- **Experience Level Resolution:** Uses `experience_level` from `POST /assessments` if provided; otherwise inherits from `StudentProfile.experience_level`, falling back to `"beginner"` if unset or unrecognized.
- **Interleaved Skill Ordering (`_interleave_skills`):** Alternates `common_skills` and `path_specific_skills` (`[common[0], path[0], common[1], path[1], ...]`) so even a minimum `6`-question assessment covers both common fundamentals and stack-specific skills without repeating any skill before all eligible skills are covered.
- **Difficulty Distribution (`_compute_difficulty_quotas`, `_build_spread_difficulty_schedule`):**
  - `beginner`: 60% beginner / 30% intermediate / 10% advanced
  - `intermediate`: 30% beginner / 50% intermediate / 20% advanced
  - `advanced`: 10% beginner / 40% intermediate / 50% advanced
  - Uses largest-remainder integer rounding and spreads target difficulties evenly across all question slots so easy questions are not exhausted on common skills before reaching path-specific skills.
  - When a skill lacks the scheduled difficulty, selection falls back explicitly along `DIFFICULTY_ORDER_BY_LEVEL` (preferring open quotas first) and logs the fallback.
- **Question Count Bounds:** `AssessmentCreateRequest.question_count` enforces `6 <= question_count <= 30` (default `12`) and clamps gracefully when a track has fewer active questions available.

---

## 4. Proficiency Classification & Scoring

- **Deterministic Evaluation (`_is_answer_correct`):**
  - `mcq`: trimmed, case-insensitive match against `correct_answer_snapshot`.
  - `objective`: trimmed, case-insensitive match against `correct_answer_snapshot` or any alias in `accepted_answers_snapshot`.
  - `null` / blank answers evaluate as `is_correct = False`.
- **Score Calculation:** Overall and per-skill `score_percentage = round((correct_count / total_questions) * 100.0, 2)`.
- **Mutually Exclusive Proficiency Bands (`_classify_proficiency`):**
  - `0% – 49.99%`: `needs_improvement` (`is_gap = True`) → `gap_skills`
  - `50% – 69.99%`: `developing` (`is_gap = True`) → `developing_skills`
  - `70% – 84.99%`: `moderate` (`is_gap = False`) → `moderate_skills`
  - `85% – 100%`: `strong` (`is_gap = False`) → `strong_skills`
- **Gap Report & Recommendations (`get_assessment_results_data`):**
  - Reports `overall_proficiency_band`, `common_skills_score`, `path_specific_skills_score`, the 4 mutually exclusive skill buckets, `untested_skills`, and non-contradictory `recommended_next_steps`.

---

## 5. API Endpoints

All Phase 3 endpoints require `Authorization: Bearer <token>` (`get_current_user`).

| Method & Path | Description | Status Codes |
|---|---|---|
| `GET /career-fields` | List active career fields | `200`, `401` |
| `GET /career-fields/{field_id}/technology-paths` | List active technology paths for a field | `200`, `401`, `404` |
| `GET /technology-paths/{path_id}/skills` | List common + path-specific skills and topics | `200`, `401`, `404` |
| `POST /profiles/me`, `PUT /profiles/me` | Extended to optionally validate/store `career_field_id` & `technology_path_id` | `200`/`201`, `401`, `422` |
| `POST /assessments` | Start an assessment (`force_new=true` abandons prior `in_progress` attempt) | `201`, `400`, `401`, `409`, `422` |
| `GET /assessments` | List authenticated student's assessment history | `200`, `401` |
| `GET /assessments/{assessment_id}` | Fetch assessment & student-facing questions (no answer keys) | `200`, `401`, `404` |
| `POST /assessments/{assessment_id}/submit` | Submit answers (`answers` non-empty) & return results | `200`, `401`, `404`, `409`, `422` |
| `GET /assessments/{assessment_id}/results` | Fetch submitted score, skill results, gap report & question reviews | `200`, `401`, `404`, `409` |

---

## 6. Security & Concurrency Handling

- **Ownership Isolation:** `user_id` is always derived from the verified JWT (`get_current_user`); queries filter by `Assessment.user_id == current_user.id` and return `404` for unauthorized IDs.
- **Answer Protection:** `AssessmentQuestionPublicResponse` excludes `correct_answer_snapshot`, `accepted_answers_snapshot`, `explanation_snapshot`, and bank `question_id` while `in_progress`. Results endpoints return `409` until `status == "submitted"`.
- **Submission Integrity:** Empty `answers: []`, duplicate `assessment_question_id` entries, and foreign question IDs are rejected with `422`. Re-submission or submitting an `abandoned` assessment returns `409`.
- **PostgreSQL Concurrency Control:**
  - `create_assessment_for_user` locks the `User` row and any active `in_progress` rows with `.with_for_update()`, backed by partial unique index `uq_assessments_active_track` and `IntegrityError` -> `409` handling.
  - `submit_assessment_answers` locks the `Assessment` row with `.with_for_update()` before grading and converts any `IntegrityError` into `409 Conflict`.

---

## 7. Verification Results & Known Limitations

- **Backend Test Suite (`pytest -v`):** `34 passed, 0 failed` (`test_auth.py`: 11, `test_profiles.py`: 8, `test_catalog.py`: 3, `test_assessments.py`: 11 on isolated in-memory SQLite; `test_pg_concurrency.py`: 1 on live PostgreSQL, verified repeatable across back-to-back runs).
- **Frontend Checks:**
  - `vitest run`: `7 passed, 0 failed` (`authAndProfile.test.jsx`: 5, `assessmentFlow.test.jsx`: 2).
  - `eslint .`: `0` errors, `0` warnings.
  - `vite build`: succeeded cleanly.
- **Known Limitations:**
  - `test_assessments.py` and `test_catalog.py` run API tests against in-memory SQLite; PostgreSQL row locking (`FOR UPDATE`) is verified at the service layer in `test_pg_concurrency.py`.
  - Frontend tests mock the Axios adapter rather than calling a live server.
  - Open-ended written explanation questions and rubric/LLM evaluation are deferred to later phases.
  - Because selection covers every eligible skill once before repeating, single-question skills can only score `0%` or `100%` unless `question_count` exceeds the track's skill count with sufficient banked questions.
