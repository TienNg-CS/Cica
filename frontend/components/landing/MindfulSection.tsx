"use client";

// "AI guidance" split: Cica on the left with three habit labels, the explanation on the right.
// Scrolling drives Cica's twirl: she turns away, walks round and ends facing you, smiling, as
// "Mindful skincare" sharpens in. On large screens the section pins while this plays: a line draws
// down the right panel and the habit labels light up one by one. Scrolling back reverses it.

import { useScroll, useTransform, type MotionValue } from "motion/react";
import { useRef } from "react";

import { m } from "@/components/motion";
import { useI18n, type Text } from "@/lib/i18n";

import { BlurLetters, useMediaQuery } from "./anim";
import { CICA_TURN_FRAMES, CicaTurn } from "./CicaTurn";

const LABELS: { text: Text; left: string; top: string; at: number }[] = [
  { text: { vi: "Ngủ đủ giấc", en: "Sleep well" }, left: "20%", top: "26%", at: 0.12 },
  { text: { vi: "Uống đủ nước", en: "Hydrate" }, left: "80%", top: "46%", at: 0.36 },
  { text: { vi: "Bớt căng thẳng", en: "Less stress" }, left: "21%", top: "70%", at: 0.58 },
];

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

function Panels({ pinned }: { pinned: boolean }) {
  const { t } = useI18n();
  const ref = useRef<HTMLElement>(null);
  const { scrollYProgress } = useScroll({
    target: ref,
    offset: pinned ? ["start start", "end end"] : ["start 0.7", "end 0.8"],
  });
  const line = useTransform(scrollYProgress, [0.05, 0.72], [0, 1]);
  const arrow = useTransform(scrollYProgress, [0.66, 0.74], [0, 1]);
  const late = useTransform(scrollYProgress, [0.72, 0.86], [0, 1]);
  const lateBlur = useTransform(scrollYProgress, [0.72, 0.86], ["blur(10px)", "blur(0px)"]);
  const lateY = useTransform(scrollYProgress, [0.72, 0.86], [16, 0]);
  // Pinned: the twirl ends just before "Mindful skincare" comes in. Stacked (phones): it ends
  // while Cica's panel is still fully on screen, and the habit labels keep pace.
  const pace = pinned ? 1 : 0.62;
  const frame = useTransform(scrollYProgress, pinned ? [0.03, 0.7] : [0, 0.44], [0, CICA_TURN_FRAMES - 1]);
  const cicaY = useTransform(scrollYProgress, [0, 1], ["3%", "-3%"]);

  return (
    <section id="ai" ref={ref} aria-labelledby="ai-title" className={pinned ? "relative h-[230svh] scroll-mt-0" : "relative scroll-mt-16"}>
      <div className={pinned ? "sticky top-0 grid h-svh grid-cols-2 gap-2 p-2" : "grid gap-2 p-2"}>
        {/* Cica twirling */}
        <div className="relative isolate h-[70svh] overflow-hidden rounded-[28px] bg-[linear-gradient(160deg,#cfe9dc_0%,#e7f4ed_55%,#f2efe2_100%)] lg:h-auto">
          <div
            aria-hidden="true"
            className="absolute top-[8%] left-1/2 -z-10 aspect-square w-[85%] -translate-x-1/2 rounded-full bg-[radial-gradient(closest-side,rgba(255,255,255,0.8),rgba(255,255,255,0))]"
          />
          <m.div className="absolute inset-x-[6%] top-[15%] bottom-[5%] flex justify-center lg:top-[16%]" style={{ y: cicaY }}>
            <CicaTurn
              frame={frame}
              label={t("Cica xoay một vòng rồi quay lại mỉm cười", "Cica twirls round and turns back with a smile")}
              className="size-full"
            />
          </m.div>
          {LABELS.map((label) => (
            <HabitLabel key={label.text.en} progress={scrollYProgress} label={label} pace={pace} />
          ))}
        </div>

        {/* text panel */}
        <div className="relative flex flex-col items-center overflow-hidden rounded-[28px] bg-[linear-gradient(180deg,#d9efe4_0%,#eaf5ef_45%,var(--l-bg)_100%)] px-6 pt-14 pb-12 text-center sm:px-12 lg:pt-[9svh] lg:pb-[7svh]">
          <h2 id="ai-title" className="text-[clamp(2.2rem,4vw,3.6rem)] leading-none font-semibold tracking-[-0.05em] text-(--l-ink)">
            <BlurLetters text={t("Trợ lý AI", "AI guidance")} inView stagger={0.04} />
          </h2>
          <p className="mt-5 max-w-[30rem] text-[15px] leading-relaxed text-(--l-ink-2)">
            {t(
              "Trợ lý không hứa hẹn làn da hoàn hảo. Nó đọc hồ sơ da của bạn, tra trong kho kiến thức có nguồn rõ ràng, rồi gợi ý từng bước vừa đủ.",
              "The assistant doesn't promise perfect skin. It reads your skin profile, looks things up in a sourced knowledge base, and suggests just the steps you need.",
            )}
          </p>

          <div aria-hidden="true" className="relative my-8 flex w-6 flex-1 justify-center lg:my-[5svh] min-h-40">
            <span className="absolute inset-y-0 w-px bg-(--l-green)/10" />
            <m.span className="absolute inset-y-0 w-px origin-top bg-gradient-to-b from-[#bfe1d0] via-[#6fb393] to-(--l-green-2)" style={{ scaleY: line }} />
            <m.svg viewBox="0 0 24 24" className="absolute -bottom-1 size-5 text-(--l-green-2)" style={{ opacity: arrow }} fill="none" stroke="currentColor" strokeWidth="1.5">
              <path d="M6 13l6 6 6-6" strokeLinecap="round" strokeLinejoin="round" />
            </m.svg>
          </div>

          <m.div style={{ opacity: late, filter: lateBlur, y: lateY }}>
            <h3 className="text-[clamp(2rem,3.6vw,3.2rem)] leading-none font-semibold tracking-[-0.05em] text-(--l-ink)">
              {t("Chăm da tỉnh thức", "Mindful skincare")}
            </h3>
            <p className="mx-auto mt-4 max-w-[28rem] text-[15px] leading-relaxed text-(--l-ink-2)">
              {t(
                "Không cần mười bước. Chỉ cần đúng bước, đều đặn, và hiểu vì sao mình dùng nó.",
                "You don't need ten steps. Just the right ones, done consistently, knowing why each one is there.",
              )}
            </p>
          </m.div>
        </div>
      </div>
    </section>
  );
}

export function MindfulSection() {
  const wide = useMediaQuery("(min-width: 1024px)");
  // Remount when the layout switches so the scroll tracking uses the right offsets.
  return <Panels key={wide ? "pinned" : "stacked"} pinned={wide} />;
}
