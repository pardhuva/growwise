import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { AppRoutes } from "../App";
import { AuthProvider } from "../context/AuthProvider";
import api from "../services/api";

const originalAdapter = api.defaults.adapter;
const CHECK = "post /opportunities/7/resume-check";

let replies;
let requests;

beforeEach(() => {
  requests = [];
  replies = {
    "get /auth/me": [200, { id: 1, name: "Asha", email: "asha@example.com" }],
    "get /opportunities": [
      200,
      { items: [{ id: 7, title: "Engineer", company_name: "Acme" }], total: 1 },
    ],
  };
  api.defaults.adapter = async (config) => {
    const key = `${config.method} ${config.url}`;
    requests.push({ key, body: config.data && JSON.parse(config.data) });
    const [status, data] = replies[key] ?? [404, { detail: `No reply: ${key}` }];
    const response = { data, status, statusText: "", headers: {}, config };
    if (status < 400) return response;
    throw Object.assign(new Error(`HTTP ${status}`), { config, response });
  };
});

afterEach(() => {
  api.defaults.adapter = originalAdapter;
});

const skill = (skill_id, skill_name, overrides) => ({
  skill_id,
  skill_name,
  in_resume: true,
  importance: "required",
  is_alternative: false,
  status: "met",
  ...overrides,
});

const check = async () => {
  const user = userEvent.setup();
  render(
    <MemoryRouter initialEntries={["/resume"]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>
  );
  await user.selectOptions(await screen.findByLabelText("Job"), "Engineer at Acme");
  const button = screen.getByRole("button", { name: "Check Resume" });
  expect(button).toBeDisabled();
  await user.type(screen.getByLabelText("Resume Text"), "I use Java");
  await user.click(button);
};

describe("Resume check", () => {
  it("tells a claim apart from a skill that was shown", async () => {
    replies[CHECK] = [
      200,
      {
        skills: [
          skill(1, "Java", { status: "gap" }),
          skill(2, "Git", { in_resume: false, importance: "preferred" }),
          skill(3, "Docker", { importance: null, status: "unverified" }),
        ],
        uncovered_requirements: ["Know COBOL"],
      },
    ];
    await check();
    const result = within(
      await screen.findByRole("region", { name: "Your Resume and This Job" })
    );
    expect(requests.at(-1)).toEqual({ key: CHECK, body: { text: "I use Java" } });
    expect(result.getByText(/Your resume names 1 of 2/)).toBeInTheDocument();
    const row = (name) => result.getByText(name).closest("li");
    expect(row("Java")).toHaveTextContent("your results show a gap");
    expect(row("Git")).toHaveTextContent("your resume does not name it");
    expect(row("Docker")).toHaveTextContent("you have not shown it here yet");
    expect(row("Docker")).not.toHaveTextContent("Required");
    expect(result.getByText("Know COBOL")).toBeInTheDocument();
    expect(screen.getByText(/Your text is not saved/)).toBeInTheDocument();
  });

  it("sends the student to the job when it has no requirements", async () => {
    replies[CHECK] = [200, { skills: [], uncovered_requirements: [] }];
    await check();
    expect(await screen.findByRole("link", { name: "Add them first" })).toHaveAttribute(
      "href",
      "/opportunities/7"
    );
  });

  it("keeps the text when the check fails", async () => {
    replies[CHECK] = [500, { detail: "Server problem" }];
    await check();
    expect(await screen.findByRole("alert")).toHaveTextContent("Server problem");
    expect(screen.getByLabelText("Resume Text")).toHaveValue("I use Java");
  });
});
