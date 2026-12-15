"use client";

import { InfoIcon, LogOutIcon, MenuIcon, SparklesIcon, UserRoundIcon } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Brand } from "@/components/Brand";
import { LanguageSwitch } from "@/components/LanguageSwitch";
import { m } from "@/components/motion";
import { UserAvatar } from "@/components/UserAvatar";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { useMeta } from "@/lib/meta";
import { cn } from "@/lib/utils";

export const FALLBACK_DISCLAIMER = {
  vi:
    "Thông tin chỉ mang tính tham khảo cho chăm sóc da thông thường. Nếu bạn đang mang thai, cho con bú, " +
    "dùng thuốc da liễu kê đơn hoặc có bệnh da nền nặng, hãy hỏi ý kiến bác sĩ da liễu.",
  en:
    "For general skincare reference only. If you are pregnant, breastfeeding, using prescription skin " +
    "medication or have a serious skin condition, please ask a dermatologist.",
};

export const LINKS = [
  { href: "/", label: { vi: "Trang chủ", en: "Home" } },
  { href: "/builder", label: { vi: "Routine builder", en: "Routine builder" } },
  { href: "/products", label: { vi: "Kho sản phẩm", en: "Products" } },
  { href: "/ai", label: { vi: "Trợ lý AI", en: "AI assistant" } },
  { href: "/quiz", label: { vi: "Quiz da", en: "Skin quiz" } },
];
const ACCOUNT_LINK = { href: "/account", label: { vi: "Tài khoản", en: "Account" } };

function isActive(pathname: string, href: string) {
  return href === "/" ? pathname === "/" : pathname.startsWith(href);
}

export function AccountMenu({ light = false }: { light?: boolean } = {}) {
  const { user, logout } = useAuth();
  const router = useRouter();
  const { t } = useI18n();
  if (!user) return null;

  const signOut = async () => {
    await logout();
    router.replace("/login");
    router.refresh();
  };

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          className={cn(
            "h-9 gap-2 rounded-full pr-3 pl-1",
            light && "text-white hover:bg-white/15 hover:text-white",
          )}
          aria-label={t("Tài khoản", "Account")}
        >
          <UserAvatar user={user} className="size-7" fallbackClassName="text-xs" />
          <span
            className={cn(
              "hidden max-w-40 truncate text-sm font-normal lg:inline",
              light ? "text-white/85" : "text-muted-foreground",
            )}
          >
            {user.email}
          </span>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-60">
        <DropdownMenuLabel className="truncate font-normal text-muted-foreground">{user.email}</DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuItem asChild>
          <Link href="/account">
            <UserRoundIcon />
            {t("Tài khoản", "Account")}
          </Link>
        </DropdownMenuItem>
        <DropdownMenuItem asChild>
          <Link href="/account?tab=skin">
            <SparklesIcon />
            {t("Hồ sơ da", "Skin profile")}
          </Link>
        </DropdownMenuItem>
        <DropdownMenuSeparator />
        <DropdownMenuItem onSelect={signOut}>
          <LogOutIcon />
          {t("Đăng xuất", "Sign out")}
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

function MobileNav() {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const { t, pick } = useI18n();

  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger asChild>
        <Button variant="ghost" size="icon" className="lg:hidden" aria-label={t("Mở menu", "Open menu")}>
          <MenuIcon />
        </Button>
      </SheetTrigger>
      <SheetContent side="left" className="w-72">
        <SheetHeader>
          <SheetTitle>
            <Brand />
          </SheetTitle>
        </SheetHeader>
        <nav className="flex flex-col gap-1 px-2" aria-label={t("Điều hướng chính", "Main navigation")}>
          {[...LINKS, ACCOUNT_LINK].map((link) => (
            <Link
              key={link.href}
              href={link.href}
              onClick={() => setOpen(false)}
              aria-current={isActive(pathname, link.href) ? "page" : undefined}
              className={cn(
                "rounded-lg px-3 py-2.5 text-sm font-medium text-muted-foreground hover:bg-muted hover:text-foreground",
                "aria-[current=page]:bg-accent aria-[current=page]:text-accent-foreground",
              )}
            >
              {pick(link.label)}
            </Link>
          ))}
        </nav>
        <div className="px-4">
          <LanguageSwitch />
        </div>
        {user && (
          <div className="mt-auto border-t p-4">
            <div className="mb-3 flex items-center gap-2">
              <UserAvatar user={user} className="size-8" fallbackClassName="text-xs" />
              <p className="truncate text-sm text-muted-foreground">{user.email}</p>
            </div>
            <Button
              variant="outline"
              className="w-full"
              onClick={async () => {
                setOpen(false);
                await logout();
                router.replace("/login");
                router.refresh();
              }}
            >
              <LogOutIcon />
              {t("Đăng xuất", "Sign out")}
            </Button>
          </div>
        )}
      </SheetContent>
    </Sheet>
  );
}

export function SiteHeader() {
  const pathname = usePathname();
  const { status } = useAuth();
  const { t, pick } = useI18n();
  const signedIn = status === "signed-in";
  const isHome = pathname === "/";
  const [scrolled, setScrolled] = useState(false);
  const [dark, setDark] = useState(false);

  useEffect(() => {
    const onScroll = () => {
      setScrolled(window.scrollY > 24);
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
  }, [pathname]);

  return (
    <header
      className={cn(
        "z-50 transition-[background-color,border-color,backdrop-filter,color] duration-300",
        isHome ? "fixed inset-x-0 top-0" : "sticky top-0",
        dark
          ? "border-b border-transparent bg-transparent text-white"
          : isHome && !scrolled
            ? "border-b border-transparent bg-transparent"
            : "border-b border-foreground/8 bg-background/80 backdrop-blur-xl",
      )}
    >
      <div className="mx-auto flex h-16 w-full max-w-[1440px] items-center gap-4 px-5 sm:px-8 lg:h-[72px]">
        {signedIn && <MobileNav />}
        <Link
          href={signedIn ? "/" : "/welcome"}
          className={cn(
            "rounded-full outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
            dark && "[&_img]:brightness-0 [&_img]:invert",
          )}
        >
          <Brand />
        </Link>
        {signedIn && (
          <nav
            className={cn(
              "mx-auto hidden items-center gap-1 rounded-full border p-1 transition-colors duration-300 lg:flex",
              dark
                ? "border-white/20 bg-white/10 backdrop-blur-md"
                : "border-foreground/8 bg-card/80 shadow-[0_1px_2px_rgba(20,35,27,0.03)] backdrop-blur-sm",
            )}
            aria-label={t("Điều hướng chính", "Main navigation")}
          >
            {LINKS.map((link) => {
              const active = isActive(pathname, link.href);
              return (
                <Link
                  key={link.href}
                  href={link.href}
                  aria-current={active ? "page" : undefined}
                  className={cn(
                    "relative rounded-full px-3.5 py-1.5 text-sm font-medium transition-colors",
                    active
                      ? dark
                        ? "text-[#14231b]"
                        : "text-primary-foreground"
                      : dark
                        ? "text-white/80 hover:text-white"
                        : "text-muted-foreground hover:text-foreground",
                  )}
                >
                  {active && (
                    <m.span
                      layoutId="cica-nav-pill"
                      aria-hidden="true"
                      className={cn(
                        "absolute inset-0 z-0 rounded-full",
                        dark ? "bg-white shadow-sm" : "bg-primary shadow-[0_2px_8px_-2px_rgba(28,77,56,0.4)]",
                      )}
                      transition={{ type: "spring", stiffness: 420, damping: 34, mass: 0.7 }}
                    />
                  )}
                  <span className="relative z-10">{pick(link.label)}</span>
                </Link>
              );
            })}
          </nav>
        )}
        <div className={cn("flex items-center gap-2", !signedIn && "ml-auto")}>
          <LanguageSwitch
            className={cn(
              signedIn && "hidden sm:inline-flex",
              dark && "border-white/25 bg-white/10 backdrop-blur-sm [&_button[aria-pressed=false]]:text-white/75 [&>svg]:text-white/75",
            )}
          />
          {signedIn ? (
            <AccountMenu light={dark} />
          ) : (
            pathname !== "/login" &&
            status === "signed-out" && (
              <Button asChild size="sm" className="h-9 px-4">
                <Link href="/login">{t("Đăng nhập", "Sign in")}</Link>
              </Button>
            )
          )}
        </div>
      </div>
    </header>
  );
}

export function SiteFooter() {
  const { meta } = useMeta();
  const { t, pick } = useI18n();
  return (
    <footer className="border-t border-foreground/8">
      <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 py-6 text-xs leading-relaxed text-muted-foreground sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <p className="max-w-4xl">{meta?.disclaimer ?? pick(FALLBACK_DISCLAIMER)}</p>
        <Link
          href="/welcome"
          className="shrink-0 font-medium text-foreground/75 underline-offset-4 transition-colors hover:text-primary hover:underline"
        >
          {t("Trang giới thiệu Cica", "About Cica")}
        </Link>
      </div>
    </footer>
  );
}

export function Disclaimer({ className }: { className?: string }) {
  const { meta } = useMeta();
  const { pick } = useI18n();
  return (
    <Alert className={cn("border-warning/30 bg-warning-soft text-foreground", className)}>
      <InfoIcon className="text-warning" />
      <AlertDescription className="text-foreground/80">{meta?.disclaimer ?? pick(FALLBACK_DISCLAIMER)}</AlertDescription>
    </Alert>
  );
}
