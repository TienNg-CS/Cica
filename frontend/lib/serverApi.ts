// Server-side API helpers for Next.js Server Components.
// Reads the HttpOnly session cookie via next/headers and talks directly to BACKEND_URL.
// Request-scoped React cache() deduplicates calls shared between RootLayout and page components.

import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { cache } from "react";

import type { Lang } from "./i18n";
import { LANG_COOKIE, loginUrlFor, SESSION_COOKIE } from "./routes";
import type {
  AiChatSummary,
  AiMeta,
  CatalogQuery,
  Facets,
  Meta,
  Product,
  ProductPage,
  Profile,
  Routine,
  ScoreResult,
  StoredFrame,
  User,
  UserState,
} from "./types";

const BACKEND_URL = (process.env.BACKEND_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

export const getServerLang = cache(async (): Promise<Lang> => {
  const store = await cookies();
  return store.get(LANG_COOKIE)?.value === "en" ? "en" : "vi";
});

export const getSessionCookie = cache(async (): Promise<string | null> => {
  const store = await cookies();
  return store.get(SESSION_COOKIE)?.value ?? null;
});

async function serverFetch<T>(
  path: string,
  init?: RequestInit & { auth?: boolean },
): Promise<T | null> {
  const { auth = false, ...rest } = init ?? {};
  const lang = await getServerLang();
  const token = auth ? await getSessionCookie() : null;
  if (auth && !token) return null;

  try {
    const res = await fetch(`${BACKEND_URL}${path}`, {
      ...rest,
      cache: "no-store",
      headers: {
        "content-type": "application/json",
        "accept-language": lang,
        ...(token ? { authorization: `Bearer ${token}` } : {}),
        ...rest.headers,
      },
    });
    if (!res.ok) return null;
    if (res.status === 204) return null;
    return (await res.json()) as T;
  } catch {
    return null;
  }
}

/** Verify the session cookie against /auth/me (deduplicated per request). */
export const getServerUser = cache(async (): Promise<User | null> => {
  return serverFetch<User>("/auth/me", { auth: true });
});

/** Guard for protected Server Component pages: redirects to /login if session is missing or expired. */
export async function requireServerUser(pathname: string, search = ""): Promise<User> {
  const user = await getServerUser();
  if (!user) {
    redirect(loginUrlFor(pathname, search));
  }
  return user;
}

export const getServerMeta = cache(async (): Promise<Meta | null> => {
  return serverFetch<Meta>("/meta");
});

export const getServerState = cache(async (): Promise<UserState | null> => {
  return serverFetch<UserState>("/me/state", { auth: true });
});

export const getServerMyProducts = cache(async (): Promise<Product[] | null> => {
  return serverFetch<Product[]>("/me/products", { auth: true });
});

export async function getServerScore(profile: Profile, routine: Routine): Promise<ScoreResult | null> {
  const token = await getSessionCookie();
  return serverFetch<ScoreResult>("/score", {
    method: "POST",
    body: JSON.stringify({ profile, routine }),
    auth: Boolean(token),
  });
}

export async function getServerFrame(id: string): Promise<StoredFrame | null> {
  return serverFetch<StoredFrame>(`/frames/${encodeURIComponent(id)}`);
}

export const getServerFacets = cache(async (): Promise<Facets | null> => {
  return serverFetch<Facets>("/products/facets");
});

export async function getServerProducts(
  params: CatalogQuery & { limit?: number; offset?: number },
): Promise<ProductPage | null> {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") continue;
    if (Array.isArray(value)) value.forEach((v) => search.append(key, String(v)));
    else search.set(key, String(value));
  }
  if (!search.has("limit")) search.set("limit", "24");
  return serverFetch<ProductPage>(`/products?${search}`);
}

export const getServerAiMeta = cache(async (): Promise<AiMeta | null> => {
  return serverFetch<AiMeta>("/ai/meta");
});

export const getServerAiChats = cache(async (): Promise<AiChatSummary[]> => {
  return (await serverFetch<AiChatSummary[]>("/me/ai-chats", { auth: true })) ?? [];
});

