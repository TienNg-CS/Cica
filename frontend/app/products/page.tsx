"use client";

// Product catalog with filters. Filter state lives in the URL (?category=…&exclude=…), so a
// filtered view can be shared and Back/Forward work.

import { FlaskConicalIcon, SearchIcon, SlidersHorizontalIcon, SparklesIcon, TriangleAlertIcon, XIcon } from "lucide-react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { toast } from "sonner";

import { PageLoading } from "@/components/AuthGate";
import { FilterPanel } from "@/components/catalog/FilterPanel";
import { ProductCard } from "@/components/catalog/ProductCard";
import { ProductInciDialog } from "@/components/catalog/ProductInci";
import { PageHeader } from "@/components/PageHeader";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select";
import { Sheet, SheetContent, SheetFooter, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import { api, formatVnd } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import {
  EMPTY_FILTERS,
  FREE_FROM,
  activeCount,
  filtersFromParams,
  filtersToParams,
  type CatalogFilters,
} from "@/lib/catalog";
import { useMeta } from "@/lib/meta";
import { loadProfile } from "@/lib/storage";
import type { CatalogSort, Facets, FreeFrom, Product } from "@/lib/types";

const PAGE_SIZE = 24;

function query(f: CatalogFilters) {
  return { ...f, q: f.q.trim() };
}

function priceText(min: number | null, max: number | null) {
  if (min !== null && max !== null) return `${formatVnd(min)} – ${formatVnd(max)}`;
  if (min !== null) return `Từ ${formatVnd(min)}`;
  return `Đến ${formatVnd(max)}`;
}

function Catalog() {
  const { label } = useMeta();
  const { token } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const [filters, setFilters] = useState<CatalogFilters>(() => filtersFromParams(new URLSearchParams(params.toString())));
  const [facets, setFacets] = useState<Facets | null>(null);
  const [items, setItems] = useState<Product[]>([]);
  const [selected, setSelected] = useState<Product | null>(null);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [sheetOpen, setSheetOpen] = useState(false);
  const lastUrl = useRef(params.toString());

  useEffect(() => {
    api.facets().then(setFacets).catch(() => undefined);
  }, []);

  // Back/Forward: the URL changed without us, so read the filters from it.
  useEffect(() => {
    const current = params.toString();
    if (current !== lastUrl.current) {
      lastUrl.current = current;
      setFilters(filtersFromParams(new URLSearchParams(current)));
    }
  }, [params]);

  const update = useCallback((patch: Partial<CatalogFilters>) => {
    setFilters((f) => ({ ...f, ...patch }));
  }, []);

  // Keep the URL in sync and fetch the first page (debounced while typing).
  useEffect(() => {
    const qs = filtersToParams(filters).toString();
    if (qs !== lastUrl.current) {
      // Each filter change is a history step (Back undoes it); typing in search is not.
      const typingOnly =
        filtersToParams({ ...filters, q: "" }).toString() ===
        filtersToParams({ ...filtersFromParams(new URLSearchParams(lastUrl.current)), q: "" }).toString();
      lastUrl.current = qs;
      const href = qs ? `${pathname}?${qs}` : pathname;
      if (typingOnly) router.replace(href, { scroll: false });
      else router.push(href, { scroll: false });
    }
    const controller = new AbortController();
    const timer = setTimeout(() => {
      setLoading(true);
      api
        .products({ ...query(filters), limit: PAGE_SIZE }, controller.signal)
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
  }, [filters, pathname, router]);

  const loadMore = () => {
    setLoading(true);
    api
      .products({ ...query(filters), limit: PAGE_SIZE, offset: items.length })
      .then((page) => {
        setItems((prev) => [...prev, ...page.items]);
        setTotal(page.total);
      })
      .catch(() => setError(true))
      .finally(() => setLoading(false));
  };

  const applyMyProfile = async () => {
    let profile = loadProfile();
    if (token) {
      try {
        profile = (await api.getState(token)).profile ?? profile;
      } catch {
        // use what this browser has
      }
    }
    if (!profile) {
      toast.info("Bạn chưa có hồ sơ da. Làm quiz hoặc tạo hồ sơ trong trang Tài khoản trước.");
      return;
    }
    const exclude = new Set<FreeFrom>(filters.exclude);
    if (profile.avoid_fragrance) exclude.add("fragrance");
    if (profile.sensitivity === "high") ["fragrance", "essential_oil", "drying_alcohol"].forEach((f) => exclude.add(f as FreeFrom));
    if (profile.skin_type === "oily" || profile.concerns.includes("acne")) exclude.add("comedogenic");
    update({ skin_type: profile.skin_type, concern: profile.concerns, exclude: [...exclude] });
    toast.success("Đã lọc theo hồ sơ da của bạn.");
  };

  // Chips for every filter in use, each removable on its own.
  const chips = useMemo(() => {
    const list: { key: string; text: string; remove: Partial<CatalogFilters> }[] = [];
    filters.category.forEach((v) => list.push({ key: `c-${v}`, text: label("categories", v), remove: { category: filters.category.filter((x) => x !== v) } }));
    if (filters.skin_type) list.push({ key: "skin", text: `Hợp ${label("skin_types", filters.skin_type).toLowerCase()}`, remove: { skin_type: null } });
    filters.concern.forEach((v) => list.push({ key: `m-${v}`, text: label("concerns", v), remove: { concern: filters.concern.filter((x) => x !== v) } }));
    filters.exclude.forEach((v) =>
      list.push({ key: `x-${v}`, text: `Không ${FREE_FROM.find((f) => f.value === v)?.label.toLowerCase()}`, remove: { exclude: filters.exclude.filter((x) => x !== v) } }),
    );
    filters.active.forEach((v) => list.push({ key: `a-${v}`, text: `Có ${label("actives", v)}`, remove: { active: filters.active.filter((x) => x !== v) } }));
    if (filters.min_price !== null || filters.max_price !== null)
      list.push({ key: "price", text: priceText(filters.min_price, filters.max_price), remove: { min_price: null, max_price: null } });
    filters.brand.forEach((v) => list.push({ key: `b-${v}`, text: v, remove: { brand: filters.brand.filter((x) => x !== v) } }));
    return list;
  }, [filters, label]);

  const count = activeCount(filters);
  const clearAll = () => update({ ...EMPTY_FILTERS, q: filters.q, sort: filters.sort });

  return (
    <div>
      <PageHeader
        title="Kho sản phẩm"
        description="Sản phẩm chăm da có bán ở Việt Nam, kèm hoạt chất và những thành phần cần lưu ý."
        actions={
          <Button variant="outline" onClick={applyMyProfile}>
            <SparklesIcon />
            Lọc theo hồ sơ da
          </Button>
        }
      />

      <div className="grid items-start gap-6 lg:grid-cols-[15.5rem_minmax(0,1fr)]">
        <aside className="hidden lg:sticky lg:top-20 lg:block lg:max-h-[calc(100dvh-6rem)] lg:overflow-y-auto lg:pr-2" aria-label="Bộ lọc">
          <FilterPanel filters={filters} facets={facets} onChange={update} idPrefix="side" />
        </aside>

        <div className="min-w-0">
          <div className="mb-3 grid grid-cols-[minmax(0,1fr)_auto] gap-2 sm:grid-cols-[minmax(0,1fr)_13rem]">
            <div className="relative col-span-2 sm:col-span-1">
              <SearchIcon className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                type="search"
                placeholder="Tìm theo tên hoặc thương hiệu, gõ không dấu cũng được"
                className="h-10 bg-card pl-9"
                value={filters.q}
                onChange={(e) => update({ q: e.target.value })}
                aria-label="Tìm sản phẩm"
              />
            </div>
            <Sheet open={sheetOpen} onOpenChange={setSheetOpen}>
              <SheetTrigger asChild>
                <Button variant="outline" className="h-10 lg:hidden">
                  <SlidersHorizontalIcon />
                  Bộ lọc{count > 0 && <span className="num rounded-full bg-primary px-1.5 text-xs text-primary-foreground">{count}</span>}
                </Button>
              </SheetTrigger>
              <SheetContent side="left" className="w-[88vw] max-w-sm gap-0">
                <SheetHeader className="border-b">
                  <SheetTitle>Bộ lọc</SheetTitle>
                </SheetHeader>
                <div className="flex-1 overflow-y-auto px-4 py-4">
                  <FilterPanel filters={filters} facets={facets} onChange={update} idPrefix="sheet" />
                </div>
                <SheetFooter className="flex-row border-t">
                  <Button variant="outline" className="flex-1" onClick={clearAll} disabled={count === 0}>
                    Xoá lọc
                  </Button>
                  <Button className="flex-1" onClick={() => setSheetOpen(false)}>
                    Xem {total} sản phẩm
                  </Button>
                </SheetFooter>
              </SheetContent>
            </Sheet>
            <NativeSelect
              className="w-full [&_select]:h-10 [&_select]:bg-card"
              value={filters.sort}
              onChange={(e) => update({ sort: e.target.value as CatalogSort })}
              aria-label="Sắp xếp"
            >
              <NativeSelectOption value="name">Theo thương hiệu</NativeSelectOption>
              <NativeSelectOption value="price_asc">Giá thấp đến cao</NativeSelectOption>
              <NativeSelectOption value="price_desc">Giá cao đến thấp</NativeSelectOption>
            </NativeSelect>
          </div>

          <div className="mb-4 flex min-h-8 flex-wrap items-center gap-2">
            <p className="num mr-1 text-sm text-muted-foreground" data-testid="result-count">
              {loading && items.length === 0 ? "Đang tìm..." : `${total} sản phẩm`}
            </p>
            {chips.map((c) => (
              <button
                key={c.key}
                type="button"
                onClick={() => update(c.remove)}
                aria-label={`Bỏ lọc ${c.text}`}
                data-testid="filter-chip"
                className="inline-flex items-center gap-1 rounded-full bg-accent py-1 pr-2 pl-3 text-xs font-medium text-accent-foreground transition-colors hover:bg-accent/70 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
              >
                {c.text}
                <XIcon className="size-3.5" />
              </button>
            ))}
            {count > 1 && (
              <Button variant="link" size="sm" className="h-auto px-1" onClick={clearAll}>
                Xoá tất cả
              </Button>
            )}
          </div>

          {error && (
            <p className="mb-4 flex items-center gap-2 rounded-lg bg-danger-soft px-3 py-2 text-sm">
              <TriangleAlertIcon className="size-4 text-danger" />
              Không tải được danh sách sản phẩm.
            </p>
          )}

          {loading && items.length === 0 ? (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              {Array.from({ length: 6 }).map((_, i) => (
                <Skeleton key={i} className="h-56 rounded-xl" />
              ))}
            </div>
          ) : !error && items.length === 0 ? (
            <div className="grid justify-items-center gap-2 rounded-xl border border-dashed p-12 text-center">
              <FlaskConicalIcon className="size-6 text-muted-foreground" />
              <p className="font-medium">Không có sản phẩm khớp</p>
              <p className="max-w-sm text-sm text-muted-foreground">Bỏ bớt một vài bộ lọc, hoặc tìm bằng tên thương hiệu không dấu.</p>
              {count > 0 && (
                <Button variant="outline" size="sm" className="mt-2" onClick={clearAll}>
                  Xoá tất cả bộ lọc
                </Button>
              )}
            </div>
          ) : (
            <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3" aria-busy={loading}>
              {items.map((p) => (
                <li key={p.id} data-testid="product-card">
                  <ProductCard product={p} onOpen={() => setSelected(p)} />
                </li>
              ))}
            </ul>
          )}

          {items.length < total && (
            <div className="mt-6 flex justify-center">
              <Button variant="outline" onClick={loadMore} disabled={loading}>
                Xem thêm {Math.min(PAGE_SIZE, total - items.length)} sản phẩm
              </Button>
            </div>
          )}
        </div>
      </div>

      <ProductInciDialog product={selected} onClose={() => setSelected(null)} />
    </div>
  );
}

export default function ProductsPage() {
  return (
    <Suspense fallback={<PageLoading />}>
      <Catalog />
    </Suspense>
  );
}
