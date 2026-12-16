export const AGENTS = [
  {
    key: "opportunity",
    name: "Opportunity Intelligence Agent",
    task: "Explains what the job needs, and where you stand",
  },
  {
    key: "planning",
    name: "Planning Agent",
    task: "Turns your gaps into things to do before the deadline",
  },
  {
    key: "learning",
    name: "Learning Agent",
    task: "Explains the first skill and answers your questions",
  },
  {
    key: "interview",
    name: "Interview Agent",
    task: "Asks you a question and gives feedback on your answer",
  },
];

const ERROR_TEXTS = {
  timeout: "The AI model took too long to answer.",
  unavailable: "The AI model is not running on the server.",
  busy: "The AI model is busy with someone else's request.",
  invalid_output:
    "The AI model's answer did not pass our checks, so it is not shown.",
  interrupted: "The server restarted before this was finished.",
  error: "Something went wrong.",
};

export function describeAgentError(code) {
  return ERROR_TEXTS[code] ?? ERROR_TEXTS.error;
}

export const isUnfinished = (step) =>
  step.status === "pending" || step.status === "running";

/** The steps with this action that have something to show, oldest first. */
export const withOutput = (steps, action) =>
  steps.filter((step) => step.action === action && step.output);
