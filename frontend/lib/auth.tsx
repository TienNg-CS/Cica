"use client";

import { createContext, useCallback, useContext, useState, type ReactNode } from "react";

import { api } from "./api";
import { clearLocalData } from "./storage";
import type { RegisterPendingResponse, User } from "./types";

type Status = "signed-out" | "signed-in";

interface AuthState {
  status: Status;
  user: User | null;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string) => Promise<RegisterPendingResponse>;
  verifyEmail: (email: string, code: string) => Promise<void>;
  loginWithGoogle: (credential: string) => Promise<void>;
  refresh: () => Promise<void>;
  /** Replace the signed-in user after a change made elsewhere (e.g. a new profile picture). */
  setUser: (user: User) => void;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({
  initialUser,
  children,
}: {
  initialUser: User | null;
  children: ReactNode;
}) {
  const [user, setUserState] = useState<User | null>(initialUser);
  const status: Status = user ? "signed-in" : "signed-out";

  const setUser = useCallback((u: User) => {
    setUserState(u);
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const res = await api.login(email, password);
    setUserState(res.user);
  }, []);

  const register = useCallback(async (email: string, password: string) => {
    return api.register(email, password);
  }, []);

  const verifyEmail = useCallback(async (email: string, code: string) => {
    const res = await api.verifyEmail(email, code);
    setUserState(res.user);
  }, []);

  const loginWithGoogle = useCallback(async (credential: string) => {
    const res = await api.googleLogin(credential);
    setUserState(res.user);
  }, []);

  // Re-read the user (for example after setting a password).
  const refresh = useCallback(async () => {
    if (status === "signed-in") setUserState(await api.me());
  }, [status]);

  const logout = useCallback(async () => {
    clearLocalData();
    setUserState(null);
    await api.logout().catch(() => undefined);
  }, []);

  return (
    <AuthContext.Provider value={{ status, user, login, register, verifyEmail, loginWithGoogle, refresh, logout, setUser }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
