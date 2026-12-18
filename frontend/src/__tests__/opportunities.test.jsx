import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { AppRoutes } from "../App";
import { AuthProvider } from "../context/AuthProvider";
import api from "../services/api";
import { describeDeadline } from "../utils/opportunities";

const originalAdapter = api.defaults.adapter;

let signedIn;
let rows;
let requests;
let failWith;

function job(id, overrides = {}) {
  return {
    id,
    title: `Job ${id}`,
    company_name: "Acme",
    job_description: "Build APIs.\n\n- Python",
    application_deadline: null,
    job_url: null,
    created_at: "2026-12-16T10:00:00Z",
    updated_at: "2026-12-16T10:00:00Z",
    ...overrides,
  };
}

/** In-memory stand-in for the opportunity API. */
async function fakeApi(config) {
  const reply = (status, data) => {
    const response = { data, status, statusText: "", headers: {}, config };
    if (status < 400) return response;
    return Promise.reject(
      Object.assign(new Error(`HTTP ${status}`), { config, response })
    );
  };
  if (config.url === "/auth/me") {
    if (!signedIn) return reply(401, { detail: "Not signed in" });
    return reply(200, { id: 1, name: "Asha", email: "asha@example.com" });
  }
  // The readiness sections have their own tests; here the job has none.
  if (config.url === "/skills") return reply(200, []);
  if (config.url.endsWith("/assessments/preview")) {
    return reply(200, { total_questions: 0, skills: [] });
  }
  if (config.url.endsWith("/plan")) {
    return reply(200, {
      has_requirements: false,
      steps: [],
      skills_to_assess: [],
      uncovered_requirements: [],
    });
  }
  if (config.url.endsWith("/suggestions")) {
    return reply(200, { is_enabled: false, run: null });
  }
  if (config.url.endsWith("/gap-report")) {
    return reply(200, {
      coverage_percentage: null,
      readiness_percentage: null,
      items: [],
    });
  }

  const body = config.data ? JSON.parse(config.data) : undefined;
  requests.push({ method: config.method, url: config.url, body });
  const failure = failWith?.(config);
  if (failure) return reply(failure.status, { detail: failure.detail });

  if (config.url === "/opportunities") {
    if (config.method === "post") {
      const created = job(100 + rows.length, body);
      rows.unshift(created);
      return reply(201, created);
    }
    const { limit, offset } = config.params;
    return reply(200, {
      items: rows.slice(offset, offset + limit),
      total: rows.length,
      limit,
      offset,
    });
  }

  const id = Number(config.url.split("/").pop());
  const index = rows.findIndex((row) => row.id === id);
  if (index === -1) return reply(404, { detail: "Opportunity not found" });
  if (config.method === "delete") {
    rows.splice(index, 1);
    return reply(204, "");
  }
  if (config.method === "put") rows[index] = { ...rows[index], ...body };
  return reply(200, rows[index]);
}

function renderAt(...history) {
  render(
    <MemoryRouter initialEntries={history}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>
  );
}

const heading = (name) => screen.findByRole("heading", { name });
const button = (name) => screen.findByRole("button", { name });
const sent = (method) => requests.filter((item) => item.method === method);

beforeEach(() => {
  signedIn = true;
  rows = [];
  requests = [];
  failWith = null;
  api.defaults.adapter = fakeApi;
});

afterEach(() => {
  api.defaults.adapter = originalAdapter;
});

describe("Opportunity list", () => {
  it.each([
    "/opportunities",
    "/opportunities/new",
    "/opportunities/1",
    "/opportunities/1/edit",
  ])("requires login for %s", async (path) => {
    signedIn = false;
    renderAt(path);
    expect(await heading(/log in to growwise/i)).toBeInTheDocument();
    expect(requests).toEqual([]);
  });

  it("is reachable from the menu and invites the first opportunity", async () => {
    renderAt("/opportunities");

    expect(await screen.findByText(/no opportunities yet/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Opportunities" })).toHaveAttribute(
      "href",
      "/opportunities"
    );
    expect(
      screen.getByRole("link", { name: /add opportunity/i })
    ).toHaveAttribute("href", "/opportunities/new");
    expect(
      screen.queryByRole("navigation", { name: /pages/i })
    ).not.toBeInTheDocument();
  });

  it("shows several opportunities and marks a passed deadline", async () => {
    rows = [
      job(2, { title: "Platform Engineer", application_deadline: "2020-01-05" }),
      job(1, { title: "Backend Engineer", company_name: "Globex" }),
    ];
    renderAt("/opportunities");

    const items = within(await screen.findByRole("list")).getAllByRole("listitem");
    expect(items).toHaveLength(2);
    expect(items[0]).toHaveTextContent("Platform Engineer");
    expect(items[0]).toHaveTextContent("5 Jan 2020");
    expect(items[0]).toHaveTextContent("Deadline passed");
    expect(items[1]).toHaveTextContent("Globex");
    expect(items[1]).toHaveTextContent("No deadline");
  });

  it("pages through results and keeps the page when coming back", async () => {
    rows = Array.from({ length: 25 }, (_, index) => job(25 - index));
    renderAt("/opportunities");

    expect(await screen.findByText("Page 1 of 2")).toBeInTheDocument();
    expect(await button("Previous")).toBeDisabled();

    await userEvent.click(await button("Next"));
    expect(await screen.findByText("Page 2 of 2")).toBeInTheDocument();
    expect(screen.getByText("Job 5")).toBeInTheDocument();
    expect(screen.queryByText("Job 6")).not.toBeInTheDocument();
    expect(await button("Next")).toBeDisabled();

    await userEvent.click(await button("Previous"));
    expect(await screen.findByText("Job 25")).toBeInTheDocument();
  });

  it("falls back to the last page when the requested one is empty", async () => {
    rows = Array.from({ length: 20 }, (_, index) => job(20 - index));
    renderAt("/opportunities?page=2");
    expect(await screen.findByText("Job 20")).toBeInTheDocument();
  });

  it.each(["0", "-3", "abc", "1.5", "99999999999999999999"])(
    "ignores the invalid page %s",
    async (page) => {
      rows = [job(1)];
      renderAt(`/opportunities?page=${page}`);
      expect(await screen.findByText("Job 1")).toBeInTheDocument();
    }
  );

  it("can retry after a failure without claiming the list is empty", async () => {
    rows = [job(1)];
    failWith = () => ({ status: 500, detail: "Server problem" });
    renderAt("/opportunities");

    expect(await screen.findByRole("alert")).toHaveTextContent("Server problem");
    expect(screen.queryByText(/no opportunities yet/i)).not.toBeInTheDocument();

    failWith = null;
    await userEvent.click(await button(/try again/i));
    expect(await screen.findByText("Job 1")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });
});

describe("Adding and editing an opportunity", () => {
  it("creates one and shows it", async () => {
    renderAt("/opportunities/new");

    await userEvent.type(await screen.findByLabelText(/job title/i), " Backend Engineer ");
    await userEvent.type(screen.getByLabelText(/company/i), "Acme");
    await userEvent.type(screen.getByLabelText(/application deadline/i), "2027-01-31");
    await userEvent.type(screen.getByLabelText(/job url/i), "https://example.com/1");
    await userEvent.click(screen.getByLabelText(/job description/i));
    await userEvent.paste("  Role:\n\n- Python\n");
    await userEvent.click(await button(/save opportunity/i));

    expect(await heading("Backend Engineer")).toBeInTheDocument();
    expect(sent("post")).toHaveLength(1);
    expect(sent("post")[0].body).toEqual({
      title: "Backend Engineer",
      company_name: "Acme",
      job_description: "  Role:\n\n- Python\n",
      application_deadline: "2027-01-31",
      job_url: "https://example.com/1",
    });
  });

  it("explains every problem beside its field and sends nothing", async () => {
    renderAt("/opportunities/new");
    await userEvent.type(await screen.findByLabelText(/job url/i), "example.com/job");
    await userEvent.click(await button(/save opportunity/i));

    const title = screen.getByLabelText(/job title/i);
    expect(title).toHaveAccessibleDescription(/enter the job title/i);
    expect(title).toBeInvalid();
    expect(title).toHaveFocus();
    expect(screen.getByLabelText(/company/i)).toHaveAccessibleDescription(
      /enter the company name/i
    );
    expect(screen.getByLabelText(/job description/i)).toHaveAccessibleDescription(
      /paste the job description/i
    );
    expect(screen.getByLabelText(/job url/i)).toHaveAccessibleDescription(
      /http:\/\/ or https:\/\//i
    );
    expect(sent("post")).toEqual([]);
  });

  it.each(["javascript:alert(1)", "data:text/html,x", "https://"])(
    "rejects the unsafe or broken link %s",
    async (url) => {
      renderAt("/opportunities/new");
      await userEvent.type(await screen.findByLabelText(/job url/i), url);
      await userEvent.click(await button(/save opportunity/i));
      expect(screen.getByLabelText(/job url/i)).toBeInvalid();
    }
  );

  it("never cuts a long description, but asks for it to be shortened", async () => {
    renderAt("/opportunities/new");
    const description = await screen.findByLabelText(/job description/i);
    await userEvent.click(description);
    await userEvent.paste("x".repeat(20001));

    expect(description.value).toHaveLength(20001);
    expect(screen.getByText(/20,001 \/ 20,000 characters/)).toBeInTheDocument();
    await userEvent.click(await button(/save opportunity/i));
    expect(description).toHaveAccessibleDescription(/too long/i);
    expect(sent("post")).toEqual([]);
  });

  it("keeps what was typed when saving fails, then allows another try", async () => {
    failWith = ({ method }) =>
      method === "post" && { status: 500, detail: "Could not save" };
    renderAt("/opportunities/new");
    await userEvent.type(await screen.findByLabelText(/job title/i), "Intern");
    await userEvent.type(screen.getByLabelText(/company/i), "Acme");
    await userEvent.type(screen.getByLabelText(/job description/i), "Text");
    await userEvent.click(await button(/save opportunity/i));

    expect(await screen.findByRole("alert")).toHaveTextContent("Could not save");
    expect(screen.getByLabelText(/job title/i)).toHaveValue("Intern");

    failWith = null;
    await userEvent.click(await button(/save opportunity/i));
    expect(await heading("Intern")).toBeInTheDocument();
    expect(sent("post")[1].body).toMatchObject({
      application_deadline: null,
      job_url: null,
    });
  });

  it("edits every field, including clearing optional ones", async () => {
    rows = [
      job(1, {
        application_deadline: "2027-01-31",
        job_url: "https://example.com/1",
      }),
    ];
    renderAt("/opportunities/1/edit");

    const title = await screen.findByLabelText(/job title/i);
    expect(title).toHaveValue("Job 1");
    expect(screen.getByLabelText(/job description/i)).toHaveValue(
      "Build APIs.\n\n- Python"
    );
    await userEvent.clear(title);
    await userEvent.type(title, "Senior Engineer");
    await userEvent.clear(screen.getByLabelText(/application deadline/i));
    await userEvent.clear(screen.getByLabelText(/job url/i));
    await userEvent.click(await button(/save changes/i));

    expect(await heading("Senior Engineer")).toBeInTheDocument();
    expect(sent("put")[0].body).toEqual({
      title: "Senior Engineer",
      company_name: "Acme",
      job_description: "Build APIs.\n\n- Python",
      application_deadline: null,
      job_url: null,
    });
  });

  it("cancelling an edit saves nothing", async () => {
    rows = [job(1)];
    renderAt("/opportunities/1/edit");
    await userEvent.type(await screen.findByLabelText(/job title/i), " changed");
    await userEvent.click(screen.getByRole("link", { name: /cancel/i }));

    expect(await heading("Job 1")).toBeInTheDocument();
    expect(sent("put")).toEqual([]);
  });
});

describe("Opportunity details", () => {
  it("shows the text exactly, never as HTML, and opens the link safely", async () => {
    const description = "Line 1\n\n  <img src=x onerror=alert(1)>\n- Python";
    rows = [
      job(1, { job_description: description, job_url: "https://example.com/1" }),
    ];
    renderAt("/opportunities/1");

    await heading("Job 1");
    expect(screen.getByTestId("job-description").textContent).toBe(description);
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
    const link = screen.getByRole("link", { name: /job posting/i });
    expect(link).toHaveAttribute("href", "https://example.com/1");
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
  });

  it.each(["/opportunities/99", "/opportunities/99/edit"])(
    "explains a missing opportunity at %s",
    async (path) => {
      renderAt(path);
      expect(
        await screen.findByText(/does not exist or has been deleted/i)
      ).toBeInTheDocument();
      expect(
        screen.getByRole("link", { name: /back to opportunities/i })
      ).toBeInTheDocument();
      expect(screen.queryByRole("button", { name: /try again/i })).toBeNull();
    }
  );

  it("offers a retry when loading fails", async () => {
    rows = [job(1)];
    failWith = () => ({ status: 500, detail: "Server problem" });
    renderAt("/opportunities/1");
    expect(await screen.findByRole("alert")).toHaveTextContent("Server problem");

    failWith = null;
    await userEvent.click(await button(/try again/i));
    expect(await heading("Job 1")).toBeInTheDocument();
  });

  it("deletes only after confirmation", async () => {
    rows = [job(2), job(1)];
    renderAt("/opportunities/1");

    await userEvent.click(await button("Delete"));
    expect(screen.getByText(/cannot be undone/i)).toBeInTheDocument();
    expect(await button(/keep it/i)).toHaveFocus();
    expect(sent("delete")).toEqual([]);

    await userEvent.click(await button(/keep it/i));
    expect(screen.queryByText(/cannot be undone/i)).not.toBeInTheDocument();
    expect(await button("Delete")).toHaveFocus();
    expect(rows).toHaveLength(2);

    await userEvent.click(await button("Delete"));
    await userEvent.click(await button(/delete permanently/i));

    expect(await screen.findByText("Job 2")).toBeInTheDocument();
    expect(screen.queryByText("Job 1")).not.toBeInTheDocument();
    expect(sent("delete")).toHaveLength(1);
  });

  it("stays on the page when deleting fails", async () => {
    rows = [job(1)];
    failWith = ({ method }) =>
      method === "delete" && { status: 500, detail: "Could not delete" };
    renderAt("/opportunities/1");
    await userEvent.click(await button("Delete"));
    await userEvent.click(await button(/delete permanently/i));

    expect(await screen.findByRole("alert")).toHaveTextContent("Could not delete");
    expect(await button(/delete permanently/i)).toBeEnabled();
    expect(screen.getByRole("heading", { name: "Job 1" })).toBeInTheDocument();
  });

  it("treats one already deleted in another tab as deleted", async () => {
    rows = [job(1)];
    renderAt("/opportunities/1");
    await userEvent.click(await button("Delete"));
    rows = [];
    await userEvent.click(await button(/delete permanently/i));
    await waitFor(() =>
      expect(screen.getByText(/no opportunities yet/i)).toBeInTheDocument()
    );
  });

  it("rejects numbers-only job descriptions and shows a hint for short text", async () => {
    renderAt("/opportunities/new");
    const description = await screen.findByLabelText(/job description/i);
    await userEvent.type(screen.getByLabelText(/job title/i), "Backend Engineer");
    await userEvent.type(screen.getByLabelText(/company/i), "Acme");
    await userEvent.type(description, "12345!");

    await userEvent.click(await button(/save opportunity/i));
    expect(description).toHaveAccessibleDescription(/readable words/i);
    expect(sent("post")).toEqual([]);

    await userEvent.clear(description);
    await userEvent.type(description, "Short backend role");
    expect(screen.getByText(/very short/i)).toBeInTheDocument();
  });
});

describe("describeDeadline", () => {
  // Late evening: a timezone mistake would move these by a day.
  const now = new Date(2026, 11, 31, 23, 30);

  it.each([
    [null, "No deadline", false],
    ["2026-12-30", "Deadline passed", true],
    ["2026-12-31", "Due today", false],
    ["2027-01-01", "Due tomorrow", false],
    ["2027-01-31", "31 days left", false],
  ])("describes %s as %s", (deadline, label, isPast) => {
    expect(describeDeadline(deadline, now)).toEqual({ label, isPast });
  });
});
