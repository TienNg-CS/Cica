"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";

import { useAuth } from "@/lib/auth";
import { useMeta } from "@/lib/meta";

const FALLBACK_DISCLAIMER =
  "Thông tin chỉ mang tính tham khảo cho chăm sóc da thông thường. Nếu bạn đang mang thai, cho con bú, " +
  "dùng thuốc da liễu kê đơn hoặc có bệnh da nền nặng, hãy hỏi ý kiến bác sĩ da liễu.";

const LINKS = [
  { href: "/", label: "Trang chủ" },
  { href: "/ai", label: "Trợ lý AI" },
  { href: "/builder", label: "Routine builder" },
  { href: "/products", label: "Kho sản phẩm" },
];

function AccountMenu() {
  const { status, user, logout } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  if (status === "loading") return null;
  if (status === "signed-in" && user) {
    return (
      <div className="account">
        <Link
          href="/account"
          className="account-link"
          title={user.email}
          aria-current={pathname === "/account" ? "page" : undefined}
        >
          <span className="avatar avatar-sm" aria-hidden="true">
            {user.email.slice(0, 1).toUpperCase()}
          </span>
          <span className="account-email">{user.email}</span>
        </Link>
        <button
          type="button"
          className="btn btn-sm"
          onClick={async () => {
            await logout();
            router.push("/login");
          }}
        >
          Đăng xuất
        </button>
      </div>
    );
  }
  return (
    <Link href="/login" className="btn btn-sm btn-primary" aria-current={pathname === "/login" ? "page" : undefined}>
      Đăng nhập
    </Link>
  );
}

export function SiteHeader() {
  const pathname = usePathname();
  const { status } = useAuth();
  const signedIn = status === "signed-in";
  return (
    <header className="site-header">
      <div className="container">
        <Link href={signedIn ? "/" : "/login"} className="brand">
          Skin<span>Routine</span>
        </Link>
        {signedIn && (
          <nav className="nav" aria-label="Điều hướng chính">
            {LINKS.map((link) => (
              <Link key={link.href} href={link.href} aria-current={pathname === link.href ? "page" : undefined}>
                {link.label}
              </Link>
            ))}
          </nav>
        )}
        {pathname !== "/login" && <AccountMenu />}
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
