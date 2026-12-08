"use client";

import Link from "next/link";

import { ProductBadges } from "@/components/catalog/ProductCard";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { formatVnd } from "@/lib/api";
import { useMeta } from "@/lib/meta";
import type { Product } from "@/lib/types";

export function ProductDialog({ product, onClose }: { product: Product | null; onClose: () => void }) {
  const { label } = useMeta();
  return (
    <Dialog open={product !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-xl">
        {product && (
          <>
            <DialogHeader>
              <p className="text-sm text-muted-foreground">{product.brand}</p>
              <DialogTitle className="text-xl">{product.name}</DialogTitle>
              <DialogDescription>
                {label("categories", product.category)}
                {product.texture ? `, ${label("textures", product.texture).toLowerCase()}` : ""}
              </DialogDescription>
            </DialogHeader>

            <dl className="grid grid-cols-2 gap-4 rounded-lg bg-muted/60 p-4 text-sm">
              <div>
                <dt className="text-xs text-muted-foreground">Giá tham khảo</dt>
                <dd className="num mt-0.5 font-semibold">
                  {formatVnd(product.price_vnd)}
                  {product.size ? ` / ${product.size}` : ""}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-muted-foreground">Loại da khuyên dùng</dt>
                <dd className="mt-0.5 font-semibold">
                  {product.skin_types.length ? product.skin_types.map((s) => label("skin_types", s)).join(", ") : "Mọi loại da"}
                </dd>
              </div>
            </dl>

            {(product.active_classes.length > 0 || product.flags.length > 0) && (
              <div className="grid gap-2">
                <h3 className="text-sm font-semibold">Hoạt chất và lưu ý</h3>
                <div className="flex flex-wrap gap-1.5">
                  <ProductBadges product={product} />
                </div>
              </div>
            )}

            <div className="grid gap-2">
              <h3 className="text-sm font-semibold">Thành phần (INCI)</h3>
              <ol className="num grid gap-1 border-t-2 border-foreground pt-2 text-xs leading-relaxed">
                {product.ingredients.map((ing, i) => (
                  <li key={`${ing}-${i}`} className="flex gap-3 border-b border-foreground/10 pb-1 last:border-0">
                    <span className="w-5 text-right text-muted-foreground">{i + 1}</span>
                    <span>{ing}</span>
                  </li>
                ))}
              </ol>
              <p className="text-xs text-muted-foreground">Thành phần xếp theo thứ tự trên bao bì, nhiều nhất trước.</p>
            </div>

            {!product.verified && (
              <p className="rounded-lg bg-warning-soft px-3 py-2 text-xs">Dữ liệu mẫu, chưa đối chiếu với bao bì chính hãng.</p>
            )}

            <DialogFooter>
              <Button variant="outline" onClick={onClose}>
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
  );
}
