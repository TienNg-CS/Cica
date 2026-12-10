"use client";

import { useDraggable } from "@dnd-kit/core";
import { GripVerticalIcon, PackagePlusIcon, PlusIcon, SearchIcon } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { AddProductDialog } from "@/components/AddProductDialog";
import { ProductInciDialog } from "@/components/catalog/ProductInci";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select";
import { api, formatVnd } from "@/lib/api";
import { useMeta } from "@/lib/meta";
import { useMyProducts } from "@/lib/myProducts";
import { FLAG_LABELS } from "@/lib/score";
import type { DragItem } from "@/lib/dnd";
import { filterOwn } from "@/lib/textSearch";
import type { Product, Routine, Session } from "@/lib/types";
import { cn } from "@/lib/utils";
import { useI18n } from "@/lib/i18n";

const PAGE_SIZE = 20;


interface Props {
  category: string;
  onCategoryChange: (category: string) => void;
  routine: Routine;
  onAdd: (product: Product, session: Session) => void;
}

export function ProductSearch({ category, onCategoryChange, routine, onAdd }: Props) {
  const { meta, label } = useMeta();
  const [query, setQuery] = useState("");
  const [items, setItems] = useState<Product[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(false);
  const [selected, setSelected] = useState<Product | null>(null);
  const [adding, setAdding] = useState(false);
  const { t } = useI18n();
  const { items: myProducts } = useMyProducts();

  // The person's own products, filtered here with the same search box and type.
  const mine = useMemo(() => filterOwn(myProducts, { q: query, categories: category ? [category] : [] }), [myProducts, query, category]);

  // Debounced search; restarts from the first page whenever the query or category changes.
  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => {
      setLoading(true);
      api
        .products({ q: query.trim(), category, limit: PAGE_SIZE }, controller.signal)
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
  }, [query, category]);

  const loadMore = () => {
    setLoading(true);
    api
      .products({ q: query.trim(), category, limit: PAGE_SIZE, offset: items.length })
      .then((page) => {
        setItems((prev) => [...prev, ...page.items]);
        setTotal(page.total);
      })
      .catch(() => setError(true))
      .finally(() => setLoading(false));
  };

  return (
    <Card className="gap-3" aria-labelledby="search-heading">
      <CardHeader>
        <CardTitle id="search-heading">{t("Thêm sản phẩm", "Add products")}</CardTitle>
      </CardHeader>
      <CardContent className="grid gap-2">
        <div className="relative">
          <SearchIcon className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input type="search" placeholder={t("Tên hoặc thương hiệu...", "Name or brand...")} className="pl-8" value={query} onChange={(e) => setQuery(e.target.value)} aria-label={t("Tìm sản phẩm", "Search products")} />
        </div>
        <NativeSelect className="w-full" value={category} onChange={(e) => onCategoryChange(e.target.value)} aria-label={t("Lọc theo loại sản phẩm", "Filter by product type")}>
          <NativeSelectOption value="">{t("Tất cả loại", "All types")}</NativeSelectOption>
          {meta?.categories.map((o) => (
            <NativeSelectOption key={o.value} value={o.value}>
              {o.label}
            </NativeSelectOption>
          ))}
        </NativeSelect>
        {error && <p className="rounded-md bg-danger-soft px-2.5 py-1.5 text-xs">{t("Không tải được danh sách sản phẩm.", "Could not load products.")}</p>}
        <p className="num text-xs text-muted-foreground">{loading && items.length === 0
            ? t("Đang tìm...", "Searching...")
            : mine.length > 0
              ? t(`${mine.length} của bạn, ${total} trong kho`, `${mine.length} yours, ${total} in the catalog`)
              : t(`${total} sản phẩm`, `${total} products`)}</p>
        <p className="flex items-center gap-1.5 text-xs text-muted-foreground" data-testid="drag-hint">
          <GripVerticalIcon className="size-3.5 shrink-0" aria-hidden="true" />
          {t("Kéo sản phẩm thả vào Buổi sáng hoặc Buổi tối, hoặc bấm + Sáng / + Tối.", "Drag a product into Morning or Evening, or use + AM / + PM.")}
        </p>
      </CardContent>

      <ul className="grid max-h-[min(70vh,44rem)] gap-px overflow-y-auto border-y bg-border">
        {mine.length > 0 && (
          <li className="bg-muted/60 px-4 py-1.5 text-xs font-semibold text-muted-foreground">{t("Sản phẩm của bạn", "Your products")}</li>
        )}
        {mine.map((p) => (
          <ProductRow key={p.id} product={p} routine={routine} onAdd={onAdd} onOpen={setSelected} own />
        ))}
        {mine.length > 0 && items.length > 0 && (
          <li className="bg-muted/60 px-4 py-1.5 text-xs font-semibold text-muted-foreground">{t("Trong kho", "Catalog")}</li>
        )}
        {items.map((p) => (
          <ProductRow key={p.id} product={p} routine={routine} onAdd={onAdd} onOpen={setSelected} />
        ))}
      </ul>
      {items.length < total && (
        <div className="px-4">
          <Button variant="ghost" className="w-full" onClick={loadMore} disabled={loading}>
            {t("Xem thêm", "Show more")}
          </Button>
        </div>
      )}
      <div className="grid gap-1.5 px-4">
        {!loading && !error && total === 0 && mine.length === 0 && (
          <p className="text-sm text-muted-foreground">{t("Không thấy sản phẩm? Thêm sản phẩm của bạn.", "Can't find your product? Add it yourself.")}</p>
        )}
        <Button
          variant={!loading && !error && total === 0 && mine.length === 0 ? "default" : "outline"}
          className="w-full"
          onClick={() => setAdding(true)}
        >
          <PackagePlusIcon />
          {t("Thêm sản phẩm của bạn", "Add your own product")}
        </Button>
      </div>
      <ProductInciDialog product={selected} onClose={() => setSelected(null)} />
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
}: {
  product: Product;
  routine: Routine;
  onAdd: (product: Product, session: Session) => void;
  onOpen: (product: Product) => void;
  own?: boolean;
}) {
  const { label } = useMeta();
  const { t, pick } = useI18n();
  const item: DragItem = { kind: "new", product: p };
  const { setNodeRef, listeners, isDragging } = useDraggable({ id: `new:${p.id}`, data: item });
  return (
    <li
      ref={setNodeRef}
      {...listeners}
      data-testid={own ? "own-product-item" : "product-item"}
      data-drag-product={p.id}
      className={cn("group/drag relative grid cursor-grab touch-manipulation gap-2 bg-card px-4 py-3 select-none active:cursor-grabbing [-webkit-touch-callout:none]", isDragging && "opacity-50")}
    >
      <GripVerticalIcon
        className="absolute top-3 right-2 size-4 text-muted-foreground/40 transition-colors group-hover/drag:text-muted-foreground"
        aria-hidden="true"
      />
      <div className="flex items-start gap-2.5 pr-4">
        {p.image_url && (
          <div className="flex size-11 shrink-0 items-center justify-center overflow-hidden rounded-lg border border-border/60 bg-white p-1">
            <img
              src={p.image_url}
              alt={p.name}
              loading="lazy"
              decoding="async"
              className="h-full w-full object-contain"
            />
          </div>
        )}
        <div className="min-w-0 flex-1">
          <p className="text-xs text-muted-foreground">{p.brand}</p>
          <button
            type="button"
            onClick={() => onOpen(p)}
            aria-haspopup="dialog"
            title={t("Xem thành phần", "View ingredients")}
            className="text-left text-sm leading-snug font-medium underline-offset-2 outline-none hover:text-primary hover:underline focus-visible:underline"
          >
            {p.name}
          </button>
        </div>
      </div>
      <div className="flex flex-wrap gap-1">
        {own && <Badge className="font-normal">{t("Của bạn", "Yours")}</Badge>}
        <Badge variant="outline" className="font-normal">
          {label("categories", p.category)}
        </Badge>
        {p.active_classes.slice(0, 3).map((a) => (
          <Badge key={a} variant="secondary" className="bg-accent font-normal text-accent-foreground">
            {label("actives", a)}
          </Badge>
        ))}
        {p.flags.map((f) => (
          <Badge key={f} variant="secondary" className="bg-warning-soft font-normal text-warning">
            {FLAG_LABELS[f] ? pick(FLAG_LABELS[f]) : f}
          </Badge>
        ))}
      </div>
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
