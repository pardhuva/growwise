import { useCallback, useEffect, useState } from "react";
import { AuthContext } from "./AuthContext";
import { setUnauthorizedHandler } from "../services/api";
import {
  getCurrentUser,
  loginUser,
  logoutUser,
  registerUser,
} from "../services/authService";

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    setUnauthorizedHandler(() => setUser(null));
    return () => setUnauthorizedHandler(null);
  }, []);

  // Scripts cannot read the login cookie, so only the server knows who this is.
  useEffect(() => {
    let isMounted = true;
    // Earlier versions kept a login token here, where any script could read it.
    window.localStorage.removeItem("growwise_access_token");

    getCurrentUser()
      .catch(() => null)
      .then((currentUser) => {
        if (isMounted) {
          setUser(currentUser);
          setIsLoading(false);
        }
      });

    return () => {
      isMounted = false;
    };
  }, []);

  const login = useCallback(async (credentials) => {
    const currentUser = await loginUser(credentials);
    setUser(currentUser);
    return currentUser;
  }, []);

  // Only the server can remove the cookie. If that fails, the student is still
  // signed in, so the page must not claim otherwise.
  const logout = useCallback(async () => {
    await logoutUser();
    setUser(null);
  }, []);

  const value = {
    user,
    isAuthenticated: Boolean(user),
    isLoading,
    login,
    register: registerUser,
    logout,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
