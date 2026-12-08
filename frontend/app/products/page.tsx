"use client";

// Product catalog: backed by GET /products (search + category).
// Price sorting runs on the products already loaded; move it to the backend when the catalog grows.

import { FlaskConicalIcon, SearchIcon, TriangleAlertIcon } from "lucide-react";
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { PageHeader } from "@/components/PageHeader";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select";
import { Skeleton } from "@/components/ui/skeleton";
import { api, formatVnd } from "@/lib/api";
import { useMeta } from "@/lib/meta";
import { FLAG_LABELS } from "@/lib/score";
import type { Product } from "@/lib/types";
import { cn } from "@/lib/utils";

const PAGE_SIZE = 24;
type Sort = "name" | "price-asc" | "price-desc";

function ActiveBadges({ product, max }: { product: Product; max?: number }) {
  const { label } = useMeta();
  const actives = max ? product.active_classes.slice(0, max) : product.active_classes;
  return (
    <>
      {actives.map((a) => (
        <Badge key={a} variant="secondary" className="bg-accent font-medium text-accent-foreground">
          {label("actives", a)}
        </Badge>
      ))}
      {product.flags.map((f) => (
        <Badge key={f} variant="secondary" className="bg-warning-soft font-medium text-warning">
          {FLAG_LABELS[f] ?? f}
        </Badge>
      ))}
    </>
  );
}

export default function ProductsPage() {
  const { meta, label } = useMeta();
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");
  const [sort, setSort] = useState<Sort>("name");
  const [items, setItems] = useState<Product[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [selected, setSelected] = useState<Product | null>(null);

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
        .finally(() => {
          if (!controller.signal.aborted) setLoading(false);
        });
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

  const sorted = useMemo(() => {
    if (sort === "name") return items;
    const price = (p: Product) => p.price_vnd ?? (sort === "price-asc" ? Infinity : -Infinity);
    return [...items].sort((a, b) => (sort === "price-asc" ? price(a) - price(b) : price(b) - price(a)));
  }, [items, sort]);

  return (
    <div>
      <PageHeader
        title="Kho sản phẩm"
        description="Sản phẩm chăm da có bán ở Việt Nam, kèm hoạt chất và những thành phần cần lưu ý."
      />

      <div className="mb-4 grid gap-3 sm:grid-cols-[1fr_14rem]">
        <div className="relative">
          <SearchIcon className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            type="search"
            placeholder="Tìm theo tên hoặc thương hiệu, gõ không dấu cũng được"
            className="h-10 bg-card pl-9"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label="Tìm sản phẩm"
          />
        </div>
        <NativeSelect className="w-full [&_select]:h-10 [&_select]:bg-card" value={sort} onChange={(e) => setSort(e.target.value as Sort)} aria-label="Sắp xếp">
          <NativeSelectOption value="name">Theo thương hiệu</NativeSelectOption>
          <NativeSelectOption value="price-asc">Giá thấp đến cao</NativeSelectOption>
          <NativeSelectOption value="price-desc">Giá cao đến thấp</NativeSelectOption>
        </NativeSelect>
      </div>

      <div className="mb-5 flex gap-2 overflow-x-auto pb-1" role="group" aria-label="Lọc theo loại sản phẩm">
        {[{ value: "", label: "Tất cả" }, ...(meta?.categories ?? [])].map((o) => (
          <button
            key={o.value || "all"}
            type="button"
            aria-pressed={category === o.value}
            onClick={() => setCategory(o.value)}
            className={cn(
              "shrink-0 rounded-full border px-3.5 py-1.5 text-sm whitespace-nowrap transition-colors outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
              category === o.value ? "border-foreground bg-foreground text-background" : "bg-card hover:border-foreground/40",
            )}
          >
            {o.label}
          </button>
        ))}
      </div>

      {error && (
        <p className="mb-4 flex items-center gap-2 rounded-lg bg-danger-soft px-3 py-2 text-sm">
          <TriangleAlertIcon className="size-4 text-danger" />
          Không tải được danh sách sản phẩm.
        </p>
      )}
      <p className="num mb-3 text-sm text-muted-foreground">{loading && items.length === 0 ? "Đang tải..." : `${total} sản phẩm`}</p>

      {loading && items.length === 0 ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <Skeleton key={i} className="h-56 rounded-xl" />
          ))}
        </div>
      ) : !error && items.length === 0 ? (
        <div className="grid justify-items-center gap-2 rounded-xl border border-dashed p-12 text-center">
          <FlaskConicalIcon className="size-6 text-muted-foreground" />
          <p className="font-medium">Không có sản phẩm khớp</p>
          <p className="text-sm text-muted-foreground">Thử bỏ dấu, gõ tên thương hiệu, hoặc chọn Tất cả.</p>
        </div>
      ) : (
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {sorted.map((p) => (
            <li key={p.id} data-testid="product-card">
              <button
                type="button"
                onClick={() => setSelected(p)}
                aria-label={`Xem chi tiết ${p.name}`}
                className="group flex h-full w-full flex-col rounded-xl border bg-card p-4 text-left transition-colors outline-none hover:border-foreground/30 focus-visible:ring-3 focus-visible:ring-ring/50"
              >
                <div className="flex items-start justify-between gap-3 text-xs text-muted-foreground">
                  <span>{label("categories", p.category)}</span>
                  <span className="num">{p.size}</span>
                </div>
                <p className="mt-3 text-xs font-medium text-muted-foreground">{p.brand}</p>
                <h3 className="mt-0.5 leading-snug font-semibold group-hover:text-primary">{p.name}</h3>
                <p className="mt-2 line-clamp-2 text-xs leading-relaxed text-muted-foreground" title={p.ingredients.join(", ")}>
                  {p.ingredients.slice(0, 5).join(", ")}
                  {p.ingredients.length > 5 && "…"}
                </p>
                <div className="mt-3 flex flex-wrap gap-1.5">
                  <ActiveBadges product={p} max={3} />
                </div>
                <p className="num mt-auto pt-4 text-lg font-bold">{formatVnd(p.price_vnd)}</p>
              </button>
            </li>
          ))}
        </ul>
      )}

      {items.length < total && (
        <div className="mt-6 flex justify-center">
          <Button variant="outline" onClick={loadMore} disabled={loading}>
            Xem thêm
          </Button>
        </div>
      )}

      <Dialog open={selected !== null} onOpenChange={(open) => !open && setSelected(null)}>
        <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-xl">
          {selected && (
            <>
              <DialogHeader>
                <p className="text-sm text-muted-foreground">{selected.brand}</p>
                <DialogTitle className="text-xl">{selected.name}</DialogTitle>
                <DialogDescription>
                  {label("categories", selected.category)}
                  {selected.texture ? `, ${label("textures", selected.texture).toLowerCase()}` : ""}
                </DialogDescription>
              </DialogHeader>

              <dl className="grid grid-cols-2 gap-4 rounded-lg bg-muted/60 p-4 text-sm">
                <div>
                  <dt className="text-xs text-muted-foreground">Giá tham khảo</dt>
                  <dd className="num mt-0.5 font-semibold">
                    {formatVnd(selected.price_vnd)}
                    {selected.size ? ` / ${selected.size}` : ""}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-muted-foreground">Loại da khuyên dùng</dt>
                  <dd className="mt-0.5 font-semibold">
                    {selected.skin_types.length ? selected.skin_types.map((s) => label("skin_types", s)).join(", ") : "Mọi loại da"}
                  </dd>
                </div>
              </dl>

              {(selected.active_classes.length > 0 || selected.flags.length > 0) && (
                <div className="grid gap-2">
                  <h3 className="text-sm font-semibold">Hoạt chất và lưu ý</h3>
                  <div className="flex flex-wrap gap-1.5">
                    <ActiveBadges product={selected} />
                  </div>
                </div>
              )}

              <div className="grid gap-2">
                <h3 className="text-sm font-semibold">Thành phần (INCI)</h3>
                <ol className="num grid gap-1 border-t-2 border-foreground pt-2 text-xs leading-relaxed">
                  {selected.ingredients.map((ing, i) => (
                    <li key={`${ing}-${i}`} className="flex gap-3 border-b border-foreground/10 pb-1 last:border-0">
                      <span className="w-5 text-right text-muted-foreground">{i + 1}</span>
                      <span>{ing}</span>
                    </li>
                  ))}
                </ol>
                <p className="text-xs text-muted-foreground">Thành phần xếp theo thứ tự trên bao bì, nhiều nhất trước.</p>
              </div>

              {!selected.verified && (
                <p className="rounded-lg bg-warning-soft px-3 py-2 text-xs">
                  Dữ liệu mẫu, chưa đối chiếu với bao bì chính hãng.
                </p>
              )}

              <DialogFooter>
                <Button variant="outline" onClick={() => setSelected(null)}>
                  Đóng
                </Button>
                <Button asChild>
                  <Link href="/builder">Mở Routine builder</Link>
                </Button>
              </DialogFooter>
            </>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
