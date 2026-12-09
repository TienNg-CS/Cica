"use client";

// Popup that explains every INCI ingredient of a product. Opened from the catalog and from the
// routine builder, in place, without leaving the page.

import { TriangleAlertIcon } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { ProductBadges } from "@/components/catalog/ProductCard";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError, api, formatVnd } from "@/lib/api";
import { useMeta } from "@/lib/meta";
import type { IngredientInfo, Product, ProductDetail } from "@/lib/types";
import { cn } from "@/lib/utils";

// Chip and bar colours per functional group. Related roles share a colour family.
const ROLE_STYLE: Record<string, { chip: string; bar: string }> = {
  active: { chip: "bg-primary text-primary-foreground", bar: "bg-primary" },
  uv_filter: { chip: "bg-info text-white dark:text-background", bar: "bg-info" },
  humectant: { chip: "bg-info-soft text-info", bar: "bg-info/45" },
  solvent: { chip: "bg-info-soft/60 text-info", bar: "bg-info/20" },
  barrier: { chip: "bg-good-soft text-good", bar: "bg-good/70" },
  emollient: { chip: "bg-good-soft text-good", bar: "bg-good/45" },
  occlusive: { chip: "bg-good-soft text-good", bar: "bg-good/30" },
  soothing: { chip: "bg-accent text-accent-foreground", bar: "bg-primary/45" },
  antioxidant: { chip: "bg-accent text-accent-foreground", bar: "bg-primary/30" },
  extract: { chip: "bg-accent text-accent-foreground", bar: "bg-primary/20" },
  fragrance: { chip: "bg-warning-soft text-warning", bar: "bg-warning" },
};
const DEFAULT_STYLE = { chip: "bg-muted text-muted-foreground", bar: "bg-muted-foreground/25" };
const style = (role: string) => ROLE_STYLE[role] ?? DEFAULT_STYLE;

function RoleChip({ info }: { info: Pick<IngredientInfo, "role" | "role_label"> }) {
  return (
    <span className={cn("inline-flex h-5 shrink-0 items-center rounded-full px-2 text-[0.7rem] font-medium", style(info.role).chip)}>
      {info.role_label}
    </span>
  );
}

function IrritationMeter({ value }: { value: number }) {
  const label = value <= 1 ? "Dịu" : value <= 2 ? "Trung bình" : value <= 3 ? "Khá mạnh" : "Mạnh";
  return (
    <span className="inline-flex items-center gap-1.5" title={`Mức kích ứng ước tính ${value}/4`}>
      <span className="flex gap-0.5" aria-hidden="true">
        {[1, 2, 3, 4].map((n) => (
          <span key={n} className={cn("h-2 w-3 rounded-sm", n <= value ? (value >= 3 ? "bg-danger" : "bg-warning") : "bg-muted")} />
        ))}
      </span>
      <span>Kích ứng: {label}</span>
    </span>
  );
}

function useProductDetail(id: string | null) {
  const [detail, setDetail] = useState<ProductDetail | null>(null);
  const [error, setError] = useState<"missing" | "failed" | null>(null);
  useEffect(() => {
    setDetail(null);
    setError(null);
    if (!id) return;
    const controller = new AbortController();
    api
      .productDetail(id, controller.signal)
      .then(setDetail)
      .catch((e) => {
        if (e?.name === "AbortError") return;
        setError(e instanceof ApiError && e.status === 404 ? "missing" : "failed");
      });
    return () => controller.abort();
  }, [id]);
  return { detail, error };
}

function Facts({ product }: { product: Product }) {
  const { label } = useMeta();
  return (
    <>
      {(product.active_classes.length > 0 || product.flags.length > 0) && (
        <div className="flex flex-wrap gap-1.5">
          <ProductBadges product={product} />
        </div>
      )}
      <dl className="grid grid-cols-2 gap-3 rounded-lg bg-muted/60 p-3 text-sm sm:grid-cols-3">
        <div>
          <dt className="text-xs text-muted-foreground">Giá tham khảo</dt>
          <dd className="num mt-0.5 font-semibold">{formatVnd(product.price_vnd)}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted-foreground">Dung tích</dt>
          <dd className="num mt-0.5 font-semibold">{product.size ?? "Chưa rõ"}</dd>
        </div>
        <div className="col-span-2 sm:col-span-1">
          <dt className="text-xs text-muted-foreground">Loại da khuyên dùng</dt>
          <dd className="mt-0.5 font-semibold">
            {product.skin_types.length ? product.skin_types.map((s) => label("skin_types", s)).join(", ") : "Mọi loại da"}
          </dd>
        </div>
      </dl>
      {!product.verified && <p className="rounded-lg bg-warning-soft px-3 py-2 text-xs">Dữ liệu mẫu, chưa đối chiếu với bao bì chính hãng.</p>}
    </>
  );
}

function Ingredients({ detail }: { detail: ProductDetail }) {
  const [role, setRole] = useState<string | null>(null);
  const details = detail.ingredient_details;

  // Functional groups in this formula, most common first.
  const groups = useMemo(() => {
    const counts = new Map<string, number>();
    for (const i of details) counts.set(i.role, (counts.get(i.role) ?? 0) + 1);
    return [...counts.entries()]
      .sort((a, b) => b[1] - a[1])
      .map(([r, n]) => ({ role: r, role_label: detail.roles[r] ?? r, count: n }));
  }, [details, detail.roles]);

  const shown = role ? details.filter((i) => i.role === role) : details;
  const actives = details.filter((i) => i.active || i.role === "active" || i.role === "uv_filter");
  const watch = details.filter((i) => i.flags.length > 0);

  return (
    <>
      <section aria-labelledby="inci-summary" className="grid gap-3">
        <h3 id="inci-summary" className="text-sm font-semibold">
          Công thức gồm <span className="num">{details.length}</span> thành phần
        </h3>
        <div className="flex h-2.5 overflow-hidden rounded-full" role="img" aria-label={groups.map((g) => `${g.role_label}: ${g.count}`).join(", ")}>
          {groups.map((g) => (
            <span key={g.role} className={cn("h-full", style(g.role).bar)} style={{ width: `${(g.count / details.length) * 100}%` }} />
          ))}
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="rounded-lg border p-3">
            <h4 className="text-xs font-semibold">Hoạt chất và màng lọc chính</h4>
            {actives.length ? (
              <ul className="mt-2 grid gap-1.5 text-sm">
                {actives.map((i) => (
                  <li key={i.position} className="grid gap-0.5">
                    <span className="flex flex-wrap items-baseline gap-x-2">
                      <span className="font-medium">{i.name}</span>
                      <span className="num text-xs text-muted-foreground">vị trí {i.position}</span>
                    </span>
                    <span className="text-xs text-muted-foreground">
                      {i.irritation ? <IrritationMeter value={i.irritation} /> : (i.active_label ?? i.role_label)}
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-2 text-sm text-muted-foreground">Không có hoạt chất đặc trị hay màng lọc UV, đây là sản phẩm nền.</p>
            )}
          </div>
          <div className={cn("rounded-lg border p-3", watch.length > 0 && "border-warning/50 bg-warning-soft/50")}>
            <h4 className="flex items-center gap-1.5 text-xs font-semibold">
              {watch.length > 0 && <TriangleAlertIcon className="size-3.5 text-warning" />}
              Cần lưu ý
            </h4>
            {watch.length ? (
              <ul className="mt-2 grid gap-1.5 text-sm">
                {watch.map((i) => (
                  <li key={i.position}>
                    <span className="font-medium">{i.name}</span>
                    <span className="block text-xs text-muted-foreground">{i.notes.join(" ")}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-2 text-sm text-muted-foreground">Không có hương liệu, tinh dầu, cồn khô, chất dễ bít tắc hay chất tẩy rửa mạnh.</p>
            )}
          </div>
        </div>
      </section>

      <section aria-labelledby="inci-table" className="grid gap-3">
        <div>
          <h3 id="inci-table" className="text-sm font-semibold">
            Bảng thành phần (INCI)
          </h3>
          <p className="text-xs text-muted-foreground">Xếp theo thứ tự trên bao bì, thành phần nhiều nhất đứng đầu.</p>
        </div>
        <div className="flex flex-wrap gap-1.5" role="group" aria-label="Lọc theo công dụng">
          {[{ role: null as string | null, role_label: "Tất cả", count: details.length }, ...groups].map((g) => {
            const on = role === g.role;
            return (
              <button
                key={g.role ?? "all"}
                type="button"
                aria-pressed={on}
                onClick={() => setRole(on || g.role === null ? null : g.role)}
                className={cn(
                  "inline-flex h-7 items-center gap-1.5 rounded-full border px-2.5 text-xs font-medium transition-colors outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                  on ? "border-foreground bg-foreground text-background" : "bg-card hover:border-foreground/40",
                )}
              >
                {g.role && <span className={cn("size-2 rounded-full", style(g.role).bar)} aria-hidden="true" />}
                {g.role_label} <span className="num opacity-70">{g.count}</span>
              </button>
            );
          })}
        </div>

        <ol className="border-t-2 border-foreground" data-testid="inci-list">
          {shown.map((i) => (
            <li
              key={i.position}
              data-testid="inci-row"
              className={cn(
                "grid grid-cols-[1.75rem_minmax(0,1fr)] gap-x-3 border-b border-foreground/10 py-2.5 sm:grid-cols-[1.75rem_minmax(0,12rem)_minmax(0,1fr)]",
                i.flags.length > 0 && "bg-warning-soft/40",
              )}
            >
              <span className="num pt-0.5 text-right text-xs text-muted-foreground">{i.position}</span>
              <div className="flex min-w-0 flex-col items-start gap-1">
                <span className="text-sm font-semibold break-words" data-testid="inci-name">
                  {i.name}
                </span>
                <RoleChip info={i} />
              </div>
              <div className="col-start-2 mt-1.5 grid gap-1 text-sm sm:col-start-3 sm:mt-0">
                <p className="leading-relaxed" data-testid="inci-description">
                  {i.description}
                </p>
                {i.active && (
                  <p className="text-xs text-muted-foreground">
                    Nhóm {i.active_label}
                    {!!i.irritation && (
                      <>
                        {". "}
                        <IrritationMeter value={i.irritation} />
                      </>
                    )}
                  </p>
                )}
                {i.notes.map((n) => (
                  <p key={n} className="flex items-start gap-1.5 text-xs text-warning">
                    <TriangleAlertIcon className="mt-px size-3.5 shrink-0" />
                    {n}
                  </p>
                ))}
              </div>
            </li>
          ))}
        </ol>
        <p className="text-xs leading-relaxed text-muted-foreground">
          Mô tả mang tính tham khảo cho chăm sóc da thông thường. Mức kích ứng là ước tính theo loại hoạt chất, phản ứng thực tế tuỳ từng người.
        </p>
      </section>
    </>
  );
}

/**
 * Pass the product already loaded in the list so the header shows at once; the ingredient
 * explanations load in the background. `null` closes the popup.
 */
export function ProductInciDialog({ product, onClose }: { product: Product | null; onClose: () => void }) {
  const { label } = useMeta();
  const { detail, error } = useProductDetail(product?.id ?? null);
  return (
    <Dialog open={product !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[90dvh] gap-5 overflow-y-auto sm:max-w-3xl" data-testid="inci-dialog">
        {product && (
          <>
            <DialogHeader>
              <p className="text-sm text-muted-foreground">{product.brand}</p>
              <DialogTitle className="pr-6 text-xl leading-snug">{product.name}</DialogTitle>
              <DialogDescription>
                {label("categories", product.category)}
                {product.texture ? `, ${label("textures", product.texture).toLowerCase()}` : ""}
              </DialogDescription>
            </DialogHeader>
            <Facts product={product} />
            {error ? (
              <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm">
                {error === "missing" ? "Không tìm thấy sản phẩm này." : "Không tải được phần giải thích thành phần. Thử lại sau nhé."}
              </p>
            ) : detail ? (
              <Ingredients detail={detail} />
            ) : (
              <div className="grid gap-3" aria-busy="true" aria-label="Đang tải thành phần">
                <Skeleton className="h-3 w-full" />
                <Skeleton className="h-24 w-full" />
                <Skeleton className="h-64 w-full" />
              </div>
            )}
            <DialogFooter>
              <Button variant="outline" onClick={onClose}>
                Đóng
              </Button>
            </DialogFooter>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}
