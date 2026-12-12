"use client";

// "AI guidance", laid out like the reference's hero: on the left the qualities as tags, a short
// promise, a link to the assistant and a large two-type headline; on the right Cica, twirling as
// you scroll, with three habit labels and a card with the knowledge base's real size. On large
// screens the section pins while the twirl plays: she turns away, walks round and ends facing you,
// eyes open and smiling. Scrolling back reverses it.

import { ArrowDownIcon, ArrowRightIcon, BookOpenCheckIcon, PlusIcon } from "lucide-react";
import { useScroll, useTransform, type MotionStyle, type MotionValue } from "motion/react";
import Link from "next/link";
import { useRef } from "react";

import { m } from "@/components/motion";
import { useI18n, type Text } from "@/lib/i18n";
import { cn } from "@/lib/utils";

import { BlurIn, BlurLetters, EASE_OUT, useMediaQuery } from "./anim";
import { CICA_TURN_FRAMES, CicaTurn } from "./CicaTurn";

const LABELS: { text: Text; left: string; top: string; at: number }[] = [
  { text: { vi: "Ngủ đủ giấc", en: "Sleep well" }, left: "22%", top: "24%", at: 0.12 },
  { text: { vi: "Uống đủ nước", en: "Hydrate" }, left: "79%", top: "40%", at: 0.36 },
  { text: { vi: "Bớt căng thẳng", en: "Less stress" }, left: "20%", top: "60%", at: 0.58 },
];

const TAGS: { text: Text; lime?: boolean }[] = [
  { text: { vi: "Có nguồn rõ ràng", en: "Sourced" } },
  { text: { vi: "Hiểu hồ sơ da", en: "Knows your profile" }, lime: true },
  { text: { vi: "Dễ hiểu", en: "Plain-spoken" } },
];

/** Headline lines: serif, sans, serif, like the reference. */
const TITLE: { text: Text; serif: boolean }[] = [
  { text: { vi: "Trợ lý AI", en: "AI guidance" }, serif: true },
  { text: { vi: "hiểu làn da", en: "that knows" }, serif: false },
  { text: { vi: "của bạn", en: "your skin" }, serif: true },
];

/** From the project's knowledge base (backend/app/ai/data), the same figure as the hero's. */
const DOCS = 28;

function HabitLabel({ progress, label, pace }: { progress: MotionValue<number>; label: (typeof LABELS)[number]; pace: number }) {
  const { pick } = useI18n();
  const at = label.at * pace;
  const opacity = useTransform(progress, [at, at + 0.1 * pace], [0, 1]);
  const y = useTransform(progress, [at, at + 0.1 * pace], [10, 0]);
  const ring = useTransform(progress, [at, at + 0.1 * pace], [0.4, 1]);
  return (
    <m.div className="absolute flex -translate-x-1/2 flex-col items-center gap-2" style={{ left: label.left, top: label.top, opacity, y }}>
      <m.span className="relative grid size-3 place-items-center" style={{ scale: ring }}>
        <span className="absolute inset-[-6px] animate-ping rounded-full bg-white/60 [animation-duration:2.4s]" />
        <span className="size-3 rounded-full bg-white shadow-[0_0_0_4px_rgba(255,255,255,0.35)]" />
      </m.span>
      <span className="rounded-full bg-(--l-green)/70 px-2.5 py-1 text-[11px] font-semibold tracking-[0.08em] whitespace-nowrap text-white uppercase backdrop-blur-sm">
        {pick(label.text)}
      </span>
    </m.div>
  );
}

function Tags() {
  const { pick, t } = useI18n();
  return (
    <ul className="grid w-fit gap-1.5" aria-label={t("Trợ lý AI của Cica", "Cica's assistant")}>
      {TAGS.map((tag, i) => (
        <m.li
          key={tag.text.en}
          className={cn("flex items-center", tag.lime && "ml-7 flex-row-reverse justify-end")}
          initial={{ opacity: 0, x: -14 }}
          whileInView={{ opacity: 1, x: 0 }}
          viewport={{ once: true, amount: 0.8 }}
          transition={{ duration: 0.6, ease: EASE_OUT, delay: 0.1 + i * 0.1 }}
        >
          <span
            className={cn(
              "rounded-full border px-3.5 py-1.5 text-[14px] leading-none font-medium whitespace-nowrap",
              tag.lime ? "border-(--l-ink)/25 bg-(--l-lime)" : "border-(--l-ink)/70",
            )}
          >
            {pick(tag.text)}
          </span>
          <span aria-hidden="true" className="grid size-[31px] shrink-0 place-items-center rounded-full border border-(--l-ink)/70">
            <PlusIcon className="size-4" strokeWidth={1.4} />
          </span>
        </m.li>
      ))}
    </ul>
  );
}

function Sparkle() {
  return (
    <svg viewBox="0 0 40 40" className="size-[58%]" aria-hidden="true">
      {Array.from({ length: 12 }, (_, i) => (
        <rect key={i} x="18.6" y="3" width="2.8" height="14" rx="1.4" fill="#fff" transform={`rotate(${i * 30} 20 20)`} />
      ))}
    </svg>
  );
}

function AskLink({ className }: { className?: string }) {
  const { t } = useI18n();
  return (
    <Link
      href="/ai"
      className={cn(
        "group inline-flex h-12 items-center gap-2.5 rounded-full bg-(--l-ink) px-6 text-[15px] font-medium text-white outline-none transition-colors duration-300 hover:bg-(--l-green) focus-visible:ring-3 focus-visible:ring-(--l-green)/40",
        className,
      )}
    >
      {t("Hỏi Cica ngay", "Ask Cica")}
      <ArrowRightIcon className="size-4 transition-transform duration-300 group-hover:translate-x-0.5" />
    </Link>
  );
}

function Copy({ className }: { className?: string }) {
  const { t, pick } = useI18n();
  return (
    <div className={cn("flex flex-col", className)}>
      <div className="flex flex-wrap items-start justify-between gap-x-10 gap-y-8">
        <Tags />
        <BlurIn className="max-w-[19rem]" delay={0.15}>
          <span aria-hidden="true" className="flex gap-1">
            <span className="size-1.5 rounded-full bg-(--l-lime) ring-1 ring-(--l-ink)/10" />
            <span className="size-1.5 rounded-full bg-(--l-faint)" />
            <span className="size-1.5 rounded-full bg-(--l-faint)" />
          </span>
          <p className="mt-3 text-[15px] leading-[1.45] text-(--l-ink-2)">
            {t(
              "Trợ lý không hứa hẹn làn da hoàn hảo. Nó đọc hồ sơ da của bạn, tra trong kho kiến thức có nguồn rõ ràng, rồi gợi ý từng bước vừa đủ.",
              "The assistant doesn't promise perfect skin. It reads your skin profile, looks things up in a sourced knowledge base, and suggests just the steps you need.",
            )}
          </p>
        </BlurIn>
      </div>

      <div className="mt-auto pt-12">
        <div className="flex items-center justify-between gap-6">
          <span aria-hidden="true" className="flex">
            <span className="size-[clamp(52px,9svh,76px)] overflow-hidden rounded-full">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/landing/leaves-1200.webp" alt="" className="size-full scale-150 object-cover" loading="lazy" />
            </span>
            <span className="-ml-3 grid size-[clamp(52px,9svh,76px)] place-items-center rounded-full bg-(--l-lime)">
              <Sparkle />
            </span>
          </span>
          <AskLink />
        </div>
        <h2 id="ai-title" className="mt-[4svh] text-[clamp(2.7rem,5.4vw,5.9rem)] leading-[1.04] tracking-[-0.03em] uppercase">
          {TITLE.map((line, i) => (
            <span key={line.text.en} className="block">
              <BlurLetters
                text={pick(line.text)}
                inView
                delay={0.1 + i * 0.14}
                stagger={0.03}
                className={line.serif ? "font-[family-name:var(--l-serif)] font-light" : "font-medium tracking-[-0.045em]"}
              />
            </span>
          ))}
        </h2>
      </div>
    </div>
  );
}

function DocsCard({ style, className }: { style?: MotionStyle; className?: string }) {
  const { t, locale } = useI18n();
  return (
    <m.div className={cn("w-[min(300px,80vw)] rounded-[22px] bg-white p-3 shadow-[0_24px_60px_-30px_rgba(20,35,27,0.45)]", className)} style={style}>
      <div className="relative h-[76px] overflow-hidden rounded-[14px] bg-[linear-gradient(135deg,#cfe9dc,#e1ffaf)]">
        <span aria-hidden="true" className="absolute top-2.5 left-3 flex gap-1">
          <span className="size-1.5 rounded-full bg-(--l-lime) ring-1 ring-(--l-ink)/10" />
          <span className="size-1.5 rounded-full bg-white" />
          <span className="size-1.5 rounded-full bg-white" />
        </span>
        <BookOpenCheckIcon aria-hidden="true" className="absolute top-2.5 right-3 size-5 text-(--l-green)" strokeWidth={1.5} />
        <span aria-hidden="true" className="absolute right-3 bottom-2.5 left-3 grid grid-cols-6 gap-1">
          {Array.from({ length: 12 }, (_, i) => (
            <span key={i} className="h-1.5 rounded-full bg-white/70" style={{ opacity: 0.45 + ((i * 7) % 5) / 10 }} />
          ))}
        </span>
      </div>
      <div className="mt-3 flex items-center justify-between px-1">
        <span className="rounded-full border border-(--l-ink)/60 px-3 py-1 text-[12px] font-medium">{t("Vì sao tin được", "Why trust it")}</span>
        <span className="font-[family-name:var(--l-serif)] text-[3.2rem] leading-none font-light tracking-[-0.03em]">
          {new Intl.NumberFormat(locale).format(DOCS)}
        </span>
      </div>
      <p className="mt-2 px-1 pb-1 text-[13px] leading-snug text-(--l-ink-2)">
        {t(
          "tài liệu có nguồn trong kho kiến thức, để mỗi câu trả lời đều có căn cứ.",
          "sourced documents in the knowledge base, so every answer has something behind it.",
        )}
      </p>
    </m.div>
  );
}

function CicaPanel({ progress, pinned, className }: { progress: MotionValue<number>; pinned: boolean; className?: string }) {
  const { t } = useI18n();
  // Pinned: the twirl ends before the card comes in. Stacked (phones): it ends while Cica's panel
  // is still fully on screen, and the habit labels keep pace.
  const pace = pinned ? 1 : 0.62;
  const frame = useTransform(progress, pinned ? [0.03, 0.7] : [0, 0.44], [0, CICA_TURN_FRAMES - 1]);
  const cicaY = useTransform(progress, [0, 1], ["3%", "-3%"]);
  const card = useTransform(progress, [0.68, 0.8], [0, 1]);
  const cardY = useTransform(card, [0, 1], [40, 0]);
  return (
    <div className={cn("relative isolate overflow-hidden bg-[linear-gradient(160deg,#cfe9dc_0%,#e7f4ed_55%,#f2efe2_100%)]", className)}>
      <div
        aria-hidden="true"
        className="absolute top-[8%] left-1/2 -z-10 aspect-square w-[85%] -translate-x-1/2 rounded-full bg-[radial-gradient(closest-side,rgba(255,255,255,0.8),rgba(255,255,255,0))]"
      />
      <m.div className="absolute inset-x-[8%] top-[12%] bottom-[4%] flex justify-center" style={{ y: cicaY }}>
        <CicaTurn frame={frame} label={t("Cica xoay một vòng rồi quay lại mỉm cười", "Cica twirls round and turns back with a smile")} className="size-full" />
      </m.div>
      {LABELS.map((label) => (
        <HabitLabel key={label.text.en} progress={progress} label={label} pace={pace} />
      ))}
      {/* on phones the card would cover Cica, so it follows the panel instead */}
      {pinned && <DocsCard className="absolute right-[4%] bottom-[5%]" style={{ opacity: card, y: cardY }} />}
    </div>
  );
}

function Pinned() {
  const { t } = useI18n();
  const ref = useRef<HTMLElement>(null);
  const { scrollYProgress } = useScroll({ target: ref, offset: ["start start", "end end"] });
  return (
    <section id="ai" ref={ref} aria-labelledby="ai-title" className="relative h-[240svh] scroll-mt-0">
      <div className="sticky top-0 grid h-svh grid-cols-2">
        <Copy className="h-full px-[3.4vw] pt-[calc(64px+5svh)] pb-[6svh]" />
        <CicaPanel progress={scrollYProgress} pinned className="h-full" />
        <a
          href="#contact"
          aria-label={t("Xuống phần liên hệ", "Down to contact")}
          className="absolute bottom-0 left-1/2 flex h-[78px] w-[156px] -translate-x-1/2 justify-center rounded-t-full border border-b-0 border-(--l-ink)/80 bg-(--l-bg) pt-5 outline-none transition-colors hover:bg-white focus-visible:ring-3 focus-visible:ring-(--l-green)/40"
        >
          <ArrowDownIcon className="size-7" strokeWidth={1.2} />
        </a>
      </div>
    </section>
  );
}

function Stacked() {
  const ref = useRef<HTMLElement>(null);
  const { scrollYProgress } = useScroll({ target: ref, offset: ["start 0.2", "end 0.8"] });
  return (
    <section id="ai" ref={ref} aria-labelledby="ai-title" className="relative scroll-mt-16">
      <Copy className="px-5 pt-20 pb-10 sm:px-8" />
      <CicaPanel progress={scrollYProgress} pinned={false} className="mx-2 h-[78svh] rounded-[28px]" />
      <BlurIn className="flex justify-center px-5 pt-5 pb-14">
        <DocsCard />
      </BlurIn>
    </section>
  );
}

export function MindfulSection() {
  const wide = useMediaQuery("(min-width: 1024px)");
  return wide ? <Pinned /> : <Stacked />;
}
