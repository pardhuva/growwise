import api from "./api";

export async function listOpportunities({ limit, offset }) {
  const response = await api.get("/opportunities", { params: { limit, offset } });
  return response.data;
}

export async function getOpportunity(id, options = {}) {
  const response = await api.get(`/opportunities/${encodeURIComponent(id)}`, {
    signal: options.signal,
  });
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

export async function setApplicationStatus(id, status) {
  await api.put(`/opportunities/${encodeURIComponent(id)}/application-status`, {
    application_status: status,
  });
}

export async function deleteOpportunity(id) {
  await api.delete(`/opportunities/${encodeURIComponent(id)}`);
}

function requirementsUrl(id) {
  return `/opportunities/${encodeURIComponent(id)}/requirements`;
}

export async function addRequirement(id, data) {
  const response = await api.post(requirementsUrl(id), data);
  return response.data;
}

export async function updateRequirement(id, requirementId, data) {
  const response = await api.put(`${requirementsUrl(id)}/${requirementId}`, data);
  return response.data;
}

export async function deleteRequirement(id, requirementId) {
  await api.delete(`${requirementsUrl(id)}/${requirementId}`);
}

function suggestionsUrl(id) {
  return `/opportunities/${encodeURIComponent(id)}/suggestions`;
}

export async function getSuggestions(id) {
  const response = await api.get(suggestionsUrl(id));
  return response.data;
}

export async function startSuggestions(id) {
  const response = await api.post(suggestionsUrl(id));
  return response.data;
}

export async function acceptSuggestion(id, suggestionId, data) {
  const response = await api.post(
    `${suggestionsUrl(id)}/${suggestionId}/accept`,
    data
  );
  return response.data;
}

export async function dismissSuggestion(id, suggestionId) {
  await api.post(`${suggestionsUrl(id)}/${suggestionId}/dismiss`);
}

export async function getGapReport(id) {
  const response = await api.get(
    `/opportunities/${encodeURIComponent(id)}/gap-report`
  );
  return response.data;
}

export async function checkResume(id, text) {
  const response = await api.post(
    `/opportunities/${encodeURIComponent(id)}/resume-check`,
    { text }
  );
  return response.data;
}
