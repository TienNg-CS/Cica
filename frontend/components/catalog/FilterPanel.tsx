"use client";

import { SearchIcon } from "lucide-react";
import { useState, type ReactNode } from "react";

import { ToggleChips } from "@/components/Choices";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { FREE_FROM, PRICE_RANGES, toggle, type CatalogFilters } from "@/lib/catalog";
import { useMeta } from "@/lib/meta";
import type { Facets, FacetCount } from "@/lib/types";
import { cn } from "@/lib/utils";
import { useI18n } from "@/lib/i18n";

interface Props {
  filters: CatalogFilters;
  facets: Facets | null;
  onChange: (patch: Partial<CatalogFilters>) => void;
  idPrefix?: string;
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <fieldset className="grid min-w-0 gap-2.5 border-b pb-5 last:border-b-0">
      <legend className="mb-2.5 text-sm font-semibold">{title}</legend>
      {children}
    </fieldset>
  );
}

function CheckList({
  id,
  options,
  selected,
  onToggle,
  labelOf,
  limit,
}: {
  id: string;
  options: FacetCount[];
  selected: string[];
  onToggle: (value: string) => void;
  labelOf: (value: string) => string;
  limit?: number;
}) {
  const [all, setAll] = useState(false);
  const { t } = useI18n();
  // Keep selected options visible even when the list is collapsed.
  const shown = !limit || all ? options : options.filter((o, i) => i < limit || selected.includes(o.value));
  return (
    <div className="grid gap-2">
      {shown.map((o) => {
        const key = `${id}-${o.value}`.replace(/\s+/g, "-");
        return (
          <Label key={o.value} htmlFor={key} className="flex cursor-pointer items-center gap-2.5 font-normal">
            <Checkbox id={key} checked={selected.includes(o.value)} onCheckedChange={() => onToggle(o.value)} />
            <span className="min-w-0 flex-1 truncate">{labelOf(o.value)}</span>
            <span className="num text-xs text-muted-foreground">{o.count}</span>
          </Label>
        );
      })}
      {limit && options.length > limit && (
        <button type="button" onClick={() => setAll(!all)} className="justify-self-start text-sm text-primary underline-offset-4 hover:underline">
          {all ? t("Thu gọn", "Show less") : t(`Xem thêm ${options.length - limit}`, `Show ${options.length - limit} more`)}
        </button>
      )}
    </div>
  );
}

export function FilterPanel({ filters, facets, onChange, idPrefix = "f" }: Props) {
  const { meta, label } = useMeta();
  const { t, pick } = useI18n();
  const [brandQuery, setBrandQuery] = useState("");
  if (!meta) return null;

  const fold = (s: string) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/đ/gi, "d").toLowerCase();
  const brands = (facets?.brands ?? []).filter((b) => fold(b.value).includes(fold(brandQuery)));
  const priceKey = `${filters.min_price ?? ""}-${filters.max_price ?? ""}`;

  return (
    <div className="grid gap-5">
      <Section title={t("Loại sản phẩm", "Product type")}>
        <CheckList
          id={`${idPrefix}-cat`}
          options={facets?.categories ?? []}
          selected={filters.category}
          onToggle={(v) => onChange({ category: toggle(filters.category, v) })}
          labelOf={(v) => label("categories", v)}
        />
      </Section>

      <Section title={t("Hợp với loại da", "Suits skin type")}>
        <RadioGroup value={filters.skin_type ?? "all"} onValueChange={(v) => onChange({ skin_type: v === "all" ? null : v })} className="gap-2">
          {[{ value: "all", label: t("Mọi loại da", "All skin types") }, ...meta.skin_types].map((o) => (
            <Label key={o.value} htmlFor={`${idPrefix}-skin-${o.value}`} className="flex cursor-pointer items-center gap-2.5 font-normal">
              <RadioGroupItem id={`${idPrefix}-skin-${o.value}`} value={o.value} />
              {o.label}
            </Label>
          ))}
        </RadioGroup>
      </Section>

      <Section title={t("Mối lo", "Concerns")}>
        <ToggleChips label={t("Mối lo", "Concerns")} options={meta.concerns} selected={filters.concern} onToggle={(v) => onChange({ concern: toggle(filters.concern, v) })} />
      </Section>

      <Section title={t("Không chứa", "Free from")}>
        <div className="grid gap-2">
          {FREE_FROM.map((f) => (
            <Label key={f.value} htmlFor={`${idPrefix}-ex-${f.value}`} className="flex cursor-pointer items-center gap-2.5 font-normal">
              <Checkbox
                id={`${idPrefix}-ex-${f.value}`}
                checked={filters.exclude.includes(f.value)}
                onCheckedChange={() => onChange({ exclude: toggle(filters.exclude, f.value) })}
              />
              {pick(f.label)}
            </Label>
          ))}
          <p className="mt-1 text-xs font-medium text-muted-foreground">{t("Chất dễ gây dị ứng", "Common allergens")}</p>
          {meta.allergens
            // Essential oils and drying alcohol are already in the list above.
            .filter((g) => g.value !== "essential_oil" && g.value !== "drying_alcohol")
            .map((g) => (
              <Label key={g.value} htmlFor={`${idPrefix}-al-${g.value}`} className="flex cursor-pointer items-center gap-2.5 font-normal">
                <Checkbox
                  id={`${idPrefix}-al-${g.value}`}
                  checked={filters.allergen.includes(g.value)}
                  onCheckedChange={() => onChange({ allergen: toggle(filters.allergen, g.value) })}
                />
                {g.label}
              </Label>
            ))}
        </div>
      </Section>

      <Section title={t("Hoạt chất", "Actives")}>
        <CheckList
          id={`${idPrefix}-act`}
          options={facets?.actives ?? []}
          selected={filters.active}
          onToggle={(v) => onChange({ active: toggle(filters.active, v) })}
          labelOf={(v) => label("actives", v)}
          limit={8}
        />
      </Section>

      <Section title={t("Giá", "Price")}>
        <div className="grid gap-1.5">
          {PRICE_RANGES.map((r) => {
            const key = `${r.min ?? ""}-${r.max ?? ""}`;
            const on = key === priceKey;
            return (
              <button
                key={key}
                type="button"
                aria-pressed={on}
                onClick={() => onChange(on ? { min_price: null, max_price: null } : { min_price: r.min, max_price: r.max })}
                className={cn(
                  "num rounded-md border px-3 py-1.5 text-left text-sm transition-colors outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                  on ? "border-primary bg-accent text-accent-foreground" : "bg-card hover:border-primary/50",
                )}
              >
                {pick(r.label)}
              </button>
            );
          })}
        </div>
        <div className="grid grid-cols-2 gap-2">
          <Input
            type="number"
            min={0}
            step={50000}
            inputMode="numeric"
            placeholder={t("Từ", "From")}
            aria-label={t("Giá từ", "Price from")}
            className="num"
            value={filters.min_price ?? ""}
            onChange={(e) => onChange({ min_price: e.target.value === "" ? null : Math.max(0, Number(e.target.value)) })}
          />
          <Input
            type="number"
            min={0}
            step={50000}
            inputMode="numeric"
            placeholder={t("Đến", "To")}
            aria-label={t("Giá đến", "Price to")}
            className="num"
            value={filters.max_price ?? ""}
            onChange={(e) => onChange({ max_price: e.target.value === "" ? null : Math.max(0, Number(e.target.value)) })}
          />
        </div>
      </Section>

      <Section title={t("Thương hiệu", "Brand")}>
        {(facets?.brands.length ?? 0) > 8 && (
          <div className="relative">
            <SearchIcon className="pointer-events-none absolute top-1/2 left-2.5 size-3.5 -translate-y-1/2 text-muted-foreground" />
            <Input placeholder={t("Tìm thương hiệu", "Search brands")} aria-label={t("Tìm thương hiệu", "Search brands")} className="h-8 pl-8" value={brandQuery} onChange={(e) => setBrandQuery(e.target.value)} />
          </div>
        )}
        <div className="max-h-64 overflow-y-auto pr-1">
          <CheckList
            id={`${idPrefix}-brand`}
            options={brands}
            selected={filters.brand}
            onToggle={(v) => onChange({ brand: toggle(filters.brand, v) })}
            labelOf={(v) => v}
          />
          {brands.length === 0 && <p className="text-sm text-muted-foreground">{t("Không có thương hiệu khớp.", "No matching brands.")}</p>}
        </div>
      </Section>
    </div>
  );
}
