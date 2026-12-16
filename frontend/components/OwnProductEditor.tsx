"use client";

// Edit and delete for the person's own products, shared by the account page and the products page
// so both behave the same: the edit dialog, and a confirmation before deleting.

import { Loader2Icon, PencilIcon, Trash2Icon } from "lucide-react";
import { useState, type ReactNode } from "react";
import { toast } from "sonner";

import { AddProductDialog } from "@/components/AddProductDialog";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { errorMessage } from "@/lib/api";
import { useMyProducts } from "@/lib/myProducts";
import type { Product } from "@/lib/types";
import { useI18n } from "@/lib/i18n";

export function useOwnProductEditor(): {
  edit: (product: Product) => void;
  askDelete: (product: Product) => void;
  dialogs: ReactNode;
} {
  const { t } = useI18n();
  const { remove } = useMyProducts();
  // Kept after the edit dialog closes so its title does not flip to "Add" while it fades out.
  const [editing, setEditing] = useState<Product | null>(null);
  const [editOpen, setEditOpen] = useState(false);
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

  const dialogs = (
    <>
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
    </>
  );

  return {
    edit: (product) => {
      setEditing(product);
      setEditOpen(true);
    },
    askDelete: setDeleting,
    dialogs,
  };
}

/** The Edit and Delete buttons for one of the person's own products. */
export function OwnProductActions({
  product,
  onEdit,
  onDelete,
  className,
  compact = false,
}: {
  product: Product;
  onEdit: (product: Product) => void;
  onDelete: (product: Product) => void;
  className?: string;
  /** Delete as an icon only, for the narrow product cards. */
  compact?: boolean;
}) {
  const { t } = useI18n();
  return (
    <div className={className ?? "flex gap-1"}>
      <Button size="sm" variant="outline" onClick={() => onEdit(product)} aria-label={t(`Sửa ${product.name}`, `Edit ${product.name}`)}>
        <PencilIcon />
        {t("Sửa", "Edit")}
      </Button>
      <Button
        size={compact ? "icon-sm" : "sm"}
        variant="ghost"
        className="text-danger hover:text-danger"
        onClick={() => onDelete(product)}
        aria-label={t(`Xoá ${product.name}`, `Delete ${product.name}`)}
        title={compact ? t("Xoá", "Delete") : undefined}
      >
        <Trash2Icon />
        {!compact && t("Xoá", "Delete")}
      </Button>
    </div>
  );
}
