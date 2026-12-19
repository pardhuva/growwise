import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import WorkspacePage from "../pages/WorkspacePage";
import api from "../services/api";

const originalAdapter = api.defaults.adapter;
const URL = "/opportunities/7/agents";
const MODEL = "qwen-test";

let jobs;
let workspace;
let requests;
let failWith;

const KEY_POINTS = ["Images are read-only", "Containers run images", "Layers are reused"];

const ANALYSIS = {
  facts: {
    title: "Intern",
    state: "has_gaps",
    coverage_percentage: 50,
    readiness_percentage: null,
    findings: [
      ["Docker", "gap", true, ["Docker"]],
      ["Git or SVN", "unverified", true, ["Git", "SVN"]],
      ["Good timing", "unmapped", true, []],
      ["Any degree", "unmapped", false, []],
    ].map(([text, status, is_checkable, skills], index) => ({
      requirement_id: index + 1,
      text,
      kind: is_checkable ? "skill" : "qualification",
      importance: "required",
      status,
      is_checkable,
      skill_match: "any",
      skills,
    })),
    skills: [
      { skill_id: 1, name: "Docker" },
      { skill_id: 2, name: "Git" },
    ].map((skill) => ({
      ...skill,
      about: null,
      status: "gap",
      topics: ["Basics"],
      needed_for: ["x"],
    })),
  },
  summary: "This job ships software in containers.",
  focus: [{ skill_id: 1, skill_name: "Docker", why_it_matters: "You will build images." }],
};

const PLAN = {
  facts: {
    deadline: "2027-01-10",
    daily_minutes: 60,
    needed_minutes: 600,
    available_minutes: 300,
    steps: [{ skill_id: 1 }],
    skills_to_assess: ["Git"],
    can_assess: true,
    uncovered_requirements: [],
  },
  tasks: [
    {
      priority: 1,
      kind: "assess",
      title: "Take an assessment on Git",
      reason: "Too little evidence.",
      advice: null,
      activities: [],
    },
    {
      priority: 2,
      kind: "study",
      title: "Study Docker",
      skill_id: 1,
      minutes: 600,
      starts_on: "2026-12-16",
      ends_on: "2026-12-25",
      fits: false,
      reason: "A gap.",
      advice: "Go slowly.",
      activities: [{ kind: "build", topic: "Images", text: "Build a small image." }],
    },
  ],
};

const lesson = (question, explanation, basis = null) => ({
  skill_id: 1,
  skill_name: "Docker",
  question,
  sources: [{ title: "About Docker", text: "Images and layers." }],
  explanation,
  basis,
});

const QUESTION = {
  skill_id: 1,
  skill_name: "Docker",
  topic: "Images",
  question: "What is an image?",
};

const FEEDBACK = {
  question_step_id: 4,
  points: KEY_POINTS.map((text, index) => ({ text, is_covered: index === 0 })),
  rubric: [
    {
      criterion: "Key ideas",
      points: 1,
      maximum: 3,
      explanation: "1 of 3 key ideas were found.",
      judged_by: "ai",
    },
    {
      criterion: "Enough detail",
      points: 0,
      maximum: 1,
      explanation: "Write more.",
      judged_by: "rule",
    },
  ],
  strengths: [`Found in your answer: ${KEY_POINTS[0]}`],
  missing_concepts: KEY_POINTS.slice(1),
  advice: "Mention containers first.",
};

const step = (id, agent, action, output, extra = {}) => ({
  id,
  agent,
  action,
  status: "completed",
  error: null,
  model: MODEL,
  input: null,
  output,
  started_at: null,
  finished_at: null,
  ...extra,
});

const waiting = { status: "pending", model: null };

const finishedSteps = () => [
  step(1, "opportunity", "analyse", ANALYSIS),
  step(2, "planning", "plan", PLAN),
  step(3, "learning", "explain", lesson(null, "An image is a template.")),
  step(4, "interview", "ask", QUESTION),
];

const runOf = (steps, status = "completed") => ({
  run: {
    id: 1,
    status,
    created_at: "2026-12-16T10:00:00Z",
    finished_at: null,
    steps,
  },
  is_outdated: false,
});

async function fakeApi(config) {
  const reply = (status, data) => {
    const response = { data, status, statusText: "", headers: {}, config };
    if (status < 400) return response;
    return Promise.reject(
      Object.assign(new Error(`HTTP ${status}`), { config, response })
    );
  };
  const key = `${config.method} ${config.url}`;
  const body = config.data ? JSON.parse(config.data) : undefined;
  if (config.method !== "get") requests.push({ key, body });
  const failure = failWith?.(key);
  if (failure) return reply(failure.status, { detail: failure.detail });

  if (key === "get /teaching/health") {
    return reply(200, {
      status: "available",
      available: true,
      model: MODEL,
      model_available: true,
    });
  }
  if (key === "get /opportunities") return reply(200, { items: jobs });
  if (key === "get /opportunities/7/plan") {
    return reply(200, {
      completed_tasks_count: 0,
      total_tasks_count: 1,
      progress_percentage: 0,
      steps: [{ skill_id: 1, task_key: "study:1", is_completed: false }],
    });
  }
  if (key === `get ${URL}`) return reply(200, structuredClone(workspace));
  if (key === `post ${URL}/runs`) {
    workspace = runOf(
      finishedSteps().map((item) => ({ ...item, ...waiting, output: null })),
      "running"
    );
    return reply(202, workspace.run);
  }
  const added = {
    [`post ${URL}/explanations`]: ["learning", "explain"],
    [`post ${URL}/interview/questions`]: ["interview", "ask"],
    [`post ${URL}/interview/answers`]: ["interview", "evaluate"],
  }[key];
  if (added) {
    const steps = workspace.run.steps;
    steps.push(step(steps.length + 1, ...added, null, { ...waiting, input: body }));
    return reply(202, steps.at(-1));
  }
  throw new Error(`Unexpected request: ${key}`);
}

/** Finish the step that is being worked on, and let the page ask again. */
async function finishLast(changes) {
  Object.assign(workspace.run.steps.at(-1), { status: "completed", model: MODEL }, changes);
  await act(() => vi.advanceTimersByTimeAsync(2000));
}

const card = (name) => screen.findByRole("region", { name });

function renderPage(path = "/workspace/7") {
  render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/workspace/:id?" element={<WorkspacePage />} />
      </Routes>
    </MemoryRouter>
  );
  return userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
}

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  jobs = [{ id: 7, title: "Intern", company_name: "Acme" }];
  workspace = { run: null, is_outdated: false };
  requests = [];
  failWith = undefined;
  api.defaults.adapter = fakeApi;
});

afterEach(() => {
  api.defaults.adapter = originalAdapter;
  vi.useRealTimers();
});

describe("AI Preparation Workspace", () => {
  it("lets the student choose a job and start, and shows each agent", async () => {
    const user = renderPage("/workspace");
    await user.selectOptions(await screen.findByLabelText("Job"), "Intern at Acme");
    expect(requests).toEqual([]);
    await user.click(await screen.findByRole("button", { name: "Start the Agents" }));

    expect(requests[0].key).toBe(`post ${URL}/runs`);
    const agents = within(await screen.findByRole("list", { name: "Agents" }));
    expect(agents.getAllByText("Waiting")).toHaveLength(4);
    expect(screen.getByRole("button", { name: "Working..." })).toBeDisabled();

    const [first, ...others] = finishedSteps();
    workspace.run.steps = [
      first,
      { ...others[0], output: null, status: "running" },
      ...others.slice(1).map((item) => ({ ...item, ...waiting, output: null })),
    ];
    await act(() => vi.advanceTimersByTimeAsync(2000));
    expect(agents.getByText("Done")).toBeInTheDocument();
    expect(agents.getByText("Working...")).toBeInTheDocument();
    // Findings are ready before the other agents, but talking is not.
    expect(await card("What This Job Needs")).toBeInTheDocument();
    expect(screen.queryByText("Mock Interview")).not.toBeInTheDocument();

    workspace = runOf(finishedSteps());
    await act(() => vi.advanceTimersByTimeAsync(2000));
    expect(agents.getAllByText("Done")).toHaveLength(4);
    expect(await card("Mock Interview")).toBeInTheDocument();
  });

  it("separates what Growwise knows from what AI wrote", async () => {
    workspace = runOf(finishedSteps());
    renderPage();
    const findings = within(await card("What This Job Needs"));
    for (const label of [
      "Gap",
      "Not verified yet",
      "Not covered by Growwise",
      "Check it yourself",
    ]) {
      expect(findings.getByText(label)).toBeInTheDocument();
    }
    expect(findings.getByText("Any one of: Git, SVN")).toBeInTheDocument();
    const summary = findings.getByText(ANALYSIS.summary);
    expect(summary.closest(".ai-text")).toHaveTextContent(`Written by AI (${MODEL})`);

    const plan = within(await card("Your Preparation Plan"));
    expect(plan.getByText(/about 5 hours before 10 Jan 2027/)).toBeInTheDocument();
    expect(plan.getByText("After the deadline")).toBeInTheDocument();
    expect(plan.getByText("Study Docker").closest(".ai-text")).toBeNull();
    expect(plan.getByText("Build a small image.").closest(".ai-text")).not.toBeNull();

    const tutor = within(await card("Learn With Your Tutor"));
    expect(tutor.getByText("From Growwise (1)")).toBeInTheDocument();
    expect(tutor.getByText(/Images and layers/).closest(".ai-text")).toBeNull();
  });

  it("answers a follow-up question", async () => {
    workspace = runOf(finishedSteps());
    const user = renderPage();
    const tutor = within(await card("Learn With Your Tutor"));
    await user.type(tutor.getByLabelText("Your Question"), "Why layers?");
    await user.click(tutor.getByRole("button", { name: "Ask the Tutor" }));

    expect(requests).toEqual([
      { key: `post ${URL}/explanations`, body: { skill_id: 1, question: "Why layers?" } },
    ]);
    expect(tutor.getByText("The tutor is writing...")).toBeInTheDocument();
    expect(tutor.getByLabelText("Your Question")).toHaveValue("");
    // One thing at a time, because there is only one model.
    expect(screen.getByRole("button", { name: "Run Again" })).toBeDisabled();

    await finishLast({ output: lesson("Why layers?", "They are reused.") });
    expect(tutor.getByText("They are reused.")).toBeInTheDocument();
    expect(tutor.getByText("You asked about Docker:")).toBeInTheDocument();
  });

  it("says where an answer comes from, and when there is none", async () => {
    const turn = (id, ...output) => step(id, "learning", "explain", lesson(...output));
    workspace = runOf([
      ...finishedSteps(),
      turn(5, "Can images change?", "They are read-only.", "notes"),
      turn(6, "What is BuildKit?", "It builds images.", "general"),
      turn(7, "Who won the match?", null, "refused"),
    ]);
    renderPage();
    const tutor = within(await card("Learn With Your Tutor"));
    const [first, fromNotes, general, refused] = within(
      tutor.getByRole("list", { name: "Explanations" })
    ).getAllByRole("listitem");
    expect(first).not.toHaveTextContent("general knowledge");
    expect(fromNotes).toHaveTextContent("Uses a Growwise note");
    expect(general).toHaveTextContent("It is general knowledge from the AI model");
    expect(refused).toHaveTextContent("does not look like a question about Docker");
    expect(refused).not.toHaveTextContent("Written by AI");
  });

  it("shows the checked note apart from the AI text, and what to look up", async () => {
    const note = {
      title: "Images",
      question: "Can an image change?",
      answer: "No",
      text: "Images are read-only.",
    };
    const answer = (id, extra) =>
      step(id, "learning", "explain", {
        ...lesson("Can images change?", "Yes, with docker amend.", "general"),
        ...extra,
      });
    workspace = runOf([
      ...finishedSteps(),
      answer(5, { note, to_check: ["docker amend"] }),
      // The note stays when the model has no answer.
      { ...answer(6, { note, explanation: null }), status: "partial", error: "timeout" },
      answer(7, { basis: "notes", note, to_check: [] }),
    ]);
    renderPage();
    const tutor = within(await card("Learn With Your Tutor"));
    const [, wrong, failed, close] = within(
      tutor.getByRole("list", { name: "Explanations" })
    ).getAllByRole("listitem");
    const shown = within(wrong).getByRole("region", { name: "Growwise note" });
    expect(shown).toHaveTextContent("Checked Growwise note");
    expect(shown).toHaveTextContent("Images are read-only.");
    expect(shown).not.toHaveTextContent("docker amend");
    expect(wrong).toHaveTextContent("Trust the Growwise note above.");
    expect(wrong).toHaveTextContent("Check before you use it: docker amend.");
    expect(failed).toHaveTextContent("Images are read-only.");
    expect(failed).not.toHaveTextContent("Written by AI");
    expect(close).toHaveTextContent("If they disagree, trust the note.");
    expect(close).not.toHaveTextContent("Check before you use it");
  });

  it("shows reference notes with their source, and what was left out", async () => {
    const reference = {
      title: "PUT in FastAPI",
      text: "Use `PUT` and set the stored item.",
      code: "@app.put(\"/items\")\ndef replace():\n    return 1",
      source_title: "FastAPI documentation",
      source_url: "https://fastapi.tiangolo.com/tutorial/body-updates/",
      found_by: "words",
      score: 0.9,
    };
    const answer = (id, text, basis, extra) =>
      step(id, "learning", "explain", {
        ...lesson("How do I update?", text, basis),
        ...extra,
      });
    workspace = runOf([
      ...finishedSteps(),
      answer(5, "Use `PUT` for it.", "notes", { references: [reference] }),
      answer(6, null, "withheld", {
        references: [reference],
        problem: "POST is not idempotent",
      }),
      answer(7, null, "no_source", { reference_topics: ["Safe HTTP methods"] }),
      answer(8, "Like this:\n```python\nx = 1\nprint(x)\n```", "general", {}),
    ]);
    renderPage();
    const tutor = within(await card("Learn With Your Tutor"));
    const turns = tutor
      .getByRole("list", { name: "Explanations" })
      .querySelectorAll(":scope > li");
    const [, grounded, withheld, missing, coded] = turns;

    const note = within(grounded).getByRole("region", {
      name: "Reference note: PUT in FastAPI",
    });
    expect(note.closest(".ai-text")).toBeNull();
    expect(note.querySelector("pre").textContent).toBe(reference.code);
    expect(note).toHaveTextContent("Found by matching words");
    expect(within(note).getByRole("link")).toHaveAttribute("href", reference.source_url);
    expect(grounded).toHaveTextContent("Written from the reference notes above.");

    expect(withheld).toHaveTextContent("did not pass Growwise's checks");
    expect(withheld).toHaveTextContent("(POST is not idempotent)");
    expect(withheld).toHaveTextContent("Use PUT and set the stored item.");
    expect(withheld).not.toHaveTextContent("Written by AI");

    expect(missing).toHaveTextContent("the tutor does not guess");
    expect(missing).toHaveTextContent("Safe HTTP methods");
    expect(missing).not.toHaveTextContent("Written by AI");

    // Code keeps its lines.
    expect(coded.querySelector("pre").textContent).toBe("x = 1\nprint(x)");
  });

  it("keeps asking until the run itself has ended", async () => {
    // The last agent is done a moment before the server closes the run.
    workspace = runOf(finishedSteps(), "running");
    renderPage();
    expect(await screen.findByRole("button", { name: "Working..." })).toBeDisabled();
    workspace = runOf(finishedSteps());
    await act(() => vi.advanceTimersByTimeAsync(2000));
    expect(screen.getByRole("button", { name: "Run Again" })).toBeEnabled();
  });

  it("judges an interview answer, and asks for another question", async () => {
    workspace = runOf(finishedSteps());
    const user = renderPage();
    const interview = within(await card("Mock Interview"));
    expect(interview.getByRole("heading", { level: 3 })).toHaveTextContent(
      QUESTION.question
    );
    const send = interview.getByRole("button", { name: "Get Feedback" });
    expect(send).toBeDisabled();
    await user.type(interview.getByLabelText("Your Answer"), "A template.");
    await user.click(send);
    expect(requests[0]).toEqual({
      key: `post ${URL}/interview/answers`,
      body: { question_step_id: 4, answer: "A template." },
    });

    await finishLast({ output: FEEDBACK });
    expect(interview.getByText("A template.")).toBeInTheDocument();
    expect(interview.getByText("1 of 3")).toBeInTheDocument();
    expect(interview.getByText(/Write more. \(counted by a rule\)/)).toBeInTheDocument();
    expect(interview.getByText(KEY_POINTS[2])).toBeInTheDocument();
    expect(interview.getByText(FEEDBACK.advice)).toBeInTheDocument();
    expect(interview.getByText(/never changes your skill levels/)).toBeInTheDocument();

    await user.selectOptions(interview.getByLabelText("Skill to Practise"), "Git");
    await user.click(interview.getByRole("button", { name: "Ask Me Another Question" }));
    expect(requests[1].body).toEqual({ skill_id: 2 });
    await finishLast({ output: { ...QUESTION, question: "What is a commit?" } });
    expect(interview.getByText("What is a commit?")).toBeInTheDocument();
    expect(interview.getByText("Earlier questions (1)")).toBeInTheDocument();
  });

  it("shows two activities that the model worded the same", async () => {
    const errors = vi.spyOn(console, "error");
    const steps = finishedSteps();
    const [assess, study] = PLAN.tasks;
    const twice = { ...study, activities: [...study.activities, ...study.activities] };
    steps[1] = step(2, "planning", "plan", { ...PLAN, tasks: [assess, twice] });
    workspace = runOf(steps);
    renderPage();
    expect(await screen.findAllByText("Build a small image.")).toHaveLength(2);
    expect(errors).not.toHaveBeenCalled();
    errors.mockRestore();
  });

  it("says when a question and its key ideas were checked", async () => {
    const source = "https://docs.docker.com/compose/";
    workspace = runOf([
      ...finishedSteps().slice(0, 3),
      step(4, "interview", "ask", { ...QUESTION, source }, { model: null }),
    ]);
    const user = renderPage();
    const interview = within(await card("Mock Interview"));
    expect(interview.getByText("Checked question")).toBeInTheDocument();
    expect(interview.queryByText(/Asked by AI/)).not.toBeInTheDocument();
    await user.type(interview.getByLabelText("Your Answer"), "A template.");
    await user.click(interview.getByRole("button", { name: "Get Feedback" }));
    await finishLast({ output: FEEDBACK });
    expect(interview.getByRole("link", { name: "this source" })).toHaveAttribute(
      "href",
      source
    );
    expect(interview.queryByText(/also written by AI/)).not.toBeInTheDocument();
  });

  it("keeps the answer when it could not be judged", async () => {
    workspace = runOf(finishedSteps());
    const user = renderPage();
    const interview = within(await card("Mock Interview"));
    await user.type(interview.getByLabelText("Your Answer"), "A template.");
    await user.click(interview.getByRole("button", { name: "Get Feedback" }));
    await finishLast({ status: "failed", error: "timeout", model: null });

    expect(interview.getByRole("alert")).toHaveTextContent(
      "The AI model took too long to answer. Your answer was not judged."
    );
    expect(interview.getByLabelText("Your Answer")).toHaveValue("A template.");
    expect(interview.getByRole("button", { name: "Get Feedback" })).toBeEnabled();
  });

  it("shows plainly that the model is down, and keeps the facts", async () => {
    const down = { error: "unavailable", model: null };
    const [analysis, plan, learning, interview] = finishedSteps();
    workspace = runOf(
      [
        { ...analysis, ...down, status: "partial", output: { ...ANALYSIS, summary: null, focus: [] } },
        { ...plan, ...down, status: "partial" },
        { ...learning, ...down, status: "partial", output: lesson(null, null) },
        { ...interview, ...down, status: "failed", output: null },
      ],
      "partial"
    );
    renderPage();
    const agents = within(await screen.findByRole("list", { name: "Agents" }));
    expect(agents.getAllByText("AI part failed")).toHaveLength(3);
    expect(agents.getByText("Failed")).toBeInTheDocument();
    expect(agents.getAllByText(/The AI model is not running/)).toHaveLength(4);

    expect(within(await card("What This Job Needs")).getByText("Gap")).toBeInTheDocument();
    const tutor = within(await card("Learn With Your Tutor"));
    expect(tutor.getByText(/Here is what Growwise itself has/)).toBeInTheDocument();
    const mock = within(await card("Mock Interview"));
    expect(mock.getByRole("alert")).toHaveTextContent("Ask for a question again");
    expect(mock.queryByRole("heading", { level: 3 })).not.toBeInTheDocument();
    expect(mock.getByRole("button", { name: "Ask Me a Question" })).toBeEnabled();
  });

  it("shows an interrupted run, and lets the student start again", async () => {
    const [analysis, plan, ...others] = finishedSteps();
    const stopped = { status: "failed", error: "interrupted", model: null, output: null };
    workspace = runOf(
      [analysis, plan, ...others.map((item) => ({ ...item, ...stopped }))],
      "partial"
    );
    renderPage();
    const agents = within(await screen.findByRole("list", { name: "Agents" }));
    expect(agents.getAllByText("Done")).toHaveLength(2);
    expect(agents.getAllByText("Failed")).toHaveLength(2);
    expect(
      agents.getAllByText(/The server restarted before this was finished/)
    ).toHaveLength(2);
    expect(await card("Your Preparation Plan")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run Again" })).toBeEnabled();
  });

  it("explains why the agents could not start", async () => {
    failWith = (key) =>
      key.startsWith("post") && {
        status: 409,
        detail: "Add the job's requirements first",
      };
    const user = renderPage();
    await user.click(await screen.findByRole("button", { name: "Start the Agents" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Add the job's requirements first"
    );
    expect(screen.getByRole("link", { name: "Open the Job" })).toHaveAttribute(
      "href",
      "/opportunities/7"
    );
  });

  it("says when the facts changed, and helps without any job", async () => {
    workspace = { ...runOf(finishedSteps()), is_outdated: true };
    jobs = [];
    renderPage();
    expect(await screen.findByText(/changed since this run/)).toBeInTheDocument();
    await waitFor(() =>
      expect(screen.getByRole("link", { name: "Add one first" })).toBeInTheDocument()
    );
  });

  it("detects unavailable AI upfront and disables AI-only tutor and interview actions", async () => {
    failWith = (key) =>
      key === "get /teaching/health" && {
        status: 503,
        detail: "Local AI service is unavailable.",
      };
    const [analysis, plan, learning, interview] = finishedSteps();
    const down = { error: "unavailable", model: null };
    workspace = runOf(
      [
        { ...analysis, ...down, status: "partial", output: { ...ANALYSIS, summary: null, focus: [] } },
        { ...plan, ...down, status: "partial" },
        { ...learning, ...down, status: "partial", output: lesson(null, null) },
        { ...interview, ...down, status: "failed", output: null },
      ],
      "partial"
    );
    renderPage();

    expect(
      await screen.findByText(/currently unavailable on this server/i)
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Rebuild Breakdown & Plan" })
    ).toBeEnabled();
    const tutor = within(await card("Learn With Your Tutor"));
    expect(tutor.getByRole("button", { name: "Explain This Skill" })).toBeDisabled();
    const mock = within(await card("Mock Interview"));
    expect(mock.getByRole("button", { name: "Ask Me a Question" })).toBeDisabled();
  });
});
