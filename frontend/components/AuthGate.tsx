"use client";

// Client-side fallback guard for in-app sign-out transitions.
// Initial route protection happens on the server via middleware.ts and requireServerUser(),
// so signed-in visitors never see a "Checking sign-in..." screen on page load.

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, type ReactNode } from "react";

import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { isPublicPath, loginUrlFor, PUBLIC_PATHS } from "@/lib/routes";

export { isPublicPath, PUBLIC_PATHS };

export function PageLoading({ label }: { label?: string }) {
  const { t } = useI18n();
  return (
    <p role="status" className="py-16 text-center text-sm text-muted-foreground">
      {label ?? t("Đang tải...", "Loading...")}
    </p>
  );
}

function Gate({ children }: { children: ReactNode }) {
  const { status } = useAuth();
  const pathname = usePathname();
  const search = useSearchParams().toString();
  const router = useRouter();
  const open = isPublicPath(pathname);

  useEffect(() => {
    if (status === "signed-out" && !open) {
      router.replace(loginUrlFor(pathname, search));
    }
  }, [status, open, pathname, search, router]);

  if (open || status === "signed-in") return <>{children}</>;
  return null;
}

export function AuthGate({ children }: { children: ReactNode }) {
  return (
    <Suspense fallback={<PageLoading />}>
      <Gate>{children}</Gate>
    </Suspense>
  );
}
