"use client";

// Only signed-in users see the app. Signed-out visitors can open just the pages below;
// anything else sends them to /login and brings them back to the same page afterwards.
//
// This decides what the browser shows. Data that must stay private is protected by the
// backend, which checks the token on every account endpoint.

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, type ReactNode } from "react";

import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";

export function PageLoading({ label }: { label?: string }) {
  const { t } = useI18n();
  return (
    <p role="status" className="py-16 text-center text-sm text-muted-foreground">
      {label ?? t("Đang tải...", "Loading...")}
    </p>
  );
}

export const PUBLIC_PATHS = ["/login", "/forgot-password", "/reset-password"];

export function isPublicPath(pathname: string): boolean {
  return PUBLIC_PATHS.some((p) => pathname === p || pathname.startsWith(`${p}/`));
}

function Gate({ children }: { children: ReactNode }) {
  const { status } = useAuth();
  const pathname = usePathname();
  const search = useSearchParams().toString();
  const router = useRouter();
  const open = isPublicPath(pathname);
  const { t } = useI18n();

  useEffect(() => {
    if (status === "signed-out" && !open) {
      const here = pathname + (search ? `?${search}` : "");
      router.replace(here === "/" ? "/login" : `/login?next=${encodeURIComponent(here)}`);
    }
  }, [status, open, pathname, search, router]);

  if (open || status === "signed-in") return <>{children}</>;
  return <PageLoading label={t("Đang kiểm tra đăng nhập...", "Checking sign-in...")} />;
}

export function AuthGate({ children }: { children: ReactNode }) {
  return (
    <Suspense fallback={<PageLoading />}>
      <Gate>{children}</Gate>
    </Suspense>
  );
}
