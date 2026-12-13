"use client";

import { useDraggable, useDroppable } from "@dnd-kit/core";
import { ArrowDownIcon, ArrowUpIcon, ArrowUpDownIcon, ChevronDownIcon, FlaskConicalIcon, GripVerticalIcon, MoonIcon, SunIcon, TriangleAlertIcon, WandSparklesIcon, XIcon } from "lucide-react";
import { useState, type ReactNode } from "react";

import { ProductInciDialog } from "@/components/catalog/ProductInci";
import { AnimatePresence, Collapse, SPRING, m } from "@/components/motion";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { formatVnd } from "@/lib/api";
import { ALL_DAYS, conflictsFor, dayName, daysFor, daysText, shortConflict } from "@/lib/cycling";
import { useMeta } from "@/lib/meta";
import { LEVEL_BADGE, LEVEL_TEXT, level } from "@/lib/score";
import type { Fix, Issue, Product, ProductScore, Routine, Session } from "@/lib/types";
import type { DragItem } from "@/lib/dnd";
import { cn } from "@/lib/utils";
import { useI18n } from "@/lib/i18n";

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
  /** While something is dragged over this column: where it would land. */
  dropIndex?: number | null;
  /** Id of the step being dragged, if it comes from this column. */
  draggingId?: string | null;
  /** Show this product type in the product list (from the suggested steps of an empty session). */
  onPickCategory?: (category: string) => void;
  /** Basic steps to suggest while the session is empty; defaults to STARTER_STEPS. */
  starter?: string[];
}

// The basic steps suggested while a session is empty.
const STARTER_STEPS: Record<Session, string[]> = {
  // Morning essentials; a moisturizer is optional in the morning.
  am: ["cleanser", "sunscreen"],
  pm: ["makeup_remover", "cleanser", "serum", "moisturizer"],
};

/** The top row of a step doubles as its drag handle (a short press-and-move starts a drag). */
function StepDragRow({ item, className, children }: { item: Extract<DragItem, { kind: "step" }>; className: string; children: ReactNode }) {
  const { setNodeRef, listeners } = useDraggable({ id: `step:${item.session}:${item.id}`, data: item });
  return (
    <div ref={setNodeRef} {...listeners} className={cn(className, "cursor-grab touch-manipulation select-none active:cursor-grabbing [-webkit-touch-callout:none]")}>
      {children}
    </div>
  );
}

const TITLES: Record<Session, { vi: string; en: string }> = { am: { vi: "Buổi sáng", en: "Morning" }, pm: { vi: "Buổi tối", en: "Evening" } };

/** The most useful single fix among an item's issues: the most severe one that has a fix. */
function fixFor(issues: Issue[]): Fix | null {
  const order = { danger: 0, warning: 1, info: 2 } as const;
  return [...issues].sort((a, b) => order[a.severity] - order[b.severity]).find((i) => i.fix)?.fix ?? null;
}

function IconAction({ label, onClick, disabled, children }: { label: string; onClick: () => void; disabled?: boolean; children: ReactNode }) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Button variant="ghost" size="icon-sm" onClick={onClick} disabled={disabled} aria-label={label}>
          {children}
        </Button>
      </TooltipTrigger>
      <TooltipContent>{label}</TooltipContent>
    </Tooltip>
  );
}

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
  dropIndex = null,
  draggingId = null,
  onPickCategory,
  starter,
}: Props) {
  const { label } = useMeta();
  const { t, pick } = useI18n();
  const [open, setOpen] = useState<string | null>(null);
  const [inci, setInci] = useState<Product | null>(null);
  const ids = routine[session];
  const showDays = session === "pm" && cycling;
  const Icon = session === "am" ? SunIcon : MoonIcon;
  const { setNodeRef, isOver, active } = useDroppable({ id: `column-${session}`, data: { session } });
  // Steps other than the one being dragged, in order: the drop line goes before visible[dropIndex].
  const visible = ids.filter((id) => id !== draggingId);
  const dropBefore = isOver && dropIndex !== null && dropIndex < visible.length ? visible[dropIndex] : null;
  const dropAtEnd = isOver && dropIndex !== null && dropIndex >= visible.length && visible.length > 0;

  return (
    <Card
      ref={setNodeRef}
      aria-labelledby={`${session}-heading`}
      data-testid={`session-${session}`}
      data-drop-column={session}
      data-drop-over={isOver || undefined}
      className={cn(
        "min-w-0 gap-3 overflow-hidden pt-0 pb-0 transition-[box-shadow,background-color]",
        active && "outline-2 outline-offset-2 outline-primary/30 outline-dashed",
        isOver && "bg-accent/30 ring-2 ring-primary/60",
      )}
    >
      <div
        className={cn(
          "flex items-center gap-3 border-b px-4 py-3",
          session === "am" ? "bg-gradient-to-r from-warning-soft/80 to-transparent" : "bg-gradient-to-r from-info-soft/80 to-transparent",
        )}
      >
        <span
          className={cn(
            "grid size-9 shrink-0 place-items-center rounded-xl",
            session === "am" ? "bg-warning/15 text-warning" : "bg-info/15 text-info",
          )}
          aria-hidden="true"
        >
          <Icon className="size-4.5" />
        </span>
        <div className="min-w-0 flex-1">
          <h2 id={`${session}-heading`} className="font-semibold">{pick(TITLES[session])}</h2>
          <p className="num text-xs text-muted-foreground">
            {t(`${ids.length} bước`, `${ids.length} ${ids.length === 1 ? "step" : "steps"}`)}
            {ids.length > 0 && ` · ${formatVnd(ids.reduce((sum, id) => sum + (products[id]?.price_vnd ?? 0), 0))}`}
          </p>
        </div>
        <div className="flex items-center gap-1">
          {headerExtra}
          <IconAction label={t("Sắp xếp tự động", "Sort automatically")} onClick={onAutoSort} disabled={ids.length < 2}>
            <ArrowUpDownIcon />
          </IconAction>
        </div>
      </div>
      <div className="px-3 pb-3 sm:px-4 sm:pb-4">
        {ids.length === 0 && (
          <div
            className={cn(
              "grid justify-items-center gap-3 rounded-xl border-2 border-dashed px-4 py-7 text-center text-sm text-muted-foreground transition-colors",
              isOver && "border-primary bg-accent/40 text-primary",
            )}
          >
            <Icon className={cn("size-6", isOver ? "text-primary" : "text-muted-foreground/50")} aria-hidden="true" />
            <p>
              {isOver
                ? t("Thả vào đây", "Drop it here")
                : t("Chưa có sản phẩm. Kéo từ danh sách bên cạnh hoặc bấm nút thêm.", "No products yet. Drag one from the list or use the add buttons.")}
            </p>
            {!isOver && onPickCategory && (
              <div className="flex flex-wrap justify-center gap-1.5" data-testid={`starter-${session}`}>
                <span className="w-full text-xs">{t("Gợi ý các bước cơ bản:", "Suggested basic steps:")}</span>
                {(starter ?? STARTER_STEPS[session]).map((c, i) => (
                  <button
                    key={c}
                    type="button"
                    onClick={() => onPickCategory(c)}
                    className="inline-flex items-center gap-1 rounded-full border bg-card px-2.5 py-1 text-xs font-medium text-foreground transition-colors hover:border-primary hover:text-primary"
                  >
                    <span className="num text-muted-foreground">{i + 1}.</span>
                    {label("categories", c)}
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
        {/* Always mounted, so even the first product added animates in. */}
        <ol className="relative grid grid-cols-[minmax(0,1fr)] gap-2">
            <AnimatePresence initial={false} mode="popLayout">
            {ids.map((id, index) => {
              const p = products[id];
              const s = scores[id];
              const expanded = open === id;
              const conflicts = conflictsFor(issues, id, session);
              const worst = conflicts.some((c) => c.severity === "danger")
                ? "danger"
                : conflicts.some((c) => c.severity === "warning")
                  ? "warning"
                  : null;
              const days = daysFor(routine, id);
              const detailId = `${session}-${id}-detail`;
              return (
                <m.li
                  key={id}
                  layout="position"
                  initial={{ opacity: 0, y: -6, scale: 0.98 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, scale: 0.96, transition: { duration: 0.16 } }}
                  transition={SPRING}
                  data-testid="routine-item"
                  data-step-id={id}
                  data-conflict={worst ?? undefined}
                  className={cn(
                    "relative rounded-lg border bg-card transition-[colors,opacity]",
                    draggingId === id && "opacity-40",
                    // Drop line shown in the gap above, or below the last step.
                    dropBefore === id && "before:absolute before:inset-x-1 before:-top-[5px] before:h-0.5 before:rounded-full before:bg-primary",
                    dropAtEnd && id === visible[visible.length - 1] && "after:absolute after:inset-x-1 after:-bottom-[5px] after:h-0.5 after:rounded-full after:bg-primary",
                    worst === "danger" && "border-danger/60 shadow-[inset_3px_0_0_var(--danger)]",
                    worst === "warning" && "border-warning/60 shadow-[inset_3px_0_0_var(--warning)]",
                  )}
                >
                  <StepDragRow item={{ kind: "step", session, id, product: p }} className="group/row flex items-center gap-2 py-2 pr-1.5 pl-1.5">
                    <GripVerticalIcon className="size-3.5 shrink-0 text-muted-foreground/50 group-hover/row:text-muted-foreground" aria-hidden="true" />
                    <span className={cn("num grid size-6 shrink-0 place-items-center rounded-full text-xs font-semibold", session === "am" ? "bg-warning/15 text-warning" : "bg-info/15 text-info")}>
                      {index + 1}
                    </span>
                    {p?.image_url && (
                      <div className="flex size-10 shrink-0 items-center justify-center overflow-hidden rounded-lg border border-border/60 bg-white p-0.5">
                        <img
                          src={p.image_url}
                          alt={p.name}
                          loading="lazy"
                          decoding="async"
                          className="h-full w-full object-contain"
                        />
                      </div>
                    )}
                    <button
                      type="button"
                      className="min-w-0 flex-1 text-left outline-none focus-visible:underline"
                      onClick={() => setOpen(expanded ? null : id)}
                      aria-expanded={expanded}
                      aria-controls={detailId}
                    >
                      <span className="flex min-w-0 items-center gap-1">
                        <span className="min-w-0 truncate text-sm font-medium" title={p?.name} data-testid="routine-item-name">
                          {p?.name ?? id}
                        </span>
                        {p?.custom && (
                          <span className="shrink-0 rounded-sm bg-primary/10 px-1 py-px text-xs font-semibold text-primary" data-testid="routine-item-own">
                            {t("Của bạn", "Yours")}
                          </span>
                        )}
                        <ChevronDownIcon className={cn("size-3.5 shrink-0 text-muted-foreground transition-transform", expanded && "rotate-180")} />
                      </span>
                      <span className="block truncate text-xs text-muted-foreground" data-testid="routine-item-sub">
                        {p
                          ? `${p.brand}, ${label("categories", p.category).toLowerCase()}${p.texture ? ` · ${label("textures", p.texture).toLowerCase()}` : ""}`
                          : t("Đang tải...", "Loading...")}
                        {showDays && <span data-testid="routine-item-days">{`; ${daysText(days)}`}</span>}
                      </span>
                    </button>
                    {s && (
                      <span
                        className={cn("num rounded-md px-1.5 py-0.5 text-xs font-bold", LEVEL_BADGE[level(s.total)])}
                        title={t("Điểm sản phẩm trong routine này", "Product score in this routine")}
                        data-testid="product-score"
                      >
                        {s.total}
                      </span>
                    )}
                    <div className="flex">
                      <IconAction label={t(`Xem thành phần ${p?.name ?? ""}`, `View ingredients of ${p?.name ?? ""}`).trim()} onClick={() => p && setInci(p)} disabled={!p}>
                        <FlaskConicalIcon />
                      </IconAction>
                      <IconAction label={t("Chuyển lên", "Move up")} onClick={() => onMove(index, -1)} disabled={index === 0}>
                        <ArrowUpIcon />
                      </IconAction>
                      <IconAction label={t("Chuyển xuống", "Move down")} onClick={() => onMove(index, 1)} disabled={index === ids.length - 1}>
                        <ArrowDownIcon />
                      </IconAction>
                      <IconAction label={t("Xoá", "Remove")} onClick={() => onRemove(index)}>
                        <XIcon />
                      </IconAction>
                    </div>
                  </StepDragRow>

                  {showDays && (
                    <div className="flex flex-wrap gap-1 px-3 pb-2.5" role="group" aria-label={t(`Ngày dùng ${p?.name ?? id}`, `Nights for ${p?.name ?? id}`)}>
                      {ALL_DAYS.map((d) => {
                        const on = days.includes(d);
                        const last = on && days.length === 1;
                        return (
                          <button
                            key={d}
                            type="button"
                            aria-pressed={on}
                            disabled={last}
                            title={last ? t("Cần dùng ít nhất một tối", "Needs at least one night") : undefined}
                            onClick={() => onSetDays(id, on ? days.filter((x) => x !== d) : [...days, d])}
                            className={cn(
                              "h-7 w-9 rounded-md border text-xs font-medium transition-colors outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                              on ? "border-primary bg-primary text-primary-foreground" : "bg-card text-muted-foreground hover:border-primary/50",
                              last && "cursor-not-allowed",
                            )}
                          >
                            {dayName(d)}
                          </button>
                        );
                      })}
                    </div>
                  )}

                  <Collapse open={conflicts.length > 0}>
                    <div
                      data-testid="item-conflict"
                      className={cn(
                        "mx-3 mb-3 flex flex-wrap items-start gap-2 rounded-md px-2.5 py-2 text-xs leading-snug",
                        worst === "danger" ? "bg-danger-soft" : "bg-warning-soft",
                      )}
                    >
                      <TriangleAlertIcon className={cn("mt-px size-3.5 shrink-0", worst === "danger" ? "text-danger" : "text-warning")} />
                      <ul className="grid min-w-44 flex-1 gap-0.5">
                        {[...new Set(conflicts.map((c) => shortConflict(c, id, products)))].map((text) => (
                          <li key={text}>{text}</li>
                        ))}
                      </ul>
                      {fixFor(conflicts) && (
                        <Button size="xs" variant="outline" className="bg-card" onClick={() => onApplyFix(fixFor(conflicts)!)}>
                          <WandSparklesIcon />
                          {fixFor(conflicts)!.remove?.length
                            ? t("Bỏ khỏi routine", "Remove from routine")
                            : fixFor(conflicts)!.move_to_am?.length
                              ? routine.am.includes(id)
                                ? t("Bỏ khỏi buổi tối", "Remove from evening")
                                : t("Chuyển sang sáng", "Move to morning")
                              : fixFor(conflicts)!.move_to_pm.length
                              ? routine.pm.includes(id)
                                ? t("Bỏ khỏi buổi sáng", "Remove from morning")
                                : t("Chuyển sang tối", "Move to evening")
                              : t("Tách sang ngày khác", "Split across nights")}
                        </Button>
                      )}
                    </div>
                  </Collapse>

                  <Collapse open={expanded} id={detailId}>
                    <div className="grid gap-3 border-t border-dashed px-3 py-3 text-xs">
                      {p && (
                        <p className="num text-muted-foreground">
                          {formatVnd(p.price_vnd)}
                          {p.size ? ` / ${p.size}` : ""}
                          {p.custom ? t(". Sản phẩm bạn tự thêm", ". Added by you") : !p.verified && t(". Dữ liệu mẫu, chưa xác minh", ". Sample data, not verified")}
                        </p>
                      )}
                      {s ? (
                        s.criteria.map((c) => (
                          <div key={c.key}>
                            <div className="flex justify-between font-semibold">
                              <span>{c.label}</span>
                              <span className={cn("num", LEVEL_TEXT[level(c.score)])}>{c.score}</span>
                            </div>
                            <ul className="mt-1 list-disc space-y-0.5 pl-4 text-muted-foreground">
                              {c.reasons.map((r) => (
                                <li key={r}>{r}</li>
                              ))}
                            </ul>
                          </div>
                        ))
                      ) : (
                        <span className="text-muted-foreground">{t("Đang chấm điểm...", "Scoring...")}</span>
                      )}
                      {p && (
                        <button
                          type="button"
                          onClick={() => setInci(p)}
                          aria-haspopup="dialog"
                          className="inline-flex w-fit items-center gap-1 font-medium text-primary hover:underline"
                        >
                          <FlaskConicalIcon className="size-3" aria-hidden="true" />
                          {t("Xem giải thích từng thành phần", "See what each ingredient does")}
                        </button>
                      )}
                    </div>
                  </Collapse>
                </m.li>
              );
            })}
            </AnimatePresence>
          </ol>
      </div>
      <ProductInciDialog product={inci} onClose={() => setInci(null)} />
    </Card>
  );
}
