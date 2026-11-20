"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

import { api } from "./api";
import type { Meta } from "./types";

interface MetaState {
  meta: Meta | null;
  error: boolean;
  label: (group: keyof Omit<Meta, "disclaimer">, value: string) => string;
}

const MetaContext = createContext<MetaState>({ meta: null, error: false, label: (_, v) => v });

export function MetaProvider({ children }: { children: ReactNode }) {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    api.meta().then(setMeta).catch(() => setError(true));
  }, []);

  const label: MetaState["label"] = (group, value) =>
    meta?.[group].find((o) => o.value === value)?.label ?? value;

  return <MetaContext.Provider value={{ meta, error, label }}>{children}</MetaContext.Provider>;
}

export const useMeta = () => useContext(MetaContext);
