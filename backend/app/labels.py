"""Vietnamese display labels, served to the frontend via GET /meta."""

from .models import ActiveClass, Category, Concern, Experience, Sensitivity, SkinType, Texture

SKIN_TYPE = {
    SkinType.oily: "Da dầu",
    SkinType.dry: "Da khô",
    SkinType.combination: "Da hỗn hợp",
    SkinType.normal: "Da thường",
}

SENSITIVITY = {
    Sensitivity.low: "Ít nhạy cảm",
    Sensitivity.medium: "Hơi nhạy cảm",
    Sensitivity.high: "Rất nhạy cảm",
}

EXPERIENCE = {
    Experience.beginner: "Mới bắt đầu",
    Experience.intermediate: "Đã dùng vài hoạt chất",
    Experience.advanced: "Dùng hoạt chất thường xuyên",
}

CONCERN = {
    Concern.acne: "Mụn",
    Concern.pores: "Lỗ chân lông, mụn đầu đen",
    Concern.dark_spots: "Thâm, sạm",
    Concern.dullness: "Da xỉn màu",
    Concern.dehydration: "Thiếu nước, bong tróc",
    Concern.aging: "Lão hoá, nếp nhăn",
    Concern.redness: "Đỏ, dễ kích ứng",
    Concern.oiliness: "Bóng dầu",
}

CATEGORY = {
    Category.makeup_remover: "Tẩy trang",
    Category.cleanser: "Sữa rửa mặt",
    Category.toner: "Toner",
    Category.essence: "Essence",
    Category.serum: "Serum",
    Category.treatment: "Đặc trị",
    Category.eye_cream: "Kem mắt",
    Category.moisturizer: "Kem dưỡng ẩm",
    Category.sunscreen: "Kem chống nắng",
}

TEXTURE = {
    Texture.liquid: "Dạng nước",
    Texture.gel: "Gel",
    Texture.foam: "Bọt",
    Texture.lotion: "Lotion",
    Texture.cream: "Kem",
    Texture.balm: "Balm",
    Texture.oil: "Dầu",
}

ACTIVE = {
    ActiveClass.retinoid: "Retinoid",
    ActiveClass.aha: "AHA",
    ActiveClass.bha: "BHA",
    ActiveClass.pha: "PHA",
    ActiveClass.vitamin_c: "Vitamin C (L-AA)",
    ActiveClass.vitamin_c_derivative: "Dẫn xuất vitamin C",
    ActiveClass.niacinamide: "Niacinamide",
    ActiveClass.benzoyl_peroxide: "Benzoyl peroxide",
    ActiveClass.azelaic_acid: "Azelaic acid",
    ActiveClass.tranexamic_acid: "Tranexamic acid",
    ActiveClass.arbutin: "Arbutin",
    ActiveClass.hyaluronic_acid: "Hyaluronic acid",
    ActiveClass.ceramide: "Ceramide",
    ActiveClass.centella: "Rau má (Centella)",
    ActiveClass.panthenol: "Panthenol (B5)",
    ActiveClass.peptide: "Peptide",
    ActiveClass.zinc: "Kẽm",
}

SESSION = {"am": "buổi sáng", "pm": "buổi tối"}

DAYS = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]

DISCLAIMER = (
    "Thông tin chỉ mang tính tham khảo cho chăm sóc da thông thường. "
    "Nếu bạn đang mang thai, cho con bú, dùng thuốc da liễu kê đơn hoặc có bệnh da nền nặng, "
    "hãy hỏi ý kiến bác sĩ da liễu."
)


def as_options(mapping: dict) -> list[dict[str, str]]:
    return [{"value": key.value, "label": label} for key, label in mapping.items()]


def meta() -> dict:
    return {
        "skin_types": as_options(SKIN_TYPE),
        "sensitivities": as_options(SENSITIVITY),
        "experiences": as_options(EXPERIENCE),
        "concerns": as_options(CONCERN),
        "categories": as_options(CATEGORY),
        "textures": as_options(TEXTURE),
        "actives": as_options(ACTIVE),
        "days": [{"value": str(i), "label": d} for i, d in enumerate(DAYS)],
        "disclaimer": DISCLAIMER,
    }
