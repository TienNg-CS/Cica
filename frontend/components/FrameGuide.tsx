"use client";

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
    <section className="card frame-guide" aria-labelledby="frame-heading">
      <h2 id="frame-heading">Khung routine gợi ý</h2>
      {frame.notes && <p className="small muted">{frame.notes}</p>}
      <div className="sessions">
        {(["am", "pm"] as const).map((session) => (
          <div key={session}>
            <h3>{TITLES[session]}</h3>
            {frame[session].length === 0 ? (
              <p className="small muted">Không có gợi ý.</p>
            ) : (
              <ol>
                {frame[session].map((step, i) => {
                  const done = routine[session].some((id) => products[id]?.category === step.category);
                  return (
                    <li key={`${step.category}-${i}`} className="frame-step">
                      <span className={`check ${done ? "done" : ""}`} aria-label={done ? "Đã có" : "Chưa có"}>
                        {done ? "✓" : "○"}
                      </span>
                      <span>
                        <button type="button" onClick={() => onPickCategory(step.category)}>
                          {label("categories", step.category)}
                        </button>
                        {step.suggested_actives.length > 0 && (
                          <span className="muted">
                            {" "}
                            · {step.suggested_actives.map((a) => label("actives", a)).join(", ")}
                          </span>
                        )}
                        {step.note && <span className="muted small"> ({step.note})</span>}
                      </span>
                    </li>
                  );
                })}
              </ol>
            )}
          </div>
        ))}
      </div>
    </section>
  );
}
