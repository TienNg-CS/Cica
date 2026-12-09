"use client";

import Link from "next/link";

import { Badge } from "@/components/ui/badge";
import { formatVnd } from "@/lib/api";
import { useMeta } from "@/lib/meta";
import { FLAG_LABELS } from "@/lib/score";
import type { Product } from "@/lib/types";

export function ProductBadges({ product, max }: { product: Product; max?: number }) {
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

/** Detail page with every INCI ingredient explained; opened in a new tab. */
export const productHref = (id: string) => `/products/${encodeURIComponent(id)}`;

export function ProductCard({ product: p }: { product: Product }) {
  const { label } = useMeta();
  return (
    <Link
      href={productHref(p.id)}
      target="_blank"
      rel="noopener"
      aria-label={`Xem thành phần ${p.name} (mở tab mới)`}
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
        <ProductBadges product={p} max={3} />
      </div>
      <p className="num mt-auto pt-4 text-lg font-bold" data-testid="product-price">
        {formatVnd(p.price_vnd)}
      </p>
    </Link>
  );
}
