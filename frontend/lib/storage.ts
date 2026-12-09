// Per-browser persistence of the profile and the routine being built.
// localStorage can be unavailable (private mode, blocked storage), so every access is guarded.
//
// Each frame sent by the RAG service gets its own scope, so opening a frame link never
// overwrites the routine a person was building on their own.

import { normalizeProfile, type Profile, type Routine } from "./types";

const PROFILE_KEY = "skincare.profile.v1";
const ROUTINE_KEY = "skincare.routine.v1";

function read<T>(key: string): T | null {
  try {
    const raw = window.localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : null;
  } catch {
    return null;
  }
}

function write(key: string, value: unknown): void {
  try {
    window.localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // storage unavailable: the app still works for this visit
  }
}

const scoped = (key: string, frameId?: string | null) => (frameId ? `${key}.frame.${frameId}` : key);

export const loadProfile = (frameId?: string | null) => normalizeProfile(read<Profile>(scoped(PROFILE_KEY, frameId)));
export const saveProfile = (profile: Profile, frameId?: string | null) => write(scoped(PROFILE_KEY, frameId), profile);

export function loadRoutine(frameId?: string | null): Routine | null {
  const routine = read<Routine>(scoped(ROUTINE_KEY, frameId));
  if (!routine || !Array.isArray(routine.am) || !Array.isArray(routine.pm)) return null;
  return routine;
}
export const saveRoutine = (routine: Routine, frameId?: string | null) => write(scoped(ROUTINE_KEY, frameId), routine);

const TOKEN_KEY = "skincare.token.v1";

export function loadToken(): string | null {
  try {
    return window.localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function saveToken(token: string | null): void {
  try {
    if (token) window.localStorage.setItem(TOKEN_KEY, token);
    else window.localStorage.removeItem(TOKEN_KEY);
  } catch {
    // storage unavailable: the person stays signed in for this visit only
  }
}

/** Forget everything this browser saved, so the next person on a shared device starts clean. */
export function clearLocalData(): void {
  try {
    for (const key of Object.keys(window.localStorage)) {
      if (key.startsWith("skincare.")) window.localStorage.removeItem(key);
    }
  } catch {
    // nothing to clear
  }
}
