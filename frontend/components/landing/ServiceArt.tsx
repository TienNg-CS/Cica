"use client";

// Pictures for the landing page cards: unbranded skincare bottles drawn in SVG, and tiny
// versions of the app's own screens (quiz result, catalog, label reading, builder, weekly plan,
// assistant). Everything is decorative; each card says the same thing in words.

import { CheckIcon, SearchIcon, SparklesIcon, TriangleAlertIcon } from "lucide-react";
import { useId } from "react";

import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

export type BottleKind = "tube" | "dropper" | "pump" | "jar";

/** A plain bottle with a blank label, lit from the left, standing on a soft shadow. */
export function Bottle({ kind, className }: { kind: BottleKind; className?: string }) {
  const raw = useId();
  const id = raw.replace(/[^a-zA-Z0-9_-]/g, "");
  const glass = `${id}-g`;
  const cap = `${id}-c`;
  const shade = `${id}-s`;
  const lines = (x: number, y: number, w: number) => (
    <g fill="#9b9d96">
      <rect x={x} y={y} width={w * 0.7} height="3" rx="1.5" />
      <rect x={x} y={y + 8} width={w} height="2" rx="1" opacity="0.6" />
      <rect x={x} y={y + 13} width={w * 0.8} height="2" rx="1" opacity="0.6" />
      <rect x={x} y={y + 18} width={w * 0.55} height="2" rx="1" opacity="0.6" />
    </g>
  );
  return (
    <svg viewBox="0 0 100 200" className={cn("block", className)} aria-hidden="true">
      <defs>
        <linearGradient id={glass} x1="0" x2="1">
          {kind === "dropper" ? (
            <>
              <stop offset="0" stopColor="#5a2a0b" />
              <stop offset="0.28" stopColor="#b8681f" />
              <stop offset="0.55" stopColor="#8a4412" />
              <stop offset="1" stopColor="#3f1d07" />
            </>
          ) : kind === "pump" ? (
            <>
              <stop offset="0" stopColor="#f2efe7" />
              <stop offset="0.3" stopColor="#fffefb" />
              <stop offset="0.75" stopColor="#e6e1d6" />
              <stop offset="1" stopColor="#d4cdbf" />
            </>
          ) : (
            <>
              <stop offset="0" stopColor="#e9e9e5" />
              <stop offset="0.3" stopColor="#ffffff" />
              <stop offset="0.75" stopColor="#e2e2dd" />
              <stop offset="1" stopColor="#c9c9c3" />
            </>
          )}
        </linearGradient>
        <linearGradient id={cap} x1="0" x2="1">
          <stop offset="0" stopColor={kind === "dropper" ? "#111" : "#d6d6d0"} />
          <stop offset="0.35" stopColor={kind === "dropper" ? "#4a4a4a" : "#f4f4f1"} />
          <stop offset="1" stopColor={kind === "dropper" ? "#0b0b0b" : "#bdbdb6"} />
        </linearGradient>
        <radialGradient id={shade} cx="50%" cy="50%" r="50%">
          <stop offset="0" stopColor="#000" stopOpacity="0.22" />
          <stop offset="1" stopColor="#000" stopOpacity="0" />
        </radialGradient>
      </defs>
      <ellipse cx="50" cy="194" rx="36" ry="5" fill={`url(#${shade})`} />
      {kind === "tube" && (
        <>
          <rect x="16" y="12" width="68" height="11" rx="2" fill="#ecece8" />
          <g stroke="#d3d3cd" strokeWidth="1">
            {[22, 30, 38, 46, 54, 62, 70, 78].map((x) => (
              <line key={x} x1={x} y1="13" x2={x} y2="22" />
            ))}
          </g>
          <path d="M17 23 H83 L76 152 H24 Z" fill={`url(#${glass})`} />
          <rect x="25" y="150" width="50" height="42" rx="7" fill={`url(#${cap})`} />
          <rect x="31" y="62" width="38" height="56" rx="2" fill="#fff" opacity="0.92" />
          {lines(35, 70, 30)}
        </>
      )}
      {kind === "dropper" && (
        <>
          <path d="M41 60 C40 30 60 30 59 60 Z" fill="#262626" />
          <path d="M45 54 C45 40 50 37 51 44" stroke="#fff" strokeOpacity="0.25" strokeWidth="2" fill="none" />
          <rect x="35" y="58" width="30" height="24" rx="3" fill={`url(#${cap})`} />
          <rect x="39" y="80" width="22" height="8" fill="#2a1406" />
          <rect x="22" y="86" width="56" height="106" rx="11" fill={`url(#${glass})`} />
          <rect x="29" y="94" width="4" height="88" rx="2" fill="#fff" opacity="0.28" />
          <rect x="30" y="116" width="40" height="50" rx="2" fill="#f8f5ef" />
          {lines(34, 124, 32)}
        </>
      )}
      {kind === "pump" && (
        <>
          <rect x="36" y="26" width="28" height="12" rx="3" fill="#f3f1ec" stroke="#dcd8cf" />
          <rect x="60" y="28" width="22" height="5" rx="2" fill="#ebe8e1" />
          <rect x="46" y="37" width="8" height="21" fill="#e6e3dc" />
          <rect x="35" y="56" width="30" height="16" rx="3" fill="#efece6" stroke="#dcd8cf" />
          <rect x="20" y="70" width="60" height="122" rx="13" fill={`url(#${glass})`} stroke="#ddd8cd" />
          <rect x="27" y="80" width="4" height="100" rx="2" fill="#fff" opacity="0.7" />
          <rect x="32" y="108" width="36" height="52" rx="2" fill="#fff" opacity="0.9" />
          {lines(36, 116, 28)}
        </>
      )}
      {kind === "jar" && (
        <>
          <rect x="12" y="118" width="76" height="26" rx="6" fill={`url(#${cap})`} />
          <rect x="14" y="142" width="72" height="50" rx="9" fill={`url(#${glass})`} stroke="#dcd8cf" />
          <rect x="30" y="152" width="40" height="30" rx="2" fill="#fff" opacity="0.9" />
          {lines(34, 158, 30)}
        </>
      )}
    </svg>
  );
}

export type ArtKind = "quiz" | "catalog" | "label" | "builder" | "score" | "clash" | "week" | "ai";

const chip = "rounded-full bg-white/90 px-2 py-0.5 text-[9px] font-semibold whitespace-nowrap text-(--l-ink) shadow-[0_2px_8px_-4px_rgba(20,35,27,0.35)]";

/** The picture at the top of a service card. Fills its box. */
export function ServiceArt({ kind }: { kind: ArtKind }) {
  const { t } = useI18n();

  if (kind === "quiz") {
    // the quiz's first question, as the app asks it
    const types = [
      t("Da khô", "Dry"),
      t("Da hỗn hợp", "Combination"),
      t("Da dầu", "Oily"),
      t("Da thường", "Normal"),
    ];
    return (
      <div className="relative flex size-full flex-col justify-center gap-2 bg-[linear-gradient(160deg,#e6f3ec,#f4efe2)] px-[9%]">
        <div className="flex items-center gap-2">
          <span className="text-[9px] font-semibold text-(--l-green-2)">1/5</span>
          <span className="h-1 flex-1 overflow-hidden rounded-full bg-white/80">
            <span className="block h-full w-1/5 rounded-full bg-(--l-green-2)" />
          </span>
        </div>
        <p className="text-[12px] font-semibold tracking-[-0.01em] text-(--l-ink)">{t("Loại da của bạn", "Your skin type")}</p>
        <div className="grid grid-cols-2 gap-1.5">
          {types.map((label, i) => (
            <span
              key={label}
              className={cn(
                "flex min-w-0 items-center gap-1 rounded-lg border px-1.5 py-1.5 text-[10px] font-medium whitespace-nowrap @min-[15rem]:px-2",
                i === 1 ? "border-(--l-green-2) bg-(--l-green-2) text-white" : "border-(--l-ink)/10 bg-white/85 text-(--l-ink-2)",
              )}
            >
              {/* the tick only where the card is wide enough for it beside the label */}
              {i === 1 && <CheckIcon className="hidden size-2.5 shrink-0 @min-[15rem]:block" />}
              <span className="truncate">{label}</span>
            </span>
          ))}
        </div>
      </div>
    );
  }

  if (kind === "catalog") {
    return (
      <div className="relative size-full bg-[linear-gradient(160deg,#f1e9de,#e2d4c1)]">
        <span className={cn(chip, "absolute top-2 left-2 inline-flex items-center gap-1")}>
          <SearchIcon className="size-2.5" />
          niacinamide
        </span>
        <div className="absolute inset-x-[8%] bottom-[6%] flex h-[78%] items-end justify-center gap-[2%]">
          <Bottle kind="tube" className="h-[88%] w-auto -rotate-3" />
          <Bottle kind="dropper" className="h-full w-auto" />
          <Bottle kind="pump" className="h-[92%] w-auto rotate-2" />
        </div>
      </div>
    );
  }

  if (kind === "label") {
    return (
      <div className="relative size-full overflow-hidden bg-[linear-gradient(160deg,#e9eee8,#d6dfd5)]">
        <div className="absolute inset-y-[8%] left-[12%] flex w-[34%] items-end justify-center">
          <Bottle kind="pump" className="h-full w-auto" />
          {/* scan frame around the label, with a sweeping line */}
          <span className="absolute top-[46%] left-1/2 h-[34%] w-[62%] -translate-x-1/2">
            <span className="absolute top-0 left-0 size-2.5 border-t-[1.5px] border-l-[1.5px] border-(--l-green)" />
            <span className="absolute top-0 right-0 size-2.5 border-t-[1.5px] border-r-[1.5px] border-(--l-green)" />
            <span className="absolute bottom-0 left-0 size-2.5 border-b-[1.5px] border-l-[1.5px] border-(--l-green)" />
            <span className="absolute right-0 bottom-0 size-2.5 border-r-[1.5px] border-b-[1.5px] border-(--l-green)" />
            <span className="landing-scanline absolute inset-0">
              <span className="absolute inset-x-0 top-0 h-px bg-(--l-green) shadow-[0_0_6px_1px_rgba(42,106,79,0.6)]" />
            </span>
          </span>
        </div>
        <ul className="absolute top-1/2 right-[7%] grid -translate-y-1/2 gap-1.5">
          {["Niacinamide", "Zinc PCA", "Glycerin", "Panthenol"].map((name, i) => (
            <li key={name} className={cn(chip, "w-fit")} style={{ marginLeft: `${(i % 2) * 10}px` }}>
              {name}
            </li>
          ))}
        </ul>
      </div>
    );
  }

  if (kind === "builder") {
    const cols = [
      { name: t("Sáng", "AM"), steps: [t("Làm sạch", "Cleanse"), "Vitamin C", t("Chống nắng", "Sunscreen")] },
      { name: t("Tối", "PM"), steps: [t("Làm sạch", "Cleanse"), "Retinol", t("Dưỡng ẩm", "Moisturise")] },
    ];
    return (
      <div className="relative flex size-full items-center gap-[5%] bg-[linear-gradient(160deg,#e6f3ec,#d2e8dc)] px-[7%]">
        {cols.map((col) => (
          <div key={col.name} className="grid flex-1 gap-1">
            <span className="text-[9px] font-semibold tracking-[0.08em] text-(--l-green) uppercase">{col.name}</span>
            {col.steps.map((s) => (
              <span key={s} className="rounded-md bg-white/90 px-1.5 py-1 text-[9px] font-medium text-(--l-ink-2) shadow-[0_2px_6px_-4px_rgba(20,35,27,0.4)]">
                {s}
              </span>
            ))}
          </div>
        ))}
      </div>
    );
  }

  if (kind === "score") {
    const bars = [
      { name: t("Độ hợp da", "Skin fit"), v: 0.94 },
      { name: t("Kích ứng", "Irritation"), v: 0.86 },
      { name: t("Xung đột", "Conflicts"), v: 1 },
    ];
    return (
      <div className="relative flex size-full items-center gap-[6%] bg-[linear-gradient(160deg,#eaf4ee,#d4e9dd)] px-[7%]">
        <div className="flex w-[38%] flex-col items-center gap-1">
          <svg viewBox="0 0 44 44" className="w-full" aria-hidden="true">
            <circle cx="22" cy="22" r="19" fill="#fff" />
            <circle cx="22" cy="22" r="15.5" fill="none" stroke="#e2ece6" strokeWidth="3.5" />
            <circle cx="22" cy="22" r="15.5" fill="none" stroke="#2a6a4f" strokeWidth="3.5" strokeLinecap="round" strokeDasharray={`${0.88 * 97.4} 97.4`} transform="rotate(-90 22 22)" />
            <text x="22" y="26" textAnchor="middle" fontSize="11.5" fontWeight="700" fill="#14231b">
              88
            </text>
          </svg>
          <span className={chip}>{t("Rất phù hợp", "Great fit")}</span>
        </div>
        <div className="grid flex-1 gap-1.5">
          {bars.map((b) => (
            <div key={b.name} className="grid gap-0.5">
              <span className="text-[8.5px] font-medium text-(--l-ink-2)">{b.name}</span>
              <span className="h-1.5 overflow-hidden rounded-full bg-white/80">
                <span className="block h-full rounded-full bg-(--l-green-2)" style={{ width: `${b.v * 100}%` }} />
              </span>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (kind === "clash") {
    return (
      <div className="relative flex size-full flex-col items-center justify-center gap-2 bg-[linear-gradient(160deg,#f7efe2,#ecdcc4)] px-[6%]">
        <div className="flex items-center gap-1.5">
          <span className={cn(chip, "px-2.5 py-1 text-[10px]")}>Retinol</span>
          <span className="grid size-6 place-items-center rounded-full bg-[#a86d12] text-white shadow-[0_2px_8px_-3px_rgba(168,109,18,0.8)]">
            <TriangleAlertIcon className="size-3.5" />
          </span>
          <span className={cn(chip, "px-2.5 py-1 text-[10px]")}>AHA / BHA</span>
        </div>
        <p className="rounded-lg bg-white/85 px-2 py-1 text-center text-[8.5px] leading-snug font-medium text-(--l-ink-2)">
          {t("Không nên dùng cùng một tối", "Not on the same night")}
          <span className="mt-0.5 flex items-center justify-center gap-1 text-(--l-green-2)">
            <CheckIcon className="size-2.5" />
            {t("Gợi ý: xen kẽ các đêm", "Fix: alternate the nights")}
          </span>
        </p>
      </div>
    );
  }

  if (kind === "week") {
    const days = t("T2 T3 T4 T5 T6 T7 CN", "M T W T F S S").split(" ");
    const plan = ["r", "a", "n", "r", "a", "n", "n"];
    const color = { r: "bg-(--l-green-2)", a: "bg-(--l-gold)", n: "bg-[#c9d0cb]" } as const;
    return (
      <div className="relative flex size-full flex-col justify-center gap-2.5 bg-[linear-gradient(160deg,#f2f7e6,#e2ebcd)] px-[7%]">
        <div className="grid grid-cols-7 gap-1">
          {days.map((d, i) => (
            <span key={i} className="flex flex-col items-center gap-1 rounded-md bg-white/90 py-1.5 shadow-[0_2px_6px_-4px_rgba(20,35,27,0.4)]">
              <span className="text-[8px] font-semibold text-(--l-muted)">{d}</span>
              <span className={cn("size-2 rounded-full", color[plan[i] as keyof typeof color])} />
            </span>
          ))}
        </div>
        <div className="flex flex-wrap gap-x-2.5 gap-y-1 text-[8.5px] font-medium text-(--l-ink-2)">
          <span className="inline-flex items-center gap-1">
            <span className="size-1.5 rounded-full bg-(--l-green-2)" />
            Retinoid
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="size-1.5 rounded-full bg-(--l-gold)" />
            {t("Tẩy da chết", "Exfoliant")}
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="size-1.5 rounded-full bg-[#c9d0cb]" />
            {t("Đêm nghỉ", "Rest night")}
          </span>
        </div>
      </div>
    );
  }

  // assistant
  return (
    <div className="relative flex size-full flex-col justify-center gap-1.5 bg-[linear-gradient(160deg,#eef3ef,#dce7e0)] px-[6%]">
      <p className="ml-auto max-w-[82%] rounded-2xl rounded-br-sm bg-(--l-ink) px-2 py-1 text-[9px] leading-snug text-white">
        {t("Retinol dùng chung với vitamin C được không?", "Can I use retinol with vitamin C?")}
      </p>
      <p className="max-w-[88%] rounded-2xl rounded-bl-sm bg-white px-2 py-1 text-[9px] leading-snug text-(--l-ink-2) shadow-[0_2px_8px_-5px_rgba(20,35,27,0.4)]">
        {t("Nên tách ra: vitamin C buổi sáng, retinol buổi tối.", "Better apart: vitamin C in the morning, retinol at night.")}
      </p>
      <span className={cn(chip, "inline-flex w-fit items-center gap-1")}>
        <SparklesIcon className="size-2.5 text-(--l-green-2)" />
        {t("2 nguồn tài liệu", "2 sources")}
      </span>
    </div>
  );
}
