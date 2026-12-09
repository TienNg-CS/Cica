import type { Text } from "./i18n";

// Plain-language hints shown next to each skin profile option.

export const SKIN_HINTS: Record<string, Text> = {
  oily: { vi: "Bóng dầu toàn mặt, lỗ chân lông to", en: "Shiny all over, large pores" },
  dry: { vi: "Căng, dễ bong tróc, ít dầu", en: "Tight, flakes easily, little oil" },
  combination: { vi: "Dầu vùng chữ T, má thường hoặc khô", en: "Oily T-zone, normal or dry cheeks" },
  normal: { vi: "Cân bằng, ít khi khó chịu", en: "Balanced, rarely uncomfortable" },
};

export const SENSITIVITY_HINTS: Record<string, Text> = {
  low: { vi: "Hiếm khi đỏ rát khi đổi sản phẩm", en: "Rarely red or stinging with new products" },
  medium: { vi: "Thỉnh thoảng châm chích, ửng đỏ", en: "Sometimes stings or turns red" },
  high: { vi: "Dễ đỏ, rát, nổi mẩn với sản phẩm mới", en: "Often red, stinging or bumpy with new products" },
};

export const EXPERIENCE_HINTS: Record<string, Text> = {
  beginner: { vi: "Chủ yếu rửa mặt, dưỡng ẩm, chống nắng", en: "Mostly cleanser, moisturizer, sunscreen" },
  intermediate: { vi: "Đã dùng serum, BHA hoặc vitamin C", en: "Have used serums, BHA or vitamin C" },
  advanced: { vi: "Quen dùng retinoid, acid đều đặn", en: "Use retinoids and acids regularly" },
};

export const BUDGET_PRESETS = [500_000, 1_000_000, 2_000_000, 3_000_000];
