"use client";

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";

import { ApiError, api } from "./api";
import { clearLocalData, loadToken, saveToken } from "./storage";
import type { User } from "./types";

type Status = "loading" | "signed-out" | "signed-in";

interface AuthState {
  status: Status;
  user: User | null;
  token: string | null;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string) => Promise<void>;
  loginWithGoogle: (credential: string) => Promise<void>;
  refresh: () => Promise<void>;
  /** Replace the signed-in user after a change made elsewhere (e.g. a new profile picture). */
  setUser: (user: User) => void;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<Status>("loading");
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);

  // Restore the session saved in this browser, if it is still valid.
  useEffect(() => {
    const saved = loadToken();
    if (!saved) {
      setStatus("signed-out");
      return;
    }
    api
      .me(saved)
      .then((u) => {
        setUser(u);
        setToken(saved);
        setStatus("signed-in");
      })
      .catch((e) => {
        if (e instanceof ApiError && e.status === 401) saveToken(null);
        setStatus("signed-out");
      });
  }, []);

  const signIn = useCallback((t: string, u: User) => {
    saveToken(t);
    setToken(t);
    setUser(u);
    setStatus("signed-in");
  }, []);

  const login = useCallback(
    async (email: string, password: string) => {
      const res = await api.login(email, password);
      signIn(res.token, res.user);
    },
    [signIn],
  );

  const register = useCallback(
    async (email: string, password: string) => {
      const res = await api.register(email, password);
      signIn(res.token, res.user);
    },
    [signIn],
  );

  const loginWithGoogle = useCallback(
    async (credential: string) => {
      const res = await api.googleLogin(credential);
      signIn(res.token, res.user);
    },
    [signIn],
  );

  // Re-read the user (for example after setting a password).
  const refresh = useCallback(async () => {
    if (token) setUser(await api.me(token));
  }, [token]);

  const logout = useCallback(async () => {
    const current = token;
    saveToken(null);
    clearLocalData();
    setToken(null);
    setUser(null);
    setStatus("signed-out");
    if (current) await api.logout(current).catch(() => undefined);
  }, [token]);

  return (
    <AuthContext.Provider value={{ status, user, token, login, register, loginWithGoogle, refresh, logout, setUser }}>{children}</AuthContext.Provider>
  );
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
