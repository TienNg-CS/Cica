"use client";

// "How Cica works" (four steps, each opening the matching tool) and "Your skin" (the eight skin
// concerns the app scores for, in two endless rows).

import { ArrowUpRightIcon, BotMessageSquareIcon, ClipboardListIcon, LayersIcon, SearchIcon } from "lucide-react";
import Link from "next/link";
import type { ComponentType } from "react";

import { m } from "@/components/motion";
import { useI18n, type Text } from "@/lib/i18n";

import { BlurIn, BlurLetters, EASE_OUT } from "./anim";

const STEPS: { href: string; icon: ComponentType<{ className?: string }>; title: Text; text: Text }[] = [
  {
    href: "/quiz",
    icon: ClipboardListIcon,
    title: { vi: "Làm quiz làn da", en: "Take the skin quiz" },
    text: { vi: "Trả lời vài câu ngắn, Cica dựng hồ sơ da: loại da, độ nhạy cảm và điều bạn muốn cải thiện.", en: "Answer a few short questions and Cica builds your skin profile: type, sensitivity and goals." },
  },
  {
    href: "/products",
    icon: SearchIcon,
    title: { vi: "Tra cứu sản phẩm", en: "Look up products" },
    text: { vi: "Xem hoạt chất, thành phần cần tránh và giá của sản phẩm có bán ở Việt Nam.", en: "See the actives, ingredients to avoid and prices of products sold in Vietnam." },
  },
  {
    href: "/builder",
    icon: LayersIcon,
    title: { vi: "Dựng routine", en: "Build your routine" },
    text: { vi: "Kéo thả vào buổi sáng và tối. Điểm và cảnh báo hoạt chất xung đột hiện ngay.", en: "Drag products into morning and evening. The score and clashing actives show up right away." },
  },
  {
    href: "/ai",
    icon: BotMessageSquareIcon,
    title: { vi: "Hỏi trợ lý AI", en: "Ask the AI assistant" },
    text: { vi: "Hỏi bất cứ điều gì về da. Câu trả lời lấy từ tài liệu có nguồn, không đoán mò.", en: "Ask anything about skin. Answers come from sourced documents, not guesses." },
  },
];

const CONCERNS: Text[] = [
  { vi: "Mụn", en: "Acne" },
  { vi: "Lỗ chân lông, mụn đầu đen", en: "Pores, blackheads" },
  { vi: "Thâm, sạm", en: "Dark spots" },
  { vi: "Da xỉn màu", en: "Dullness" },
  { vi: "Thiếu nước, bong tróc", en: "Dehydration, flaking" },
  { vi: "Lão hoá, nếp nhăn", en: "Aging, wrinkles" },
  { vi: "Đỏ, dễ kích ứng", en: "Redness, easily irritated" },
  { vi: "Bóng dầu", en: "Oiliness" },
];

const DOTS = ["bg-(--l-green)", "bg-(--l-gold)", "bg-[#8fc9b0]", "bg-[#e2678f]"];

export function Features() {
  const { t, pick } = useI18n();
  return (
    <section id="features" aria-labelledby="features-title" className="scroll-mt-16 px-5 pb-28 sm:px-8">
      <div className="mx-auto max-w-[1280px]">
        <div className="flex flex-wrap items-end justify-between gap-6">
          <div>
            <BlurIn>
              <p className="text-sm font-semibold tracking-[0.14em] text-(--l-green-2) uppercase">{t("Cách Cica hoạt động", "How Cica works")}</p>
            </BlurIn>
            <h2 id="features-title" className="mt-3 max-w-[16ch] text-[clamp(2.2rem,4.2vw,3.8rem)] leading-[1.02] font-semibold tracking-[-0.05em]">
              <BlurLetters text={t("Bốn bước đến routine hợp da", "Four steps to a routine that fits")} inView stagger={0.018} />
            </h2>
          </div>
          <BlurIn delay={0.15} className="max-w-sm text-[15px] leading-relaxed text-(--l-ink-2)">
            <p>
              {t(
                "Mỗi bước mở thẳng công cụ tương ứng trong app. Làm theo thứ tự, hoặc bắt đầu ở bước bạn cần.",
                "Each step opens the matching tool in the app. Follow them in order, or start wherever you need.",
              )}
            </p>
          </BlurIn>
        </div>

        <ol className="mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {STEPS.map((step, i) => (
            <m.li
              key={step.href}
              initial={{ opacity: 0, y: 28, filter: "blur(8px)" }}
              whileInView={{ opacity: 1, y: 0, filter: "blur(0px)" }}
              viewport={{ once: true, amount: 0.3 }}
              transition={{ duration: 0.8, ease: EASE_OUT, delay: i * 0.1 }}
            >
              <Link
                href={step.href}
                className="group relative flex h-full flex-col overflow-hidden rounded-[28px] border border-(--l-ink)/[0.07] bg-white p-6 outline-none transition-[transform,box-shadow] duration-500 hover:-translate-y-1.5 hover:shadow-[0_30px_60px_-30px_rgba(28,77,56,0.35)] focus-visible:ring-3 focus-visible:ring-(--l-green)/40"
              >
                <span
                  aria-hidden="true"
                  className="absolute -top-24 -right-24 size-56 rounded-full bg-[radial-gradient(closest-side,rgba(207,233,220,0.9),rgba(207,233,220,0))] opacity-0 transition-opacity duration-500 group-hover:opacity-100"
                />
                <div className="relative flex items-center justify-between">
                  <span className="grid size-12 place-items-center rounded-2xl bg-(--l-mint-soft) text-(--l-green) transition-transform duration-500 group-hover:-rotate-6 group-hover:scale-110">
                    <step.icon className="size-5" />
                  </span>
                  <span className="text-sm font-semibold text-(--l-faint) tabular-nums">0{i + 1}</span>
                </div>
                <h3 className="relative mt-10 text-xl font-semibold tracking-[-0.03em]">{pick(step.title)}</h3>
                <p className="relative mt-2 flex-1 text-sm leading-relaxed text-(--l-muted)">{pick(step.text)}</p>
                <span className="relative mt-6 inline-flex items-center gap-1.5 text-sm font-semibold text-(--l-green)">
                  {t("Mở", "Open")}
                  <ArrowUpRightIcon className="size-4 transition-transform duration-300 group-hover:translate-x-0.5 group-hover:-translate-y-0.5" />
                </span>
              </Link>
            </m.li>
          ))}
        </ol>
      </div>
    </section>
  );
}

function ConcernRow({ reverse }: { reverse?: boolean }) {
  const { pick } = useI18n();
  const items = reverse ? [...CONCERNS].reverse() : CONCERNS;
  return (
    <div className="landing-marquee-row flex overflow-hidden [mask-image:linear-gradient(to_right,transparent,#000_8%,#000_92%,transparent)]">
      <div className={`landing-marquee flex shrink-0 gap-3 pr-3 ${reverse ? "landing-marquee-reverse" : ""}`}>
        {[...items, ...items].map((c, i) => (
          <span
            key={`${c.en}-${i}`}
            aria-hidden={i >= items.length ? "true" : undefined}
            className="inline-flex items-center gap-2.5 rounded-full border border-(--l-ink)/[0.08] bg-white px-5 py-3 text-base font-medium whitespace-nowrap text-(--l-ink-2) sm:text-lg"
          >
            <span className={`size-2 rounded-full ${DOTS[i % DOTS.length]}`} aria-hidden="true" />
            {pick(c)}
          </span>
        ))}
      </div>
    </div>
  );
}

export function SkinConcerns() {
  const { t } = useI18n();
  return (
    <section id="skin" aria-labelledby="skin-title" className="scroll-mt-16 overflow-hidden pb-28">
      <div className="mx-auto max-w-[1280px] px-5 text-center sm:px-8">
        <h2 id="skin-title" className="mx-auto max-w-[20ch] text-[clamp(2rem,3.6vw,3.2rem)] leading-[1.05] font-semibold tracking-[-0.05em]">
          <BlurLetters text={t("Cica hiểu 8 vấn đề da phổ biến", "Cica understands 8 common skin concerns")} inView stagger={0.018} />
        </h2>
        <BlurIn delay={0.1} className="mx-auto mt-4 max-w-xl text-[15px] leading-relaxed text-(--l-ink-2)">
          <p>
            {t(
              "Chọn những vấn đề bạn đang gặp trong quiz. Điểm routine và gợi ý sản phẩm sẽ tính theo đúng những vấn đề đó.",
              "Pick the concerns you have in the quiz. Your routine score and product suggestions are worked out for exactly those.",
            )}
          </p>
        </BlurIn>
      </div>
      <div className="mt-12 grid gap-3">
        <ConcernRow />
        <ConcernRow reverse />
      </div>
    </section>
  );
}
