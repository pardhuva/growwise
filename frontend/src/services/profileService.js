import api from "./api";

export async function getMyProfile() {
  const response = await api.get("/profiles/me");
  return response.data;
}

export async function createMyProfile(profileData) {
  const response = await api.post("/profiles/me", profileData);
  return response.data;
}

export async function updateMyProfile(profileData) {
  const response = await api.put("/profiles/me", profileData);
  return response.data;
}
