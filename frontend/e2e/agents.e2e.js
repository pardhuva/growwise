import process from "node:process";
import { expect, test } from "@playwright/test";

const PASSWORD = "E2e-only-password-1";
const MINUTE = 60_000;

// Needs a real Ollama model, so it only runs when asked. Nothing here is faked.
test.skip(!process.env.E2E_AGENTS, "Set E2E_AGENTS=1 with Ollama running");

test("four agents prepare a student for a job", async ({ page }) => {
  test.setTimeout(15 * MINUTE);
  const problems = [];
  page.on("pageerror", (error) => problems.push(error.message));
  const shots = process.env.E2E_SCREENSHOTS;
  const shoot = (name) =>
    shots && page.screenshot({ path: `${shots}/${name}.png`, fullPage: true });
  const started = Date.now();
  const note = (text) =>
    console.log(`${Math.round((Date.now() - started) / 1000)} s: ${text}`);

  const email = `e2e-agents-${Date.now()}@example.com`;
  await page.goto("/register");
  await page.getByLabel(/full name/i).fill("E2E Student");
  await page.getByLabel(/email/i).fill(email);
  await page.getByLabel(/^password/i).fill(PASSWORD);
  await page.getByRole("button", { name: /create account/i }).click();
  await expect(page.getByText(/account created successfully/i)).toBeVisible();
  await page.getByLabel(/email/i).fill(email);
  await page.getByLabel(/^password/i).fill(PASSWORD);
  await page.getByRole("button", { name: /log in/i }).click();
  await expect(page.getByRole("button", { name: "Log out" })).toBeVisible();

  // A job whose skills are really assessed, so the agents have true facts.
  await page.goto("/opportunities/new");
  await page.getByLabel("Job Title").fill("Backend Intern");
  await page.getByLabel("Company").fill("Example Labs");
  await page.getByLabel("Job Description").fill("We use Docker and Git.");
  await page.locator("form button[type=submit]").click();
  const addForm = page.getByRole("form", { name: "Add requirement" });
  for (const text of ["Experience with Docker", "Comfortable using Git", "Punctual"]) {
    await addForm.getByLabel("Requirement", { exact: true }).fill(text);
    await addForm.getByRole("button", { name: "Add" }).click();
    await expect(
      page.getByRole("list", { name: "Requirements" }).getByText(text)
    ).toBeVisible();
  }
  await page.getByRole("button", { name: "Start Assessment for This Job" }).click();
  for (const number of [1, 2, 3, 4, 5, 6]) {
    const question = page.getByRole("group", { name: `Question ${number} of 6` });
    await expect(question).toBeVisible();
    const options = question.getByRole("radio");
    if (await options.count()) await options.last().check();
    else await question.getByLabel("Your answer").fill("not sure");
    await page
      .getByRole("button", { name: number < 6 ? "Next" : "Review Answers" })
      .click();
  }
  await page.getByRole("button", { name: "Submit Assessment" }).click();
  await expect(page).toHaveURL(/\/results$/);

  // Choose the job, and start all four agents.
  await page.getByRole("link", { name: "Dashboard", exact: true }).click();
  await page.getByRole("link", { name: "AI Workspace for Backend Intern" }).click();
  await expect(page.getByLabel("Job", { exact: true })).toHaveValue(/\d+/);
  await page.getByRole("button", { name: "Start the Agents" }).click();
  const agents = page.getByRole("list", { name: "Agents" }).getByRole("listitem");
  await expect(agents).toHaveCount(4);
  await expect(agents.first().getByText("Working...")).toBeVisible();
  await shoot("1-working");
  note("started");
  for (const index of [0, 1, 2, 3]) {
    await expect(agents.nth(index).getByText("Done", { exact: true })).toBeVisible({
      timeout: 4 * MINUTE,
    });
    note(`agent ${index + 1} done`);
  }
  await expect(page.getByRole("heading", { name: "What This Job Needs" })).toBeVisible();
  await expect(page.getByText("Not covered by Growwise")).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Your Preparation Plan" })
  ).toBeVisible();
  await shoot("2-agents-done");

  // A follow-up question to the Learning Agent.
  const lessons = page.getByRole("list", { name: "Explanations" });
  await expect(lessons.getByText(/Written by AI/)).toHaveCount(1);
  await page.getByLabel("Your Question").fill("Can you give me one simple example?");
  await page.getByRole("button", { name: "Ask the Tutor" }).click();
  await expect(lessons.getByText(/Written by AI/)).toHaveCount(2, {
    timeout: 3 * MINUTE,
  });
  note("tutor answered");

  // One interview question, answered and judged.
  const interview = page.getByRole("region", { name: "Mock Interview" });
  const question = await interview.getByRole("heading", { level: 3 }).innerText();
  expect(question).toMatch(/\?$/);
  await expect(interview.getByText("Checked question")).toBeVisible();
  await interview
    .getByLabel("Your Answer")
    .fill(
      "I am not completely sure. I think it helps a team to build and run the same " +
        "software everywhere, because every step is written down and can be repeated."
    );
  await interview.getByRole("button", { name: "Get Feedback" }).click();
  await expect(interview.getByRole("heading", { name: "Missing Ideas" })).toBeVisible({
    timeout: 4 * MINUTE,
  });
  await expect(interview.getByRole("rowheader", { name: "Key ideas" })).toBeVisible();
  await expect(interview.getByText(/never changes your skill levels/)).toBeVisible();
  note(`feedback on: ${question}`);

  // Everything is saved, so a reload shows it again.
  await page.reload();
  await expect(interview.getByRole("heading", { name: "Missing Ideas" })).toBeVisible();
  await expect(lessons.getByText(/Written by AI/)).toHaveCount(2);
  await shoot("3-feedback");

  // The next question is another one.
  await interview.getByRole("button", { name: "Ask Me Another Question" }).click();
  await expect(interview.getByText("Earlier questions (1)")).toBeVisible({
    timeout: 4 * MINUTE,
  });
  const next = interview.getByRole("heading", { level: 3 }).first();
  await expect(next).not.toHaveText(question);
  note(`next question: ${await next.innerText()}`);

  // A new run does not start with the question that was answered.
  await page.getByRole("button", { name: "Run Again" }).click();
  await expect(agents.first().getByText("Working...")).toBeVisible();
  await expect(agents.nth(3).getByText("Done", { exact: true })).toBeVisible({
    timeout: 8 * MINUTE,
  });
  await expect(next).toHaveText(/\?$/);
  await expect(next).not.toHaveText(question);
  note(`new run starts with: ${await next.innerText()}`);

  await page.getByRole("button", { name: "Log out" }).click();
  await expect(page.getByRole("heading", { name: /log in to growwise/i })).toBeVisible();
  expect(problems).toEqual([]);
});
