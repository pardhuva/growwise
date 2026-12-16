import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it } from "vitest";
import { AppRoutes } from "../App";
import { AuthProvider } from "../context/AuthProvider";
import api from "../services/api";

const originalAdapter = api.defaults.adapter;

const question = (order, draft, options) => ({
  id: 100 + order,
  order_index: order,
  skill_id: 1,
  skill_name: "Python",
  skill_scope: "common",
  topic_id: 1,
  topic_name: "Basics",
  question_type: options ? "mcq" : "objective",
  difficulty: "beginner",
  prompt: `Prompt number ${order}?`,
  options,
  is_repeat: false,
  draft_answer: draft,
});

const CHOICES = [
  { key: "A", text: "list" },
  { key: "B", text: "set" },
];

/** Open a three-question assessment. Returns the requests that change data. */
function openAssessment({ drafts = [null, null, null], failWith = {} } = {}) {
  const sent = [];
  api.defaults.adapter = async (config) => {
    const respond = (data) => ({
      data,
      status: 200,
      statusText: "OK",
      headers: {},
      config,
    });
    if (config.url === "/auth/me") {
      return respond({ id: 1, name: "Asha", email: "asha@example.com" });
    }
    if (config.url === "/assessments/7" && config.method === "get") {
      return respond({
        id: 7,
        focus_label: "Backend Intern at Example Labs",
        experience_level: "beginner",
        attempt_number: 1,
        status: "in_progress",
        total_questions: 3,
        repeated_questions_count: 0,
        questions: [
          question(1, drafts[0], CHOICES),
          question(2, drafts[1], null),
          question(3, drafts[2], CHOICES),
        ],
      });
    }
    if (config.method === "put" || config.method === "post") {
      const action = config.url.split("/").at(-1);
      const answers = Object.fromEntries(
        JSON.parse(config.data).answers.map((item) => [
          item.assessment_question_id,
          item.submitted_answer,
        ])
      );
      sent.push({ action, answers });
      if (failWith[action]) {
        return Promise.reject({
          response: { status: failWith[action], data: { detail: "Refused here" } },
          config,
        });
      }
      return respond({});
    }
    // The results page is not under test here.
    return Promise.reject({ response: { status: 404, data: {} }, config });
  };
  render(
    <MemoryRouter initialEntries={["/assessments/7"]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>
  );
  return sent;
}

describe("Taking an assessment", () => {
  afterEach(() => {
    api.defaults.adapter = originalAdapter;
  });

  it("restores saved answers and continues at the first blank question", async () => {
    const user = userEvent.setup();
    openAssessment({ drafts: ["B", null, "A"] });

    expect(await screen.findByText("Prompt number 2?")).toBeInTheDocument();
    expect(screen.queryByText("Prompt number 1?")).not.toBeInTheDocument();
    expect(screen.getByText(/2 of 3 answered/)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Question 1, answered" }));
    expect(screen.getByRole("radio", { name: "B. set" })).toBeChecked();
  });

  it("saves each answer without submitting anything", async () => {
    const user = userEvent.setup();
    const sent = openAssessment();

    await user.click(await screen.findByRole("radio", { name: "A. list" }));
    expect(await screen.findByText("All answers saved.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Next" }));
    await user.type(screen.getByLabelText("Your answer"), "yield");
    await waitFor(() => expect(sent).toHaveLength(2));

    expect(sent).toEqual([
      { action: "draft-answers", answers: { 101: "A" } },
      { action: "draft-answers", answers: { 102: "yield" } },
    ]);
  });

  it("points out blank questions before anything is submitted", async () => {
    const user = userEvent.setup();
    const sent = openAssessment({ drafts: ["A", null, "B"] });

    await user.click(await screen.findByRole("button", { name: "Review" }));
    expect(screen.getByRole("alert")).toHaveTextContent(
      "1 question is blank. Blank answers count as wrong in your score."
    );
    const answers = screen.getAllByRole("listitem");
    expect(answers.some((item) => within(item).queryByText("Blank"))).toBe(true);
    expect(screen.getByText(/B\. set/)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Go to Blank Question" }));
    await user.type(screen.getByLabelText("Your answer"), "yield{Enter}");
    // Enter moves on. It must never submit the assessment.
    expect(screen.getByText("Prompt number 3?")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Review Answers" }));
    await user.click(screen.getByRole("button", { name: "Submit Assessment" }));
    await waitFor(() => expect(sent.at(-1).action).toBe("submit"));
    expect(sent.at(-1).answers).toEqual({ 101: "A", 102: "yield", 103: "B" });
    expect(sent.filter((request) => request.action === "submit")).toHaveLength(1);
  });

  it("lets the student submit blanks on purpose", async () => {
    const user = userEvent.setup();
    const sent = openAssessment({ drafts: ["A", null, null] });

    await user.click(await screen.findByRole("button", { name: "Review" }));
    await user.click(screen.getByRole("button", { name: "Submit With 2 Blank" }));
    await waitFor(() =>
      expect(sent).toEqual([
        { action: "submit", answers: { 101: "A", 102: null, 103: null } },
      ])
    );
  });

  it("keeps the answers on screen when submitting fails", async () => {
    const user = userEvent.setup();
    openAssessment({ drafts: ["A", "yield", "B"], failWith: { submit: 500 } });

    await user.click(
      await screen.findByRole("button", { name: "Submit Assessment" })
    );
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Submit Assessment" })).toBeEnabled();
    expect(screen.getByText(/yield/)).toBeInTheDocument();
  });

  it("says when answers are not being saved", async () => {
    const user = userEvent.setup();
    openAssessment({ failWith: { "draft-answers": 500 } });
    await user.click(await screen.findByRole("radio", { name: "A. list" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/not saved yet/i);
    expect(screen.queryByText("All answers saved.")).not.toBeInTheDocument();
  });

  it("explains when the assessment was closed elsewhere", async () => {
    const user = userEvent.setup();
    openAssessment({ failWith: { "draft-answers": 409 } });
    await user.click(await screen.findByRole("radio", { name: "A. list" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Refused here");
  });
});
