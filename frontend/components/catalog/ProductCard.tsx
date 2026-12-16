"use client";

import { ExternalLinkIcon, ShoppingBagIcon } from "lucide-react";
import type { ReactNode } from "react";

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

export function ProductCard({
  product: p,
  onOpen,
  actions,
}: {
  product: Product;
  onOpen: () => void;
  /** Buttons shown next to the price, outside the card's own button (e.g. Edit / Delete). */
  actions?: ReactNode;
}) {
  const { label } = useMeta();
  const { t } = useI18n();
  const shopee = p.shopee_url?.startsWith("https://") ? p.shopee_url : null;
  const direct = shopee !== null && (shopee.includes("-i.") || shopee.includes("/product/"));
  // The Shopee link sits on top of the card, next to the price: a link inside the card's button
  // would be invalid HTML, and the rest of the card still opens the ingredient list.
  return (
    <div className="relative h-full">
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
      <p className={`num mt-auto pt-4 text-lg font-bold${actions ? " pr-28" : shopee ? " pr-32" : ""}`} data-testid="product-price">
        {formatVnd(p.price_vnd)}
      </p>
    </button>
    {actions ? (
      <div className="absolute right-4 bottom-4">{actions}</div>
    ) : shopee && (
      <a
        href={shopee}
        target="_blank"
        rel="noopener noreferrer"
        data-testid="product-shopee"
        title={direct ? t("Mở trang sản phẩm trên Shopee", "Open the product page on Shopee") : t("Tìm sản phẩm trên Shopee", "Search Shopee for this product")}
        className="absolute right-4 bottom-4 inline-flex h-8 items-center gap-1.5 rounded-full bg-[#ee4d2d] px-3 text-xs font-semibold text-white shadow-sm transition-colors outline-none hover:bg-[#d73f21] focus-visible:ring-3 focus-visible:ring-[#ee4d2d]/40"
      >
        <ShoppingBagIcon className="size-3.5" aria-hidden="true" />
        {direct ? t("Mua Shopee", "Buy on Shopee") : t("Tìm Shopee", "Find on Shopee")}
        <ExternalLinkIcon className="size-3 opacity-80" aria-hidden="true" />
        <span className="sr-only">{t(`: ${p.name} (mở tab mới)`, `: ${p.name} (opens in a new tab)`)}</span>
      </a>
    )}
    </div>
  );
}
