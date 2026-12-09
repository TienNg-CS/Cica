"use client";

// Account preferences that change how the app looks and behaves: theme, motion, the "today"
// card. Kept in localStorage so they apply instantly (even before sign-in), and synced to the
// account (GET/PUT /me/preferences) so every device gets the same choices.

import { useEffect, useRef, useState, useSyncExternalStore } from "react";

import { api } from "./api";
import { useAuth } from "./auth";
import { getLang, setLang, useI18n } from "./i18n";
import type { Preferences } from "./types";

export const PREFS_KEY = "skincare.prefs.v1";

export const DEFAULT_PREFS: Omit<Preferences, "language"> = {
  theme: "system",
  motion: "system",
  show_today: true,
  security_emails: true,
};

type LocalPrefs = typeof DEFAULT_PREFS;

const listeners = new Set<() => void>();
let current: LocalPrefs = DEFAULT_PREFS;
let loaded = false;

function load() {
  if (loaded || typeof window === "undefined") return;
  loaded = true;
  try {
    const raw = window.localStorage.getItem(PREFS_KEY);
    if (raw) current = { ...DEFAULT_PREFS, ...JSON.parse(raw) };
  } catch {
    // Storage blocked or bad JSON: defaults.
  }
}

export function getPrefs(): LocalPrefs {
  load();
  return current;
}

export function setPrefs(patch: Partial<LocalPrefs>) {
  load();
  const next = { ...current, ...patch };
  if (JSON.stringify(next) === JSON.stringify(current)) return;
  current = next;
  try {
    window.localStorage.setItem(PREFS_KEY, JSON.stringify(current));
  } catch {
    // Not persisted; still applies for this visit.
  }
  listeners.forEach((fn) => fn());
}

function subscribe(fn: () => void) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

export function usePrefs() {
  const prefs = useSyncExternalStore(subscribe, getPrefs, () => DEFAULT_PREFS);
  return { prefs, setPrefs };
}

/** Resolved theme for the page: the stored choice, or the device's setting for "system". */
function resolveTheme(theme: LocalPrefs["theme"]): "light" | "dark" {
  if (theme !== "system") return theme;
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

/**
 * Runs before the first paint (inlined in <head>) so a dark theme never flashes light.
 * Must stay self-contained: it is serialised into the page as a string.
 */
export const THEME_BOOT_SCRIPT = `(function(){try{var p=JSON.parse(localStorage.getItem(${JSON.stringify(PREFS_KEY)})||"{}");var t=p.theme||"system";if(t==="system")t=matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light";document.documentElement.dataset.theme=t;if(p.motion==="reduce")document.documentElement.dataset.motion="reduce";}catch(e){}})();`;

/** Keeps <html data-theme / data-motion> in step with the preferences and the device. */
export function ApplyPrefs() {
  const { prefs } = usePrefs();
  useEffect(() => {
    const apply = () => (document.documentElement.dataset.theme = resolveTheme(prefs.theme));
    apply();
    if (prefs.theme !== "system") return;
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    media.addEventListener("change", apply);
    return () => media.removeEventListener("change", apply);
  }, [prefs.theme]);
  useEffect(() => {
    if (prefs.motion === "reduce") document.documentElement.dataset.motion = "reduce";
    else delete document.documentElement.dataset.motion;
  }, [prefs.motion]);
  return null;
}

export type SyncState = "idle" | "saving" | "saved" | "error";
const syncListeners = new Set<() => void>();
let syncState: SyncState = "idle";
function setSyncState(s: SyncState) {
  syncState = s;
  syncListeners.forEach((fn) => fn());
}
export function usePrefsSyncState(): SyncState {
  return useSyncExternalStore(
    (fn) => (syncListeners.add(fn), () => syncListeners.delete(fn)),
    () => syncState,
    () => "idle" as SyncState,
  );
}

/**
 * When signed in: load the account's preferences once and apply them, then save every change
 * (including the language picked in the header) back to the account.
 */
export function PrefsSync() {
  const { token, status } = useAuth();
  const { prefs } = usePrefs();
  const { lang } = useI18n();
  const [ready, setReady] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  // What the account already has, so loading it does not trigger a save right back.
  const synced = useRef("");

  useEffect(() => {
    setReady(false);
    if (status !== "signed-in" || !token) return;
    let live = true;
    api
      .getPreferences(token)
      .then((server) => {
        if (!live) return;
        const { language, ...rest } = server;
        setPrefs(rest);
        if (language && language !== getLang()) setLang(language);
        synced.current = JSON.stringify({ ...getPrefs(), language: language ?? getLang() });
        setReady(true);
      })
      .catch(() => live && setReady(true));
    return () => {
      live = false;
    };
  }, [status, token]);

  useEffect(() => {
    if (!ready || !token) return;
    const payload = { ...prefs, language: lang };
    const json = JSON.stringify(payload);
    if (json === synced.current) return;
    if (timer.current) clearTimeout(timer.current);
    setSyncState("saving");
    timer.current = setTimeout(() => {
      api
        .putPreferences(token, payload)
        .then(() => {
          synced.current = json;
          setSyncState("saved");
        })
        .catch(() => setSyncState("error"));
    }, 400);
    return () => {
      if (timer.current) clearTimeout(timer.current);
    };
  }, [ready, token, prefs, lang]);

  return null;
}
