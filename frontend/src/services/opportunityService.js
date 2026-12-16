import api from "./api";

export async function listOpportunities({ limit, offset }) {
  const response = await api.get("/opportunities", { params: { limit, offset } });
  return response.data;
}

export async function getOpportunity(id) {
  const response = await api.get(`/opportunities/${encodeURIComponent(id)}`);
  return response.data;
}

export async function createOpportunity(data) {
  const response = await api.post("/opportunities", data);
  return response.data;
}

export async function updateOpportunity(id, data) {
  const response = await api.put(`/opportunities/${encodeURIComponent(id)}`, data);
  return response.data;
}

export async function deleteOpportunity(id) {
  await api.delete(`/opportunities/${encodeURIComponent(id)}`);
}
