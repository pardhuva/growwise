import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";
import AssessmentQuestion from "../components/AssessmentQuestion";
import { AuthProvider } from "../context/AuthProvider";
import api from "../services/api";

const originalAdapter = api.defaults.adapter;

function renderApp(initialRoute = "/assessments/new") {
  return render(
    <MemoryRouter initialEntries={[initialRoute]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>
  );
}

describe("Growwise Phase 3 Assessment Flow", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    api.defaults.adapter = originalAdapter;
  });

  afterEach(() => {
    api.defaults.adapter = originalAdapter;
  });

  it("redirects unauthenticated users from /assessments/new to /login", async () => {
    renderApp("/assessments/new");

    expect(
      await screen.findByRole("heading", { name: /log in to growwise/i })
    ).toBeInTheDocument();
  });

  it("allows selecting a track, starting an assessment, answering questions, and viewing the skill gap report", async () => {
    const user = userEvent.setup();

    const sampleAssessment = {
      id: 42,
      career_field_id: 1,
      career_field_name: "Backend Engineering",
      technology_path_id: 1,
      technology_path_name: "Python + FastAPI",
      experience_level: "beginner",
      attempt_number: 1,
      status: "in_progress",
      total_questions: 2,
      correct_count: 0,
      score_percentage: null,
      started_at: "2026-12-15T12:00:00Z",
      submitted_at: null,
      repeated_questions_count: 1,
      questions: [
        {
          id: 101,
          order_index: 1,
          skill_id: 1,
          skill_name: "HTTP and REST APIs",
          skill_scope: "common",
          topic_id: 1,
          topic_name: "HTTP Methods & Status Codes",
          question_type: "mcq",
          difficulty: "beginner",
          prompt: "Which HTTP status code indicates resource creation?",
          options: [
            { key: "A", text: "200 OK" },
            { key: "B", text: "201 Created" },
          ],
          is_repeat: true,
        },
        {
          id: 102,
          order_index: 2,
          skill_id: 8,
          skill_name: "FastAPI",
          skill_scope: "path_specific",
          topic_id: 15,
          topic_name: "Dependency Injection",
          question_type: "objective",
          difficulty: "beginner",
          prompt: "Which FastAPI function declares a dependency?",
          options: null,
          is_repeat: false,
        },
      ],
    };

    const sampleResults = {
      assessment: {
        ...sampleAssessment,
        status: "submitted",
        correct_count: 1,
        score_percentage: 50.0,
        submitted_at: "2026-12-15T12:05:00Z",
      },
      skill_results: [
        {
          skill_id: 8,
          skill_name: "FastAPI",
          skill_scope: "path_specific",
          total_questions: 1,
          correct_count: 0,
          score_percentage: null,
          evidence_questions_count: 1,
          evidence_correct_count: 0,
          proficiency_band: "insufficient_evidence",
          is_provisional: false,
          is_gap: false,
        },
        {
          skill_id: 1,
          skill_name: "HTTP and REST APIs",
          skill_scope: "common",
          total_questions: 1,
          correct_count: 1,
          score_percentage: null,
          evidence_questions_count: 0,
          evidence_correct_count: 0,
          proficiency_band: "insufficient_evidence",
          is_provisional: false,
          is_gap: false,
        },
      ],
      skill_gap_report: {
        overall_proficiency_band: "insufficient_evidence",
        common_skills_score: 100.0,
        path_specific_skills_score: 0.0,
        strong_skills: [],
        moderate_skills: [],
        developing_skills: [],
        gap_skills: [],
        insufficient_evidence_skills: ["FastAPI", "HTTP and REST APIs"],
        untested_skills: [],
        recommended_next_steps: [
          "Not enough new answers to show a level for: FastAPI, HTTP and REST APIs.",
        ],
      },
      question_reviews: [
        {
          assessment_question_id: 101,
          order_index: 1,
          skill_name: "HTTP and REST APIs",
          topic_name: "HTTP Methods & Status Codes",
          difficulty: "beginner",
          question_type: "mcq",
          prompt: "Which HTTP status code indicates resource creation?",
          options: sampleAssessment.questions[0].options,
          submitted_answer: "B",
          correct_answer: "B",
          is_correct: true,
          is_repeat: true,
          explanation: "201 Created indicates resource creation.",
        },
        {
          assessment_question_id: 102,
          order_index: 2,
          skill_name: "FastAPI",
          topic_name: "Dependency Injection",
          difficulty: "beginner",
          question_type: "objective",
          prompt: "Which FastAPI function declares a dependency?",
          options: null,
          submitted_answer: "Inject",
          correct_answer: "Depends",
          is_correct: false,
          is_repeat: false,
          explanation: "FastAPI uses Depends().",
        },
      ],
    };

    let submitted = false;

    api.defaults.adapter = async (config) => {

      if (config.url === "/auth/me" && config.method === "get") {
        return {
          data: {
            id: 1,
            name: "Asha Kumar",
            email: "asha@example.com",
            is_active: true,
            created_at: "2026-12-15T10:00:00Z",
          },
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      }
      if (config.url === "/career-fields" && config.method === "get") {
        return {
          data: [
            {
              id: 1,
              slug: "backend-engineering",
              name: "Backend Engineering",
              description: "Server-side APIs",
            },
          ],
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      }
      if (
        config.url === "/career-fields/1/technology-paths" &&
        config.method === "get"
      ) {
        return {
          data: [
            {
              id: 1,
              career_field_id: 1,
              slug: "python-fastapi",
              name: "Python + FastAPI",
              description: "Async Python APIs",
            },
          ],
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      }
      if (config.url === "/technology-paths/1/skills" && config.method === "get") {
        return {
          data: {
            career_field: {
              id: 1,
              slug: "backend-engineering",
              name: "Backend Engineering",
            },
            technology_path: {
              id: 1,
              career_field_id: 1,
              slug: "python-fastapi",
              name: "Python + FastAPI",
            },
            common_skills: [
              {
                id: 1,
                slug: "http-rest-apis",
                name: "HTTP and REST APIs",
                skill_scope: "common",
                topics: [],
              },
            ],
            path_specific_skills: [
              {
                id: 8,
                slug: "fastapi",
                name: "FastAPI",
                skill_scope: "path_specific",
                topics: [],
              },
            ],
          },
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      }
      if (config.url === "/profiles/me" && config.method === "get") {
        return Promise.reject({
          response: { status: 404, data: { detail: "Student profile not found" } },
          config,
        });
      }
      if (config.url === "/assessments/preview" && config.method === "get") {
        return {
          data: {
            total_questions: 2,
            repeated_questions_count: 1,
            targeted_skills_count: 2,
            skills_measured: [],
            skills_with_too_few_questions: [],
            skills_not_covered: [],
          },
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      }
      if (config.url === "/assessments" && config.method === "get") {
        return { data: [], status: 200, statusText: "OK", headers: {}, config };
      }
      if (config.url === "/assessments" && config.method === "post") {
        return {
          data: sampleAssessment,
          status: 201,
          statusText: "Created",
          headers: {},
          config,
        };
      }
      if (config.url === "/assessments/42" && config.method === "get") {
        return {
          data: submitted ? sampleResults.assessment : sampleAssessment,
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      }
      if (config.url === "/assessments/42/draft-answers") {
        return { data: "", status: 204, statusText: "", headers: {}, config };
      }
      if (config.url === "/assessments/42/submit" && config.method === "post") {
        submitted = true;
        return {
          data: sampleResults,
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      }
      if (config.url === "/assessments/42/results" && config.method === "get") {
        return {
          data: sampleResults,
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      }
      throw new Error(`Unexpected request: ${config.method} ${config.url}`);
    };

    renderApp("/assessments/new");

    expect(
      await screen.findByRole("heading", { name: /targeted skills/i })
    ).toBeInTheDocument();
    expect(screen.getByText("HTTP and REST APIs")).toBeInTheDocument();
    expect(screen.getByText("FastAPI")).toBeInTheDocument();

    // Students learn about repeats before starting.
    expect(
      await screen.findByText(/1 of 2 questions are repeats/i)
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /start assessment/i }));

    expect(
      await screen.findByText(
        /which http status code indicates resource creation/i
      )
    ).toBeInTheDocument();

    expect(
      screen.getByText(/1 of 2 questions are repeats, marked "Repeat"/i)
    ).toBeInTheDocument();
    expect(screen.getAllByText("Repeat")).toHaveLength(1);

    await user.click(screen.getByLabelText(/201 Created/i));
    await user.click(screen.getByRole("button", { name: "Next" }));
    await user.type(screen.getByLabelText(/your answer/i), "Inject");
    await user.click(screen.getByRole("button", { name: "Review Answers" }));
    await user.click(
      screen.getByRole("button", { name: /submit assessment/i })
    );

    expect(
      await screen.findByRole("heading", {
        name: /assessment & skill gap report/i,
      })
    ).toBeInTheDocument();
    expect(screen.getByText("50%")).toBeInTheDocument();
    expect(screen.getAllByText("Repeat")).toHaveLength(1);
    // One answer per skill shows a count, never a percentage, band or gap claim.
    // Letters alone mean nothing once options are shuffled.
    expect(screen.getAllByText("B. 201 Created")).toHaveLength(2);
    expect(
      screen.getByText("0 of 1 correct — insufficient evidence")
    ).toBeInTheDocument();
    expect(screen.getByText(/not enough new answers to confirm/i)).toBeInTheDocument();
    expect(screen.queryByText(/no critical skill gaps/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/priority gaps/i)).not.toBeInTheDocument();
    // Only the skill with a blank or repeated question explains itself.
    expect(
      screen.getByText(/this attempt: 1 of 1 correct, 0 counted as new evidence/i)
    ).toBeInTheDocument();
    expect(screen.getAllByText(/counted as new evidence/i)).toHaveLength(1);
    expect(
      screen.getByText(/to show a level for: fastapi/i)
    ).toBeInTheDocument();
  });

  it("explains scoring bands and labels skipped blank questions distinctly", async () => {
    api.defaults.adapter = async (config) => {
      if (config.url === "/auth/me" && config.method === "get") {
        return {
          data: { id: 1, name: "Asha", email: "asha@example.com" },
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      }
      if (config.url === "/assessments/42/results" && config.method === "get") {
        return {
          data: {
            assessment: {
              id: 42,
              attempt_number: 1,
              career_field_name: "Backend Engineering",
              technology_path_name: "Python + FastAPI",
              score_percentage: 33.3,
              correct_count: 1,
              total_questions: 3,
              focus_label: null,
            },
            skill_gap_report: {
              overall_proficiency_band: "needs_improvement",
              common_skills_score: 50.0,
              path_specific_skills_score: 0.0,
              gap_skills: ["HTTP and REST APIs"],
              developing_skills: [],
              moderate_skills: [],
              strong_skills: [],
              insufficient_evidence_skills: [],
              untested_skills: [],
              recommended_next_steps: ["Review HTTP status codes."],
            },
            skill_results: [],
            question_reviews: [
              {
                assessment_question_id: 1,
                order_index: 1,
                skill_name: "HTTP and REST APIs",
                topic_name: "Status Codes",
                difficulty: "beginner",
                question_type: "mcq",
                prompt: "Q1?",
                options: [{ key: "A", text: "200" }],
                submitted_answer: "A",
                correct_answer: "A",
                is_correct: true,
                is_repeat: false,
                explanation: "200 OK.",
              },
              {
                assessment_question_id: 2,
                order_index: 2,
                skill_name: "HTTP and REST APIs",
                topic_name: "Methods",
                difficulty: "beginner",
                question_type: "mcq",
                prompt: "Q2?",
                options: [{ key: "A", text: "PUT" }],
                submitted_answer: "B",
                correct_answer: "A",
                is_correct: false,
                is_repeat: false,
                explanation: "PUT replaces.",
              },
              {
                assessment_question_id: 3,
                order_index: 3,
                skill_name: "FastAPI",
                topic_name: "DI",
                difficulty: "beginner",
                question_type: "objective",
                prompt: "Q3?",
                options: null,
                submitted_answer: null,
                correct_answer: "Depends",
                is_correct: false,
                is_repeat: false,
                explanation: "Depends declares DI.",
              },
            ],
          },
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      }
      throw new Error(`Unexpected request: ${config.method} ${config.url}`);
    };

    renderApp("/assessments/42/results");

    expect(
      await screen.findByText(/overall score counts all 3 questions/i)
    ).toBeInTheDocument();
    expect(screen.getByText("Correct")).toBeInTheDocument();
    expect(screen.getByText("Incorrect")).toBeInTheDocument();
    expect(screen.getByText("Skipped (blank)")).toBeInTheDocument();
    expect(screen.getByText(/depends declares di/i)).toBeInTheDocument();
  });

  it("lets students clear a selected multiple-choice answer back to unanswered", async () => {
    const user = userEvent.setup();
    const question = {
      id: 99,
      order_index: 1,
      skill_name: "HTTP and REST APIs",
      difficulty: "beginner",
      is_repeat: false,
      question_type: "mcq",
      prompt: "Which method is idempotent?",
      options: [
        { key: "A", text: "POST" },
        { key: "B", text: "PUT" },
      ],
    };

    function Harness() {
      const [answer, setAnswer] = useState("");
      return (
        <AssessmentQuestion
          question={question}
          total={1}
          answer={answer}
          takesFocus={false}
          onAnswer={setAnswer}
        />
      );
    }

    render(<Harness />);
    expect(screen.queryByRole("button", { name: /clear answer/i })).not.toBeInTheDocument();

    const optionB = screen.getByRole("radio", { name: /PUT/i });
    await user.click(optionB);
    expect(optionB).toBeChecked();

    await user.click(screen.getByRole("button", { name: /clear answer/i }));
    expect(optionB).not.toBeChecked();
    expect(screen.queryByRole("button", { name: /clear answer/i })).not.toBeInTheDocument();
  });
});
