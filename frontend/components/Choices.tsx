"use client";

// Shared pickers for the skin profile: option cards (one choice) and concern toggles (many).

import { CheckIcon } from "lucide-react";

import { Label } from "@/components/ui/label";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { cn } from "@/lib/utils";

interface Option {
  value: string;
  label: string;
  hint?: string;
}

export function ChoiceCards({
  name,
  value,
  options,
  onChange,
  columns = 4,
}: {
  name: string;
  value: string;
  options: Option[];
  onChange: (value: string) => void;
  columns?: 2 | 3 | 4;
}) {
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
        return (
          <Label
            key={o.value}
            htmlFor={id}
            className={cn(
              "flex cursor-pointer items-start gap-3 rounded-lg border bg-card p-3 font-normal transition-colors",
              "hover:border-primary/50 has-[[data-state=checked]]:border-primary has-[[data-state=checked]]:bg-accent/60",
            )}
          >
            <RadioGroupItem id={id} value={o.value} className="mt-0.5" />
            <span className="grid gap-0.5">
              <span className="text-sm font-semibold">{o.label}</span>
              {o.hint && <span className="text-xs leading-snug text-muted-foreground">{o.hint}</span>}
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
              "inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-sm transition-colors outline-none",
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
