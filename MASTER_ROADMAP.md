# Growwise — Master Roadmap

**This is the only implementation roadmap.** It sets the build order, phase numbers and current status. Product direction comes from [GROWWISE_CONTEXT.md](GROWWISE_CONTEXT.md); if the two disagree on direction, the context document wins.

Status last updated: 2026-12-17.

Other documents: [README](README.md), [DEMO](DEMO.md), [SETUP](SETUP.md), [DEPLOYMENT](DEPLOYMENT.md), [ARCHITECTURE](ARCHITECTURE.md), [DATABASE_SCHEMA](DATABASE_SCHEMA.md), [API_REFERENCE](API_REFERENCE.md), [AI_ARCHITECTURE](AI_ARCHITECTURE.md), [DECISIONS](DECISIONS.md).

**Replaced phase lists.** Do not plan from these:

| Where | Status |
|---|---|
| `GROWWISE_CONTEXT.md`, section 10 and the phase numbers in its amendments | Replaced by section 4 below. The rest of that document still applies |
| `PROJECT_OVERVIEW.txt`, `techstack.txt`, `README (2).md` | Historical; each says so at the top |
| `phases/PHASE_1.md`, `phases/PHASE_3_CLOSURE.md` | Records of finished work; still accurate as history |
| Earlier versions of this file | Phases 1–4 keep their numbers. Phases 5 and later were renumbered |

## 1. The complete product

Growwise is an integrated, AI-powered placement readiness platform for undergraduate students and fresh graduates.

**Job Opportunity → Understand Requirements → Assess Student → Identify Skill Gaps → Prepare → Learn → Practise → Reassess → Track Readiness**

All six product areas are in scope:

| Product area | What it does for the student | Status | Built in |
|---|---|---|---|
| Opportunity Intelligence | Turns a job into reviewed, structured requirements and a gap report | Working with manual entry. Suggested requirements are built, but off: no approach passed the quality bar | Phases 5, 7 |
| Global Student Skill Intelligence | Keeps one evidence-based skill profile across all opportunities | Working | Phases 3–5, extended in 9 |
| Personalized Preparation Planning | Turns gaps, priorities and deadlines into an adaptive plan | First version working: plan, next steps, application status. Not editable yet | Phase 8 |
| Grounded AI Learning Tutor | Teaches with cited sources and checks understanding | First version: explains, answers follow-ups and shows a checked note. About half of its answers are right, below its pass mark. It now has 33 reference notes on HTTP and FastAPI, found with local embeddings. That version is not measured the same way yet | Phase 10 |
| Practice and Interview Intelligence | Runs targeted practice and role-specific mock interviews | First version: one question at a time, with feedback. 24 checked questions come before the ones AI writes, which are often poor | Phase 11 |
| Progress and Readiness Tracking | Shows skill progress and readiness for each opportunity | Skill progress and readiness for each job working | Phases 4, 5, 8, 12 |

## 2. Rules every phase follows

**Product**

1. One global skill profile per student; requirements and readiness belong to each opportunity.
2. Proficiency comes only from evidence. Resume claims are claims to investigate, never proof.
3. Unassessed skills are shown as unverified, never as weak or zero.
4. Requirements that match no catalog skill stay visible as unmapped.
5. Preparation progress, skill readiness and application progress stay separate.
6. Readiness is never presented as a chance of being selected.
7. Students review and correct AI-generated requirements, claims and plans.

**AI**

8. Python services calculate proficiency, gaps, readiness and priorities. An LLM never does.
9. Every AI feature ships with call logging, a versioned prompt, validated output, bounded retries and a measured quality result. Valid JSON is not proof of a correct answer.
10. Student data goes to an external model only when that model won a benchmark for the task **and** the student has agreed. It is never sent silently, including through fallback.
11. The four AI capabilities (extraction, planning, learning, interviewing) are logical roles, not four autonomous agents.

**Engineering**

12. Add a dependency only when its phase needs it.
13. Security ships with the feature that needs it, not in a later phase.
14. Content, such as questions and learning material, is planned work with its own review.
15. Everything must suit one developer and an 8 GB, CPU-only machine.

## 3. Completed and current status

- [x] **Phase 1 — Foundation:** React/Vite, FastAPI, PostgreSQL, SQLAlchemy, Alembic.
- [x] **Phase 2 — Authentication and profiles:** registration, login, JWT, Argon2, protected APIs, student profiles.
- [x] **Phase 3 — Skill catalog and assessment engine:** 4 technology paths, with 19 skills and 57 questions at the time, deterministic grading, answer-key protection.
- [x] **Phase 4 — Student intelligence and progress:** evidence ledger, proficiency, confidence, freshness, progress history and dashboard.
- [x] **Phase 5 — Opportunity Intelligence:** jobs, requirements, gap report, readiness and targeted assessments. Checked from start to finish in a browser. One content review is still open (5.6).
- [x] **Remediation after the product audit of 2026-12-16:** see section 4, before Phase 6.

**Next: the project owner's question reviews (5.6 and Remediation), then the rest of Phase 8, editable plans and starter resources.** The plan, dashboard and application status work. Suggested requirements (Phase 7) are built but stay off for students, because no approach has passed the quality bar. See the results in [AI_ARCHITECTURE](AI_ARCHITECTURE.md). Phase 6 is prepared, and waits for the project owner to choose a host and for the open items under "Before going public". See [DEPLOYMENT](DEPLOYMENT.md).

## 4. Build order

### Phase 5 — Opportunity Intelligence, without AI

Students enter requirements by hand first. The whole path from job to gap report then works, and can be tested, before any AI is involved.

**5.1 Foundations** — complete

- [x] Commit the LLM foundation: Ollama client, provider abstraction, explicit fallback policy, structured output validation with one repair retry, local concurrency limit.
- [x] Declare pinned backend dependencies.
- [x] CI runs backend, frontend and lint checks on every push.
- [x] Stop retakes from raising proficiency through repeated, already-revealed questions.
- [x] Stop counting unanswered questions as zero proficiency.
- [x] Define the minimum evidence needed before showing a proficiency band.
- [x] Prefer unseen questions, and tell students about repeats before they start.

**5.2 Opportunity management**

- [x] Opportunity model and migration (`18985d5e862a`).
- [x] Opportunity API: create, paged list, view, replace and delete, with ownership checks.
- [x] List, form and detail pages, with a confirmation step before deleting.

**5.3 Requirements**

- [x] Add, edit, confirm and delete requirements by hand.
- [x] Keep requirements atomic: one skill or condition each where possible.
- [x] Record the kind (skill, responsibility, qualification) and whether it is required or preferred.

**5.4 Skill mapping, gap report and readiness**

- [x] Map a requirement to zero, one or several catalog skills.
- [x] Add skill aliases to the catalog, such as "Postgres" for PostgreSQL knowledge.
- [x] Report each requirement as met, gap, unverified or unmapped, using rules in Python.
- [x] Calculate opportunity readiness deterministically, and show how much of the job it covers as a separate figure.

**5.5 Targeted assessments**

- [x] Start an assessment from an opportunity's mapped skills. Assessments currently require a career track, so this needs a schema change.
- [x] Reuse the existing engine: same question selection, repeat rules, grading and evidence ledger.
- [x] Write results to the **global** skill profile, so every opportunity using that skill benefits. The opportunity stores no proficiency of its own.
- [x] Keep assessments and evidence when an opportunity is deleted.
- [x] Say clearly when a skill has too few questions to assess.

**5.6 Content**

- [x] Add the 12 drafted Python and FastAPI questions, with every answer confirmed by running code.
- [x] Fix the answer pattern: B was correct in 36 of the first 52 multiple-choice questions. Options are now shuffled for each assessment.
- [x] Add skills that job descriptions often ask for: DSA, Git, Docker, CI/CD, message queues.
- [x] Give each skill enough questions to reach a proficiency band, and for one retake. There are 150 questions, at least 6 for each of 24 skills. *One retake is often too few to show improvement: see Remediation.*
- [x] Check all 150 questions. *83 answers were confirmed by running code and 67 in documentation. An AI did the reading.*
- [ ] **Project owner:** decide on the 48 questions listed first in [QUESTION_AUDIT](QUESTION_AUDIT.md). The other 102 raised no concern. No person has reviewed any of them yet.

*Exit:* a student can save a job, enter its requirements, see a gap report with readiness and coverage, take a targeted assessment and watch the report update.

### Remediation — after the audit of 2026-12-16

Fixes to what already worked on paper. Phase 8 continues after this.

- [x] Ask three new questions, one of each difficulty, about every skill in an assessment. *Before, an assessment asked one or two each, so most skills got no level. A retake could also be harder than the first attempt.*
- [x] Say before starting which skills will get a level, and which have too few questions.
- [x] Say how many new questions a skill has left, and when a level can no longer change.
- [x] Advise applying only when every requirement Growwise can check is met.
- [x] Add a private question file, so new questions and answers stay out of this public repository.
- [x] End a login on the server when the student logs out.
- [ ] **Project owner:** review the 72 drafted questions in `private-questions/batch-02.json`, three for each skill. *Until then, 22 of 24 skills allow only one retake.*
- [ ] **Content:** reach 12 questions per skill, enough for three retakes. The reasons for 9 and 12 are in [DECISIONS](DECISIONS.md), entry 39.

### Phase 6 — First deployment

A small public version of what already works. AI features stay off.

- [x] Add Dockerfiles and Docker Compose for the app and PostgreSQL. *Built and tested by GitHub Actions on 2026-12-16. Not yet run on a real server.*
- [ ] Deploy with HTTPS, managed secrets and environment-specific settings. Choose the host at this point. *Settings are ready. The host, domain and account are the project owner's choice.*
- [x] Rate-limit login and registration, using the simplest method that works on one server.
- [x] Review token storage and session expiry. Logins now use a cookie that scripts cannot read, extended while in use.
- [ ] Run migrations as a deployment step, take automatic backups and test a restore. *Tested on PostgreSQL 19 and in the containers by GitHub Actions. Still to do on the real server.*
- [ ] Add structured logs, error reporting and an uptime check. *Logs, error references and `/health/ready` are done. Uptime alerts need an outside account.*
- [x] Add a browser test covering the Phase 5 exit workflow.

**Before going public**

- [ ] **Project owner:** decide how to handle the 150 questions whose answers are public in this repository. See [DEPLOYMENT](DEPLOYMENT.md).
- [ ] Password reset and email verification. *Both need an email service.*
- [ ] Let students change their password, sign out everywhere, download their data and delete their account.
- [ ] Publish a privacy notice.

*Exit:* a new user can complete the Phase 5 workflow on the deployed site, and a backup has been restored successfully.

### Phase 7 — AI job description extraction

**7.1 Measurement first**

- [x] Log every LLM call in PostgreSQL: task, model, prompt version, tokens, latency, retries, outcome. Do not log private text. *Cost will be added with the first paid model.*
- [x] Pass full JSON schemas to providers and set the context size explicitly.
- [x] Build a labelled job description dataset and a one-command benchmark. *23 made-up posts, written with AI help.*
- [ ] **Project owner:** add real job posts and label them by hand.
- [x] Compare rules, the local model and both together. *None passed. Together they were best: 78% precision and 81% correct kind, below the 80% and 90% needed.*
- ~~Benchmark a cloud model.~~ *Dropped on 2026-12-16: the project owner decided to spend nothing on external models.*
- [x] Set a minimum quality level, and add a regression check for prompt and model changes.

**7.2 Extraction and review**

- ~~Consent for external models.~~ *Not needed: job descriptions only ever go to the local model.*
- [x] Run extraction in the background with its status stored in PostgreSQL, and recover runs interrupted by a restart.
- [x] Keep the original source text with each run, so later edits cannot invalidate its evidence.
- [x] Suggest requirements, each with its exact place in the source. *One line gives one suggestion, so a line naming several skills is not split.*
- [ ] Treat job descriptions as untrusted input. Text inside one must not change what the system does. *It can never add text or save anything. But it can still appear as a wrong suggestion, which counts as a failure.*
- [x] Let students accept, edit or reject suggestions. Nothing counts until confirmed.
- [x] Limit extraction requests per student.
- [ ] Switch it on for students. *Only after an approach passes the quality bar.*

*Exit:* the chosen model meets the quality level, and a student can review suggested requirements. Manual entry still works when AI is unavailable or declined. **Not met yet:** the review works, but the quality level was missed.

### Phase 8 — Personalized preparation planner

- [x] Rank skills in Python from requirement importance and current evidence.
- [x] Fit skills to the deadline and daily study time in Python, and say so when the deadline is too close.
- [x] Show a dashboard with the student's jobs, skills and next steps, and let them track each application.
- [x] Work without AI. The plan lists catalog topics, with recent mistakes first.
- [ ] Let AI suggest tasks for each skill and explain why they matter. It cannot change priorities or dates.
- [ ] Check AI suggestions against the catalog.
- [ ] Let students edit, reorder and complete tasks.
- [x] Recalculate when proficiency, requirements or the deadline change.
- [ ] Keep the student's edits when recalculating.
- [ ] Show preparation progress separately. Completing a task never raises proficiency.
- [ ] Evaluate suggested tasks for relevance and usefulness.
- [ ] **Content:** define topics and reviewed starter resources for each plannable skill.

*Exit:* a student gets an editable plan from a real gap report, and it adapts after a reassessment.

### Phase 9 — Resume intelligence

- [ ] Accept PDF uploads securely: size and page limits, real file-type checks, private storage, ownership checks and permanent deletion.
- [ ] Extract education, experience, projects and skill claims, each with supporting text.
- [ ] Obtain separate consent before sending a resume to an external model.
- [ ] Let students review and correct claims.
- [ ] Map claims to catalog skills, keeping unsupported, ambiguous and unmapped ones visible.
- [x] Compare claims with an opportunity and suggest what to assess next. *By skill names only.*
- [ ] Build a labelled set of made-up or consented resumes and benchmark extraction.

First step, 2026-12-17: the student pastes text, and rules compare the skills it names with the job and the evidence. No file, no AI, and nothing is saved.

*Exit:* a student can review their claims against a job, and no claim changes proficiency.

### Phase 10 — Grounded learning tutor

Starts with one track, Python + FastAPI, and a small set of sources.

- [ ] **Content:** choose and review sources, checking that their licences allow this use.
- [ ] Build ingestion with heading-aware chunks.
- [ ] Combine PostgreSQL full-text search with embeddings compared in Python, behind a replaceable interface.
- [ ] Measure Recall@K and MRR on a test set before building the chat.
- [ ] Provide cited explanations, follow-up questions and saved sessions linked to the student's gaps and job.
- [ ] Decline to answer when the sources do not support an answer.
- [ ] Measure correctness, groundedness and correct refusals.
- [ ] Use reviewed, objectively graded questions for understanding checks, so they can enter the evidence ledger.

*Exit:* a student can learn a planned topic from cited sources, with measured retrieval and answer quality.

### Phase 11 — Practice and interview intelligence

**11.1 Practice**

- [ ] Provide practice targeted at gaps and weak topics, with adaptive difficulty and objective grading.
- [ ] Limit DSA to concept and output-prediction questions. Running student code waits for a justified, secure sandbox.
- [ ] Apply the same evidence rules as assessments, including for repeated questions.
- [ ] **Content:** expand reviewed questions for SQL, computer science fundamentals, backend scenarios and DSA concepts.

**11.2 Mock interviews**

- [ ] Run role-specific interviews with adaptive follow-ups that can be paused and resumed. Evaluate LangGraph here.
- [ ] Give feedback on technical accuracy, reasoning and communication using explicit rubrics.
- [ ] Produce a report that feeds recommendations into the preparation plan.
- [ ] Compare LLM grading with human scores. It cannot affect proficiency until agreement is good enough.
- [ ] **Content:** write rubrics and example graded answers for each supported role.

*Exit:* a student can practise a gap, then complete a resumable interview for a chosen job and receive rubric-based feedback.

### Phase 12 — Unified dashboard and final hardening

- [ ] Bring skills, opportunities, gaps, plans, learning, practice and interviews into one dashboard.
- [x] Track application status, separate from readiness and preparation. *Done in Phase 8.*
- [ ] Show skill history and upcoming deadlines.
- [ ] Review security across the whole application.
- [ ] Load-test, fix measured bottlenecks and rehearse recovery.
- [x] Prepare the product demo and project documentation. *[DEMO](DEMO.md), on one computer.*

*Exit:* a new user can complete the whole journey on the deployed application, within agreed speed and reliability targets.

## 5. Where ongoing work happens

| Phase | Security and operations | AI evaluation | Content |
|---|---|---|---|
| 5 | Ownership, validation, safe links | — | Question bank, job skills, aliases |
| 6 | Deployment, HTTPS, rate limits, backups, monitoring | — | — |
| 7 | Consent, untrusted input, request limits | Call logs, dataset, benchmark, regression check | Labelled job descriptions |
| 8 | Validation of AI suggestions | Task relevance | Topics and starter resources |
| 9 | Secure uploads, private storage, deletion | Claim extraction | Labelled resumes |
| 10 | Source licences, untrusted input | Retrieval, groundedness, refusals | Learning material, check questions |
| 11 | Fair use limits | Agreement with human graders | Practice questions, rubrics |
| 12 | Full review, load and recovery tests | Final quality report | Demo data |

If time runs short, cut from the end. Phases 5–8 already form a complete product.

## 6. Technology decisions

| Area | Decision |
|---|---|
| React, Vite, FastAPI, SQLAlchemy, Alembic, PostgreSQL | In use |
| GitHub Actions CI | In use |
| LLM access | Reuse the existing provider abstraction, fallback policy, output validation and repair retry. **No LiteLLM or LangChain** |
| Local model | Ollama with Qwen 2.5 1.5B, as the baseline. It got details wrong in an early extraction test |
| Cloud model | **Not used.** The project owner decided on 2026-12-16 to spend nothing on external models. The OpenAI-compatible provider exists in code, but has never been used with a real service |
| LangGraph | Interviews only at first (Phase 11), if pausing and branching justify it |
| Vector search | **No pgvector**: it is not available on the current PostgreSQL 19 install. Compare embeddings in Python for a small collection |
| Embedding model | Open; benchmark in Phase 10. FastEmbed is a candidate |
| PDF parsing | Prefer `pypdf`. PyMuPDF is offered under AGPL or a commercial licence. Confirm both licences and compare results in Phase 9 |
| Background work | FastAPI background tasks with job records in PostgreSQL |
| Docker | In use since Phase 6 |
| Playwright | In use for the browser tests |
| Recharts | Only when a screen needs charts that plain CSS cannot handle |
| Redis, Celery, S3, Nginx, Langfuse, OpenTelemetry | **Not until a real requirement appears.** Record that requirement here before adding one |

## 7. Deferred

- Running student code, until a secure sandbox is justified.
- College placement-cell features.
- Social features.

## 8. Definition of done

- The behaviour works in the application and its edge cases are handled.
- Relevant tests pass.
- Security for the feature is included, not postponed.
- AI features have a measured quality result, not only valid output.
- Required content has been reviewed.
- The design is understood and documented.
- The work is committed.
