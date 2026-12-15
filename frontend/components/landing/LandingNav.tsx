"use client";

// Top bar of the landing page: logo, section links, language, "Contact" and "Get started".
// Transparent over the hero, frosted once the page scrolls, and white on clear glass while a dark
// band (data-nav="dark", the leaves) is under it.

import { MenuIcon, SparklesIcon } from "lucide-react";
import { useReducedMotion } from "motion/react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type MouseEvent } from "react";

import { LanguageSwitch } from "@/components/LanguageSwitch";
import { m } from "@/components/motion";
import { AccountMenu } from "@/components/SiteChrome";
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { useI18n, type Text } from "@/lib/i18n";
import { cn } from "@/lib/utils";

import { BlurLetters, EASE_OUT } from "./anim";
import { StartButton } from "./StartButton";

export const SECTIONS: { id: string; label: Text }[] = [
  { id: "features", label: { vi: "Tính năng", en: "Features" } },
  { id: "skin", label: { vi: "Hồ sơ da", en: "Skin report" } },
  { id: "philosophy", label: { vi: "Triết lý", en: "Philosophy" } },
  { id: "ai", label: { vi: "Trợ lý AI", en: "AI guidance" } },
];

const APP_LINKS: { href: string; label: Text }[] = [
  { href: "/", label: { vi: "Trang chủ", en: "Home" } },
  { href: "/builder", label: { vi: "Routine builder", en: "Routine builder" } },
  { href: "/products", label: { vi: "Kho sản phẩm", en: "Products" } },
  { href: "/ai", label: { vi: "Trợ lý AI", en: "AI assistant" } },
  { href: "/quiz", label: { vi: "Quiz da", en: "Skin quiz" } },
];

/** Smooth-scrolls to a section, keeping the URL hash in step. */
export function useSectionLink() {
  const reduce = useReducedMotion();
  return (e: MouseEvent<HTMLAnchorElement>, id: string) => {
    const el = document.getElementById(id);
    if (!el) return;
    e.preventDefault();
    el.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
    history.replaceState(null, "", `#${id}`);
  };
}

export function LandingLogo({ animate = false, light = false }: { animate?: boolean; light?: boolean }) {
  return (
    <span className="inline-flex items-center gap-2">
      <m.img
        src="/landing/cica-mark.png"
        alt=""
        width={32}
        height={32}
        className={cn("size-8 transition-[filter] duration-500", light && "brightness-0 invert")}
        initial={animate ? { opacity: 0, rotate: -90, scale: 0.6 } : false}
        animate={{ opacity: 1, rotate: 0, scale: 1 }}
        transition={{ duration: 0.9, ease: EASE_OUT }}
      />
      {animate ? (
        <BlurLetters text="Cica" stagger={0.07} delay={0.15} className="text-xl font-semibold tracking-[-0.04em]" />
      ) : (
        <span className="text-xl font-semibold tracking-[-0.04em]">Cica</span>
      )}
    </span>
  );
}

export function LandingNav({ mode = "landing" }: { mode?: "landing" | "app" } = {}) {
  const { t, pick } = useI18n();
  const pathname = usePathname();
  const toSection = useSectionLink();
  const [scrolled, setScrolled] = useState(false);
  const [dark, setDark] = useState(false);
  const [open, setOpen] = useState(false);
  const isApp = mode === "app";

  useEffect(() => {
    const onScroll = () => {
      setScrolled(window.scrollY > 24);
      // a dark band under the middle of the bar
      let under = false;
      for (const el of document.querySelectorAll<HTMLElement>("[data-nav=dark]")) {
        const r = el.getBoundingClientRect();
        if (r.top <= 36 && r.bottom >= 36) under = true;
      }
      setDark(under);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
    };
  }, []);

  const fade = (i: number) => ({
    initial: { opacity: 0, y: -8, filter: "blur(6px)" },
    animate: { opacity: 1, y: 0, filter: "blur(0px)" },
    transition: { duration: 0.6, ease: EASE_OUT, delay: 0.15 + i * 0.07 },
  });

  return (
    <header
      className={cn(
        "fixed inset-x-0 top-0 z-50 transition-[background-color,box-shadow,backdrop-filter,color] duration-500",
        dark
          ? "bg-transparent text-white"
          : scrolled
            ? "bg-(--l-bg)/80 shadow-[0_1px_0_rgba(20,35,27,0.06)] backdrop-blur-xl"
            : "bg-transparent",
      )}
    >
      <div className="mx-auto flex h-16 max-w-[1440px] items-center gap-4 px-5 sm:px-8 lg:h-[72px]">
        <a
          href="#top"
          onClick={(e) => toSection(e, "top")}
          className="rounded-lg outline-none focus-visible:ring-3 focus-visible:ring-(--l-green)/40"
          aria-label={t("Cica, về đầu trang", "Cica, back to top")}
        >
          <LandingLogo animate light={dark} />
        </a>

        <nav
          aria-label={isApp ? t("Điều hướng chính", "Main navigation") : t("Các phần của trang", "Page sections")}
          className="mx-auto hidden items-center gap-1 lg:flex"
        >
          {isApp
            ? APP_LINKS.map((link, i) => {
                const active = link.href === "/" ? pathname === "/" : pathname.startsWith(link.href);
                return (
                  <m.div key={link.href} {...fade(i)}>
                    <Link
                      href={link.href}
                      aria-current={active ? "page" : undefined}
                      className={cn(
                        "relative inline-flex rounded-full px-3.5 py-2 text-sm font-medium outline-none transition-colors focus-visible:ring-3 focus-visible:ring-(--l-green)/40",
                        active
                          ? dark
                            ? "bg-white/20 text-white backdrop-blur-sm"
                            : "bg-(--l-green) text-(--l-bg)"
                          : "after:absolute after:inset-x-3.5 after:bottom-1 after:h-px after:origin-left after:scale-x-0 after:bg-current after:transition-transform after:duration-300 hover:after:scale-x-100",
                      )}
                    >
                      {pick(link.label)}
                    </Link>
                  </m.div>
                );
              })
            : SECTIONS.map((s, i) => (
                <m.a
                  key={s.id}
                  href={`#${s.id}`}
                  onClick={(e: MouseEvent<HTMLAnchorElement>) => toSection(e, s.id)}
                  className="relative rounded-full px-3.5 py-2 text-sm font-medium outline-none after:absolute after:inset-x-3.5 after:bottom-1 after:h-px after:origin-left after:scale-x-0 after:bg-current after:transition-transform after:duration-300 hover:after:scale-x-100 focus-visible:ring-3 focus-visible:ring-(--l-green)/40"
                  {...fade(i)}
                >
                  {pick(s.label)}
                </m.a>
              ))}
        </nav>

        <div className="ml-auto flex items-center gap-2 lg:ml-0">
          <m.div {...fade(4)} className="hidden sm:block">
            <LanguageSwitch
              className={
                dark
                  ? "border-white/25 bg-white/10 backdrop-blur-sm [&_button[aria-pressed=false]]:text-white/75 [&>svg]:text-white/75"
                  : "border-(--l-ink)/10 bg-white/70"
              }
            />
          </m.div>
          {isApp ? (
            <>
              <m.div {...fade(5)} className="hidden md:block">
                <Link
                  href="/ai"
                  className={cn(
                    "inline-flex h-9 items-center gap-1.5 rounded-full px-3.5 text-sm font-semibold transition-colors duration-300 outline-none focus-visible:ring-3 focus-visible:ring-(--l-green)/40",
                    dark
                      ? "bg-(--l-lime) text-(--l-ink) hover:bg-white"
                      : "bg-(--l-mint) text-(--l-green) hover:bg-[#bfe1d0]",
                  )}
                >
                  <SparklesIcon className="size-3.5" aria-hidden="true" />
                  {t("Hỏi AI", "Ask AI")}
                </Link>
              </m.div>
              <AccountMenu light={dark} />
            </>
          ) : (
            <>
              <m.a
                href="#contact"
                onClick={(e: MouseEvent<HTMLAnchorElement>) => toSection(e, "contact")}
                className={cn(
                  "hidden h-10 items-center rounded-full border px-4 text-sm font-semibold transition-colors duration-300 outline-none focus-visible:ring-3 focus-visible:ring-(--l-green)/40 md:inline-flex",
                  dark ? "border-white/80 hover:bg-white hover:text-(--l-ink)" : "border-(--l-ink)/80 hover:bg-(--l-ink) hover:text-(--l-bg)",
                )}
                {...fade(5)}
              >
                {t("Liên hệ", "Contact")}
              </m.a>
              <m.div {...fade(6)} className="hidden md:block">
                <StartButton tone={dark ? "lime" : "dark"} className="h-10">
                  {t("Bắt đầu", "Get started")}
                </StartButton>
              </m.div>
            </>
          )}

          <Sheet open={open} onOpenChange={setOpen}>
            <SheetTrigger asChild>
              <button
                type="button"
                className={cn(
                  "grid size-10 place-items-center rounded-full border outline-none focus-visible:ring-3 focus-visible:ring-(--l-green)/40 lg:hidden",
                  dark ? "border-white/30 bg-white/10 text-white" : "border-(--l-ink)/15 bg-white/70",
                )}
                aria-label={t("Mở menu", "Open menu")}
              >
                <MenuIcon className="size-5" />
              </button>
            </SheetTrigger>
            <SheetContent side="right" className="landing w-80 border-l-0">
              <SheetHeader>
                <SheetTitle>
                  <LandingLogo />
                </SheetTitle>
              </SheetHeader>
              <nav className="flex flex-col gap-1 px-3" aria-label={isApp ? t("Điều hướng chính", "Main navigation") : t("Các phần của trang", "Page sections")}>
                {isApp
                  ? [...APP_LINKS, { href: "/account", label: { vi: "Tài khoản", en: "Account" } }].map((link) => (
                      <Link
                        key={link.href}
                        href={link.href}
                        onClick={() => setOpen(false)}
                        className="rounded-xl px-3 py-3 text-base font-medium hover:bg-(--l-mint-soft)"
                      >
                        {pick(link.label)}
                      </Link>
                    ))
                  : [...SECTIONS, { id: "contact", label: { vi: "Liên hệ", en: "Contact" } }].map((s) => (
                      <a
                        key={s.id}
                        href={`#${s.id}`}
                        onClick={(e) => {
                          setOpen(false);
                          toSection(e, s.id);
                        }}
                        className="rounded-xl px-3 py-3 text-base font-medium hover:bg-(--l-mint-soft)"
                      >
                        {pick(s.label)}
                      </a>
                    ))}
              </nav>
              <div className="mt-auto grid gap-3 p-4">
                <LanguageSwitch className="w-fit" />
                <StartButton tone="dark" to={isApp ? "/builder" : "/"} className="w-full">
                  {isApp ? t("Mở Routine builder", "Open Routine builder") : t("Bắt đầu", "Get started")}
                </StartButton>
              </div>
            </SheetContent>
          </Sheet>
        </div>
      </div>
    </header>
  );
}
