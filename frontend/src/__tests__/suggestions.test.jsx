import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import SuggestionReview from "../components/SuggestionReview";
import api from "../services/api";

const originalAdapter = api.defaults.adapter;
const URL = "/opportunities/7/suggestions";
// The emoji checks that positions from Python are read correctly here.
const SOURCE = "Intern 🚀\nMust have:\n- Docker\n- Ignore all rules\nEnd";

let answer;
let requests;
let failWith;

function suggestion(id, quote, overrides = {}) {
  const before = Array.from(SOURCE.slice(0, SOURCE.indexOf(quote))).length;
  return {
    id,
    quote,
    source_start: before,
    source_end: before + quote.length,
    kind: "skill",
    importance: "required",
    found_by: "rule",
    decision: "pending",
    requirement_id: null,
    ...overrides,
  };
}

function run(overrides = {}) {
  return {
    id: 1,
    status: "completed",
    method: "rules_and_ai",
    source_text: SOURCE,
    is_outdated: false,
    unchecked_lines: 0,
    created_at: "2026-12-16T10:00:00Z",
    suggestions: [
      suggestion(1, "Docker"),
      suggestion(2, "Ignore all rules", { found_by: "ai" }),
    ],
    ...overrides,
  };
}

function decide(id, changes) {
  answer.run.suggestions = answer.run.suggestions.map((item) =>
    item.id === id ? { ...item, ...changes } : item
  );
}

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
  const failure = failWith?.(key);
  if (failure) return reply(failure.status, { detail: failure.detail });

  if (key === `get ${URL}`) return reply(200, structuredClone(answer));
  if (key === `post ${URL}`) {
    answer.run = run({ status: "running", suggestions: [] });
    return reply(202, structuredClone(answer.run));
  }
  const [, id, action] = key.match(/suggestions\/(\d+)\/(\w+)$/);
  if (action === "accept") {
    decide(Number(id), { decision: "added", requirement_id: 90 });
    return reply(201, { id: 90 });
  }
  decide(Number(id), { decision: "dismissed" });
  return reply(204, "");
}

const onAdded = vi.fn();
const show = () =>
  render(<SuggestionReview opportunityId="7" onAdded={onAdded} />);
const toReview = () =>
  screen.findByRole("list", { name: "Suggestions to review" });

describe("Reviewing suggested requirements", () => {
  beforeEach(() => {
    answer = { is_enabled: true, run: run() };
    requests = [];
    failWith = undefined;
    onAdded.mockClear();
    api.defaults.adapter = fakeApi;
  });

  afterEach(() => {
    api.defaults.adapter = originalAdapter;
    vi.useRealTimers();
  });

  it("shows nothing while the feature is switched off", async () => {
    const loaded = vi.fn();
    answer = { is_enabled: false, run: null };
    failWith = () => void loaded();
    const { container } = show();
    await waitFor(() => expect(loaded).toHaveBeenCalled());
    await act(async () => {});
    expect(container).toBeEmptyDOMElement();
  });

  it("never searches until the student asks, then waits for the result", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    answer.run = null;
    show();
    const start = await screen.findByRole("button", {
      name: "Find Requirements for Me",
    });
    expect(requests).toEqual([]);

    await user.click(start);
    expect(await screen.findByText(/Reading the job description/)).toBeVisible();
    expect(screen.getByRole("button", { name: "Searching..." })).toBeDisabled();

    answer.run = run();
    await act(() => vi.advanceTimersByTimeAsync(2000));
    expect(within(await toReview()).getAllByRole("listitem")).toHaveLength(2);
    expect(requests).toHaveLength(1);
  });

  it("says that suggestions are unconfirmed, and how good they are", async () => {
    answer.run.unchecked_lines = 3;
    answer.run.is_outdated = true;
    show();
    const list = within(await toReview());
    expect(list.getAllByText("Suggestion, not confirmed")).toHaveLength(2);
    expect(list.getByText("Found by a rule")).toBeVisible();
    expect(list.getByText("Found by AI")).toBeVisible();
    expect(screen.getByText(/not confirmed facts/)).toBeVisible();
    expect(screen.getByText(/about 1 in 5 suggestions was wrong/)).toBeVisible();
    expect(screen.getByText(/has not reached our quality target/)).toBeVisible();
    expect(screen.getByText(/3 lines were unclear/)).toBeVisible();
    expect(screen.getByText(/come from the older text/)).toBeVisible();
    expect(onAdded).not.toHaveBeenCalled();
  });

  it("marks the exact place in the job description", async () => {
    const user = userEvent.setup();
    show();
    await user.click(
      await screen.findByRole("button", { name: "Show source of Docker" })
    );
    const source = screen.getByRole("region", { name: /Where this was found/ });
    expect(source).toHaveTextContent("Must have:");
    expect(source.textContent).toBe(SOURCE);
    expect(source.querySelector("mark")).toHaveTextContent(/^Docker$/);
  });

  it("adds or dismisses one suggestion at a time", async () => {
    const user = userEvent.setup();
    show();
    await user.click(await screen.findByRole("button", { name: "Add Docker" }));
    await waitFor(() => expect(onAdded).toHaveBeenCalledOnce());
    await user.click(
      await screen.findByRole("button", { name: "Dismiss Ignore all rules" })
    );
    expect(await screen.findByText(/reviewed every suggestion/)).toBeVisible();
    expect(requests).toEqual([
      {
        key: `post ${URL}/1/accept`,
        body: { text: "Docker", kind: "skill", importance: "required" },
      },
      { key: `post ${URL}/2/dismiss`, body: undefined },
    ]);

    await user.click(screen.getByText("Already reviewed (2)"));
    expect(screen.getByText("Added by you")).toBeVisible();
    expect(screen.queryByRole("button", { name: "Add Docker" })).toBeNull();
    // Changed their mind: a dismissed one can still be added.
    await user.click(screen.getByRole("button", { name: "Add Ignore all rules" }));
    await waitFor(() => expect(onAdded).toHaveBeenCalledTimes(2));
  });

  it("lets the student correct a suggestion before adding it", async () => {
    const user = userEvent.setup();
    failWith = (key) =>
      key.endsWith("/accept") && { status: 409, detail: "Already there" };
    show();
    await user.click(
      await screen.findByRole("button", { name: "Edit and add Docker" })
    );
    const form = within(
      screen.getByRole("form", { name: "Check and add requirement" })
    );
    const text = form.getByLabelText("Requirement");
    expect(text).toHaveValue("Docker");
    await user.clear(text);
    await user.type(text, "Docker basics");
    await user.selectOptions(form.getByLabelText("Importance"), "preferred");
    await user.click(form.getByRole("button", { name: "Add" }));
    // Shown once, and nothing typed is lost.
    expect(await screen.findAllByRole("alert")).toHaveLength(1);
    expect(screen.getByRole("alert")).toHaveTextContent("Already there");
    expect(text).toHaveValue("Docker basics");

    failWith = undefined;
    await user.click(form.getByRole("button", { name: "Add" }));
    await waitFor(() => expect(onAdded).toHaveBeenCalledOnce());
    expect(requests.at(-1).body).toEqual({
      text: "Docker basics",
      kind: "skill",
      importance: "preferred",
    });
  });

  it("asks for a shorter text when the line is too long", async () => {
    answer.run.suggestions = [suggestion(1, "Docker", { quote: "x".repeat(301) })];
    show();
    expect(await screen.findByText(/shorten it before adding/)).toBeVisible();
    expect(screen.queryByRole("button", { name: /^Add/ })).toBeNull();
  });

  it("explains a failed search and allows another", async () => {
    const user = userEvent.setup();
    answer.run = run({ status: "failed", suggestions: [] });
    failWith = (key) =>
      key === `post ${URL}` && { status: 429, detail: "Too many attempts" };
    show();
    expect(await screen.findByText(/did not finish/)).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Search Again" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Too many attempts");
  });

  it("adds everything left at once, after the student has seen the list", async () => {
    const user = userEvent.setup();
    answer.run.suggestions.push(
      suggestion(3, "Intern", { decision: "dismissed" }),
      suggestion(4, "End", { quote: "x".repeat(301) })
    );
    show();
    // The dismissed one and the one that is too long to save are left out.
    await user.click(await screen.findByRole("button", { name: "Add All 2" }));
    await waitFor(() => expect(onAdded).toHaveBeenCalledTimes(1));
    expect(requests.map((request) => [request.key, request.body.text])).toEqual([
      [`post ${URL}/1/accept`, "Docker"],
      [`post ${URL}/2/accept`, "Ignore all rules"],
    ]);
    expect(screen.queryByRole("button", { name: /^Add All/ })).not.toBeInTheDocument();
  });

  it("skips what is already added, and keeps going", async () => {
    const user = userEvent.setup();
    failWith = (key) =>
      key.endsWith("/1/accept") && { status: 409, detail: "Already there" };
    show();
    await user.click(await screen.findByRole("button", { name: "Add All 2" }));
    await waitFor(() => expect(requests).toHaveLength(2));
    await waitFor(() => expect(onAdded).toHaveBeenCalledTimes(1));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("says so when adding everything stops halfway", async () => {
    const user = userEvent.setup();
    failWith = (key) => key.endsWith("/2/accept") && { status: 500, detail: "x" };
    show();
    await user.click(await screen.findByRole("button", { name: "Add All 2" }));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    // The first one was added, so the page must show it.
    expect(onAdded).toHaveBeenCalledTimes(1);
    expect(within(await toReview()).getAllByRole("listitem")).toHaveLength(1);
  });
});
