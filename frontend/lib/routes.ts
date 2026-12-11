// Shared route and cookie constants used by the proxy (proxy.ts), Server Components and client guards.

export const SESSION_COOKIE = "skincare_session";
export const LANG_COOKIE = "skincare_lang";

export const PUBLIC_PATHS = ["/login", "/forgot-password", "/reset-password"] as const;

export function isPublicPath(pathname: string): boolean {
  return PUBLIC_PATHS.some((p) => pathname === p || pathname.startsWith(`${p}/`));
}

/** Only allow redirects inside this site, never back to /login. */
export function safeNextTarget(next: string | null | undefined): string {
  if (next && next.startsWith("/") && !next.startsWith("//") && !next.startsWith("/login")) {
    return next;
  }
  return "/";
}

export function loginUrlFor(pathname: string, search = ""): string {
  const here = pathname + (search ? (search.startsWith("?") ? search : `?${search}`) : "");
  return here === "/" || here === "" ? "/login" : `/login?next=${encodeURIComponent(here)}`;
}
