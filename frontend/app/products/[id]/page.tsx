"use client";

// Product detail: every INCI ingredient explained in plain Vietnamese. Opened in a new tab from
// the catalog and the routine builder.

import { ArrowLeftIcon, FlaskConicalIcon, TriangleAlertIcon } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { ProductBadges } from "@/components/catalog/ProductCard";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError, api, formatVnd } from "@/lib/api";
import { useMeta } from "@/lib/meta";
import type { IngredientInfo, ProductDetail } from "@/lib/types";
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

export default function ProductDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { label } = useMeta();
  const [product, setProduct] = useState<ProductDetail | null>(null);
  const [error, setError] = useState<"missing" | "failed" | null>(null);
  const [role, setRole] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setProduct(null);
    setError(null);
    api
      .productDetail(decodeURIComponent(id), controller.signal)
      .then((p) => {
        setProduct(p);
        document.title = `${p.name} | Thành phần`;
      })
      .catch((e) => {
        if (e?.name === "AbortError") return;
        setError(e instanceof ApiError && e.status === 404 ? "missing" : "failed");
      });
    return () => controller.abort();
  }, [id]);

  // Functional groups in this formula, most common first.
  const groups = useMemo(() => {
    if (!product) return [];
    const counts = new Map<string, number>();
    for (const i of product.ingredient_details) counts.set(i.role, (counts.get(i.role) ?? 0) + 1);
    return [...counts.entries()]
      .sort((a, b) => b[1] - a[1])
      .map(([r, n]) => ({ role: r, role_label: product.roles[r] ?? r, count: n }));
  }, [product]);

  if (error) {
    return (
      <div className="mx-auto grid max-w-md gap-4 py-16 text-center">
        <FlaskConicalIcon className="mx-auto size-10 text-muted-foreground" />
        <h1 className="text-xl font-bold">{error === "missing" ? "Không tìm thấy sản phẩm" : "Không tải được sản phẩm"}</h1>
        <p className="text-muted-foreground">
          {error === "missing" ? "Có thể sản phẩm đã bị gỡ khỏi kho." : "Kiểm tra kết nối tới máy chủ rồi thử lại."}
        </p>
        <Button asChild variant="outline" className="mx-auto">
          <Link href="/products">Về kho sản phẩm</Link>
        </Button>
      </div>
    );
  }

  if (!product) {
    return (
      <div className="grid gap-4" aria-busy="true">
        <Skeleton className="h-5 w-32" />
        <Skeleton className="h-10 w-2/3" />
        <Skeleton className="h-24 w-full" />
        <Skeleton className="h-96 w-full" />
      </div>
    );
  }

  const details = product.ingredient_details;
  const shown = role ? details.filter((i) => i.role === role) : details;
  const actives = details.filter((i) => i.active || i.role === "active" || i.role === "uv_filter");
  const watch = details.filter((i) => i.flags.length > 0);

  return (
    <article className="grid gap-8" aria-labelledby="product-name">
      <div>
        <Link href="/products" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
          <ArrowLeftIcon className="size-4" />
          Kho sản phẩm
        </Link>

        <header className="mt-4 grid gap-6 lg:grid-cols-[minmax(0,1fr)_20rem] lg:items-end">
          <div className="min-w-0">
            <p className="text-sm font-medium text-muted-foreground">{product.brand}</p>
            <h1 id="product-name" className="mt-1 text-2xl leading-tight font-bold tracking-tight text-balance sm:text-3xl">
              {product.name}
            </h1>
            <p className="mt-2 text-muted-foreground">
              {label("categories", product.category)}
              {product.texture ? `, ${label("textures", product.texture).toLowerCase()}` : ""}
            </p>
            {(product.active_classes.length > 0 || product.flags.length > 0) && (
              <div className="mt-3 flex flex-wrap gap-1.5">
                <ProductBadges product={product} />
              </div>
            )}
          </div>
          <dl className="grid grid-cols-2 gap-4 rounded-xl border bg-card p-4 text-sm">
            <div>
              <dt className="text-xs text-muted-foreground">Giá tham khảo</dt>
              <dd className="num mt-0.5 font-semibold">{formatVnd(product.price_vnd)}</dd>
            </div>
            <div>
              <dt className="text-xs text-muted-foreground">Dung tích</dt>
              <dd className="num mt-0.5 font-semibold">{product.size ?? "Chưa rõ"}</dd>
            </div>
            <div className="col-span-2">
              <dt className="text-xs text-muted-foreground">Loại da khuyên dùng</dt>
              <dd className="mt-0.5 font-semibold">
                {product.skin_types.length ? product.skin_types.map((s) => label("skin_types", s)).join(", ") : "Mọi loại da"}
              </dd>
            </div>
          </dl>
        </header>
        {!product.verified && (
          <p className="mt-4 rounded-lg bg-warning-soft px-3 py-2 text-sm">Dữ liệu mẫu, chưa đối chiếu với bao bì chính hãng.</p>
        )}
      </div>

      {/* Formula at a glance */}
      <section aria-labelledby="summary-heading" className="grid gap-4">
        <h2 id="summary-heading" className="text-lg font-semibold">
          Công thức gồm <span className="num">{details.length}</span> thành phần
        </h2>
        <div className="flex h-3 overflow-hidden rounded-full" role="img" aria-label={groups.map((g) => `${g.role_label}: ${g.count}`).join(", ")}>
          {groups.map((g) => (
            <span key={g.role} className={cn("h-full", style(g.role).bar)} style={{ width: `${(g.count / details.length) * 100}%` }} />
          ))}
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          <div className="rounded-xl border bg-card p-4">
            <h3 className="text-sm font-semibold">Hoạt chất và màng lọc chính</h3>
            {actives.length ? (
              <ul className="mt-2 grid gap-2 text-sm">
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
          <div className={cn("rounded-xl border p-4", watch.length ? "border-warning/50 bg-warning-soft/50" : "bg-card")}>
            <h3 className="flex items-center gap-1.5 text-sm font-semibold">
              {watch.length > 0 && <TriangleAlertIcon className="size-4 text-warning" />}
              Cần lưu ý
            </h3>
            {watch.length ? (
              <ul className="mt-2 grid gap-2 text-sm">
                {watch.map((i) => (
                  <li key={i.position}>
                    <span className="font-medium">{i.name}</span>
                    <span className="block text-xs text-muted-foreground">{i.notes.join(" ")}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-2 text-sm text-muted-foreground">
                Không có hương liệu, tinh dầu, cồn khô, chất dễ bít tắc hay chất tẩy rửa mạnh.
              </p>
            )}
          </div>
        </div>
      </section>

      {/* Full INCI list */}
      <section aria-labelledby="inci-heading" className="grid gap-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 id="inci-heading" className="text-lg font-semibold">
              Bảng thành phần (INCI)
            </h2>
            <p className="text-sm text-muted-foreground">Xếp theo thứ tự trên bao bì, thành phần nhiều nhất đứng đầu.</p>
          </div>
        </div>
        <div className="flex flex-wrap gap-1.5" role="group" aria-label="Lọc theo công dụng">
          <button
            type="button"
            aria-pressed={role === null}
            onClick={() => setRole(null)}
            className={cn(
              "h-7 rounded-full border px-3 text-xs font-medium transition-colors outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
              role === null ? "border-foreground bg-foreground text-background" : "bg-card hover:border-foreground/40",
            )}
          >
            Tất cả <span className="num opacity-70">{details.length}</span>
          </button>
          {groups.map((g) => (
            <button
              key={g.role}
              type="button"
              aria-pressed={role === g.role}
              onClick={() => setRole(role === g.role ? null : g.role)}
              className={cn(
                "inline-flex h-7 items-center gap-1.5 rounded-full border px-3 text-xs font-medium transition-colors outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                role === g.role ? "border-foreground bg-foreground text-background" : "bg-card hover:border-foreground/40",
              )}
            >
              <span className={cn("size-2 rounded-full", style(g.role).bar)} aria-hidden="true" />
              {g.role_label} <span className="num opacity-70">{g.count}</span>
            </button>
          ))}
        </div>

        <ol className="border-t-2 border-foreground" data-testid="inci-list">
          {shown.map((i) => (
            <li
              key={i.position}
              data-testid="inci-row"
              className={cn(
                "grid grid-cols-[2rem_minmax(0,1fr)] gap-x-3 border-b border-foreground/10 py-3 sm:grid-cols-[2.5rem_minmax(0,16rem)_minmax(0,1fr)]",
                i.flags.length > 0 && "bg-warning-soft/40",
              )}
            >
              <span className="num pt-0.5 text-right text-sm text-muted-foreground">{i.position}</span>
              <div className="flex min-w-0 flex-col items-start gap-1">
                <span className="font-semibold break-words" data-testid="inci-name">
                  {i.name}
                </span>
                <RoleChip info={i} />
              </div>
              <div className="col-start-2 mt-2 grid gap-1 text-sm sm:col-start-3 sm:mt-0">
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
          Nếu bạn đang mang thai, cho con bú, dùng thuốc da liễu kê đơn hoặc có bệnh da nền, hãy hỏi bác sĩ da liễu.
        </p>
      </section>
    </article>
  );
}
