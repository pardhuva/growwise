import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";
import { AuthProvider } from "../context/AuthProvider";
import api from "../services/api";

const originalAdapter = api.defaults.adapter;
const SKILLS = [
  { id: 1, slug: "java", name: "Java" },
  { id: 2, slug: "python", name: "Python" },
  { id: 3, slug: "caching", name: "Caching" },
];

let items;
let report;
let preview;
let assessments;
let requests;
let failWith;

function skill(id, overrides = {}) {
  return {
    skill_id: id,
    skill_name: SKILLS.find((s) => s.id === id).name,
    status: "unverified",
    proficiency_band: "untested",
    proficiency_score: null,
    is_provisional: false,
    confidence_level: "none",
    freshness_status: "fresh",
    ...overrides,
  };
}

function item(id, overrides = {}) {
  return {
    requirement_id: id,
    kind: "skill",
    importance: "required",
    text: `Requirement ${id}`,
    skill_match: "all",
    status: "unmapped",
    counts_towards_readiness: true,
    skills: [],
    ...overrides,
  };
}

const NONE = { met: 0, gap: 0, unverified: 0, unmapped: 0 };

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
  const failure = failWith?.(key, body);
  if (failure) return reply(failure.status, { detail: failure.detail });

  if (key.startsWith("put /opportunities/7/requirements/")) {
    const id = Number(config.url.split("/").pop());
    items = items.map((row) =>
      row.requirement_id === id
        ? { ...row, ...body, skills: body.skill_ids.map((s) => skill(s)) }
        : row
    );
    return reply(200, {});
  }
  if (key.startsWith("delete /opportunities/7/requirements/")) {
    const id = Number(config.url.split("/").pop());
    items = items.filter((row) => row.requirement_id !== id);
    return reply(204, "");
  }
  switch (key) {
    case "get /auth/me":
      return reply(200, { id: 1, name: "Asha", email: "asha@example.com" });
    case "get /opportunities/7":
      return reply(200, {
        id: 7,
        title: "Engineer",
        company_name: "Acme",
        job_description: "Build APIs",
        application_deadline: null,
        job_url: null,
        created_at: "2026-12-16T10:00:00Z",
        updated_at: "2026-12-16T10:00:00Z",
      });
    case "get /skills":
      return reply(200, SKILLS);
    case "get /opportunities/7/suggestions":
      return reply(200, { is_enabled: false, run: null });
    case "get /opportunities/7/gap-report":
      return reply(200, { ...report, items });
    case "get /opportunities/7/plan":
      return reply(200, {
        has_requirements: false,
        steps: [],
        skills_to_assess: [],
        uncovered_requirements: [],
      });
    case "get /opportunities/7/assessments/preview":
      return reply(200, preview);
    case "post /opportunities/7/requirements":
      items = [...items, item(50 + items.length, body)];
      return reply(201, {});
    case "post /opportunities/7/assessments":
      return reply(201, { id: 31 });
    case "get /assessments":
      return reply(200, assessments);
    case "get /assessments/31":
      return reply(200, {
        id: 31,
        focus_label: "Engineer at Acme",
        career_field_name: null,
        technology_path_name: null,
        attempt_number: 1,
        experience_level: "beginner",
        status: "in_progress",
        total_questions: 1,
        repeated_questions_count: 0,
        questions: [
          {
            id: 1,
            order_index: 1,
            skill_scope: "opportunity",
            skill_name: "Python",
            topic_name: "Basics",
            difficulty: "beginner",
            question_type: "objective",
            prompt: "What is a list?",
            options: null,
          },
        ],
      });
    default:
      return reply(404, { detail: `No fake for ${key}` });
  }
}

async function openJob() {
  render(
    <MemoryRouter initialEntries={["/opportunities/7"]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>
  );
  await screen.findByRole("heading", { name: "Your Readiness" });
}

const rows = () =>
  within(screen.getByRole("list", { name: "Requirements" }))
    .getAllByRole("listitem")
    .map((row) => row.textContent);

beforeEach(() => {
  items = [];
  report = {
    opportunity_id: 7,
    coverage_percentage: null,
    readiness_percentage: null,
    minimum_coverage_for_readiness: 50,
    required: NONE,
    preferred: NONE,
  };
  preview = { total_questions: 0, skills: [] };
  assessments = [];
  requests = [];
  failWith = null;
  api.defaults.adapter = fakeApi;
});

afterEach(() => {
  api.defaults.adapter = originalAdapter;
});

describe("Readiness", () => {
  it("makes no claim for a job without requirements", async () => {
    await openJob();
    expect(screen.getByText(/add what this job asks for/i)).toBeInTheDocument();
    expect(screen.queryByText("Verified So Far")).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /start assessment/i })
    ).not.toBeInTheDocument();
  });

  it("shows coverage but withholds readiness when evidence is thin", async () => {
    report.coverage_percentage = 33.3;
    await openJob();
    expect(screen.getByText("33.3%")).toBeInTheDocument();
    expect(screen.getByText("Not enough evidence")).toBeInTheDocument();
    expect(screen.getByText(/once 50% of the job is verified/i)).toBeInTheDocument();
  });

  it("shows zero readiness as zero, never as a selection chance", async () => {
    report.coverage_percentage = 100;
    report.readiness_percentage = 0;
    report.required = { ...NONE, gap: 2 };
    await openJob();
    expect(screen.getByText("0%")).toBeInTheDocument();
    expect(
      screen.getByText(/not your chance of being selected/i)
    ).toBeInTheDocument();
    const required = screen.getByRole("row", { name: /^required/i });
    expect(
      within(required)
        .getAllByRole("cell")
        .map((cell) => cell.textContent)
    ).toEqual(["0", "2", "0", "0"]);
  });

  it("explains every requirement in words", async () => {
    items = [
      item(1, {
        text: "Python or Java",
        status: "met",
        skill_match: "any",
        skills: [
          skill(2, {
            proficiency_band: "strong",
            proficiency_score: 90,
            freshness_status: "stale",
          }),
          skill(1),
        ],
      }),
      item(2, { text: "COBOL", importance: "preferred" }),
      item(3, {
        text: "B.Tech",
        kind: "qualification",
        counts_towards_readiness: false,
      }),
    ];
    await openJob();
    const [first, second, third] = rows();
    expect(first).toContain("Met");
    expect(first).toContain(
      "Any one of: Python: strong 90% (older evidence) · Java: untested"
    );
    expect(second).toContain("Not covered by Growwise");
    expect(second).toContain("Preferred");
    expect(third).toContain("Check this yourself");
  });

  it("judges each skill of a group by itself", async () => {
    items = [
      item(1, {
        text: "Python and Java",
        status: "gap",
        skills: [
          skill(2, { status: "met", proficiency_band: "strong", proficiency_score: 90 }),
          skill(1, { status: "gap", proficiency_band: "weak", proficiency_score: 20 }),
        ],
      }),
    ];
    await openJob();
    const list = screen.getByRole("list", { name: "Skills in Python and Java" });
    const [python, java] = within(list).getAllByRole("listitem");
    expect(python).toHaveTextContent(/^Met Python/);
    expect(java).toHaveTextContent(/^Gap Java/);
  });

  it("does not count work that only mentions a skill", async () => {
    items = [
      item(1, {
        text: "Build services on Java",
        kind: "responsibility",
        skills: [skill(1, { status: "met", proficiency_band: "strong" })],
      }),
    ];
    await openJob();
    const [row] = rows();
    expect(row).toContain("Cannot be checked");
    expect(row).toContain("Mentions Java");
    expect(row).toContain("never counts as met");
  });
});

describe("Requirements", () => {
  it("adds one and lets the server link skills", async () => {
    await openJob();
    const text = screen.getByLabelText("Requirement");
    await userEvent.type(text, "  Know Python ");
    await userEvent.selectOptions(screen.getByLabelText("Importance"), "preferred");
    await userEvent.click(screen.getByRole("button", { name: "Add" }));

    await waitFor(() => expect(rows()).toHaveLength(1));
    expect(requests).toEqual([
      {
        key: "post /opportunities/7/requirements",
        body: { text: "Know Python", kind: "skill", importance: "preferred" },
      },
    ]);
    expect(text).toHaveValue("");
  });

  it("rejects an empty one and shows the server's reason for others", async () => {
    await openJob();
    await userEvent.click(screen.getByRole("button", { name: "Add" }));
    expect(screen.getByRole("alert")).toHaveTextContent(/enter what the job/i);
    expect(requests).toEqual([]);

    failWith = (key) =>
      key.startsWith("post") && {
        status: 409,
        detail: "This opportunity already has that requirement",
      };
    await userEvent.type(screen.getByLabelText("Requirement"), "Python");
    await userEvent.click(screen.getByRole("button", { name: "Add" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/already has/i);
    expect(screen.getByLabelText("Requirement")).toHaveValue("Python");
  });

  it("edits linked skills", async () => {
    items = [item(1, { text: "Know things", skills: [skill(1)] })];
    await openJob();
    await userEvent.click(screen.getByRole("button", { name: "Edit Know things" }));

    expect(screen.queryByLabelText("How many are needed?")).not.toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText("Linked Skills"), "Python");
    await userEvent.selectOptions(screen.getByLabelText("Linked Skills"), "Caching");
    await userEvent.click(screen.getByRole("button", { name: "Remove Java" }));
    await userEvent.selectOptions(
      screen.getByLabelText("How many are needed?"),
      "any"
    );
    await userEvent.click(screen.getByRole("button", { name: "Save Requirement" }));

    expect(
      await screen.findByRole("button", { name: "Edit Know things" })
    ).toBeInTheDocument();
    expect(requests[0]).toEqual({
      key: "put /opportunities/7/requirements/1",
      body: {
        text: "Know things",
        kind: "skill",
        importance: "required",
        skill_match: "any",
        skill_ids: [2, 3],
      },
    });
  });

  it("sends no skills for a qualification", async () => {
    items = [item(1, { text: "Degree", skills: [skill(1)] })];
    await openJob();
    await userEvent.click(screen.getByRole("button", { name: "Edit Degree" }));
    await userEvent.selectOptions(screen.getByLabelText("Type"), "qualification");
    expect(screen.queryByLabelText("Linked Skills")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Save Requirement" }));
    await waitFor(() => expect(requests).toHaveLength(1));
    expect(requests[0].body.skill_ids).toEqual([]);
  });

  it("removes one, even if it is already gone on the server", async () => {
    items = [item(1), item(2)];
    await openJob();
    await userEvent.click(
      screen.getByRole("button", { name: "Remove Requirement 1" })
    );
    await waitFor(() => expect(rows()).toHaveLength(1));

    failWith = (key) => {
      if (!key.startsWith("delete")) return null;
      items = [];
      return { status: 404, detail: "Requirement not found" };
    };
    await userEvent.click(
      screen.getByRole("button", { name: "Remove Requirement 2" })
    );
    expect(await screen.findByText(/add what this job asks/i)).toBeInTheDocument();
    await waitFor(() =>
      expect(
        screen.queryByRole("list", { name: "Requirements" })
      ).not.toBeInTheDocument()
    );
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("recovers from a failed load", async () => {
    failWith = (key) =>
      key.endsWith("gap-report") && { status: 500, detail: "Server problem" };
    render(
      <MemoryRouter initialEntries={["/opportunities/7"]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    );
    const reload = await screen.findByRole("button", { name: "Reload" });
    failWith = null;
    await userEvent.click(reload);
    expect(
      await screen.findByRole("heading", { name: "Your Readiness" })
    ).toBeInTheDocument();
  });
});

describe("Targeted assessment", () => {
  const plan = (overrides) => ({
    skill_id: 2,
    skill_name: "Python",
    importance: "required",
    status: "unverified",
    decision: "included",
    planned_questions: 3,
    can_reach_level: true,
    new_questions_left: 6,
    ...overrides,
  });

  it("warns that a retake uses up new questions", async () => {
    preview = { total_questions: 3, skills: [plan({ status: "gap" })] };
    await openJob();
    expect(await screen.findByText(/study first/i)).toHaveTextContent(
      "Python has 6 new questions left."
    );
  });

  it("explains the plan and starts it", async () => {
    preview = {
      total_questions: 5,
      skills: [
        plan(),
        plan({ skill_id: 3, skill_name: "Caching", can_reach_level: false }),
        plan({ skill_id: 1, skill_name: "Java", decision: "already_met" }),
      ],
    };
    await openJob();
    expect(
      screen.getByText(/5 new questions on Python, Caching/)
    ).toBeInTheDocument();
    expect(screen.getByText(/too few questions.*Caching yet/)).toBeInTheDocument();
    expect(screen.getByText(/Java: already met/)).toBeInTheDocument();

    document.documentElement.scrollTop = 500;
    await userEvent.click(screen.getByRole("button", { name: /start assessment/i }));
    // The assessment page names the job, not a missing career track.
    expect(
      await screen.findByRole("heading", { name: "Engineer at Acme" })
    ).toBeInTheDocument();
    expect(screen.getByText("Python")).toBeInTheDocument();
    expect(document.body).not.toHaveTextContent("null");
    expect(document.documentElement.scrollTop).toBe(0);
  });

  it("does not offer to start when nothing is left to ask", async () => {
    preview = {
      total_questions: 0,
      skills: [plan({ decision: "no_new_questions", planned_questions: 0 })],
    };
    await openJob();
    expect(screen.getByText(/nothing new to assess/i)).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /start assessment/i })
    ).not.toBeInTheDocument();
  });

  it("offers to resume or replace an unfinished one", async () => {
    preview = { total_questions: 3, skills: [plan()] };
    assessments = [
      { id: 30, opportunity_id: 8, status: "in_progress" },
      { id: 29, opportunity_id: 7, status: "in_progress" },
    ];
    failWith = (key, body) =>
      key === "post /opportunities/7/assessments" &&
      !body.force_new && { status: 409, detail: "In progress" };
    await openJob();
    await userEvent.click(screen.getByRole("button", { name: /start assessment/i }));

    expect(await screen.findByRole("link", { name: "Resume It" })).toHaveAttribute(
      "href",
      "/assessments/29"
    );
    await userEvent.click(screen.getByRole("button", { name: /start fresh/i }));
    expect(
      await screen.findByRole("heading", { name: "Engineer at Acme" })
    ).toBeInTheDocument();
    expect(requests.at(-1).body).toEqual({ force_new: true });
  });

  it("renders OpportunityDetailPage without duplicate React key warnings", async () => {
    const errorSpy = vi.spyOn(console, "error").mockImplementation(() => {});
    try {
      await openJob();
      const keyWarnings = errorSpy.mock.calls.filter((args) =>
        args.some((part) => String(part).includes("same key"))
      );
      expect(keyWarnings).toHaveLength(0);
    } finally {
      errorSpy.mockRestore();
    }
  });
});
