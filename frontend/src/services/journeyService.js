import api from "./api";
import { localToday } from "../utils/opportunities";

// The student's own day is sent, because the server may be in another timezone.

export async function getDashboard() {
  const response = await api.get("/dashboard", { params: { today: localToday() } });
  return response.data;
}

export async function getPreparationPlan(opportunityId) {
  const response = await api.get(
    `/opportunities/${encodeURIComponent(opportunityId)}/plan`,
    { params: { today: localToday() } }
  );
  return response.data;
}
