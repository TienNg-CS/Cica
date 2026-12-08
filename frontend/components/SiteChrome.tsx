"use client";

import { InfoIcon, LogOutIcon, MenuIcon, SparklesIcon, UserRoundIcon } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";

import { Brand } from "@/components/Brand";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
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
import { useMeta } from "@/lib/meta";
import { cn } from "@/lib/utils";

const FALLBACK_DISCLAIMER =
  "Thông tin chỉ mang tính tham khảo cho chăm sóc da thông thường. Nếu bạn đang mang thai, cho con bú, " +
  "dùng thuốc da liễu kê đơn hoặc có bệnh da nền nặng, hãy hỏi ý kiến bác sĩ da liễu.";

const LINKS = [
  { href: "/", label: "Trang chủ" },
  { href: "/ai", label: "Trợ lý AI" },
  { href: "/builder", label: "Routine builder" },
  { href: "/products", label: "Kho sản phẩm" },
];

function isActive(pathname: string, href: string) {
  return href === "/" ? pathname === "/" : pathname.startsWith(href);
}

function initial(email: string) {
  return email.slice(0, 1).toUpperCase();
}

function AccountMenu() {
  const { user, logout } = useAuth();
  const router = useRouter();
  if (!user) return null;

  const signOut = async () => {
    await logout();
    router.replace("/login");
  };

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="ghost" className="h-9 gap-2 rounded-full pr-3 pl-1" aria-label="Tài khoản">
          <Avatar className="size-7">
            <AvatarFallback className="bg-accent text-xs font-semibold text-accent-foreground">
              {initial(user.email)}
            </AvatarFallback>
          </Avatar>
          <span className="hidden max-w-44 truncate text-sm font-normal text-muted-foreground lg:inline">{user.email}</span>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-60">
        <DropdownMenuLabel className="truncate font-normal text-muted-foreground">{user.email}</DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuItem asChild>
          <Link href="/account">
            <UserRoundIcon />
            Tài khoản
          </Link>
        </DropdownMenuItem>
        <DropdownMenuItem asChild>
          <Link href="/account?tab=skin">
            <SparklesIcon />
            Hồ sơ da
          </Link>
        </DropdownMenuItem>
        <DropdownMenuSeparator />
        <DropdownMenuItem onSelect={signOut}>
          <LogOutIcon />
          Đăng xuất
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

  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger asChild>
        <Button variant="ghost" size="icon" className="md:hidden" aria-label="Mở menu">
          <MenuIcon />
        </Button>
      </SheetTrigger>
      <SheetContent side="left" className="w-72">
        <SheetHeader>
          <SheetTitle>
            <Brand />
          </SheetTitle>
        </SheetHeader>
        <nav className="flex flex-col gap-1 px-2" aria-label="Điều hướng chính">
          {[...LINKS, { href: "/account", label: "Tài khoản" }].map((link) => (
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
              {link.label}
            </Link>
          ))}
        </nav>
        {user && (
          <div className="mt-auto border-t p-4">
            <p className="mb-3 truncate text-sm text-muted-foreground">{user.email}</p>
            <Button
              variant="outline"
              className="w-full"
              onClick={async () => {
                setOpen(false);
                await logout();
                router.replace("/login");
              }}
            >
              <LogOutIcon />
              Đăng xuất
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
  const signedIn = status === "signed-in";

  return (
    <header className="sticky top-0 z-40 border-b bg-background/85 backdrop-blur supports-[backdrop-filter]:bg-background/70">
      <div className="mx-auto flex h-14 w-full max-w-7xl items-center gap-2 px-4 sm:px-6">
        {signedIn && <MobileNav />}
        <Link href={signedIn ? "/" : "/login"} className="mr-4 rounded-md outline-none focus-visible:ring-3 focus-visible:ring-ring/50">
          <Brand />
        </Link>
        {signedIn && (
          <nav className="hidden items-center gap-1 md:flex" aria-label="Điều hướng chính">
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
                {link.label}
              </Link>
            ))}
          </nav>
        )}
        <div className="ml-auto flex items-center gap-2">
          {signedIn ? (
            <AccountMenu />
          ) : (
            pathname !== "/login" &&
            status === "signed-out" && (
              <Button asChild size="sm">
                <Link href="/login">Đăng nhập</Link>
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
  return (
    <footer className="border-t">
      <div className="mx-auto max-w-7xl px-4 py-6 text-xs leading-relaxed text-muted-foreground sm:px-6">
        {meta?.disclaimer ?? FALLBACK_DISCLAIMER}
      </div>
    </footer>
  );
}

export function Disclaimer({ className }: { className?: string }) {
  const { meta } = useMeta();
  return (
    <Alert className={cn("border-warning/30 bg-warning-soft text-foreground", className)}>
      <InfoIcon className="text-warning" />
      <AlertDescription className="text-foreground/80">{meta?.disclaimer ?? FALLBACK_DISCLAIMER}</AlertDescription>
    </Alert>
  );
}
