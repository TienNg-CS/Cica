"use client";

// Vietnamese / English switch. Text is written in place as t("Tiếng Việt", "English"), so both
// languages sit side by side in the component that shows them. The choice is kept in
// localStorage and sent to the backend on every request (Accept-Language), so labels, scores
// and ingredient notes from the API come back in the same language.

import { useCallback, useEffect, useSyncExternalStore } from "react";

import { LANG_COOKIE } from "./routes";

export type Lang = "vi" | "en";
export const LANGS: Lang[] = ["vi", "en"];

const KEY = "skincare.lang.v1";
const listeners = new Set<() => void>();
let current: Lang = "vi";
let loaded = false;

function writeLangCookie(lang: Lang) {
  if (typeof document === "undefined") return;
  document.cookie = `${LANG_COOKIE}=${lang}; Path=/; Max-Age=31536000; SameSite=Lax`;
}

function load() {
  if (loaded || typeof window === "undefined") return;
  loaded = true;
  try {
    const stored = window.localStorage.getItem(KEY);
    if (stored === "vi" || stored === "en") {
      current = stored;
      writeLangCookie(stored);
    }
  } catch {
    // Storage blocked: stay on Vietnamese.
  }
}

/** Language for code outside React (the API client). */
export function getLang(): Lang {
  load();
  return current;
}

export function setLang(lang: Lang) {
  load();
  if (lang === current) return;
  current = lang;
  writeLangCookie(lang);
  try {
    window.localStorage.setItem(KEY, lang);
  } catch {
    // Not persisted; still switches for this visit.
  }
  listeners.forEach((fn) => fn());
}

function subscribe(fn: () => void) {
  listeners.add(fn);
  // Keep tabs in sync.
  const onStorage = (e: StorageEvent) => {
    if (e.key === KEY && (e.newValue === "vi" || e.newValue === "en") && e.newValue !== current) {
      current = e.newValue;
      fn();
    }
  };
  window.addEventListener("storage", onStorage);
  return () => {
    listeners.delete(fn);
    window.removeEventListener("storage", onStorage);
  };
}

/** A pair of texts, for constants defined outside components. */
export interface Text {
  vi: string;
  en: string;
}

export const tr = (lang: Lang, text: Text) => text[lang];

export function useI18n() {
  // The server always renders Vietnamese; the stored choice applies right after hydration.
  const lang = useSyncExternalStore(subscribe, getLang, () => "vi" as Lang);
  const t = useCallback((vi: string, en: string) => (lang === "en" ? en : vi), [lang]);
  const pick = useCallback((text: Text) => text[lang], [lang]);
  return { lang, setLang, t, pick, locale: lang === "en" ? "en-US" : "vi-VN" };
}

/** Keeps <html lang> in step with the chosen language. */
export function HtmlLang() {
  const { lang } = useI18n();
  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);
  return null;
}
