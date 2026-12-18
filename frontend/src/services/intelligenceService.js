import api from "./api";

export async function getSkillIntelligence(options = {}) {
  const response = await api.get("/intelligence/skills", {
    signal: options.signal,
  });
  return response.data;
}

export async function getSkillDetail(skillId, options = {}) {
  const response = await api.get(`/intelligence/skills/${skillId}`, {
    signal: options.signal,
  });
  return response.data;
}

export async function getProgressHistory(skillId = null, options = {}) {
  const params = skillId ? { skill_id: skillId } : undefined;
  const response = await api.get("/intelligence/progress", {
    params,
    signal: options.signal,
  });
  return response.data;
}

export async function getRevisionRecommendations(options = {}) {
  const response = await api.get("/intelligence/revision-recommendations", {
    signal: options.signal,
  });
  return response.data;
}
