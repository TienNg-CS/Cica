"""Display labels in Vietnamese and English, served to the frontend via GET /meta.

Indexing a `Labels` dict returns the text in the current request's language (see i18n.py).
"""

from .i18n import T, Labels
from .models import ActiveClass, AllergenGroup, Category, Concern, Experience, Makeup, Sensitivity, SkinType, Texture, Weather

SKIN_TYPE = Labels({
    SkinType.oily: ("Da dầu", "Oily skin"),
    SkinType.dry: ("Da khô", "Dry skin"),
    SkinType.combination: ("Da hỗn hợp", "Combination skin"),
    SkinType.normal: ("Da thường", "Normal skin"),
})

SENSITIVITY = Labels({
    Sensitivity.low: ("Ít nhạy cảm", "Not very sensitive"),
    Sensitivity.medium: ("Hơi nhạy cảm", "Somewhat sensitive"),
    Sensitivity.high: ("Rất nhạy cảm", "Very sensitive"),
})

EXPERIENCE = Labels({
    Experience.beginner: ("Mới bắt đầu", "Just starting out"),
    Experience.intermediate: ("Đã dùng vài hoạt chất", "Tried a few actives"),
    Experience.advanced: ("Dùng hoạt chất thường xuyên", "Use actives regularly"),
})

WEATHER = Labels({
    Weather.hot_humid: ("Nóng ẩm, hay ra ngoài", "Hot and humid, often outdoors"),
    Weather.ac_office: ("Ngồi máy lạnh nhiều", "Mostly in air conditioning"),
    Weather.cold_dry: ("Hanh khô, se lạnh", "Cold and dry"),
})

MAKEUP = Labels({
    Makeup.none: ("Không trang điểm", "No makeup"),
    Makeup.sometimes: ("Thỉnh thoảng", "Sometimes"),
    Makeup.daily: ("Hằng ngày, lớp mỏng", "Daily, light"),
    Makeup.heavy: ("Hằng ngày, lớp dày / chống trôi", "Daily, full or long-wear"),
})

CONCERN = Labels({
    Concern.acne: ("Mụn", "Acne"),
    Concern.pores: ("Lỗ chân lông, mụn đầu đen", "Pores, blackheads"),
    Concern.dark_spots: ("Thâm, sạm", "Dark spots"),
    Concern.dullness: ("Da xỉn màu", "Dullness"),
    Concern.dehydration: ("Thiếu nước, bong tróc", "Dehydration, flaking"),
    Concern.aging: ("Lão hoá, nếp nhăn", "Aging, wrinkles"),
    Concern.redness: ("Đỏ, dễ kích ứng", "Redness, easily irritated"),
    Concern.oiliness: ("Bóng dầu", "Oiliness"),
})

CATEGORY = Labels({
    Category.makeup_remover: ("Tẩy trang", "Makeup remover"),
    Category.cleanser: ("Sữa rửa mặt", "Cleanser"),
    Category.toner: ("Toner", "Toner"),
    Category.essence: ("Essence", "Essence"),
    Category.serum: ("Serum", "Serum"),
    Category.treatment: ("Đặc trị", "Treatment"),
    Category.eye_cream: ("Kem mắt", "Eye cream"),
    Category.moisturizer: ("Kem dưỡng ẩm", "Moisturizer"),
    Category.sunscreen: ("Kem chống nắng", "Sunscreen"),
})

TEXTURE = Labels({
    Texture.liquid: ("Dạng nước", "Liquid"),
    Texture.gel: ("Gel", "Gel"),
    Texture.foam: ("Bọt", "Foam"),
    Texture.lotion: ("Lotion", "Lotion"),
    Texture.cream: ("Kem", "Cream"),
    Texture.balm: ("Balm", "Balm"),
    Texture.oil: ("Dầu", "Oil"),
})

ACTIVE = Labels({
    ActiveClass.retinoid: ("Retinoid", "Retinoid"),
    ActiveClass.aha: ("AHA", "AHA"),
    ActiveClass.bha: ("BHA", "BHA"),
    ActiveClass.pha: ("PHA", "PHA"),
    ActiveClass.vitamin_c: ("Vitamin C (L-AA)", "Vitamin C (L-AA)"),
    ActiveClass.vitamin_c_derivative: ("Dẫn xuất vitamin C", "Vitamin C derivative"),
    ActiveClass.niacinamide: ("Niacinamide", "Niacinamide"),
    ActiveClass.benzoyl_peroxide: ("Benzoyl peroxide", "Benzoyl peroxide"),
    ActiveClass.azelaic_acid: ("Azelaic acid", "Azelaic acid"),
    ActiveClass.tranexamic_acid: ("Tranexamic acid", "Tranexamic acid"),
    ActiveClass.arbutin: ("Arbutin", "Arbutin"),
    ActiveClass.hyaluronic_acid: ("Hyaluronic acid", "Hyaluronic acid"),
    ActiveClass.ceramide: ("Ceramide", "Ceramide"),
    ActiveClass.centella: ("Rau má (Centella)", "Centella"),
    ActiveClass.panthenol: ("Panthenol (B5)", "Panthenol (B5)"),
    ActiveClass.peptide: ("Peptide", "Peptide"),
    ActiveClass.zinc: ("Kẽm", "Zinc"),
    ActiveClass.sulfur: ("Lưu huỳnh (Sulfur)", "Sulfur"),
    ActiveClass.bakuchiol: ("Bakuchiol", "Bakuchiol"),
    ActiveClass.kojic_acid: ("Kojic acid", "Kojic acid"),
    ActiveClass.thiamidol: ("Thiamidol", "Thiamidol"),
    ActiveClass.glutathione: ("Glutathione", "Glutathione"),
    ActiveClass.coq10: ("Idebenone / CoQ10", "Idebenone / CoQ10"),
    ActiveClass.melasyl: ("Melasyl", "Melasyl"),
    ActiveClass.clay: ("Đất sét khoáng", "Mineral clay"),
    ActiveClass.hydrocolloid: ("Hydrocolloid (dán mụn)", "Hydrocolloid (pimple patch)"),
    ActiveClass.ipmp: ("IPMP (Isopropyl Methylphenol)", "IPMP (isopropyl methylphenol)"),
    ActiveClass.hocl: ("HOCl (Hypochlorous acid)", "HOCl (hypochlorous acid)"),
    ActiveClass.liposome: ("Bọc Liposome", "Liposome delivery"),
    ActiveClass.nad_nmn: ("NAD+ / NMN", "NAD+ / NMN"),
    ActiveClass.peeling_gel: ("Peeling Gel", "Peeling gel"),
    ActiveClass.uv_filter: ("Màng lọc UV", "UV filters"),
    ActiveClass.vitamin_k: ("Vitamin K / Haloxyl", "Vitamin K / Haloxyl"),
    ActiveClass.plant_oil: ("Dầu thực vật", "Plant oils"),
    ActiveClass.ferulic: ("Ferulic acid + Vitamin E", "Ferulic acid + vitamin E"),
    ActiveClass.symwhite: ("SymWhite 377", "SymWhite 377"),
    ActiveClass.nag_astaxanthin: ("NAG / Astaxanthin", "NAG / astaxanthin"),
    ActiveClass.squalane: ("Squalane", "Squalane"),
    ActiveClass.urea_nmf: ("NMF / Urea", "NMF / urea"),
    ActiveClass.ectoin: ("Ectoin", "Ectoin"),
    ActiveClass.collagen: ("Collagen", "Collagen"),
    ActiveClass.snail: ("Dịch ốc sên (Snail)", "Snail mucin"),
    ActiveClass.propolis_green_tea: ("Keo ong / Trà xanh", "Propolis / green tea"),
    ActiveClass.tea_tree_heartleaf: ("Tràm trà / Diếp cá", "Tea tree / heartleaf"),
    ActiveClass.ferment: ("Lên men / Lợi khuẩn", "Ferments / probiotics"),
    ActiveClass.enzyme: ("Enzyme sinh học", "Enzymes"),
    ActiveClass.spicule: ("Spicule (Vi kim)", "Spicules (micro-needles)"),
    ActiveClass.pdrn: ("PDRN (Cá hồi)", "PDRN (salmon DNA)"),
    ActiveClass.exosome: ("Exosome", "Exosomes"),
    ActiveClass.caffeine: ("Caffeine", "Caffeine"),
})

ALLERGEN = Labels({
    AllergenGroup.essential_oil: ("Tinh dầu", "Essential oils"),
    AllergenGroup.drying_alcohol: ("Cồn khô (alcohol denat)", "Drying alcohol (alcohol denat)"),
    AllergenGroup.paraben: ("Paraben", "Parabens"),
    AllergenGroup.isothiazolinone: ("MI/MCI (isothiazolinone)", "MI/MCI (isothiazolinones)"),
    AllergenGroup.formaldehyde_releaser: ("Chất giải phóng formaldehyde", "Formaldehyde releasers"),
    AllergenGroup.lanolin: ("Lanolin (mỡ cừu)", "Lanolin"),
    AllergenGroup.propylene_glycol: ("Propylene glycol", "Propylene glycol"),
    AllergenGroup.cocamidopropyl_betaine: ("Cocamidopropyl betaine", "Cocamidopropyl betaine"),
    AllergenGroup.sulfate: ("Sulfate tạo bọt (SLS, SLES)", "Foaming sulfates (SLS, SLES)"),
    AllergenGroup.chemical_uv_filter: ("Màng lọc UV hoá học", "Chemical UV filters"),
})

SESSION = Labels({"am": ("buổi sáng", "morning"), "pm": ("buổi tối", "evening")})

_DAYS = [("T2", "Mon"), ("T3", "Tue"), ("T4", "Wed"), ("T5", "Thu"), ("T6", "Fri"), ("T7", "Sat"), ("CN", "Sun")]


def day(index: int) -> str:
    vi, en = _DAYS[index]
    return T(vi, en)


def disclaimer() -> str:
    return T(
        "Thông tin chỉ mang tính tham khảo cho chăm sóc da thông thường. "
        "Nếu bạn đang mang thai, cho con bú, dùng thuốc da liễu kê đơn hoặc có bệnh da nền nặng, "
        "hãy hỏi ý kiến bác sĩ da liễu.",
        "For general skincare reference only. "
        "If you are pregnant, breastfeeding, using prescription skin medication or have a serious skin condition, "
        "please ask a dermatologist.",
    )


def meta() -> dict:
    return {
        "skin_types": SKIN_TYPE.options(),
        "sensitivities": SENSITIVITY.options(),
        "experiences": EXPERIENCE.options(),
        "weathers": WEATHER.options(),
        "makeups": MAKEUP.options(),
        "concerns": CONCERN.options(),
        "categories": CATEGORY.options(),
        "textures": TEXTURE.options(),
        "actives": ACTIVE.options(),
        "allergens": ALLERGEN.options(),
        "days": [{"value": str(i), "label": day(i)} for i in range(len(_DAYS))],
        "disclaimer": disclaimer(),
    }
