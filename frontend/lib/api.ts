import type {
  ActiveSpec,
  AiChatDetail,
  AiChatRequest,
  AiChatResponse,
  AiChatStoredMessage,
  AiChatSummary,
  AiFeedbackRequest,
  AiFeedbackResponse,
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
  RankedProductPage,
  Profile,
  RegisterPendingResponse,
  Routine,
  ScoreResult,
  StoredFrame,
  User,
  UserProductInput,
  UserState,
  VerificationSentResponse,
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

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const rest = init ?? {};
  const res = await fetch(`${API_URL}${path}`, {
    ...rest,
    credentials: "include",
    headers: {
      "content-type": "application/json",
      "accept-language": getLang(),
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

  /** Product search for the builder: best fit for this skin profile first, each with its score. */
  productsForMe: (
    profile: Profile,
    params: { q?: string; category?: string; limit?: number; offset?: number },
    signal?: AbortSignal,
  ) => {
    const search = new URLSearchParams();
    for (const [key, value] of Object.entries(params)) {
      if (value === undefined || value === null || value === "") continue;
      search.set(key, String(value));
    }
    if (!search.has("limit")) search.set("limit", "20");
    return request<RankedProductPage>(`/products/for-me?${search}`, { method: "POST", body: JSON.stringify({ profile }), signal });
  },

  facets: () => request<Facets>("/products/facets"),

  product: (id: string) => request<Product>(`/products/${encodeURIComponent(id)}`),
  /** Ingredient explanations; pass the person's profile to have their allergies marked. */
  productDetail: (id: string, signal?: AbortSignal, avoid?: Profile | null) => {
    const search = new URLSearchParams();
    avoid?.allergens.forEach((v) => search.append("allergen", v));
    avoid?.avoid_actives.forEach((v) => search.append("avoid_active", v));
    avoid?.avoid_ingredients.forEach((v) => search.append("avoid_ingredient", v));
    const qs = search.toString();
    return request<ProductDetail>(`/products/${encodeURIComponent(id)}/ingredients${qs ? `?${qs}` : ""}`, { signal });
  },

  score: (profile: Profile, routine: Routine, signal?: AbortSignal) =>
    request<ScoreResult>("/score", { method: "POST", body: JSON.stringify({ profile, routine }), signal }),

  frame: (id: string) => request<StoredFrame>(`/frames/${encodeURIComponent(id)}`),

  register: (email: string, password: string) =>
    request<RegisterPendingResponse>("/auth/register", { method: "POST", body: JSON.stringify({ email, password }) }),
  verifyEmail: (email: string, code: string) =>
    request<AuthResponse>("/auth/verify-email", { method: "POST", body: JSON.stringify({ email, code }) }),
  resendVerification: (email: string) =>
    request<VerificationSentResponse>("/auth/resend-verification", { method: "POST", body: JSON.stringify({ email }) }),
  login: (email: string, password: string) =>
    request<AuthResponse>("/auth/login", { method: "POST", body: JSON.stringify({ email, password }) }),
  logout: () => request<void>("/auth/logout", { method: "POST" }),
  me: () => request<User>("/auth/me"),
  authConfig: () => request<{ google_client_id: string | null }>("/auth/config"),
  googleLogin: (credential: string) =>
    request<AuthResponse>("/auth/google", { method: "POST", body: JSON.stringify({ credential }) }),
  requestPasswordChangeCode: (currentPassword: string | null) =>
    request<VerificationSentResponse>("/auth/change-password/request-code", {
      method: "POST",
      body: JSON.stringify({ current_password: currentPassword }),
    }),
  changePassword: (currentPassword: string | null, newPassword: string, code: string) =>
    request<void>("/auth/change-password", {
      method: "POST",
      body: JSON.stringify({ current_password: currentPassword, new_password: newPassword, code }),
    }),
  forgotPassword: (email: string) =>
    request<{ message: string }>("/auth/forgot-password", { method: "POST", body: JSON.stringify({ email }) }),
  resetPassword: (resetToken: string, newPassword: string) =>
    request<void>("/auth/reset-password", {
      method: "POST",
      body: JSON.stringify({ token: resetToken, new_password: newPassword }),
    }),
  uploadAvatar: (image: Blob) =>
    request<User>("/me/avatar", { method: "PUT", body: image, headers: { "content-type": image.type } }),
  deleteAvatar: () => request<User>("/me/avatar", { method: "DELETE" }),
  getInfo: () => request<PersonalInfo>("/me/info"),
  putInfo: (info: PersonalInfo) => request<PersonalInfo>("/me/info", { method: "PUT", body: JSON.stringify(info) }),
  getPreferences: () => request<Preferences>("/me/preferences"),
  putPreferences: (prefs: Preferences) =>
    request<Preferences>("/me/preferences", { method: "PUT", body: JSON.stringify(prefs) }),
  sessions: () => request<DeviceSession[]>("/me/sessions"),
  revokeSession: (id: string) => request<void>(`/me/sessions/${encodeURIComponent(id)}`, { method: "DELETE" }),
  revokeOtherSessions: () => request<{ revoked: number }>("/me/sessions/revoke-others", { method: "POST" }),
  deleteAccount: (confirmEmail: string, password: string | null) =>
    request<void>("/me/delete", { method: "POST", body: JSON.stringify({ confirm_email: confirmEmail, password }) }),
  getState: () => request<UserState>("/me/state"),
  putProfile: (profile: Profile) =>
    request<Profile>("/me/profile", { method: "PUT", body: JSON.stringify(profile) }),
  putState: (state: UserState) =>
    request<UserState>("/me/state", { method: "PUT", body: JSON.stringify(state) }),

  // Products the person added themselves.
  myProducts: () => request<Product[]>("/me/products"),
  createMyProduct: (input: UserProductInput) =>
    request<Product>("/me/products", { method: "POST", body: JSON.stringify(input) }),
  updateMyProduct: (id: string, input: UserProductInput) =>
    request<Product>(`/me/products/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify(input) }),
  deleteMyProduct: (id: string) =>
    request<void>(`/me/products/${encodeURIComponent(id)}`, { method: "DELETE" }),
  previewMyProduct: (
    input: { ingredients: string[]; actives: ActiveSpec[]; name?: string; category?: string | null; texture?: string | null },
    signal?: AbortSignal,
  ) =>
    request<Detected>("/me/products/preview", { method: "POST", body: JSON.stringify(input), signal }),
  /** Ask the AI to read the label from a front and a back photo (already shrunk in the browser). */
  readLabel: async (front: Blob, back: Blob) => {
    const [f, b] = await Promise.all([toBase64(front), toBase64(back)]);
    return request<LabelReadResult>("/me/products/read-label", {
      method: "POST",
      body: JSON.stringify({ front: { media_type: front.type, data: f }, back: { media_type: back.type, data: b } }),
    });
  },

  aiMeta: () => request<AiMeta>("/ai/meta"),
  aiChat: (payload: AiChatRequest, signal?: AbortSignal) =>
    request<AiChatResponse>("/ai/chat", { method: "POST", body: JSON.stringify(payload), signal }),
  aiChatStream: async (
    payload: AiChatRequest,
    handlers: {
      onStatus?: (stage: string, tool?: string) => void;
      onDelta?: (text: string) => void;
    },
    signal?: AbortSignal,
  ): Promise<AiChatResponse> => {
    const res = await fetch(`${API_URL}/ai/chat/stream`, {
      method: "POST",
      credentials: "include",
      headers: {
        "content-type": "application/json",
        accept: "text/event-stream",
        "accept-language": getLang(),
      },
      body: JSON.stringify(payload),
      signal,
    });
    if (!res.ok) {
      const body = await res.json().catch(() => null);
      throw new ApiError(res.status, body?.detail ?? body);
    }
    if (!res.body) {
      return request<AiChatResponse>("/ai/chat", { method: "POST", body: JSON.stringify(payload), signal });
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let finalResponse: AiChatResponse | null = null;

    const processBlock = (block: string) => {
      let eventName = "message";
      const dataLines: string[] = [];
      for (const rawLine of block.split(/\r?\n/)) {
        if (rawLine.startsWith("event:")) {
          eventName = rawLine.slice(6).trim();
        } else if (rawLine.startsWith("data:")) {
          dataLines.push(rawLine.slice(5).trimStart());
        }
      }
      if (dataLines.length === 0) return;
      const rawData = dataLines.join("\n");
      let parsed: Record<string, unknown>;
      try {
        parsed = JSON.parse(rawData) as Record<string, unknown>;
      } catch {
        return;
      }
      if (eventName === "status" && typeof parsed.stage === "string") {
        handlers.onStatus?.(parsed.stage, typeof parsed.tool === "string" ? parsed.tool : undefined);
      } else if (eventName === "delta" && typeof parsed.text === "string") {
        handlers.onDelta?.(parsed.text);
      } else if (eventName === "done") {
        finalResponse = parsed as unknown as AiChatResponse;
      }
    };

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let sepIdx = buffer.indexOf("\n\n");
        while (sepIdx !== -1) {
          const block = buffer.slice(0, sepIdx);
          buffer = buffer.slice(sepIdx + 2);
          if (block.trim()) processBlock(block);
          sepIdx = buffer.indexOf("\n\n");
        }
      }
      if (buffer.trim()) processBlock(buffer);
    } finally {
      reader.releaseLock();
    }
    if (!finalResponse) {
      throw new ApiError(502, "Incomplete stream response");
    }
    return finalResponse;
  },
  aiSolve: (payload: AiSolveRequest, signal?: AbortSignal) =>
    request<AiSolveResponse>("/ai/solve", { method: "POST", body: JSON.stringify(payload), signal }),
  aiFeedback: (payload: AiFeedbackRequest) =>
    request<AiFeedbackResponse>("/ai/feedback", { method: "POST", body: JSON.stringify(payload) }),

  aiChats: () => request<AiChatSummary[]>("/me/ai-chats"),
  aiChatDetail: (id: string, signal?: AbortSignal) =>
    request<AiChatDetail>(`/me/ai-chats/${encodeURIComponent(id)}`, { signal }),
  createAiChat: (messages: AiChatStoredMessage[], title?: string) =>
    request<AiChatDetail>("/me/ai-chats", { method: "POST", body: JSON.stringify({ title, messages }) }),
  updateAiChat: (id: string, messages: AiChatStoredMessage[], title?: string) =>
    request<AiChatDetail>(`/me/ai-chats/${encodeURIComponent(id)}`, {
      method: "PUT",
      body: JSON.stringify({ title, messages }),
    }),
  renameAiChat: (id: string, title: string) =>
    request<AiChatSummary>(`/me/ai-chats/${encodeURIComponent(id)}`, {
      method: "PATCH",
      body: JSON.stringify({ title }),
    }),
  deleteAiChat: (id: string) =>
    request<void>(`/me/ai-chats/${encodeURIComponent(id)}`, { method: "DELETE" }),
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
