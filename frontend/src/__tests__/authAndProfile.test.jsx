import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";
import { AuthProvider } from "../context/AuthProvider";
import api from "../services/api";

const originalAdapter = api.defaults.adapter;

function renderApp(initialRoute = "/login") {
  return render(
    <MemoryRouter initialEntries={[initialRoute]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>
  );
}

describe("Growwise Phase 2 Frontend Auth & Student Profile", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    api.defaults.adapter = originalAdapter;
    window.localStorage.clear();
  });

  afterEach(() => {
    api.defaults.adapter = originalAdapter;
  });

  it("redirects unauthenticated users from protected pages to /login", async () => {
    renderApp("/profile");

    expect(
      await screen.findByRole("heading", { name: /log in to growwise/i })
    ).toBeInTheDocument();
  });

  it("registers a new user and redirects to login", async () => {
    const user = userEvent.setup();
    const postSpy = vi.spyOn(api, "post").mockResolvedValueOnce({
      data: {
        id: 1,
        name: "Asha Kumar",
        email: "asha@example.com",
        is_active: true,
        created_at: "2026-12-15T10:00:00Z",
      },
    });

    renderApp("/register");

    await user.type(screen.getByLabelText(/full name/i), "Asha Kumar");
    await user.type(screen.getByLabelText(/email/i), "asha@example.com");
    await user.type(screen.getByLabelText(/^password/i), "StrongPassword123!");
    await user.click(screen.getByRole("button", { name: /create account/i }));

    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith("/auth/register", {
        name: "Asha Kumar",
        email: "asha@example.com",
        password: "StrongPassword123!",
      });
    });

    expect(
      await screen.findByText(/account created successfully/i)
    ).toBeInTheDocument();
  });

  it("logs in, stores JWT token, and attaches Authorization header via Axios interceptor", async () => {
    const user = userEvent.setup();

    let capturedAuthHeader = null;
    api.defaults.adapter = async (config) => {
      if (config.url === "/auth/login" && config.method === "post") {
        return {
          data: { access_token: "jwt-test-token", token_type: "bearer" },
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      }
      if (config.url === "/auth/me" && config.method === "get") {
        capturedAuthHeader = config.headers?.Authorization;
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
      if (config.url === "/profiles/me" && config.method === "get") {
        return Promise.reject({
          response: { status: 404, data: { detail: "Student profile not found" } },
          config,
        });
      }
      throw new Error(`Unexpected request: ${config.method} ${config.url}`);
    };

    renderApp("/login");

    await user.type(screen.getByLabelText(/email/i), "asha@example.com");
    await user.type(screen.getByLabelText(/^password/i), "StrongPassword123!");
    await user.click(screen.getByRole("button", { name: /log in/i }));

    expect(
      await screen.findByRole("heading", { name: /student profile/i })
    ).toBeInTheDocument();
    expect(window.localStorage.getItem("growwise_access_token")).toBe(
      "jwt-test-token"
    );
    expect(capturedAuthHeader).toBe("Bearer jwt-test-token");
  });

  it("displays an error message on invalid login credentials", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "post").mockRejectedValueOnce({
      response: {
        status: 401,
        data: { detail: "Invalid email or password" },
      },
      config: { url: "/auth/login" },
    });

    renderApp("/login");

    await user.type(screen.getByLabelText(/email/i), "asha@example.com");
    await user.type(screen.getByLabelText(/^password/i), "WrongPass123!");
    await user.click(screen.getByRole("button", { name: /log in/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Invalid email or password"
    );
  });

  it("creates a student profile when none exists, then retrieves and updates it", async () => {
    const user = userEvent.setup();
    window.localStorage.setItem("growwise_access_token", "valid-jwt");

    let storedProfile = null;
    api.defaults.adapter = async (config) => {
      if (config.url === "/auth/me" && config.method === "get") {
        expect(config.headers?.Authorization).toBe("Bearer valid-jwt");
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
      if (config.url === "/profiles/me" && config.method === "get") {
        expect(config.headers?.Authorization).toBe("Bearer valid-jwt");
        if (!storedProfile) {
          return Promise.reject({
            response: { status: 404, data: { detail: "Student profile not found" } },
            config,
          });
        }
        return {
          data: storedProfile,
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      }
      if (config.url === "/profiles/me" && config.method === "post") {
        expect(config.headers?.Authorization).toBe("Bearer valid-jwt");
        const body = JSON.parse(config.data);
        storedProfile = { id: 10, user_id: 1, ...body };
        return {
          data: storedProfile,
          status: 201,
          statusText: "Created",
          headers: {},
          config,
        };
      }
      if (config.url === "/profiles/me" && config.method === "put") {
        expect(config.headers?.Authorization).toBe("Bearer valid-jwt");
        const body = JSON.parse(config.data);
        storedProfile = { ...storedProfile, ...body };
        return {
          data: storedProfile,
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      }
      throw new Error(`Unexpected request: ${config.method} ${config.url}`);
    };

    renderApp("/profile");

    // 1. No profile yet -> shows creation form
    expect(
      await screen.findByText(/complete your student profile below/i)
    ).toBeInTheDocument();

    await user.type(screen.getByLabelText(/college/i), "NIT Surathkal");
    await user.type(screen.getByLabelText(/degree/i), "B.Tech");
    await user.type(screen.getByLabelText(/branch/i), "CSE");
    await user.type(screen.getByLabelText(/graduation year/i), "2027");
    await user.type(screen.getByLabelText(/career goal/i), "Backend Engineer");
    await user.selectOptions(
      screen.getByLabelText(/experience level/i),
      "Beginner"
    );

    await user.click(screen.getByRole("button", { name: /create profile/i }));

    expect(
      await screen.findByText(/student profile created successfully/i)
    ).toBeInTheDocument();
    expect(screen.getByText("NIT Surathkal")).toBeInTheDocument();
    expect(screen.getByText("Backend Engineer")).toBeInTheDocument();

    // 2. Edit existing profile
    await user.click(screen.getByRole("button", { name: /edit profile/i }));

    const careerGoalInput = screen.getByLabelText(/career goal/i);
    await user.clear(careerGoalInput);
    await user.type(careerGoalInput, "Platform Backend Engineer");
    await user.selectOptions(
      screen.getByLabelText(/experience level/i),
      "Intermediate"
    );

    await user.click(
      screen.getByRole("button", { name: /save profile changes/i })
    );

    expect(
      await screen.findByText(/student profile updated successfully/i)
    ).toBeInTheDocument();
    expect(screen.getByText("Platform Backend Engineer")).toBeInTheDocument();
    expect(screen.getByText("Intermediate")).toBeInTheDocument();

    // 3. Logout clears token and returns to /login
    await user.click(screen.getByRole("button", { name: /log out/i }));
    expect(
      await screen.findByRole("heading", { name: /log in to growwise/i })
    ).toBeInTheDocument();
    expect(window.localStorage.getItem("growwise_access_token")).toBeNull();
  });
});
