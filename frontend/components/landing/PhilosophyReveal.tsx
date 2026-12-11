"use client";

// Big statement whose words darken one by one as you scroll, with feeling chips drifting around.

import { HeartIcon, LeafIcon, SmileIcon, SparklesIcon, StarIcon } from "lucide-react";
import { useScroll, useTransform, type MotionValue } from "motion/react";
import { useRef, type ComponentType } from "react";

import { m } from "@/components/motion";
import { useI18n, type Text } from "@/lib/i18n";
import { cn } from "@/lib/utils";

import { EASE_OUT } from "./anim";

const STATEMENT: Text = {
  vi: "Cica giúp bạn hiểu và chăm sóc làn da theo cách đơn giản hơn. Gợi ý dựa trên kiến thức có nguồn rõ ràng, cho làn da khỏe và rạng rỡ nhất của bạn.",
  en: "Cica helps you understand and care for your skin in a simpler way. Advice grounded in sourced knowledge, for your healthiest, happiest skin.",
};

const CHIPS: {
  text: Text;
  icon: ComponentType<{ className?: string }>;
  color: string;
  className: string;
  rot: number;
  depth: number;
}[] = [
  { text: { vi: "Dịu nhẹ", en: "Gentle" }, icon: LeafIcon, color: "text-[#3f9b7a]", className: "left-[20%] top-[-17%]", rot: -3, depth: 1 },
  { text: { vi: "Khỏe mạnh", en: "Healthy" }, icon: HeartIcon, color: "text-[#e2678f]", className: "left-[64%] top-[-21%]", rot: -8, depth: 1.6 },
  { text: { vi: "Tự tin", en: "Confident" }, icon: StarIcon, color: "text-[#5cb46c]", className: "left-[-4%] top-[46%] hidden xl:flex", rot: 0, depth: 0.8 },
  { text: { vi: "Rạng rỡ", en: "Glowing" }, icon: SparklesIcon, color: "text-[#c9a54a]", className: "left-[12%] top-[106%]", rot: 5, depth: 1.3 },
  { text: { vi: "Vui vẻ", en: "Happy" }, icon: SmileIcon, color: "text-[#ee8a4c]", className: "left-[74%] top-[104%] hidden sm:flex", rot: 7, depth: 2 },
];

function Word({ word, progress, range, accent }: { word: string; progress: MotionValue<number>; range: [number, number]; accent: boolean }) {
  const color = useTransform(progress, range, ["#c9d0cb", accent ? "#1c4d38" : "#14231b"]);
  return (
    <m.span style={{ color }} className="inline">
      {word}
    </m.span>
  );
}

function Chip({ chip, progress, index }: { chip: (typeof CHIPS)[number]; progress: MotionValue<number>; index: number }) {
  const { pick } = useI18n();
  const y = useTransform(progress, [0, 1], [50 * chip.depth, -50 * chip.depth]);
  return (
    <m.div aria-hidden="true" className={cn("absolute z-10 flex", chip.className)} style={{ y }}>
      <m.span
        className="landing-drift inline-flex items-center gap-2 rounded-2xl border border-white bg-white/75 px-3.5 py-2 text-[15px] font-medium text-(--l-ink-2) shadow-[0_12px_30px_-14px_rgba(20,35,27,0.25)] backdrop-blur-md sm:text-lg"
        style={{ ["--rot" as string]: `${chip.rot}deg`, animationDelay: `${index * -1.3}s` }}
        initial={{ opacity: 0, scale: 0.6 }}
        whileInView={{ opacity: 1, scale: 1 }}
        viewport={{ once: true, amount: 0.5 }}
        transition={{ duration: 0.7, ease: EASE_OUT, delay: 0.1 + index * 0.12 }}
      >
        <chip.icon className={cn("size-4 sm:size-5", chip.color)} />
        {pick(chip.text)}
      </m.span>
    </m.div>
  );
}

export function PhilosophyReveal() {
  const { pick, t } = useI18n();
  const section = useRef<HTMLElement>(null);
  const para = useRef<HTMLParagraphElement>(null);
  const { scrollYProgress: words } = useScroll({ target: para, offset: ["start 0.85", "end 0.5"] });
  const { scrollYProgress: drift } = useScroll({ target: section, offset: ["start end", "end start"] });
  const text = pick(STATEMENT);
  const list = text.split(" ");

  return (
    <section id="philosophy" ref={section} aria-label={t("Triết lý", "Philosophy")} className="relative scroll-mt-16 px-5 py-[26svh] sm:px-8">
      <div className="relative mx-auto max-w-[1100px]">
        {CHIPS.map((chip, i) => (
          <Chip key={chip.text.en} chip={chip} progress={drift} index={i} />
        ))}
        <p
          ref={para}
          className="relative text-center text-[clamp(1.9rem,4.4vw,4rem)] leading-[1.1] font-medium tracking-[-0.045em]"
        >
          <span className="sr-only">{text}</span>
          <span aria-hidden="true">
            {list.map((word, i) => {
              const start = i / list.length;
              return (
                <span key={`${word}-${i}`}>
                  <Word word={word} progress={words} range={[start, Math.min(1, start + 1.5 / list.length)]} accent={word === "Cica"} />
                  {i < list.length - 1 ? " " : ""}
                </span>
              );
            })}
          </span>
        </p>
      </div>
    </section>
  );
}
