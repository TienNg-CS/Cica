"use client";

// Account page section: the person's own products, with add, edit and delete.

import { Loader2Icon, PackagePlusIcon, PencilIcon, Trash2Icon, TriangleAlertIcon } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { AddProductDialog } from "@/components/AddProductDialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { errorMessage, formatVnd } from "@/lib/api";
import { useMeta } from "@/lib/meta";
import { useMyProducts } from "@/lib/myProducts";
import type { Product } from "@/lib/types";
import { useI18n } from "@/lib/i18n";

export function MyProductsPanel() {
  const { t } = useI18n();
  const { label } = useMeta();
  const { items, loaded, failed, reload, remove } = useMyProducts();
  // Kept after the edit dialog closes so its title does not flip to "Add" while it fades out.
  const [editing, setEditing] = useState<Product | null>(null);
  const [editOpen, setEditOpen] = useState(false);
  const [adding, setAdding] = useState(false);
  const [deleting, setDeleting] = useState<Product | null>(null);
  const [busy, setBusy] = useState(false);

  const confirmDelete = async () => {
    if (!deleting) return;
    setBusy(true);
    try {
      await remove(deleting.id);
      toast.success(t("Đã xoá sản phẩm", "Product deleted"));
      setDeleting(null);
    } catch (e) {
      toast.error(errorMessage(e, t("Chưa xoá được sản phẩm.", "Could not delete the product.")));
    } finally {
      setBusy(false);
    }
  };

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
                <div className="flex gap-1">
                  <Button size="sm" variant="outline" onClick={() => {
                      setEditing(p);
                      setEditOpen(true);
                    }} aria-label={t(`Sửa ${p.name}`, `Edit ${p.name}`)}>
                    <PencilIcon />
                    {t("Sửa", "Edit")}
                  </Button>
                  <Button size="sm" variant="ghost" className="text-danger hover:text-danger" onClick={() => setDeleting(p)} aria-label={t(`Xoá ${p.name}`, `Delete ${p.name}`)}>
                    <Trash2Icon />
                    {t("Xoá", "Delete")}
                  </Button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </CardContent>

      <AddProductDialog open={adding} onOpenChange={setAdding} />
      <AddProductDialog open={editOpen} onOpenChange={setEditOpen} product={editing} />

      <Dialog open={deleting !== null} onOpenChange={(open) => !open && !busy && setDeleting(null)}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>{t("Xoá sản phẩm này?", "Delete this product?")}</DialogTitle>
            <DialogDescription>
              {deleting && <span className="font-medium text-foreground">{deleting.name}. </span>}
              {t("Sản phẩm cũng bị gỡ khỏi routine của bạn.", "It is also removed from your routine.")}
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDeleting(null)} disabled={busy}>
              {t("Huỷ", "Cancel")}
            </Button>
            <Button variant="destructive" onClick={confirmDelete} disabled={busy} data-testid="confirm-delete-product">
              {busy && <Loader2Icon className="animate-spin" />}
              {t("Xoá", "Delete")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Card>
  );
}
