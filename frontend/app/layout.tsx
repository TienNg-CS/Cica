import "@fontsource/be-vietnam-pro/400.css";
import "@fontsource/be-vietnam-pro/500.css";
import "@fontsource/be-vietnam-pro/600.css";
import "@fontsource/be-vietnam-pro/700.css";
import "./globals.css";

import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";

import { AuthGate } from "@/components/AuthGate";
import { MotionProvider } from "@/components/motion";
import { SiteFooter, SiteHeader } from "@/components/SiteChrome";
import { Toaster } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { AuthProvider } from "@/lib/auth";
import { HtmlLang } from "@/lib/i18n";
import { MetaProvider } from "@/lib/meta";
import { MyProductsProvider } from "@/lib/myProducts";
import { ApplyPrefs, PrefsSync, THEME_BOOT_SCRIPT } from "@/lib/prefs";
import { getServerLang, getServerMeta, getServerMyProducts, getServerUser } from "@/lib/serverApi";

export const metadata: Metadata = {
  title: "SkinRoutine",
  description:
    "Dựng routine chăm da từ sản phẩm có bán ở Việt Nam và biết ngay routine hợp với da bạn đến đâu. / Build a skincare routine from products sold in Vietnam and see how well it suits your skin.",
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f6f8f7" },
    { media: "(prefers-color-scheme: dark)", color: "#0e1a1b" },
  ],
};

export default async function RootLayout({ children }: { children: ReactNode }) {
  const [lang, user, meta] = await Promise.all([getServerLang(), getServerUser(), getServerMeta()]);
  const initialMyProducts = user ? await getServerMyProducts() : null;

  return (
    <html lang={lang} suppressHydrationWarning>
      <head>
        {/* Sets data-theme before the first paint so a dark theme never flashes light. */}
        <script dangerouslySetInnerHTML={{ __html: THEME_BOOT_SCRIPT }} />
      </head>
      <body className="min-h-dvh">
        <HtmlLang />
        <ApplyPrefs />
        <MotionProvider>
          <TooltipProvider delayDuration={200}>
            <MetaProvider initialMeta={meta} initialLang={lang}>
              <AuthProvider initialUser={user}>
                <PrefsSync />
                <MyProductsProvider initialItems={initialMyProducts}>
                  <div className="flex min-h-dvh flex-col">
                    <SiteHeader />
                    <main className="mx-auto w-full max-w-7xl flex-1 px-4 pt-6 pb-16 sm:px-6">
                      <AuthGate>{children}</AuthGate>
                    </main>
                    <SiteFooter />
                  </div>
                  <Toaster position="bottom-center" />
                </MyProductsProvider>
              </AuthProvider>
            </MetaProvider>
          </TooltipProvider>
        </MotionProvider>
      </body>
    </html>
  );
}
