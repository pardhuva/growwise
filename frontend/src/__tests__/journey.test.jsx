import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { AppRoutes } from "../App";
import ApplicationStatus from "../components/ApplicationStatus";
import PreparationPlan from "../components/PreparationPlan";
import { AuthProvider } from "../context/AuthProvider";
import api from "../services/api";
import { formatStudyTime, localToday } from "../utils/opportunities";

const originalAdapter = api.defaults.adapter;
const JOB = "Engineer at Acme";

let replies;
let requests;

beforeEach(() => {
  requests = [];
  replies = {
    "get /auth/me": [200, { id: 1, name: "Asha", email: "asha@example.com" }],
  };
  api.defaults.adapter = async (config) => {
    const key = `${config.method} ${config.url}`;
    requests.push({
      key,
      params: config.params,
      body: config.data && JSON.parse(config.data),
    });
    const [status, data] = replies[key] ?? [404, { detail: `No reply: ${key}` }];
    const response = { data, status, statusText: "", headers: {}, config };
    if (status < 400) return response;
    throw Object.assign(new Error(`HTTP ${status}`), { config, response });
  };
});

afterEach(() => {
  api.defaults.adapter = originalAdapter;
});

describe("Dashboard", () => {
  const dashboard = (overrides) => ({
    active_opportunities_count: 0,
    opportunities: [],
    skills: { demonstrated: 0, needs_work: 0, not_enough_evidence: 0 },
    completed_assessments_count: 0,
    next_steps: [],
    ...overrides,
  });

  const open = (data, path = "/dashboard") => {
    replies["get /dashboard"] = [200, data];
    render(
      <MemoryRouter initialEntries={[path]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    );
  };

  it.each([
    [{ kind: "complete_profile" }, "Set Up Profile", "/profile"],
    [
      { kind: "resume_assessment", assessment_id: 9, label: "Django" },
      "Resume Assessment",
      "/assessments/9",
    ],
    [{ kind: "add_opportunity" }, "Add Opportunity", "/opportunities/new"],
    [{ kind: "take_first_assessment" }, "Start Assessment", "/assessments/new"],
    [{ kind: "add_requirements", opportunity_id: 7, label: JOB }, "Add Requirements"],
    [
      { kind: "assess_job", opportunity_id: 7, label: JOB, detail: "Java" },
      "Go to Assessment",
      "/opportunities/7#assessment",
    ],
    [
      { kind: "study_skill", opportunity_id: 7, label: JOB, detail: "Java" },
      "Open Plan",
      "/opportunities/7#plan",
    ],
    [
      { kind: "check_yourself", opportunity_id: 7, label: JOB, detail: "COBOL" },
      "Review Requirements",
    ],
    [{ kind: "apply", opportunity_id: 7, label: JOB }, "Open Job"],
  ])("leads to the right page for $kind", async (step, action, to) => {
    open(dashboard({ next_steps: [step] }));
    expect(await screen.findByRole("link", { name: action })).toHaveAttribute(
      "href",
      to ?? "/opportunities/7"
    );
    expect(requests.find(({ key }) => key === "get /dashboard").params).toEqual({
      today: localToday(),
    });
  });

  it("says what it can't confirm instead of advising to apply", async () => {
    const step = { opportunity_id: 7, label: JOB };
    open(
      dashboard({
        next_steps: [
          { ...step, kind: "check_yourself", detail: "Know COBOL" },
          { ...step, opportunity_id: 8, kind: "apply", detail: "Degree" },
          {
            ...step,
            opportunity_id: 9,
            kind: "study_skill",
            detail: "Java",
            can_measure_again: false,
          },
        ],
      })
    );
    expect(await screen.findByText(/can't confirm: Know COBOL/)).toBeInTheDocument();
    expect(screen.getByText(/check these yourself first: Degree/i)).toBeInTheDocument();
    expect(
      screen.getByText(/used every question Growwise has on it/)
    ).toBeInTheDocument();
  });

  it("shows jobs without inventing a readiness figure", async () => {
    const job = {
      id: 7,
      title: "Engineer",
      company_name: "Acme",
      application_deadline: null,
      application_status: "online_assessment",
      coverage_percentage: 20,
      readiness_percentage: null,
      met_count: 1,
      total_count: 5,
      unverified_count: 3,
      unmapped_count: 1,
      state: "not_enough_evidence",
    };
    open(
      dashboard({
        active_opportunities_count: 7,
        opportunities: [job, { ...job, id: 8, readiness_percentage: 50 }],
      }),
      "/a-page-that-does-not-exist"
    );
    const [first, second] = (
      await screen.findAllByText(/1 of 5 skill checks met/)
    ).map((element) => element.closest("li"));
    expect(first).toHaveTextContent("3 not verified yet · 1 not covered by Growwise");
    expect(first).not.toHaveTextContent("Readiness");
    expect(first).toHaveTextContent("Online Assessment");
    expect(second).toHaveTextContent("Readiness 50% of the 20% verified");
    const links = within(first);
    expect(links.getByRole("link", { name: /^AI Workspace for/ })).toHaveAttribute(
      "href",
      "/workspace/7"
    );
    expect(links.getByRole("link", { name: /^Resume Check for/ })).toHaveAttribute(
      "href",
      "/resume/7"
    );
    expect(screen.getByRole("link", { name: "See 5 more" })).toBeInTheDocument();
    expect(screen.getByText(/you are up to date/i)).toBeInTheDocument();
  });

  it("recovers from a failed load", async () => {
    open(null);
    replies["get /dashboard"] = [500, { detail: "Server problem" }];
    const retry = await screen.findByRole("button", { name: "Try Again" });
    replies["get /dashboard"] = [200, dashboard()];
    await userEvent.click(retry);
    expect(await screen.findByText(/not preparing for any job/i)).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });
});

describe("Preparation plan", () => {
  const step = {
    skill_id: 1,
    skill_name: "Java",
    importance: "required",
    proficiency_band: "developing",
    proficiency_score: 50,
    minutes: 360,
    starts_on: "2026-12-16",
    ends_on: "2026-12-21",
    fits: true,
    can_measure_again: true,
    topics: [
      { name: "Threads", needs_revision: true },
      { name: "Classes", needs_revision: false },
    ],
  };
  const plan = {
    has_requirements: true,
    deadline: null,
    daily_minutes: 60,
    uses_default_minutes: true,
    needed_minutes: 360,
    available_minutes: null,
    steps: [step],
    skills_to_assess: [],
    can_assess: false,
    uncovered_requirements: [],
  };

  const open = (overrides) => {
    replies["get /opportunities/7/plan"] = [200, { ...plan, ...overrides }];
    render(
      <MemoryRouter>
        <PreparationPlan opportunityId="7" />
      </MemoryRouter>
    );
  };

  it("lists skills in order with dates, time and weak topics", async () => {
    open();
    const java = (await screen.findByText("Java")).closest("li");
    expect(java).toHaveTextContent("16 Dec 2026 to 21 Dec 2026 · about 6 hours");
    expect(within(java).getByText(/Threads/)).toHaveTextContent("recent mistakes");
    expect(within(java).getByText(/Classes/)).not.toHaveTextContent("mistakes");
    expect(screen.getByText(/because you haven't set a time/)).toBeInTheDocument();
  });

  it("says when there is too little time", async () => {
    open({ available_minutes: 120, steps: [{ ...step, fits: false }] });
    expect(
      await screen.findByText(/needs about 6 hours, but you have about 2 hours/)
    ).toBeInTheDocument();
    expect(screen.getByText("After the deadline")).toBeInTheDocument();
  });

  it("says when studying can't show up as a better level", async () => {
    open({ steps: [{ ...step, can_measure_again: false }] });
    expect(await screen.findByText("No new questions left")).toBeInTheDocument();
    expect(screen.getByText(/stays as it is until more are added/)).toBeInTheDocument();
  });

  it("gives no dates once the deadline has passed", async () => {
    open({ available_minutes: 0, steps: [{ ...step, fits: false }] });
    expect(await screen.findByText(/deadline has passed/)).toBeInTheDocument();
    expect(screen.queryByText(/21 Dec/)).not.toBeInTheDocument();
  });

  it("asks for evidence instead of planning an untested skill", async () => {
    open({
      steps: [],
      skills_to_assess: ["Python"],
      can_assess: true,
      uncovered_requirements: ["Know COBOL"],
    });
    expect(
      await screen.findByText(/Not enough evidence yet on Python/)
    ).toHaveTextContent("Take the assessment above first");
    expect(screen.getByText("Know COBOL")).toBeInTheDocument();
    expect(screen.queryByText(/no skill gaps/i)).not.toBeInTheDocument();
  });

  it("toggles and persists study-plan task completion with progress count", async () => {
    replies["put /opportunities/7/plan/tasks/study%3A2"] = [
      200,
      {
        opportunity_id: 7,
        task_key: "study:2",
        is_completed: true,
        completed_at: "2026-12-16T10:00:00Z",
        completed_tasks_count: 1,
        total_tasks_count: 1,
        progress_percentage: 100.0,
      },
    ];
    open({
      completed_tasks_count: 0,
      total_tasks_count: 1,
      progress_percentage: 0,
      steps: [{ ...step, task_key: "study:2", is_completed: false }],
    });

    const checkbox = await screen.findByRole("checkbox", { name: /Java/i });
    expect(checkbox).not.toBeChecked();
    expect(
      screen.getByText(/Preparation progress: 0 of 1 tasks complete \(0%\)/)
    ).toBeInTheDocument();

    await userEvent.click(checkbox);
    await waitFor(() => expect(checkbox).toBeChecked());
    expect(screen.getByText("Completed")).toBeInTheDocument();
    expect(
      screen.getByText(/Preparation progress: 1 of 1 tasks complete \(100%\)/)
    ).toBeInTheDocument();
    expect(requests.at(-1).key).toBe("put /opportunities/7/plan/tasks/study%3A2");
    expect(requests.at(-1).body).toEqual({ completed: true });
  });
});

describe("Application status", () => {
  it("is saved when changed, and goes back if that fails", async () => {
    const url = "put /opportunities/7/application-status";
    replies[url] = [204, ""];
    render(<ApplicationStatus opportunityId="7" initialStatus="interested" />);
    const select = screen.getByLabelText("Application Status");
    await userEvent.selectOptions(select, "Applied");
    expect(await screen.findByText("Saved.")).toBeInTheDocument();
    expect(requests.at(-1).body).toEqual({ application_status: "applied" });

    replies[url] = [500, { detail: "Server problem" }];
    await userEvent.selectOptions(select, "Interview");
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    await waitFor(() => expect(select).toHaveValue("applied"));
  });
});

it("writes study times plainly", () => {
  expect([45, 60, 90, 120].map(formatStudyTime)).toEqual([
    "45 min",
    "1 hour",
    "1.5 hours",
    "2 hours",
  ]);
});
