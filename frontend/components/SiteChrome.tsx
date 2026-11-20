"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { useMeta } from "@/lib/meta";

const FALLBACK_DISCLAIMER =
  "Thông tin chỉ mang tính tham khảo cho chăm sóc da thông thường. Nếu bạn đang mang thai, cho con bú, " +
  "dùng thuốc da liễu kê đơn hoặc có bệnh da nền nặng, hãy hỏi ý kiến bác sĩ da liễu.";

const LINKS = [
  { href: "/quiz", label: "Quiz da" },
  { href: "/builder", label: "Build routine" },
];

export function SiteHeader() {
  const pathname = usePathname();
  return (
    <header className="site-header">
      <div className="container">
        <Link href="/" className="brand">
          Skin<span>Routine</span>
        </Link>
        <nav className="nav" aria-label="Điều hướng chính">
          {LINKS.map((link) => (
            <Link key={link.href} href={link.href} aria-current={pathname === link.href ? "page" : undefined}>
              {link.label}
            </Link>
          ))}
        </nav>
      </div>
    </header>
  );
}

export function SiteFooter() {
  const { meta } = useMeta();
  return (
    <footer className="site-footer">
      <div className="container">{meta?.disclaimer ?? FALLBACK_DISCLAIMER}</div>
    </footer>
  );
}

export function Disclaimer() {
  const { meta } = useMeta();
  return (
    <p className="notice notice-warn" role="note">
      {meta?.disclaimer ?? FALLBACK_DISCLAIMER}
    </p>
  );
}
