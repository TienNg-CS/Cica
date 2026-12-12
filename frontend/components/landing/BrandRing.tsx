"use client";

// The philosophy page, after the reference's curved-title scene. The brand line runs along a ring
// seen from inside it: letters far away are small, the ones passing close are large. It rises from
// the bottom left to the top right and travels along the ring as you scroll. A photo of centella
// leaves (the "cica" of the name) comes forward in the middle and the statement darkens word by word
// beside it.

import { useMotionValue, useMotionValueEvent, useReducedMotion, useScroll, useTransform, type MotionStyle, type MotionValue } from "motion/react";
import { useCallback, useEffect, useMemo, useRef } from "react";

import { m } from "@/components/motion";
import { useI18n, type Text } from "@/lib/i18n";
import { cn } from "@/lib/utils";

const LINE: Text = {
  vi: "CICA · HIỂU LÀN DA · CHỌN ĐÚNG ROUTINE · ",
  en: "CICA · KNOW YOUR SKIN · FIND ITS ROUTINE · ",
};

const STATEMENT: Text = {
  vi: "Cica giúp bạn hiểu và chăm sóc làn da theo cách đơn giản hơn. Gợi ý dựa trên kiến thức có nguồn rõ ràng, cho làn da khỏe và rạng rỡ nhất của bạn.",
  en: "Cica helps you understand and care for your skin in a simpler way. Advice grounded in sourced knowledge, for your healthiest, happiest skin.",
};

/** Letter size at scale 1, in px; the ring scales every letter from this. */
const F = 100;
/** The ring is drawn from -MAX to MAX around the viewer: past that the letters would be huge. */
const MAX = (77 * Math.PI) / 180;
const SAMPLES = 320;
/** How far the line travels along the ring over the whole section, in px of text at size F. */
const TRAVEL = 1500;
const REPEAT = 4;

interface Ring {
  /** Focal length, how much the ring bows and its turn on the screen. */
  f: number;
  k: number;
  cos: number;
  sin: number;
  /** Where the ring's far side vanishes to, on screen. */
  cx: number;
  cy: number;
  /** Letter scale at the far point. */
  s0: number;
  /** Length of text, at size F, from -MAX to each sample. */
  table: Float64Array;
}

/**
 * The ring seen from its centre, a little above its plane: at angle φ a letter is at depth
 * ∝ cos φ, so it appears at (f·tan φ, f·k/cos φ) and at scale s0/cos φ. Letters are spaced by
 * their own scaled width along that curve, so they stay tight where they are large.
 */
function makeRing(w: number, h: number): Ring {
  const wide = w >= 900;
  const u = wide ? Math.min(h / 800, w / 1300) : Math.min(w / 420, h / 860);
  const f = (wide ? 250 : 180) * u;
  const k = wide ? 0.3 : 0.34;
  const s0 = (wide ? 0.25 : 0.18) * u;
  const roll = ((wide ? -55 : -62) * Math.PI) / 180;
  const table = new Float64Array(SAMPLES + 1);
  const step = (2 * MAX) / SAMPLES;
  const g = (phi: number) => Math.sqrt(1 + k * k * Math.sin(phi) ** 2) / Math.cos(phi);
  for (let j = 1; j <= SAMPLES; j++) {
    const a = -MAX + (j - 1) * step;
    table[j] = table[j - 1] + ((g(a) + g(a + step)) / 2) * step * (f / s0);
  }
  return {
    f,
    k,
    cos: Math.cos(roll),
    sin: Math.sin(roll),
    cx: w * (wide ? 0.2 : 0.16),
    cy: h * (wide ? 0.46 : 0.5),
    s0,
    table,
  };
}

/** Screen position, direction and scale of the letter centred at text position t. */
function place(r: Ring, t: number) {
  const { table } = r;
  let lo = 0;
  let hi = SAMPLES;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (table[mid] <= t) lo = mid;
    else hi = mid;
  }
  const frac = (t - table[lo]) / (table[hi] - table[lo] || 1);
  const phi = -MAX + ((lo + frac) * 2 * MAX) / SAMPLES;
  const c = Math.cos(phi);
  const s = Math.sin(phi);
  const x = (r.f * s) / c;
  const y = (r.f * r.k) / c;
  const dx = r.f / (c * c);
  const dy = (r.f * r.k * s) / (c * c);
  return {
    x: r.cx + x * r.cos - y * r.sin,
    y: r.cy + x * r.sin + y * r.cos,
    angle: Math.atan2(dx * r.sin + dy * r.cos, dx * r.cos - dy * r.sin),
    scale: r.s0 / c,
  };
}

function RingLine({ shift, color }: { shift: MotionValue<number>; color: MotionValue<string> | string }) {
  const { pick } = useI18n();
  const phrase = pick(LINE);
  const letters = useMemo(() => Array.from(phrase.repeat(REPEAT)), [phrase]);
  const box = useRef<HTMLDivElement>(null);
  const spans = useRef<(HTMLSpanElement | null)[]>([]);
  const state = useRef<{ ring: Ring | null; at: number[] }>({ ring: null, at: [] });

  const draw = useCallback(() => {
    const { ring, at } = state.current;
    if (!ring) return;
    const span = ring.table[SAMPLES];
    const s = shift.get();
    for (let i = 0; i < at.length; i++) {
      const el = spans.current[i];
      if (!el) continue;
      const t = at[i] + s - TRAVEL;
      if (t < 0 || t > span) {
        if (el.style.visibility !== "hidden") el.style.visibility = "hidden";
        continue;
      }
      const p = place(ring, t);
      el.style.visibility = "visible";
      el.style.transform = `translate(${p.x.toFixed(1)}px,${p.y.toFixed(1)}px) rotate(${p.angle.toFixed(4)}rad) scale(${p.scale.toFixed(4)}) translate(-50%,-50%)`;
    }
  }, [shift]);

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    let alive = true;
    const measure = () => {
      if (!alive) return;
      state.current.ring = makeRing(el.clientWidth, el.clientHeight);
      let acc = 0;
      state.current.at = letters.map((_, i) => {
        const wd = spans.current[i]?.offsetWidth ?? 0;
        const centre = acc + wd / 2;
        acc += wd;
        return centre;
      });
      draw();
    };
    measure();
    document.fonts?.ready.then(measure).catch(() => {});
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => {
      alive = false;
      ro.disconnect();
    };
  }, [letters, draw]);

  useMotionValueEvent(shift, "change", draw);

  return (
    <m.div ref={box} aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden select-none" style={{ color }}>
      {letters.map((ch, i) => (
        <span
          key={i}
          ref={(n) => {
            spans.current[i] = n;
          }}
          className="absolute top-0 left-0 origin-top-left font-medium tracking-[-0.01em] whitespace-pre will-change-transform"
          style={{ fontSize: F, lineHeight: 1, visibility: "hidden" }}
        >
          {ch}
        </span>
      ))}
    </m.div>
  );
}

function Word({ word, progress, range, accent }: { word: string; progress: MotionValue<number>; range: [number, number]; accent: boolean }) {
  const color = useTransform(progress, range, ["#c9d0cb", accent ? "#2a6a4f" : "#14231b"]);
  return <m.span style={{ color }}>{word}</m.span>;
}

function Statement({ progress, className }: { progress: MotionValue<number>; className?: string }) {
  const { pick, t } = useI18n();
  const text = pick(STATEMENT);
  const list = text.split(" ");
  return (
    <div className={className}>
      <p className="flex items-center gap-2 text-[12px] font-semibold tracking-[0.16em] text-(--l-muted) uppercase">
        <span aria-hidden="true" className="size-2 rounded-full bg-(--l-green-2)" />
        {t("Triết lý của Cica", "What Cica believes")}
      </p>
      <p className="mt-4 text-[clamp(1.35rem,2.15vw,2.2rem)] leading-[1.16] font-medium tracking-[-0.035em]">
        <span className="sr-only">{text}</span>
        <span aria-hidden="true">
          {list.map((word, i) => {
            const start = i / list.length;
            return (
              <span key={`${word}-${i}`}>
                <Word word={word} progress={progress} range={[start, Math.min(1, start + 1.6 / list.length)]} accent={word === "Cica"} />
                {i < list.length - 1 ? " " : ""}
              </span>
            );
          })}
        </span>
      </p>
    </div>
  );
}

function Photo({ className, style }: { className?: string; style?: MotionStyle }) {
  return (
    <m.div className={cn("overflow-hidden rounded-[4px] bg-[#ebe6df] shadow-[0_30px_60px_-30px_rgba(20,35,27,0.35)]", className)} style={style}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      {/* centella ("cica") leaves, the plant behind the name */}
      <img src="/landing/cica-leaf.webp" alt="" className="size-full object-cover" loading="lazy" draggable={false} />
    </m.div>
  );
}

export function BrandRing() {
  const { t } = useI18n();
  const reduce = useReducedMotion();
  const ref = useRef<HTMLElement>(null);
  // the whole pass, from entering at the bottom to leaving at the top, moves the line
  const { scrollYProgress: pass } = useScroll({ target: ref, offset: ["start end", "end start"] });
  // the pinned part plays the photo and the statement
  const { scrollYProgress: p } = useScroll({ target: ref, offset: ["start start", "end end"] });

  const moving = useTransform(pass, [0, 1], [0, TRAVEL]);
  const still = useMotionValue(TRAVEL / 2);
  const done = useMotionValue(1);
  const shift = reduce ? still : moving;
  const ink = useTransform(pass, [0.08, 0.32], ["#dfe4e0", "#14231b"]);
  const photo = useTransform(p, [0.02, 0.26], [0, 1]);
  const photoScale = useTransform(p, [0.02, 0.5], [0.82, 1]);
  const photoY = useTransform(p, [0, 1], [30, -30]);
  const words = useTransform(p, [0.2, 0.82], [0, 1]);
  const lift = useTransform(p, [0.12, 0.3], [24, 0]);
  const shown = useTransform(p, [0.12, 0.3], [0, 1]);

  return (
    <section id="philosophy" ref={ref} aria-labelledby="philosophy-title" className={cn("relative", reduce ? "h-svh" : "h-[260svh]")}>
      <h2 id="philosophy-title" className="sr-only">
        {t("Triết lý", "Philosophy")}
      </h2>
      <div className="sticky top-0 h-svh overflow-hidden">
        <RingLine shift={shift} color={reduce ? "var(--l-ink)" : ink} />

        <Photo
          className="absolute top-[22%] left-1/2 aspect-[480/540] w-[min(46vw,40svh)] -translate-x-1/2 lg:top-[24%] lg:left-[45%] lg:w-[clamp(200px,17vw,300px)]"
          style={reduce ? undefined : { opacity: photo, scale: photoScale, y: photoY }}
        />

        {/* on phones the ring runs behind the statement, so it sits on frosted glass there */}
        <m.div
          className="absolute inset-x-3 bottom-[4svh] rounded-[22px] bg-(--l-bg)/80 p-5 backdrop-blur-md sm:inset-x-8 lg:inset-x-auto lg:top-[50%] lg:bottom-auto lg:left-[60%] lg:w-[min(34vw,520px)] lg:rounded-none lg:bg-transparent lg:p-0 lg:backdrop-blur-none"
          style={reduce ? undefined : { opacity: shown, y: lift }}
        >
          <Statement progress={reduce ? done : words} />
        </m.div>
      </div>
    </section>
  );
}
