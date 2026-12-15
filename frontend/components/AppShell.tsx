"use client";

// Page frame. App pages get the header, a centred column and the footer; full-bleed pages such as
// the landing page draw their own chrome edge to edge.

import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

import { AuthGate } from "@/components/AuthGate";
import { SiteFooter, SiteHeader } from "@/components/SiteChrome";

const FULL_BLEED = ["/welcome"];
const EDGE_TO_EDGE_APP = ["/"];

export function isFullBleed(pathname: string) {
  return FULL_BLEED.includes(pathname);
}

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  if (isFullBleed(pathname)) return <AuthGate>{children}</AuthGate>;
  const edgeToEdge = EDGE_TO_EDGE_APP.includes(pathname);
  return (
    <div className="flex min-h-dvh flex-col">
      <SiteHeader />
      <main
        className={
          edgeToEdge
            ? "w-full flex-1"
            : "mx-auto w-full max-w-[1360px] flex-1 px-4 pt-8 pb-20 sm:px-6 lg:px-8"
        }
      >
        <AuthGate>{children}</AuthGate>
      </main>
      {!edgeToEdge && <SiteFooter />}
    </div>
  );
}
