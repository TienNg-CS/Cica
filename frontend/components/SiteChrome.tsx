"use client";

import { InfoIcon, LogOutIcon, MenuIcon, SparklesIcon, UserRoundIcon } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";

import { Brand } from "@/components/Brand";
import { LanguageSwitch } from "@/components/LanguageSwitch";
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

const LINKS = [
  { href: "/", label: { vi: "Trang chủ", en: "Home" } },
  { href: "/ai", label: { vi: "Trợ lý AI", en: "AI assistant" } },
  { href: "/builder", label: { vi: "Routine builder", en: "Routine builder" } },
  { href: "/products", label: { vi: "Kho sản phẩm", en: "Products" } },
];
const ACCOUNT_LINK = { href: "/account", label: { vi: "Tài khoản", en: "Account" } };

function isActive(pathname: string, href: string) {
  return href === "/" ? pathname === "/" : pathname.startsWith(href);
}

function AccountMenu() {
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
        <Button variant="ghost" className="h-9 gap-2 rounded-full pr-3 pl-1" aria-label={t("Tài khoản", "Account")}>
          <UserAvatar user={user} className="size-7" fallbackClassName="text-xs" />
          <span className="hidden max-w-44 truncate text-sm font-normal text-muted-foreground lg:inline">{user.email}</span>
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
        <Button variant="ghost" size="icon" className="md:hidden" aria-label={t("Mở menu", "Open menu")}>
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

  return (
    <header className="sticky top-0 z-40 border-b bg-background/85 backdrop-blur supports-[backdrop-filter]:bg-background/70">
      <div className="mx-auto flex h-14 w-full max-w-7xl items-center gap-2 px-4 sm:px-6">
        {signedIn && <MobileNav />}
        <Link href={signedIn ? "/" : "/welcome"} className="mr-4 rounded-md outline-none focus-visible:ring-3 focus-visible:ring-ring/50">
          <Brand />
        </Link>
        {signedIn && (
          <nav className="hidden items-center gap-1 md:flex" aria-label={t("Điều hướng chính", "Main navigation")}>
            {LINKS.map((link) => (
              <Link
                key={link.href}
                href={link.href}
                aria-current={isActive(pathname, link.href) ? "page" : undefined}
                className={cn(
                  "rounded-md px-3 py-1.5 text-sm font-medium text-muted-foreground transition-colors hover:text-foreground",
                  "aria-[current=page]:bg-accent aria-[current=page]:text-accent-foreground",
                )}
              >
                {pick(link.label)}
              </Link>
            ))}
          </nav>
        )}
        <div className="ml-auto flex items-center gap-2">
          <LanguageSwitch className={cn(signedIn && "hidden sm:inline-flex")} />
          {signedIn ? (
            <AccountMenu />
          ) : (
            pathname !== "/login" &&
            status === "signed-out" && (
              <Button asChild size="sm">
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
  const { pick } = useI18n();
  return (
    <footer className="border-t">
      <div className="mx-auto max-w-7xl px-4 py-6 text-xs leading-relaxed text-muted-foreground sm:px-6">
        {meta?.disclaimer ?? pick(FALLBACK_DISCLAIMER)}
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
