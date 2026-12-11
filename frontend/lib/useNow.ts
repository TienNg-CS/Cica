"use client";

import { useSyncExternalStore } from "react";

// The current time as the person's browser sees it, or null during server rendering and
// hydration. The server runs in another time zone (UTC on Codespaces and most hosts), so
// anything that depends on the hour or the day must wait for the browser, or React reports a
// hydration mismatch ("Chào buổi chiều" on the server vs "Chào buổi tối" in Vietnam).

let now: Date | null = null;
const listeners = new Set<() => void>();
let timer: ReturnType<typeof setInterval> | undefined;

function tick() {
  now = new Date();
  listeners.forEach((l) => l());
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  if (listeners.size === 1) {
    tick();
    // Once a minute is enough for greetings and "today".
    timer = setInterval(tick, 60_000);
  }
  return () => {
    listeners.delete(listener);
    if (listeners.size === 0) clearInterval(timer);
  };
}

export function useNow(): Date | null {
  return useSyncExternalStore(subscribe, () => now, () => null);
}
