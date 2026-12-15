"use client";

// Closing call to action with Cica waving you in, the contact cards and the page footer.

import { ArrowUpRightIcon, BugIcon, CodeXmlIcon, GraduationCapIcon } from "lucide-react";
import Link from "next/link";
import type { ComponentType } from "react";

import { m } from "@/components/motion";
import { FALLBACK_DISCLAIMER } from "@/components/SiteChrome";
import { useI18n, type Text } from "@/lib/i18n";
import { useMeta } from "@/lib/meta";

import { BlurIn, BlurLetters, EASE_OUT } from "./anim";
import { LandingLogo, SECTIONS, useSectionLink } from "./LandingNav";
import { StartButton } from "./StartButton";

const REPO = "https://github.com/TienNg-CS/Group-Project-Intro-To-CS";

const CONTACTS: { href: string; icon: ComponentType<{ className?: string }>; title: Text; text: Text; external: boolean }[] = [
  {
    href: `${REPO}/issues/new`,
    icon: BugIcon,
    title: { vi: "Góp ý và báo lỗi", en: "Feedback and bugs" },
    text: { vi: "Gặp lỗi hay muốn thêm tính năng? Mở một issue, nhóm sẽ đọc từng cái.", en: "Found a bug or want a feature? Open an issue; the team reads every one." },
    external: true,
  },
  {
    href: REPO,
    icon: CodeXmlIcon,
    title: { vi: "Mã nguồn dự án", en: "Project source code" },
    text: { vi: "Toàn bộ frontend, backend và kho kiến thức đều có trên GitHub.", en: "The whole frontend, backend and knowledge base are on GitHub." },
    external: true,
  },
  {
    href: "/ai",
    icon: GraduationCapIcon,
    title: { vi: "Hỏi trợ lý Cica", en: "Ask the Cica assistant" },
    text: { vi: "Câu hỏi về da và routine? Trợ lý AI trả lời kèm nguồn tài liệu.", en: "Questions about skin or routines? The AI assistant answers with sources." },
    external: false,
  },
];

export function Closing({ signedIn = false }: { signedIn?: boolean } = {}) {
  const { t, pick } = useI18n();
  const { meta } = useMeta();
  const toSection = useSectionLink();

  return (
    <>
      <section aria-labelledby="cta-title" className="px-2 pb-2">
        <div className="relative isolate overflow-hidden rounded-[32px] bg-(--l-green) px-6 pt-16 text-(--l-bg) sm:px-12 lg:grid lg:min-h-[78svh] lg:grid-cols-[1.1fr_1fr] lg:items-center lg:px-20 lg:pt-0">
          <div aria-hidden="true" className="absolute inset-0 -z-10 bg-[radial-gradient(60%_80%_at_80%_60%,rgba(143,201,176,0.35),transparent_70%),radial-gradient(40%_50%_at_10%_10%,rgba(210,189,136,0.18),transparent_70%)]" />
          <div className="relative max-w-xl pb-10 lg:pb-0">
            <h2 id="cta-title" className="text-[clamp(2.4rem,5vw,4.6rem)] leading-[0.98] font-medium tracking-[-0.05em]">
              <BlurLetters
                text={signedIn ? t("Tối ưu routine mỗi ngày cùng Cica", "Keep refining your routine with Cica") : t("Sẵn sàng hiểu làn da của bạn?", "Ready to get to know your skin?")}
                inView
                stagger={0.02}
              />
            </h2>
            <BlurIn delay={0.2} className="mt-6 max-w-md text-base leading-relaxed text-(--l-bg)/75">
              <p>
                {signedIn
                  ? t(
                      "Mở Routine builder để thử sản phẩm mới, kiểm tra xung đột hoạt chất hoặc hỏi trợ lý Cica bất cứ lúc nào.",
                      "Open the Routine builder to test new products, check clashing actives or ask the Cica assistant anytime.",
                    )
                  : t(
                      "Tạo tài khoản miễn phí, làm quiz trong hai phút và nhận routine đầu tiên được chấm điểm theo làn da của bạn.",
                      "Create a free account, take the two-minute quiz and get your first routine scored for your skin.",
                    )}
              </p>
            </BlurIn>
            <BlurIn delay={0.35} className="mt-8 flex flex-wrap items-center gap-3">
              <StartButton tone="light" to={signedIn ? "/builder" : "/"} className="h-12 px-6">
                {signedIn ? t("Mở Routine builder", "Open Routine builder") : t("Bắt đầu ngay", "Get started")}
              </StartButton>
              {signedIn ? (
                <Link
                  href="/ai"
                  className="inline-flex h-12 items-center rounded-full border border-(--l-bg)/30 px-6 text-sm font-semibold transition-colors duration-300 outline-none hover:bg-(--l-bg)/10 focus-visible:ring-3 focus-visible:ring-(--l-bg)/40"
                >
                  {t("Hỏi trợ lý AI", "Ask AI assistant")}
                </Link>
              ) : (
                <a
                  href="#features"
                  onClick={(e) => toSection(e, "features")}
                  className="inline-flex h-12 items-center rounded-full border border-(--l-bg)/30 px-6 text-sm font-semibold transition-colors duration-300 outline-none hover:bg-(--l-bg)/10 focus-visible:ring-3 focus-visible:ring-(--l-bg)/40"
                >
                  {t("Xem cách hoạt động", "See how it works")}
                </a>
              )}
            </BlurIn>
          </div>
          <m.div
            className="relative mx-auto w-[min(78vw,420px)] self-end lg:w-[min(34vw,500px)]"
            initial={{ opacity: 0, y: 80 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.25 }}
            transition={{ duration: 1, ease: EASE_OUT }}
          >
            <div aria-hidden="true" className="absolute inset-x-[8%] top-[18%] -z-10 aspect-square rounded-full bg-[radial-gradient(closest-side,rgba(207,233,220,0.45),transparent)]" />
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/landing/cica-smile.webp"
              alt={t("Cica vẫy chào", "Cica saying hello")}
              className="landing-bob relative w-full translate-y-[6%] drop-shadow-[0_30px_40px_rgba(0,0,0,0.25)]"
              loading="lazy"
            />
          </m.div>
        </div>
      </section>

      <section id="contact" aria-labelledby="contact-title" className="scroll-mt-16 px-5 py-24 sm:px-8">
        <div className="mx-auto max-w-[1280px]">
          <h2 id="contact-title" className="text-[clamp(2rem,3.6vw,3.2rem)] leading-none font-semibold tracking-[-0.05em]">
            <BlurLetters text={t("Liên hệ", "Contact")} inView stagger={0.04} />
          </h2>
          <BlurIn delay={0.1} className="mt-3 max-w-lg text-[15px] leading-relaxed text-(--l-ink-2)">
            <p>
              {t(
                "Cica là dự án nhóm môn Nhập môn Khoa học Máy tính. Mọi góp ý đều giúp app tốt hơn.",
                "Cica is a group project for an Introduction to Computer Science course. Every bit of feedback makes it better.",
              )}
            </p>
          </BlurIn>
          <ul className="mt-10 grid gap-4 md:grid-cols-3">
            {CONTACTS.map((c, i) => {
              const inner = (
                <>
                  <span className="grid size-11 place-items-center rounded-2xl bg-(--l-mint-soft) text-(--l-green)">
                    <c.icon className="size-5" />
                  </span>
                  <span className="mt-8 flex items-center justify-between gap-2 text-lg font-semibold tracking-[-0.03em]">
                    {pick(c.title)}
                    <ArrowUpRightIcon className="size-5 text-(--l-muted) transition-transform duration-300 group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-(--l-green)" />
                  </span>
                  <span className="mt-2 text-sm leading-relaxed text-(--l-muted)">{pick(c.text)}</span>
                </>
              );
              const cls =
                "group flex h-full flex-col rounded-[24px] border border-(--l-ink)/[0.07] bg-white p-6 outline-none transition-[transform,box-shadow] duration-500 hover:-translate-y-1 hover:shadow-[0_24px_50px_-28px_rgba(28,77,56,0.35)] focus-visible:ring-3 focus-visible:ring-(--l-green)/40";
              return (
                <m.li
                  key={c.href}
                  initial={{ opacity: 0, y: 24 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  viewport={{ once: true, amount: 0.3 }}
                  transition={{ duration: 0.7, ease: EASE_OUT, delay: i * 0.08 }}
                >
                  {c.external ? (
                    <a href={c.href} target="_blank" rel="noreferrer" className={cls}>
                      {inner}
                      <span className="sr-only">{t("(mở tab mới)", "(opens in a new tab)")}</span>
                    </a>
                  ) : (
                    <Link href={c.href} className={cls}>
                      {inner}
                    </Link>
                  )}
                </m.li>
              );
            })}
          </ul>
        </div>
      </section>

      <footer className="border-t border-(--l-ink)/[0.07] px-5 py-10 sm:px-8">
        <div className="mx-auto grid max-w-[1280px] gap-8 md:grid-cols-[auto_1fr_auto] md:items-start">
          <LandingLogo />
          <nav aria-label={t("Các phần của trang", "Page sections")} className="flex flex-wrap gap-x-6 gap-y-2 text-sm text-(--l-ink-2) md:justify-center">
            {SECTIONS.map((s) => (
              <a key={s.id} href={`#${s.id}`} onClick={(e) => toSection(e, s.id)} className="hover:text-(--l-green)">
                {pick(s.label)}
              </a>
            ))}
            <Link href="/login" className="hover:text-(--l-green)">
              {t("Đăng nhập", "Sign in")}
            </Link>
          </nav>
          <p className="text-sm text-(--l-muted)">© {new Date().getFullYear()} Cica</p>
          <p className="text-xs leading-relaxed text-(--l-muted) md:col-span-3">{meta?.disclaimer ?? pick(FALLBACK_DISCLAIMER)}</p>
          <p className="text-xs text-(--l-muted) md:col-span-3">
            {t("Ảnh lá monstera: ", "Monstera leaf photo: ")}
            <a
              href="https://commons.wikimedia.org/wiki/File:Fruit_Salad_Plant_(Monstera_deliciosa)_2.jpg"
              target="_blank"
              rel="noreferrer"
              className="underline underline-offset-2 hover:text-(--l-green)"
            >
              Mokkie
            </a>
            {", "}
            <a href="https://creativecommons.org/licenses/by-sa/3.0/" target="_blank" rel="noreferrer" className="underline underline-offset-2 hover:text-(--l-green)">
              CC BY-SA 3.0
            </a>
            {t(", qua Wikimedia Commons, đã chỉnh màu và thêm giọt nước. Ảnh lá rau má: ", ", via Wikimedia Commons, recoloured with water drops added. Centella leaf photo: ")}
            <a
              href="https://commons.wikimedia.org/wiki/File:Leaves_of_Centella_Asiatica_against_the_sky.jpg"
              target="_blank"
              rel="noreferrer"
              className="underline underline-offset-2 hover:text-(--l-green)"
            >
              Rejin Narayanan
            </a>
            {", "}
            <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noreferrer" className="underline underline-offset-2 hover:text-(--l-green)">
              CC BY-SA 4.0
            </a>
            {t(", qua Wikimedia Commons, đã cắt khung.", ", via Wikimedia Commons, cropped.")}
          </p>
        </div>
      </footer>
    </>
  );
}
