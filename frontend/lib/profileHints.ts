// Plain-language hints shown next to each skin profile option.

export const SKIN_HINTS: Record<string, string> = {
  oily: "Bóng dầu toàn mặt, lỗ chân lông to",
  dry: "Căng, dễ bong tróc, ít dầu",
  combination: "Dầu vùng chữ T, má thường hoặc khô",
  normal: "Cân bằng, ít khi khó chịu",
};

export const SENSITIVITY_HINTS: Record<string, string> = {
  low: "Hiếm khi đỏ rát khi đổi sản phẩm",
  medium: "Thỉnh thoảng châm chích, ửng đỏ",
  high: "Dễ đỏ, rát, nổi mẩn với sản phẩm mới",
};

export const EXPERIENCE_HINTS: Record<string, string> = {
  beginner: "Chủ yếu rửa mặt, dưỡng ẩm, chống nắng",
  intermediate: "Đã dùng serum, BHA hoặc vitamin C",
  advanced: "Quen dùng retinoid, acid đều đặn",
};

export const BUDGET_PRESETS = [500_000, 1_000_000, 2_000_000, 3_000_000];
