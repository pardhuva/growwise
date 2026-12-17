import api from "./api";

export async function getCareerFields() {
  const response = await api.get("/career-fields");
  return response.data;
}

export async function getTechnologyPaths(fieldId) {
  const response = await api.get(`/career-fields/${fieldId}/technology-paths`);
  return response.data;
}

export async function getTechnologyPathSkills(pathId) {
  const response = await api.get(`/technology-paths/${pathId}/skills`);
  return response.data;
}

export async function listSkills() {
  const response = await api.get("/skills");
  return response.data;
}
