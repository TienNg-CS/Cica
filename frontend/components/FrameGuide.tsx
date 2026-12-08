"use client";

import { CheckCircle2Icon, CircleIcon } from "lucide-react";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useMeta } from "@/lib/meta";
import type { Product, Routine, Session, StoredFrame } from "@/lib/types";

interface Props {
  frame: StoredFrame;
  routine: Routine;
  products: Record<string, Product>;
  onPickCategory: (category: string) => void;
}

const TITLES: Record<Session, string> = { am: "Sáng", pm: "Tối" };

export function FrameGuide({ frame, routine, products, onPickCategory }: Props) {
  const { label } = useMeta();

  return (
    <Card aria-labelledby="frame-heading">
      <CardHeader>
        <CardTitle id="frame-heading">Khung routine gợi ý</CardTitle>
        {frame.notes && <CardDescription>{frame.notes}</CardDescription>}
      </CardHeader>
      <CardContent className="grid gap-4 sm:grid-cols-2">
        {(["am", "pm"] as const).map((session) => (
          <div key={session}>
            <h3 className="mb-2 text-sm font-semibold">{TITLES[session]}</h3>
            {frame[session].length === 0 ? (
              <p className="text-sm text-muted-foreground">Không có gợi ý.</p>
            ) : (
              <ol className="grid gap-1.5">
                {frame[session].map((step, i) => {
                  const done = routine[session].some((id) => products[id]?.category === step.category);
                  return (
                    <li key={`${step.category}-${i}`} data-testid="frame-step" data-done={done || undefined} className="flex items-start gap-2 text-sm">
                      {done ? (
                        <CheckCircle2Icon className="mt-0.5 size-4 shrink-0 text-good" aria-label="Đã có" />
                      ) : (
                        <CircleIcon className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-label="Chưa có" />
                      )}
                      <span>
                        <button type="button" className="font-medium text-primary underline-offset-4 hover:underline" onClick={() => onPickCategory(step.category)}>
                          {label("categories", step.category)}
                        </button>
                        {step.suggested_actives.length > 0 && (
                          <span className="text-muted-foreground">: {step.suggested_actives.map((a) => label("actives", a)).join(", ")}</span>
                        )}
                        {step.note && <span className="text-xs text-muted-foreground"> ({step.note})</span>}
                      </span>
                    </li>
                  );
                })}
              </ol>
            )}
          </div>
        ))}
      </CardContent>
    </Card>
  );
}
