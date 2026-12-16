import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createAnswerSaver } from "../utils/answerSaver";

/** A saver whose requests the test finishes by hand. */
function setup() {
  const requests = [];
  const statuses = [];
  const saver = createAnswerSaver({
    send: (answers) =>
      new Promise((resolve, reject) => {
        requests.push({ answers: Object.fromEntries(answers), resolve, reject });
      }),
    onStatus: (status) => statuses.push(status),
  });
  return { saver, requests, statuses };
}

const settle = () => vi.advanceTimersByTimeAsync(0);

describe("createAnswerSaver", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it("waits for a typing pause and sends only the latest text", async () => {
    const { saver, requests } = setup();
    saver.change(1, "De", 600);
    await vi.advanceTimersByTimeAsync(500);
    saver.change(1, "Depends", 600);
    await vi.advanceTimersByTimeAsync(599);
    expect(requests).toHaveLength(0);
    expect(saver.hasUnsaved()).toBe(true);
    await vi.advanceTimersByTimeAsync(1);
    expect(requests.map((r) => r.answers)).toEqual([{ 1: "Depends" }]);
  });

  it("stops saying saved while a typed answer waits", async () => {
    const { saver, requests, statuses } = setup();
    saver.change(1, "A");
    await settle();
    requests[0].resolve();
    await settle();
    expect(statuses.at(-1)).toBe("saved");

    saver.change(2, "Typed", 600);
    expect(requests).toHaveLength(1);
    expect(statuses.at(-1)).toBe("saving");
  });

  it("never has two requests at once, so answers can't arrive out of order", async () => {
    const { saver, requests, statuses } = setup();
    saver.change(1, "A");
    await settle();
    saver.change(1, "B");
    saver.change(2, "C");
    await settle();
    expect(requests).toHaveLength(1);

    requests[0].resolve();
    await settle();
    expect(requests[1].answers).toEqual({ 1: "B", 2: "C" });
    expect(statuses).not.toContain("saved");

    requests[1].resolve();
    await settle();
    expect(statuses.at(-1)).toBe("saved");
    expect(saver.hasUnsaved()).toBe(false);
  });

  it("tries a failed save again without undoing a newer answer", async () => {
    const { saver, requests, statuses } = setup();
    saver.change(1, "A");
    saver.change(2, "A");
    await settle();
    saver.change(1, "B", 60_000);
    requests[0].reject({ response: { status: 500 } });
    await settle();
    expect(statuses.at(-1)).toBe("retrying");
    expect(saver.hasUnsaved()).toBe(true);

    await vi.advanceTimersByTimeAsync(4000);
    expect(requests[1].answers).toEqual({ 1: "B", 2: "A" });
  });

  it("stops when the server refuses the answers", async () => {
    const { saver, requests, statuses } = setup();
    saver.change(1, "A");
    await settle();
    requests[0].reject({ response: { status: 409 } });
    await vi.advanceTimersByTimeAsync(60_000);
    saver.change(1, "B");
    await settle();
    expect(requests).toHaveLength(1);
    expect(statuses.at(-1)).toBe("refused");
    expect(saver.hasUnsaved()).toBe(false);
  });

  it("holds answers while submitting and continues if that fails", async () => {
    const { saver, requests } = setup();
    saver.change(1, "A", 600);
    saver.pause();
    await vi.advanceTimersByTimeAsync(60_000);
    expect(requests).toHaveLength(0);
    saver.resume();
    expect(requests[0].answers).toEqual({ 1: "A" });
  });

  it("sends what is left on leaving, once", async () => {
    const { saver, requests } = setup();
    saver.change(1, "Dep", 600);
    saver.close();
    expect(requests[0].answers).toEqual({ 1: "Dep" });
    requests[0].reject(new Error("offline"));
    await vi.advanceTimersByTimeAsync(60_000);
    expect(requests).toHaveLength(1);
  });
});
