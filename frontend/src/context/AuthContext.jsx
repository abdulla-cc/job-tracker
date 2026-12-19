/**
 * AuthContext: who is signed in, for the whole app.
 *
 * The session is an httpOnly cookie managed by the browser and the server, so
 * there is no token in JavaScript or localStorage. On load we ask the server
 * who we are; until it answers, `initializing` is true and protected pages wait.
 */

import { createContext, useContext, useEffect, useState } from "react";
import {
  login as apiLogin,
  register as apiRegister,
  demoLogin,
  fetchSession,
  logoutRequest,
} from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [initializing, setInitializing] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    // Earlier versions kept the token here, where any script could read it
    localStorage.removeItem("token");

    let cancelled = false;
    fetchSession().then((current) => {
      if (cancelled) return;
      setUser(current);
      setInitializing(false);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  const login = async (email, password) => {
    setLoading(true);
    setError(null);
    try {
      await apiLogin(email, password); // the server sets the session cookie
      const current = await fetchSession();
      if (!current) {
        throw new Error("Signed in, but the session could not be started. Please try again.");
      }
      setUser(current);
    } catch (err) {
      setError(err.message);
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const register = async (email, password) => {
    setLoading(true);
    setError(null);
    try {
      await apiRegister(email, password);
      // Auto-login after successful registration
      return await login(email, password);
    } catch (err) {
      setError(err.message);
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const startDemo = async () => {
    setLoading(true);
    setError(null);
    try {
      await demoLogin();
      const current = await fetchSession();
      if (!current) throw new Error("The demo could not be started. Please try again.");
      setUser(current);
    } catch (err) {
      setError(err.message);
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const logout = async () => {
    await logoutRequest();
    setUser(null);
    setError(null);
  };

  const value = {
    user,
    initializing,
    loading,
    error,
    isAuthenticated: !!user,
    login,
    register,
    startDemo,
    logout,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used inside <AuthProvider>");
  }
  return context;
}
