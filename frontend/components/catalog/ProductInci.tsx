"use client";

// Popup that explains every INCI ingredient of a product. Opened from the catalog and from the
// routine builder, in place, without leaving the page.

import { ExternalLinkIcon, MoonIcon, PlusIcon, ShieldAlertIcon, ShoppingBagIcon, SunIcon, TriangleAlertIcon } from "lucide-react";
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { ProductBadges } from "@/components/catalog/ProductCard";
import { SPRING, m } from "@/components/motion";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError, api, formatVnd } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { builderAddUrl } from "@/lib/builderSync";
import { useMeta } from "@/lib/meta";
import { loadProfile } from "@/lib/storage";
import { normalizeProfile, type IngredientInfo, type Product, type ProductDetail, type Profile, type Session } from "@/lib/types";
import { cn } from "@/lib/utils";
import { useI18n } from "@/lib/i18n";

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
    <span className={cn("inline-flex h-5 shrink-0 items-center rounded-full px-2 text-xs font-medium", style(info.role).chip)}>
      {info.role_label}
    </span>
  );
}

function IrritationMeter({ value }: { value: number }) {
  const { t } = useI18n();
  const label =
    value <= 1 ? t("Dịu", "Mild") : value <= 2 ? t("Trung bình", "Moderate") : value <= 3 ? t("Khá mạnh", "Fairly strong") : t("Mạnh", "Strong");
  return (
    <span className="inline-flex items-center gap-1.5" title={t(`Mức kích ứng ước tính ${value}/4`, `Estimated irritation ${value}/4`)}>
      <span className="flex gap-0.5" aria-hidden="true">
        {[1, 2, 3, 4].map((n) => (
          <span key={n} className={cn("h-2 w-3 rounded-sm", n <= value ? (value >= 3 ? "bg-danger" : "bg-warning") : "bg-muted")} />
        ))}
      </span>
      <span>{t("Kích ứng", "Irritation")}: {label}</span>
    </span>
  );
}

/** The person's saved profile: this browser's copy, or the account's when the browser has none. */
async function savedProfile(signedIn: boolean): Promise<Profile | null> {
  const local = loadProfile();
  if (local || !signedIn) return local;
  try {
    return normalizeProfile((await api.getState()).profile);
  } catch {
    return null;
  }
}

function useProductDetail(id: string | null) {
  const { lang } = useI18n();
  const { status } = useAuth();
  const signedIn = status === "signed-in";
  const [detail, setDetail] = useState<ProductDetail | null>(null);
  const [error, setError] = useState<"missing" | "failed" | null>(null);
  useEffect(() => {
    setDetail(null);
    setError(null);
    if (!id) return;
    const controller = new AbortController();
    savedProfile(signedIn)
      .then((profile) => api.productDetail(id, controller.signal, profile))
      .then(setDetail)
      .catch((e) => {
        if (e?.name === "AbortError") return;
        setError(e instanceof ApiError && e.status === 404 ? "missing" : "failed");
      });
    return () => controller.abort();
  }, [id, lang, signedIn]);
  return { detail, error };
}

function Facts({ product }: { product: Product }) {
  const { label } = useMeta();
  const { t } = useI18n();
  return (
    <>
      {(product.active_classes.length > 0 || product.flags.length > 0) && (
        <div className="flex flex-wrap gap-1.5">
          <ProductBadges product={product} />
        </div>
      )}
      <dl className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
        <div className="rounded-lg border bg-muted/40 px-3 py-2.5">
          <dt className="text-xs text-muted-foreground">{t("Giá tham khảo", "Reference price")}</dt>
          <dd className="num mt-1 text-sm font-semibold">{formatVnd(product.price_vnd)}</dd>
        </div>
        <div className="rounded-lg border bg-muted/40 px-3 py-2.5">
          <dt className="text-xs text-muted-foreground">{t("Dung tích", "Size")}</dt>
          <dd className="num mt-1 text-sm font-semibold">{product.size ?? t("Chưa rõ", "Unknown")}</dd>
        </div>
        <div className="rounded-lg border border-primary/30 bg-primary/5 px-3 py-2.5">
          <dt className="text-xs font-medium text-primary/80">{t("Kết cấu", "Texture")}</dt>
          <dd className="mt-1" data-testid="inci-texture">
            {product.texture ? (
              <span className="inline-flex items-center rounded-md bg-primary/15 px-2 py-0.5 text-sm font-semibold text-primary">
                {label("textures", product.texture)}
              </span>
            ) : (
              <span className="text-sm font-medium text-muted-foreground">{t("Đặc thù / Chưa rõ", "Specialized / N/A")}</span>
            )}
          </dd>
        </div>
        <div className="rounded-lg border bg-muted/40 px-3 py-2.5">
          <dt className="text-xs text-muted-foreground">{t("Loại da khuyên dùng", "Recommended for")}</dt>
          <dd className="mt-1 text-sm font-semibold">
            {product.skin_types.length ? product.skin_types.map((s) => label("skin_types", s)).join(", ") : t("Mọi loại da", "All skin types")}
          </dd>
        </div>
      </dl>
      {product.custom ? (
        <p className="rounded-lg bg-muted px-3 py-2 text-xs">{t("Sản phẩm bạn tự thêm. Thông tin theo những gì bạn nhập.", "A product you added. The details are what you entered.")}</p>
      ) : (
        !product.verified && <p className="rounded-lg bg-warning-soft px-3 py-2 text-xs">{t("Dữ liệu mẫu, chưa đối chiếu với bao bì chính hãng.", "Sample data, not yet checked against the official packaging.")}</p>
      )}
    </>
  );
}

function Ingredients({ detail }: { detail: ProductDetail }) {
  const { t } = useI18n();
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
  const mine = details.filter((i) => i.flags.includes("allergen"));

  return (
    <>
      {mine.length > 0 && (
        <div role="alert" data-testid="allergen-alert" className="flex gap-2.5 rounded-lg border border-danger/40 bg-danger-soft px-3 py-2.5 text-sm">
          <ShieldAlertIcon className="mt-0.5 size-4 shrink-0 text-danger" />
          <p>
            <span className="font-semibold text-danger">{t("Có thành phần bạn cần tránh: ", "Contains ingredients you avoid: ")}</span>
            {mine.map((i) => i.name).join(", ")}.
          </p>
        </div>
      )}
      <section aria-labelledby="inci-summary" className="grid gap-3">
        <h3 id="inci-summary" className="text-sm font-semibold">
          {t("Công thức gồm", "Formula with")} <span className="num">{details.length}</span> {t("thành phần", "ingredients")}
        </h3>
        <div className="flex h-2.5 overflow-hidden rounded-full" role="img" aria-label={groups.map((g) => `${g.role_label}: ${g.count}`).join(", ")}>
          {groups.map((g) => (
            <span key={g.role} className={cn("h-full", style(g.role).bar)} style={{ width: `${(g.count / details.length) * 100}%` }} />
          ))}
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="rounded-lg border p-3">
            <h4 className="text-xs font-semibold">{t("Hoạt chất và màng lọc chính", "Key actives and UV filters")}</h4>
            {actives.length ? (
              <ul className="mt-2 grid gap-1.5 text-sm">
                {actives.map((i) => (
                  <li key={i.position} className="grid gap-0.5">
                    <span className="flex flex-wrap items-baseline gap-x-2">
                      <span className="font-medium">{i.name}</span>
                      <span className="num text-xs text-muted-foreground">{t("vị trí", "position")} {i.position}</span>
                    </span>
                    <span className="text-xs text-muted-foreground">
                      {i.irritation ? <IrritationMeter value={i.irritation} /> : (i.active_label ?? i.role_label)}
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-2 text-sm text-muted-foreground">{t("Không có hoạt chất đặc trị hay màng lọc UV, đây là sản phẩm nền.", "No treatment actives or UV filters; this is a basic product.")}</p>
            )}
          </div>
          <div className={cn("rounded-lg border p-3", watch.length > 0 && "border-warning/50 bg-warning-soft/50")}>
            <h4 className="flex items-center gap-1.5 text-xs font-semibold">
              {watch.length > 0 && <TriangleAlertIcon className="size-3.5 text-warning" />}
              {t("Cần lưu ý", "Watch out for")}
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
              <p className="mt-2 text-sm text-muted-foreground">{t("Không có hương liệu, tinh dầu, cồn khô, chất dễ bít tắc hay chất tẩy rửa mạnh.", "No fragrance, essential oils, drying alcohol, pore-clogging ingredients or harsh cleansers.")}</p>
            )}
          </div>
        </div>
      </section>

      <section aria-labelledby="inci-table" className="grid gap-3">
        <div>
          <h3 id="inci-table" className="text-sm font-semibold">
            {t("Bảng thành phần (INCI)", "Ingredient list (INCI)")}
          </h3>
          <p className="text-xs text-muted-foreground">{t("Xếp theo thứ tự trên bao bì, thành phần nhiều nhất đứng đầu.", "In label order, highest concentration first.")}</p>
        </div>
        <div className="flex flex-wrap gap-1.5" role="group" aria-label={t("Lọc theo công dụng", "Filter by function")}>
          {[{ role: null as string | null, role_label: t("Tất cả", "All"), count: details.length }, ...groups].map((g) => {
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
            <m.li
              key={i.position}
              layout="position"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={SPRING}
              data-testid="inci-row"
              className={cn(
                "grid grid-cols-[1.75rem_minmax(0,1fr)] gap-x-3 border-b border-foreground/10 py-2.5 sm:grid-cols-[1.75rem_minmax(0,12rem)_minmax(0,1fr)]",
                i.flags.includes("allergen") ? "bg-danger-soft/70" : i.flags.length > 0 && "bg-warning-soft/40",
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
                    {t("Nhóm", "Group:")} {i.active_label}
                    {!!i.irritation && (
                      <>
                        {". "}
                        <IrritationMeter value={i.irritation} />
                      </>
                    )}
                  </p>
                )}
                {i.notes.map((n, k) => {
                  // The allergy note, when present, is the first one.
                  const allergy = k === 0 && i.flags[0] === "allergen";
                  return (
                    <p key={n} className={cn("flex items-start gap-1.5 text-xs", allergy ? "font-medium text-danger" : "text-warning")}>
                      {allergy ? <ShieldAlertIcon className="mt-px size-3.5 shrink-0" /> : <TriangleAlertIcon className="mt-px size-3.5 shrink-0" />}
                      {n}
                    </p>
                  );
                })}
              </div>
            </m.li>
          ))}
        </ol>
        <p className="text-xs leading-relaxed text-muted-foreground">
          {t(
            "Mô tả mang tính tham khảo cho chăm sóc da thông thường. Mức kích ứng là ước tính theo loại hoạt chất, phản ứng thực tế tuỳ từng người.",
            "Descriptions are general skincare guidance. Irritation is estimated from the type of active; real reactions vary from person to person.",
          )}
        </p>
      </section>
    </>
  );
}

/**
 * Pass the product already loaded in the list so the header shows at once; the ingredient
 * explanations load in the background. `null` closes the popup.
 */
function shopeeFallbackSearchUrl(product: Product): string {
  const raw = product.name.replace(/\[Rx\]/gi, "").replace(/\([^)]*\)/g, "").replace(/\s+/g, " ").trim();
  const hasBrand = raw.toLowerCase().startsWith(product.brand.toLowerCase());
  const kw = hasBrand ? raw : `${product.brand} ${raw}`.trim();
  return `https://shopee.vn/search?keyword=${encodeURIComponent(kw)}`;
}

export function ProductInciDialog({
  product,
  onClose,
  onAdd,
}: {
  product: Product | null;
  onClose: () => void;
  onAdd?: (product: Product, session: Session) => void;
}) {
  const { label } = useMeta();
  const { t } = useI18n();
  const { detail, error } = useProductDetail(product?.id ?? null);
  return (
    <Dialog open={product !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[90dvh] gap-5 overflow-y-auto sm:max-w-3xl" data-testid="inci-dialog">
        {product && (
          <>
            <DialogHeader>
              <div className="flex items-start gap-4 pr-6">
                {product.image_url && (
                  <div className="flex size-20 shrink-0 items-center justify-center overflow-hidden rounded-xl border border-border/60 bg-white p-1.5 sm:size-24">
                    <img
                      src={product.image_url}
                      alt={product.name}
                      className="h-full w-full object-contain"
                    />
                  </div>
                )}
                <div className="min-w-0 flex-1">
                  <p className="text-sm text-muted-foreground">{product.brand}</p>
                  <DialogTitle className="mt-0.5 text-xl leading-snug">{product.name}</DialogTitle>
                  <DialogDescription asChild>
                    <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-xs">
                      <span className="rounded-md bg-muted px-2 py-0.5 font-medium text-foreground">
                        {label("categories", product.category)}
                      </span>
                      {product.texture && (
                        <span className="rounded-md border border-primary/25 bg-primary/10 px-2 py-0.5 font-medium text-primary">
                          {t("Kết cấu", "Texture")}: {label("textures", product.texture)}
                        </span>
                      )}
                    </div>
                  </DialogDescription>
                </div>
              </div>
            </DialogHeader>
            <Facts product={product} />
            {error ? (
              <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm">
                {error === "missing"
                  ? t("Không tìm thấy sản phẩm này.", "This product was not found.")
                  : t("Không tải được phần giải thích thành phần. Thử lại sau nhé.", "Could not load the ingredient notes. Please try again later.")}
              </p>
            ) : detail ? (
              <Ingredients detail={detail} />
            ) : (
              <div className="grid gap-3" aria-busy="true" aria-label={t("Đang tải thành phần", "Loading ingredients")}>
                <Skeleton className="h-3 w-full" />
                <Skeleton className="h-24 w-full" />
                <Skeleton className="h-64 w-full" />
              </div>
            )}
            <DialogFooter>
              {onAdd ? (
                <>
                  <Button
                    variant="outline"
                    onClick={() => {
                      onAdd(product, "am");
                      onClose();
                    }}
                  >
                    <PlusIcon className="size-4" />
                    <SunIcon className="size-4 text-warning" />
                    {t("Thêm Sáng", "Add AM")}
                  </Button>
                  <Button
                    variant="outline"
                    onClick={() => {
                      onAdd(product, "pm");
                      onClose();
                    }}
                  >
                    <PlusIcon className="size-4" />
                    <MoonIcon className="size-4 text-info" />
                    {t("Thêm Tối", "Add PM")}
                  </Button>
                </>
              ) : (
                <>
                  <Button variant="outline" asChild>
                    <Link href={builderAddUrl(product.id, "am")}>
                      <PlusIcon className="size-4" />
                      <SunIcon className="size-4 text-warning" />
                      {t("Vào Sáng", "Add to AM")}
                    </Link>
                  </Button>
                  <Button variant="outline" asChild>
                    <Link href={builderAddUrl(product.id, "pm")}>
                      <PlusIcon className="size-4" />
                      <MoonIcon className="size-4 text-info" />
                      {t("Vào Tối", "Add to PM")}
                    </Link>
                  </Button>
                </>
              )}
              {product.shopee_url?.startsWith("https://") && (
                <>
                  <Button variant="secondary" asChild>
                    <a href={product.shopee_url} target="_blank" rel="noopener noreferrer">
                      <ShoppingBagIcon className="size-4" />
                      {product.shopee_url.includes("-i.") || product.shopee_url.includes("/product/")
                        ? t("Mua trên Shopee", "Shop on Shopee")
                        : t("Tìm trên Shopee", "Find on Shopee")}
                      <ExternalLinkIcon className="size-3.5 opacity-70" />
                    </a>
                  </Button>
                  {(product.shopee_url.includes("-i.") || product.shopee_url.includes("/product/")) && (
                    <Button variant="ghost" asChild>
                      <a href={shopeeFallbackSearchUrl(product)} target="_blank" rel="noopener noreferrer">
                        {t("Tìm shop khác", "Other sellers")}
                        <ExternalLinkIcon className="size-3.5 opacity-70" />
                      </a>
                    </Button>
                  )}
                </>
              )}
              <Button variant="outline" onClick={onClose}>
                {t("Đóng", "Close")}
              </Button>
            </DialogFooter>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}
