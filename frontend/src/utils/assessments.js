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
