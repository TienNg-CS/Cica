import type {
  ActiveSpec,
  AiChatRequest,
  AiChatResponse,
  AiMeta,
  AiSolveRequest,
  AiSolveResponse,
  AuthResponse,
  CatalogQuery,
  DeviceSession,
  Preferences,
  Detected,
  Facets,
  LabelReadResult,
  Meta,
  PersonalInfo,
  Product,
  ProductDetail,
  ProductPage,
  Profile,
  Routine,
  ScoreResult,
  StoredFrame,
  User,
  UserProductInput,
  UserState,
} from "./types";
import { getLang } from "./i18n";

// "/api" goes through the Next.js server, which forwards to the backend (see next.config.mjs).
// Set NEXT_PUBLIC_API_URL only to call a backend directly instead.
export const API_URL = (process.env.NEXT_PUBLIC_API_URL || "/api").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: unknown,
  ) {
    super(`API ${status}`);
  }
}

async function request<T>(path: string, init?: RequestInit & { token?: string | null }): Promise<T> {
  const { token, ...rest } = init ?? {};
  const res = await fetch(`${API_URL}${path}`, {
    ...rest,
    headers: {
      "content-type": "application/json",
      "accept-language": getLang(),
      ...(token ? { authorization: `Bearer ${token}` } : {}),
      ...rest.headers,
    },
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new ApiError(res.status, body?.detail ?? body);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

/** Turn an API error into a sentence for the person (the backend answers in the chosen language). */
export function errorMessage(error: unknown, fallback: string): string {
  const en = getLang() === "en";
  if (!(error instanceof ApiError)) return en ? "Could not reach the server." : "Không kết nối được máy chủ.";
  const detail = error.detail;
  if (typeof detail === "string") return detail;
  if (error.status >= 500) {
    return en
      ? `Server error (code ${error.status}). Check the terminal running the backend for details.`
      : `Máy chủ gặp lỗi (mã ${error.status}). Xem terminal đang chạy backend để biết chi tiết.`;
  }
  if (Array.isArray(detail) && detail.length > 0) {
    const msg = String(detail[0]?.msg ?? "");
    return msg.replace(/^Value error, /, "") || fallback;
  }
  return fallback;
}

export const api = {
  meta: () => request<Meta>("/meta"),

  products: (params: CatalogQuery & { limit?: number; offset?: number }, signal?: AbortSignal) => {
    const search = new URLSearchParams();
    for (const [key, value] of Object.entries(params)) {
      if (value === undefined || value === null || value === "") continue;
      if (Array.isArray(value)) value.forEach((v) => search.append(key, String(v)));
      else search.set(key, String(value));
    }
    if (!search.has("limit")) search.set("limit", "20");
    return request<ProductPage>(`/products?${search}`, { signal });
  },

  facets: () => request<Facets>("/products/facets"),

  product: (id: string) => request<Product>(`/products/${encodeURIComponent(id)}`),
  /** Ingredient explanations; pass the person's profile to have their allergies marked. */
  productDetail: (id: string, signal?: AbortSignal, avoid?: Profile | null, token?: string | null) => {
    const search = new URLSearchParams();
    avoid?.allergens.forEach((v) => search.append("allergen", v));
    avoid?.avoid_actives.forEach((v) => search.append("avoid_active", v));
    avoid?.avoid_ingredients.forEach((v) => search.append("avoid_ingredient", v));
    const qs = search.toString();
    return request<ProductDetail>(`/products/${encodeURIComponent(id)}/ingredients${qs ? `?${qs}` : ""}`, { signal, token });
  },

  /** Send the token when the routine may hold the person's own products ("u-..." ids). */
  score: (profile: Profile, routine: Routine, signal?: AbortSignal, token?: string | null) =>
    request<ScoreResult>("/score", { method: "POST", body: JSON.stringify({ profile, routine }), signal, token }),

  frame: (id: string) => request<StoredFrame>(`/frames/${encodeURIComponent(id)}`),

  register: (email: string, password: string) =>
    request<AuthResponse>("/auth/register", { method: "POST", body: JSON.stringify({ email, password }) }),
  login: (email: string, password: string) =>
    request<AuthResponse>("/auth/login", { method: "POST", body: JSON.stringify({ email, password }) }),
  logout: (token: string) => request<void>("/auth/logout", { method: "POST", token }),
  me: (token: string) => request<User>("/auth/me", { token }),
  authConfig: () => request<{ google_client_id: string | null }>("/auth/config"),
  googleLogin: (credential: string) =>
    request<AuthResponse>("/auth/google", { method: "POST", body: JSON.stringify({ credential }) }),
  changePassword: (token: string, currentPassword: string | null, newPassword: string) =>
    request<void>("/auth/change-password", {
      method: "POST",
      body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
      token,
    }),
  forgotPassword: (email: string) =>
    request<{ message: string }>("/auth/forgot-password", { method: "POST", body: JSON.stringify({ email }) }),
  resetPassword: (resetToken: string, newPassword: string) =>
    request<void>("/auth/reset-password", {
      method: "POST",
      body: JSON.stringify({ token: resetToken, new_password: newPassword }),
    }),
  uploadAvatar: (token: string, image: Blob) =>
    request<User>("/me/avatar", { method: "PUT", body: image, token, headers: { "content-type": image.type } }),
  deleteAvatar: (token: string) => request<User>("/me/avatar", { method: "DELETE", token }),
  getInfo: (token: string) => request<PersonalInfo>("/me/info", { token }),
  putInfo: (token: string, info: PersonalInfo) =>
    request<PersonalInfo>("/me/info", { method: "PUT", body: JSON.stringify(info), token }),
  getPreferences: (token: string) => request<Preferences>("/me/preferences", { token }),
  putPreferences: (token: string, prefs: Preferences) =>
    request<Preferences>("/me/preferences", { method: "PUT", body: JSON.stringify(prefs), token }),
  sessions: (token: string) => request<DeviceSession[]>("/me/sessions", { token }),
  revokeSession: (token: string, id: string) => request<void>(`/me/sessions/${encodeURIComponent(id)}`, { method: "DELETE", token }),
  revokeOtherSessions: (token: string) => request<{ revoked: number }>("/me/sessions/revoke-others", { method: "POST", token }),
  deleteAccount: (token: string, confirmEmail: string, password: string | null) =>
    request<void>("/me/delete", { method: "POST", body: JSON.stringify({ confirm_email: confirmEmail, password }), token }),
  getState: (token: string) => request<UserState>("/me/state", { token }),
  putProfile: (token: string, profile: Profile) =>
    request<Profile>("/me/profile", { method: "PUT", body: JSON.stringify(profile), token }),
  putState: (token: string, state: UserState) =>
    request<UserState>("/me/state", { method: "PUT", body: JSON.stringify(state), token }),

  // Products the person added themselves.
  myProducts: (token: string) => request<Product[]>("/me/products", { token }),
  createMyProduct: (token: string, input: UserProductInput) =>
    request<Product>("/me/products", { method: "POST", body: JSON.stringify(input), token }),
  updateMyProduct: (token: string, id: string, input: UserProductInput) =>
    request<Product>(`/me/products/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify(input), token }),
  deleteMyProduct: (token: string, id: string) =>
    request<void>(`/me/products/${encodeURIComponent(id)}`, { method: "DELETE", token }),
  previewMyProduct: (token: string, input: { ingredients: string[]; actives: ActiveSpec[] }, signal?: AbortSignal) =>
    request<Detected>("/me/products/preview", { method: "POST", body: JSON.stringify(input), token, signal }),
  /** Ask the AI to read the label from a front and a back photo (already shrunk in the browser). */
  readLabel: async (token: string, front: Blob, back: Blob) => {
    const [f, b] = await Promise.all([toBase64(front), toBase64(back)]);
    return request<LabelReadResult>("/me/products/read-label", {
      method: "POST",
      body: JSON.stringify({ front: { media_type: front.type, data: f }, back: { media_type: back.type, data: b } }),
      token,
    });
  },

  aiMeta: () => request<AiMeta>("/ai/meta"),
  aiChat: (payload: AiChatRequest, signal?: AbortSignal) =>
    request<AiChatResponse>("/ai/chat", { method: "POST", body: JSON.stringify(payload), signal }),
  aiSolve: (payload: AiSolveRequest, signal?: AbortSignal) =>
    request<AiSolveResponse>("/ai/solve", { method: "POST", body: JSON.stringify(payload), signal }),
};

function toBase64(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).replace(/^data:[^,]*,/, ""));
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
}

export function formatVnd(amount: number | null | undefined): string {
  if (getLang() === "en") return amount == null ? "No price" : amount.toLocaleString("en-US") + " ₫";
  if (amount == null) return "Chưa có giá";
  return amount.toLocaleString("vi-VN") + "đ";
}

/** Full URL for an image path returned by the API (e.g. a profile picture). */
export function apiAsset(path: string | null | undefined): string | undefined {
  return path ? `${API_URL}${path}` : undefined;
}
