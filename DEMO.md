# Five-minute demo

This uses a throwaway database file, so your own data is never touched. First do steps 2, 3, 5 and 6 of "First time" in [SETUP.md](SETUP.md). PostgreSQL is not needed for the demo.

## Before the demo

**1. Check that the AI model is there.** The list must show `qwen2.5:1.5b`.

```powershell
ollama list
```

**2. Build the website**, from the project folder.

```powershell
cd frontend; npm run build
```

**3. Open a new terminal in the project folder.** The next commands must all run in this terminal, because the first one points Growwise at the throwaway file instead of your own database.

```powershell
cd backend; $env:DATABASE_URL = "sqlite:///demo.db"
```

**4. Create the tables and the questions.** The command stops if the terminal does not point at a throwaway file.

```powershell
.\.venv\Scripts\python -c "import app.models; from app.db.session import Base, engine; assert engine.dialect.name == 'sqlite'; Base.metadata.create_all(engine)"
```

```powershell
.\.venv\Scripts\python -m app.db.seed_assessment_catalog
```

**5. Start Growwise**, and open http://localhost:8200.

```powershell
.\.venv\Scripts\python -m uvicorn app.server:server --port 8200
```

**6. Prepare a student**, with made-up details:

1. Register and log in.
2. Add a job: `Backend Intern` at `Example Labs`.
3. Add three requirements: `Experience with Docker`, `Comfortable using Git` and `Punctual`.
4. Press **Start Assessment for This Job**. Answer some of the 6 questions wrong on purpose, because the Planning Agent needs a real gap.
5. Run the agents once, as a backup in case the model is slow later. Do not answer the interview question yet, because an answered question comes last in the next run.
6. Keep the laptop from going to sleep. A run stops with "took too long" if it sleeps.

## The demo

| Time | Show | Say |
|---|---|---|
| 0:00 | Dashboard | Students do not know where they stand for a specific job. Growwise shows it with evidence |
| 0:30 | The job, **Your Readiness** | Python rules decide this. Unknown is not shown as weak, and `Punctual` is openly not covered |
| 1:15 | **AI Workspace**, press **Run Again** | Four agents work in order, each on what the one before found. This took 76 seconds on an i5 laptop without a graphics card |
| 1:30 | The agents working | Rules give the facts, and the model only writes text. If one agent fails, the others continue |
| 2:45 | Plan and tutor | Purple is AI and can be wrong. Green is a checked note |
| 3:15 | **Mock Interview**, send the answer below | Checked questions come first. The model judges each key idea, and rules add the points |
| 4:00 | **Resume Check** | A claim on a resume is not proof. No AI, and the text is not saved |
| 4:30 | Limits in [README.md](README.md) | I measured the AI, and I show where it fails |

**An interview answer**, if the question is *Why do teams run their apps in containers?*

> A container holds the app together with everything it needs to run, such as its libraries. Because of that it runs the same way on every machine, for example my laptop and the server. Containers are also isolated from each other.

In one try this got all 3 key ideas. Without the last sentence, a similar answer got 2. An answer about something else got 0.

**A resume text:**

> Deployed two projects with Docker and Java.

## If something goes wrong

| Problem | What to do |
|---|---|
| An agent says the model is not running | Start Ollama. The facts, the plan and the checked interview questions work without it |
| The agents are slow | Show the run from the preparation |
| `No built frontend` | Repeat step 2 |
| `no such table` | Repeat step 4 in the same terminal |

## Questions you may get

- **Why a small local model?** It costs nothing and keeps student data on the computer. The price is quality, so rules make every decision that matters.
- **How do you know how good the AI is?** The questions, right answers and pass marks were fixed before the test. The tutor missed one pass mark, and [AI_ARCHITECTURE.md](AI_ARCHITECTURE.md) says so.
- **Why not let AI score the student?** A small model is easily convinced. In our test it credited 5 key ideas that students had not said.
- **What would you do next?** Have a person review the checked interview questions and the tutor grades, then make the plan editable.

## After the demo

Press Ctrl+C and close that terminal, so that later commands use your own database again. Then delete the file, from the project folder:

```powershell
Remove-Item backend\demo.db
```
