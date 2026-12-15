# Growwise — Master Roadmap

Product direction comes from [GROWWISE_CONTEXT.md](GROWWISE_CONTEXT.md). This file covers the build order and current status. If the two disagree on direction, the context document wins.

## 1. The complete product

Growwise is an integrated, AI-powered placement readiness platform for undergraduate students and fresh graduates.

**Discover Opportunity → Analyze Requirements → Assess Student → Identify Skill Gaps → Prepare → Learn → Practise → Reassess → Improve Readiness**

All six product areas are in scope:

| Product area | What it does for the student | Status | Built in |
|---|---|---|---|
| Opportunity Intelligence | Turns a job description into reviewed, structured requirements | Not started | Phase 6 |
| Global Student Skill Intelligence | Keeps one evidence-based skill profile across all opportunities | Working; evidence rules need fixing | Phases 3–5, extended in 7 |
| Personalized Preparation Planning | Turns gaps, priorities and deadlines into an adaptive plan | Not started | Phase 7 |
| Grounded AI Learning Tutor | Teaches with cited sources and checks understanding | Not started | Phase 8 |
| Practice and Interview Intelligence | Runs targeted practice and role-specific mock interviews | Not started | Phase 9 |
| Progress and Readiness Tracking | Shows skill progress and readiness for each opportunity | Skill progress working; readiness not started | Phases 4, 6, 7, 10 |

**Opportunity Intelligence is built first because it is the first end-to-end slice, not because it is the whole product.** It produces the requirements that planning, tutoring, practice and readiness all work from.

## 2. Completed

- [x] **Phase 1 — Foundation:** React/Vite, FastAPI, PostgreSQL, SQLAlchemy, Alembic.
- [x] **Phase 2 — Authentication and profiles:** registration, login, JWT, Argon2, protected APIs, student profiles.
- [x] **Phase 3 — Skill catalog and assessment engine:** 4 technology paths, 19 skills, 57 questions, deterministic grading, answer-key protection.
- [x] **Phase 4 — Student intelligence and progress:** evidence ledger, proficiency, confidence, freshness, progress history and dashboard.

## 3. Build order

### Phase 5 — Foundations the opportunity slice depends on

**5.1 Repository stabilization**

- [x] Commit the LLM foundation: Ollama client, provider abstraction, structured output validation with one repair retry, local concurrency limit.
- [x] Declare pinned backend dependencies.
- [x] Align the roadmap and context documents.
- [ ] CI runs backend, frontend and lint checks on every push. *(Workflow written; tick this after its first successful run on GitHub.)*

**5.2 Evidence integrity**

- [ ] Stop retakes from raising proficiency through repeated, already-revealed questions.
- [ ] Stop counting unanswered questions as zero proficiency (principle 4).
- [ ] Define the minimum evidence needed before showing a proficiency band.
- [ ] Expand the Python + FastAPI track's question bank, and add common JD skills such as DSA, Git, Docker, CI/CD and message queues.
- [ ] Add skill aliases to the catalog.

*Exit:* retaking an identical assessment does not raise proficiency or confidence, and skipped questions leave a skill unverified.

**5.3 LLM foundation completion**

- [ ] Record every LLM call: task, model, prompt version, tokens, latency, retries, outcome.
- [ ] Pass full JSON schemas to providers and set the context size explicitly.
- [ ] Build a hand-labelled job description dataset and a benchmark harness.

*Exit:* one command reports extraction quality and latency for each model and prompt version.

### Phase 6 — Opportunity Intelligence (first major vertical slice)

- [ ] Create and manage opportunities.
- [ ] Extract skills, responsibilities and qualifications, each with supporting text.
- [ ] Run extraction as a background job with a visible status.
- [ ] Let the student review, correct and confirm the result.
- [ ] Map requirements to catalog skills, keeping unmapped ones visible.
- [ ] Produce a first deterministic gap report that separates gaps from unverified skills.
- [ ] Start an assessment targeted at an opportunity's skills.

*Exit:* a student can paste a job description, correct the extraction, see a gap report, take a targeted assessment and watch the report update.

### Phase 7 — Resume claims, readiness and preparation planning

- [ ] Extract resume claims and project evidence, stored separately from proficiency evidence.
- [ ] Let the student review and correct claims.
- [ ] Build the deterministic readiness engine, with coverage reported separately from readiness.
- [ ] Generate and adapt plans from gaps, priorities and deadlines.
- [ ] Keep preparation progress, skill readiness and application progress separate.

*Exit:* each opportunity has its own readiness profile and plan, both drawn from one global skill profile.

### Phase 8 — Grounded learning tutor

- [ ] Build a curated knowledge collection and ingestion pipeline.
- [ ] Implement hybrid retrieval behind a replaceable interface.
- [ ] Evaluate retrieval quality on a test set.
- [ ] Provide cited explanations, follow-up questions and tutoring sessions.
- [ ] Decline to answer when the sources do not support an answer.
- [ ] Feed understanding checks into the evidence ledger.

*Exit:* a student can learn a planned topic from cited sources, with measured retrieval quality.

### Phase 9 — Practice and interview intelligence

- [ ] Provide practice targeted at gaps and weak topics.
- [ ] Run role-specific mock interviews with adaptive follow-ups.
- [ ] Evaluate answers with explicit rubrics and actionable feedback.
- [ ] Compare LLM grading with human scores before it can affect proficiency.

*Exit:* a student can complete a resumable mock interview for a chosen opportunity and receive rubric-based feedback.

### Phase 10 — Unified experience and production readiness

- [ ] Build a unified dashboard across all six product areas.
- [ ] Harden security, including token storage, rate limiting and upload handling.
- [ ] Add Docker, deployment, monitoring and a product demo.

*Exit:* a new user can complete the whole workflow on a deployed instance.

## 4. Technology decisions

| Area | Status |
|---|---|
| React, Vite, FastAPI, SQLAlchemy, Alembic, PostgreSQL | In use |
| Ollama with Qwen 2.5 1.5B | In use as the baseline model |
| External OpenAI-compatible provider | Implemented and optional; no real provider tested yet |
| Vector storage | Open. pgvector is not available on the current Windows PostgreSQL 19 install |
| Embedding model | Open; decide in Phase 8 |
| LangGraph | Planned; decide where it fits when a workflow needs branching, saved state and resuming |

## 5. Deferred

- College placement-cell features.
- Social features.
- Custom coding sandboxes.

## 6. Definition of done

- The behaviour works in the application and its edge cases are handled.
- Relevant tests pass.
- AI features have a measured quality result, not only valid output.
- The design is understood and documented.
- The work is committed.
