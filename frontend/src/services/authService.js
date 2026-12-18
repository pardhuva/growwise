import api from "./api";

export async function registerUser({ name, email, password }) {
  const response = await api.post("/auth/register", {
    name,
    email,
    password,
  });
  return response.data;
}

export async function loginUser({ email, password }) {
  const formData = new URLSearchParams();
  formData.append("username", email);
  formData.append("password", password);

  const response = await api.post("/auth/session", formData, {
    headers: {
      "Content-Type": "application/x-www-form-urlencoded",
    },
  });
  return response.data;
}

export async function logoutUser() {
  await api.delete("/auth/session");
}

export async function getCurrentUser(options = {}) {
  const response = await api.get("/auth/me", { signal: options.signal });
  return response.data;
}
