"""Explain each INCI ingredient of a product in plain Vietnamese.

Descriptions are short, general notes for everyday skincare, matched by name
patterns. The scorer does not read them; it relies on `scoring.kb`, whose
active and irritant detection is reused here so the two never disagree.
"""

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel

from .labels import ACTIVE
from .models import ActiveClass, ProductOut
from .scoring import kb

Role = Literal[
    "active",
    "solvent",
    "humectant",
    "emollient",
    "occlusive",
    "barrier",
    "soothing",
    "antioxidant",
    "uv_filter",
    "surfactant",
    "emulsifier",
    "texture",
    "preservative",
    "ph_adjuster",
    "chelator",
    "extract",
    "fragrance",
    "other",
]

ROLE_LABELS: dict[str, str] = {
    "active": "Hoạt chất",
    "solvent": "Dung môi",
    "humectant": "Cấp ẩm",
    "emollient": "Làm mềm da",
    "occlusive": "Khoá ẩm",
    "barrier": "Phục hồi hàng rào da",
    "soothing": "Làm dịu",
    "antioxidant": "Chống oxy hoá",
    "uv_filter": "Màng lọc UV",
    "surfactant": "Làm sạch",
    "emulsifier": "Nhũ hoá",
    "texture": "Tạo kết cấu",
    "preservative": "Bảo quản",
    "ph_adjuster": "Điều chỉnh pH",
    "chelator": "Ổn định công thức",
    "extract": "Chiết xuất thực vật",
    "fragrance": "Hương liệu",
    "other": "Khác",
}

Flag = Literal["fragrance", "fragrance_allergen", "drying_alcohol", "essential_oil", "comedogenic", "harsh_surfactant"]

FLAG_NOTES: dict[str, str] = {
    "fragrance": "Hương liệu là nguyên nhân kích ứng hay gặp ở da nhạy cảm.",
    "fragrance_allergen": "Chất tạo mùi thuộc nhóm dễ gây dị ứng, châu Âu bắt buộc ghi trên nhãn.",
    "drying_alcohol": "Đứng cao trong bảng thành phần nên có thể làm khô da.",
    "essential_oil": "Tinh dầu có thể gây kích ứng, nhất là với da nhạy cảm.",
    "comedogenic": "Có thể gây bít tắc lỗ chân lông ở da dầu, da mụn.",
    "harsh_surfactant": "Chất tẩy rửa mạnh, dễ làm khô và kích ứng da.",
}

ACTIVE_NOTES: dict[ActiveClass, str] = {
    ActiveClass.retinoid: "Dẫn xuất vitamin A, thúc đẩy tái tạo tế bào, giảm mụn và nếp nhăn. Dùng buổi tối, tăng dần tần suất.",
    ActiveClass.aha: "Axit tẩy tế bào chết trên bề mặt, giúp da sáng và mịn. Làm da nhạy nắng hơn.",
    ActiveClass.bha: "Axit tan trong dầu, làm sạch sâu lỗ chân lông, giảm mụn đầu đen.",
    ActiveClass.pha: "Axit tẩy tế bào chết phân tử lớn, dịu hơn AHA, hợp da nhạy cảm.",
    ActiveClass.vitamin_c: "Vitamin C nguyên chất, chống oxy hoá mạnh, làm mờ thâm. Dễ bị oxy hoá và có thể châm chích.",
    ActiveClass.vitamin_c_derivative: "Dạng vitamin C ổn định hơn, dịu hơn, giúp làm sáng da.",
    ActiveClass.niacinamide: "Vitamin B3, giúp kiềm dầu, se lỗ chân lông, mờ thâm và củng cố hàng rào da.",
    ActiveClass.benzoyl_peroxide: "Diệt vi khuẩn gây mụn. Có thể làm khô da và làm bạc màu vải.",
    ActiveClass.azelaic_acid: "Giảm mụn, giảm đỏ và mờ thâm, khá dịu với da nhạy cảm.",
    ActiveClass.tranexamic_acid: "Giúp mờ thâm nám và vết thâm sau mụn.",
    ActiveClass.arbutin: "Ức chế sắc tố, giúp mờ thâm và làm đều màu da.",
    ActiveClass.hyaluronic_acid: "Giữ nước rất tốt, giúp da căng mọng.",
    ActiveClass.ceramide: "Lipid tự nhiên của da, phục hồi hàng rào bảo vệ và giữ ẩm.",
    ActiveClass.centella: "Rau má, làm dịu và hỗ trợ phục hồi da.",
    ActiveClass.panthenol: "Vitamin B5, cấp ẩm và làm dịu da.",
    ActiveClass.peptide: "Chuỗi axit amin hỗ trợ da săn chắc.",
    ActiveClass.zinc: "Kẽm, giúp kiềm dầu và làm dịu da mụn.",
}

ACTIVE_ROLE: dict[ActiveClass, str] = {
    ActiveClass.hyaluronic_acid: "humectant",
    ActiveClass.panthenol: "humectant",
    ActiveClass.ceramide: "barrier",
    ActiveClass.centella: "soothing",
}


@dataclass(frozen=True)
class Entry:
    patterns: tuple[str, ...]
    role: str
    text: str
    exact: bool = False

    def matches(self, ing: str) -> bool:
        if self.exact:
            return ing in self.patterns
        return any(p in ing for p in self.patterns)


def E(patterns: str | tuple[str, ...], role: str, text: str, exact: bool = False) -> Entry:
    return Entry((patterns,) if isinstance(patterns, str) else patterns, role, text, exact)


# The first matching entry wins, so specific names come before general ones.
ENTRIES: list[Entry] = [
    # ---- water and water substitutes
    E(("aqua", "water", "aqua/water", "water/aqua", "eau"), "solvent", "Nước tinh khiết, nền hoà tan các thành phần khác.", exact=True),
    E(("flower water", "leaf water", "fruit water"), "extract", "Nước cất từ thực vật, dùng thay một phần nước, có thể có mùi nhẹ."),
    E("snail secretion filtrate", "soothing", "Dịch nhầy ốc sên, cấp ẩm và hỗ trợ phục hồi da."),
    E("juice", "humectant", "Nhựa hoặc nước ép thực vật, dùng thay nước, cấp ẩm nhẹ."),
    # ---- actives with a better-fitting description than the generic class note
    E("retinyl linoleate", "active", "Dạng retinoid este rất nhẹ, hỗ trợ chống lão hoá, ít kích ứng."),
    E("madecassoside", "soothing", "Hoạt chất chính của rau má, làm dịu và giúp da phục hồi."),
    # ---- humectants
    E("glycerin", "humectant", "Chất hút ẩm kinh điển, kéo nước vào da, rất lành tính."),
    E(("butylene glycol", "bg"), "humectant", "Chất giữ ẩm và giúp các thành phần khác thấm tốt hơn.", exact=True),
    E("butylene glycol", "humectant", "Chất giữ ẩm và giúp các thành phần khác thấm tốt hơn."),
    E(("propanediol", "methylpropanediol", "propylene glycol", "dipropylene glycol"), "humectant", "Glycol giữ ẩm, giúp công thức mỏng nhẹ và thấm nhanh."),
    E(("pentylene glycol", "1,2-hexanediol", "ethylhexylglycerin", "ethyl hexanediol", "caprylyl glycol"), "humectant", "Chất giữ ẩm đồng thời tăng hiệu quả bảo quản."),
    E("hexylene glycol", "solvent", "Dung môi giúp hoà tan thành phần và làm loãng công thức."),
    E("peg-8", "humectant", "Chất giữ ẩm gốc PEG, giúp kết cấu mượt.", exact=True),
    E("betaine", "humectant", "Chiết từ củ cải đường, giữ ẩm và giảm cảm giác châm chích.", exact=True),
    E("pantolactone", "humectant", "Thành phần đi kèm panthenol, hỗ trợ giữ ẩm."),
    E(("fructooligosaccharides", "mannitol", "xylitol", "rhamnose", "trehalose"), "humectant", "Đường tự nhiên, giữ ẩm và nuôi hệ vi sinh có lợi trên da."),
    E(("methyl gluceth", "methyl glucose ether"), "humectant", "Chất giữ ẩm gốc đường, cho cảm giác mềm không dính."),
    E(("sodium pca", "urea"), "humectant", "Thành phần giữ ẩm tự nhiên của da."),
    E(("natto gum", "tamarindus indica seed gum"), "humectant", "Polysaccharide tự nhiên, tạo màng giữ ẩm mỏng nhẹ."),
    E(("glycine", "arginine", "serine", "proline"), "humectant", "Axit amin, thành phần giữ ẩm tự nhiên của da.", exact=True),
    E(("hydrolyzed silk", "hydrolyzed collagen"), "humectant", "Protein thuỷ phân, tạo màng giữ ẩm và làm da mềm mượt."),
    E(("saccharomyces", "ferment", "lactobacillus", "bifida"), "humectant", "Dịch lên men, cấp ẩm và giúp da mịn, sáng hơn."),
    E("allantoin", "soothing", "Làm dịu và làm mềm da, hỗ trợ lành da."),
    # ---- barrier lipids
    E("cholesterol", "barrier", "Lipid có sẵn trong da, cùng ceramide phục hồi hàng rào bảo vệ."),
    E(("phytosphingosine", "sphingosine"), "barrier", "Tiền chất ceramide, hỗ trợ hàng rào da và có tính kháng khuẩn nhẹ."),
    # ---- soothing and antioxidants
    E("bisabolol", "soothing", "Chiết từ hoa cúc, làm dịu da kích ứng."),
    E(("glycyrrhizate", "glycyrrhetinate", "glycyrrhiza"), "soothing", "Dẫn xuất cam thảo, làm dịu và giảm đỏ."),
    E("dimethyl sulfone", "soothing", "MSM, hỗ trợ làm dịu và làm mềm da."),
    E("adenosine", "soothing", "Hỗ trợ giảm nếp nhăn, được công nhận ở Hàn Quốc cho mỹ phẩm chống lão hoá."),
    E("caffeine", "antioxidant", "Chống oxy hoá, giúp giảm bọng và quầng thâm nhẹ."),
    E(("tocopheryl acetate", "tocopherol"), "antioxidant", "Vitamin E, chống oxy hoá và giữ công thức không bị ôi."),
    E("bht", "antioxidant", "Chất chống oxy hoá giúp công thức bền, dùng lượng rất nhỏ.", exact=True),
    E(("epigallocatechin", "gallyl glucoside", "camellia sinensis"), "antioxidant", "Polyphenol trà xanh, chống oxy hoá và làm dịu."),
    E(("manganese gluconate", "copper gluconate", "magnesium gluconate"), "other", "Khoáng vi lượng, hỗ trợ quá trình tự bảo vệ của da."),
    # ---- UV filters
    E("zinc oxide", "uv_filter", "Màng lọc khoáng, chắn cả UVA và UVB, rất dịu."),
    E("titanium dioxide", "uv_filter", "Màng lọc khoáng, chắn tốt UVB và một phần UVA."),
    E("bis-ethylhexyloxyphenol methoxyphenyl triazine", "uv_filter", "Tinoshield/Tinosorb S, màng lọc phổ rộng UVA và UVB, rất bền."),
    E("methoxypropylamino cyclohexenylidene", "uv_filter", "Mexoryl 400, màng lọc chắn tia UVA dài."),
    E("diethylamino hydroxybenzoyl hexyl benzoate", "uv_filter", "Uvinul A Plus, màng lọc chắn tia UVA, bền với ánh sáng."),
    E("ethylhexyl triazone", "uv_filter", "Uvinul T 150, màng lọc chắn tia UVB, bền với ánh sáng."),
    E(("ethylhexyl methoxycinnamate", "octinoxate"), "uv_filter", "Màng lọc chắn tia UVB, kém bền dưới nắng nên thường đi kèm chất khác."),
    E(("butyl methoxydibenzoylmethane", "avobenzone"), "uv_filter", "Avobenzone, màng lọc UVA phổ biến."),
    E(("octocrylene", "homosalate", "ethylhexyl salicylate", "drometrizole", "methylene bis-benzotriazolyl"), "uv_filter", "Màng lọc tia UV hoá học."),
    # ---- fatty alcohols and acids (not drying)
    E(("cetearyl alcohol", "cetyl alcohol", "stearyl alcohol", "behenyl alcohol"), "emollient", "Cồn béo, làm mềm và tạo độ đặc. Không làm khô da như cồn thường."),
    E(("stearic acid", "myristic acid", "lauric acid", "palmitic acid"), "surfactant", "Axit béo, trong sữa rửa mặt kết hợp với kiềm tạo bọt làm sạch."),
    # ---- drying alcohol
    E(("alcohol", "alcohol denat", "alcohol denat.", "ethanol", "denatured alcohol"), "solvent", "Cồn (ethanol), giúp sản phẩm khô và thấm nhanh.", exact=True),
    E("isopropyl alcohol", "solvent", "Cồn isopropyl, bay hơi nhanh."),
    E("sd alcohol", "solvent", "Cồn biến tính, giúp sản phẩm khô và thấm nhanh."),
    # ---- emollients and occlusives
    E("petrolatum", "occlusive", "Vaseline, khoá ẩm mạnh nhất, rất lành tính."),
    E(("dimethicone", "cyclopentasiloxane", "cyclohexasiloxane"), "emollient", "Silicone tạo lớp màng mịn, khoá ẩm nhẹ, ít gây bít tắc."),
    E(("polymethylsilsesquioxane", "silica", "talc", "nylon-12"), "texture", "Bột siêu mịn, hút dầu và cho bề mặt mờ, mịn."),
    E("squalane", "emollient", "Dầu nhẹ giống dầu tự nhiên của da, làm mềm mà không nặng mặt."),
    E("caprylic/capric triglyceride", "emollient", "Dầu chiết từ dừa đã tinh chế, làm mềm da, nhẹ, hầu như không bít tắc."),
    E(("isopropyl myristate", "isopropyl palmitate", "isopropyl isostearate", "myristyl myristate"), "emollient", "Ester làm mềm, giúp kem tán dễ."),
    E(("diisopropyl sebacate", "dibutyl adipate", "isocetyl stearate", "isopropyl lauroyl sarcosinate", "c12-15 alkyl benzoate"), "emollient", "Ester nhẹ, làm mềm da và hoà tan màng lọc chống nắng."),
    E("hydrogenated polyisobutene", "emollient", "Dầu tổng hợp làm mềm, thay thế dầu khoáng."),
    E("isododecane", "emollient", "Dung môi dầu bay hơi nhanh, cho cảm giác khô thoáng."),
    E("butyrospermum parkii", "occlusive", "Bơ hạt mỡ (shea), nuôi dưỡng và khoá ẩm cho da khô."),
    E("simmondsia chinensis", "emollient", "Dầu jojoba, gần giống dầu tự nhiên của da."),
    E("olea europaea", "emollient", "Dầu ô liu, nuôi dưỡng da và hoà tan bụi bẩn, lớp trang điểm."),
    # ---- surfactants
    E("sodium laureth sulfate", "surfactant", "Chất làm sạch tạo bọt nhiều, dịu hơn SLS."),
    E(("sodium lauryl sulfate", "ammonium lauryl sulfate"), "surfactant", "Chất làm sạch tạo bọt mạnh."),
    E(("cocamidopropyl betaine", "cocamidopropyl hydroxysultaine", "coco-betaine", "cocoamphodiacetate", "cocoamphoacetate"), "surfactant", "Chất làm sạch lưỡng tính, dịu nhẹ, thường dùng để giảm độ gắt của chất tạo bọt."),
    E(("sarcosinate", "isethionate", "glutamate", "cocoyl taurate", "glucoside"), "surfactant", "Chất làm sạch dịu, gốc axit amin hoặc đường."),
    E("cetrimonium", "surfactant", "Chất hoạt động bề mặt cation, kháng khuẩn, dùng lượng nhỏ."),
    # ---- emulsifiers and solubilizers
    E(("poloxamer", "polysorbate", "polyglyceryl"), "emulsifier", "Chất nhũ hoá nhẹ, giúp hoà tan dầu vào nước hoặc làm sạch dịu."),
    E(("peg-", "ceteareth", "isoceteth", "sorbeth", "steareth", "glyceryl stearate", "sorbitan"), "emulsifier", "Chất nhũ hoá, giúp dầu và nước hoà vào nhau."),
    E("dimethyl isosorbide", "solvent", "Dung môi giúp hoạt chất thấm vào da tốt hơn."),
    E("ethoxydiglycol", "solvent", "Dung môi giúp hoạt chất thấm vào da tốt hơn."),
    # ---- texture
    E(("xanthan gum", "carbomer", "hydroxyethylcellulose", "polyacrylate", "polyacrylamide", "acryloyldimethyl", "cellulose gum", "sclerotium gum", "crosspolymer"), "texture", "Chất tạo gel và độ đặc cho sản phẩm."),
    E("maltodextrin", "texture", "Đường phức, tạo độ đặc và màng mịn."),
    E("sodium chloride", "texture", "Muối ăn, làm đặc sữa rửa mặt."),
    # ---- preservatives
    E("phenoxyethanol", "preservative", "Chất bảo quản phổ biến và an toàn ở nồng độ tối đa 1%."),
    E("paraben", "preservative", "Chất bảo quản có lịch sử dài, an toàn ở nồng độ cho phép."),
    E(("chlorphenesin", "sodium benzoate", "potassium sorbate", "benzyl alcohol", "polyaminopropyl biguanide", "dehydroacetic acid"), "preservative", "Chất bảo quản, ngăn vi khuẩn và nấm mốc phát triển."),
    E("piroctone olamine", "preservative", "Chất chống nấm, hỗ trợ bảo quản và giảm mụn do nấm."),
    # ---- pH and chelators
    E(("sodium hydroxide", "potassium hydroxide", "triethanolamine", "aminomethyl propanol", "tromethamine", "sodium citrate"), "ph_adjuster", "Điều chỉnh độ pH của sản phẩm, lượng dùng rất nhỏ."),
    E("citric acid", "ph_adjuster", "Axit chanh, điều chỉnh pH, lượng dùng rất nhỏ."),
    E(("edta", "sodium phytate"), "chelator", "Giữ công thức ổn định, giúp chất bảo quản hiệu quả hơn."),
    # ---- named plant extracts
    E("benincasa hispida", "extract", "Chiết xuất bí đao, làm dịu và hỗ trợ kiểm soát dầu."),
    E("cucumis sativus", "extract", "Chiết xuất dưa leo, làm dịu và cấp ẩm."),
    E("panax ginseng", "extract", "Chiết xuất nhân sâm, chống oxy hoá."),
    E("camellia oleifera", "extract", "Chiết xuất lá trà dầu, chống oxy hoá."),
    E("oryza sativa", "extract", "Chiết xuất gạo, giúp da mềm và sáng hơn."),
    E("citrus junos", "extract", "Chiết xuất quả yuzu, giàu vitamin C, giúp da tươi sáng."),
    E("aloe barbadensis", "soothing", "Lô hội, làm dịu và cấp ẩm."),
    # ---- fallbacks
    E("hyaluron", "humectant", "Dạng hyaluronic acid, giữ nước giúp da căng mọng."),
    E("hydrolyzed", "humectant", "Thành phần thuỷ phân, cấp ẩm và tạo màng mỏng."),
    E("extract", "extract", "Chiết xuất thực vật, thường bổ sung chất chống oxy hoá hoặc làm dịu."),
    E(("oil", "butter"), "emollient", "Dầu hoặc bơ thực vật, làm mềm và nuôi dưỡng da."),
]


class IngredientInfo(BaseModel):
    position: int
    name: str
    role: str
    role_label: str
    description: str
    active: ActiveClass | None = None
    active_label: str | None = None
    irritation: float | None = None
    flags: list[Flag] = []
    notes: list[str] = []


class ProductDetail(ProductOut):
    ingredient_details: list[IngredientInfo]
    roles: dict[str, str]


def _lookup(ing: str) -> Entry | None:
    return next((e for e in ENTRIES if e.matches(ing)), None)


def explain_one(raw: str, position: int, declared: dict[ActiveClass, float | None]) -> IngredientInfo:
    """`position` is 0-based; the result uses 1-based positions like a label."""
    ing = kb.normalize_inci(raw)
    flags: list[str] = []
    if ing in kb.FRAGRANCE:
        flags.append("fragrance")
    if ing in kb.FRAGRANCE_ALLERGENS:
        flags.append("fragrance_allergen")
    if kb.is_drying_alcohol(ing) and position < kb.DRYING_ALCOHOL_MAX_POSITION:
        flags.append("drying_alcohol")
    if kb.is_essential_oil(ing):
        flags.append("essential_oil")
    if any(p in ing for p in kb.COMEDOGENIC):
        flags.append("comedogenic")
    if any(p in ing for p in kb.HARSH_SURFACTANTS):
        flags.append("harsh_surfactant")

    entry = _lookup(ing)
    active = kb.match_active(ing)
    notes = [FLAG_NOTES[f] for f in flags]

    if "fragrance" in flags:
        role, text = "fragrance", "Hương liệu tổng hợp, chỉ tạo mùi, không có lợi cho da."
    elif "fragrance_allergen" in flags:
        role, text = "fragrance", "Chất tạo mùi tự nhiên hoặc tổng hợp."
    elif "essential_oil" in flags:
        role, text = "fragrance", "Tinh dầu thực vật, chủ yếu để tạo mùi."
    elif active is not None and (entry is None or entry.role not in ("active", "soothing")):
        role = ACTIVE_ROLE.get(active.cls, "active")
        text = ACTIVE_NOTES[active.cls]
    elif entry is not None:
        role, text = entry.role, entry.text
    else:
        role, text = "other", "Chưa có mô tả cho thành phần này."

    info = IngredientInfo(
        position=position + 1,
        name=raw,
        role=role,
        role_label=ROLE_LABELS[role],
        description=text,
        flags=flags,
        notes=notes,
    )
    if active is not None:
        info.active = active.cls
        info.active_label = ACTIVE[active.cls]
        info.irritation = kb.adjust_points(active.cls, active.points, declared.get(active.cls))
    return info


def explain(product: ProductOut) -> ProductDetail:
    declared = {spec.name: spec.percent for spec in product.actives}
    details = [explain_one(raw, i, declared) for i, raw in enumerate(product.ingredients) if raw.strip()]
    return ProductDetail(**product.model_dump(), ingredient_details=details, roles=ROLE_LABELS)
