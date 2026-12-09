"use client";

import { LanguagesIcon } from "lucide-react";

import { useI18n, type Lang } from "@/lib/i18n";
import { cn } from "@/lib/utils";

const OPTIONS: { value: Lang; short: string; name: string }[] = [
  { value: "vi", short: "VI", name: "Tiếng Việt" },
  { value: "en", short: "EN", name: "English" },
];

/** Two-button VI / EN switch. Each button is named in its own language so either reader finds it. */
export function LanguageSwitch({ className }: { className?: string }) {
  const { lang, setLang, t } = useI18n();
  return (
    <div
      role="group"
      aria-label={t("Ngôn ngữ", "Language")}
      className={cn("inline-flex h-8 items-center gap-0.5 rounded-full border bg-card p-0.5", className)}
    >
      <LanguagesIcon className="mx-1 size-3.5 text-muted-foreground" aria-hidden="true" />
      {OPTIONS.map((o) => (
        <button
          key={o.value}
          type="button"
          lang={o.value}
          aria-pressed={lang === o.value}
          aria-label={o.name}
          title={o.name}
          onClick={() => setLang(o.value)}
          className={cn(
            "h-6 min-w-8 rounded-full px-2 text-xs font-semibold transition-colors outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
            lang === o.value ? "bg-primary text-primary-foreground" : "text-muted-foreground hover:text-foreground",
          )}
        >
          {o.short}
        </button>
      ))}
    </div>
  );
}
