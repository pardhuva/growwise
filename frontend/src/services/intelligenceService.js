import api from "./api";

export async function getSkillIntelligence() {
  const response = await api.get("/intelligence/skills");
  return response.data;
}

export async function getSkillDetail(skillId) {
  const response = await api.get(`/intelligence/skills/${skillId}`);
  return response.data;
}

export async function getProgressHistory(skillId = null) {
  const params = skillId ? { skill_id: skillId } : undefined;
  const response = await api.get("/intelligence/progress", { params });
  return response.data;
}

export async function getRevisionRecommendations() {
  const response = await api.get("/intelligence/revision-recommendations");
  return response.data;
}
