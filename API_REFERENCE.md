# API reference

With the backend running, `http://127.0.0.1:8000/docs` shows every field and lets you try requests. This page explains what each endpoint is for and the behaviour that page cannot show.

## Conventions

- Once deployed, every address starts with `/api`, and the `/docs` page is switched off.
- Everything needs a login, except registration, login, logout, `/`, `/health` and `/health/ready`. There are two ways:
  - **The website** uses a session cookie that scripts cannot read. Requests that change something must also send the header `X-Growwise-App`, with any value.
  - **The `/docs` page and scripts** use `Authorization: Bearer <token>`.
- Errors look like `{"detail": "..."}`. Validation errors list each field, without repeating what was sent.
- Something that belongs to another student gives the same **404** as something that does not exist.

| Code | Meaning |
|---|---|
| 400 | The request is valid, but there is nothing to do, such as no questions available |
| 401 | Missing, invalid or expired token |
| 403 | The account is inactive, or `X-Growwise-App` is missing |
| 404 | Not found, or not yours |
| 409 | Conflicts with what exists: a duplicate, or an unfinished assessment |
| 413 | The request is larger than 1 MB |
| 422 | A field is invalid |
| 429 | Too many attempts. `Retry-After` says how many seconds to wait |
| 500 | A fault in Growwise. The message holds a reference to find in the logs |

## Accounts

| Endpoint | Purpose |
|---|---|
| `POST /auth/register` | Create an account. 409 if the email is taken |
| `POST /auth/session` | Log in the website. Form fields `username` (the email) and `password`. Returns the user and sets the cookie |
| `DELETE /auth/session` | Log out the website. The session ends on the server, so copies of the cookie stop working too |
| `POST /auth/login` | The same form fields, but returns a token for scripts. Logging out does not cancel it; it lasts 30 minutes |
| `GET /auth/me` | The logged-in user |
| `GET /profiles/me` | The student's profile. 404 until it is created (or `null` when `allow_missing=true`) |
| `POST /profiles/me` | Create it |
| `PUT /profiles/me` | Update it |

## Catalog

| Endpoint | Purpose |
|---|---|
| `GET /career-fields` | Career fields |
| `GET /career-fields/{field_id}/technology-paths` | Paths in a field |
| `GET /technology-paths/{path_id}/skills` | A path's skills and topics |
| `GET /skills` | Every active skill by name, for linking to requirements |

## Opportunities

| Endpoint | Purpose |
|---|---|
| `POST /opportunities` | Save a job |
| `GET /opportunities` | List jobs, newest first. `limit` and `offset` |
| `GET /opportunities/{opportunity_id}` | One job with its description |
| `PUT /opportunities/{opportunity_id}` | Replace it. Optional fields left out are cleared, but the application status stays |
| `PUT /opportunities/{opportunity_id}/application-status` | Set how far the application has come. Returns 204. Readiness is not affected |
| `DELETE /opportunities/{opportunity_id}` | Delete it and its requirements. Assessments and evidence stay |

## Dashboard and preparation plan

| Endpoint | Purpose |
|---|---|
| `GET /dashboard` | Up to five open jobs by deadline, skill counts, and up to three next steps, most useful first |
| `GET /opportunities/{opportunity_id}/plan` | What to study for this job, in order, with dates and task completion progress |
| `PUT /opportunities/{opportunity_id}/plan/tasks/{task_key}` | Mark an eligible study-plan task complete or incomplete without altering verified skill mastery |
| `POST /opportunities/{opportunity_id}/resume-check` | Send `text` to compare a resume with the job's skills. Rules only, and the text is not saved |

- The two `GET` routes and `PUT /opportunities/{opportunity_id}/plan/tasks/{task_key}` accept `today` (such as `2026-12-16`), the student's own date. Without it, the server uses the UTC date.
- All three are worked out on every request, with rules and no AI.
- Each job on the dashboard has a `state`: `no_requirements`, `has_gaps`, `not_enough_evidence`, `not_fully_covered` or `verified_ready`. See [ARCHITECTURE.md](ARCHITECTURE.md).
- A next step of kind `apply` appears only for `verified_ready`. Its `detail` names qualifications to check. `check_yourself` names what Growwise cannot confirm.
- `can_measure_again` is false when no new questions are left for a skill, so its level cannot change.
- The plan's `steps` hold proven gaps only. Skills without enough evidence are in `skills_to_assess`, and requirements no skill covers are in `uncovered_requirements`.
- `available_minutes` is null without a deadline and 0 once it has passed. A step with `fits` false ends after the deadline.

## Requirements and gap report

| Endpoint | Purpose |
|---|---|
| `GET /opportunities/{opportunity_id}/requirements` | What the job asks for |
| `POST /opportunities/{opportunity_id}/requirements` | Add one |
| `PUT /opportunities/{opportunity_id}/requirements/{requirement_id}` | Replace one, including its skill links |
| `DELETE /opportunities/{opportunity_id}/requirements/{requirement_id}` | Remove one |
| `GET /opportunities/{opportunity_id}/gap-report` | Status of each requirement, with coverage and readiness |

```json
{
  "text": "Django or FastAPI",
  "kind": "skill",
  "importance": "required",
  "skill_match": "any",
  "skill_ids": [8, 11]
}
```

- Only `text` is needed (up to 300 characters). The defaults are `skill`, `required` and `all`.
- **`skill_ids` left out or null:** the server links the skills named in the text. **A list, even an empty one:** your choice is saved as given.
- `PUT` follows the same rule, so leaving `skill_ids` out matches the text again.
- A `qualification` cannot have skills and does not count towards readiness.
- 409 if the job already has the same text, ignoring case and spacing. 422 after 100 requirements.
- 422 if the text names nothing, such as "must." or "is a plus". Length does not matter, so "C" and "Git" are fine. Requirements saved before this check can still be read and deleted.

In the gap report, `required` and `preferred` count every skill once, so they can differ from the number of `items`. `readiness_percentage` is null until `coverage_percentage` reaches `minimum_coverage_for_readiness`. Neither is a chance of being selected. The rules are in [ARCHITECTURE.md](ARCHITECTURE.md).

## AI Preparation Workspace

Four agents work on one job. Everything they produce is practice or advice, never evidence.

| Endpoint | Purpose |
|---|---|
| `GET /opportunities/{opportunity_id}/agents` | The latest run with every step, and whether the facts changed since |
| `POST /opportunities/{opportunity_id}/agents/runs` | Start all four agents |
| `POST /opportunities/{opportunity_id}/agents/explanations` | Ask the Learning Agent. `skill_id`, and an optional `question` |
| `POST /opportunities/{opportunity_id}/agents/interview/questions` | Ask for a new interview question on `skill_id` |
| `POST /opportunities/{opportunity_id}/agents/interview/answers` | Send `question_step_id` and `answer` to get feedback |

- Each `POST` returns 202 and works in the background. Read the `GET` until the run is not `running` and no step is `pending` or `running`.
- A `partial` step has the facts but not the model's text. `error` says why.
- An explanation has a `basis`: `notes` (from Growwise notes), `general` (general knowledge of the model), `refused` (not about the skill), `no_source` (no reference note fits, so `reference_topics` lists what there is) or `withheld` (the text failed a check, and `problem` says which). In the last three `explanation` is null. It is null in runs from before 2026-12-16.
- `references` has the reference notes it was written from: `title`, `text`, `code` or null, `source_title`, `source_url`, `score`, and `found_by`, which is `meaning` or `words`. Empty in runs from before `learning-5`.
- An answer to a question also has `note`, the Growwise note about it (`title`, `question`, `answer`, `text`) or null, and `to_check`, the exact details in the explanation that no note confirms. Both are missing or empty in runs from before 2026-12-17.
- 409 without requirements, while agents are working, or when a question already has feedback. 429 after 10 runs or 60 other requests in an hour.

## Suggested requirements

Off by default, see `REQUIREMENT_SUGGESTIONS` in [SETUP.md](SETUP.md). A suggestion is not a requirement and does not affect readiness.

| Endpoint | Purpose |
|---|---|
| `GET /opportunities/{opportunity_id}/suggestions` | Whether the feature is on, and the latest search |
| `POST /opportunities/{opportunity_id}/suggestions` | Start a search. Returns 202, then the work runs in the background |
| `POST /opportunities/{opportunity_id}/suggestions/{suggestion_id}/accept` | Save a requirement, worded as the student confirmed it. The body is the same as for adding a requirement, but `kind` and `importance` come from the suggestion when left out |
| `POST /opportunities/{opportunity_id}/suggestions/{suggestion_id}/dismiss` | Set one aside. It can still be accepted later |

- `quote` is always `source_text[source_start:source_end]`, with a sentence that was wrapped over several lines put on one line. Positions count characters as Python does, so an emoji is one.
- `unchecked_lines` counts unclear lines that nothing judged, for example because the local model was down.
- `is_outdated` is true when the job description changed after the search.
- 403 when switched off. 409 while another search runs, or when a suggestion was already added. 429 after 10 searches in an hour.

## Assessments for a job

| Endpoint | Purpose |
|---|---|
| `GET /opportunities/{opportunity_id}/assessments/preview` | Which skills would be assessed, and why others are left out. Saves nothing |
| `POST /opportunities/{opportunity_id}/assessments` | Start one |

Both accept optional `skill_ids`, which must be linked to the job. `POST` also accepts `experience_level` and `force_new`. An unfinished one gives 409 unless `force_new` is true, which abandons it.

| `decision` | Meaning |
|---|---|
| `included` | Will be assessed |
| `already_met` | Left out, because other skills need it more |
| `no_new_questions` | The student has seen every question for this skill |
| `over_limit` | Beyond the 8 skills that fit. Comes next time |

`can_reach_level` is false when there are too few questions to show a level. `new_questions_left` counts the skill's unseen questions before this assessment.

## Assessments

| Endpoint | Purpose |
|---|---|
| `GET /assessments/preview` | How many questions would be repeats, and which skills would get a level (`skills_measured`), have too few questions (`skills_with_too_few_questions`) or are left out (`skills_not_covered`). Saves nothing |
| `POST /assessments` | Start one for a career track, with 6 to 30 questions, 3 for each skill |
| `GET /assessments` | The student's assessments of both kinds |
| `GET /assessments/{assessment_id}` | The questions and the student's saved answers, without the correct answers |
| `PUT /assessments/{assessment_id}/draft-answers` | Save some answers without submitting. Questions left out do not change, and an empty answer clears one. 409 once submitted or closed |
| `POST /assessments/{assessment_id}/submit` | Submit the answers and get the results. Only once |
| `GET /assessments/{assessment_id}/results` | The results, with answers and explanations |

Assessments for a job are read and submitted through the same endpoints. Their field and path are null, and `focus_label` names the job.

## Skill profile

| Endpoint | Purpose |
|---|---|
| `GET /intelligence/skills` | Every skill with its band, confidence and freshness |
| `GET /intelligence/skills/{skill_id}` | One skill by topic, with its history |
| `GET /intelligence/progress` | Changes over time |
| `GET /intelligence/revision-recommendations` | What to revise first |

`proficiency_score` is null when there is too little evidence for a percentage.

## Service status

| Endpoint | Purpose |
|---|---|
| `GET /` | Welcome message |
| `GET /health` | The process is running |
| `GET /health/ready` | The process can also reach the database |
| `GET /teaching/health` | Whether the configured AI model is ready. Needs login |
