import { expect, test } from "@playwright/test";

const PASSWORD = "E2e-only-password-1";

async function openJob(page) {
  await page.getByRole("link", { name: "Opportunities", exact: true }).click();
  await page.getByRole("link", { name: /Backend Intern/ }).first().click();
  await expect(page.getByRole("heading", { name: "Your Readiness" })).toBeVisible();
}

test("a new student goes from a job to a readiness report", async ({ page, context }) => {
  const problems = [];
  page.on("pageerror", (error) => problems.push(error.message));
  page.on("console", (message) => {
    if (message.text().includes("Content Security Policy")) problems.push(message.text());
  });
  const email = `e2e-${Date.now()}@example.com`;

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
  await expect(page.getByRole("link", { name: "Set Up Profile" })).toBeVisible();

  // Scripts can see neither the session cookie nor any stored token.
  const [cookie] = await context.cookies();
  expect(cookie).toMatchObject({ name: "growwise_session", httpOnly: true });
  expect(await page.evaluate(() => document.cookie + localStorage.length)).toBe("0");

  await page.goto("/opportunities/new");
  await page.getByLabel("Job Title").fill("Backend Intern");
  await page.getByLabel("Company").fill("Example Labs");
  await page.getByLabel("Job Description").fill("We use Docker and Git. B.Tech needed.");
  await page.locator("form button[type=submit]").click();
  await expect(page.getByRole("heading", { name: "Your Readiness" })).toBeVisible();

  const addForm = page.getByRole("form", { name: "Add requirement" });
  const requirements = page.getByRole("list", { name: "Requirements" });
  for (const [text, kind] of [
    ["Experience with Docker", "skill"],
    ["Comfortable using Git", "skill"],
    ["B.Tech in computer science", "qualification"],
  ]) {
    await addForm.getByLabel("Requirement", { exact: true }).fill(text);
    await addForm.getByLabel("Type").selectOption(kind);
    await addForm.getByRole("button", { name: "Add" }).click();
    await expect(requirements.getByText(text)).toBeVisible();
  }
  await expect(requirements.getByText("Not verified yet")).toHaveCount(2);
  await expect(page.getByText("Not enough evidence", { exact: true })).toBeVisible();
  await expect(page.getByText(/Not enough evidence yet on Docker, Git/)).toBeVisible();

  await page.getByRole("button", { name: "Start Assessment for This Job" }).click();
  const answerQuestion = async (number) => {
    const question = page.getByRole("group", { name: `Question ${number} of 6` });
    await expect(question).toBeVisible();
    const options = question.getByRole("radio");
    if (await options.count()) await options.first().check();
    else await question.getByLabel("Your answer").fill("not sure");
  };
  for (const number of [1, 2, 3]) {
    await answerQuestion(number);
    await page.getByRole("button", { name: "Next" }).click();
  }
  await expect(page.getByText("All answers saved.")).toBeVisible();

  // Answers survive a reload, which opens the first blank question.
  await page.reload();
  await expect(page.getByText("3 of 6 answered")).toBeVisible();
  await answerQuestion(4);
  await page.getByRole("button", { name: "Review", exact: true }).click();
  await expect(page.getByText("2 questions are blank.")).toBeVisible();
  await page.getByRole("button", { name: "Go to Blank Question" }).click();
  await answerQuestion(5);
  await page.getByRole("button", { name: "Next" }).click();
  await answerQuestion(6);
  await page.getByRole("button", { name: "Review Answers" }).click();
  await page.getByRole("button", { name: "Submit Assessment" }).click();
  await expect(page).toHaveURL(/\/results$/);

  // Each skill now has three answers, so the whole job can be judged.
  await openJob(page);
  await expect(page.getByText("100%", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("Not enough evidence")).toHaveCount(0);
  await expect(requirements.getByText("Not verified yet")).toHaveCount(0);

  // The status is kept, and the dashboard shows the job with it.
  await page.getByLabel("Application Status").selectOption("Preparing");
  await expect(page.getByText("Saved.", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "Dashboard", exact: true }).click();
  await expect(page.getByText(/of 2 requirements met/)).toBeVisible();
  await expect(page.getByText("Preparing", { exact: true })).toBeVisible();

  // The resume check names what the job needs, and keeps nothing.
  await page.getByRole("link", { name: "Resume Check for Backend Intern" }).click();
  await page.getByLabel("Resume Text").fill("Deployed two projects with Docker and Java.");
  await page.getByRole("button", { name: "Check Resume" }).click();
  await expect(page.getByText("Your resume names 1 of 2.")).toBeVisible();
  await expect(page.getByText("Other Skills on Your Resume")).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Resume Text")).toHaveValue("");
  await openJob(page);

  // The session survives a reload, and ends at logout.
  await page.reload();
  await expect(page.getByRole("heading", { name: "Your Readiness" })).toBeVisible();
  const jobUrl = page.url();
  await page.getByRole("button", { name: "Log out" }).click();
  await expect(page.getByRole("heading", { name: /log in to growwise/i })).toBeVisible();
  await page.goto(jobUrl);
  await expect(page.getByRole("heading", { name: /log in to growwise/i })).toBeVisible();

  expect(problems).toEqual([]);
});
