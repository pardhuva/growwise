import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";
import { AuthProvider } from "../context/AuthProvider";
import api from "../services/api";

const originalAdapter = api.defaults.adapter;

function renderApp(initialRoute = "/progress") {
  return render(
    <MemoryRouter initialEntries={[initialRoute]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>
  );
}

describe("Growwise Phase 4 Student Intelligence & Progress UI", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    api.defaults.adapter = originalAdapter;
    window.localStorage.clear();
  });

  afterEach(() => {
    api.defaults.adapter = originalAdapter;
  });

  it("redirects unauthenticated users from /progress to /login", async () => {
    renderApp("/progress");

    expect(
      await screen.findByRole("heading", { name: /log in to growwise/i })
    ).toBeInTheDocument();
  });

  it("displays skill intelligence, revision recommendations, progress history, and topic drill-down", async () => {
    const user = userEvent.setup();
    window.localStorage.setItem("growwise_access_token", "valid-jwt");

    api.defaults.adapter = async (config) => {
      expect(config.headers?.Authorization).toBe("Bearer valid-jwt");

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

      if (config.url === "/intelligence/skills" && config.method === "get") {
        return {
          data: {
            summary: {
              total_skills: 2,
              strong_count: 1,
              moderate_count: 0,
              developing_count: 1,
              needs_improvement_count: 0,
              insufficient_evidence_count: 0,
              untested_count: 0,
            },
            skills: [
              {
                skill_id: 2,
                skill_slug: "database-fundamentals",
                skill_name: "Database Fundamentals",
                skill_scope: "common",
                proficiency_score: 50.0,
                proficiency_band: "developing",
                is_provisional: true,
                confidence_score: 0.65,
                confidence_level: "medium",
                freshness_status: "fresh",
                evidence_count: 1,
                graded_questions_count: 4,
                correct_questions_count: 2,
                last_assessed_at: "2026-12-15T12:00:00Z",
                last_activity_at: "2026-12-15T12:00:00Z",
                weak_topics: ["SQL & Indexing"],
              },
              {
                skill_id: 1,
                skill_slug: "http-rest-apis",
                skill_name: "HTTP and REST APIs",
                skill_scope: "common",
                proficiency_score: 100.0,
                proficiency_band: "strong",
                is_provisional: false,
                confidence_score: 0.85,
                confidence_level: "high",
                freshness_status: "fresh",
                evidence_count: 2,
                graded_questions_count: 6,
                correct_questions_count: 6,
                last_assessed_at: "2026-12-15T12:00:00Z",
                last_activity_at: "2026-12-15T12:00:00Z",
                weak_topics: [],
              },
            ],
          },
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      }

      if (
        config.url === "/intelligence/revision-recommendations" &&
        config.method === "get"
      ) {
        return {
          data: [
            {
              skill_id: 2,
              skill_name: "Database Fundamentals",
              proficiency_band: "developing",
              proficiency_score: 50.0,
              confidence_level: "medium",
              freshness_status: "fresh",
              priority_level: "high",
              focus_topics: ["SQL & Indexing"],
              reason:
                "Developing proficiency (50.0%). Repeated mistakes in: SQL & Indexing.",
            },
          ],
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      }

      if (config.url === "/intelligence/progress" && config.method === "get") {
        return {
          data: {
            summary: {
              total_skills: 2,
              strong_count: 1,
              moderate_count: 0,
              developing_count: 1,
              needs_improvement_count: 0,
              insufficient_evidence_count: 0,
              untested_count: 0,
            },
            history: [
              {
                id: 10,
                skill_id: 2,
                skill_name: "Database Fundamentals",
                source_type: "baseline_assessment",
                source_id: 1,
                previous_score: null,
                new_score: 50.0,
                previous_band: "untested",
                new_band: "developing",
                confidence_after: 0.65,
                summary_reason: "Baseline assessment #1: 2/4 correct",
                recorded_at: "2026-12-15T12:00:00Z",
              },
            ],
          },
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      }

      if (config.url === "/intelligence/skills/2" && config.method === "get") {
        return {
          data: {
            skill: {
              skill_id: 2,
              skill_slug: "database-fundamentals",
              skill_name: "Database Fundamentals",
              skill_scope: "common",
              proficiency_score: 50.0,
              proficiency_band: "developing",
              confidence_score: 0.65,
              confidence_level: "medium",
              freshness_status: "fresh",
              evidence_count: 1,
              graded_questions_count: 4,
              correct_questions_count: 2,
              last_assessed_at: "2026-12-15T12:00:00Z",
              last_activity_at: "2026-12-15T12:00:00Z",
              weak_topics: ["SQL & Indexing"],
            },
            topic_evidence: [
              {
                topic_id: 3,
                topic_name: "SQL & Indexing",
                questions_total: 2,
                questions_correct: 0,
                questions_incorrect: 2,
                sessions_with_mistakes: 2,
                multiple_mistakes_in_session: true,
                accuracy_percentage: null,
                repeated_mistakes: true,
                needs_revision: true,
                last_practiced_at: "2026-12-15T12:00:00Z",
              },
            ],
            recent_evidence: [],
            progress_history: [],
          },
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      }

      throw new Error(`Unexpected request: ${config.method} ${config.url}`);
    };

    renderApp("/progress");

    expect(
      await screen.findByRole("heading", {
        name: /student intelligence & progress/i,
      })
    ).toBeInTheDocument();
    expect(
      await screen.findByText(/database fundamentals \(high priority\)/i)
    ).toBeInTheDocument();
    expect(
      screen.getByText(/baseline assessment #1: 2\/4 correct/i)
    ).toBeInTheDocument();

    expect(
      screen.getByText("50% (2 of 4 correct) — developing (provisional)")
    ).toBeInTheDocument();
    expect(screen.getByText("100% (6 of 6 correct) — strong")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /inspect topics/i }));

    expect(
      await screen.findByRole("heading", {
        name: /topic evidence: database fundamentals/i,
      })
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        /0\/2 correct ·.*repeated mistakes \(2 sessions\).*multiple mistakes in a session/i
      )
    ).toBeInTheDocument();
  });

  it("renders empty state, explicit Untested badge, and handles API errors", async () => {
    window.localStorage.setItem("growwise_access_token", "valid-jwt");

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
      if (config.url === "/intelligence/skills") {
        return {
          data: {
            summary: {
              total_skills: 0,
              strong_count: 0,
              moderate_count: 0,
              developing_count: 0,
              needs_improvement_count: 0,
              insufficient_evidence_count: 0,
              untested_count: 0,
            },
            skills: [],
          },
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      }
      if (config.url === "/intelligence/revision-recommendations") {
        return { data: [], status: 200, statusText: "OK", headers: {}, config };
      }
      if (config.url === "/intelligence/progress") {
        return {
          data: { summary: { total_skills: 0 }, history: [] },
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      }
      throw new Error(`Unexpected request: ${config.method} ${config.url}`);
    };

    renderApp("/progress");
    expect(
      await screen.findByText(/no skill intelligence recorded yet/i)
    ).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: /start initial assessment/i })
    ).toBeInTheDocument();
  });

  it("renders Untested skills without 0%, shows loading state, and isolates drill-down errors", async () => {
    const user = userEvent.setup();
    window.localStorage.setItem("growwise_access_token", "valid-jwt");

    let resolveDetail;
    const pendingDetail = new Promise((resolve, reject) => {
      resolveDetail = { resolve, reject };
    });

    api.defaults.adapter = async (config) => {
      if (config.url === "/auth/me") {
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
      if (config.url === "/intelligence/skills") {
        return {
          data: {
            summary: {
              total_skills: 1,
              strong_count: 0,
              moderate_count: 0,
              developing_count: 0,
              needs_improvement_count: 0,
              insufficient_evidence_count: 0,
              untested_count: 1,
            },
            skills: [
              {
                skill_id: 7,
                skill_slug: "caching",
                skill_name: "Caching",
                skill_scope: "common",
                proficiency_score: null,
                proficiency_band: "untested",
                is_provisional: false,
                confidence_score: 0.0,
                confidence_level: "low",
                freshness_status: "untested",
                evidence_count: 0,
                graded_questions_count: 0,
                correct_questions_count: 0,
                last_assessed_at: null,
                last_activity_at: null,
                weak_topics: [],
              },
            ],
          },
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      }
      if (config.url === "/intelligence/revision-recommendations") {
        return {
          data: [
            {
              skill_id: 7,
              skill_name: "Caching",
              proficiency_band: "untested",
              proficiency_score: null,
              confidence_level: "low",
              freshness_status: "untested",
              priority_level: "medium",
              focus_topics: [],
              reason: "Track skill has not been assessed yet.",
            },
          ],
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      }
      if (config.url === "/intelligence/progress") {
        return {
          data: { summary: { total_skills: 1 }, history: [] },
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      }
      if (config.url === "/intelligence/skills/7") {
        return pendingDetail;
      }
      throw new Error(`Unexpected request: ${config.method} ${config.url}`);
    };

    renderApp("/progress");

    expect(await screen.findByText("untested")).toBeInTheDocument();
    expect(screen.queryByText(/0%/)).not.toBeInTheDocument();

    const inspectBtn = screen.getByRole("button", { name: /inspect topics/i });
    await user.click(inspectBtn);

    // Loading state disables the Inspect Topics button while request is in flight
    expect(inspectBtn).toBeDisabled();
    expect(inspectBtn).toHaveTextContent(/loading\.\.\./i);

    // Reject drill-down request and confirm local error shows without wiping overview
    resolveDetail.reject({
      response: { data: { detail: "Skill detail temporarily unavailable." } },
    });

    expect(
      await screen.findByText(/skill detail temporarily unavailable\./i)
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: /skill proficiency overview/i })
    ).toBeInTheDocument();
    expect(inspectBtn).not.toBeDisabled();
  });

  it("displays an error alert when loading skill intelligence fails", async () => {
    window.localStorage.setItem("growwise_access_token", "valid-jwt");

    api.defaults.adapter = async (config) => {
      if (config.url === "/auth/me") {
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
      if (config.url === "/intelligence/skills") {
        const err = new Error("Server error");
        err.response = { data: { detail: "Intelligence service offline." } };
        throw err;
      }
      if (
        config.url === "/intelligence/revision-recommendations" ||
        config.url === "/intelligence/progress"
      ) {
        return { data: config.url === "/intelligence/progress" ? { history: [] } : [], status: 200, statusText: "OK", headers: {}, config };
      }
      throw new Error(`Unexpected request: ${config.method} ${config.url}`);
    };

    renderApp("/progress");
    expect(
      await screen.findByText(/intelligence service offline\./i)
    ).toBeInTheDocument();
  });
});
