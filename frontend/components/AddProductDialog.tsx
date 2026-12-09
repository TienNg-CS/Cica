"use client";

import { CameraIcon, ImagePlusIcon, LoaderCircleIcon, SparklesIcon, XIcon } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { joinIngredients, splitIngredients } from "@/lib/ingredientsText";
import { PhotoError, preparePhoto } from "@/lib/labelPhoto";
import { photoReadError } from "@/lib/readError";
import { useMeta } from "@/lib/meta";
import { useMyProducts } from "@/lib/myProducts";
import { FLAG_LABELS } from "@/lib/score";
import type { ActiveSpec, Category, Detected, LabelReadResult, Product, Session, SkinType, UserProductInput } from "@/lib/types";
import { cn } from "@/lib/utils";

const PREVIEW_DEBOUNCE_MS = 400;

interface Props {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** Given: edit this product (no photo step). Not given: add a new one. */
  product?: Product | null;
  onSaved?: (product: Product) => void;
  /** Given (from the routine builder): the footer offers "Save & add to morning/evening". */
  onAddToRoutine?: (product: Product, session: Session) => void;
  /** A button shown in the "saved" toast, e.g. a link to the routine builder. */
  savedAction?: { label: string; onClick: () => void };
}

interface Form {
  name: string;
  brand: string;
  category: Category | "";
  texture: string;
  size: string;
  price: string;
  skinTypes: SkinType[];
  ingredients: string;
  actives: ActiveSpec[];
}

interface Photo {
  blob: Blob;
  url: string;
}

const EMPTY_FORM: Form = { name: "", brand: "", category: "", texture: "", size: "", price: "", skinTypes: [], ingredients: "", actives: [] };

function formFrom(product: Product): Form {
  return {
    name: product.name,
    brand: product.brand,
    category: product.category,
    texture: product.texture ?? "",
    size: product.size ?? "",
    price: product.price_vnd == null ? "" : String(product.price_vnd),
    skinTypes: product.skin_types,
    ingredients: joinIngredients(product.ingredients),
    actives: product.actives ?? [],
  };
}

export function AddProductDialog({ open, onOpenChange, product, onSaved, onAddToRoutine, savedAction }: Props) {
  const { t, pick } = useI18n();
  const { token } = useAuth();
  const { meta, label } = useMeta();
  const { upsert } = useMyProducts();
  const id = useId();
  const editing = Boolean(product);
  const canRead = !editing && Boolean(meta?.label_reader_enabled);

  const [step, setStep] = useState<"photos" | "form">("form");
  const [form, setForm] = useState<Form>(EMPTY_FORM);
  const [front, setFront] = useState<Photo | null>(null);
  const [back, setBack] = useState<Photo | null>(null);
  const [photoError, setPhotoError] = useState<string | null>(null);
  const [reading, setReading] = useState(false);
  const [notices, setNotices] = useState<string[]>([]);
  const [readError, setReadError] = useState<string | null>(null);
  const [detected, setDetected] = useState<Detected | null>(null);
  const [tried, setTried] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const nameRef = useRef<HTMLInputElement>(null);

  // Start fresh each time the dialog opens; drop the photos when it closes.
  useEffect(() => {
    if (!open) {
      setFront(null);
      setBack(null);
      return;
    }
    setForm(product ? formFrom(product) : EMPTY_FORM);
    setStep(product || !meta?.label_reader_enabled ? "form" : "photos");
    setFront(null);
    setBack(null);
    setPhotoError(null);
    setNotices([]);
    setReadError(null);
    setDetected(null);
    setTried(false);
    setSaveError(null);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, product]);

  // Free the photo previews when they are replaced or the dialog closes.
  useEffect(() => () => {
    if (front) URL.revokeObjectURL(front.url);
  }, [front]);
  useEffect(() => () => {
    if (back) URL.revokeObjectURL(back.url);
  }, [back]);

  // Live preview of actives and flags while the ingredient list is edited.
  const ingredientList = splitIngredients(form.ingredients);
  const previewKey = JSON.stringify([ingredientList, form.actives]);
  useEffect(() => {
    if (!open || !token || step !== "form") return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      api
        .previewMyProduct(token, { ingredients: ingredientList, actives: form.actives }, controller.signal)
        .then(setDetected)
        .catch(() => {}); // the preview is a hint; saving still works without it
    }, PREVIEW_DEBOUNCE_MS);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, token, step, previewKey]);

  const set = <K extends keyof Form>(key: K, value: Form[K]) => setForm((f) => ({ ...f, [key]: value }));

  const pickPhoto = async (side: "front" | "back", file: File | undefined) => {
    if (!file) return;
    setPhotoError(null);
    try {
      const blob = await preparePhoto(file);
      const photo = { blob, url: URL.createObjectURL(blob) };
      (side === "front" ? setFront : setBack)(photo);
    } catch (e) {
      setPhotoError(e instanceof PhotoError ? e.message : t("Không đọc được ảnh này.", "Could not read this image."));
    }
  };

  const applyRead = (result: LabelReadResult) => {
    const d = result.draft;
    setForm((f) => ({
      ...f,
      name: d.name ?? f.name,
      brand: d.brand ?? f.brand,
      category: d.category ?? f.category,
      texture: d.texture ?? f.texture,
      size: d.size ?? f.size,
      skinTypes: d.skin_types.length ? d.skin_types : f.skinTypes,
      ingredients: d.ingredients.length ? joinIngredients(d.ingredients) : f.ingredients,
      actives: d.actives.length ? d.actives : f.actives,
    }));
    const messages: string[] = [];
    if (!d.is_skincare_product) messages.push(t("Ảnh có vẻ không phải sản phẩm skincare.", "The photos do not look like a skincare product."));
    if (!d.english_label) {
      messages.push(
        t(
          "Hiện chỉ đọc được nhãn tiếng Anh. Bạn chụp phần nhãn phụ tiếng Anh (nếu có) hoặc nhập tay nhé.",
          "Only English labels can be read for now. Photograph the English sticker if there is one, or enter the product by hand.",
        ),
      );
    }
    setNotices([...messages, ...d.warnings]);
    setDetected({ active_classes: result.active_classes, flags: result.flags });
  };

  const read = async () => {
    if (!token || !front || !back) return;
    setReading(true);
    setReadError(null);
    try {
      applyRead(await api.readLabel(token, front.blob, back.blob));
    } catch (e) {
      setReadError(photoReadError(e, t("Không đọc được ảnh, bạn nhập tay nhé.", "Could not read the photos. Please enter the product by hand.")));
    } finally {
      setReading(false);
      setStep("form");
    }
  };

  const typeByHand = () => {
    setStep("form");
    setTimeout(() => nameRef.current?.focus(), 0);
  };

  const missing = {
    name: !form.name.trim(),
    brand: !form.brand.trim(),
    category: !form.category,
    ingredients: ingredientList.length === 0,
  };

  const save = async (session?: Session) => {
    setTried(true);
    setSaveError(null);
    if (!token || Object.values(missing).some(Boolean)) return;
    const price = form.price.replace(/[^\d]/g, "");
    const input: UserProductInput = {
      name: form.name.trim(),
      brand: form.brand.trim(),
      category: form.category as Category,
      texture: form.texture || null,
      price_vnd: price ? Number(price) : null,
      size: form.size.trim() || null,
      skin_types: form.skinTypes,
      ingredients: ingredientList,
      actives: form.actives,
    };
    setSaving(true);
    try {
      const saved = product ? await api.updateMyProduct(token, product.id, input) : await api.createMyProduct(token, input);
      upsert(saved);
      onSaved?.(saved);
      if (session) onAddToRoutine?.(saved, session);
      toast.success(t("Đã lưu sản phẩm", "Product saved"), savedAction ? { action: savedAction } : undefined);
      onOpenChange(false);
    } catch (e) {
      setSaveError(errorMessage(e, t("Chưa lưu được, hãy kiểm tra lại các ô.", "Not saved yet; please check the fields.")));
    } finally {
      setSaving(false);
    }
  };

  const invalid = (key: keyof typeof missing) => tried && missing[key];

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[92dvh] gap-4 overflow-y-auto sm:max-w-2xl" data-testid="add-product-dialog">
        <DialogHeader>
          <DialogTitle>{editing ? t("Sửa sản phẩm", "Edit product") : t("Thêm sản phẩm của bạn", "Add your own product")}</DialogTitle>
          <DialogDescription>
            {editing
              ? t("Sản phẩm này chỉ bạn thấy.", "Only you can see this product.")
              : t(
                  "Sản phẩm chỉ bạn thấy, và được chấm điểm như sản phẩm trong kho.",
                  "Only you can see it, and it is scored like any product in the catalog.",
                )}
          </DialogDescription>
        </DialogHeader>

        {canRead && step === "photos" && (
          <section className="grid gap-3" aria-label={t("Chụp nhãn sản phẩm", "Photograph the label")}>
            <div className="grid grid-cols-2 gap-3">
              <PhotoSlot
                id={`${id}-front`}
                title={t("Mặt trước", "Front")}
                photo={front}
                disabled={reading}
                onPick={(file) => pickPhoto("front", file)}
                chooseText={t("Chọn hoặc chụp ảnh", "Choose or take a photo")}
              />
              <PhotoSlot
                id={`${id}-back`}
                title={t("Mặt sau (bảng thành phần)", "Back (ingredient list)")}
                photo={back}
                disabled={reading}
                onPick={(file) => pickPhoto("back", file)}
                chooseText={t("Chọn hoặc chụp ảnh", "Choose or take a photo")}
              />
            </div>
            {photoError && <p className="text-sm text-destructive">{photoError}</p>}
            <p className="text-xs text-muted-foreground">
              {t(
                "Ảnh được gửi cho dịch vụ AI để đọc nhãn và không được lưu lại. Hiện chỉ đọc được nhãn tiếng Anh.",
                "Photos are sent to an AI service to read the label and are not stored. Only English labels can be read for now.",
              )}
            </p>
            <div className="flex flex-wrap items-center gap-3">
              <Button onClick={read} disabled={!front || !back || reading}>
                {reading ? <LoaderCircleIcon className="animate-spin" /> : <SparklesIcon />}
                {reading ? t("Đang đọc nhãn...", "Reading the label...") : t("Đọc bằng AI", "Read with AI")}
              </Button>
              <Button variant="link" className="px-0" onClick={typeByHand} disabled={reading}>
                {t("Tự nhập", "Enter by hand")}
              </Button>
            </div>
          </section>
        )}

        {step === "form" && (
          <div className="grid gap-4">
            {canRead && (
              <Button variant="link" size="sm" className="w-fit px-0" onClick={() => setStep("photos")}>
                <CameraIcon />
                {front || back ? t("Đọc lại từ ảnh", "Read from photos again") : t("Điền bằng ảnh chụp nhãn", "Fill in from label photos")}
              </Button>
            )}
            {readError && <p className="rounded-lg bg-warning-soft px-3 py-2 text-sm">{readError}</p>}
            {notices.length > 0 && (
              <ul className="grid gap-1 rounded-lg bg-warning-soft px-3 py-2 text-sm" aria-label={t("Lưu ý khi đọc nhãn", "Notes from reading the label")}>
                {notices.map((n, i) => (
                  <li key={i}>{n}</li>
                ))}
              </ul>
            )}

            <div className="grid gap-3 sm:grid-cols-2">
              <Field id={`${id}-name`} label={t("Tên sản phẩm", "Product name")} required invalid={invalid("name")}>
                <Input
                  ref={nameRef}
                  id={`${id}-name`}
                  value={form.name}
                  maxLength={120}
                  aria-invalid={invalid("name") || undefined}
                  onChange={(e) => set("name", e.target.value)}
                />
              </Field>
              <Field id={`${id}-brand`} label={t("Hãng", "Brand")} required invalid={invalid("brand")}>
                <Input
                  id={`${id}-brand`}
                  value={form.brand}
                  maxLength={120}
                  aria-invalid={invalid("brand") || undefined}
                  onChange={(e) => set("brand", e.target.value)}
                />
              </Field>
              <Field id={`${id}-category`} label={t("Loại", "Type")} required invalid={invalid("category")}>
                <NativeSelect
                  id={`${id}-category`}
                  className="w-full"
                  value={form.category}
                  aria-invalid={invalid("category") || undefined}
                  onChange={(e) => set("category", e.target.value as Category | "")}
                >
                  <NativeSelectOption value="">{t("Chọn loại", "Choose a type")}</NativeSelectOption>
                  {meta?.categories.map((o) => (
                    <NativeSelectOption key={o.value} value={o.value}>
                      {o.label}
                    </NativeSelectOption>
                  ))}
                </NativeSelect>
              </Field>
              <Field id={`${id}-texture`} label={t("Kết cấu", "Texture")}>
                <NativeSelect id={`${id}-texture`} className="w-full" value={form.texture} onChange={(e) => set("texture", e.target.value)}>
                  <NativeSelectOption value="">{t("Không rõ", "Not sure")}</NativeSelectOption>
                  {meta?.textures.map((o) => (
                    <NativeSelectOption key={o.value} value={o.value}>
                      {o.label}
                    </NativeSelectOption>
                  ))}
                </NativeSelect>
              </Field>
              <Field id={`${id}-size`} label={t("Dung tích", "Size")}>
                <Input id={`${id}-size`} value={form.size} maxLength={40} placeholder="50ml" onChange={(e) => set("size", e.target.value)} />
              </Field>
              <Field id={`${id}-price`} label={t("Giá (VNĐ)", "Price (VND)")}>
                <Input
                  id={`${id}-price`}
                  inputMode="numeric"
                  value={form.price}
                  placeholder="350000"
                  onChange={(e) => set("price", e.target.value.replace(/[^\d]/g, "").slice(0, 9))}
                />
              </Field>
            </div>

            <fieldset className="grid gap-2">
              <legend className="mb-1 text-sm font-medium">
                {t("Loại da phù hợp", "Suitable skin types")}{" "}
                <span className="font-normal text-muted-foreground">{t("(để trống nếu dùng cho mọi loại da)", "(leave empty if it suits every skin type)")}</span>
              </legend>
              <div className="flex flex-wrap gap-x-4 gap-y-2">
                {meta?.skin_types.map((o) => (
                  <Label key={o.value} htmlFor={`${id}-skin-${o.value}`} className="font-normal">
                    <Checkbox
                      id={`${id}-skin-${o.value}`}
                      checked={form.skinTypes.includes(o.value as SkinType)}
                      onCheckedChange={(checked) =>
                        set(
                          "skinTypes",
                          checked ? [...form.skinTypes, o.value as SkinType] : form.skinTypes.filter((s) => s !== o.value),
                        )
                      }
                    />
                    {o.label}
                  </Label>
                ))}
              </div>
            </fieldset>

            <Field
              id={`${id}-ingredients`}
              label={t("Thành phần (INCI)", "Ingredients (INCI)")}
              required
              invalid={invalid("ingredients")}
              hint={t(
                "Mỗi dòng một chất, hoặc dán cả bảng thành phần cách nhau bằng dấu phẩy.",
                "One per line, or paste the whole list separated by commas.",
              )}
            >
              <Textarea
                id={`${id}-ingredients`}
                rows={6}
                // Fixed height: tidying the list on blur must not move the Save buttons under the pointer.
                className="field-sizing-fixed h-36 resize-y"
                value={form.ingredients}
                placeholder={"Aqua\nGlycerin\nNiacinamide"}
                aria-invalid={invalid("ingredients") || undefined}
                onChange={(e) => set("ingredients", e.target.value)}
                onBlur={() => ingredientList.length && set("ingredients", joinIngredients(ingredientList))}
              />
            </Field>

            {form.actives.length > 0 && (
              <fieldset className="grid gap-2">
                <legend className="mb-1 text-sm font-medium">{t("Nồng độ hoạt chất", "Active concentrations")}</legend>
                {form.actives.map((a, i) => {
                  const seen = !detected || detected.active_classes.includes(a.name);
                  return (
                    <div key={a.name} className="flex flex-wrap items-center gap-2 text-sm">
                      <span className="min-w-32 font-medium">{label("actives", a.name)}</span>
                      <Input
                        type="number"
                        min={0}
                        max={100}
                        step={0.1}
                        className="w-24"
                        aria-label={t(`Nồng độ ${label("actives", a.name)} (%)`, `${label("actives", a.name)} concentration (%)`)}
                        value={a.percent ?? ""}
                        onChange={(e) => {
                          const v = e.target.value === "" ? null : Math.min(100, Math.max(0, Number(e.target.value)));
                          set("actives", form.actives.map((x, j) => (j === i ? { ...x, percent: v } : x)));
                        }}
                      />
                      <span className="text-muted-foreground">%</span>
                      <Button
                        variant="ghost"
                        size="icon-xs"
                        aria-label={t(`Bỏ ${label("actives", a.name)}`, `Remove ${label("actives", a.name)}`)}
                        onClick={() => set("actives", form.actives.filter((_, j) => j !== i))}
                      >
                        <XIcon />
                      </Button>
                      {!seen && (
                        <span className="text-xs text-muted-foreground">
                          {t("không thấy trong thành phần, sẽ bị bỏ khi lưu", "not found in the ingredients; dropped when saved")}
                        </span>
                      )}
                    </div>
                  );
                })}
              </fieldset>
            )}

            {detected && (detected.active_classes.length > 0 || detected.flags.length > 0) && (
              <div className="grid gap-1.5" aria-live="polite">
                <p className="text-sm font-medium">{t("Hệ thống nhận ra", "Detected")}</p>
                <div className="flex flex-wrap gap-1.5">
                  {detected.active_classes.map((c) => (
                    <Badge key={c} variant="secondary">
                      {label("actives", c)}
                    </Badge>
                  ))}
                  {detected.flags.map((f) => (
                    <Badge key={f} variant="destructive">
                      {FLAG_LABELS[f] ? pick(FLAG_LABELS[f]) : f}
                    </Badge>
                  ))}
                </div>
              </div>
            )}

            {saveError && <p className="text-sm text-destructive">{saveError}</p>}
          </div>
        )}

        {step === "form" && (
          <DialogFooter className="gap-2">
            {onAddToRoutine && !editing ? (
              <>
                <Button variant="outline" onClick={() => save("am")} disabled={saving}>
                  {t("Lưu & thêm buổi sáng", "Save & add to morning")}
                </Button>
                <Button onClick={() => save("pm")} disabled={saving}>
                  {t("Lưu & thêm buổi tối", "Save & add to evening")}
                </Button>
              </>
            ) : (
              <Button onClick={() => save()} disabled={saving}>
                {saving && <LoaderCircleIcon className="animate-spin" />}
                {t("Lưu", "Save")}
              </Button>
            )}
          </DialogFooter>
        )}
      </DialogContent>
    </Dialog>
  );
}

function Field({
  id,
  label,
  required,
  invalid,
  hint,
  children,
}: {
  id: string;
  label: string;
  required?: boolean;
  invalid?: boolean;
  hint?: string;
  children: React.ReactNode;
}) {
  const { t } = useI18n();
  return (
    <div className="grid gap-1.5">
      <Label htmlFor={id}>
        {label}
        {required && <span className="text-destructive">*</span>}
      </Label>
      {children}
      {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
      {invalid && <p className="text-xs text-destructive">{t("Cần điền ô này", "This field is required")}</p>}
    </div>
  );
}

function PhotoSlot({
  id,
  title,
  photo,
  disabled,
  onPick,
  chooseText,
}: {
  id: string;
  title: string;
  photo: Photo | null;
  disabled: boolean;
  onPick: (file: File | undefined) => void;
  chooseText: string;
}) {
  return (
    <label
      htmlFor={id}
      className={cn(
        "relative grid aspect-[3/4] cursor-pointer place-items-center overflow-hidden rounded-lg border border-dashed bg-muted/40 text-center text-sm transition-colors hover:bg-muted",
        disabled && "pointer-events-none opacity-60",
      )}
    >
      {photo ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={photo.url} alt={title} className="absolute inset-0 size-full object-cover" />
      ) : (
        <span className="grid justify-items-center gap-1 px-2 text-muted-foreground">
          <ImagePlusIcon className="size-6" />
          <span className="font-medium text-foreground">{title}</span>
          <span className="text-xs">{chooseText}</span>
        </span>
      )}
      {photo && <span className="absolute inset-x-0 bottom-0 bg-background/80 px-2 py-1 text-xs font-medium">{title}</span>}
      <input
        id={id}
        type="file"
        accept="image/*"
        className="sr-only"
        disabled={disabled}
        onChange={(e) => {
          onPick(e.target.files?.[0]);
          e.target.value = "";
        }}
      />
    </label>
  );
}
