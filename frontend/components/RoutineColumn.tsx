"use client";

import { useState, type ReactNode } from "react";

import { formatVnd } from "@/lib/api";
import { ALL_DAYS, DAYS, conflictsFor, daysFor, daysText } from "@/lib/cycling";
import { useMeta } from "@/lib/meta";
import { levelClass } from "@/lib/score";
import type { Fix, Issue, Product, ProductScore, Routine, Session } from "@/lib/types";

interface Props {
  session: Session;
  routine: Routine;
  products: Record<string, Product>;
  scores: Record<string, ProductScore>;
  issues: Issue[];
  cycling: boolean;
  headerExtra?: ReactNode;
  onMove: (index: number, delta: -1 | 1) => void;
  onRemove: (index: number) => void;
  onAutoSort: () => void;
  onSetDays: (id: string, days: number[]) => void;
  onApplyFix: (fix: Fix) => void;
}

const TITLES: Record<Session, string> = { am: "Buổi sáng", pm: "Buổi tối" };

export function RoutineColumn({
  session,
  routine,
  products,
  scores,
  issues,
  cycling,
  headerExtra,
  onMove,
  onRemove,
  onAutoSort,
  onSetDays,
  onApplyFix,
}: Props) {
  const { label } = useMeta();
  const [open, setOpen] = useState<string | null>(null);
  const ids = routine[session];
  const showDays = session === "pm" && cycling;

  return (
    <section className="card" aria-labelledby={`${session}-heading`}>
      <div className="session-head">
        <h2 id={`${session}-heading`}>{TITLES[session]}</h2>
        <span className="small muted">{ids.length} bước</span>
        <span className="spacer" />
        {headerExtra}
        <button type="button" className="btn btn-sm" onClick={onAutoSort} disabled={ids.length < 2}>
          Sắp xếp tự động
        </button>
      </div>

      {ids.length === 0 ? (
        <div className="empty">Chưa có sản phẩm. Thêm từ danh sách sản phẩm.</div>
      ) : (
        <ol className="routine-list">
          {ids.map((id, index) => {
            const p = products[id];
            const s = scores[id];
            const detailId = `${session}-${id}-detail`;
            const expanded = open === id;
            const conflicts = conflictsFor(issues, id, session);
            const worst = conflicts.some((c) => c.severity === "danger")
              ? "danger"
              : conflicts.some((c) => c.severity === "warning")
                ? "warning"
                : null;
            const days = daysFor(routine, id);
            return (
              <li key={id} className={`routine-item ${worst ? `has-${worst}` : ""}`}>
                <div className="routine-item-main">
                  <span className="idx">{index + 1}</span>
                  <button
                    type="button"
                    className="title"
                    onClick={() => setOpen(expanded ? null : id)}
                    aria-expanded={expanded}
                    aria-controls={detailId}
                  >
                    <span className="name" title={p?.name}>
                      {p?.name ?? id}
                    </span>
                    <span className="sub small muted">
                      {p ? `${p.brand} · ${label("categories", p.category)}` : "Đang tải..."}
                      {showDays && ` · ${daysText(days)}`}
                    </span>
                  </button>
                  <div className="controls">
                    {s && (
                      <span className={`badge ${levelClass(s.total)}`} title="Điểm sản phẩm trong routine này">
                        {s.total}
                      </span>
                    )}
                    <button type="button" className="icon-btn" onClick={() => onMove(index, -1)} disabled={index === 0} aria-label="Chuyển lên">
                      ▲
                    </button>
                    <button
                      type="button"
                      className="icon-btn"
                      onClick={() => onMove(index, 1)}
                      disabled={index === ids.length - 1}
                      aria-label="Chuyển xuống"
                    >
                      ▼
                    </button>
                    <button type="button" className="icon-btn" onClick={() => onRemove(index)} aria-label="Xoá">
                      ✕
                    </button>
                  </div>
                </div>

                {showDays && (
                  <div className="day-picker" role="group" aria-label={`Ngày dùng ${p?.name ?? id}`}>
                    {ALL_DAYS.map((d) => {
                      const on = days.includes(d);
                      return (
                        <button
                          key={d}
                          type="button"
                          className="day-chip"
                          aria-pressed={on}
                          disabled={on && days.length === 1}
                          title={on && days.length === 1 ? "Cần dùng ít nhất một tối" : undefined}
                          onClick={() => onSetDays(id, on ? days.filter((x) => x !== d) : [...days, d])}
                        >
                          {DAYS[d]}
                        </button>
                      );
                    })}
                  </div>
                )}

                {conflicts.length > 0 && (
                  <ul className="item-conflicts">
                    {conflicts.map((c, i) => (
                      <li key={`${c.code}-${i}`} className={`item-conflict item-conflict-${c.severity}`}>
                        <span>⚠ {c.message}</span>
                        {c.fix && (
                          <button type="button" className="btn btn-sm" onClick={() => onApplyFix(c.fix!)}>
                            {c.fix.move_to_pm.length ? "Chuyển sang tối" : "Tách sang ngày khác"}
                          </button>
                        )}
                      </li>
                    ))}
                  </ul>
                )}

                {expanded && (
                  <div className="routine-item-detail" id={detailId}>
                    {p && (
                      <p className="muted" style={{ margin: "0 0 6px" }}>
                        {formatVnd(p.price_vnd)}
                        {p.size ? ` · ${p.size}` : ""}
                        {!p.verified && " · dữ liệu mẫu, chưa xác minh"}
                      </p>
                    )}
                    {s ? (
                      s.criteria.map((c) => (
                        <div key={c.key}>
                          <div className="criterion-row">
                            <strong>{c.label}</strong>
                            <span>{c.score}</span>
                          </div>
                          <ul className="reasons">
                            {c.reasons.map((r) => (
                              <li key={r}>{r}</li>
                            ))}
                          </ul>
                        </div>
                      ))
                    ) : (
                      <span className="muted">Đang chấm điểm...</span>
                    )}
                    {p && p.ingredients.length > 0 && (
                      <details>
                        <summary className="muted">Thành phần</summary>
                        <p className="small muted" style={{ margin: "4px 0 0" }}>
                          {p.ingredients.join(", ")}
                        </p>
                      </details>
                    )}
                  </div>
                )}
              </li>
            );
          })}
        </ol>
      )}
    </section>
  );
}
