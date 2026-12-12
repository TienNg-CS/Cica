export type CicaMood = "greeting" | "idle" | "thinking" | "replied" | "alert";

export type CicaBodyClip = "Wave_One_Hand" | "Walking" | "Running";

export const CICA_BLINK_CLIP = "Cica | Blink" as const;

export interface CicaMoodInput {
  thinking: boolean;
  messageCount: number;
  lastAssistantHardStop: boolean;
  justReplied: boolean;
}

export interface CicaBodyAction {
  clip: CicaBodyClip | null;
  loop: "once" | "repeat";
  clampWhenFinished: boolean;
}

export type CicaMascotSlot = "sidebar" | "compact" | null;

export const CICA_EXPRESSION_KEYS = [
  "EyeSmile",
  "MouthClose",
  "MouthSmile",
  "MouthO",
  "BrowThink",
  "BrowConcern",
  "EyeWide",
] as const;

export type CicaExpressionKey = (typeof CICA_EXPRESSION_KEYS)[number];
export type CicaExpressionWeights = Record<CicaExpressionKey, number>;

export interface CicaExpressionInput {
  mood: CicaMood;
  isTyping: boolean;
  isWaving: boolean;
}

export interface PointerPoint {
  x: number;
  y: number;
}

const STATUS_COPY: Record<CicaMood, { vi: string; en: string }> = {
  greeting: {
    vi: "Cica sẵn sàng hỗ trợ bạn!",
    en: "Cica is ready to help!",
  },
  idle: {
    vi: "Bấm vào Cica để vẫy tay nhé",
    en: "Click Cica to say hi",
  },
  thinking: {
    vi: "Cica đang tra cứu & phân tích...",
    en: "Cica is researching & analyzing...",
  },
  replied: {
    vi: "Cica gửi gợi ý cho bạn rồi nè!",
    en: "Cica has your answer ready!",
  },
  alert: {
    vi: "Lưu ý an toàn — cần xem kỹ",
    en: "Safety notice — please review",
  },
};

export function deriveCicaMood(input: CicaMoodInput): CicaMood {
  if (input.thinking) return "thinking";
  if (input.lastAssistantHardStop) return "alert";
  if (input.messageCount <= 1) return "greeting";
  if (input.justReplied) return "replied";
  return "idle";
}

export function selectBodyClip(mood: CicaMood, reducedMotion: boolean): CicaBodyAction {
  if (reducedMotion) {
    return { clip: null, loop: "once", clampWhenFinished: false };
  }
  if (mood === "greeting") {
    return { clip: "Wave_One_Hand", loop: "once", clampWhenFinished: true };
  }
  return { clip: null, loop: "once", clampWhenFinished: false };
}

export function cicaStatusCopy(mood: CicaMood): { vi: string; en: string } {
  return STATUS_COPY[mood];
}

export function isClickNotDrag(start: PointerPoint, end: PointerPoint, thresholdPx = 6): boolean {
  return Math.hypot(end.x - start.x, end.y - start.y) <= thresholdPx;
}

export function computeNextBlinkDelayMs(random01: number): number {
  const clamped = Math.min(1, Math.max(0, random01));
  return Math.round(3500 + clamped * 2000);
}

export function selectActiveMascotSlot(isDesktopLg: boolean | null): CicaMascotSlot {
  if (isDesktopLg === null) return null;
  return isDesktopLg ? "sidebar" : "compact";
}

export function isCicaHeadBoneName(name: string): boolean {
  return name === "mixamorigHead" || name === "mixamorig:Head";
}

export function shouldReduceCicaMotion(osReduced: boolean, prefMotion: string | undefined): boolean {
  return osReduced || prefMotion === "reduce";
}

const ZERO_EXPRESSION: CicaExpressionWeights = {
  EyeSmile: 0,
  MouthClose: 0,
  MouthSmile: 0,
  MouthO: 0,
  BrowThink: 0,
  BrowConcern: 0,
  EyeWide: 0,
};

export function selectFacialExpression(input: CicaExpressionInput): CicaExpressionWeights {
  if (input.mood === "alert") {
    return { ...ZERO_EXPRESSION, MouthClose: 0.92, BrowConcern: 0.85 };
  }
  if (input.mood === "thinking") {
    return { ...ZERO_EXPRESSION, MouthClose: 0.45, MouthO: 0.35, BrowThink: 0.85 };
  }
  if (input.isWaving || input.mood === "greeting" || input.mood === "replied") {
    return {
      ...ZERO_EXPRESSION,
      EyeSmile: input.mood === "replied" ? 0.85 : 0.72,
      MouthSmile: input.mood === "replied" ? 0.9 : 0.8,
      EyeWide: input.isWaving ? 0.12 : 0,
    };
  }
  if (input.isTyping) {
    return { ...ZERO_EXPRESSION, MouthClose: 0.75, EyeWide: 0.35 };
  }
  return { ...ZERO_EXPRESSION, MouthClose: 0.9, MouthSmile: 0.25 };
}
