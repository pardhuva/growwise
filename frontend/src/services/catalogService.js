import api from "./api";

export async function getCareerFields(options = {}) {
  const response = await api.get("/career-fields", { signal: options.signal });
  return response.data;
}

export async function getTechnologyPaths(fieldId, options = {}) {
  const response = await api.get(`/career-fields/${fieldId}/technology-paths`, {
    signal: options.signal,
  });
  return response.data;
}

export async function getTechnologyPathSkills(pathId, options = {}) {
  const response = await api.get(`/technology-paths/${pathId}/skills`, {
    signal: options.signal,
  });
  return response.data;
}

export async function listSkills() {
  const response = await api.get("/skills");
  return response.data;
}
