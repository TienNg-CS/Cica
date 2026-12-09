"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

import { api } from "./api";
import { useI18n } from "./i18n";
import type { Meta } from "./types";

interface MetaState {
  meta: Meta | null;
  error: boolean;
  label: (group: keyof Omit<Meta, "disclaimer" | "label_reader_enabled">, value: string) => string;
}

const MetaContext = createContext<MetaState>({ meta: null, error: false, label: (_, v) => v });

export function MetaProvider({ children }: { children: ReactNode }) {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [error, setError] = useState(false);
  const { lang } = useI18n();

  // Labels come from the backend in the chosen language, so reload them when it changes.
  useEffect(() => {
    let live = true;
    api
      .meta()
      .then((m) => live && (setMeta(m), setError(false)))
      .catch(() => live && setError(true));
    return () => {
      live = false;
    };
  }, [lang]);

  const label: MetaState["label"] = (group, value) =>
    meta?.[group].find((o) => o.value === value)?.label ?? value;

  return <MetaContext.Provider value={{ meta, error, label }}>{children}</MetaContext.Provider>;
}

export const useMeta = () => useContext(MetaContext);
