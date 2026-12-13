export type CicaMood = "greeting" | "idle" | "thinking" | "replied" | "alert";

export type CicaClipName =
  | "Cica Idle"
  | "Cica Wave"
  | "Cica Listen"
  | "Cica Nod"
  | "Cica Explain"
  | "Cica Thinking"
  | "Cica Happy"
  | "Cica Shy";

export interface CicaMoodInput {
  thinking: boolean;
  messageCount: number;
  lastAssistantHardStop: boolean;
  justReplied: boolean;
}

export interface CicaClipSelection {
  clip: CicaClipName;
  loop: "once" | "repeat";
  paused: boolean;
}

export interface PointerPoint {
  x: number;
  y: number;
}

export interface BoxSize {
  width: number;
  height: number;
}

export interface BilingualText {
  vi: string;
  en: string;
}

export interface CicaPokeReaction {
  clip: CicaClipName;
  line: BilingualText;
}

const STATUS_COPY: Record<CicaMood, BilingualText> = {
  greeting: {
    vi: "Chào cậu! Hôm nay da thế nào nè?",
    en: "Hi! How is your skin feeling today?",
  },
  idle: {
    vi: "Bấm vào Cica chơi hoặc hỏi tớ nha!",
    en: "Tap Cica or ask me anything!",
  },
  thinking: {
    vi: "Đợi xíu, Cica đang soi hoạt chất & kho sản phẩm...",
    en: "Hold on, Cica is researching actives & products...",
  },
  replied: {
    vi: "Cica giải thích xong rồi nè!",
    en: "Cica has your answer ready!",
  },
  alert: {
    vi: "Khoan đã, lưu ý an toàn này cần xem kỹ nha!",
    en: "Hold on — please review this safety notice!",
  },
};

const POKE_REACTIONS: readonly CicaPokeReaction[] = [
  {
    clip: "Cica Wave",
    line: {
      vi: "Chào cậu nè! Cần Cica tìm sản phẩm gì không?",
      en: "Hi there! Want me to look up a product?",
    },
  },
  {
    clip: "Cica Happy",
    line: {
      vi: "Hehe, chăm da đều đặn là da xinh lên liền á!",
      en: "Hehe, consistent care brings out your best glow!",
    },
  },
  {
    clip: "Cica Shy",
    line: {
      vi: "Á, cậu chọc hoài làm Cica ngại quá đi mất...",
      en: "Aww, keep poking and you'll make me shy...",
    },
  },
  {
    clip: "Cica Nod",
    line: {
      vi: "Rõ rồi! Cứ hỏi thành phần hay routine nhé!",
      en: "Got it! Ask me about any active or routine!",
    },
  },
];

export function deriveCicaMood(input: CicaMoodInput): CicaMood {
  if (input.thinking) return "thinking";
  if (input.lastAssistantHardStop) return "alert";
  if (input.messageCount <= 1) return "greeting";
  if (input.justReplied) return "replied";
  return "idle";
}

export function selectCicaClip(input: {
  mood: CicaMood;
  isTyping: boolean;
  reducedMotion: boolean;
}): CicaClipSelection {
  if (input.reducedMotion) {
    return { clip: "Cica Idle", loop: "repeat", paused: true };
  }
  switch (input.mood) {
    case "thinking":
      return { clip: "Cica Thinking", loop: "repeat", paused: false };
    case "alert":
      return { clip: "Cica Listen", loop: "repeat", paused: false };
    case "replied":
      return { clip: "Cica Explain", loop: "once", paused: false };
    case "greeting":
      return input.isTyping
        ? { clip: "Cica Listen", loop: "repeat", paused: false }
        : { clip: "Cica Wave", loop: "once", paused: false };
    case "idle":
      return input.isTyping
        ? { clip: "Cica Listen", loop: "repeat", paused: false }
        : { clip: "Cica Idle", loop: "repeat", paused: false };
  }
}

export function selectPokeReaction(pokeCount: number): CicaPokeReaction {
  const safeIdx = ((Math.floor(pokeCount) % POKE_REACTIONS.length) + POKE_REACTIONS.length) % POKE_REACTIONS.length;
  return POKE_REACTIONS[safeIdx];
}

export function cicaStatusCopy(mood: CicaMood, isTyping = false): BilingualText {
  if (isTyping && (mood === "idle" || mood === "greeting")) {
    return {
      vi: "Cica đang chăm chú lắng nghe cậu nè...",
      en: "Cica is listening closely...",
    };
  }
  return STATUS_COPY[mood];
}

export function isClickNotDrag(start: PointerPoint, end: PointerPoint, thresholdPx = 6): boolean {
  return Math.hypot(end.x - start.x, end.y - start.y) <= thresholdPx;
}

export function computeNextBlinkDelayMs(random01: number): number {
  const clamped = Math.min(1, Math.max(0, random01));
  return Math.round(3500 + clamped * 2000);
}

export function isCicaHeadBoneName(name: string): boolean {
  return name === "Head" || name === "mixamorigHead" || name === "mixamorig:Head";
}

export function shouldReduceCicaMotion(_osReduced: boolean, prefMotion: string | undefined): boolean {
  // Only freeze Cica when the user explicitly selects "Reduce motion" in-app preferences;
  // Windows battery saver / performance settings often report prefers-reduced-motion: reduce by default.
  return prefMotion === "reduce";
}

export function clampFloatPosition(
  pos: PointerPoint,
  viewport: BoxSize,
  widget: BoxSize,
  margin = 12,
): PointerPoint {
  const maxX = Math.max(margin, viewport.width - widget.width - margin);
  const maxY = Math.max(margin, viewport.height - widget.height - margin);
  return {
    x: Math.min(maxX, Math.max(margin, pos.x)),
    y: Math.min(maxY, Math.max(margin, pos.y)),
  };
}

export function computeFloatWaypoints(viewport: BoxSize, widget: BoxSize): PointerPoint[] {
  const margin = 18;
  const topSafe = 78;
  const bottomSafe = 112; // stay clear of the chat composer bar
  const rightX = Math.max(margin, viewport.width - widget.width - margin);
  const bottomY = Math.max(topSafe, viewport.height - widget.height - bottomSafe);
  const midY = Math.max(topSafe, Math.round((topSafe + bottomY) * 0.48));
  const upperY = Math.min(bottomY, topSafe + 24);

  const points: PointerPoint[] = [
    { x: rightX, y: bottomY },
    { x: Math.max(margin, rightX - 28), y: midY },
    { x: rightX, y: upperY },
  ];

  // On wide desktop screens, Cica can also glide gently over to the lower-left sidebar edge
  if (viewport.width >= 1024) {
    points.push({ x: margin + 8, y: bottomY });
  }

  return points.map((p) => clampFloatPosition(p, viewport, widget, margin));
}
