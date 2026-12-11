"use client";

import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";

import { api } from "./api";
import { useI18n, type Lang } from "./i18n";
import type { Meta } from "./types";

interface MetaState {
  meta: Meta | null;
  error: boolean;
  label: (group: keyof Omit<Meta, "disclaimer" | "label_reader_enabled" | "texture_fit_weather">, value: string) => string;
}

const MetaContext = createContext<MetaState>({ meta: null, error: false, label: (_, v) => v });

export function MetaProvider({
  initialMeta = null,
  initialLang = "vi",
  children,
}: {
  initialMeta?: Meta | null;
  initialLang?: Lang;
  children: ReactNode;
}) {
  const [meta, setMeta] = useState<Meta | null>(initialMeta);
  const [error, setError] = useState(false);
  const { lang } = useI18n();
  const hydratedLang = useRef<Lang | null>(initialMeta ? initialLang : null);

  // Labels come from the backend in the chosen language, so reload them when it changes
  // (skipping the initial fetch if the server already provided meta for this language).
  useEffect(() => {
    if (hydratedLang.current === lang) {
      hydratedLang.current = null;
      return;
    }
    hydratedLang.current = null;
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
