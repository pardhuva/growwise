import api from "./api";
import { localToday } from "../utils/opportunities";

// The student's own day is sent, because the server may be in another timezone.

export async function getDashboard(options = {}) {
  const response = await api.get("/dashboard", {
    params: { today: localToday() },
    signal: options.signal,
  });
  return response.data;
}

export async function getPreparationPlan(opportunityId, options = {}) {
  const response = await api.get(
    `/opportunities/${encodeURIComponent(opportunityId)}/plan`,
    {
      params: { today: localToday() },
      signal: options.signal,
    }
  );
  return response.data;
}

export async function setStudyPlanTaskCompletion(
  opportunityId,
  taskKey,
  completed
) {
  const response = await api.put(
    `/opportunities/${encodeURIComponent(opportunityId)}/plan/tasks/${encodeURIComponent(taskKey)}`,
    { completed },
    { params: { today: localToday() } }
  );
  return response.data;
}
