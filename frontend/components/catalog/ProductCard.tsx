"use client";

import { Badge } from "@/components/ui/badge";
import { formatVnd } from "@/lib/api";
import { useMeta } from "@/lib/meta";
import { FLAG_LABELS } from "@/lib/score";
import type { Product } from "@/lib/types";
import { useI18n } from "@/lib/i18n";

export function ProductBadges({ product, max }: { product: Product; max?: number }) {
  const { label } = useMeta();
  const { pick } = useI18n();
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
          {FLAG_LABELS[f] ? pick(FLAG_LABELS[f]) : f}
        </Badge>
      ))}
    </>
  );
}

export function ProductCard({ product: p, onOpen }: { product: Product; onOpen: () => void }) {
  const { label } = useMeta();
  const { t } = useI18n();
  return (
    <button
      type="button"
      onClick={onOpen}
      aria-haspopup="dialog"
      aria-label={t(`Xem thành phần ${p.name}`, `View ingredients of ${p.name}`)}
      className="group flex h-full w-full flex-col rounded-xl border bg-card p-4 text-left transition-colors outline-none hover:border-foreground/30 focus-visible:ring-3 focus-visible:ring-ring/50"
    >
      <div className="flex items-start justify-between gap-3 text-xs text-muted-foreground">
        <span className="flex flex-wrap items-center gap-1.5">
          <span>{label("categories", p.category)}</span>
          {p.texture && (
            <span className="rounded-sm bg-muted px-1.5 py-px font-medium text-foreground/80">
              {label("textures", p.texture)}
            </span>
          )}
          {p.custom && (
            <span className="rounded-sm bg-primary/10 px-1 py-px text-xs font-semibold text-primary" data-testid="product-card-own">
              {t("Của bạn", "Yours")}
            </span>
          )}
        </span>
        <span className="num">{p.size}</span>
      </div>
      {p.image_url && (
        <div className="mt-3 flex h-40 w-full items-center justify-center overflow-hidden rounded-lg border border-border/60 bg-white p-2">
          <img
            src={p.image_url}
            alt={p.name}
            loading="lazy"
            decoding="async"
            className="h-full w-full object-contain transition-transform duration-200 group-hover:scale-[1.03]"
          />
        </div>
      )}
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
    </button>
  );
}
