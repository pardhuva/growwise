# Growwise

Growwise helps students and fresh graduates prepare for a specific job. A student adds a job, confirms what it asks for, and takes a short assessment. Growwise then shows what is proven, what is a gap and what is still unknown, and helps the student work on it.

**To show it to someone, follow [DEMO.md](DEMO.md).** It runs on a throwaway database, on one computer.

## The student's journey

```text
Register -> add a job -> confirm its requirements -> take an assessment
  -> readiness report and study plan -> four agents -> mock interview feedback
```

| Part | What it does | Who decides |
|---|---|---|
| Assessments and scoring | Grades answers and keeps every result as evidence | Python rules |
| Readiness report | Marks each requirement as met, gap, not verified or not covered | Python rules |
| Study plan and dashboard | Orders the gaps, adds dates, shows the next step | Python rules |
| Resume check | Compares the skills named in pasted text with the job and the results | Python rules |
| Opportunity, Planning and Learning Agents | Explain the job, suggest activities, teach a skill | Rules give the facts, a local AI model writes the text |
| Interview Agent | Asks one question and gives feedback | Checked questions come first. The model judges the key ideas, and rules add up the points |

**AI never changes a score, a level or the readiness.** The page marks every text that AI wrote.

## Built with

FastAPI, SQLAlchemy and PostgreSQL. React and Vite. Ollama with Qwen 2.5 1.5B, on the same computer. There is no paid API, and student data does not leave the computer.

## Start

You need Python 3.11, Node.js 22 and PostgreSQL, and Ollama for the agents. Follow [SETUP.md](SETUP.md) once, then use two terminals from the project folder:

```powershell
cd backend; .\.venv\Scripts\python -m uvicorn app.main:app --reload
```

```powershell
cd frontend; npm run dev
```

Open http://localhost:5173.

## Tests

```powershell
cd backend; .\.venv\Scripts\python -m pytest -q
```

```powershell
cd frontend; npm run lint; npm test; npm run build
```

The backend tests use SQLite in memory and never the database in `.env`. [SETUP.md](SETUP.md) explains the PostgreSQL and browser tests.

## Limits

This is a working first version, not a finished product. It is not deployed.

- **The tutor is often wrong.** On 40 real questions, about half of its answers were correct. It missed its own pass mark: 17 correct of 30 where a checked note covered the question, and 23 were needed. An AI model graded these, and no person has confirmed the grades. The page therefore shows the checked note next to the AI text. Since then it got reference notes on HTTP and FastAPI and checks on its text, and it declines when no note fits. That version has not been through the same test, and the other skills have no reference notes yet.
- **Only 24 interview questions are checked**, 3 for each of 8 skills. An AI model wrote them and compared them with the linked sources. After those, the AI writes the question, and only 13 of 48 such questions were usable in our test.
- **Interview feedback can be too generous.** The model judged 29 of 36 key ideas correctly in one test. With the checked questions it found 68 of 72 ideas in good answers, but also credited 7 of 72 in wrong ones. An AI model wrote those answers. A wrong answer can still get the 2 points for giving a reason and enough detail.
- **The resume check only looks for names of skills.** It reads no files, can miss other spellings, and does not understand sentences such as "I have never used Java".
- **Requirements are entered by hand.** Suggestions from a job description exist, but stay off because they missed the quality bar.
- **The plan cannot be edited**, and tasks cannot be ticked off.
- **The answers to the 150 assessment questions are public** in this repository, so a level proves little outside practice.
- **No password reset, email verification or account deletion yet.** [DEPLOYMENT.md](DEPLOYMENT.md) lists what is missing before real students can use it.

## Documents

| Document | About |
|---|---|
| [DEMO.md](DEMO.md) | A five-minute demo |
| [SETUP.md](SETUP.md) | Installing, testing and settings |
| [ARCHITECTURE.md](ARCHITECTURE.md), [DECISIONS.md](DECISIONS.md) | How it is built, and why |
| [AI_ARCHITECTURE.md](AI_ARCHITECTURE.md) | What AI does, and how well |
| [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md), [API_REFERENCE.md](API_REFERENCE.md) | Tables and routes |
| [DEPLOYMENT.md](DEPLOYMENT.md) | Running it on a server |
| [MASTER_ROADMAP.md](MASTER_ROADMAP.md) | What is done and what comes next |
