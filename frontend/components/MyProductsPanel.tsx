"use client";

// Account page section: the person's own products, with add, edit and delete.

import { Loader2Icon, PackagePlusIcon, TriangleAlertIcon } from "lucide-react";
import { useState } from "react";

import { AddProductDialog } from "@/components/AddProductDialog";
import { OwnProductActions, useOwnProductEditor } from "@/components/OwnProductEditor";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { formatVnd } from "@/lib/api";
import { useMeta } from "@/lib/meta";
import { useMyProducts } from "@/lib/myProducts";
import { useI18n } from "@/lib/i18n";

export function MyProductsPanel() {
  const { t } = useI18n();
  const { label } = useMeta();
  const { items, loaded, failed, reload } = useMyProducts();
  const editor = useOwnProductEditor();
  const [adding, setAdding] = useState(false);

  return (
    <Card className="[--card-spacing:--spacing(6)]">
      <CardHeader>
        <CardTitle>{t("Sản phẩm của tôi", "My products")}</CardTitle>
        <CardDescription>
          {t(
            "Sản phẩm bạn tự thêm chỉ mình bạn thấy. Bạn dùng được chúng trong routine và chúng được chấm điểm như sản phẩm trong kho.",
            "Only you can see products you add. You can use them in your routine and they are scored like catalog products.",
          )}
        </CardDescription>
        {items.length > 0 && (
          <CardAction>
            <Button size="sm" onClick={() => setAdding(true)}>
              <PackagePlusIcon />
              {t("Thêm", "Add")}
            </Button>
          </CardAction>
        )}
      </CardHeader>
      <CardContent>
        {!loaded ? (
          <p className="flex items-center gap-2 text-sm text-muted-foreground">
            <Loader2Icon className="size-4 animate-spin" />
            {t("Đang tải...", "Loading...")}
          </p>
        ) : failed ? (
          <div className="flex flex-wrap items-center gap-3 rounded-lg bg-danger-soft px-3 py-2 text-sm">
            <TriangleAlertIcon className="size-4 text-danger" />
            <span className="flex-1">{t("Không tải được sản phẩm của bạn.", "Could not load your products.")}</span>
            <Button size="sm" variant="outline" className="bg-card" onClick={() => void reload()}>
              {t("Thử lại", "Try again")}
            </Button>
          </div>
        ) : items.length === 0 ? (
          <div className="grid justify-items-center gap-2 rounded-xl border border-dashed p-8 text-center" data-testid="my-products-empty">
            <PackagePlusIcon className="size-6 text-muted-foreground" />
            <p className="font-medium">{t("Bạn chưa thêm sản phẩm nào", "You have not added any products")}</p>
            <p className="max-w-sm text-sm text-muted-foreground">
              {t(
                "Không thấy sản phẩm bạn đang dùng trong kho? Chụp 2 mặt nhãn để điền sẵn, hoặc nhập tay.",
                "Can't find a product you use in the catalog? Take photos of both sides of the label to fill it in, or type it in.",
              )}
            </p>
            <Button size="sm" className="mt-2" onClick={() => setAdding(true)}>
              <PackagePlusIcon />
              {t("Thêm sản phẩm của bạn", "Add your own product")}
            </Button>
          </div>
        ) : (
          <ul className="divide-y rounded-lg border" data-testid="my-products-list">
            {items.map((p) => (
              <li key={p.id} className="flex flex-wrap items-center gap-3 px-4 py-3" data-testid="my-product">
                <div className="min-w-0 flex-1">
                  <p className="text-xs text-muted-foreground">{p.brand}</p>
                  <p className="truncate text-sm font-medium">{p.name}</p>
                  <div className="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
                    <Badge variant="outline" className="font-normal">
                      {label("categories", p.category)}
                    </Badge>
                    <span className="num">{t(`${p.ingredients.length} thành phần`, `${p.ingredients.length} ingredients`)}</span>
                    {p.price_vnd != null && <span className="num">· {formatVnd(p.price_vnd)}</span>}
                  </div>
                </div>
                <OwnProductActions product={p} onEdit={editor.edit} onDelete={editor.askDelete} />
              </li>
            ))}
          </ul>
        )}
      </CardContent>

      <AddProductDialog open={adding} onOpenChange={setAdding} />
      {editor.dialogs}
    </Card>
  );
}
