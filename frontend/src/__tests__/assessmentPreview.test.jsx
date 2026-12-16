import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it } from "vitest";
import { AppRoutes } from "../App";
import { AuthProvider } from "../context/AuthProvider";
import api from "../services/api";

const originalAdapter = api.defaults.adapter;

const responses = {
  "/auth/me": { id: 1, name: "Asha", email: "asha@example.com", is_active: true },
  "/career-fields": [{ id: 1, name: "Backend Engineering" }],
  "/career-fields/1/technology-paths": [{ id: 1, name: "Python + FastAPI" }],
  "/technology-paths/1/skills": { common_skills: [], path_specific_skills: [] },
  "/profiles/me": { career_field_id: 1, technology_path_id: 1 },
  "/assessments": [],
};

/** Render the start page; `preview` receives the requested query parameters. */
function renderStartPage(preview) {
  api.defaults.adapter = async (config) => {
    const data =
      config.url === "/assessments/preview"
        ? await preview(config.params)
        : responses[config.url];
    return { data, status: 200, statusText: "OK", headers: {}, config };
  };
  render(
    <MemoryRouter initialEntries={["/assessments/new"]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>
  );
}

function previewOf(overrides) {
  return {
    total_questions: 12,
    repeated_questions_count: 0,
    targeted_skills_count: 10,
    skills_measured: ["Python", "Caching"],
    skills_with_too_few_questions: [],
    skills_not_covered: [],
    ...overrides,
  };
}

const startButton = () =>
  screen.findByRole("button", { name: /start assessment/i });

describe("Assessment preview before starting", () => {
  afterEach(() => {
    api.defaults.adapter = originalAdapter;
  });

  it("says when every question is new", async () => {
    renderStartPage(() => previewOf());

    expect(
      await screen.findByText("All 12 questions are new to you.")
    ).toBeInTheDocument();
  });

  it("explains when the whole question bank has been seen", async () => {
    renderStartPage(() => previewOf({
        repeated_questions_count: 12,
        skills_measured: [],
        skills_not_covered: ["Python", "Caching"],
      }));

    expect(
      await screen.findByText(/seen every question available.*all 12 are repeats/i)
    ).toBeInTheDocument();
    expect(screen.queryByText(/not in this assessment/i)).not.toBeInTheDocument();
    expect(await startButton()).toBeEnabled();
  });

  it("updates for the chosen length and names skills that do not fit", async () => {
    renderStartPage(({ question_count }) =>
      question_count === 6
        ? previewOf({
            total_questions: 6,
            targeted_skills_count: 7,
            skills_measured: ["Python"],
            skills_with_too_few_questions: ["FastAPI"],
            skills_not_covered: ["Caching"],
          })
        : previewOf()
    );
    await screen.findByText("All 12 questions are new to you.");

    await userEvent.selectOptions(screen.getByLabelText(/assessment length/i), "6");

    expect(
      await screen.findByText("All 6 questions are new to you.")
    ).toBeInTheDocument();
    expect(
      screen.getByText(/get a level for 1 of 7 skills: python\./i)
    ).toBeInTheDocument();
    expect(
      screen.getByText(/too few questions to show a level for fastapi\./i)
    ).toBeInTheDocument();
    expect(
      screen.getByText(/not in this assessment: caching\./i)
    ).toBeInTheDocument();
  });

  it("says when fewer questions are available than requested", async () => {
    renderStartPage(() => previewOf({ total_questions: 9 }));

    expect(
      await screen.findByText(/only 9 questions are available/i)
    ).toBeInTheDocument();
  });

  it("cannot be started until the preview has been shown", async () => {
    let finish;
    renderStartPage(
      () =>
        new Promise((resolve) => {
          finish = () => resolve(previewOf({ repeated_questions_count: 3 }));
        })
    );

    await screen.findByText(/checking for new questions/i);
    expect(await startButton()).toBeDisabled();

    finish();

    expect(
      await screen.findByText(/3 of 12 questions are repeats/i)
    ).toBeInTheDocument();
    expect(await startButton()).toBeEnabled();
  });

  it("still allows starting when the preview fails", async () => {
    renderStartPage(() => Promise.reject(new Error("offline")));

    expect(
      await screen.findByText(/could not check for repeated questions/i)
    ).toBeInTheDocument();
    await waitFor(async () => expect(await startButton()).toBeEnabled());
  });
});
