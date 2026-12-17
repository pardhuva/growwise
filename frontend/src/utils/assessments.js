const SCOPE_LABELS = { common: "Common", path_specific: "Path-Specific" };

/** Name an assessment: the job it was for, or its career track. */
export function describeAssessment(assessment) {
  return (
    assessment.focus_label ??
    `${assessment.career_field_name} — ${assessment.technology_path_name}`
  );
}

/** Label a skill's place in a career track. Empty for targeted assessments. */
export function formatSkillScope(scope) {
  return SCOPE_LABELS[scope] ?? "";
}

/** Multiple-choice answers are letters, so add the text they stood for. */
export function describeAnswer(review, answer) {
  if (!answer) return "Not answered";
  const option = review.options?.find(
    (item) => item.key.toLowerCase() === answer.trim().toLowerCase()
  );
  return option ? `${option.key}. ${option.text}` : answer;
}

export function isAnswered(answer) {
  return typeof answer === "string" && answer.trim().length > 0;
}
