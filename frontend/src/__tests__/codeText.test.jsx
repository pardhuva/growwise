import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import CodeText from "../components/CodeText";

describe("CodeText", () => {
  it.each([
    ["Run `git add` now", "Run <code>git add</code> now"],
    ["`a` and `b`", "<code>a</code> and <code>b</code>"],
    ["plain", "plain"],
    ["an odd ` backtick", "an odd ` backtick"],
    ["`<b>` is a tag", "<code>&lt;b&gt;</code> is a tag"],
  ])("shows %s", (text, html) => {
    const { container } = render(<CodeText text={text} />);
    expect(container.innerHTML).toBe(html);
  });
});
