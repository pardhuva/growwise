# Growwise — Master Project Context

> **This document is the source of truth for product direction.**
> Build order and current status live in [MASTER_ROADMAP.md](MASTER_ROADMAP.md).
>
> **Amendments (2026-12-15)**
>
> - Growwise is one integrated platform with six product areas: Opportunity Intelligence, Global Student Skill Intelligence, Personalized Preparation Planning, Grounded AI Learning Tutor, Practice and Interview Intelligence, and Progress and Readiness Tracking.
> - Opportunity Intelligence is the first major vertical slice, **not the entire product**.
> - The tutor is built after the opportunity flow. This changes the Phase 5 entry in section 10.
> - Sections 4 and 5 record the status when this context was written. Check the roadmap and the code for current status.
>
> **Amendments (2026-12-16)**
>
> - "Discover Opportunity" means that the student brings a job they have found. Growwise does not search for jobs, and no phase plans that.
> - Only local models are used. The project owner decided to spend nothing on external models.
> - Not built yet: the planning, learning and interviewing capabilities in section 6, and tracking of preparation progress (principle 5). Extraction is built, but off.

## 1. Project Overview

Growwise is an AI-powered placement readiness platform for undergraduate students and fresh graduates.

Its purpose is to help students prepare for specific job opportunities by understanding their current skills, identifying gaps, creating personalized preparation plans, and guiding them through learning and practice.

Core workflow:

Discover Opportunity → Analyze Requirements → Assess Student → Identify Skill Gaps → Prepare → Learn → Practise → Reassess → Improve Readiness.

Growwise is intended to be my flagship portfolio project for:

- Forward Deployed Engineer (FDE)
- AI Engineer / AI Application Engineer
- Backend Software Engineer

This is intended to be a serious engineering project, not a basic CRUD application or a simple LLM chatbot.

## 2. Product Principles

1. One global student skill profile and multiple opportunity-specific readiness profiles.
2. Evidence-based skill proficiency rather than self-reported skills alone.
3. Resume claims are evidence to investigate, not proof of proficiency.
4. Missing assessment evidence must not be treated as zero proficiency.
5. Preparation progress, skill readiness and recruitment/application progress must remain separate.
6. AI assists with interpretation, teaching and planning; deterministic backend services own calculations and critical business logic.
7. Students should be able to review and correct AI-generated information.
8. Readiness must not be represented as probability of getting selected.

## 3. Existing Technology Stack

Frontend:

- React
- Vite
- React Router
- Axios
- Plain CSS

Backend:

- Python
- FastAPI
- Pydantic
- SQLAlchemy
- Alembic

Database:

- PostgreSQL

Authentication:

- JWT
- Argon2 password hashing

AI:

- Ollama for local LLM inference
- Current baseline model: Qwen 2.5 1.5B Q4_K_M

Inspect the actual repository before assuming any dependency or feature is present.

## 4. Completed Implementation

### Phase 1 — Foundation

- React/Vite frontend.
- FastAPI backend.
- PostgreSQL integration.
- SQLAlchemy models.
- Alembic migrations.

### Phase 2 — Authentication and Profiles

- Registration and login.
- JWT authentication.
- Password hashing.
- Protected APIs.
- Student profile management.

### Phase 3 — Skill Catalog and Assessment Engine

- Career fields and technology paths.
- Skill catalog and topics.
- Objective questions.
- Assessment creation and submission.
- Deterministic grading.
- Ownership and answer-key protection.

### Phase 4 — Student Intelligence and Progress

- Student skill states.
- Append-only learning evidence.
- Immutable skill progress history.
- Evidence-weighted proficiency.
- Confidence and freshness tracking.
- Assessment-driven intelligence updates.
- Progress dashboard.

Do not rebuild these phases without identifying a concrete technical reason.

## 5. Phase 5 Actual Status

> **Out of date.** Kept as a record from before 2026-12-15. All of Phase 5 is complete. See [MASTER_ROADMAP.md](MASTER_ROADMAP.md).

The latest audit confirmed:

Only Phase 5 Milestone 5.1 Step 1 — Ollama Client Foundation — is implemented.

Implemented:

- Ollama configuration.
- Reusable HTTP client.
- Ollama health checking.
- Protected GET /teaching/health endpoint.
- Error mapping.
- Mocked tests.

Latest audited test results:

- Backend: 58 passed.
- Frontend: 12 passed.

Phase 5 changes were uncommitted at the time of the audit.

Not yet implemented at the time of the audit:

- Provider-independent LLM abstraction.
- Structured JSON validation and repair.
- LLM execution telemetry.
- Model benchmark harness.
- Tutor session/message persistence.
- Tutor frontend.

Treat this as the last known status. Verify the current repository before making assumptions.

## 6. Revised AI Architecture

We intend to build four logical AI capabilities.

### 1. Intelligence / Extractor

- Understand job descriptions.
- Extract required and preferred skills.
- Extract responsibilities and qualifications.
- Identify resume claims and project evidence.
- Provide exact supporting text.
- Support human review and correction.

### 2. Planning Agent

- Consume deterministic skill-gap information.
- Consider student proficiency, priorities and deadlines.
- Generate personalized preparation plans.
- Adapt plans as the student's skills improve.

### 3. Learning Agent

- Grounded explanations.
- Follow-up questions.
- Context-aware tutoring.
- Understanding checks.
- RAG-based knowledge retrieval.

### 4. Interview Agent

- Role-specific mock interviews.
- Adaptive questioning.
- Technical and conceptual evaluation.
- Explicit evaluation rubrics.
- Actionable feedback.

These are logical capabilities, not necessarily four completely independent autonomous agents.

## 7. Deterministic Backend Services

The following responsibilities must remain deterministic:

- Authentication and authorization.
- Skill catalog and alias mapping.
- Skill proficiency calculations.
- Evidence tracking.
- Confidence and freshness calculations.
- Opportunity-specific gap analysis.
- Readiness calculations.
- Objective assessment grading.
- Progress persistence.
- Ownership checks.

Do not introduce LLMs where ordinary Python logic is more reliable.

## 8. AI Engineering Capabilities We Want to Demonstrate

Growwise should eventually demonstrate:

- Multi-step AI workflows.
- LangGraph orchestration.
- Human-in-the-loop approval.
- Structured LLM outputs.
- Pydantic validation and bounded retries.
- Multiple LLM provider support.
- RAG and hybrid retrieval.
- Citation-grounded answers.
- Retrieval evaluation.
- Model benchmarking.
- Prompt versioning.
- LLM execution telemetry.
- Failure handling and fallback strategies.
- AI evaluation datasets and measurable quality metrics.

We want genuine engineering depth, not technologies added merely for résumé keywords.

## 9. Hardware and Development Constraints

Development machine:

- Windows.
- 8 GB RAM.
- CPU-only inference.
- Local PostgreSQL.
- Ollama.

Important constraints:

- Avoid unnecessary heavyweight dependencies.
- Serialize local LLM requests initially.
- Benchmark models before choosing larger ones.
- Prefer lightweight embedding solutions.
- Verify pgvector installation and feasibility on Windows.
- Keep development local-first and cost-conscious.

## 10. Revised Roadmap

> **Replaced** by [MASTER_ROADMAP.md](MASTER_ROADMAP.md). Do not plan from this list. Its phase numbers differ.

- Phase 5 — AI foundation, model benchmarking and tutor MVP. *(Amended: the tutor moves to Phase 8.)*
- Phase 6 — Opportunity management, JD extraction and human review.
- Phase 7 — Resume claims, deterministic gap/readiness engine and planning agent.
- Phase 8 — Hybrid RAG and grounded learning agent.
- Phase 9 — Practice engine and mock interviews.
- Phase 10 — Unified dashboard, security hardening, Docker, CI/CD and deployment.

College placement-cell features, social features and custom coding sandboxes are deferred.

## 11. How I Want You to Work With Me

I am building this project while learning the underlying technologies.

I do not want code generated without understanding its architecture.

Your responsibilities:

1. Inspect the actual code before recommending changes.
2. Distinguish implemented features from planned features.
3. Be critical of architectural decisions.
4. Identify unnecessary complexity and potential overengineering.
5. Explain trade-offs rather than automatically agreeing with my proposals.
6. Preserve completed functionality.
7. Break implementation into small, sequential tasks.
8. Explain what each component does and why it exists.
9. Include testing and acceptance criteria for implementation tasks.
10. Never claim something works without verification.

I prefer concepts-first explanations and step-by-step implementation.

Do not modify code unless I explicitly request implementation.

## 12. Overall Objective

Build Growwise into a technically strong flagship project that demonstrates:

- End-to-end product engineering.
- Backend architecture and reliability.
- Practical agentic AI engineering.
- RAG and evaluation.
- Model integration and optimization.
- Production-minded engineering.
- Ability to understand customer problems and translate them into working AI solutions.

The objective is to build something I can confidently explain, defend, debug, benchmark and demonstrate in FDE and AI Engineer interviews.
