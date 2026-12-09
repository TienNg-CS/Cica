"use client";

import { ExternalLinkIcon, PlusIcon, SearchIcon } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { productHref } from "@/components/catalog/ProductCard";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select";
import { api, formatVnd } from "@/lib/api";
import { useMeta } from "@/lib/meta";
import { FLAG_LABELS } from "@/lib/score";
import type { Product, Routine, Session } from "@/lib/types";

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
        <CardTitle id="search-heading">Thêm sản phẩm</CardTitle>
      </CardHeader>
      <CardContent className="grid gap-2">
        <div className="relative">
          <SearchIcon className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input type="search" placeholder="Tên hoặc thương hiệu..." className="pl-8" value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Tìm sản phẩm" />
        </div>
        <NativeSelect className="w-full" value={category} onChange={(e) => onCategoryChange(e.target.value)} aria-label="Lọc theo loại sản phẩm">
          <NativeSelectOption value="">Tất cả loại</NativeSelectOption>
          {meta?.categories.map((o) => (
            <NativeSelectOption key={o.value} value={o.value}>
              {o.label}
            </NativeSelectOption>
          ))}
        </NativeSelect>
        {error && <p className="rounded-md bg-danger-soft px-2.5 py-1.5 text-xs">Không tải được danh sách sản phẩm.</p>}
        <p className="num text-xs text-muted-foreground">{loading && items.length === 0 ? "Đang tìm..." : `${total} sản phẩm`}</p>
      </CardContent>

      <ul className="grid max-h-[min(70vh,44rem)] gap-px overflow-y-auto border-y bg-border">
        {items.map((p) => (
          <li key={p.id} data-testid="product-item" className="grid gap-2 bg-card px-4 py-3">
            <div>
              <p className="text-xs text-muted-foreground">{p.brand}</p>
              <Link
                href={productHref(p.id)}
                target="_blank"
                rel="noopener"
                className="group/link text-sm leading-snug font-medium outline-none hover:text-primary hover:underline focus-visible:underline"
                aria-label={`${p.name}, xem thành phần (mở tab mới)`}
              >
                {p.name}
                <ExternalLinkIcon className="ml-1 inline size-3 align-[-1px] text-muted-foreground group-hover/link:text-primary" aria-hidden="true" />
              </Link>
            </div>
            <div className="flex flex-wrap gap-1">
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
                  {FLAG_LABELS[f] ?? f}
                </Badge>
              ))}
            </div>
            <div className="flex items-center gap-1.5">
              <span className="num flex-1 text-sm font-semibold">{formatVnd(p.price_vnd)}</span>
              <Button size="xs" variant="outline" disabled={routine.am.includes(p.id)} onClick={() => onAdd(p, "am")} aria-label={`Thêm ${p.name} vào buổi sáng`}>
                <PlusIcon />
                Sáng
              </Button>
              <Button size="xs" variant="outline" disabled={routine.pm.includes(p.id)} onClick={() => onAdd(p, "pm")} aria-label={`Thêm ${p.name} vào buổi tối`}>
                <PlusIcon />
                Tối
              </Button>
            </div>
          </li>
        ))}
      </ul>
      {items.length < total && (
        <div className="px-4">
          <Button variant="ghost" className="w-full" onClick={loadMore} disabled={loading}>
            Xem thêm
          </Button>
        </div>
      )}
    </Card>
  );
}
