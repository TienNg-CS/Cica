// Shared route and cookie constants used by the proxy (proxy.ts), Server Components and client guards.

export const SESSION_COOKIE = "skincare_session";
export const LANG_COOKIE = "skincare_lang";

// /welcome is the landing page that signed-out visitors see at the bare address.
export const PUBLIC_PATHS = ["/welcome", "/login", "/forgot-password", "/reset-password"] as const;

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

/** Where a signed-out visitor of `pathname` is sent: the bare address shows the landing page, deeper links sign in first. */
export function loginUrlFor(pathname: string, search = ""): string {
  const here = pathname + (search ? (search.startsWith("?") ? search : `?${search}`) : "");
  return here === "/" || here === "" ? "/welcome" : `/login?next=${encodeURIComponent(here)}`;
}
