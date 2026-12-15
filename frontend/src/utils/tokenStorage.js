/**
 * Token storage helper for local development.
 *
 * Security limitation:
 * Storing JWT access tokens in browser `localStorage` makes them accessible to
 * any JavaScript executing on the page (XSS risk). For this local development
 * prototype it keeps the session simple across refreshes, while a production
 * deployment should move tokens to `HttpOnly`, `Secure`, `SameSite` cookies.
 */
const TOKEN_STORAGE_KEY = "growwise_access_token";

export function getToken() {
  try {
    return window.localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setToken(token) {
  if (!token) {
    return;
  }
  window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
}

export function removeToken() {
  window.localStorage.removeItem(TOKEN_STORAGE_KEY);
}
