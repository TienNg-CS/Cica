"use client";

// "What Cica does", after the reference: a two-tone headline over dark monstera leaves and the six
// tools on a ring of cards. The band pins while you scroll; the ring turns one card at a time,
// settling on each, and the counter on the left follows. The cards arrive frosted and turn solid
// as the band slides in. Every card opens its tool; tabbing to a card turns the ring to it.
// With reduced motion the cards simply sit in a grid.

import { ScanBarcodeIcon } from "lucide-react";
import {
  useMotionTemplate,
  useMotionValueEvent,
  useReducedMotion,
  useScroll,
  useSpring,
  useTransform,
  type MotionValue,
} from "motion/react";
import Link from "next/link";
import { useRef, useState, type FocusEvent } from "react";

import { m } from "@/components/motion";
import { useI18n, type Text } from "@/lib/i18n";

import { BlurLetters } from "./anim";
import { ServiceArt, type ArtKind } from "./ServiceArt";
import { StartButton } from "./StartButton";

const SERVICES: { href: string; art: ArtKind; title: Text; text: Text }[] = [
  {
    href: "/quiz",
    art: "quiz",
    title: { vi: "Quiz làn da", en: "Skin quiz" },
    text: {
      vi: "Trả lời vài câu ngắn để Cica dựng hồ sơ da: loại da, độ nhạy cảm và điều bạn muốn cải thiện.",
      en: "Answer a few short questions and Cica builds your skin profile: type, sensitivity and goals.",
    },
  },
  {
    href: "/products",
    art: "catalog",
    title: { vi: "Kho sản phẩm", en: "Product catalog" },
    text: {
      vi: "Tìm sản phẩm có bán ở Việt Nam, xem hoạt chất, giá và lọc theo đúng hồ sơ da của bạn.",
      en: "Find products sold in Vietnam, see their actives and prices, and filter by your skin profile.",
    },
  },
  {
    href: "/products",
    art: "label",
    title: { vi: "Đọc nhãn bằng AI", en: "Label reading" },
    text: {
      vi: "Sản phẩm chưa có trong kho? Chụp nhãn, AI điền bảng thành phần giúp bạn.",
      en: "Product not in the catalog? Photograph its label and AI fills in the ingredients for you.",
    },
  },
  {
    href: "/builder",
    art: "builder",
    title: { vi: "Dựng routine", en: "Routine builder" },
    text: {
      vi: "Kéo thả sản phẩm vào buổi sáng và buổi tối, xếp từng bước theo đúng thứ tự.",
      en: "Drag products into morning and evening and put each step in the right order.",
    },
  },
  {
    href: "/builder",
    art: "score",
    title: { vi: "Chấm điểm routine", en: "Routine score" },
    text: {
      vi: "Điểm 0–100 theo 7 tiêu chí: hợp da, kích ứng, xung đột, đủ bước, mối lo, thứ tự và ngân sách.",
      en: "A 0–100 score on seven criteria: skin fit, irritation, conflicts, completeness, concerns, order and budget.",
    },
  },
  {
    href: "/builder",
    art: "clash",
    title: { vi: "Hoạt chất xung đột", en: "Clashing actives" },
    text: {
      vi: "Đối chiếu 1.485 cặp hoạt chất và báo ngay khi hai sản phẩm không nên dùng cùng nhau.",
      en: "Checks 1,485 ingredient pairs and warns when two products shouldn't be used together.",
    },
  },
  {
    href: "/builder",
    art: "week",
    title: { vi: "Lịch tuần", en: "Weekly plan" },
    text: {
      vi: "Xếp retinoid, tẩy da chết và đêm nghỉ xen kẽ để da không bị quá tải.",
      en: "Spreads retinoids, exfoliants and rest nights across the week so your skin isn't overloaded.",
    },
  },
  {
    href: "/ai",
    art: "ai",
    title: { vi: "Trợ lý AI", en: "AI assistant" },
    text: {
      vi: "Hỏi bất cứ điều gì về da. Câu trả lời lấy từ tài liệu có nguồn, không đoán mò.",
      en: "Ask anything about skin. Answers come from sourced documents, not guesses.",
    },
  },
];

const N = SERVICES.length;
/** Eight cards close the ring at 45° apart, so the side cards still show most of their face. */
const STEP = 360 / N;

/** Headline words; the serif ones are lime, like the reference's "beauty" and "brainpower". */
const HEADLINE: { text: Text; serif?: boolean }[][] = [
  [{ text: { vi: "Khi", en: "Where" } }, { text: { vi: "làn da", en: "skincare" }, serif: true }, { text: { vi: "gặp", en: "meets" } }],
  [{ text: { vi: "khoa học", en: "science" }, serif: true }],
];

/** Scroll (0..1) to ring position (0..N-1): the ring rests on each card before turning on. */
function settle(p: number) {
  const x = Math.min(Math.max(p, 0), 1) * (N - 1);
  const i = Math.min(Math.floor(x), N - 2);
  const f = Math.min(Math.max((x - i - 0.2) / 0.6, 0), 1);
  return i + f * f * (3 - 2 * f);
}

const two = (n: number) => String(n).padStart(2, "0");

function Headline() {
  const { pick } = useI18n();
  let delay = 0;
  return (
    <h2 id="services-title" className="text-center text-[clamp(2rem,4.3vw,4.3rem)] leading-[1.04] font-normal tracking-[-0.01em] text-white uppercase">
      {HEADLINE.map((line, l) => (
        <span key={l} className="block">
          {line.map((word, w) => {
            const text = pick(word.text);
            const d = delay;
            delay += 0.08 + text.length * 0.02;
            return (
              <span key={w}>
                <BlurLetters
                  text={text}
                  inView
                  delay={d}
                  stagger={0.022}
                  className={word.serif ? "font-[family-name:var(--l-serif)] font-light text-(--l-lime)" : undefined}
                />
                {w < line.length - 1 ? " " : ""}
              </span>
            );
          })}
        </span>
      ))}
    </h2>
  );
}

/** One card on the ring: content in front, a plain grey back. */
function Card({
  service,
  index,
  glass,
  content,
  onKeyFocus,
}: {
  service: (typeof SERVICES)[number];
  index: number;
  glass?: MotionValue<number>;
  content?: MotionValue<number>;
  onKeyFocus?: (index: number) => void;
}) {
  const { t, pick } = useI18n();
  const focus = (e: FocusEvent<HTMLAnchorElement>) => {
    if (onKeyFocus && e.currentTarget.matches(":focus-visible")) onKeyFocus(index);
  };
  return (
    <>
      <Link
        href={service.href}
        onFocus={focus}
        className="absolute inset-0 isolate rounded-[18px] outline-none [backface-visibility:hidden] focus-visible:ring-3 focus-visible:ring-(--l-lime)"
      >
        <m.span aria-hidden="true" className="absolute inset-0 -z-10 rounded-[18px] bg-white" style={glass ? { opacity: glass } : undefined} />
        <span aria-hidden="true" className="absolute inset-0 -z-10 rounded-[18px] border border-white/60" />
        {/* the card's own width drives every size inside it (cqw) */}
        <span className="@container absolute inset-0 block">
        <m.span className="flex size-full flex-col p-[3.6cqw]" style={content ? { opacity: content } : undefined}>
          <span className="relative block aspect-[1.36] overflow-hidden rounded-[12px] bg-[#eceee9]">
            <ServiceArt kind={service.art} />
            <span aria-hidden="true" className="absolute top-[5cqw] right-[5cqw] grid size-[11cqw] place-items-center rounded-full bg-white/95 text-(--l-ink) shadow-[0_2px_10px_-4px_rgba(0,0,0,0.35)]">
              <ScanBarcodeIcon className="size-[5.6cqw]" strokeWidth={1.6} />
            </span>
          </span>
          <span className="mt-[5cqw] px-[1.5cqw] text-[length:7.2cqw] leading-[1.22] font-medium tracking-[-0.01em] text-(--l-green)">
            <span className="bg-(--l-lime) px-[1cqw] [box-decoration-break:clone]">{pick(service.title)}</span>
          </span>
          <span className="mt-[3cqw] line-clamp-4 px-[1.5cqw] text-[length:4.7cqw] leading-[1.42] text-(--l-ink-2)">{pick(service.text)}</span>
          <span className="mt-auto flex items-center justify-between px-[1.5cqw] pt-[3cqw]">
            <span className="text-[length:4.4cqw] font-medium tabular-nums text-(--l-ink)">
              {two(index + 1)}
              <span className="text-(--l-faint)">/{two(N)}</span>
            </span>
            <span className="rounded-full border border-(--l-ink)/75 px-[4.4cqw] py-[1.3cqw] text-[length:4.4cqw] font-medium text-(--l-ink) transition-colors duration-300 group-hover:bg-(--l-ink) group-hover:text-white">
              {t("Mở", "Open")}
            </span>
          </span>
        </m.span>
        </span>
      </Link>
      <span aria-hidden="true" className="absolute inset-0 rounded-[18px] bg-[#d6d8d3] [backface-visibility:hidden] [transform:rotateY(180deg)]" />
    </>
  );
}

function Sparkle({ className, rotate }: { className?: string; rotate?: MotionValue<number> }) {
  return (
    <m.svg viewBox="0 0 40 40" className={className} style={rotate ? { rotate } : undefined} aria-hidden="true">
      {Array.from({ length: 8 }, (_, i) => (
        <rect key={i} x="18.6" y="1" width="2.8" height="18" rx="1.4" fill="currentColor" transform={`rotate(${i * 22.5} 20 20)`} />
      ))}
    </m.svg>
  );
}

function Backdrop({ scale }: { scale?: MotionValue<number> }) {
  return (
    <m.div aria-hidden="true" className="absolute inset-0 -z-10" style={scale ? { scale } : undefined}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src="/landing/leaves-1200.webp"
        srcSet="/landing/leaves-1200.webp 1200w, /landing/leaves-2400.webp 2400w"
        sizes="100vw"
        alt=""
        className="size-full object-cover"
        loading="lazy"
        decoding="async"
        draggable={false}
      />
    </m.div>
  );
}

function Pinned() {
  const { t } = useI18n();
  const ref = useRef<HTMLElement>(null);
  const [active, setActive] = useState(0);

  const { scrollYProgress } = useScroll({ target: ref, offset: ["start start", "end end"] });
  const { scrollYProgress: enter } = useScroll({ target: ref, offset: ["start end", "start start"] });

  const settled = useTransform(scrollYProgress, settle);
  const ring = useSpring(settled, { stiffness: 140, damping: 26, mass: 0.5 });
  const angle = useTransform(ring, (v) => -v * STEP);
  const tilt = useTransform(enter, [0.3, 1], [-16, -7]);
  const rise = useTransform(enter, [0.3, 1], [90, 0]);
  const transform = useMotionTemplate`translateY(${rise}px) translateZ(calc(var(--r) * -1)) rotateX(${tilt}deg) rotateY(${angle}deg)`;
  // frosted while the band slides in, solid once it is in place
  const glass = useTransform(enter, [0.55, 0.98], [0.2, 1]);
  const content = useTransform(enter, [0.55, 0.98], [0.3, 1]);
  const zoom = useTransform(scrollYProgress, [0, 1], [1.08, 1]);
  const spin = useTransform(scrollYProgress, [0, 1], [0, 180]);

  useMotionValueEvent(settled, "change", (v) => setActive(Math.round(v)));

  // Keyboard: focusing a card scrolls the page to where the ring faces it.
  const goTo = (index: number) => {
    const el = ref.current;
    if (!el) return;
    const top = el.getBoundingClientRect().top + window.scrollY;
    const range = el.offsetHeight - window.innerHeight;
    window.scrollTo({ top: top + (index / (N - 1)) * range, behavior: "smooth" });
  };

  return (
    <section id="features" ref={ref} aria-labelledby="services-title" data-nav="dark" className="relative h-[340svh]">
      <div className="sticky top-0 isolate flex h-svh flex-col items-center overflow-hidden bg-[#0b1d12] px-5 pt-[max(84px,12svh)] pb-[4svh]">
        <Backdrop scale={zoom} />
        <Headline />

        <div
          className="relative mt-[max(24px,4.5svh)] w-(--w) shrink-0 [--h:calc(var(--w)*1.46)] [--r:calc(var(--w)*1.25)] [--w:clamp(180px,min(56vw,34svh),300px)] sm:[--w:clamp(200px,min(21vw,34svh),330px)]"
          style={{ height: "var(--h)", perspective: "calc(var(--w) * 7)", perspectiveOrigin: "50% 35%" }}
        >
          <m.ul className="absolute inset-0 [transform-style:preserve-3d]" style={{ transform }}>
            {SERVICES.map((s, i) => (
              <li
                key={s.art}
                className="group absolute inset-0 [transform-style:preserve-3d]"
                style={{ transform: `rotateY(${i * STEP}deg) translateZ(var(--r))` }}
              >
                <Card service={s} index={i} glass={glass} content={content} onKeyFocus={goTo} />
              </li>
            ))}
          </m.ul>
        </div>

        <div className="mt-auto pt-[3svh]">
          <StartButton tone="lime" to="/builder" className="h-11 px-5">
            {t("Dùng thử miễn phí", "Try it free")}
          </StartButton>
        </div>

        {/* counter and progress rail, as in the reference */}
        <div aria-hidden="true" className="absolute top-1/2 left-4 hidden -translate-y-1/2 flex-col items-center gap-3 text-[13px] tabular-nums sm:flex lg:left-8">
          <span className="font-medium text-white">{two(active + 1)}</span>
          <span className="relative h-[26svh] w-px bg-[repeating-linear-gradient(to_bottom,rgba(255,255,255,0.4)_0_4px,transparent_4px_8px)]">
            <m.span className="absolute inset-0 origin-top bg-white" style={{ scaleY: scrollYProgress }} />
          </span>
          <span className="text-white/50">{two(N)}</span>
        </div>
        <Sparkle className="absolute bottom-[4svh] left-5 size-7 text-white lg:left-8 lg:size-8" rotate={spin} />
      </div>
    </section>
  );
}

/** Reduced motion: the same cards, still, in a grid over the leaves. */
function Still() {
  const { t } = useI18n();
  return (
    <section id="features" aria-labelledby="services-title" data-nav="dark" className="relative isolate overflow-hidden bg-[#0b1d12] px-5 pt-28 pb-16 sm:px-8">
      <Backdrop />
      <Headline />
      <ul className="mx-auto mt-12 grid max-w-[1200px] gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {SERVICES.map((s, i) => (
          <li key={s.art} className="group relative aspect-[1/1.46]">
            <Card service={s} index={i} />
          </li>
        ))}
      </ul>
      <div className="mt-10 text-center">
        <StartButton tone="lime" to="/builder" className="h-11 px-5">
          {t("Dùng thử miễn phí", "Try it free")}
        </StartButton>
      </div>
    </section>
  );
}

export function Services() {
  const reduce = useReducedMotion();
  return reduce ? <Still /> : <Pinned />;
}

