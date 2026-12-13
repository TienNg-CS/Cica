"use client";

import { useDraggable } from "@dnd-kit/core";
import { GripVerticalIcon, PackagePlusIcon, PlusIcon, SearchIcon, SearchXIcon, ThermometerSunIcon, TriangleAlertIcon } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";

import { AddProductDialog } from "@/components/AddProductDialog";
import { ProductInciDialog } from "@/components/catalog/ProductInci";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api, formatVnd } from "@/lib/api";
import { useMeta } from "@/lib/meta";
import { useMyProducts } from "@/lib/myProducts";
import { FLAG_LABELS, LEVEL_BADGE, level } from "@/lib/score";
import type { DragItem } from "@/lib/dnd";
import { filterOwn } from "@/lib/textSearch";
import type { AiWeather, Product, Profile, RankedProduct, Routine, Session } from "@/lib/types";
import { textureFit } from "@/lib/climate";
import { cn } from "@/lib/utils";
import { useI18n } from "@/lib/i18n";

const PAGE_SIZE = 20;

type SortMode = "fit" | "name";


interface Props {
  category: string;
  onCategoryChange: (category: string) => void;
  /** The search words; kept by the builder so a suggested product type can clear them. */
  query: string;
  onQueryChange: (query: string) => void;
  routine: Routine;
  onAdd: (product: Product, session: Session) => void;
  /** The skin profile's climate: textures are marked as suiting it or not. */
  weather?: AiWeather;
  /** With a profile, the catalog can be ranked by skin fit, best first, with each product's score. */
  profile?: Profile;
}

function isRanked(p: Product): p is RankedProduct {
  return typeof (p as RankedProduct).fit === "number";
}

export function ProductSearch({ category, onCategoryChange, query, onQueryChange, routine, onAdd, weather = "hot_humid", profile }: Props) {
  const { meta, label } = useMeta();
  const chipsRef = useRef<HTMLDivElement>(null);
  const [items, setItems] = useState<Product[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(false);
  const [selected, setSelected] = useState<Product | null>(null);
  const [adding, setAdding] = useState(false);
  const { t, lang } = useI18n();
  const { items: myProducts } = useMyProducts();
  const [sort, setSort] = useState<SortMode>("fit");
  const ranked = sort === "fit" && profile !== undefined;
  // Re-rank when anything in the profile changes, not when the object is merely rebuilt.
  const profileKey = ranked ? JSON.stringify(profile) : "";

  const fetchPage = (offset: number, signal?: AbortSignal) => {
    const params = { q: query.trim(), category, limit: PAGE_SIZE, offset: offset || undefined };
    return ranked ? api.productsForMe(profile!, params, signal) : api.products(params, signal);
  };

  // The person's own products, filtered here with the same search box and type.
  const mine = useMemo(() => filterOwn(myProducts, { q: query, categories: category ? [category] : [] }), [myProducts, query, category]);

  // Debounced search; restarts from the first page whenever the query or category changes.
  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => {
      setLoading(true);
      fetchPage(0, controller.signal)
        .then((page) => {
          setItems(page.items);
          setTotal(page.total);
          setError(false);
        })
        .catch((e) => {
          if (e?.name !== "AbortError") setError(true);
        })
        .finally(() => setLoading(false));
    }, 250);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
    // Fit reasons and product names come back in the chosen language, so results refresh when it changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [query, category, ranked, profileKey, lang]);

  const loadMore = () => {
    setLoading(true);
    fetchPage(items.length)
      .then((page) => {
        setItems((prev) => [...prev, ...page.items]);
        setTotal(page.total);
      })
      .catch(() => setError(true))
      .finally(() => setLoading(false));
  };

  const categories = [{ value: "", label: t("Tất cả", "All") }, ...(meta?.categories ?? [])];
  const categoryLabel = categories.find((o) => o.value === category)?.label ?? category;
  const nothingFound = !loading && !error && total === 0 && mine.length === 0;

  // The chips scroll sideways; bring the chosen type into view so a filter set from elsewhere
  // (a "Tìm kem chống nắng" button) is never hidden off to the right.
  useEffect(() => {
    const row = chipsRef.current;
    const chip = row?.querySelector<HTMLElement>('[aria-pressed="true"]');
    if (!row || !chip) return;
    const rowBox = row.getBoundingClientRect();
    const chipBox = chip.getBoundingClientRect();
    if (chipBox.left < rowBox.left || chipBox.right > rowBox.right) {
      row.scrollBy({ left: chipBox.left - rowBox.left - (rowBox.width - chipBox.width) / 2, behavior: "smooth" });
    }
  }, [category, meta]);

  return (
    <Card className="flex min-h-0 flex-col gap-0 overflow-hidden py-0 lg:h-[calc(100dvh-6.5rem)]" aria-labelledby="search-heading">
      <div className="grid gap-2.5 border-b px-4 pt-4 pb-3">
        <div className="flex items-baseline justify-between gap-2">
          <h2 id="search-heading" className="font-semibold">{t("Thêm sản phẩm", "Add products")}</h2>
          <span className="num text-xs text-muted-foreground" data-testid="search-count">
            {loading && items.length === 0
              ? t("Đang tìm...", "Searching...")
              : mine.length > 0
                ? t(`${mine.length} của bạn · ${total} trong kho`, `${mine.length} yours · ${total} in catalog`)
                : t(`${total} sản phẩm`, `${total} products`)}
          </span>
        </div>
        <div className="relative">
          <SearchIcon className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input type="search" placeholder={t("Tên, thương hiệu hoặc hoạt chất...", "Name, brand or active...")} className="h-9 pl-8" value={query} onChange={(e) => onQueryChange(e.target.value)} aria-label={t("Tìm sản phẩm", "Search products")} />
        </div>
        {/* Product types as quick chips; scrolls sideways in the narrow column. */}
        <div
          ref={chipsRef}
          role="group"
          aria-label={t("Lọc theo loại sản phẩm", "Filter by product type")}
          className="-mx-4 flex gap-1.5 overflow-x-auto px-4 pb-0.5 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
          data-testid="category-chips"
        >
          {categories.map((o) => {
            const on = category === o.value;
            return (
              <button
                key={o.value || "all"}
                type="button"
                aria-pressed={on}
                onClick={() => onCategoryChange(o.value)}
                className={cn(
                  "shrink-0 rounded-full border px-2.5 py-1 text-xs font-medium whitespace-nowrap transition-colors outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                  on ? "border-primary bg-primary text-primary-foreground" : "bg-card text-muted-foreground hover:border-primary/50 hover:text-foreground",
                )}
              >
                {o.label}
              </button>
            );
          })}
        </div>
        {profile && (
          <div role="group" aria-label={t("Sắp xếp", "Sort")} className="flex items-center gap-1.5 text-xs" data-testid="sort-toggle">
            <span className="text-muted-foreground">{t("Xếp theo", "Sort by")}</span>
            {(
              [
                ["fit", t("Hợp da nhất", "Best fit")],
                ["name", t("Tên A–Z", "Name A–Z")],
              ] as const
            ).map(([value, text]) => (
              <button
                key={value}
                type="button"
                aria-pressed={sort === value}
                onClick={() => setSort(value)}
                className={cn(
                  "rounded-md px-2 py-0.5 font-medium transition-colors outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                  sort === value ? "bg-accent text-accent-foreground" : "text-muted-foreground hover:text-foreground",
                )}
              >
                {text}
              </button>
            ))}
          </div>
        )}
        {error && <p className="rounded-md bg-danger-soft px-2.5 py-1.5 text-xs">{t("Không tải được danh sách sản phẩm.", "Could not load products.")}</p>}
        <p className="flex items-center gap-1.5 text-xs text-muted-foreground" data-testid="drag-hint">
          <GripVerticalIcon className="size-3.5 shrink-0" aria-hidden="true" />
          {t("Kéo thả vào Sáng/Tối, hoặc bấm + Sáng / + Tối.", "Drag into AM/PM, or use + AM / + PM.")}
        </p>
      </div>

      <ul className="grid max-h-[55dvh] min-h-0 flex-1 grid-cols-[minmax(0,1fr)] content-start divide-y overflow-x-hidden overflow-y-auto overscroll-contain bg-card lg:max-h-none">
        {mine.length > 0 && (
          <li className="bg-muted/60 px-4 py-1.5 text-xs font-semibold text-muted-foreground">{t("Sản phẩm của bạn", "Your products")}</li>
        )}
        {mine.map((p) => (
          <ProductRow key={p.id} product={p} routine={routine} onAdd={onAdd} onOpen={setSelected} weather={weather} own />
        ))}
        {mine.length > 0 && items.length > 0 && (
          <li className="bg-muted/60 px-4 py-1.5 text-xs font-semibold text-muted-foreground">{t("Trong kho", "Catalog")}</li>
        )}
        {items.map((p) => (
          <ProductRow key={p.id} product={p} routine={routine} onAdd={onAdd} onOpen={setSelected} weather={weather} />
        ))}
        {nothingFound && (
          <li className="grid justify-items-start gap-2 bg-card px-4 py-5 text-sm" data-testid="search-empty">
            <SearchXIcon className="size-5 text-muted-foreground" aria-hidden="true" />
            <p className="text-muted-foreground">
              {query.trim() && category
                ? t(`Không có sản phẩm nào khớp “${query.trim()}” trong mục ${categoryLabel}.`, `No ${categoryLabel} matches “${query.trim()}”.`)
                : query.trim()
                  ? t(`Không có sản phẩm nào khớp “${query.trim()}”.`, `Nothing matches “${query.trim()}”.`)
                  : t(`Chưa có sản phẩm nào trong mục ${categoryLabel}.`, `No products in ${categoryLabel} yet.`)}
            </p>
            <div className="flex flex-wrap gap-1.5">
              {category && (
                <Button size="sm" variant="outline" onClick={() => onCategoryChange("")}>
                  {t("Tìm trong tất cả loại", "Search all types")}
                </Button>
              )}
              {query.trim() && (
                <Button size="sm" variant="outline" onClick={() => onQueryChange("")}>
                  {t("Xoá từ khoá", "Clear search")}
                </Button>
              )}
            </div>
          </li>
        )}
        {items.length < total && (
          <li className="bg-card p-2">
            <Button variant="ghost" className="w-full" onClick={loadMore} disabled={loading}>
              {t(`Xem thêm (${total - items.length})`, `Show more (${total - items.length})`)}
            </Button>
          </li>
        )}
      </ul>
      <div className="grid gap-1.5 border-t px-4 py-3">
        {nothingFound && (
          <p className="text-sm text-muted-foreground">{t("Không thấy sản phẩm? Thêm sản phẩm của bạn.", "Can't find your product? Add it yourself.")}</p>
        )}
        <Button
          variant={nothingFound ? "default" : "outline"}
          className="w-full"
          onClick={() => setAdding(true)}
        >
          <PackagePlusIcon />
          {t("Thêm sản phẩm của bạn", "Add your own product")}
        </Button>
      </div>
      <ProductInciDialog product={selected} onClose={() => setSelected(null)} onAdd={onAdd} />
      <AddProductDialog open={adding} onOpenChange={setAdding} />
    </Card>
  );
}

function ProductRow({
  product: p,
  routine,
  onAdd,
  onOpen,
  own,
  weather,
}: {
  product: Product;
  routine: Routine;
  onAdd: (product: Product, session: Session) => void;
  onOpen: (product: Product) => void;
  own?: boolean;
  weather: AiWeather;
}) {
  const { meta, label } = useMeta();
  const { t, pick } = useI18n();
  const item: DragItem = { kind: "new", product: p };
  const { setNodeRef, listeners, isDragging } = useDraggable({ id: `new:${p.id}`, data: item });
  // Actives first (what it does), then warnings (what to watch out for).
  const fit = isRanked(p) ? p : null;
  const badges = [
    ...p.active_classes.map((a) => ({ key: a, text: label("actives", a), warn: false })),
    ...p.flags.map((f) => ({ key: f, text: FLAG_LABELS[f] ? pick(FLAG_LABELS[f]) : f, warn: true })),
  ];
  return (
    <li
      ref={setNodeRef}
      {...listeners}
      data-testid={own ? "own-product-item" : "product-item"}
      data-drag-product={p.id}
      className={cn("group/drag relative grid cursor-grab touch-manipulation gap-2 bg-card px-4 py-3 select-none transition-colors hover:bg-accent/30 active:cursor-grabbing [-webkit-touch-callout:none]", isDragging && "opacity-50")}
    >
      <GripVerticalIcon
        className="absolute top-3 right-2 size-4 text-muted-foreground/30 transition-colors group-hover/drag:text-muted-foreground"
        aria-hidden="true"
      />
      <div className="flex items-start gap-3 pr-4">
        <div className="flex size-12 shrink-0 items-center justify-center overflow-hidden rounded-lg border border-border/60 bg-white p-1">
          {p.image_url ? (
            <img src={p.image_url} alt={p.name} loading="lazy" decoding="async" className="h-full w-full object-contain" />
          ) : (
            <span className="text-xs font-semibold text-muted-foreground" aria-hidden="true">{p.brand.slice(0, 2).toUpperCase()}</span>
          )}
        </div>
        <div className="min-w-0 flex-1">
          <p className="truncate text-xs text-muted-foreground">
            {p.brand} · {label("categories", p.category)}
          </p>
          <button
            type="button"
            onClick={() => onOpen(p)}
            aria-haspopup="dialog"
            title={t("Xem thành phần", "View ingredients")}
            className="line-clamp-2 text-left text-sm leading-snug font-medium underline-offset-2 outline-none hover:text-primary hover:underline focus-visible:underline"
          >
            {p.name}
          </button>
        </div>
      </div>
      {fit && <FitReasons product={fit} />}
      {(own || p.texture || badges.length > 0) && (
        <div className="flex flex-wrap gap-1">
          {own && <Badge className="font-normal">{t("Của bạn", "Yours")}</Badge>}
          {p.texture && (() => {
            const fit = textureFit(meta?.texture_fit_weather, weather, p.texture, p.category);
            const climate = label("weathers", weather).toLowerCase();
            return (
              <Badge
                variant="outline"
                data-testid="texture-badge"
                data-fit={fit}
                title={
                  fit > 0
                    ? t(`Kết cấu hợp thời tiết của bạn (${climate})`, `Texture suits your climate (${climate})`)
                    : fit < 0
                      ? t(`Kết cấu có thể không hợp thời tiết của bạn (${climate})`, `Texture may not suit your climate (${climate})`)
                      : undefined
                }
                className={cn(
                  "font-normal",
                  fit > 0 && "border-good/40 bg-good-soft text-good",
                  fit < 0 && "border-warning/40 bg-warning-soft text-warning",
                  fit === 0 && "border-primary/30 bg-primary/5 text-primary",
                )}
              >
                {fit > 0 && <ThermometerSunIcon aria-hidden="true" />}
                {fit < 0 && <TriangleAlertIcon aria-hidden="true" />}
                {label("textures", p.texture)}
              </Badge>
            );
          })()}
          {badges.slice(0, 3).map((b) => (
            <Badge key={b.key} variant="secondary" className={cn("font-normal", b.warn ? "bg-warning-soft text-warning" : "bg-accent text-accent-foreground")}>
              {b.text}
            </Badge>
          ))}
          {badges.length > 3 && (
            <Badge variant="outline" className="font-normal text-muted-foreground" title={badges.slice(3).map((b) => b.text).join(", ")}>
              +{badges.length - 3}
            </Badge>
          )}
        </div>
      )}
      <div className="flex items-center gap-1.5">
        <span className="num flex-1 text-sm font-semibold">{formatVnd(p.price_vnd)}</span>
        <Button size="xs" variant="outline" disabled={routine.am.includes(p.id)} onClick={() => onAdd(p, "am")} aria-label={t(`Thêm ${p.name} vào buổi sáng`, `Add ${p.name} to the morning`)}>
          <PlusIcon />
          {t("Sáng", "AM")}
        </Button>
        <Button size="xs" variant="outline" disabled={routine.pm.includes(p.id)} onClick={() => onAdd(p, "pm")} aria-label={t(`Thêm ${p.name} vào buổi tối`, `Add ${p.name} to the evening`)}>
          <PlusIcon />
          {t("Tối", "PM")}
        </Button>
      </div>
    </li>
  );
}

/** The skin-fit score with its grade, then the main reasons: what helps in green, what to watch out for in amber. */
function FitReasons({ product }: { product: RankedProduct }) {
  const { t } = useI18n();
  const notes = product.fit_notes.filter((n) => n.delta !== 0).slice(0, 2);
  return (
    <div className="grid gap-1" title={product.fit_notes.map((n) => n.text).join("\n") || undefined}>
      <p className="flex items-center gap-1.5 text-xs">
        <span
          data-testid="fit-score"
          aria-label={t(`Độ hợp da ${product.fit}/100`, `Skin fit ${product.fit}/100`)}
          className={cn("num rounded-md px-1.5 py-0.5 font-semibold", LEVEL_BADGE[level(product.fit)])}
        >
          {product.fit}
        </span>
        <span className="text-muted-foreground">
          {t("Hợp da", "Skin fit")} · {product.fit_grade}
        </span>
      </p>
      {notes.length > 0 && (
        <ul className="grid gap-0.5 text-xs leading-snug" data-testid="fit-reasons">
          {notes.map((n) => (
            <li key={n.text} className={cn("line-clamp-1", n.delta > 0 ? "text-good" : "text-warning")}>
              <span aria-hidden="true">{n.delta > 0 ? "+ " : "– "}</span>
              {n.text}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
