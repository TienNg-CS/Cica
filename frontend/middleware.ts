import { NextResponse, type NextRequest } from "next/server";

import { isPublicPath, loginUrlFor, SESSION_COOKIE } from "@/lib/routes";

/**
 * Server-side route guard: visitors without a session cookie are redirected to /login
 * before any page renders, avoiding client-side "Checking sign-in..." flashes.
 *
 * Full session verification against the backend happens in Server Components (lib/serverApi.ts)
 * so an expired or revoked cookie is caught without risking a redirect loop on /login.
 */
export function middleware(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  if (isPublicPath(pathname)) {
    return NextResponse.next();
  }

  const hasSession = Boolean(request.cookies.get(SESSION_COOKIE)?.value);
  if (!hasSession) {
    const target = new URL(loginUrlFor(pathname, search), request.url);
    return NextResponse.redirect(target);
  }

  return NextResponse.next();
}

export const config = {
  // Run on app pages only — skip /api proxy routes, Next.js internals, and static files.
  matcher: ["/((?!api|_next/static|_next/image|favicon.ico|.*\\..*).*)"],
};
