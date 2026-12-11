"""Explain each INCI ingredient of a product in plain Vietnamese or English.

Descriptions are short, general notes for everyday skincare, matched by name
patterns. The scorer does not read them; it relies on `scoring.kb`, whose
active and irritant detection is reused here so the two never disagree.
"""

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel

from .i18n import T, Labels
from .labels import ACTIVE
from .models import ActiveClass, ProductOut
from .scoring import kb
from .scoring.allergens import Avoid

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

ROLE_LABELS = Labels({
    "active": ("Hoạt chất", "Active"),
    "solvent": ("Dung môi", "Solvent"),
    "humectant": ("Cấp ẩm", "Humectant"),
    "emollient": ("Làm mềm da", "Emollient"),
    "occlusive": ("Khoá ẩm", "Occlusive"),
    "barrier": ("Phục hồi hàng rào da", "Barrier repair"),
    "soothing": ("Làm dịu", "Soothing"),
    "antioxidant": ("Chống oxy hoá", "Antioxidant"),
    "uv_filter": ("Màng lọc UV", "UV filter"),
    "surfactant": ("Làm sạch", "Cleansing"),
    "emulsifier": ("Nhũ hoá", "Emulsifier"),
    "texture": ("Tạo kết cấu", "Texture"),
    "preservative": ("Bảo quản", "Preservative"),
    "ph_adjuster": ("Điều chỉnh pH", "pH adjuster"),
    "chelator": ("Ổn định công thức", "Stabilizer"),
    "extract": ("Chiết xuất thực vật", "Plant extract"),
    "fragrance": ("Hương liệu", "Fragrance"),
    "other": ("Khác", "Other"),
})

Flag = Literal[
    "fragrance", "fragrance_allergen", "drying_alcohol", "essential_oil", "comedogenic", "harsh_surfactant", "allergen"
]

FLAG_NOTES = Labels({
    "fragrance": ("Hương liệu là nguyên nhân kích ứng hay gặp ở da nhạy cảm.", "Fragrance is a common cause of irritation for sensitive skin."),
    "fragrance_allergen": ("Chất tạo mùi thuộc nhóm dễ gây dị ứng, châu Âu bắt buộc ghi trên nhãn.", "A scent ingredient known to cause allergies; the EU requires it on labels."),
    "drying_alcohol": ("Đứng cao trong bảng thành phần nên có thể làm khô da.", "High in the ingredient list, so it may dry the skin."),
    "essential_oil": ("Tinh dầu có thể gây kích ứng, nhất là với da nhạy cảm.", "Essential oils can irritate, especially sensitive skin."),
    "comedogenic": ("Có thể gây bít tắc lỗ chân lông ở da dầu, da mụn.", "May clog pores on oily or acne-prone skin."),
    "harsh_surfactant": ("Chất tẩy rửa mạnh, dễ làm khô và kích ứng da.", "A harsh cleanser that can dry and irritate the skin."),
})

ACTIVE_NOTES = Labels({
    ActiveClass.retinoid: ("Dẫn xuất vitamin A, thúc đẩy tái tạo tế bào, giảm mụn và nếp nhăn. Dùng buổi tối, tăng dần tần suất.", "A vitamin A derivative that speeds cell turnover, reducing acne and wrinkles. Use at night and build up slowly."),
    ActiveClass.aha: ("Axit tẩy tế bào chết trên bề mặt, giúp da sáng và mịn. Làm da nhạy nắng hơn.", "An acid that exfoliates the surface for brighter, smoother skin. Increases sun sensitivity."),
    ActiveClass.bha: ("Axit tan trong dầu, làm sạch sâu lỗ chân lông, giảm mụn đầu đen.", "An oil-soluble acid that cleans deep in pores and reduces blackheads."),
    ActiveClass.pha: ("Axit tẩy tế bào chết phân tử lớn, dịu hơn AHA, hợp da nhạy cảm.", "A large-molecule exfoliating acid, gentler than AHA and suited to sensitive skin."),
    ActiveClass.vitamin_c: ("Vitamin C nguyên chất, chống oxy hoá mạnh, làm mờ thâm. Dễ bị oxy hoá và có thể châm chích.", "Pure vitamin C, a strong antioxidant that fades dark spots. Oxidizes easily and may sting."),
    ActiveClass.vitamin_c_derivative: ("Dạng vitamin C ổn định hơn, dịu hơn, giúp làm sáng da.", "A more stable, gentler form of vitamin C that brightens the skin."),
    ActiveClass.niacinamide: ("Vitamin B3, giúp kiềm dầu, se lỗ chân lông, mờ thâm và củng cố hàng rào da.", "Vitamin B3; controls oil, refines pores, fades spots and strengthens the barrier."),
    ActiveClass.benzoyl_peroxide: ("Diệt vi khuẩn gây mụn. Có thể làm khô da và làm bạc màu vải.", "Kills acne bacteria. Can dry the skin and bleach fabric."),
    ActiveClass.azelaic_acid: ("Giảm mụn, giảm đỏ và mờ thâm, khá dịu với da nhạy cảm.", "Reduces acne, redness and dark spots; fairly gentle on sensitive skin."),
    ActiveClass.tranexamic_acid: ("Giúp mờ thâm nám và vết thâm sau mụn.", "Helps fade melasma and post-acne marks."),
    ActiveClass.arbutin: ("Ức chế sắc tố, giúp mờ thâm và làm đều màu da.", "Inhibits pigment to fade spots and even skin tone."),
    ActiveClass.hyaluronic_acid: ("Giữ nước rất tốt, giúp da căng mọng.", "Holds water very well for plump skin."),
    ActiveClass.ceramide: ("Lipid tự nhiên của da, phục hồi hàng rào bảo vệ và giữ ẩm.", "A natural skin lipid that repairs the barrier and holds moisture."),
    ActiveClass.centella: ("Rau má, làm dịu và hỗ trợ phục hồi da.", "Centella; soothes and supports skin repair."),
    ActiveClass.panthenol: ("Vitamin B5, cấp ẩm và làm dịu da.", "Vitamin B5; hydrates and soothes."),
    ActiveClass.peptide: ("Chuỗi axit amin hỗ trợ da săn chắc.", "Amino acid chains that support firmer skin."),
    ActiveClass.zinc: ("Kẽm, giúp kiềm dầu và làm dịu da mụn.", "Zinc; controls oil and calms acne-prone skin."),
    ActiveClass.sulfur: ("Lưu huỳnh, làm khô và giảm mụn viêm, hút dầu. Có mùi và dễ làm khô da.", "Sulfur dries out and calms breakouts and absorbs oil. Has a smell and can dry the skin."),
    ActiveClass.bakuchiol: ("Chiết xuất thực vật có tác dụng gần giống retinol nhưng dịu hơn, không làm da nhạy nắng.", "A plant extract that works somewhat like retinol but is gentler and doesn't make skin sun-sensitive."),
    ActiveClass.kojic_acid: ("Ức chế sắc tố, giúp mờ thâm nám. Có thể gây kích ứng nhẹ ở da nhạy cảm.", "Inhibits pigment to fade dark spots. May mildly irritate sensitive skin."),
    ActiveClass.thiamidol: ("Hoạt chất làm mờ đốm nâu, nám của Eucerin, dịu với da.", "Eucerin's dark-spot ingredient; fades brown spots and melasma, gentle on skin."),
    ActiveClass.glutathione: ("Chất chống oxy hoá, hỗ trợ làm sáng da và đều màu.", "An antioxidant that helps brighten and even out skin tone."),
})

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
    text_vi: str
    text_en: str
    exact: bool = False

    @property
    def text(self) -> str:
        return T(self.text_vi, self.text_en)

    def matches(self, ing: str) -> bool:
        if self.exact:
            return ing in self.patterns
        return any(p in ing for p in self.patterns)


def E(patterns: str | tuple[str, ...], role: str, vi: str, en: str, exact: bool = False) -> Entry:
    return Entry((patterns,) if isinstance(patterns, str) else patterns, role, vi, en, exact)


# The first matching entry wins, so specific names come before general ones.
ENTRIES: list[Entry] = [
    # ---- water and water substitutes
    E(("aqua", "water", "aqua/water", "water/aqua", "eau"), "solvent", "Nước tinh khiết, nền hoà tan các thành phần khác.", "Purified water, the base that dissolves the other ingredients.", exact=True),
    E(("flower water", "leaf water", "fruit water"), "extract", "Nước cất từ thực vật, dùng thay một phần nước, có thể có mùi nhẹ.", "Water distilled from plants, used in place of some water; may have a light scent."),
    E("snail secretion filtrate", "soothing", "Dịch nhầy ốc sên, cấp ẩm và hỗ trợ phục hồi da.", "Snail mucin; hydrates and supports skin repair."),
    E("juice", "humectant", "Nhựa hoặc nước ép thực vật, dùng thay nước, cấp ẩm nhẹ.", "Plant sap or juice used in place of water; lightly hydrating."),
    # ---- actives with a better-fitting description than the generic class note
    E("retinyl linoleate", "active", "Dạng retinoid este rất nhẹ, hỗ trợ chống lão hoá, ít kích ứng.", "A very mild retinoid ester; supports anti-aging with little irritation."),
    E("madecassoside", "soothing", "Hoạt chất chính của rau má, làm dịu và giúp da phục hồi.", "The main active of centella; soothes and helps skin recover."),
    # ---- humectants
    E("glycerin", "humectant", "Chất hút ẩm kinh điển, kéo nước vào da, rất lành tính.", "The classic humectant; draws water into the skin and is very gentle."),
    E(("butylene glycol", "bg"), "humectant", "Chất giữ ẩm và giúp các thành phần khác thấm tốt hơn.", "Holds moisture and helps other ingredients absorb.", exact=True),
    E("butylene glycol", "humectant", "Chất giữ ẩm và giúp các thành phần khác thấm tốt hơn.", "Holds moisture and helps other ingredients absorb."),
    E(("propanediol", "methylpropanediol", "propylene glycol", "dipropylene glycol"), "humectant", "Glycol giữ ẩm, giúp công thức mỏng nhẹ và thấm nhanh.", "A hydrating glycol that keeps the formula light and fast-absorbing."),
    E(("pentylene glycol", "1,2-hexanediol", "ethylhexylglycerin", "ethyl hexanediol", "caprylyl glycol"), "humectant", "Chất giữ ẩm đồng thời tăng hiệu quả bảo quản.", "Hydrates and also boosts the preservative system."),
    E("hexylene glycol", "solvent", "Dung môi giúp hoà tan thành phần và làm loãng công thức.", "A solvent that dissolves ingredients and thins the formula."),
    E("peg-8", "humectant", "Chất giữ ẩm gốc PEG, giúp kết cấu mượt.", "A PEG-based humectant for a silky texture.", exact=True),
    E("betaine", "humectant", "Chiết từ củ cải đường, giữ ẩm và giảm cảm giác châm chích.", "From sugar beet; holds moisture and reduces stinging.", exact=True),
    E("pantolactone", "humectant", "Thành phần đi kèm panthenol, hỗ trợ giữ ẩm.", "Comes with panthenol; supports hydration."),
    E(("fructooligosaccharides", "mannitol", "xylitol", "rhamnose", "trehalose"), "humectant", "Đường tự nhiên, giữ ẩm và nuôi hệ vi sinh có lợi trên da.", "Natural sugars; hydrate and feed the skin's good microbes."),
    E(("methyl gluceth", "methyl glucose ether"), "humectant", "Chất giữ ẩm gốc đường, cho cảm giác mềm không dính.", "A sugar-based humectant; soft and not sticky."),
    E(("sodium pca", "urea"), "humectant", "Thành phần giữ ẩm tự nhiên của da.", "Part of the skin's natural moisturizing factor."),
    E(("natto gum", "tamarindus indica seed gum"), "humectant", "Polysaccharide tự nhiên, tạo màng giữ ẩm mỏng nhẹ.", "A natural polysaccharide that forms a light, hydrating film."),
    E(("glycine", "arginine", "serine", "proline"), "humectant", "Axit amin, thành phần giữ ẩm tự nhiên của da.", "An amino acid, part of the skin's natural moisturizing factor.", exact=True),
    E(("hydrolyzed silk", "hydrolyzed collagen"), "humectant", "Protein thuỷ phân, tạo màng giữ ẩm và làm da mềm mượt.", "Hydrolyzed protein; forms a hydrating film and softens skin."),
    E(("saccharomyces", "ferment", "lactobacillus", "bifida"), "humectant", "Dịch lên men, cấp ẩm và giúp da mịn, sáng hơn.", "A ferment; hydrates and leaves skin smoother and brighter."),
    E("allantoin", "soothing", "Làm dịu và làm mềm da, hỗ trợ lành da.", "Soothes and softens skin, supports healing."),
    # ---- barrier lipids
    E("cholesterol", "barrier", "Lipid có sẵn trong da, cùng ceramide phục hồi hàng rào bảo vệ.", "A lipid found in skin; with ceramides it repairs the barrier."),
    E(("phytosphingosine", "sphingosine"), "barrier", "Tiền chất ceramide, hỗ trợ hàng rào da và có tính kháng khuẩn nhẹ.", "A ceramide precursor; supports the barrier and is mildly antibacterial."),
    # ---- soothing and antioxidants
    E("bisabolol", "soothing", "Chiết từ hoa cúc, làm dịu da kích ứng.", "From chamomile; soothes irritated skin."),
    E(("glycyrrhizate", "glycyrrhetinate", "glycyrrhiza"), "soothing", "Dẫn xuất cam thảo, làm dịu và giảm đỏ.", "A licorice derivative; soothes and reduces redness."),
    E("dimethyl sulfone", "soothing", "MSM, hỗ trợ làm dịu và làm mềm da.", "MSM; helps soothe and soften skin."),
    E("adenosine", "soothing", "Hỗ trợ giảm nếp nhăn, được công nhận ở Hàn Quốc cho mỹ phẩm chống lão hoá.", "Helps reduce wrinkles; approved in Korea for anti-aging cosmetics."),
    E("caffeine", "antioxidant", "Chống oxy hoá, giúp giảm bọng và quầng thâm nhẹ.", "An antioxidant that helps reduce puffiness and mild dark circles."),
    E(("tocopheryl acetate", "tocopherol"), "antioxidant", "Vitamin E, chống oxy hoá và giữ công thức không bị ôi.", "Vitamin E; an antioxidant that also keeps the formula from going rancid."),
    E("bht", "antioxidant", "Chất chống oxy hoá giúp công thức bền, dùng lượng rất nhỏ.", "An antioxidant that keeps the formula stable, used in tiny amounts.", exact=True),
    E(("epigallocatechin", "gallyl glucoside", "camellia sinensis"), "antioxidant", "Polyphenol trà xanh, chống oxy hoá và làm dịu.", "Green tea polyphenol; antioxidant and soothing."),
    E(("manganese gluconate", "copper gluconate", "magnesium gluconate"), "other", "Khoáng vi lượng, hỗ trợ quá trình tự bảo vệ của da.", "Trace minerals that support the skin's own defenses."),
    # ---- UV filters
    E("zinc oxide", "uv_filter", "Màng lọc khoáng, chắn cả UVA và UVB, rất dịu.", "Mineral filter; blocks both UVA and UVB and is very gentle."),
    E("titanium dioxide", "uv_filter", "Màng lọc khoáng, chắn tốt UVB và một phần UVA.", "Mineral filter; blocks UVB well and part of UVA."),
    E("bis-ethylhexyloxyphenol methoxyphenyl triazine", "uv_filter", "Tinoshield/Tinosorb S, màng lọc phổ rộng UVA và UVB, rất bền.", "Tinosorb S; a very stable broad-spectrum UVA and UVB filter."),
    E("methoxypropylamino cyclohexenylidene", "uv_filter", "Mexoryl 400, màng lọc chắn tia UVA dài.", "Mexoryl 400; filters long UVA rays."),
    E("diethylamino hydroxybenzoyl hexyl benzoate", "uv_filter", "Uvinul A Plus, màng lọc chắn tia UVA, bền với ánh sáng.", "Uvinul A Plus; a photostable UVA filter."),
    E("ethylhexyl triazone", "uv_filter", "Uvinul T 150, màng lọc chắn tia UVB, bền với ánh sáng.", "Uvinul T 150; a photostable UVB filter."),
    E(("ethylhexyl methoxycinnamate", "octinoxate"), "uv_filter", "Màng lọc chắn tia UVB, kém bền dưới nắng nên thường đi kèm chất khác.", "A UVB filter that breaks down in sunlight, so it is paired with others."),
    E(("butyl methoxydibenzoylmethane", "avobenzone"), "uv_filter", "Avobenzone, màng lọc UVA phổ biến.", "Avobenzone, a common UVA filter."),
    E(("octocrylene", "homosalate", "ethylhexyl salicylate", "drometrizole", "methylene bis-benzotriazolyl"), "uv_filter", "Màng lọc tia UV hoá học.", "A chemical UV filter."),
    # ---- fatty alcohols and acids (not drying)
    E(("cetearyl alcohol", "cetyl alcohol", "stearyl alcohol", "behenyl alcohol"), "emollient", "Cồn béo, làm mềm và tạo độ đặc. Không làm khô da như cồn thường.", "A fatty alcohol; softens and thickens. It does not dry the skin like regular alcohol."),
    E(("stearic acid", "myristic acid", "lauric acid", "palmitic acid"), "surfactant", "Axit béo, trong sữa rửa mặt kết hợp với kiềm tạo bọt làm sạch.", "A fatty acid; in cleansers it reacts with alkali to make cleansing foam."),
    # ---- drying alcohol
    E(("alcohol", "alcohol denat", "alcohol denat.", "ethanol", "denatured alcohol"), "solvent", "Cồn (ethanol), giúp sản phẩm khô và thấm nhanh.", "Alcohol (ethanol); helps the product dry and absorb quickly.", exact=True),
    E("isopropyl alcohol", "solvent", "Cồn isopropyl, bay hơi nhanh.", "Isopropyl alcohol; evaporates quickly."),
    E("sd alcohol", "solvent", "Cồn biến tính, giúp sản phẩm khô và thấm nhanh.", "Denatured alcohol; helps the product dry and absorb quickly."),
    # ---- emollients and occlusives
    E("petrolatum", "occlusive", "Vaseline, khoá ẩm mạnh nhất, rất lành tính.", "Petroleum jelly; the strongest occlusive and very gentle."),
    E(("dimethicone", "cyclopentasiloxane", "cyclohexasiloxane"), "emollient", "Silicone tạo lớp màng mịn, khoá ẩm nhẹ, ít gây bít tắc.", "A silicone that forms a smooth film; lightly seals in moisture and rarely clogs pores."),
    E(("polymethylsilsesquioxane", "silica", "talc", "nylon-12"), "texture", "Bột siêu mịn, hút dầu và cho bề mặt mờ, mịn.", "A very fine powder that absorbs oil and gives a smooth, matte finish."),
    E("squalane", "emollient", "Dầu nhẹ giống dầu tự nhiên của da, làm mềm mà không nặng mặt.", "A light oil similar to skin's own oil; softens without feeling heavy."),
    E("caprylic/capric triglyceride", "emollient", "Dầu chiết từ dừa đã tinh chế, làm mềm da, nhẹ, hầu như không bít tắc.", "A refined coconut-derived oil; light, softening and barely comedogenic."),
    E(("isopropyl myristate", "isopropyl palmitate", "isopropyl isostearate", "myristyl myristate"), "emollient", "Ester làm mềm, giúp kem tán dễ.", "A softening ester that helps creams spread."),
    E(("diisopropyl sebacate", "dibutyl adipate", "isocetyl stearate", "isopropyl lauroyl sarcosinate", "c12-15 alkyl benzoate"), "emollient", "Ester nhẹ, làm mềm da và hoà tan màng lọc chống nắng.", "A light ester that softens skin and dissolves sunscreen filters."),
    E("hydrogenated polyisobutene", "emollient", "Dầu tổng hợp làm mềm, thay thế dầu khoáng.", "A synthetic softening oil used instead of mineral oil."),
    E("isododecane", "emollient", "Dung môi dầu bay hơi nhanh, cho cảm giác khô thoáng.", "A fast-evaporating oil solvent with a dry, airy feel."),
    E("butyrospermum parkii", "occlusive", "Bơ hạt mỡ (shea), nuôi dưỡng và khoá ẩm cho da khô.", "Shea butter; nourishes and seals in moisture for dry skin."),
    E("simmondsia chinensis", "emollient", "Dầu jojoba, gần giống dầu tự nhiên của da.", "Jojoba oil, very close to skin's own oil."),
    E("olea europaea", "emollient", "Dầu ô liu, nuôi dưỡng da và hoà tan bụi bẩn, lớp trang điểm.", "Olive oil; nourishes and dissolves dirt and makeup."),
    # ---- surfactants
    E("sodium laureth sulfate", "surfactant", "Chất làm sạch tạo bọt nhiều, dịu hơn SLS.", "A high-foaming cleanser, gentler than SLS."),
    E(("sodium lauryl sulfate", "ammonium lauryl sulfate"), "surfactant", "Chất làm sạch tạo bọt mạnh.", "A strong foaming cleanser."),
    E(("cocamidopropyl betaine", "cocamidopropyl hydroxysultaine", "coco-betaine", "cocoamphodiacetate", "cocoamphoacetate"), "surfactant", "Chất làm sạch lưỡng tính, dịu nhẹ, thường dùng để giảm độ gắt của chất tạo bọt.", "A mild amphoteric cleanser, often used to soften harsher foaming agents."),
    E(("sarcosinate", "isethionate", "glutamate", "cocoyl taurate", "glucoside"), "surfactant", "Chất làm sạch dịu, gốc axit amin hoặc đường.", "A gentle amino-acid or sugar-based cleanser."),
    E("cetrimonium", "surfactant", "Chất hoạt động bề mặt cation, kháng khuẩn, dùng lượng nhỏ.", "A cationic surfactant; antibacterial, used in small amounts."),
    # ---- emulsifiers and solubilizers
    E(("poloxamer", "polysorbate", "polyglyceryl"), "emulsifier", "Chất nhũ hoá nhẹ, giúp hoà tan dầu vào nước hoặc làm sạch dịu.", "A mild emulsifier that dissolves oil in water or cleanses gently."),
    E(("peg-", "ceteareth", "isoceteth", "sorbeth", "steareth", "glyceryl stearate", "sorbitan"), "emulsifier", "Chất nhũ hoá, giúp dầu và nước hoà vào nhau.", "An emulsifier that helps oil and water mix."),
    E("dimethyl isosorbide", "solvent", "Dung môi giúp hoạt chất thấm vào da tốt hơn.", "A solvent that helps actives penetrate the skin."),
    E("ethoxydiglycol", "solvent", "Dung môi giúp hoạt chất thấm vào da tốt hơn.", "A solvent that helps actives penetrate the skin."),
    # ---- texture
    E(("xanthan gum", "carbomer", "hydroxyethylcellulose", "polyacrylate", "polyacrylamide", "acryloyldimethyl", "cellulose gum", "sclerotium gum", "crosspolymer"), "texture", "Chất tạo gel và độ đặc cho sản phẩm.", "Gives the product its gel or thickness."),
    E("maltodextrin", "texture", "Đường phức, tạo độ đặc và màng mịn.", "A complex sugar; thickens and forms a smooth film."),
    E("sodium chloride", "texture", "Muối ăn, làm đặc sữa rửa mặt.", "Table salt; thickens cleansers."),
    # ---- preservatives
    E("phenoxyethanol", "preservative", "Chất bảo quản phổ biến và an toàn ở nồng độ tối đa 1%.", "A common preservative, safe at up to 1%."),
    E("paraben", "preservative", "Chất bảo quản có lịch sử dài, an toàn ở nồng độ cho phép.", "A long-used preservative, safe at permitted levels."),
    E(("chlorphenesin", "sodium benzoate", "potassium sorbate", "benzyl alcohol", "polyaminopropyl biguanide", "dehydroacetic acid"), "preservative", "Chất bảo quản, ngăn vi khuẩn và nấm mốc phát triển.", "A preservative that stops bacteria and mould growing."),
    E("piroctone olamine", "preservative", "Chất chống nấm, hỗ trợ bảo quản và giảm mụn do nấm.", "An antifungal; helps preserve and reduces fungal acne."),
    # ---- pH and chelators
    E(("sodium hydroxide", "potassium hydroxide", "triethanolamine", "aminomethyl propanol", "tromethamine", "sodium citrate"), "ph_adjuster", "Điều chỉnh độ pH của sản phẩm, lượng dùng rất nhỏ.", "Adjusts the product's pH, used in tiny amounts."),
    E("citric acid", "ph_adjuster", "Axit chanh, điều chỉnh pH, lượng dùng rất nhỏ.", "Citric acid; adjusts pH, used in tiny amounts."),
    E(("edta", "sodium phytate"), "chelator", "Giữ công thức ổn định, giúp chất bảo quản hiệu quả hơn.", "Keeps the formula stable and helps the preservatives work."),
    # ---- named plant extracts
    E("benincasa hispida", "extract", "Chiết xuất bí đao, làm dịu và hỗ trợ kiểm soát dầu.", "Winter melon extract; soothes and helps control oil."),
    E("cucumis sativus", "extract", "Chiết xuất dưa leo, làm dịu và cấp ẩm.", "Cucumber extract; soothes and hydrates."),
    E("panax ginseng", "extract", "Chiết xuất nhân sâm, chống oxy hoá.", "Ginseng extract; antioxidant."),
    E("camellia oleifera", "extract", "Chiết xuất lá trà dầu, chống oxy hoá.", "Camellia oleifera leaf extract; antioxidant."),
    E("oryza sativa", "extract", "Chiết xuất gạo, giúp da mềm và sáng hơn.", "Rice extract; helps skin feel softer and look brighter."),
    E("citrus junos", "extract", "Chiết xuất quả yuzu, giàu vitamin C, giúp da tươi sáng.", "Yuzu extract; rich in vitamin C, brightens the skin."),
    E("aloe barbadensis", "soothing", "Lô hội, làm dịu và cấp ẩm.", "Aloe; soothes and hydrates."),
    # ---- fallbacks
    E("hyaluron", "humectant", "Dạng hyaluronic acid, giữ nước giúp da căng mọng.", "A form of hyaluronic acid that holds water for plump skin."),
    E("hydrolyzed", "humectant", "Thành phần thuỷ phân, cấp ẩm và tạo màng mỏng.", "A hydrolyzed ingredient that hydrates and forms a thin film."),
    E("extract", "extract", "Chiết xuất thực vật, thường bổ sung chất chống oxy hoá hoặc làm dịu.", "A plant extract, usually adding antioxidants or soothing."),
    E(("oil", "butter"), "emollient", "Dầu hoặc bơ thực vật, làm mềm và nuôi dưỡng da.", "A plant oil or butter that softens and nourishes the skin."),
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


def explain_one(
    raw: str,
    position: int,
    declared: dict[ActiveClass, float | None],
    avoid: Avoid | None = None,
    line: int | None = None,
) -> IngredientInfo:
    """`position` is 0-based; the result uses 1-based positions like a label.

    `line` is the index of the ~1% line on this label (kb.one_percent_line), if known.
    """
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
    mine = avoid.reasons(raw) if avoid else []
    if mine:
        # The person's own allergy list comes first: it matters more than general notes.
        flags.insert(0, "allergen")
        notes.insert(0, T("Bạn đã đánh dấu dị ứng hoặc cần tránh: ", "On your allergy/avoid list: ") + ", ".join(mine) + ".")

    if "fragrance" in flags:
        role, text = "fragrance", T("Hương liệu tổng hợp, chỉ tạo mùi, không có lợi cho da.", "Added fragrance; only for scent, no benefit to the skin.")
    elif "fragrance_allergen" in flags:
        role, text = "fragrance", T("Chất tạo mùi tự nhiên hoặc tổng hợp.", "A natural or synthetic scent ingredient.")
    elif "essential_oil" in flags:
        role, text = "fragrance", T("Tinh dầu thực vật, chủ yếu để tạo mùi.", "A plant essential oil, mainly for scent.")
    elif active is not None and (entry is None or entry.role not in ("active", "soothing")):
        role = ACTIVE_ROLE.get(active.cls, "active")
        text = ACTIVE_NOTES[active.cls]
    elif entry is not None:
        role, text = entry.role, entry.text
    else:
        role, text = "other", T("Chưa có mô tả cho thành phần này.", "No description for this ingredient yet.")

    info = IngredientInfo(
        position=position + 1,
        name=raw,
        role=role,
        role_label=ROLE_LABELS[role],
        description=text,
        flags=flags,
        notes=notes,
    )
    if active is not None and kb.is_trace(active.cls, position, line, declared, raw):
        # Same rule as the scorer: a pinch near the end of the list is not a treatment.
        info.irritation = 0
        info.notes.append(T(
            f"Chỉ có lượng rất nhỏ (đứng sau mốc ~1% trong bảng thành phần), không đủ để có tác dụng như {ACTIVE[active.cls]} "
            "nên không được tính khi chấm điểm routine.",
            f"Only a tiny amount (listed after the ~1% line), not enough to work as {ACTIVE[active.cls]}, "
            "so it doesn't count when scoring the routine.",
        ))
    elif active is not None:
        info.active = active.cls
        info.active_label = ACTIVE[active.cls]
        percent = declared.get(active.cls)
        info.irritation = kb.adjust_points(active.cls, active.points, percent if percent is not None else kb.inci_percent(raw))
    return info


def explain(product: ProductOut, avoid: Avoid | None = None) -> ProductDetail:
    declared = {spec.name: spec.percent for spec in product.actives}
    line = kb.one_percent_line(product.ingredients)
    details = [explain_one(raw, i, declared, avoid, line) for i, raw in enumerate(product.ingredients) if raw.strip()]
    return ProductDetail(**product.model_dump(), ingredient_details=details, roles={k: ROLE_LABELS[k] for k in ROLE_LABELS})
