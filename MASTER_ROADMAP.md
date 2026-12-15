# Growwise — Master Development Roadmap

**Project:** Growwise  
**Category:** AI-Powered Career Learning & Readiness Platform  
**Target Audience:** Engineering students and fresh graduates  
**Initial Learning Track:** Backend Engineer  
**Development Approach:** Milestone-based, zero-cost, local-first development

---

# 1. Product Vision

Growwise is an AI-powered personal learning and career preparation companion.

It helps students understand their current technical abilities, identify knowledge gaps, learn concepts, practise technical skills, evaluate their progress, and prepare for placements and interviews.

Unlike a conventional learning platform that provides the same roadmap to everyone, Growwise should continuously adapt to the learner's demonstrated knowledge and progress.

### Core Learning Cycle

Assess → Plan → Learn → Practise → Evaluate → Adapt

Every major feature should contribute to this cycle.

### Our Product Goals

1. Understand each learner's current technical knowledge.
2. Identify strengths, weaknesses, and knowledge gaps.
3. Provide personalized learning experiences.
4. Teach concepts through an interactive AI tutor.
5. Evaluate actual understanding rather than just task completion.
6. Generate and adapt personalized study plans.
7. Track progress over time.
8. Help students prepare for technical interviews.
9. Recommend useful learning resources.
10. Encourage consistent learning through reminders and lightweight motivation.

---

# 2. Development Principles

We will follow these principles throughout the project.

- Build incrementally instead of generating the entire application at once.
- Understand every important component before integrating it.
- Prefer simple, maintainable architecture over unnecessary complexity.
- Keep deterministic application logic separate from AI-generated responses.
- Use evidence to update student skill profiles.
- Never allow an LLM to independently determine permissions or arbitrary assessment scores.
- Test important business logic.
- Document architectural decisions.
- Avoid paid APIs, subscriptions, and services.
- Optimize for an 8 GB RAM machine without a dedicated GPU.
- Introduce advanced infrastructure only when the application needs it.

---

# 3. Initial Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React + Vite |
| UI | CSS / Tailwind CSS if useful |
| Backend | Python + FastAPI |
| Database | SQLite |
| ORM | SQLAlchemy |
| Validation | Pydantic |
| Authentication | JWT + password hashing |
| Local LLM runtime | Ollama |
| Initial LLM candidate | Qwen 2.5 1.5B |
| Embeddings | Sentence Transformers |
| Embedding model | all-MiniLM-L6-v2 |
| Vector database | FAISS CPU |
| Background scheduling | APScheduler or lightweight worker |
| Backend testing | Pytest |
| Frontend testing | Vitest + React Testing Library |
| Version control | Git + GitHub |

### Future Technologies

These are not mandatory from the beginning.

- PostgreSQL
- Redis
- Celery or another task queue
- Docker
- LangGraph
- Langfuse
- CI/CD
- Cloud deployment
- Monitoring and observability tools

We will introduce each only when there is a concrete engineering reason.

---

# 4. Complete Development Roadmap

## Phase 0 — Environment Setup and Local AI Feasibility

**Objective:** Prepare the development environment and verify that our local AI stack is practical.

### Tasks

- [ ] Create the Growwise project directory.
- [ ] Create README.md.
- [ ] Create PROJECT_OVERVIEW.txt.
- [ ] Create MASTER_ROADMAP.md.
- [ ] Initialize Git.
- [ ] Create .gitignore.
- [ ] Set up Python environment.
- [ ] Set up Node.js and npm.
- [ ] Verify Git and GitHub.
- [ ] Install Ollama.
- [ ] Test the initial Qwen 2.5 1.5B model.
- [ ] Measure CPU inference speed.
- [ ] Observe memory consumption.
- [ ] Test response quality using technical questions.
- [ ] Test whether the machine can run the model alongside basic development tools.
- [ ] Test Sentence Transformers.
- [ ] Test embedding generation.
- [ ] Test FAISS indexing and retrieval.
- [ ] Document hardware limitations and decisions.

### Exit Criteria

We should know:
- Whether local LLM inference is practical.
- Whether the chosen model produces sufficiently useful explanations.
- Whether embeddings and retrieval work.
- Whether the development machine can handle the stack.

If the initial model is unsuitable, evaluate smaller or alternative quantized models before proceeding.

---

## Phase 1 — Project Foundation and Application Architecture

**Objective:** Establish a clean frontend, backend, database, and development workflow.

### Backend

- [ ] Create FastAPI application.
- [ ] Organize routes, services, schemas, models, and configuration.
- [ ] Configure environment variables.
- [ ] Connect SQLite.
- [ ] Configure SQLAlchemy.
- [ ] Create database initialization strategy.
- [ ] Implement health-check endpoint.
- [ ] Add centralized error handling.
- [ ] Configure CORS.
- [ ] Set up logging.

### Frontend

- [ ] Create React + Vite application.
- [ ] Set up routing.
- [ ] Create reusable layout components.
- [ ] Create navigation.
- [ ] Create a basic responsive design system.
- [ ] Configure frontend environment variables.
- [ ] Connect frontend to backend.

### Engineering

- [ ] Add backend tests.
- [ ] Add frontend tests.
- [ ] Document how to run the application locally.
- [ ] Create the first Git commit.

### Exit Criteria

A user can open the frontend, communicate with the backend, and successfully use the health-check endpoint.

---

## Phase 2 — Authentication and Student Profiles

**Objective:** Create the foundation for individual learner accounts.

### Features

- [x] User registration.
- [x] User login.
- [x] Secure password hashing.
- [x] JWT-based authentication.
- [x] Protected API endpoints.
- [x] Logout/session handling. *(Client-side token clearing & 401 session handling; server-side token revocation not yet added.)*
- [x] Student profile creation.
- [x] Profile editing.
- [x] Learning-track selection. *(Career field & technology path selection integrated with Phase 3.)*
- [x] Initial onboarding flow.
- [x] Basic dashboard.

### Student Profile Information

- Name.
- Email.
- Education details (`college`, `degree`, `branch`, `graduation_year`).
- Target role / track (`career_goal`, `career_field_id`, `technology_path_id`).
- Current learning level (`experience_level`).
- *(Deferred: daily available study time and target preparation timeline — planned for Study Planner in Phase 6.)*

Collect only information needed for the product.

### Exit Criteria

A student can register, log in, complete onboarding, and access a personalized dashboard.

---

## Phase 3 — Initial Assessment Engine

**Objective:** Understand what the learner already knows before generating a learning plan.

### Features

- [x] Define Backend Engineer skill categories. *(6 common backend skills + 4 technology paths with path-specific skills.)*
- [x] Define individual topics under each category. *(38 curated topics across 19 skills.)*
- [x] Create a structured question bank. *(57 curated questions seeded idempotently.)*
- [x] Support multiple-choice questions.
- [ ] Support short technical explanations. *(Deterministic `objective` short-answer questions implemented; open-ended explanations deferred.)*
- [x] Support difficulty levels. (`beginner`, `intermediate`, `advanced`)
- [x] Implement assessment sessions.
- [x] Save submitted answers.
- [x] Evaluate objective answers deterministically.
- [ ] Evaluate written explanations using a defined rubric. *(Deferred; no LLM grading in Phase 3.)*
- [x] Calculate skill-level results.
- [ ] Identify strong and weak topics. *(Skill-level gap report & per-question topic reviews implemented; topic-level aggregation deferred to Phase 4.)*
- [x] Generate an initial skill profile. *(Initial skill gap report produced per submitted assessment.)*

### Initial Backend Skill Categories

1. Programming fundamentals.
2. Data structures and algorithms.
3. Object-oriented programming.
4. DBMS and SQL.
5. Operating systems.
6. Computer networks.
7. Backend development.
8. REST APIs.
9. Authentication and security.
10. Databases and caching.
11. System design.
12. Testing and deployment.

### Evidence-Based Skill Intelligence

Each skill should maintain information such as:

- Current estimated proficiency.
- Assessment evidence.
- Confidence in the estimate.
- Last assessed date.
- Areas requiring improvement.

The system should distinguish between demonstrated knowledge and untested knowledge.

### Exit Criteria

A student can complete a baseline assessment and receive a structured report showing their current strengths and weaknesses.

---

## Phase 4 — Student Intelligence and Progress Engine

**Objective:** Maintain an evolving understanding of each student's abilities.

### Features

- [ ] Create a structured skill profile.
- [ ] Track performance by topic.
- [ ] Record assessment history.
- [ ] Record learning activity.
- [ ] Track repeated mistakes.
- [ ] Track improvement over time.
- [ ] Update proficiency using assessment evidence.
- [ ] Track confidence and evidence freshness.
- [ ] Identify topics requiring revision.
- [ ] Generate progress summaries.

### Important Design Principle

Completing a lesson does not automatically mean a student has mastered that topic.

Skill improvement should depend on demonstrated understanding, assessment results, and other meaningful evidence.

### Exit Criteria

The system can show how a learner's technical abilities change over time and explain the evidence behind those changes.

---

## Phase 5 — AI Teaching Engine

**Objective:** Build the core AI-powered learning experience.

### Features

- [ ] Integrate Ollama with FastAPI.
- [ ] Create a dedicated LLM service.
- [ ] Implement prompt templates.
- [ ] Support conversational sessions.
- [ ] Implement an AI tutor interface.
- [ ] Explain concepts according to learner level.
- [ ] Provide examples.
- [ ] Explain concepts step by step.
- [ ] Answer follow-up doubts.
- [ ] Provide practical examples.
- [ ] Ask questions to verify understanding.
- [ ] Give hints when appropriate.
- [ ] Summarize completed lessons.
- [ ] Maintain relevant conversation context.
- [ ] Handle model errors and timeouts.
- [ ] Add response-length and resource controls.

### Teaching Behavior

The tutor should behave like a patient technical instructor.

For example:

If a student struggles with database indexing, it should:
1. Explain the concept simply.
2. Give a practical example.
3. Explain why indexing is useful.
4. Show a query-level example.
5. Ask a short understanding question.
6. Adapt the explanation based on the response.

### Exit Criteria

A student can select a topic, learn through the AI tutor, ask doubts, and complete a short understanding check.

---

## Phase 6 — Assessment and Practice Engine

**Objective:** Verify whether students can actually apply what they learn.

### Features

- [ ] Topic-wise quizzes.
- [ ] Difficulty-based assessments.
- [ ] Technical explanation questions.
- [ ] Scenario-based questions.
- [ ] Practical backend exercises.
- [ ] Answer submission.
- [ ] Deterministic evaluation where possible.
- [ ] Rubric-based evaluation for open-ended answers.
- [ ] Feedback and explanations.
- [ ] Mistake tracking.
- [ ] Topic-wise performance reports.
- [ ] Revision recommendations.
- [ ] Assessment history.

### Practical Examples

- Write an SQL query.
- Explain a REST API design.
- Identify a database normalization issue.
- Debug a simple backend problem.
- Explain JWT authentication.
- Design a simple rate limiter.

### Exit Criteria

A student can practise a topic, submit an answer, receive meaningful feedback, and have the result reflected in their skill profile.

---

## Phase 7 — Personalized Study Planner

**Objective:** Convert assessment results and career goals into an achievable learning schedule.

### Features

- [ ] Generate an initial study roadmap.
- [ ] Prioritize weak topics.
- [ ] Consider target role and preparation deadline.
- [ ] Consider daily available study time.
- [ ] Generate weekly plans.
- [ ] Generate daily tasks.
- [ ] Estimate task duration.
- [ ] Mark tasks as completed.
- [ ] Track pending tasks.
- [ ] Track missed tasks.
- [ ] Reschedule unfinished tasks.
- [ ] Update plans using assessment results.
- [ ] Allow students to edit schedules.
- [ ] Show daily and weekly progress.

### Adaptation Rules

If a student:
- Performs poorly, recommend additional practice.
- Demonstrates mastery, move forward.
- Misses a study session, adjust the schedule.
- Repeatedly struggles, recommend prerequisite concepts.
- Has limited time, prioritize the most important topics.

Major schedule changes should be visible to the learner rather than silently imposed.

### Exit Criteria

A student receives a personalized study plan and can track, complete, and adapt daily learning tasks.

---

## Phase 8 — Reminders and Lightweight Motivation

**Objective:** Help learners maintain consistency without overwhelming them.

### Features

- [ ] Study-session reminders.
- [ ] Pending-task reminders.
- [ ] Missed-session notifications.
- [ ] Configurable reminder timing.
- [ ] Reminder frequency controls.
- [ ] Notification preferences.
- [ ] Daily learning summaries.
- [ ] Weekly progress summaries.
- [ ] Milestone celebrations.
- [ ] Lightweight break activities.

### Break Activities

- Quick CS trivia.
- Technical facts.
- Brain teasers.
- Short coding challenges.
- Quick interview questions.

### Design Principle

Reminders should encourage consistency, not create pressure or guilt.

Avoid building a complex gamification system in the first release.

### Exit Criteria

The learner can configure reminders and receive relevant notifications without excessive repetition.

---

## Phase 9 — Learning Resources and RAG

**Objective:** Allow the AI tutor to use curated technical learning material when answering questions.

### Features

- [ ] Identify reliable learning resources.
- [ ] Create a curated Backend Engineer knowledge collection.
- [ ] Support PDF and text ingestion initially.
- [ ] Extract and clean document content.
- [ ] Split documents into chunks.
- [ ] Generate embeddings.
- [ ] Store embeddings using FAISS.
- [ ] Implement semantic retrieval.
- [ ] Retrieve relevant passages.
- [ ] Pass retrieved context to the LLM.
- [ ] Generate grounded responses.
- [ ] Display relevant source references.
- [ ] Handle questions with insufficient retrieved context.
- [ ] Evaluate retrieval quality.

### RAG Pipeline

Documents → Extraction → Chunking → Embeddings → FAISS → Retrieval → Context Assembly → LLM Response

### Exit Criteria

The tutor can retrieve relevant material from our curated knowledge collection and provide answers with appropriate source references.

---

## Phase 10 — Interview Preparation Engine

**Objective:** Prepare learners for technical interviews using their actual learning history and skill gaps.

### Features

- [ ] Topic-wise interview questions.
- [ ] Difficulty-based questions.
- [ ] Questions based on weak topics.
- [ ] Questions based on completed lessons.
- [ ] Project-based interview questions.
- [ ] Text-based mock interview sessions.
- [ ] Multi-question interview flow.
- [ ] Follow-up questions.
- [ ] Answer evaluation.
- [ ] Feedback using structured rubrics.
- [ ] Strength and weakness reports.
- [ ] Interview history.
- [ ] Personalized improvement recommendations.

### Mock Interview Flow

1. Select interview category.
2. Generate relevant questions.
3. Present one question at a time.
4. Collect the student's answer.
5. Ask relevant follow-up questions.
6. Evaluate the responses.
7. Generate an interview report.
8. Recommend areas to improve.

### Exit Criteria

A student can complete a text-based mock interview and receive structured feedback.

---

## Phase 11 — Dashboard and Unified Student Experience

**Objective:** Bring all modules together into one coherent application.

### Dashboard Features

- [ ] Current skill overview.
- [ ] Overall learning progress.
- [ ] Strongest topics.
- [ ] Weakest topics.
- [ ] Today's study plan.
- [ ] Pending tasks.
- [ ] Recent assessment results.
- [ ] Learning activity.
- [ ] Upcoming reminders.
- [ ] Recommended next activity.
- [ ] Interview readiness overview.

### Navigation

- Dashboard.
- My Skills.
- AI Tutor.
- Practice.
- Study Planner.
- Learning Resources.
- Mock Interviews.
- Progress.
- Profile and Settings.

### Exit Criteria

Students can navigate between all completed modules without disconnected experiences or inconsistent data.

---

## Phase 12 — AI Evaluation, Testing and Reliability

**Objective:** Make the AI-powered system dependable and measurable.

### Backend Testing

- [ ] Unit tests.
- [ ] API integration tests.
- [ ] Authentication tests.
- [ ] Database tests.
- [ ] Assessment scoring tests.
- [ ] Planner logic tests.
- [ ] Error-handling tests.
- [ ] Permission and access-control tests.

### AI Evaluation

- [ ] Create a golden dataset of verified questions and answers.
- [ ] Create evaluation cases for tutor responses.
- [ ] Evaluate answer relevance.
- [ ] Evaluate factual correctness.
- [ ] Evaluate instruction following.
- [ ] Evaluate assessment feedback quality.
- [ ] Evaluate RAG retrieval quality.
- [ ] Run regression evaluations after prompt or model changes.
- [ ] Track model latency.
- [ ] Track failed generations.
- [ ] Handle hallucinations and unsupported claims.

### Reliability and Security

- [ ] Validate all inputs.
- [ ] Protect secrets.
- [ ] Add rate limiting where needed.
- [ ] Handle timeouts.
- [ ] Handle local model unavailability.
- [ ] Prevent unauthorized access to other students' data.
- [ ] Validate uploaded documents.
- [ ] Protect against prompt injection in retrieved documents.
- [ ] Add database backup procedures.
- [ ] Review error messages and logging for sensitive information.

### Exit Criteria

Important application workflows pass tests, and AI behavior can be evaluated against a repeatable test dataset.

---

## Phase 13 — Deployment and Production Readiness

**Objective:** Prepare Growwise for demonstration and real users.

### Tasks

- [ ] Finalize frontend build.
- [ ] Finalize backend configuration.
- [ ] Configure production environment variables.
- [ ] Prepare database migrations.
- [ ] Add structured logging.
- [ ] Add basic monitoring.
- [ ] Configure CI using GitHub Actions.
- [ ] Add automated tests to CI.
- [ ] Add Docker support if useful.
- [ ] Evaluate hosting options.
- [ ] Document deployment.
- [ ] Document local model requirements.
- [ ] Add setup instructions.
- [ ] Create demo accounts or sample data.
- [ ] Record a product demonstration.
- [ ] Complete final architecture documentation.

### Deployment Constraint

Local development and inference should remain zero-cost.

Any public deployment must be evaluated honestly for hosting, storage, compute, and inference limits. We should not promise unlimited free AI usage.

### Exit Criteria

A new developer can follow the documentation to run the project, and we can demonstrate the completed product reliably.

---

# 5. Final Product Workflow

The final application should support this end-to-end journey:

1. A student registers on Growwise.
2. The student selects Backend Engineer as their target role.
3. The student completes onboarding.
4. Growwise conducts a baseline assessment.
5. The system creates an evidence-based skill profile.
6. The system generates a personalized learning roadmap.
7. The student starts learning through the AI tutor.
8. The student practises through exercises and assessments.
9. The system evaluates performance.
10. The skill profile updates based on evidence.
11. The planner adapts upcoming tasks.
12. The student receives relevant reminders.
13. The student accesses curated resources.
14. The student prepares through mock interviews.
15. The dashboard continuously reflects progress and readiness.

This complete feedback loop is the heart of Growwise.

---

# 6. Future Expansion — Not Part of the Initial Release

We should not implement these until the first release is stable.

- Additional learning tracks such as Full Stack, AI/ML, and DevOps.
- Voice-based AI tutoring.
- Voice-based mock interviews.
- Peer-to-peer mock interviews.
- Mentor sessions.
- Resume analysis.
- Job description matching.
- Company-specific placement preparation.
- Advanced learning analytics.
- Mobile application.
- More advanced agent workflows.
- Multi-user scaling and production infrastructure.

These are possible future directions, not commitments for the initial version.

---

# 7. Final Completion Checklist

Use this checklist when auditing the project.

## Product Features

- [ ] Authentication and student profiles.
- [ ] Baseline skill assessment.
- [ ] Evidence-based skill intelligence.
- [ ] AI teaching engine.
- [ ] Assessment and practice engine.
- [ ] Personalized study planner.
- [ ] Adaptive rescheduling.
- [ ] Reminders and notifications.
- [ ] Lightweight motivation activities.
- [ ] Learning resource ingestion.
- [ ] RAG-based retrieval.
- [ ] Text-based mock interviews.
- [ ] Unified student dashboard.
- [ ] Progress tracking.

## Engineering Quality

- [ ] Modular frontend and backend.
- [ ] Database design and migrations.
- [ ] Secure authentication.
- [ ] Input validation.
- [ ] Error handling.
- [ ] Unit and integration tests.
- [ ] AI evaluation dataset.
- [ ] AI regression testing.
- [ ] RAG evaluation.
- [ ] Logging and monitoring.
- [ ] Security checks.
- [ ] Environment-based configuration.
- [ ] CI pipeline.
- [ ] Deployment documentation.

## Product Quality

- [ ] Complete end-to-end student journey.
- [ ] Responsive interface.
- [ ] Consistent user experience.
- [ ] No fake or incomplete features presented as complete.
- [ ] Useful AI feedback.
- [ ] Reliable progress tracking.
- [ ] Clear source attribution for retrieved content.
- [ ] Reproducible setup.
- [ ] Demonstrable working application.

---

# 8. How We Will Execute This Roadmap

We will follow this process for every phase:

1. Understand the phase objective.
2. Break it into small implementation tasks.
3. Discuss the architecture and design.
4. Approve the implementation approach.
5. Implement one component at a time using Antigravity.
6. Review the generated code.
7. Understand the important implementation details.
8. Run the application and tests.
9. Fix bugs before proceeding.
10. Update documentation.
11. Commit the completed work to Git.
12. Mark checklist items complete only after verification.

### Definition of Done

A feature is complete only when:
- Its intended behavior is implemented.
- It works in the application.
- Important edge cases are handled.
- Relevant tests pass.
- Its implementation is understood and documented.
- It has been committed to Git.

Do not mark a feature complete merely because code has been generated.

---

# 9. Our Final Objective

Build Growwise into a complete, working AI-powered career learning platform that demonstrates:

- Full-stack product development.
- Backend engineering.
- Practical LLM integration.
- RAG architecture.
- Evidence-based evaluation.
- Adaptive workflows.
- AI reliability and security.
- Testing and LLMOps.
- Deployment and operational thinking.

The goal is not to use as many technologies as possible.

The goal is to build a genuinely useful product and demonstrate that we understand the engineering decisions behind it.

**Growwise should be a product we can confidently demonstrate, explain, test, and defend in an FDE, Backend, or AI Engineer interview.**