"use client";

// First screen: headline that sharpens in letter by letter, a face being scanned in the middle,
// and the app's real numbers counting up on the right.

import { BookOpenCheckIcon, CalendarDaysIcon, DropletIcon, FlaskConicalIcon, LeafIcon, SparklesIcon } from "lucide-react";
import type { ComponentType } from "react";

import { m } from "@/components/motion";
import { useI18n, type Text } from "@/lib/i18n";

import { BlurIn, BlurLetters, CountUp, EASE_OUT } from "./anim";
import { FaceScanner } from "./FaceScanner";
import { StartButton } from "./StartButton";

// Real figures from the project's data (backend/app/ai/data): 55 actives in the interaction
// matrix (55 x 54 / 2 = 1,485 pairs), 28 sourced knowledge documents, a 7-day routine plan.
const PAIRS = 1485;
const STATS: { value: number; suffix: Text; label: Text; icon: ComponentType<{ className?: string }> }[] = [
  { value: 55, suffix: { vi: "", en: "" }, label: { vi: "hoạt chất được theo dõi", en: "actives tracked" }, icon: FlaskConicalIcon },
  { value: 28, suffix: { vi: "", en: "" }, label: { vi: "tài liệu kiến thức có nguồn", en: "sourced skin guides" }, icon: BookOpenCheckIcon },
  { value: 7, suffix: { vi: " ngày", en: "-day" }, label: { vi: "lịch routine theo tuần", en: "weekly routine plan" }, icon: CalendarDaysIcon },
];

const HEADLINE: Text[] = [
  { vi: "Hiểu làn da,", en: "Know your" },
  { vi: "chọn đúng", en: "skin, find" },
  { vi: "routine", en: "its routine" },
];

export function Hero() {
  const { t, pick, locale } = useI18n();

  return (
    <section id="top" aria-labelledby="hero-title" className="relative isolate overflow-hidden">
      <div className="mx-auto grid min-h-svh max-w-[1440px] grid-cols-1 px-5 pt-20 pb-10 sm:px-8 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,min(44vw,76svh,680px))_minmax(0,0.8fr)] lg:pt-[72px] lg:pb-12">
        {/* left column: trust pill on top, headline at the bottom */}
        <div className="flex flex-col lg:justify-between">
          <m.div
            className="mt-3 inline-flex w-fit items-center gap-2.5 rounded-full border-[1.5px] border-(--l-ink)/80 bg-white/60 py-1 pr-3.5 pl-1 backdrop-blur-sm"
            initial={{ opacity: 0, y: -6, filter: "blur(6px)" }}
            animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
            transition={{ duration: 0.6, ease: EASE_OUT, delay: 0.3 }}
          >
            <span className="flex -space-x-2" aria-hidden="true">
              {[
                { Icon: LeafIcon, bg: "bg-(--l-green) text-white" },
                { Icon: DropletIcon, bg: "bg-(--l-gold) text-(--l-green)" },
                { Icon: SparklesIcon, bg: "bg-(--l-mint) text-(--l-green)" },
              ].map(({ Icon, bg }, i) => (
                <span key={i} className={`grid size-7 place-items-center rounded-full ring-2 ring-(--l-bg) ${bg}`}>
                  <Icon className="size-3.5" />
                </span>
              ))}
            </span>
            <span className="text-[13px] text-(--l-ink-2)">
              {t("Đối chiếu", "Cross-checks")}{" "}
              <CountUp to={PAIRS} locale={locale} delay={0.4} duration={1.8} className="font-semibold text-(--l-ink)" />{" "}
              {t("cặp hoạt chất", "ingredient pairs")}
            </span>
          </m.div>

          <div className="order-last mt-6 lg:order-none lg:mt-0 lg:pb-2">
            <h1 id="hero-title" className="text-[clamp(2.5rem,3.7vw,3.9rem)] leading-[0.98] font-medium tracking-[-0.05em] whitespace-nowrap">
              {HEADLINE.map((line, i) => (
                <span key={line.en} className={i === 0 ? "block text-(--l-ink)" : "block text-(--l-ink-2)"}>
                  <BlurLetters text={pick(line)} delay={0.2 + i * 0.22} />
                </span>
              ))}
            </h1>
            <BlurIn inView={false} delay={1.0} className="mt-6 max-w-[22rem] text-[15px] leading-relaxed text-(--l-ink-2)">
              <p>
                {t(
                  "Cica đọc hồ sơ da, chấm điểm routine và chỉ ra chỗ nên chỉnh cho hợp với bạn.",
                  "Cica reads your skin profile, scores your routine and shows what to adjust for you.",
                )}
              </p>
            </BlurIn>
            <BlurIn inView={false} delay={1.2} className="mt-7">
              <StartButton tone="mint" className="h-12 px-6">
                {t("Bắt đầu ngay", "Get started")}
              </StartButton>
            </BlurIn>
          </div>
        </div>

        {/* centre: the face scan */}
        <div className="relative mx-auto mt-2 w-full max-w-[440px] lg:-mt-10 lg:max-w-none lg:self-end">
          <FaceScanner className="w-full lg:mb-[-6%]" />
        </div>

        {/* right column: real numbers */}
        <ul aria-label={t("Cica bằng con số", "Cica in numbers")} className="mt-6 grid grid-cols-3 gap-3 lg:mt-0 lg:flex lg:flex-col lg:items-end lg:justify-end lg:gap-7 lg:pb-3">
          {STATS.map((s, i) => (
            <m.li
              key={s.label.en}
              className="flex flex-col items-start gap-2 lg:flex-row lg:items-center lg:gap-6"
              initial={{ opacity: 0, x: 12, filter: "blur(6px)" }}
              animate={{ opacity: 1, x: 0, filter: "blur(0px)" }}
              transition={{ duration: 0.7, ease: EASE_OUT, delay: 0.45 + i * 0.12 }}
            >
              <span
                aria-hidden="true"
                className="grid size-10 place-items-center rounded-2xl bg-white/70 text-(--l-green)/70 shadow-[inset_0_0_0_1px_rgba(20,35,27,0.06)] lg:size-14"
              >
                <s.icon className="size-5 lg:size-6" />
              </span>
              <div className="lg:w-36 lg:text-right">
                <p className="text-2xl leading-none font-semibold tracking-[-0.04em] lg:text-[2.1rem]">
                  <CountUp to={s.value} suffix={pick(s.suffix)} locale={locale} delay={0.55 + i * 0.12} />
                </p>
                <p className="mt-1.5 text-xs leading-snug text-(--l-muted) lg:text-[13px]">{pick(s.label)}</p>
              </div>
            </m.li>
          ))}
        </ul>
      </div>
    </section>
  );
}
