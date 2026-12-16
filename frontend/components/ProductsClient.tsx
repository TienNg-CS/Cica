"use client";

// Product catalog with filters. Filter state lives in the URL (?category=…&exclude=…), so a
// filtered view can be shared and Back/Forward work.

import { FlaskConicalIcon, PackagePlusIcon, SearchIcon, SlidersHorizontalIcon, SparklesIcon, TriangleAlertIcon, XIcon } from "lucide-react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { toast } from "sonner";

import { AddProductDialog } from "@/components/AddProductDialog";
import { OwnProductActions, useOwnProductEditor } from "@/components/OwnProductEditor";
import { PageLoading } from "@/components/AuthGate";
import { FilterPanel } from "@/components/catalog/FilterPanel";
import { ProductCard } from "@/components/catalog/ProductCard";
import { ProductInciDialog } from "@/components/catalog/ProductInci";
import { EASE, m } from "@/components/motion";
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
import { useMyProducts } from "@/lib/myProducts";
import { loadProfile } from "@/lib/storage";
import { filterOwn } from "@/lib/textSearch";
import { normalizeProfile, type CatalogSort, type Facets, type FreeFrom, type Product } from "@/lib/types";
import { useI18n } from "@/lib/i18n";

const PAGE_SIZE = 24;

function query(f: CatalogFilters) {
  return { ...f, q: f.q.trim() };
}

function priceText(min: number | null, max: number | null, t: (vi: string, en: string) => string) {
  if (min !== null && max !== null) return `${formatVnd(min)} – ${formatVnd(max)}`;
  if (min !== null) return t(`Từ ${formatVnd(min)}`, `From ${formatVnd(min)}`);
  return t(`Đến ${formatVnd(max)}`, `Up to ${formatVnd(max)}`);
}

interface ProductsClientProps {
  initialFacets?: Facets | null;
  initialItems?: Product[];
  initialTotal?: number;
  initialLoaded?: boolean;
}

function Catalog({
  initialFacets = null,
  initialItems = [],
  initialTotal = 0,
  initialLoaded = false,
}: ProductsClientProps) {
  const { label } = useMeta();
  const { t, pick, lang } = useI18n();
  const { status } = useAuth();
  const signedIn = status === "signed-in";
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const [filters, setFilters] = useState<CatalogFilters>(() => filtersFromParams(new URLSearchParams(params.toString())));
  const [facets, setFacets] = useState<Facets | null>(initialFacets);
  const [items, setItems] = useState<Product[]>(initialItems);
  const [selected, setSelected] = useState<Product | null>(null);
  const [adding, setAdding] = useState(false);
  const { items: myProducts } = useMyProducts();
  const ownEditor = useOwnProductEditor();
  const [total, setTotal] = useState(initialTotal);
  const [loading, setLoading] = useState(!initialLoaded);
  const [error, setError] = useState(false);
  const [sheetOpen, setSheetOpen] = useState(false);
  const lastUrl = useRef(params.toString());
  const skipFirstFetch = useRef(initialLoaded);
  const lastLang = useRef(lang);

  useEffect(() => {
    if (initialFacets) return;
    api.facets().then(setFacets).catch(() => undefined);
  }, [initialFacets]);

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
    } else if (skipFirstFetch.current && lang === lastLang.current) {
      skipFirstFetch.current = false;
      return;
    }
    lastLang.current = lang;
    skipFirstFetch.current = false;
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
  }, [filters, lang, pathname, router]);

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
    if (signedIn) {
      try {
        profile = normalizeProfile((await api.getState()).profile) ?? profile;
      } catch {
        // use what this browser has
      }
    }
    if (!profile) {
      toast.info(t("Bạn chưa có hồ sơ da. Làm quiz hoặc tạo hồ sơ trong trang Tài khoản trước.", "You have no skin profile yet. Take the quiz or create one on the Account page first."));
      return;
    }
    const exclude = new Set<FreeFrom>(filters.exclude);
    if (profile.avoid_fragrance) exclude.add("fragrance");
    if (profile.sensitivity === "high") ["fragrance", "essential_oil", "drying_alcohol"].forEach((f) => exclude.add(f as FreeFrom));
    if (profile.skin_type === "oily" || profile.concerns.includes("acne")) exclude.add("comedogenic");
    if (profile.allergens.includes("essential_oil")) exclude.add("essential_oil");
    if (profile.allergens.includes("drying_alcohol")) exclude.add("drying_alcohol");
    update({
      skin_type: profile.skin_type,
      concern: profile.concerns,
      exclude: [...exclude],
      // Groups already covered by the "Free from" checkboxes are not repeated.
      allergen: profile.allergens.filter((g) => g !== "essential_oil" && g !== "drying_alcohol"),
      avoid_active: profile.avoid_actives,
      avoid_ingredient: profile.avoid_ingredients,
    });
    toast.success(t("Đã lọc theo hồ sơ da của bạn.", "Filtered by your skin profile."));
  };

  // Chips for every filter in use, each removable on its own.
  const chips = useMemo(() => {
    const list: { key: string; text: string; remove: Partial<CatalogFilters> }[] = [];
    filters.category.forEach((v) => list.push({ key: `c-${v}`, text: label("categories", v), remove: { category: filters.category.filter((x) => x !== v) } }));
    if (filters.skin_type) list.push({ key: "skin", text: t(`Hợp ${label("skin_types", filters.skin_type).toLowerCase()}`, `Suits ${label("skin_types", filters.skin_type).toLowerCase()}`), remove: { skin_type: null } });
    filters.concern.forEach((v) => list.push({ key: `m-${v}`, text: label("concerns", v), remove: { concern: filters.concern.filter((x) => x !== v) } }));
    filters.exclude.forEach((v) =>
      list.push({ key: `x-${v}`, text: t("Không ", "No ") + pick(FREE_FROM.find((f) => f.value === v)!.label).toLowerCase(), remove: { exclude: filters.exclude.filter((x) => x !== v) } }),
    );
    filters.active.forEach((v) => list.push({ key: `a-${v}`, text: t(`Có ${label("actives", v)}`, `With ${label("actives", v)}`), remove: { active: filters.active.filter((x) => x !== v) } }));
    if (filters.min_price !== null || filters.max_price !== null)
      list.push({ key: "price", text: priceText(filters.min_price, filters.max_price, t), remove: { min_price: null, max_price: null } });
    filters.brand.forEach((v) => list.push({ key: `b-${v}`, text: v, remove: { brand: filters.brand.filter((x) => x !== v) } }));
    const without = t("Không chứa ", "Free from ");
    filters.allergen.forEach((v) =>
      list.push({ key: `g-${v}`, text: without + label("allergens", v), remove: { allergen: filters.allergen.filter((x) => x !== v) } }),
    );
    filters.avoid_active.forEach((v) =>
      list.push({ key: `aa-${v}`, text: without + label("actives", v), remove: { avoid_active: filters.avoid_active.filter((x) => x !== v) } }),
    );
    filters.avoid_ingredient.forEach((v) =>
      list.push({ key: `ai-${v}`, text: without + v, remove: { avoid_ingredient: filters.avoid_ingredient.filter((x) => x !== v) } }),
    );
    return list;
  }, [filters, label, t, pick]);

  const count = activeCount(filters);

  // The person's own products (only they see them), matched on the search box, types and brands.
  // Hidden while other filters are on: those (skin type, concerns, price...) are applied by the server.
  const mine = useMemo(() => {
    const other =
      filters.skin_type !== null ||
      filters.concern.length + filters.active.length + filters.exclude.length > 0 ||
      filters.min_price !== null ||
      filters.max_price !== null ||
      filters.allergen.length + filters.avoid_active.length + filters.avoid_ingredient.length > 0;
    return other ? [] : filterOwn(myProducts, { q: filters.q, categories: filters.category, brands: filters.brand });
  }, [myProducts, filters]);
  const clearAll = () => update({ ...EMPTY_FILTERS, q: filters.q, sort: filters.sort });

  return (
    <div>
      <PageHeader
        title={t("Kho sản phẩm", "Products")}
        description={t("Sản phẩm chăm da có bán ở Việt Nam, kèm hoạt chất và những thành phần cần lưu ý.", "Skincare products sold in Vietnam, with their actives and ingredients to watch out for.")}
        actions={
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" onClick={applyMyProfile}>
              <SparklesIcon />
              {t("Lọc theo hồ sơ da", "Filter by my skin profile")}
            </Button>
            <Button onClick={() => setAdding(true)}>
              <PackagePlusIcon />
              {t("Thêm sản phẩm của bạn", "Add your own product")}
            </Button>
          </div>
        }
      />

      <div className="grid items-start gap-7 lg:grid-cols-[16.5rem_minmax(0,1fr)]">
        <aside
          className="hidden rounded-3xl border border-foreground/8 bg-card p-5 shadow-[0_2px_12px_rgba(20,35,27,0.03)] lg:sticky lg:top-20 lg:block lg:max-h-[calc(100dvh-6rem)] lg:overflow-y-auto"
          aria-label={t("Bộ lọc", "Filters")}
        >
          <FilterPanel filters={filters} facets={facets} onChange={update} idPrefix="side" />
        </aside>

        <div className="min-w-0">
          <div className="mb-4 grid grid-cols-[minmax(0,1fr)_auto] gap-2.5 sm:grid-cols-[minmax(0,1fr)_13rem]">
            <div className="relative col-span-2 sm:col-span-1">
              <SearchIcon className="pointer-events-none absolute top-1/2 left-4 size-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                type="search"
                placeholder={t("Tìm theo tên, thương hiệu hoặc hoạt chất, gõ không dấu cũng được", "Search by name, brand or active")}
                className="h-11 rounded-full border-foreground/10 bg-card pl-10 shadow-[0_1px_2px_rgba(20,35,27,0.03)]"
                value={filters.q}
                onChange={(e) => update({ q: e.target.value })}
                aria-label={t("Tìm sản phẩm", "Search products")}
              />
            </div>
            <Sheet open={sheetOpen} onOpenChange={setSheetOpen}>
              <SheetTrigger asChild>
                <Button variant="outline" className="h-10 lg:hidden">
                  <SlidersHorizontalIcon />
                  {t("Bộ lọc", "Filters")}{count > 0 && <span className="num rounded-full bg-primary px-1.5 text-xs text-primary-foreground">{count}</span>}
                </Button>
              </SheetTrigger>
              <SheetContent side="left" className="w-[88vw] max-w-sm gap-0">
                <SheetHeader className="border-b">
                  <SheetTitle>{t("Bộ lọc", "Filters")}</SheetTitle>
                </SheetHeader>
                <div className="flex-1 overflow-y-auto px-4 py-4">
                  <FilterPanel filters={filters} facets={facets} onChange={update} idPrefix="sheet" />
                </div>
                <SheetFooter className="flex-row border-t">
                  <Button variant="outline" className="flex-1" onClick={clearAll} disabled={count === 0}>
                    {t("Xoá lọc", "Clear")}
                  </Button>
                  <Button className="flex-1" onClick={() => setSheetOpen(false)}>
                    {t(`Xem ${total} sản phẩm`, `Show ${total} products`)}
                  </Button>
                </SheetFooter>
              </SheetContent>
            </Sheet>
            <NativeSelect
              className="w-full [&_select]:h-10 [&_select]:bg-card"
              value={filters.sort}
              onChange={(e) => update({ sort: e.target.value as CatalogSort })}
              aria-label={t("Sắp xếp", "Sort")}
            >
              <NativeSelectOption value="name">{t("Theo thương hiệu", "By brand")}</NativeSelectOption>
              <NativeSelectOption value="price_asc">{t("Giá thấp đến cao", "Price: low to high")}</NativeSelectOption>
              <NativeSelectOption value="price_desc">{t("Giá cao đến thấp", "Price: high to low")}</NativeSelectOption>
            </NativeSelect>
          </div>

          <div className="mb-4 flex min-h-8 flex-wrap items-center gap-2">
            <p className="num mr-1 text-sm text-muted-foreground" data-testid="result-count">
              {loading && items.length === 0
                ? t("Đang tìm...", "Searching...")
                : mine.length > 0
                  ? t(`${mine.length} của bạn, ${total} trong kho`, `${mine.length} yours, ${total} in the catalog`)
                  : t(`${total} sản phẩm`, `${total} products`)}
            </p>
            {chips.map((c) => (
              <button
                key={c.key}
                type="button"
                onClick={() => update(c.remove)}
                aria-label={t(`Bỏ lọc ${c.text}`, `Remove filter ${c.text}`)}
                data-testid="filter-chip"
                className="inline-flex items-center gap-1 rounded-full bg-accent py-1 pr-2 pl-3 text-xs font-medium text-accent-foreground transition-colors hover:bg-accent/70 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
              >
                {c.text}
                <XIcon className="size-3.5" />
              </button>
            ))}
            {count > 1 && (
              <Button variant="link" size="sm" className="h-auto px-1" onClick={clearAll}>
                {t("Xoá tất cả", "Clear all")}
              </Button>
            )}
          </div>

          {error && (
            <p className="mb-4 flex items-center gap-2 rounded-lg bg-danger-soft px-3 py-2 text-sm">
              <TriangleAlertIcon className="size-4 text-danger" />
              {t("Không tải được danh sách sản phẩm.", "Could not load products.")}
            </p>
          )}

          {mine.length > 0 && (
            <section className="mb-6" aria-labelledby="own-products-heading" data-testid="own-products">
              <h2 id="own-products-heading" className="mb-2 text-sm font-semibold">
                {t("Sản phẩm của bạn", "Your products")}
                <span className="ml-1.5 font-normal text-muted-foreground">{t("Chỉ bạn thấy", "Only you can see these")}</span>
              </h2>
              <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                {mine.map((p) => (
                  <li key={p.id} data-testid="own-product-card">
                    <ProductCard
                      product={p}
                      onOpen={() => setSelected(p)}
                      actions={<OwnProductActions product={p} onEdit={ownEditor.edit} onDelete={ownEditor.askDelete} compact />}
                    />
                  </li>
                ))}
              </ul>
              <h2 className="mt-6 text-sm font-semibold">{t("Trong kho", "Catalog")}</h2>
            </section>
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
              <p className="font-medium">
                {mine.length > 0 ? t("Không có sản phẩm nào trong kho khớp", "No catalog products match") : t("Không có sản phẩm khớp", "No matching products")}
              </p>
              <p className="max-w-sm text-sm text-muted-foreground">{t("Bỏ bớt một vài bộ lọc, hoặc tìm bằng tên thương hiệu không dấu.", "Remove a few filters or search by brand name.")}</p>
              <div className="mt-2 flex flex-wrap justify-center gap-2">
                {count > 0 && (
                  <Button variant="outline" size="sm" onClick={clearAll}>
                    {t("Xoá tất cả bộ lọc", "Clear all filters")}
                  </Button>
                )}
                <Button size="sm" onClick={() => setAdding(true)}>
                  <PackagePlusIcon />
                  {t("Thêm sản phẩm của bạn", "Add your own product")}
                </Button>
              </div>
            </div>
          ) : (
            <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3" aria-busy={loading}>
              {items.map((p, i) => (
                <m.li
                  key={p.id}
                  data-testid="product-card"
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  // A short cascade within each page of results.
                  transition={{ ...EASE, delay: Math.min(i % PAGE_SIZE, 11) * 0.025 }}
                >
                  <ProductCard product={p} onOpen={() => setSelected(p)} />
                </m.li>
              ))}
            </ul>
          )}

          {items.length < total && (
            <div className="mt-6 flex justify-center">
              <Button variant="outline" onClick={loadMore} disabled={loading}>
                {t(`Xem thêm ${Math.min(PAGE_SIZE, total - items.length)} sản phẩm`, `Show ${Math.min(PAGE_SIZE, total - items.length)} more`)}
              </Button>
            </div>
          )}
        </div>
      </div>

      <ProductInciDialog product={selected} onClose={() => setSelected(null)} />
      {ownEditor.dialogs}
      <AddProductDialog
        open={adding}
        onOpenChange={setAdding}
        savedAction={{ label: t("Mở trình tạo routine", "Open the routine builder"), onClick: () => router.push("/builder") }}
      />
    </div>
  );
}

export function ProductsClient(props: ProductsClientProps) {
  return (
    <Suspense fallback={<PageLoading />}>
      <Catalog {...props} />
    </Suspense>
  );
}
