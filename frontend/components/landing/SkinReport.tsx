"use client";

// "Your skin profile", after the reference's scan screen. A small portrait waits in a scan frame
// while the label runs through the concerns Cica knows; then the portrait grows, dashed zones draw
// over the forehead, cheek and nose, a tick appears, the findings come in on the left (each tied
// to its spot by a thin line) and a morning routine with its score fills the right. On large
// screens the section pins and scrolling plays this forward or back; on phones the parts appear
// as they scroll in. The findings are an example, and the page says so.

import { CircleCheckIcon, ClockIcon, DropletIcon, MessageCircleQuestionIcon, PlusIcon, SunIcon } from "lucide-react";
import { useMotionValue, useMotionValueEvent, useReducedMotion, useScroll, useSpring, useTransform, type MotionValue } from "motion/react";
import Link from "next/link";
import { useEffect, useId, useRef, useState, type ReactNode, type RefObject } from "react";

import { m } from "@/components/motion";
import { useI18n, type Text } from "@/lib/i18n";
import { cn } from "@/lib/utils";

import { BlurIn, EASE_OUT, useMediaQuery } from "./anim";
import { Bottle, type BottleKind } from "./ServiceArt";
import { StartButton } from "./StartButton";

/** skin-report.webp (the reference video's scan photo) is 417 x 583; zones and spots are in its pixels. */
const PW = 417;
const PH = 583;

/** What the scan label runs through: the eight concerns the quiz asks about. */
const CONCERNS: Text[] = [
  { vi: "Mụn", en: "Acne" },
  { vi: "Lỗ chân lông", en: "Pores" },
  { vi: "Thâm, sạm", en: "Dark spots" },
  { vi: "Da xỉn màu", en: "Dullness" },
  { vi: "Thiếu nước", en: "Dehydration" },
  { vi: "Lão hoá", en: "Aging" },
  { vi: "Dễ kích ứng", en: "Redness" },
  { vi: "Bóng dầu", en: "Oiliness" },
];

type Icon = "drop" | "sun" | "dots";
const FINDINGS: { title: Text; text: Text; icon: Icon; spot: [number, number] }[] = [
  {
    title: { vi: "Dầu vùng chữ T", en: "T-zone oil" },
    text: {
      vi: "Trán và mũi bóng dầu hơn hai má, dấu hiệu của da hỗn hợp.",
      en: "Forehead and nose are shinier than the cheeks, a sign of combination skin.",
    },
    icon: "drop",
    spot: [120, 78],
  },
  {
    title: { vi: "Thâm, tàn nhang", en: "Dark spots" },
    text: {
      vi: "Có tàn nhang và vết thâm do nắng. Kem chống nắng mỗi sáng là bước nên giữ.",
      en: "Freckles and sun spots show. Sunscreen every morning is the step to keep.",
    },
    icon: "sun",
    spot: [98, 307],
  },
  {
    title: { vi: "Lỗ chân lông", en: "Pores" },
    text: {
      vi: "Lỗ chân lông vùng má hơi to. BHA vài tối mỗi tuần giúp thông thoáng.",
      en: "Pores on the cheeks look a little larger. A BHA a few nights a week helps keep them clear.",
    },
    icon: "dots",
    spot: [68, 464],
  },
];

/** Forehead, freckled cheek and lower cheek as dashed loops, where the reference draws them; each
 *  spot sits just left of its loop, so the lines from the findings never cross. */
const ZONES = [
  "M160 116 C148 110 148 92 168 84 C205 70 300 58 382 60 C406 61 415 70 415 92 C415 130 418 172 404 196 C394 212 366 214 348 198 C330 182 318 150 300 134 C284 121 260 118 230 118 C200 118 178 120 160 116 Z",
  "M114 244 C124 235 148 237 170 249 C192 261 222 270 252 270 C274 270 292 276 282 292 C270 308 240 320 210 333 C186 344 160 342 140 328 C120 313 107 290 107 266 C107 256 109 249 114 244 Z",
  "M168 405 C182 412 177 440 175 462 C174 484 196 500 226 508 C254 516 278 528 274 546 C270 562 236 561 206 556 C170 550 128 534 110 506 C96 484 98 450 112 430 C126 412 150 400 168 405 Z",
];
/** Spot radius, in photo pixels. */
const SPOT_R = 17;

const ROUTINE: { kind: BottleKind; name: Text }[] = [
  { kind: "tube", name: { vi: "Sữa rửa mặt dịu nhẹ", en: "Gentle cleanser" } },
  { kind: "dropper", name: { vi: "Serum niacinamide", en: "Niacinamide serum" } },
  { kind: "pump", name: { vi: "Kem chống nắng SPF 50", en: "Sunscreen SPF 50" } },
];
const SCORE = 88;

// Timeline of the pinned version, as parts of the scroll through the section.
const T = {
  scanEnd: 0.17,
  grow: [0.16, 0.34] as const,
  zones: 0.3,
  check: 0.44,
  findings: 0.48,
  routine: 0.64,
};

function FindingIcon({ icon }: { icon: Icon }) {
  if (icon === "drop") return <DropletIcon className="size-4" strokeWidth={1.7} />;
  if (icon === "sun") return <SunIcon className="size-4" strokeWidth={1.7} />;
  return (
    <svg viewBox="0 0 16 16" className="size-4" aria-hidden="true">
      {[
        [3, 6],
        [6, 4],
        [9, 7],
        [12, 5],
        [5, 10],
        [10, 11],
        [13, 9],
      ].map(([x, y]) => (
        <circle key={`${x}-${y}`} cx={x} cy={y} r="1.3" fill="currentColor" />
      ))}
    </svg>
  );
}

/** Fades, sharpens and slides in over [at, at + dur] of the scroll. */
function Step({ p, at, dur = 0.06, x = 0, y = 14, className, children }: { p: MotionValue<number>; at: number; dur?: number; x?: number; y?: number; className?: string; children: ReactNode }) {
  const o = useTransform(p, [at, at + dur], [0, 1]);
  const filter = useTransform(o, (v) => `blur(${((1 - v) * 8).toFixed(2)}px)`);
  const tx = useTransform(o, [0, 1], [x, 0]);
  const ty = useTransform(o, [0, 1], [y, 0]);
  return (
    <m.div className={className} style={{ opacity: o, filter, x: tx, y: ty }}>
      {children}
    </m.div>
  );
}

/** Scroll-driven when `p` is given, otherwise it blurs in when it scrolls into view. */
function Appear({ p, at, delay = 0, x, y, className, children }: { p?: MotionValue<number>; at: number; delay?: number; x?: number; y?: number; className?: string; children: ReactNode }) {
  if (p) {
    return (
      <Step p={p} at={at} x={x} y={y} className={className}>
        {children}
      </Step>
    );
  }
  return (
    <BlurIn className={className} delay={delay} y={y ?? 14}>
      {children}
    </BlurIn>
  );
}

function Finding({ f, index, p, pillRef }: { f: (typeof FINDINGS)[number]; index: number; p?: MotionValue<number>; pillRef?: (el: HTMLDivElement | null) => void }) {
  const { t, pick } = useI18n();
  const at = T.findings + index * 0.06;
  return (
    <li>
      <Appear p={p} at={at} x={-16} y={0} delay={index * 0.08}>
        <div ref={pillRef} className="flex w-fit items-center gap-1.5">
          <span className="rounded-full bg-(--l-lime) px-4 py-2 text-[15px] leading-none font-medium tracking-[-0.01em] text-(--l-ink)">{pick(f.title)}</span>
          <span aria-hidden="true" className="grid size-[31px] place-items-center rounded-full bg-(--l-lime) text-(--l-ink)">
            <FindingIcon icon={f.icon} />
          </span>
        </div>
      </Appear>
      <Appear p={p} at={at + 0.02} y={8} delay={index * 0.08 + 0.05}>
        <p className="mt-3 max-w-[17.5rem] text-[13.5px] leading-[1.45] text-(--l-ink-2)">{pick(f.text)}</p>
      </Appear>
      {index === 0 && (
        <Appear p={p} at={at + 0.04} y={8} delay={0.15}>
          <Link
            href="/ai"
            className="group mt-3 inline-flex items-center gap-2 rounded-xl border border-(--l-ink)/[0.07] bg-white py-1.5 pr-3 pl-1.5 text-[12px] font-medium text-(--l-ink-2) shadow-[0_8px_20px_-14px_rgba(20,35,27,0.35)] outline-none transition-colors hover:text-(--l-green) focus-visible:ring-3 focus-visible:ring-(--l-green)/40"
          >
            <span className="grid size-7 place-items-center rounded-lg bg-(--l-mint-soft) text-(--l-green)">
              <MessageCircleQuestionIcon className="size-4" />
            </span>
            <span className="underline decoration-(--l-ink)/20 underline-offset-2 group-hover:decoration-current">
              {t("Hỏi Cica: vì sao da đổ dầu?", "Ask Cica: why is my skin oily?")}
            </span>
          </Link>
        </Appear>
      )}
    </li>
  );
}

function ScoreRing({ value, draw }: { value: number; draw?: MotionValue<number> }) {
  return (
    <svg viewBox="0 0 64 64" className="size-16 shrink-0" aria-hidden="true">
      <circle cx="32" cy="32" r="31" fill="#fff" />
      <circle cx="32" cy="32" r="26" fill="none" stroke="#dfeae3" strokeWidth="5" />
      <m.circle
        cx="32"
        cy="32"
        r="26"
        fill="none"
        stroke="var(--l-green-2)"
        strokeWidth="5"
        strokeLinecap="round"
        transform="rotate(-90 32 32)"
        {...(draw
          ? { style: { pathLength: draw } }
          : { initial: { pathLength: 0 }, whileInView: { pathLength: value / 100 }, viewport: { once: true }, transition: { duration: 1.2, ease: EASE_OUT } })}
      />
      <text x="32" y="37.5" textAnchor="middle" fontSize="16" fontWeight="700" fill="var(--l-ink)">
        {value}
      </text>
    </svg>
  );
}

export interface SkinReportLiveData {
  score: number | null;
  grade: string | null;
  summary: string | null;
  hasRoutine: boolean;
}

function RoutineColumn({ p, live }: { p?: MotionValue<number>; live?: SkinReportLiveData }) {
  const { t, pick } = useI18n();
  const still = useMotionValue(0);
  const displayScore = live?.score ?? SCORE;
  const ring = useTransform(p ?? still, [T.routine + 0.12, T.routine + 0.22], [0, displayScore / 100]);
  return (
    <div className="w-full">
      <Appear p={p} at={T.routine} y={10}>
        <div className="flex items-center justify-between">
          <h3 className="text-[17px] font-medium tracking-[-0.02em]">{t("Routine buổi sáng", "Your morning routine")}</h3>
          <ClockIcon className="size-5 text-(--l-ink-2)" strokeWidth={1.6} aria-hidden="true" />
        </div>
      </Appear>
      <ul className="mt-4 grid grid-cols-3 gap-2.5">
        {ROUTINE.map((r, i) => (
          <li key={r.kind}>
            <Appear p={p} at={T.routine + 0.03 + i * 0.025} y={16} delay={i * 0.07}>
              <Link
                href="/builder"
                className="relative flex aspect-[0.66] items-end justify-center rounded-[18px] bg-[#ecedea] pb-[10%] transition-transform duration-300 hover:-translate-y-1"
                title={pick(r.name)}
              >
                <Bottle kind={r.kind} className="h-[80%] w-auto" />
                <span aria-hidden="true" className="absolute top-2 right-2 grid size-6 place-items-center rounded-full bg-white text-(--l-ink) shadow-[0_2px_6px_-3px_rgba(0,0,0,0.3)]">
                  <PlusIcon className="size-3.5" />
                </span>
                <span className="sr-only">{pick(r.name)}</span>
              </Link>
            </Appear>
          </li>
        ))}
      </ul>
      <Appear p={p} at={T.routine + 0.1} y={6}>
        <div className="mt-2 text-right">
          <Link href="/products" className="text-[13px] font-medium underline underline-offset-4 outline-none hover:text-(--l-green) focus-visible:ring-3 focus-visible:ring-(--l-green)/40">
            {t("Xem tất cả", "View all")}
          </Link>
        </div>
      </Appear>
      <Appear p={p} at={T.routine + 0.12} y={16}>
        <div className="mt-4 flex items-center gap-4 overflow-hidden rounded-[20px] bg-[linear-gradient(135deg,#dcefe4,#f1f6e6)] p-4">
          <ScoreRing value={displayScore} draw={p ? ring : undefined} />
          <div className="min-w-0">
            <p className="text-[12.5px] text-(--l-muted)">{t("Điểm routine", "Routine score")}</p>
            <p className="text-[15px] font-semibold text-(--l-green)">{live?.grade ?? t("Rất phù hợp", "Great fit")}</p>
            <p className="mt-0.5 text-[12.5px] leading-snug text-(--l-ink-2)">
              {live?.summary ?? t("Hợp da hỗn hợp, không có cặp hoạt chất xung đột.", "Suits combination skin, with no clashing actives.")}
            </p>
          </div>
        </div>
      </Appear>
      <Appear p={p} at={T.routine + 0.18} y={10}>
        <div className="mt-5 flex items-center justify-between gap-3">
          <StartButton tone="dark" to={live?.hasRoutine ? "/builder" : "/quiz"} className="h-11 px-5">
            {live?.hasRoutine ? t("Chỉnh trong Builder", "Edit in Builder") : t("Nhận routine của bạn", "Get your routine")}
          </StartButton>
          <Link
            href="/ai"
            aria-label={t("Hỏi trợ lý AI", "Ask the AI assistant")}
            className="grid size-9 place-items-center rounded-full bg-[#ecedea] text-sm font-semibold text-(--l-ink-2) outline-none hover:bg-(--l-mint) focus-visible:ring-3 focus-visible:ring-(--l-green)/40"
          >
            ?
          </Link>
        </div>
      </Appear>
    </div>
  );
}

function Zones({ p }: { p?: MotionValue<number> }) {
  return (
    <svg viewBox={`0 0 ${PW} ${PH}`} className="pointer-events-none absolute inset-0 size-full" aria-hidden="true">
      {ZONES.map((d, k) => (
        <Zone key={k} d={d} k={k} p={p} />
      ))}
      {FINDINGS.map((f, k) => (
        <Spot key={k} at={f.spot} k={k} p={p} />
      ))}
    </svg>
  );
}

/** A dashed loop that draws itself: a solid stroke growing inside a mask reveals the dashes. */
function Zone({ d, k, p }: { d: string; k: number; p?: MotionValue<number> }) {
  const id = `zone-${useId().replace(/[^a-zA-Z0-9_-]/g, "")}`;
  const still = useMotionValue(0);
  const draw = useTransform(p ?? still, [T.zones + k * 0.03, T.zones + 0.12 + k * 0.03], [0, 1]);
  const reveal = { d, fill: "none", stroke: "#fff", strokeWidth: 6, strokeLinecap: "round" as const };
  return (
    <>
      <mask id={id} maskUnits="userSpaceOnUse" x="0" y="0" width={PW} height={PH}>
        {p ? (
          <m.path {...reveal} style={{ pathLength: draw }} />
        ) : (
          <m.path
            {...reveal}
            initial={{ pathLength: 0 }}
            whileInView={{ pathLength: 1 }}
            viewport={{ once: true, amount: 0.4 }}
            transition={{ duration: 1.4, ease: EASE_OUT, delay: 0.3 + k * 0.2 }}
          />
        )}
      </mask>
      <path d={d} fill="none" stroke="#fff" strokeOpacity="0.9" strokeWidth="1.6" strokeDasharray="5 5" strokeLinecap="round" mask={`url(#${id})`} />
    </>
  );
}

function Spot({ at, k, p }: { at: [number, number]; k: number; p?: MotionValue<number> }) {
  const still = useMotionValue(0);
  const s = useTransform(p ?? still, [T.zones + 0.1 + k * 0.03, T.zones + 0.15 + k * 0.03], [0, 1]);
  const [cx, cy] = at;
  const body = (
    <>
      <circle cx={cx} cy={cy} r={SPOT_R} fill="#fff" fillOpacity="0.38" />
      <circle cx={cx} cy={cy} r="8" fill="#fff" fillOpacity="0.92" />
    </>
  );
  if (p) return <m.g style={{ scale: s }}>{body}</m.g>;
  return (
    <m.g
      initial={{ scale: 0 }}
      whileInView={{ scale: 1 }}
      viewport={{ once: true, amount: 0.4 }}
      transition={{ duration: 0.6, ease: EASE_OUT, delay: 0.9 + k * 0.15 }}
    >
      {body}
    </m.g>
  );
}

function Photo({ className }: { className?: string }) {
  return (
    // a sample face from the reference video, not a real user's photo
    // eslint-disable-next-line @next/next/no-img-element
    <img src="/landing/skin-report.webp" alt="" className={cn("size-full object-cover", className)} loading="lazy" draggable={false} />
  );
}

function Bracket({ corner, inset }: { corner: "tl" | "tr" | "bl" | "br"; inset?: MotionValue<string> }) {
  const pos = {
    tl: "border-t border-l -translate-x-3 -translate-y-3",
    tr: "border-t border-r translate-x-3 -translate-y-3",
    bl: "border-b border-l -translate-x-3 translate-y-3",
    br: "border-b border-r translate-x-3 translate-y-3",
  }[corner];
  const style = inset
    ? {
        top: corner[0] === "t" ? inset : undefined,
        bottom: corner[0] === "b" ? inset : undefined,
        left: corner[1] === "l" ? inset : undefined,
        right: corner[1] === "r" ? inset : undefined,
      }
    : undefined;
  return (
    <m.span
      aria-hidden="true"
      className={cn("absolute size-7 border-(--l-ink)/55", pos, !inset && (corner[0] === "t" ? "top-0" : "bottom-0"), !inset && (corner[1] === "l" ? "left-0" : "right-0"))}
      style={style}
    />
  );
}

/** Offset of `el` inside `root`, ignoring transforms (so the growing photo is measured at full size). */
function boxIn(el: HTMLElement, root: HTMLElement) {
  let x = 0;
  let y = 0;
  let node: HTMLElement | null = el;
  while (node && node !== root) {
    x += node.offsetLeft;
    y += node.offsetTop;
    node = node.offsetParent as HTMLElement | null;
  }
  return { x, y, w: el.offsetWidth, h: el.offsetHeight };
}

type Box = { x: number; y: number; w: number; h: number };

/** One line, dark on the page and white where it runs over the photo (so it shows on the hair). */
function Connector({ d, p, k, photoId }: { d: string; p: MotionValue<number>; k: number; photoId: string }) {
  const at = T.findings + k * 0.06 + 0.03;
  const draw = useTransform(p, [at, at + 0.07], [0, 1]);
  return (
    <>
      <m.path d={d} fill="none" stroke="var(--l-ink)" strokeOpacity="0.34" strokeWidth="1" mask={`url(#${photoId}-out)`} style={{ pathLength: draw }} />
      <m.path d={d} fill="none" stroke="#fff" strokeOpacity="0.9" strokeWidth="1.2" clipPath={`url(#${photoId}-in)`} style={{ pathLength: draw }} />
    </>
  );
}

function Connectors({ paths, img, p }: { paths: string[]; img: Box | null; p: MotionValue<number> }) {
  const photoId = `photo-${useId().replace(/[^a-zA-Z0-9_-]/g, "")}`;
  if (!img) return null;
  return (
    <svg className="pointer-events-none absolute inset-0 size-full overflow-visible" aria-hidden="true">
      <defs>
        <clipPath id={`${photoId}-in`}>
          <rect x={img.x} y={img.y} width={img.w} height={img.h} rx="16" />
        </clipPath>
        <mask id={`${photoId}-out`} maskUnits="userSpaceOnUse" x="-5000" y="-5000" width="10000" height="10000">
          <rect x="-5000" y="-5000" width="10000" height="10000" fill="#fff" />
          <rect x={img.x} y={img.y} width={img.w} height={img.h} rx="16" fill="#000" />
        </mask>
      </defs>
      {paths.map((d, k) => (d ? <Connector key={k} d={d} p={p} k={k} photoId={photoId} /> : null))}
    </svg>
  );
}

/** Thin lines from each finding to its spot on the face, and the photo's box they are measured in. */
function useConnectors(root: RefObject<HTMLDivElement | null>, photo: RefObject<HTMLDivElement | null>, pills: RefObject<(HTMLDivElement | null)[]>, deps: unknown[]) {
  const [paths, setPaths] = useState<string[]>([]);
  const [box, setBox] = useState<Box | null>(null);
  useEffect(() => {
    const r = root.current;
    const ph = photo.current;
    if (!r || !ph) return;
    const measure = () => {
      const img = boxIn(ph, r);
      setBox(img);
      setPaths(
        FINDINGS.map((f, k) => {
          const el = pills.current[k];
          if (!el) return "";
          const b = boxIn(el, r);
          const item = el.closest("li");
          const col = item ? boxIn(item, r) : b;
          // like the reference: out from the finding, a slant to the spot's height, then straight
          // across to the spot. The slant starts past the text so the line never runs through it.
          const ax = b.x + b.w + 10;
          const ay = b.y + b.h / 2;
          const ty = img.y + (f.spot[1] / PH) * img.h;
          const tx = img.x + ((f.spot[0] - SPOT_R) / PW) * img.w - 3;
          const bx = Math.max(ax, col.x + col.w + 8);
          const run = Math.min(Math.abs(ty - ay) * 0.8 + 14, (tx - bx) / 2);
          return `M${ax.toFixed(1)} ${ay.toFixed(1)} L${bx.toFixed(1)} ${ay.toFixed(1)} L${(bx + run).toFixed(1)} ${ty.toFixed(1)} L${tx.toFixed(1)} ${ty.toFixed(1)}`;
        }),
      );
    };
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(r);
    document.fonts?.ready.then(measure).catch(() => {});
    return () => ro.disconnect();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return { paths, box };
}

function Pinned({ live }: { live?: SkinReportLiveData }) {
  const { t, pick, lang } = useI18n();
  const ref = useRef<HTMLElement>(null);
  const root = useRef<HTMLDivElement>(null);
  const photo = useRef<HTMLDivElement>(null);
  const pills = useRef<(HTMLDivElement | null)[]>([]);
  const [concern, setConcern] = useState(0);

  const { scrollYProgress } = useScroll({ target: ref, offset: ["start start", "end end"] });
  const p = useSpring(scrollYProgress, { stiffness: 170, damping: 32, mass: 0.35 });

  const grow = useTransform(p, [...T.grow], [0.42, 1]);
  const inset = useTransform(grow, (g) => `${((1 - g) * 50).toFixed(3)}%`);
  const below = useTransform(grow, (g) => `calc(${((1 + g) * 50).toFixed(3)}% + 18px)`);
  const above = useTransform(grow, (g) => `calc(${((1 - g) * 50).toFixed(3)}% - 46px)`);
  const scanning = useTransform(p, [0, 0.02, T.scanEnd, T.scanEnd + 0.03], [0, 1, 1, 0]);
  const sweep = useTransform(p, [0, T.scanEnd], ["0%", "100%"]);
  const check = useTransform(p, [T.check, T.check + 0.04], [0, 1]);
  const note = useTransform(p, [T.check, T.check + 0.05], [0, 1]);

  useMotionValueEvent(p, "change", (v) => setConcern(Math.min(CONCERNS.length - 1, Math.max(0, Math.floor((v / T.scanEnd) * CONCERNS.length)))));

  const { paths, box } = useConnectors(root, photo, pills, [lang]);

  return (
    <section id="skin" ref={ref} aria-labelledby="skin-title" className="relative h-[290svh] scroll-mt-0">
      <div className="sticky top-0 flex h-svh items-center overflow-hidden pt-[64px]">
        <div ref={root} className="relative mx-auto grid w-full max-w-[1320px] grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-x-[3.6vw] px-8">
          <ul className="grid w-full max-w-[330px] gap-[4.5svh] justify-self-end" aria-label={t("Nhận xét về làn da", "Skin findings")}>
            {FINDINGS.map((f, k) => (
              <Finding
                key={f.title.en}
                f={f}
                index={k}
                p={p}
                pillRef={(el) => {
                  pills.current[k] = el;
                }}
              />
            ))}
          </ul>

          {/* the scan frame: small while scanning, then full size */}
          <div ref={photo} className="relative aspect-[417/583] h-[min(66svh,680px)]">
            <m.div className="absolute flex items-center justify-between gap-3" style={{ left: inset, right: inset, top: above }}>
              <h2 id="skin-title" className="text-[15px] font-medium tracking-[-0.01em] whitespace-nowrap">
                {t("Hồ sơ da của bạn", "Your skin profile")}
              </h2>
              <m.span style={{ opacity: check, scale: check }}>
                <CircleCheckIcon className="size-6 text-(--l-green-2)" strokeWidth={1.6} aria-hidden="true" />
              </m.span>
            </m.div>
            {(["tl", "tr", "bl", "br"] as const).map((c) => (
              <Bracket key={c} corner={c} inset={inset} />
            ))}
            <m.div className="absolute inset-0 overflow-hidden rounded-[16px] bg-[#c9a593]" style={{ scale: grow }}>
              <Photo />
              <Zones p={p} />
              {/* the scanner bar while the label runs */}
              <m.span aria-hidden="true" className="absolute inset-x-0 h-[2px] bg-white/90 shadow-[0_0_16px_4px_rgba(225,255,175,0.75)]" style={{ top: sweep, opacity: scanning }} />
            </m.div>
            <m.p
              aria-hidden="true"
              className="absolute bg-(--l-ink) px-3 py-1.5 font-mono text-[12px] whitespace-nowrap text-white"
              style={{ left: inset, top: below, opacity: scanning }}
            >
              {t("Đang phân tích", "Scanning")}: {pick(CONCERNS[concern])}
              <span className="landing-caret">_</span>
            </m.p>
            <m.p className="absolute inset-x-0 -bottom-9 text-center text-[11.5px] text-(--l-muted)" style={{ opacity: note }}>
              {t("Kết quả minh hoạ. Hồ sơ của bạn được dựng từ quiz làn da.", "A sample result. Your own profile comes from the skin quiz.")}
            </m.p>
          </div>

          <div className="w-full max-w-[340px] justify-self-start">
            <RoutineColumn p={p} live={live} />
          </div>

          <Connectors paths={paths} img={box} p={p} />
        </div>
      </div>
    </section>
  );
}

/** Phones, tablets and reduced motion: the same parts, stacked, appearing as they scroll in. */
function Stacked({ live }: { live?: SkinReportLiveData }) {
  const { t } = useI18n();
  return (
    <section id="skin" aria-labelledby="skin-title" className="scroll-mt-16 px-5 py-20 sm:px-8">
      <div className="mx-auto grid max-w-[460px] gap-10 md:max-w-[880px] md:grid-cols-2 md:items-start">
        <div>
          <div className="mb-4 flex items-center justify-between">
            <h2 id="skin-title" className="text-[17px] font-medium tracking-[-0.01em]">
              {t("Hồ sơ da của bạn", "Your skin profile")}
            </h2>
            <CircleCheckIcon className="size-6 text-(--l-green-2)" strokeWidth={1.6} aria-hidden="true" />
          </div>
          <div className="relative">
            {(["tl", "tr", "bl", "br"] as const).map((c) => (
              <Bracket key={c} corner={c} />
            ))}
            <div className="relative aspect-[417/583] overflow-hidden rounded-[16px] bg-[#c9a593]">
              <Photo />
              <Zones />
            </div>
          </div>
          <p className="mt-6 text-center text-[11.5px] text-(--l-muted)">
            {t("Kết quả minh hoạ. Hồ sơ của bạn được dựng từ quiz làn da.", "A sample result. Your own profile comes from the skin quiz.")}
          </p>
        </div>
        <div className="grid gap-10">
          <ul className="grid gap-7" aria-label={t("Nhận xét về làn da", "Skin findings")}>
            {FINDINGS.map((f, k) => (
              <Finding key={f.title.en} f={f} index={k} />
            ))}
          </ul>
          <RoutineColumn live={live} />
        </div>
      </div>
    </section>
  );
}

export function SkinReport({ live }: { live?: SkinReportLiveData } = {}) {
  const wide = useMediaQuery("(min-width: 1024px)");
  const reduce = useReducedMotion();
  return wide && !reduce ? <Pinned live={live} /> : <Stacked live={live} />;
}
