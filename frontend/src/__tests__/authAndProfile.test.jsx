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

    await user.type(await screen.findByLabelText(/full name/i), "Asha Kumar");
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

  it("logs in without keeping anything a script could steal", async () => {
    const user = userEvent.setup();

    let appHeader = null;
    api.defaults.adapter = async (config) => {
      if (config.url === "/auth/me") {
        return Promise.reject({ response: { status: 401, data: {} }, config });
      }
      if (config.url === "/auth/session" && config.method === "post") {
        appHeader = config.headers["X-Growwise-App"];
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
      if (config.url === "/dashboard" && config.method === "get") {
        return Promise.reject({
          response: { status: 500, data: { detail: "Not needed here" } },
          config,
        });
      }
      throw new Error(`Unexpected request: ${config.method} ${config.url}`);
    };

    renderApp("/login");

    await user.type(await screen.findByLabelText(/email/i), "asha@example.com");
    await user.type(screen.getByLabelText(/^password/i), "StrongPassword123!");
    await user.click(screen.getByRole("button", { name: /log in/i }));

    expect(
      await screen.findByRole("heading", { name: /^welcome/i })
    ).toBeInTheDocument();
    expect(window.localStorage).toHaveLength(0);
    expect(appHeader).toBe("1");
  });

  it("deletes the login token that earlier versions kept", async () => {
    window.localStorage.setItem("growwise_access_token", "old-token");
    renderApp("/login");
    await screen.findByLabelText(/email/i);
    expect(window.localStorage).toHaveLength(0);
  });

  it("displays an error message on invalid login credentials", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "post").mockRejectedValueOnce({
      response: {
        status: 401,
        data: { detail: "Invalid email or password" },
      },
      config: { url: "/auth/session" },
    });

    renderApp("/login");

    await user.type(await screen.findByLabelText(/email/i), "asha@example.com");
    await user.type(screen.getByLabelText(/^password/i), "WrongPass123!");
    await user.click(screen.getByRole("button", { name: /log in/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Invalid email or password"
    );
  });

  it("creates a student profile when none exists, then retrieves and updates it", async () => {
    const user = userEvent.setup();

    let storedProfile = null;
    let isOffline = true;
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
      if (config.url === "/auth/session" && config.method === "delete") {
        if (isOffline) return Promise.reject(new Error("Network Error"));
        return { data: "", status: 204, statusText: "", headers: {}, config };
      }
      if (config.url === "/profiles/me" && config.method === "get") {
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

    // 3. A failed logout says so, and a successful one returns to /login
    await user.click(screen.getByRole("button", { name: /log out/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      /you are still logged in/i
    );
    isOffline = false;
    await user.click(screen.getByRole("button", { name: /log out/i }));
    expect(
      await screen.findByRole("heading", { name: /log in to growwise/i })
    ).toBeInTheDocument();
  });

  it("handles allow_missing null profile cleanly and toggles mobile navbar menu", async () => {
    const user = userEvent.setup();
    api.defaults.adapter = async (config) => {
      if (config.url === "/auth/me" && config.method === "get") {
        return {
          data: { id: 1, name: "Pardhuva", email: "p@example.com" },
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      }
      if (config.url === "/career-fields" && config.method === "get") {
        return { data: [], status: 200, statusText: "OK", headers: {}, config };
      }
      if (config.url === "/profiles/me" && config.method === "get") {
        expect(config.params).toEqual({ allow_missing: true });
        return { data: null, status: 200, statusText: "OK", headers: {}, config };
      }
      throw new Error(`Unexpected request: ${config.method} ${config.url}`);
    };

    renderApp("/profile");

    expect(
      await screen.findByText(/complete your student profile below/i)
    ).toBeInTheDocument();

    const toggle = screen.getByRole("button", { name: /^menu$/i });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    await user.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("button", { name: /^close$/i })).toBeInTheDocument();
  });
});
