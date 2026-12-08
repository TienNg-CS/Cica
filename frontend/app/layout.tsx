import type { Metadata } from "next";
import type { ReactNode } from "react";

import { AuthGate } from "@/components/AuthGate";
import { SiteFooter, SiteHeader } from "@/components/SiteChrome";
import { AuthProvider } from "@/lib/auth";
import { MetaProvider } from "@/lib/meta";

import "./globals.css";

export const metadata: Metadata = {
  title: "SkinRoutine",
  description: "Build routine skincare từ sản phẩm có ở Việt Nam và chấm điểm theo làn da của bạn.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="vi">
      <body>
        <MetaProvider>
          <AuthProvider>
            <SiteHeader />
            <main>
              <div className="container">
                <AuthGate>{children}</AuthGate>
              </div>
            </main>
            <SiteFooter />
          </AuthProvider>
        </MetaProvider>
      </body>
    </html>
  );
}
