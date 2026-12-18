# Architecture

How Growwise is put together today. Planned work is in [MASTER_ROADMAP.md](MASTER_ROADMAP.md), and the reasons behind the choices are in [DECISIONS.md](DECISIONS.md).

## The whole system

```text
Browser (React)
   |  JSON over HTTP, with a session cookie
FastAPI            (also serves the built website once deployed)
   |  routers -> services -> models
PostgreSQL

FastAPI --> Ollama on the same machine   (the four agents, and suggested requirements, which are off)
```

`app/main.py` is the API. `app/server.py` is what gets deployed: the same API under `/api`, plus the website's files. In development, Vite forwards `/api` instead, so the browser always sees one address.

One backend process, one database, no queue and no cache. That is enough for the current features.

## Backend layers

| Layer | Folder | Job | Must not |
|---|---|---|---|
| Routers | `app/routers` | Read the request, check login, turn errors into status codes | Contain business rules |
| Schemas | `app/schemas` | Validate input and shape output with Pydantic | Touch the database |
| Services | `app/services` | Business rules and transactions | Know about HTTP |
| Models | `app/models` | Tables and relationships | Contain business rules |

Three service files are pure functions with no database: `scoring.py` (proficiency and confidence), `readiness.py` (gaps and readiness) and `planner.py` (the order and dates of study). Keeping the most important rules there makes them easy to test and explain.

| Service | Responsibility |
|---|---|
| `assessment_service` | Choose questions, snapshot them, grade answers, build the result report |
| `targeted_assessment_service` | Decide which of a job's skills to assess, then use the same engine |
| `intelligence_service` | Evidence ledger, skill states, history, revision advice |
| `opportunity_service` | Save, list, edit and delete jobs |
| `requirement_service` | A job's requirements, their skill links and the gap report |
| `journey_service` | A job's preparation plan, and the dashboard with its next steps. Combines the other services and stores nothing |
| `extraction` | Find likely requirements in a job description, with rules and the local model |
| `agents/` | Four AI agents and the orchestrator that runs them in a fixed order. See [AI_ARCHITECTURE.md](AI_ARCHITECTURE.md) |
| `suggestion_service` | Run a search in the background, and record what the student accepts or dismisses. Off by default |
| `skill_matching` | Find skill names and aliases in text. No AI |
| `llm_service`, `llm_provider`, `ollama_client` | See [AI_ARCHITECTURE.md](AI_ARCHITECTURE.md) |

## The two main ideas

### 1. One evidence ledger feeds one global skill profile

```text
answered questions
   -> learning_evidence + learning_evidence_questions   (the record of what happened)
   -> student_skill_states                              (one row per student and skill)
   -> skill_progress_history                            (how it changed)
```

- The ledger is the source of truth. A skill state can always be recalculated from it.
- A question counts **once** per student, ever. Its answer is shown after the first submission, so a repeat proves nothing. A unique index enforces this.
- Blank answers are recorded but do not count.
- Fewer than 3 counted questions gives "insufficient evidence", never a low score.

**How proficiency is worked out:** each counted question has a weight of 0.6 (beginner), 0.8 (intermediate) or 1.0 (advanced), called evidence units.

| Band | Rule |
|---|---|
| Untested | No counted questions |
| Insufficient evidence | 1 or 2 counted questions |
| Strong | At least 85%, and at least 4.5 units |
| Moderate | At least 70%, or 85% without enough units |
| Developing | At least 50% |
| Needs improvement | Below 50% |

**Confidence** is separate. It is `min(units / 6, 1)`, limited to 0.65 until there are two sessions, then reduced when evidence is older than 14 days and again after 30.

### 2. A job never stores proficiency or readiness

A job stores only what it asks for. Each time the page opens, the gap report compares that with the global profile. Two jobs that need Python therefore always agree, and nothing can go out of date.

```text
requirement -> its linked skills -> each skill's current band -> requirement status
```

| Skill's band | Status |
|---|---|
| Strong, moderate | Met |
| Developing, needs improvement | Gap |
| Insufficient evidence, untested | Not verified |
| No linked skill | Not covered |

When a requirement links several skills, the student chooses whether **all** or **any one** is needed ("Django or FastAPI"):

| | Met | Gap | Not verified |
|---|---|---|---|
| All needed | Every skill is met | Any skill is a gap | Otherwise |
| Any one needed | Any skill is met | Every skill is a gap | Otherwise |

This status is for one requirement. For the numbers, every skill counts by itself:

- "Python, FastAPI and Docker" counts as three, whether it is one requirement or three. Writing skills together never changes readiness.
- "Django or FastAPI" counts as one.
- A skill that several requirements name counts once, as required if any of them says so.
- A responsibility such as "Build services on PostgreSQL" is never met or a gap because it mentions a skill. It counts as not covered, unless the student linked the skills. The skill is still shown and can be studied.

Suggested requirements are cut the same way: a list becomes one suggestion for each skill, and each still quotes the job post (`requirement_items.py`).

Then, with required items weighing 2 and preferred items 1:

- **Coverage** = weight of met and gap items / total weight
- **Readiness** = weight of met items / weight of met and gap items, shown only when coverage is at least 50%

*Example:* Python met (required, 2), Docker gap (required, 2), Kafka met (preferred, 1), COBOL not covered (required, 2). Coverage is 5/7 = 71.4% and readiness is 3/5 = 60%.

Degrees and years of experience are kept as qualifications. They are shown, but not counted, because Growwise cannot test them.

### What the dashboard may conclude

A job has one state. The first rule that fits decides it, so missing evidence never looks like success.

| State | When | Next step |
|---|---|---|
| No requirements | Nothing has been added | Add them |
| Has gaps | Any requirement is a gap | Study, or assess first if something is unverified and can be assessed |
| Not enough evidence | Something is not verified | Take an assessment, or check it yourself if no new questions are left |
| Not fully covered | Something is not covered by the catalog, or only qualifications were added | Check those yourself |
| Verified ready | Every requirement Growwise can judge is met | Apply, after checking any qualifications |

## Choosing questions

Both kinds of assessment ask **3 new questions per skill**: one beginner, one intermediate and one advanced, as far as they exist.

- Three is the fewest that can show a level. Fewer would use up questions without telling the student anything.
- The same mix every time makes a retake as hard as the first attempt, so a higher score means more skill.
- A track assessment takes as many skills as fit its length, starting with those that have the fewest answers so far. Repeats are used only when nothing new is left.

**What limits a student is the number of questions.** Older results count less (each step back multiplies by 0.8), but they still count. A student who starts with 0 of 3 and then gets everything right is at 55.6% after one retake and 73.8% after two, and "met" begins at 70%. That takes 9 questions. Skills without new questions are named on the screen, so nobody waits for a level that cannot change.

## Suggested requirements

```text
student asks -> a run is saved with a copy of the text -> background work
             -> suggestions, each pointing to its place in that copy
             -> the student adds, edits or dismisses each one
             -> only then is an opportunity requirement created
```

- **Off by default, and impossible in production** until an approach passes the quality bar.
- **Nothing is automatic.** A search starts only when asked, and there is no "add all" button.
- **Only the local model is used**, whatever `LLM_PROVIDER` says. If it is down, the rules' suggestions are kept and the student is told how many lines were not checked.
- **A restart** marks unfinished searches as failed, so the student can try again.

## Targeted assessments

1. Take the skills linked to the job's requirements.
2. Put unverified skills first, then gaps, with required before preferred. Leave out skills already met, unless nothing else is left or the student asks for them.
3. Give each skill 3 **new** questions, for at most 8 skills. The preview says how many would be left for a retake.
4. Grade and record them exactly like a track assessment.

Repeated questions are never used here, because they could not change any result. The preview explains every skill that was left out.

## Protecting data

- **Ownership:** every query filters by the logged-in student. Someone else's job gives the same 404 as a missing one, so ids reveal nothing.
- **Answer keys** are never sent before submission. The 150 questions in this repository are public all the same, answers included. New ones belong in a private file. See [DEPLOYMENT.md](DEPLOYMENT.md).
- **Snapshots:** an assessment copies its questions. Later edits to the bank never change old results.
- **Deleting a job** removes its requirements. Assessments and evidence stay, with the job's name kept as `focus_label`.

### Login and web security

- The login is a signed cookie that scripts cannot read. It ends after 8 hours without use, or 7 days in any case.
- The cookie names a row in `login_sessions`. Logging out deletes the row, so a copied cookie stops working at once. Rows past their limit are removed at the student's next login.
- Other websites cannot misuse it. The browser withholds it from most of their requests, and every change also needs a header they cannot send.
- Ten wrong passwords for one account from one address cause a 15-minute wait. Other people are not affected.
- An unknown email takes as long to reject as a wrong password, so timing does not reveal who has an account. Registration still says when an email is taken.
- The deployed site allows scripts only from itself, and cannot be shown inside another page.
- Logs hold the route, status and duration of each request. They never hold passwords, emails or contents.

### Simultaneous requests

| Action | Protection |
|---|---|
| Creating or submitting an assessment | Locks the student's row first |
| Changing a job or its requirements | Locks the job's row |
| Starting two searches | Locks the student's row, so only one can run |
| Accepting a suggestion twice | Locks the job's row, so only one requirement is created |
| Two unfinished assessments for one track or job | Partial unique index |
| A question counted twice | Partial unique index |

Where both locks are needed, the order is always student, then job. A fixed order prevents deadlocks. Real PostgreSQL tests cover these cases in `tests/test_pg_concurrency.py`.

## Frontend

- `pages/` are routes, `components/` are shared parts, `services/` make API calls, `utils/` hold formatting rules.
- `services/api.js` is the only place that talks to the server. It signs the student out on a 401.
- Pasted text is always shown as text. Nothing is ever inserted as HTML.

## Tests

| What | How |
|---|---|
| Backend rules and API | pytest on in-memory SQLite, with foreign keys enforced |
| Locks and races | pytest on a real PostgreSQL, named by `TEST_DATABASE_URL`. Skipped without it, except in CI, where that is an error |
| Development data | `tests/database_guard.py` refuses every other PostgreSQL connection that goes through SQLAlchemy |
| Question bank | Structure, coverage per skill, and no giveaway by position or length |
| Frontend | Vitest with Testing Library and a fake API |
| Whole workflow | Playwright drives a real browser against the production server: register, add a job, take an assessment, read the report |
| Documents | `test_documentation.py` fails if a route, table or setting is missing from these files |

GitHub Actions runs everything on each push. It also builds the containers, runs the browser test against them, and restores a backup.
