import type { Metadata } from "next";
import type { ReactNode } from "react";

import { SiteFooter, SiteHeader } from "@/components/SiteChrome";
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
          <SiteHeader />
          <main>
            <div className="container">{children}</div>
          </main>
          <SiteFooter />
        </MetaProvider>
      </body>
    </html>
  );
}
