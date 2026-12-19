import api from "./api";
import { localToday } from "../utils/opportunities";

function agentsUrl(opportunityId) {
  return `/opportunities/${encodeURIComponent(opportunityId)}/agents`;
}

// The student's own day is sent, because the plan starts on it.
const today = () => ({ params: { today: localToday() } });

export async function getAiHealth() {
  try {
    const response = await api.get("/teaching/health");
    return response.data;
  } catch (error) {
    if ([429, 502, 503, 504].includes(error?.response?.status)) {
      return {
        status: "unavailable",
        available: false,
        model: null,
        model_available: false,
      };
    }
    return null;
  }
}

export async function getWorkspace(opportunityId) {
  const response = await api.get(agentsUrl(opportunityId), today());
  return response.data;
}

export async function startAgents(opportunityId) {
  const response = await api.post(
    `${agentsUrl(opportunityId)}/runs`,
    undefined,
    today()
  );
  return response.data;
}

export async function askTutor(opportunityId, skillId, question) {
  const response = await api.post(`${agentsUrl(opportunityId)}/explanations`, {
    skill_id: skillId,
    question: question || null,
  });
  return response.data;
}

export async function askInterviewer(opportunityId, skillId) {
  const response = await api.post(
    `${agentsUrl(opportunityId)}/interview/questions`,
    { skill_id: skillId }
  );
  return response.data;
}

export async function answerInterviewer(opportunityId, questionStepId, answer) {
  const response = await api.post(
    `${agentsUrl(opportunityId)}/interview/answers`,
    { question_step_id: questionStepId, answer }
  );
  return response.data;
}
