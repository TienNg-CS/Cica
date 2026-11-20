import type { Meta, Product, ProductPage, Profile, Routine, ScoreResult, StoredFrame } from "./types";

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: unknown,
  ) {
    super(`API ${status}`);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: { "content-type": "application/json", ...init?.headers },
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new ApiError(res.status, body?.detail ?? body);
  }
  return res.json() as Promise<T>;
}

export const api = {
  meta: () => request<Meta>("/meta"),

  products: (params: { q?: string; category?: string; limit?: number; offset?: number }, signal?: AbortSignal) => {
    const search = new URLSearchParams();
    if (params.q) search.set("q", params.q);
    if (params.category) search.set("category", params.category);
    search.set("limit", String(params.limit ?? 20));
    search.set("offset", String(params.offset ?? 0));
    return request<ProductPage>(`/products?${search}`, { signal });
  },

  product: (id: string) => request<Product>(`/products/${encodeURIComponent(id)}`),

  score: (profile: Profile, routine: Routine, signal?: AbortSignal) =>
    request<ScoreResult>("/score", { method: "POST", body: JSON.stringify({ profile, routine }), signal }),

  frame: (id: string) => request<StoredFrame>(`/frames/${encodeURIComponent(id)}`),
};

export function formatVnd(amount: number | null | undefined): string {
  if (amount == null) return "Chưa có giá";
  return amount.toLocaleString("vi-VN") + "đ";
}
