# Database schema

PostgreSQL, managed only by Alembic migrations in `backend/alembic/versions`. `?` marks a column that can be empty. Every table has an `id`.

## Relationships

```text
users 1--1 student_profiles
users 1--* login_sessions
users 1--* opportunities 1--* opportunity_requirements 1--* requirement_skills *--1 skills
opportunities 1--* suggestion_runs 1--* requirement_suggestions *--0..1 opportunity_requirements
opportunities 1--* agent_runs 1--* agent_steps
users 1--* assessments 1--* assessment_questions 1--1 student_answers
users 1--* learning_evidence 1--* learning_evidence_questions *--1 questions
users 1--* student_skill_states *--1 skills
skills 1--* topics 1--* questions
skills 1--* skill_aliases
career_fields 1--* technology_paths
```

## Accounts

| Table | Columns | Notes |
|---|---|---|
| `users` | name, email, password_hash?, is_active, created_at | Email is unique. Argon2 hash |
| `student_profiles` | user_id, college?, degree?, branch?, graduation_year?, career_goal?, experience_level?, career_field_id?, technology_path_id?, daily_study_minutes? | One per user |
| `login_sessions` | user_id, created_at, expires_at | One signed-in browser. The random `id` is inside the cookie. Deleted at logout, and with the user |

## Catalog

Filled by `python -m app.db.seed_assessment_catalog`, which is safe to run again. Private questions come from `python -m app.db.import_questions`.

| Table | Columns | Notes |
|---|---|---|
| `career_fields` | slug, name, description?, is_active | |
| `technology_paths` | career_field_id, slug, name, description?, is_active | |
| `skills` | slug, name, description?, is_active | A skill need not belong to a track |
| `skill_aliases` | skill_id, alias | Lower case. Unique across **all** skills, so a name never means two skills |
| `career_field_skills` | career_field_id, skill_id, is_core, display_order | Skills every path in the field shares |
| `technology_path_skills` | technology_path_id, skill_id, display_order | |
| `topics` | skill_id, slug, name, description?, display_order | |
| `questions` | skill_id, topic_id, question_type, difficulty, prompt, options?, correct_answer, accepted_answers?, explanation?, is_active, created_at | `mcq` or `objective`. Retired questions have `is_active` false and stay, because old results refer to them |

## Opportunities

| Table | Columns | Notes |
|---|---|---|
| `opportunities` | user_id, title, company_name, job_description, application_deadline?, job_url?, application_status, created_at, updated_at | The job description keeps its original text. `application_status`: interested, preparing, applied, online_assessment, interview, selected, rejected, withdrawn |
| `opportunity_requirements` | opportunity_id, kind, importance, text, skill_match, created_at, updated_at | Deleted with the job. `kind`: skill, responsibility, qualification. `importance`: required, preferred. `skill_match`: all, any |
| `requirement_skills` | requirement_id, skill_id, origin | Deleted with the requirement. `origin`: alias (matched from the text) or student. No rows means "not covered" |
| `agent_runs` | opportunity_id, status, created_at, finished_at? | One run of the four agents. `status`: running, completed, partial, failed. Deleted with the job |
| `agent_steps` | run_id, agent, action, status, error?, model?, input_json?, output_json?, started_at?, finished_at? | One piece of work by one agent. Holds practice and advice, **never evidence** |
| `study_plan_task_completions` | user_id, opportunity_id, task_key, completed_at | Persists student completion state for study-plan tasks; never affects verified skill proficiency or evidence |
| `suggestion_runs` | opportunity_id, status, method, version, source_text, unchecked_lines?, created_at, finished_at? | One search for requirements. `source_text` is a copy, so editing the job cannot move the quotes. `status`: running, completed, failed. `method`: rules, rules_and_ai. Deleted with the job |
| `requirement_suggestions` | run_id, source_start, source_end, kind, importance, found_by, decision, decided_at?, requirement_id? | **Not a requirement.** The quote is `source_text[source_start:source_end]`. `found_by`: rule, ai. `decision`: pending, added, dismissed. `requirement_id` is what the student added |

Status, coverage and readiness are **not stored**. They are worked out when read.

## Assessments

| Table | Columns | Notes |
|---|---|---|
| `assessments` | user_id, career_field_id?, technology_path_id?, opportunity_id?, focus_label?, experience_level, attempt_number, status, total_questions, correct_count, score_percentage?, started_at, submitted_at? | Either a track (field and path set) or a job (`focus_label` set). Deleting the job empties `opportunity_id` |
| `assessment_questions` | assessment_id, question_id, skill_id, topic_id, skill_scope, order_index, question_type, difficulty, prompt_snapshot, options_snapshot?, correct_answer_snapshot, accepted_answers_snapshot?, explanation_snapshot?, draft_answer? | A copy of each question, with its options shuffled for this assessment. `draft_answer` is what the student has chosen so far. It is never graded, and is emptied on submission |
| `student_answers` | assessment_id, assessment_question_id, submitted_answer?, is_correct, answered_at | |
| `skill_assessment_results` | assessment_id, skill_id, skill_scope, total_questions, correct_count, score_percentage, proficiency_band, is_gap | The score of one attempt, not the student's proficiency |

`status` is `in_progress`, `submitted` or `abandoned`. `skill_scope` is `common`, `path_specific` or `opportunity`.

## Evidence and skill profile

| Table | Columns | Notes |
|---|---|---|
| `learning_evidence` | user_id, skill_id, topic_id?, source_type, source_id?, affects_proficiency, evidence_weight, questions_total, questions_correct, score_percentage?, metadata_json?, recorded_at | What happened. Never overwritten by later results |
| `learning_evidence_questions` | evidence_id, user_id, question_id, difficulty, is_correct?, counts_as_evidence | One row per question answered |
| `student_skill_states` | user_id, skill_id, proficiency_score?, proficiency_band, confidence_score, confidence_level, evidence_count, graded_questions_count, correct_questions_count, evidence_units?, last_assessed_at?, last_activity_at?, updated_at | One row per student and skill, for all jobs |
| `skill_progress_history` | user_id, skill_id, source_type, source_id?, previous_score?, new_score, previous_band, new_band, confidence_after, summary_reason, recorded_at | |

## AI

| Table | Columns | Notes |
|---|---|---|
| `llm_calls` | task, prompt_version?, provider, model?, outcome, is_repair, is_fallback, duration_ms, prompt_tokens?, output_tokens?, created_at | One row per request to a model. Holds no prompt, answer or student |

## Indexes that enforce rules

| Index | Rule |
|---|---|
| `uq_assessments_active_track` | One unfinished assessment per student and track |
| `uq_assessments_active_opportunity` | One unfinished assessment per job |
| `uq_evidence_question_counted_once` | A question counts as evidence once per student |
| `uq_learning_evidence_with_topic`, `uq_learning_evidence_without_topic` | One ledger entry per source, skill and topic |
| `uq_skill_progress_source` | One history entry per source and skill |

## Migrations

| Revision | Adds |
|---|---|
| `273cbceeec97` | Users |
| `96215bc6971e` | Profiles and password hashes |
| `34a2b7dedd53` | Catalog and assessments |
| `35cdce4fb5f6` | One unfinished assessment per track |
| `67297d494508` | Evidence ledger, skill states, history |
| `b7c41e9d2a58` | Evidence per question |
| `18985d5e862a` | Opportunities |
| `ca0e7dd913cc` | Requirements, skill links, aliases |
| `fb334a4b3b36` | Assessments for a job. Makes the track optional |
| `54ee0b25b817` | Log of language model calls |
| `be75d322dc9f` | Suggested requirements |
| `c4f1a7e2b9d0` | Answers saved before submission |
| `d8b3e6f1a2c4` | Application status and daily study time. Existing jobs become "interested" |
| `e5a9c2d7f3b1` | Login sessions. Everyone has to log in once more |
| `f7b2d4e9a1c6` | Agent runs and their steps. Only adds tables |
| `a1c9e7b2d4f0` | Study-plan task completions (`study_plan_task_completions`). Only adds table |

The last six only add to the database. `fb334a4b3b36` cannot be undone while targeted assessments exist, because the older schema has no place for them. The attempt fails and changes nothing.
