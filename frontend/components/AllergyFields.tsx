"use client";

// Allergies and ingredients to avoid: common allergen groups, actives the skin reacts to, and
// any ingredient typed by its INCI name. Used by the quiz, the account page and the builder.

import { PlusIcon, XIcon } from "lucide-react";
import { useState, type KeyboardEvent } from "react";

import { ToggleChips } from "@/components/Choices";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useI18n } from "@/lib/i18n";
import { useMeta } from "@/lib/meta";
import type { Profile } from "@/lib/types";

const MAX_INGREDIENTS = 30;

// Ingredients people often react to, offered as suggestions while typing.
const SUGGESTIONS = [
  "Limonene",
  "Linalool",
  "Benzyl Alcohol",
  "Cocos Nucifera (Coconut) Oil",
  "Butyrospermum Parkii (Shea) Butter",
  "Propolis Extract",
  "Aloe Barbadensis Leaf Juice",
  "Centella Asiatica Extract",
  "Snail Secretion Filtrate",
  "Salicylic Acid",
  "Benzoyl Peroxide",
  "Tea Tree",
  "Chamomilla Recutita (Matricaria) Flower Extract",
  "Dimethicone",
  "Titanium Dioxide",
];

const toggle = (list: string[], v: string) => (list.includes(v) ? list.filter((x) => x !== v) : [...list, v]);

export function AllergyFields({
  profile,
  onChange,
  idPrefix = "allergy",
}: {
  profile: Profile;
  onChange: (profile: Profile) => void;
  idPrefix?: string;
}) {
  const { meta } = useMeta();
  const { t } = useI18n();
  const [draft, setDraft] = useState("");
  const [note, setNote] = useState<string | null>(null);
  if (!meta) return null;

  const update = (patch: Partial<Profile>) => onChange({ ...profile, ...patch });
  const groups = [{ value: "fragrance", label: t("Hương liệu", "Fragrance") }, ...meta.allergens];
  const selectedGroups = [...(profile.avoid_fragrance ? ["fragrance"] : []), ...profile.allergens];

  const toggleGroup = (v: string) =>
    v === "fragrance" ? update({ avoid_fragrance: !profile.avoid_fragrance }) : update({ allergens: toggle(profile.allergens, v) });

  const addIngredient = (e?: { preventDefault(): void }) => {
    e?.preventDefault();
    const name = draft.replace(/\s+/g, " ").trim();
    if (!name) return;
    if (name.length < 3) return setNote(t("Nhập ít nhất 3 ký tự.", "Type at least 3 characters."));
    if (profile.avoid_ingredients.some((x) => x.toLowerCase() === name.toLowerCase()))
      return setNote(t("Thành phần này đã có trong danh sách.", "That ingredient is already on the list."));
    if (profile.avoid_ingredients.length >= MAX_INGREDIENTS)
      return setNote(t(`Tối đa ${MAX_INGREDIENTS} thành phần.`, `At most ${MAX_INGREDIENTS} ingredients.`));
    update({ avoid_ingredients: [...profile.avoid_ingredients, name.slice(0, 80)] });
    setDraft("");
    setNote(null);
  };
  // The field sits inside the profile <form>; Enter adds the ingredient instead of submitting it.
  const onKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter") addIngredient(e);
  };

  return (
    <div className="grid gap-5" data-testid="allergy-fields">
      <div className="grid gap-2">
        <p className="text-sm font-medium">{t("Nhóm chất dễ gây dị ứng", "Common allergens and irritants")}</p>
        <ToggleChips label={t("Nhóm chất dễ gây dị ứng", "Common allergens and irritants")} options={groups} selected={selectedGroups} onToggle={toggleGroup} />
      </div>

      <div className="grid gap-2">
        <p className="text-sm font-medium">{t("Hoạt chất da bạn bị kích ứng", "Actives your skin reacts to")}</p>
        <ToggleChips
          label={t("Hoạt chất da bạn bị kích ứng", "Actives your skin reacts to")}
          options={meta.actives}
          selected={profile.avoid_actives}
          onToggle={(v) => update({ avoid_actives: toggle(profile.avoid_actives, v) })}
        />
      </div>

      <div className="grid gap-2">
        <Label htmlFor={`${idPrefix}-ingredient`}>{t("Thành phần khác (tên INCI trên bao bì)", "Other ingredients (INCI name on the label)")}</Label>
        <div className="flex max-w-md gap-2">
          <Input
            id={`${idPrefix}-ingredient`}
            list={`${idPrefix}-suggestions`}
            className="h-10"
            placeholder={t("Ví dụ: Linalool, Coconut Oil", "e.g. Linalool, Coconut Oil")}
            value={draft}
            maxLength={80}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={onKeyDown}
          />
          <Button type="button" variant="outline" className="h-10" onClick={() => addIngredient()} disabled={!draft.trim()}>
            <PlusIcon />
            {t("Thêm", "Add")}
          </Button>
          <datalist id={`${idPrefix}-suggestions`}>
            {SUGGESTIONS.map((s) => (
              <option key={s} value={s} />
            ))}
          </datalist>
        </div>
        {note && (
          <p role="status" className="text-sm text-warning">
            {note}
          </p>
        )}
        {profile.avoid_ingredients.length > 0 && (
          <ul className="flex flex-wrap gap-1.5" aria-label={t("Thành phần cần tránh", "Ingredients to avoid")}>
            {profile.avoid_ingredients.map((name) => (
              <li key={name} className="inline-flex items-center gap-1 rounded-full bg-danger-soft py-1 pr-1 pl-3 text-sm">
                {name}
                <button
                  type="button"
                  onClick={() => update({ avoid_ingredients: profile.avoid_ingredients.filter((x) => x !== name) })}
                  aria-label={t(`Bỏ ${name}`, `Remove ${name}`)}
                  className="grid size-5 place-items-center rounded-full outline-none hover:bg-danger/15 focus-visible:ring-3 focus-visible:ring-ring/50"
                >
                  <XIcon className="size-3.5" />
                </button>
              </li>
            ))}
          </ul>
        )}
        <p className="text-xs leading-relaxed text-muted-foreground">
          {t(
            "Gõ một phần tên cũng được: “paraben” khớp cả Methylparaben và Propylparaben. Sản phẩm chứa các chất trên bị trừ điểm nặng và được đánh dấu đỏ.",
            "Part of a name works too: “paraben” matches both Methylparaben and Propylparaben. Products containing anything above lose many points and are marked in red.",
          )}
        </p>
      </div>

      <p className="rounded-lg bg-muted/70 px-3 py-2 text-xs leading-relaxed text-muted-foreground">
        {t(
          "Danh sách này chỉ dò theo tên thành phần, không thay cho xét nghiệm dị ứng. Nếu từng bị dị ứng nặng (sưng, khó thở), hãy hỏi bác sĩ da liễu và luôn thử sản phẩm mới trên một vùng da nhỏ trước.",
          "This list only matches ingredient names and does not replace allergy testing. If you have had a severe reaction (swelling, trouble breathing), see a dermatologist, and always patch test new products first.",
        )}
      </p>
    </div>
  );
}

/** Everything on a profile's avoid list as display labels, for summaries. */
export function useAvoidLabels(profile: Profile | null): string[] {
  const { label } = useMeta();
  const { t } = useI18n();
  if (!profile) return [];
  return [
    ...(profile.avoid_fragrance ? [t("Hương liệu", "Fragrance")] : []),
    ...profile.allergens.map((g) => label("allergens", g)),
    ...profile.avoid_actives.map((a) => label("actives", a)),
    ...profile.avoid_ingredients,
  ];
}
