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
    return { clip: null, loop: "once" };
  }
  switch (mood) {
    case "greeting":
    case "replied":
      return { clip: "Wave_One_Hand", loop: "once" };
    case "thinking":
      return { clip: "Running", loop: "repeat" };
    case "idle":
    case "alert":
      return { clip: null, loop: "once" };
  }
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
