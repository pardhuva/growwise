import api from "./api";

export async function startAssessment({
  career_field_id,
  technology_path_id,
  experience_level,
  question_count = 12,
  force_new = false,
}) {
  const response = await api.post("/assessments", {
    career_field_id,
    technology_path_id,
    experience_level,
    question_count,
    force_new,
  });
  return response.data;
}

export async function previewAssessment(selection) {
  const response = await api.get("/assessments/preview", { params: selection });
  return response.data;
}

export async function listMyAssessments() {
  const response = await api.get("/assessments");
  return response.data;
}

export async function getAssessment(assessmentId) {
  const response = await api.get(`/assessments/${assessmentId}`);
  return response.data;
}

export async function submitAssessment(assessmentId, answers) {
  const response = await api.post(`/assessments/${assessmentId}/submit`, {
    answers,
  });
  return response.data;
}

export async function getAssessmentResults(assessmentId) {
  const response = await api.get(`/assessments/${assessmentId}/results`);
  return response.data;
}

export async function previewTargetedAssessment(opportunityId) {
  const response = await api.get(
    `/opportunities/${encodeURIComponent(opportunityId)}/assessments/preview`
  );
  return response.data;
}

export async function startTargetedAssessment(opportunityId, options) {
  const response = await api.post(
    `/opportunities/${encodeURIComponent(opportunityId)}/assessments`,
    options
  );
  return response.data;
}
