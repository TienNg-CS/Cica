"use client";

import { useState, type CSSProperties } from "react";

import { formatVnd } from "@/lib/api";
import { levelClass, levelColor } from "@/lib/score";
import type { Fix, ScoreResult } from "@/lib/types";

interface Props {
  result: ScoreResult | null;
  loading: boolean;
  error: string | null;
  onApplyFix?: (fix: Fix) => void;
}

const SEVERITY_LABEL = { danger: "Nguy cơ", warning: "Lưu ý", info: "Gợi ý" } as const;

export function ScorePanel({ result, loading, error, onApplyFix }: Props) {
  const [open, setOpen] = useState<string | null>(null);

  return (
    <section className="card stack" aria-labelledby="score-heading" aria-live="polite" aria-busy={loading}>
      <div className="row">
        <h2 id="score-heading" style={{ margin: 0 }}>
          Điểm routine
        </h2>
        <span className="spacer" />
        {loading && <span className="loading-dot" aria-label="Đang tính điểm" />}
      </div>

      {error && <p className="notice notice-bad">{error}</p>}

      {result && (
        <>
          <div className="score-head">
            <div
              className="score-ring"
              style={{ "--value": result.total, "--color": levelColor(result.total) } as CSSProperties}
            >
              <span>{result.total}</span>
            </div>
            <div>
              <strong style={{ fontSize: "1.1rem" }}>{result.grade}</strong>
              <div className="small muted">Tổng chi phí: {formatVnd(result.total_cost_vnd)}</div>
            </div>
          </div>

          {result.criteria.length > 0 && (
            <ul className="criteria">
              {result.criteria.map((c) => {
                const expanded = open === c.key;
                return (
                  <li key={c.key} className="criterion">
                    <button type="button" onClick={() => setOpen(expanded ? null : c.key)} aria-expanded={expanded}>
                      <div className="criterion-row">
                        <span>
                          {c.label} <span className="muted small">({Math.round(c.weight * 100)}%)</span>
                        </span>
                        <strong>{c.score}</strong>
                      </div>
                      <div className="bar">
                        <i className={levelClass(c.score)} style={{ width: `${c.score}%` }} />
                      </div>
                    </button>
                    {expanded && (
                      <ul className="reasons">
                        {c.reasons.map((r) => (
                          <li key={r}>{r}</li>
                        ))}
                      </ul>
                    )}
                  </li>
                );
              })}
            </ul>
          )}

          {result.issues.length > 0 && (
            <div>
              <h3>Cần chú ý</h3>
              <ul className="issues">
                {result.issues.map((issue, i) => (
                  <li key={`${issue.code}-${i}`} className={`issue issue-${issue.severity}`}>
                    <strong>{SEVERITY_LABEL[issue.severity]}: </strong>
                    {issue.message}
                    {issue.fix && onApplyFix && (
                      <div className="issue-fix">
                        <span className="small muted">Gợi ý: {issue.fix.label}</span>
                        <button type="button" className="btn btn-sm" onClick={() => onApplyFix(issue.fix!)}>
                          Áp dụng
                        </button>
                      </div>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </>
      )}
    </section>
  );
}
