"use client";

// Shared pickers for the skin profile: option cards (one choice) and concern toggles (many).

import { CheckIcon, type LucideIcon } from "lucide-react";

import { Label } from "@/components/ui/label";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { cn } from "@/lib/utils";

interface Option {
  value: string;
  label: string;
  hint?: string;
  icon?: LucideIcon;
}

export function ChoiceCards({
  name,
  value,
  options,
  onChange,
  columns = 4,
  size = "md",
}: {
  name: string;
  value: string;
  options: Option[];
  onChange: (value: string) => void;
  columns?: 2 | 3 | 4;
  /** "lg": taller cards with the icon on top, used one question at a time in the quiz. */
  size?: "md" | "lg";
}) {
  const lg = size === "lg";
  return (
    <RadioGroup
      name={name}
      value={value}
      onValueChange={onChange}
      className={cn(
        "grid gap-2",
        columns === 4 && "grid-cols-2 lg:grid-cols-4",
        columns === 3 && "grid-cols-1 sm:grid-cols-3",
        columns === 2 && "grid-cols-1 sm:grid-cols-2",
      )}
    >
      {options.map((o) => {
        const id = `${name}-${o.value}`;
        const Icon = o.icon;
        return (
          <Label
            key={o.value}
            htmlFor={id}
            className={cn(
              "group/choice relative flex cursor-pointer items-start gap-3 rounded-lg border bg-card p-3 font-normal",
              "transition-[border-color,background-color,box-shadow,transform] duration-200 active:scale-[0.98]",
              "hover:border-primary/50 has-[[data-state=checked]]:border-primary has-[[data-state=checked]]:bg-accent/60",
              lg && "min-h-36 flex-col gap-3 rounded-2xl p-4 hover:-translate-y-0.5 hover:shadow-md has-[[data-state=checked]]:shadow-[0_8px_24px_-12px_var(--primary)]",
            )}
          >
            <RadioGroupItem id={id} value={o.value} className={cn("mt-0.5", lg && "absolute top-4 right-4 mt-0")} />
            {Icon && (
              <span
                aria-hidden="true"
                className={cn(
                  "grid shrink-0 place-items-center rounded-xl bg-muted text-muted-foreground transition-colors duration-200",
                  "group-has-[[data-state=checked]]/choice:bg-primary group-has-[[data-state=checked]]/choice:text-primary-foreground",
                  lg ? "size-11" : "size-8",
                )}
              >
                <Icon className={lg ? "size-5.5" : "size-4"} />
              </span>
            )}
            <span className="grid gap-0.5">
              <span className={cn("font-semibold", lg ? "text-base" : "text-sm")}>{o.label}</span>
              {o.hint && <span className={cn("leading-snug text-muted-foreground", lg ? "text-sm" : "text-xs")}>{o.hint}</span>}
            </span>
          </Label>
        );
      })}
    </RadioGroup>
  );
}

export function ToggleChips({
  options,
  selected,
  onToggle,
  label,
}: {
  options: Option[];
  selected: string[];
  onToggle: (value: string) => void;
  label: string;
}) {
  return (
    <div className="flex flex-wrap gap-2" role="group" aria-label={label}>
      {options.map((o) => {
        const on = selected.includes(o.value);
        return (
          <button
            key={o.value}
            type="button"
            aria-pressed={on}
            onClick={() => onToggle(o.value)}
            className={cn(
              "inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-sm transition-[color,background-color,border-color,transform] duration-200 outline-none active:scale-95",
              "focus-visible:ring-3 focus-visible:ring-ring/50",
              on
                ? "border-primary bg-primary text-primary-foreground"
                : "border-border bg-card text-foreground hover:border-primary/50",
            )}
          >
            {on && <CheckIcon className="size-3.5" aria-hidden="true" />}
            {o.label}
          </button>
        );
      })}
    </div>
  );
}
