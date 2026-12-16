import axios from "axios";

/**
 * The API is always called through the page's own address: Vite forwards /api
 * in development, and the backend serves it there once deployed. The browser
 * then sends the login cookie by itself, and scripts never see it.
 */
const api = axios.create({
  baseURL: "/api",
  // Required by the backend for changes. Other sites cannot send this header.
  headers: { "X-Growwise-App": "1" },
});

let unauthorizedHandler = null;

export function setUnauthorizedHandler(handler) {
  unauthorizedHandler = handler;
}

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const isSignIn = error?.config?.url === "/auth/session";
    if (error?.response?.status === 401 && !isSignIn) {
      unauthorizedHandler?.();
    }
    return Promise.reject(error);
  }
);

export default api;
