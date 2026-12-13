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
from .models import ActiveClass, Category, ProductOut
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
    ActiveClass.coq10: ("CoQ10 / Idebenone, chất chống oxy hoá giúp bảo vệ da và chống lão hoá. Idebenone mạnh hơn, có thể hơi châm chích.", "CoQ10 or idebenone; antioxidants that protect skin and fight aging. Idebenone is stronger and may sting a little."),
    ActiveClass.melasyl: ("Melasyl, hoạt chất ức chế sắc tố của L'Oréal giúp hạn chế thâm nám, dịu với da.", "Melasyl, L'Oréal's pigment-targeting molecule that limits dark spots; gentle on skin."),
    ActiveClass.clay: ("Đất sét khoáng (kaolin, bentonite) hút dầu thừa và làm thông thoáng lỗ chân lông; dễ làm khô da khô.", "Mineral clay (kaolin, bentonite) absorbs oil and clears pores; can dry out dry skin."),
    ActiveClass.hydrocolloid: ("Miếng dán hydrocolloid hút dịch mụn, che chắn nốt mụn khỏi tay và vi khuẩn.", "Hydrocolloid patches absorb fluid from a blemish and shield it from hands and bacteria."),
    ActiveClass.ipmp: ("IPMP (Isopropyl Methylphenol), chất kháng khuẩn dịu trong sản phẩm trị mụn Nhật.", "IPMP (isopropyl methylphenol), a gentle antibacterial in Japanese acne products."),
    ActiveClass.hocl: ("HOCl (Hypochlorous acid), dạng xịt sát khuẩn dịu, làm dịu da mụn và da kích ứng.", "HOCl (hypochlorous acid), a gentle antiseptic mist that calms acne-prone and irritated skin."),
    ActiveClass.liposome: ("Công nghệ bọc liposome đưa hoạt chất vào da từ từ, giúp retinoid dịu hơn.", "Liposome encapsulation releases actives slowly, which makes retinoids gentler."),
    ActiveClass.nad_nmn: ("NAD+ / NMN hỗ trợ năng lượng tế bào, chống lão hoá.", "NAD+ / NMN support cell energy and fight aging."),
    ActiveClass.peeling_gel: ("Gel kỳ tẩy da chết vật lý dịu, dùng 1–2 lần mỗi tuần.", "A gentle rub-off exfoliating gel, used once or twice a week."),
    ActiveClass.uv_filter: ("Màng lọc tia UV, chống nắng và ngừa thâm, lão hoá.", "UV filters that protect from sun damage, dark spots and aging."),
    ActiveClass.vitamin_k: ("Vitamin K / Haloxyl, hỗ trợ giảm quầng thâm mắt.", "Vitamin K / Haloxyl, help reduce dark circles under the eyes."),
    ActiveClass.plant_oil: ("Dầu thực vật làm mềm và khoá ẩm, hợp da khô.", "Plant oils soften and seal in moisture; good for dry skin."),
    ActiveClass.ferulic: ("Chất chống oxy hoá, giúp vitamin C bền hơn và bảo vệ da khỏi tác hại ánh nắng.", "An antioxidant that stabilises vitamin C and protects skin from sun damage."),
    ActiveClass.symwhite: ("Phenylethyl resorcinol, ức chế sắc tố mạnh giúp mờ thâm nám; có thể hơi châm chích.", "Phenylethyl resorcinol; a strong pigment inhibitor that fades dark spots; may sting a little."),
    ActiveClass.nag_astaxanthin: ("N-Acetyl Glucosamine và Astaxanthin, hỗ trợ làm sáng da và chống oxy hoá.", "N-acetyl glucosamine and astaxanthin; brighten skin and fight oxidation."),
    ActiveClass.squalane: ("Dầu nhẹ tương tự lipid của da, giữ ẩm mà không gây nhờn.", "A light oil similar to skin lipids; moisturizes without greasiness."),
    ActiveClass.urea_nmf: ("Thành phần dưỡng ẩm tự nhiên của da (NMF) như Urea, Sodium PCA, giúp da giữ nước.", "Natural moisturizing factors such as urea and sodium PCA that help skin hold water."),
    ActiveClass.ectoin: ("Ectoin bảo vệ và làm dịu da, tăng giữ ẩm, hợp da nhạy cảm.", "Ectoin protects and calms skin and boosts hydration; suits sensitive skin."),
    ActiveClass.collagen: ("Collagen giữ ẩm trên bề mặt da, giúp da căng mịn.", "Collagen holds moisture on the skin surface for a smoother look."),
    ActiveClass.snail: ("Dịch ốc sên cấp ẩm, hỗ trợ phục hồi da.", "Snail mucin hydrates and supports skin repair."),
    ActiveClass.propolis_green_tea: ("Keo ong và trà xanh làm dịu, kháng khuẩn nhẹ, chống oxy hoá.", "Propolis and green tea calm, mildly fight bacteria and fight oxidation."),
    ActiveClass.tea_tree_heartleaf: ("Tràm trà và diếp cá làm dịu và hỗ trợ giảm mụn.", "Tea tree and heartleaf calm skin and help with breakouts."),
    ActiveClass.ferment: ("Dịch lên men và lợi khuẩn (Galactomyces, Bifida…) hỗ trợ hàng rào da và làm sáng.", "Ferments and probiotics (galactomyces, bifida...) support the skin barrier and brighten."),
    ActiveClass.enzyme: ("Enzyme (papain, bromelain) tẩy da chết nhẹ nhàng bằng cách phân giải protein.", "Enzymes (papain, bromelain) exfoliate gently by breaking down protein."),
    ActiveClass.spicule: ("Gai vi kim từ bọt biển tạo vi tổn thương giúp hoạt chất thấm sâu; dễ châm chích, đỏ da.", "Sponge micro-needles create tiny channels so actives go deeper; they can sting and redden skin."),
    ActiveClass.pdrn: ("PDRN (Sodium DNA) hỗ trợ phục hồi và tái tạo da.", "PDRN (sodium DNA) supports skin repair and renewal."),
    ActiveClass.exosome: ("Exosome hỗ trợ phục hồi, làm dịu và trẻ hoá da.", "Exosomes support repair, calm skin and help with aging."),
    ActiveClass.caffeine: ("Caffeine giảm bọng mắt và quầng thâm nhờ co mạch nhẹ.", "Caffeine reduces puffiness and dark circles by mildly tightening blood vessels."),
})

PREFER_ENTRY_TEXT = {
    ActiveClass.coq10, ActiveClass.melasyl, ActiveClass.clay, ActiveClass.ipmp, ActiveClass.hocl,
    ActiveClass.liposome, ActiveClass.nad_nmn, ActiveClass.uv_filter, ActiveClass.vitamin_k, ActiveClass.plant_oil,
    ActiveClass.ferulic, ActiveClass.symwhite, ActiveClass.nag_astaxanthin, ActiveClass.squalane, ActiveClass.urea_nmf, ActiveClass.ectoin, ActiveClass.collagen, ActiveClass.snail, ActiveClass.propolis_green_tea, ActiveClass.tea_tree_heartleaf, ActiveClass.ferment, ActiveClass.enzyme, ActiveClass.spicule, ActiveClass.pdrn, ActiveClass.exosome, ActiveClass.caffeine,
}

ACTIVE_ROLE: dict[ActiveClass, str] = {
    ActiveClass.hyaluronic_acid: "humectant",
    ActiveClass.panthenol: "humectant",
    ActiveClass.ceramide: "barrier",
    ActiveClass.centella: "soothing",
    ActiveClass.coq10: "antioxidant",
    ActiveClass.uv_filter: "uv_filter",
    ActiveClass.plant_oil: "emollient",
    ActiveClass.clay: "texture",
    ActiveClass.liposome: "emulsifier",
    ActiveClass.hocl: "soothing",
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
    E(("aqua", "water", "aqua/water", "aqua / water", "water/aqua", "aqua / water / eau", "aqua/water/water", "water/eau", "eau", "purified water", "distilled water", "deionized water", "water/aqua/eau", "aqua/water/eau", "electrolyzed water", "mineral water", "sea water", "maris aqua", "carbonated water", "thermal spring water", "thermal spa water", "avene thermal spring water", "avène thermal spring water", "vichy thermal spa water", "onsen-sui"), "solvent", "Nước tinh khiết hoặc nước khoáng, nền hoà tan các thành phần khác.", "Purified or mineral water, the base that dissolves the other ingredients.", exact=True),
    E(("flower water", "leaf water", "fruit water", "bark water", "stem water", "root water", "seed water", "lemon water", "witch hazel water", "peat water", "birch sap", "cocos nucifera water", "hamamelis virginiana water", "bambusa vulgaris water", "chamaecyparis obtusa water"), "extract", "Nước cất hoặc nhựa từ thực vật, dùng thay một phần nước, làm dịu hoặc cấp ẩm nhẹ.", "Water or sap from plants, used in place of some water; soothing or lightly hydrating."),
    E("snail secretion filtrate", "soothing", "Dịch nhầy ốc sên, cấp ẩm và hỗ trợ phục hồi da.", "Snail mucin; hydrates and supports skin repair."),
    E("juice", "humectant", "Nhựa hoặc nước ép thực vật, dùng thay nước, cấp ẩm nhẹ.", "Plant sap or juice used in place of water; lightly hydrating."),
    # ---- actives with a better-fitting description than the generic class note
    E(("retinyl linoleate", "vitamin a palmitate", "retinyl propionate", "ethyl lactyl retinoate", "tocopheryl retinoate", "oleyl adapalenate"), "active", "Dẫn xuất retinoid dịu nhẹ, hỗ trợ tái tạo da và chống lão hoá với ít kích ứng.", "A mild retinoid ester/derivative supporting cell renewal and anti-aging with low irritation."),
    E(("3-0-ethyl l-ascorbic acid", "3-o-ethylascorbic acid", "3-o-ethyl", "ethyl ascorbyl ether", "glyceryl ascorbate", "vitamin c tetraisopalmitate", "l-ascorbic"), "active", "Dẫn xuất hoặc dạng Vitamin C hỗ trợ làm sáng, mờ thâm và chống oxy hoá.", "A Vitamin C form or derivative that brightens, fades spots and provides antioxidant care."),
    E("vitamin b3", "active", "Tên gọi khác của Niacinamide (vitamin B3), giúp kiềm dầu, mờ thâm và củng cố hàng rào da.", "Another name for niacinamide (vitamin B3); controls oil, fades spots and supports the barrier.", exact=True),
    E("provitamin b5", "humectant", "Tên gọi khác của Panthenol (vitamin B5), giúp cấp ẩm và làm dịu da.", "Another name for panthenol (vitamin B5); hydrates and soothes.", exact=True),
    E(("madecassoside", "darutoside"), "soothing", "Hoạt chất từ rau má/thực vật, làm dịu và giúp da phục hồi.", "A centella/plant-derived soothing active that supports skin repair."),
    E("nicotinamide", "active", "Tên gọi khác của Niacinamide (vitamin B3), giúp kiềm dầu, mờ thâm và củng cố hàng rào da.", "Another name for niacinamide (vitamin B3); controls oil, fades spots and supports the barrier.", exact=True),
    E(("phenylethyl resorcinol", "4-butylresorcinol", "4-ethylresorcinol", "hexylresorcinol", "hexyl-resorcinol"), "active", "Hoạt chất ức chế sắc tố thế hệ mới (nhóm Resorcinol), hỗ trợ làm mờ thâm nám và đều màu da.", "A modern pigment-inhibiting resorcinol derivative that helps fade dark spots and even skin tone."),
    E(("cetyl tranexamate mesylate", "cyklokapron", "diacetyl boldine", "undecylenoyl phenylalanine", "acetyl glycyl beta-alanine", "kojyl methylenedioxycinnamate", "octadecenedioic acid", "aminoethylphosphinic acid", "methyl caprooyl tyrosinate", "1-methylhydantoin-2-imide", "sodium tetrahydrojasmonate"), "active", "Hoạt chất hỗ trợ làm sáng, ức chế sắc tố hoặc tái tạo bề mặt da.", "An active supporting brightening, pigment reduction or skin surface renewal."),
    E(("ibuprofen piconol", "hinokitiol", "climbazole", "thymol", "hypochlorite ion"), "active", "Hoạt chất kháng viêm hoặc kháng khuẩn/kháng nấm hỗ trợ làm dịu nốt mụn.", "An anti-inflammatory or antimicrobial active that helps calm breakouts."),
    E(("pyruvic acid", "exfoliating enzymes", "keratinase", "lipase"), "active", "Hoạt chất tẩy tế bào chết sinh học/axit nhẹ giúp làm mịn bề mặt da.", "A gentle exfoliating acid or enzyme that helps smooth the skin surface."),
    E(("copper lysinate/prolinate", "acetyl tyrosinamide", "sh-polypep-tide-11", "sr-", "methylsilanol hydroxyproline aspartate", "methylsilanol mannuronate"), "active", "Peptide hoặc phức hợp axit amin hỗ trợ độ săn chắc và đàn hồi da.", "A peptide or amino-acid complex supporting skin firmness and elasticity."),
    E("dehydrolatanoprost", "active", "Dẫn xuất tương tự prostaglandin dùng trong dưỡng mi.", "A prostaglandin analog used in lash conditioning formulas."),
    E("2-mercaptonicotinoyl glycine", "active", "Melasyl, hoạt chất ức chế sắc tố độc quyền giúp hạn chế hình thành thâm nám.", "Melasyl, a patented pigment-targeting molecule that helps reduce dark spots."),
    E("diglucosyl gallic acid", "active", "Brightenyl, hỗ trợ làm sáng, giảm đỏ và đều màu da.", "Brightenyl; helps brighten, calm redness and even skin tone."),
    E("acetyl glucosamine", "active", "NAG, đường amin giúp tẩy da chết siêu nhẹ và kết hợp rất hợp với Niacinamide để mờ thâm.", "NAG; an amino sugar that gently smooths skin and pairs well with niacinamide to fade spots."),
    E(("papain", "protease", "bromelain"), "active", "Enzyme thực vật giúp phân giải tế bào chết nhẹ nhàng mà ít gây châm chích.", "A gentle plant enzyme that breaks down dead surface cells with little stinging."),
    E("hydroxyethylpiperazine ethane sulfonic acid", "active", "HEPES, hỗ trợ kích hoạt enzyme tự nhiên của da để làm mịn và tẩy tế bào chết dịu nhẹ.", "HEPES; supports the skin's own exfoliating enzymes for gentle smoothing."),
    E(("malic acid", "tartaric acid"), "active", "AHA dịu từ trái cây, hỗ trợ làm mịn bề mặt da và điều chỉnh pH.", "A mild fruit-derived AHA that helps smooth skin and adjust pH."),
    E("phytic acid", "active", "Axit hữu cơ dịu có tính chống oxy hoá và hỗ trợ làm sáng, ổn định công thức.", "A mild organic acid with antioxidant, brightening and chelating properties."),
    E("succinic acid", "active", "Axit hữu cơ dịu giúp kiểm soát bã nhờn và hỗ trợ giảm mụn viêm.", "A gentle organic acid that helps control oil and calm blemishes."),
    E(("o-cymen-5-ol", "isopropyl methylphenol", "quaternium-73", "4-terpineol"), "active", "Hoạt chất kháng khuẩn hỗ trợ giảm vi khuẩn gây mụn.", "An antimicrobial active that helps target acne-causing bacteria."),
    E("hypochlorous acid", "soothing", "HOCl, chất kháng khuẩn dịu giống cơ chế miễn dịch tự nhiên, giúp làm dịu da mụn và kích ứng.", "HOCl; a gentle antimicrobial identical to the body's own defense, calming blemishes and irritation."),
    E(("capryloyl glycine", "10-hydroxydecanoic acid", "sebacic acid", "azelamidopropyl dimethyl amine", "butyl avocadate", "sarcosine"), "active", "Hoạt chất hỗ trợ kiểm soát bã nhờn và giảm bóng dầu.", "An oil-regulating ingredient that helps control excess sebum."),
    E(("hydrolyzed sponge", "sponge"), "active", "Vi kim sinh học (Spicule), tạo vi đường dẫn giúp tăng thẩm thấu hoạt chất; có thể gây châm chích nhẹ.", "Bio-spicules; microscopic needles that boost absorption and may cause mild tingling."),
    E("sodium dna", "soothing", "PDRN chiết xuất từ DNA cá hồi, hỗ trợ phục hồi mô da và làm dịu.", "PDRN from salmon DNA; supports skin repair and soothing."),
    E("exosomes", "soothing", "Túi ngoại bào (Exosome) giúp vận chuyển tín hiệu phục hồi và làm dịu da.", "Extracellular vesicles that support skin repair and calming."),
    E(("nicotinamide mononucleotide", "nicotinamide adenine dinucleotide", "guanosine"), "antioxidant", "Tiền chất/coenzyme năng lượng tế bào hỗ trợ phục hồi và chống lão hoá.", "A cellular energy precursor/nucleoside supporting repair and anti-aging."),
    E("hydroxypropyl tetrahydropyrantriol", "active", "Pro-Xylane, phân tử đường hỗ trợ độ săn chắc, đàn hồi và cấp ẩm cho da.", "Pro-Xylane; a sugar-derived molecule that supports firmness, elasticity and hydration."),
    E("glabridin", "active", "Hoạt chất tinh khiết từ rễ cam thảo, giúp làm sáng, mờ thâm và làm dịu da.", "Purified licorice root active that helps brighten, fade dark spots and calm skin."),
    # ---- humectants
    E(("glycerin", "glycerol", "glyserin"), "humectant", "Chất hút ẩm kinh điển, kéo nước vào da, rất lành tính.", "The classic humectant; draws water into the skin and is very gentle."),
    E(("butylene glycol", "butylenglykol", "bg", "butylene"), "humectant", "Chất giữ ẩm và giúp các thành phần khác thấm tốt hơn.", "Holds moisture and helps other ingredients absorb.", exact=True),
    E("butylene glycol", "humectant", "Chất giữ ẩm và giúp các thành phần khác thấm tốt hơn.", "Holds moisture and helps other ingredients absorb."),
    E(("propanediol", "methylpropanediol", "propylene glycol", "dipropylene glycol", "2,3-butanediol", "butanediol", "3-methyl-1,3-butanediol", "isopentyldiol", "isoprene glycol", "triethylene glycol", "isosorbide", "triacetin"), "humectant", "Glycol hoặc chất giữ ẩm, giúp công thức mỏng nhẹ và thấm nhanh.", "A hydrating glycol or humectant that keeps the formula light and fast-absorbing."),
    E("dpg", "humectant", "Dipropylene Glycol, dung môi giữ ẩm giúp công thức mỏng nhẹ.", "Dipropylene glycol; a light hydrating solvent.", exact=True),
    E(("pentylene glycol", "pentylenglykol", "1,2-hexanediol", "1,2 - hexanediol", "1,2-hexanadiol", "2 - hexanediol", "hexanediol", "1-2-hexanediol", "1,2-pentanediol", "ethylhexylglycerin", "ethyl hexanediol", "caprylyl glycol", "capryyl glycol", "decylene glycol", "1,10-decanediol", "octanediol", "benzyl glycol"), "humectant", "Chất giữ ẩm đồng thời tăng hiệu quả bảo quản.", "Hydrates and also boosts the preservative system."),
    E("hexylene glycol", "solvent", "Dung môi giúp hoà tan thành phần và làm loãng công thức.", "A solvent that dissolves ingredients and thins the formula."),
    E(("peg-8", "macrogol 600"), "humectant", "Chất giữ ẩm gốc PEG, giúp kết cấu mượt.", "A PEG-based humectant for a silky texture.", exact=True),
    E("glycereth-", "humectant", "Dẫn xuất glycerin tan nước, cấp ẩm và tạo cảm giác mượt nhẹ.", "A water-soluble glycerin derivative that hydrates with a silky feel."),
    E(("betaine", "trimethylglycine"), "humectant", "Chiết từ củ cải đường, giữ ẩm và giảm cảm giác châm chích.", "From sugar beet; holds moisture and reduces stinging.", exact=True),
    E("pantolactone", "humectant", "Thành phần đi kèm panthenol, hỗ trợ giữ ẩm.", "Comes with panthenol; supports hydration."),
    E("ectoin", "barrier", "Phân tử bảo vệ tế bào, giữ nước bền bỉ và phục hồi hàng rào da rất tốt.", "A cell-protecting osmolyte that binds water and strongly supports the skin barrier."),
    E(("beta-glucan", "beta -glucan", "beta glucan", "β-glucan", "oat beta glucan", "yeast beta glucan"), "soothing", "Polysaccharide từ yến mạch hoặc nấm men, cấp ẩm sâu và làm dịu da kích ứng mạnh.", "A polysaccharide from oats or yeast that deeply hydrates and calms irritation."),
    E(("polyglutamic acid", "aphanothece sacrum", "parachlorella beijerinckii", "polyglucuronic acid", "galactoarabinan"), "humectant", "Polymer sinh học giữ nước mạnh trên bề mặt, giúp da ẩm mịn.", "A bio-polymer that holds moisture on the skin surface for smooth hydration."),
    E(("saccharide isomerate", "isomerized sugar"), "humectant", "Phức hợp đường tự nhiên bám chặt vào lớp sừng, giữ ẩm kéo dài.", "A plant-derived sugar complex that binds to skin for long-lasting hydration."),
    E("biosaccharide gum", "soothing", "Polysaccharide sinh học tạo màng giữ ẩm mượt và làm dịu da.", "A bio-fermented polysaccharide that forms a soothing, hydrating film."),
    E("polyquaternium-", "humectant", "Polymer tạo màng giữ ẩm mỏng mịn, giúp da mềm và giảm khô căng.", "A film-forming polymer that holds moisture and leaves skin soft."),
    E("soluble proteoglycan", "humectant", "Phức hợp protein–đường giữ nước tốt, hỗ trợ độ đàn hồi da.", "A moisture-binding glycoprotein that supports skin bounce."),
    E(("fructooligosaccharides", "mannitol", "xylitol", "xylose", "fucose", "rhamnose", "trehalose", "sorbitol", "erythritol", "glucose", "fructose", "sucrose", "maltose", "lactose", "raffinose", "mannose", "inositol", "fructan", "inulin", "alpha-glucan", "polydextrose", "hydrogenated starch hydrolysate", "saccharide hydrolysate", "glycogen", "dextran", "chitosan", "honey", "sugar", "molasses", "stevioside", "sucralose"), "humectant", "Đường hoặc prebiotic tự nhiên, giữ ẩm và hỗ trợ hệ vi sinh có lợi trên da.", "Natural sugars or prebiotics that hydrate and support the skin's microbiome."),
    E(("methyl gluceth", "methyl glucose ether"), "humectant", "Chất giữ ẩm gốc đường, cho cảm giác mềm không dính.", "A sugar-based humectant; soft and not sticky."),
    E(("pca", "napca", "pca-na", "dl-pca/na solution"), "humectant", "Thành phần giữ ẩm tự nhiên của da (NMF).", "Part of the skin's natural moisturizing factor (NMF).", exact=True),
    E(("sodium pca", "magnesium pca", "manganese pca", "zinc pidolate", "urea", "sodium lactate", "ammonium lactate", "potassium lactate", "methyl lactate", "copper pca"), "humectant", "Thành phần giữ ẩm tự nhiên của da (NMF) hoặc muối giữ ẩm dịu nhẹ.", "Part of the skin's natural moisturizing factor (NMF) or a gentle hydrating salt."),
    E(("natto gum", "tamarindus indica seed gum", "pullulan", "algin", "carrageenan", "chondrus crispus", "agar", "gellan gum", "acacia senegal", "ceratonia siliqua", "ceralonia siliquagum", "carob gum", "caesalpinia spinosa gum", "cyamopsis tetragonoloba gum", "pistacia lentiscus gum", "glucomannan", "amorphophallus konjac"), "humectant", "Polysaccharide/nhựa thực vật tự nhiên, tạo màng giữ ẩm mỏng nhẹ và ổn định kết cấu.", "A natural polysaccharide or plant gum that forms a light hydrating film and stabilizes texture."),
    E(("glycine", "arginine", "serine", "proline", "alanine", "threonine", "glutamic acid", "histidine", "aspartic acid", "asparagine", "citrulline", "phenylalanine", "valine", "isoleucine", "lysine", "leucine", "methionine", "tyrosine", "cysteine", "cystine", "taurine", "glutamine", "ornithine", "tryptophan", "hydroxyproline", "oxyproline", "theanine", "aminobutyric acid", "carnitine", "l-carnitine"), "humectant", "Axit amin, thành phần giữ ẩm tự nhiên của da.", "An amino acid, part of the skin's natural moisturizing factor.", exact=True),
    E(("lysine hcl", "lysine hydrochloride", "arginine hcl", "histidine hcl", "carnitine hcl", "creatine", "acetyl cysteine", "acetyl tyrosine", "acetyl glutamine", "acetyl methionine", "acetyl trifluoromethylphenyl valylglycine", "yeast amino acids", "rice amino acids", "soy amino acids", "wheat amino acids", "sodium polyaspartate", "sodium palmitoyl proline", "dipalmitoyl hydroxyproline", "lauroyl lysine", "magnesium aspartate", "potassium aspartate", "zinc aspartate", "polylysine", "glycosaminoglycans", "homarine hcl", "glucosamine hcl", "nag", "aminoethanesulfinic acid", "palmitoyl proline", "palmitoyl glycine"), "humectant", "Dẫn xuất axit amin hoặc đường amin, hỗ trợ giữ ẩm và tăng độ mềm mịn cho da.", "An amino-acid or amino-sugar derivative supporting hydration and smooth skin feel."),
    E(("hydrolyzed silk", "silk", "hydrolyzed collagen", "soluble collagen", "water-soluble collagen", "collagen", "elastin", "fibronectin", "glycoproteins", "sericin", "glycine soja protein", "placental protein", "colostrum", "lactis proteinum", "whey protein", "avena sativa kernel protein", "triticum vulgare protein", "hydrolized vegetable protein", "glycine max seed polysaccharides"), "humectant", "Protein dưỡng ẩm, tạo màng giữ nước và làm bề mặt da mềm mượt.", "A hydrating protein that forms a moisture-retaining film and softens skin."),
    E(("saccharomyces", "ferment", "lactobacillus", "bifida", "micrococcus lysate", "faex", "meristem cell culture", "callus culture", "cell culture lysate", "exosome"), "humectant", "Dịch lên men, tế bào gốc thực vật hoặc exosome giúp cấp ẩm và hỗ trợ phục hồi da.", "A ferment, plant cell culture or exosome supporting hydration and skin renewal."),
    E("allantoin", "soothing", "Làm dịu và làm mềm da, hỗ trợ lành da.", "Soothes and softens skin, supports healing."),
    # ---- barrier lipids
    E("cholesterol", "barrier", "Lipid có sẵn trong da, cùng ceramide phục hồi hàng rào bảo vệ.", "A lipid found in skin; with ceramides it repairs the barrier."),
    E(("phytosphingosine", "sphingosine", "sphingolipids", "glycosphingolipids", "glycolipids"), "barrier", "Tiền chất hoặc lipid nhóm ceramide, hỗ trợ phục hồi hàng rào bảo vệ da.", "A ceramide-family lipid or precursor that helps restore the skin barrier."),
    E(("deoxyphytantriyl palmitamide mea", "hydroxypropyl bispalmitamide mea", "hydroxypropyl bislauramide mea", "myristoyl/palmitoyl oxostearamide/arachamide mea", "cetyl-pg hydroxyethyl palmitamide", "2-oleamido-1,3-octadecanediol", "bis-capryloyloxypalmitamido isopropanol", "cetylhydroxyproline palmitamide", "hydroxyproline palmitamide", "hydroxypalmitoyl sphinganine", "n-decanoyl serinol", "palmitamide mea", "palmitoyl palmitamide mea", "dihydroxyisopropyl palmoylpalmamide", "rice bran glycosphingolipid", "phytantriol", "batyl alcohol"), "barrier", "Pseudo-ceramide hoặc lipid phục hồi giúp củng cố hàng rào da yếu.", "A biomimetic pseudo-ceramide or barrier lipid that helps repair a weakened skin barrier."),
    E("sodium dilauramidoglutamide lysine", "barrier", "Pellicer gốc axit amin có cấu trúc mô phỏng ceramide, giúp phục hồi hàng rào ẩm và giảm mất nước.", "Pellicer; an amino-acid lipid that mimics ceramides to restore the moisture barrier and reduce water loss."),
    E(("lecithin", "phospholipids", "phosphatidylcholine", "phosphatdidylcholine", "lysolecithin"), "barrier", "Phospholipid thân thiện với màng tế bào, giúp làm mềm, nhũ hoá nhẹ và hỗ trợ hàng rào da.", "A skin-friendly phospholipid that softens, gently emulsifies and supports the barrier."),
    E(("phytosterols", "sterols", "beta-sitosterol", "cholesteryl macadamiate"), "barrier", "Sterol thực vật tương tự cholesterol của da, giúp làm dịu và củng cố hàng rào ẩm.", "Plant sterols similar to skin cholesterol; soothe and reinforce the moisture barrier."),
    E(("linoleic acid", "linolenic acid", "oleic acid", "fruit lipids", "xymenynic acid"), "barrier", "Axit béo/lipid thiết yếu giúp nuôi dưỡng và hỗ trợ hàng rào bảo vệ của da.", "An essential fatty acid or lipid that nourishes and supports the skin barrier."),
    # ---- soothing and antioxidants
    E("bisabolol", "soothing", "Chiết từ hoa cúc, làm dịu da kích ứng.", "From chamomile; soothes irritated skin."),
    E(("glycyrrhizate", "glycyrrhizinate", "glicyrrhizinate", "glycyrrhizic", "glycyrrhetinate", "glycyrrhetinic acid", "glycyrrhiza"), "soothing", "Dẫn xuất cam thảo, làm dịu và giảm đỏ.", "A licorice derivative; soothes and reduces redness."),
    E("dimethyl sulfone", "soothing", "MSM, hỗ trợ làm dịu và làm mềm da.", "MSM; helps soothe and soften skin."),
    E(("adenosine", "adenine", "uracil", "sodium rna"), "soothing", "Nucleoside hỗ trợ làm dịu và phục hồi vẻ tươi trẻ của da.", "A nucleoside that supports skin soothing and youthful renewal."),
    E("dna", "soothing", "Axit nucleic hỗ trợ cấp ẩm và phục hồi da.", "Nucleic acid supporting hydration and skin repair.", exact=True),
    E("calamine", "soothing", "Khoáng kẽm hồng giúp làm dịu nhanh nốt mụn sưng đỏ và hút dầu thừa.", "A soothing pink zinc mineral that calms redness and absorbs excess oil."),
    E("guaiazulene", "soothing", "Hoạt chất xanh tự nhiên từ hoa cúc, giúp làm dịu mạnh da đỏ rát.", "A blue chamomile-derived compound that strongly calms red, irritated skin."),
    E("escin", "soothing", "Chiết xuất hạt dẻ ngựa giúp làm dịu và giảm sưng bọng nhẹ.", "Horse chestnut saponin that helps soothe and reduce mild puffiness.", exact=True),
    E(("hydroxyphenyl propamidobenzoic acid", "4-t-butylcyclohexanol", "avena sativa kernel flour", "avena sativa flour", "colloidal oatmeal", "oleanolic acid", "paeonol", "magnolol", "daf patented natural complex", "mucopolysaccharide polysulfate", "heparin sodium", "sodium heparin", "tetrasodium tetracarboxymethyl naringeninchalcone"), "soothing", "Thành phần làm dịu, giúp giảm cảm giác nóng rát, đỏ và châm chích.", "A calming ingredient that helps reduce stinging, redness and discomfort."),
    E("camphor", "soothing", "Long não tạo cảm giác mát; có thể gây kích ứng ở da nhạy cảm.", "Camphor; gives a cooling sensation and may irritate sensitive skin.", exact=True),
    E(("menthol", "menthyl lactate", "methyl diisopropyl propionamide", "ethyl menthane carboxamide"), "soothing", "Chất tạo cảm giác mát lạnh; có thể hơi châm chích với da rất nhạy cảm.", "A cooling agent; may tingle or irritate very sensitive skin."),
    E("vanillyl butyl ether", "other", "Chất tạo ấm nhẹ bề mặt khi thoa.", "A mild warming sensory agent."),
    E("caffeine", "antioxidant", "Chống oxy hoá, giúp giảm bọng và quầng thâm nhẹ.", "An antioxidant that helps reduce puffiness and mild dark circles."),
    E(("tocopheryl acetate", "tocopherol", "tocotrienols", "vitamin e", "tocopheryl linoleate", "sodium tocopheryl phosphate"), "antioxidant", "Vitamin E, chống oxy hoá và giữ công thức không bị ôi.", "Vitamin E; an antioxidant that also keeps the formula from going rancid."),
    E(("ascorbyl palmitate", "sodium ascorbate"), "antioxidant", "Dẫn xuất vitamin C dùng làm chất chống oxy hoá và bảo vệ công thức.", "A vitamin C derivative used as an antioxidant and formula stabilizer."),
    E(("ferulic acid", "ethyl ferulate", "hydroxycinnamic acid", "phenethyl caffeate"), "antioxidant", "Chất chống oxy hoá mạnh từ thực vật, giúp ổn định và tăng hiệu quả bảo vệ da.", "A potent plant antioxidant that helps stabilize formulas and protect skin."),
    E(("ubiquinone", "hydroxydecyl ubiquinone", "coenzyme q10"), "antioxidant", "CoQ10 / Idebenone, chất chống oxy hoá mạnh hỗ trợ bảo vệ da và chống lão hoá.", "CoQ10 or idebenone; a potent antioxidant supporting skin defense and anti-aging."),
    E(("resveratrol", "astaxanthin", "ergothioneine", "carnosine", "quercetin", "isoquercitrin", "rutin", "troxerutin", "glucosylrutin", "hesperidin", "naringin", "chrysin", "silybin", "silymarin", "curcumin", "tetrahydrocurcumin", "tetrahydrobisdemethoxydiferuloylmethane", "tetrahydrodemethoxydiferuloylmethane", "phloretin", "melatonin", "fullerenes", "nordihydroguaiaretic acid", "ursolic acid", "fulvic acid", "thioctic acid", "α-lipoic acid", "superoxide dismutase", "acetyl zingerone", "soy isoflavones", "tetrahydrodiferuloylmethane", "oxothiazolidinecarboxylic acid", "dimethylmethoxy chromanol", "lutein", "lycopene", "xanthophyll", "n-hydroxysuccinimide", "spermidine"), "antioxidant", "Chất chống oxy hoá chuyên sâu, giúp bảo vệ da trước gốc tự do và lão hoá sớm.", "A potent antioxidant that helps protect skin from free radicals and premature aging."),
    E(("beta-carotene", "β-carotene"), "antioxidant", "Tiền chất vitamin A có tính chống oxy hoá và tạo sắc cam tự nhiên.", "A vitamin A precursor with antioxidant benefits and a natural orange tint."),
    E(("cyanocobalamin", "vitamin b12", "pyridoxine", "pyridoxal", "biotin", "folic acid", "thiamine", "riboflavin", "pantothenic acid", "pantethine", "panthenyl triacetate", "calcium pantothenate", "phytonadione", "menadione"), "antioxidant", "Vitamin hỗ trợ nuôi dưỡng, làm dịu và phục hồi sức sống cho da.", "A vitamin supporting skin nourishment, calming and vitality."),
    E(("niacin", "ethyl nicotinate", "hexyl nicotinate"), "antioxidant", "Dẫn xuất vitamin B3, hỗ trợ tuần hoàn và nuôi dưỡng da; có thể gây ấm nhẹ thoáng qua.", "A vitamin B3 derivative; supports skin conditioning and may cause brief warmth.", exact=True),
    E(("bht", "bha", "tbhq", "butylated hydroxyanisole", "butylhydroxytoluene", "dilauryl thiodipropionate"), "antioxidant", "Chất chống oxy hoá giúp công thức bền, dùng lượng rất nhỏ.", "An antioxidant that keeps the formula stable, used in tiny amounts."),
    E(("pentaerythrityl tetra-di-t-butyl hydroxyhydrocinnamate", "tetrakis methane", "sodium metabisulfite", "sodium pyrosulfite", "sodium sulfite", "sodium bisulfite", "propyl gallate", "diethylhexyl syringylidenemalonate", "benzotriazolyl dodecyl p-cresol", "sodium benzotriazolyl butylphenol sulfonate", "tris citrate"), "antioxidant", "Chất chống oxy hoá/ổn định giúp bảo vệ màu sắc và hoạt chất trong sản phẩm.", "A stabilizing antioxidant that protects the product's color and actives."),
    E(("epigallocatechin", "gallyl glucoside", "camellia sinensis"), "antioxidant", "Polyphenol trà xanh, chống oxy hoá và làm dịu.", "Green tea polyphenol; antioxidant and soothing."),
    E(("manganese gluconate", "copper gluconate", "magnesium gluconate", "calcium gluconate", "potassium gluconate", "iron gluconate", "copper sulfate", "manganese sulfate", "ferric sulfate", "zinc chloride", "zinc citrate", "manganese chloride", "mineral salts"), "other", "Khoáng vi lượng, hỗ trợ quá trình tự bảo vệ và cân bằng của da.", "Trace minerals that support the skin's own defenses and balance."),
    # ---- UV filters
    E("zinc oxide", "uv_filter", "Màng lọc khoáng, chắn cả UVA và UVB, rất dịu.", "Mineral filter; blocks both UVA and UVB and is very gentle."),
    E(("titanium dioxide", "titanium oxide"), "uv_filter", "Màng lọc khoáng, chắn tốt UVB và một phần UVA.", "Mineral filter; blocks UVB well and part of UVA."),
    E(("bis-ethylhexyloxyphenol methoxyphenyl triazine", "bisethylhexyloxyphenol methoxyphenyl triazine"), "uv_filter", "Tinoshield/Tinosorb S, màng lọc phổ rộng UVA và UVB, rất bền.", "Tinosorb S; a very stable broad-spectrum UVA and UVB filter."),
    E("tris-biphenyl triazine", "uv_filter", "Tinosorb A2B, màng lọc thế hệ mới chắn mạnh tia UVB và UVA2.", "Tinosorb A2B; a modern filter offering strong UVB and UVA2 protection."),
    E("methoxypropylamino cyclohexenylidene", "uv_filter", "Mexoryl 400, màng lọc chắn tia UVA dài.", "Mexoryl 400; filters long UVA rays."),
    E("terephthalylidene dicamphor sulfonic acid", "uv_filter", "Mexoryl SX, màng lọc hoá học chắn tia UVA ngắn, bền ánh sáng.", "Mexoryl SX; a photostable chemical filter for UVA rays."),
    E("diethylamino hydroxybenzoyl hexyl benzoate", "uv_filter", "Uvinul A Plus, màng lọc chắn tia UVA, bền với ánh sáng.", "Uvinul A Plus; a photostable UVA filter."),
    E(("ethylhexyl triazone", "diethylhexyl butamido triazone"), "uv_filter", "Màng lọc thế hệ mới chắn tia UVB rất mạnh và bền với ánh sáng.", "A modern, highly photostable UVB filter."),
    E(("ethylhexyl methoxycinnamate", "octinoxate"), "uv_filter", "Màng lọc chắn tia UVB, kém bền dưới nắng nên thường đi kèm chất khác.", "A UVB filter that breaks down in sunlight, so it is paired with others."),
    E(("butyl methoxydibenzoylmethane", "avobenzone"), "uv_filter", "Avobenzone, màng lọc UVA phổ biến.", "Avobenzone, a common UVA filter."),
    E(("octocrylene", "homosalate", "ethylhexyl salicylate", "octisalate", "drometrizole", "methylene bis-benzotriazolyl", "phenylbenzimidazole sulfonic acid", "polysilicone-15", "benzophenone-", "oxybenzone", "4-methylbenzylidiene camphor", "disodium phenyl dibenzimidazole tetrasulfonate", "phenylene bis-diphenyltriazine", "isoamyl p-methoxycinnamate", "diethylaminohydroxy hexyl benzoyl benzoate", "tea-salicylate"), "uv_filter", "Màng lọc tia UV hoá học.", "A chemical UV filter."),
    E(("butyloctyl salicylate", "ethylhexyl methoxycrylene"), "uv_filter", "Dung môi/chất ổn định giúp hoà tan màng lọc chống nắng và tăng độ bền dưới ánh nắng.", "A sunscreen solvent/photostabilizer that dissolves UV filters and boosts stability."),
    # ---- fatty alcohols and acids (not drying)
    E(("cetearyl alcohol", "cetyl alcohol", "cetanol", "stearyl alcohol", "behenyl alcohol", "arachidyl alcohol", "myristyl alcohol", "lauryl alcohol", "oleyl alcohol", "octyldodecanol", "hexyldecanol", "jojoba alcohol", "c12-15 alcohols", "c14-22 alcohols", "c20-22 alcohols", "c12-16 alcohols"), "emollient", "Cồn béo, làm mềm và tạo độ đặc. Không làm khô da như cồn thường.", "A fatty alcohol; softens and thickens. It does not dry the skin like regular alcohol."),
    E(("stearic acid", "myristic acid", "lauric acid", "palmitic acid", "arachidic acid", "behenic acid", "capric acid", "coconut acid", "c14-28 alkyl acid"), "surfactant", "Axit béo, giúp tạo kết cấu đặc hoặc kết hợp với kiềm tạo bọt làm sạch.", "A fatty acid; thickens formulas or reacts with alkali in cleansers to make foam."),
    # ---- drying alcohol
    E(("alcohol", "alcohol denat", "alcohol denat.", "alcohol denatured", "ethanol", "ethyl alcohol", "denatured alcohol"), "solvent", "Cồn (ethanol), giúp sản phẩm khô và thấm nhanh.", "Alcohol (ethanol); helps the product dry and absorb quickly.", exact=True),
    E(("isopropyl alcohol", "propanol-2", "propyl alcohol"), "solvent", "Cồn bay hơi nhanh, giúp làm khô bề mặt và hoà tan thành phần.", "A fast-evaporating alcohol solvent."),
    E("sd alcohol", "solvent", "Cồn biến tính, giúp sản phẩm khô và thấm nhanh.", "Denatured alcohol; helps the product dry and absorb quickly."),
    E(("t-butyl alcohol", "ethyl acetate", "methylal"), "solvent", "Dung môi bay hơi nhanh hoặc chất biến tính dùng lượng rất nhỏ.", "A fast-evaporating solvent or denaturant used in small amounts."),
    # ---- emollients and occlusives
    E(("petrolatum", "petroleum"), "occlusive", "Vaseline / hydrocarbon khoá ẩm mạnh, rất lành tính.", "Petroleum jelly; a strong, very gentle occlusive."),
    E(("paraffinum liquidum", "liquid paraffin", "mineral oil"), "occlusive", "Dầu khoáng tinh khiết, khoá ẩm tốt và rất ít gây kích ứng.", "Purified mineral oil; seals in moisture well and rarely irritates."),
    E(("beeswax", "cera alba", "synthetic beeswax", "microcrystalline wax", "cera microcristallina", "ceresin", "synthetic wax", "copernicia cerifera cera", "candelilla cera", "candelilla wax", "euphorbia cerifera wax", "carnauba wax", "acacia decurrens flower wax", "jasminum officinale flower wax", "rosa multiflora flower wax", "rhus succedanea fruit wax", "citrus aurantium dulcis peel wax", "spent grain wax", "ozokerite", "seed wax", "lanolin", "paraffin"), "occlusive", "Sáp hoặc mỡ dưỡng tạo màng khoá ẩm và tăng độ đặc cho sản phẩm.", "A wax or rich occlusive that locks in moisture and gives body to the formula."),
    E(("dimethicone", "polydimethylsiloxane", "cyclopentasiloxane", "cyclotetrasiloxane", "cyclohexasiloxane", "disiloxane", "methicone", "dimethiconol", "polysilicone-11", "polysilicone- 11", "trisiloxane", "simethicone", "triethoxycaprylylsilane", "aminopropyl triethoxysilane", "silanetriol"), "emollient", "Silicone tạo lớp màng mịn, khoá ẩm nhẹ, ít gây bít tắc.", "A silicone that forms a smooth film; lightly seals in moisture and rarely clogs pores."),
    E(("polymethylsilsesquioxane", "polypropylsilsesquioxane", "silica", "silicon dioxide", "talc", "nylon-12", "polymethyl methacrylate", "boron nitride", "perlite", "alumina", "aluminum oxide", "barium sulfate", "hydroxyapatite", "pearl powder", "amber powder", "amethyst powder", "ruby powder", "quartz", "tourmaline", "pyrophyllite"), "texture", "Bột khoáng hoặc polymer siêu mịn giúp hút dầu, làm mờ và mịn bề mặt da.", "A fine mineral or polymer powder that absorbs oil and gives a smooth, matte finish."),
    E(("kaolin", "bentonite", "illite", "montmorillonite", "manicouagan clay", "canadian colloidal clay", "moroccan lava clay", "solum fullonum", "volcanic ash", "zeolite", "charcoal powder", "diatomaceous earth", "solum diatomeae"), "texture", "Đất sét hoặc khoáng tự nhiên giúp hút dầu thừa và làm sạch bề mặt da.", "Natural clay or mineral powder that absorbs excess oil and mattifies skin."),
    E(("squalane", "squalene"), "emollient", "Dầu nhẹ giống dầu tự nhiên của da, làm mềm mà không nặng mặt.", "A light oil similar to skin's own oil; softens without feeling heavy."),
    E(("caprylic/capric triglyceride", "caprylic / capric triglyceride", "caprylic/ capric triglyceride", "caprylic capric triglyceride", "caprylic triglyceride", "capric triglyceride", "medium-chain triglycerides", "caprylic/capric", "cocoglycerides", "c10-18 triglycerides", "triolein", "tribehenin", "triheptanoin", "triethylhexanoin", "tricaprylin", "triisostearin"), "emollient", "Triglyceride nhẹ giúp làm mềm da mà ít gây nặng mặt.", "A light triglyceride that softens skin without a heavy feel."),
    E(("isopropyl myristate", "isopropyl palmitate", "isopropyl isostearate", "myristyl myristate", "ethylhexyl palmitate", "octyl palmitate", "ethylhexyl stearate", "cetyl palmitate", "ethyl oleate"), "emollient", "Ester làm mềm, giúp kem tán dễ.", "A softening ester that helps creams spread."),
    E(("diisopropyl sebacate", "dibutyl adipate", "diisopropyl adipate", "isocetyl stearate", "isocetyl stearoyl stearate", "isopropyl lauroyl sarcosinate", "c12-15 alkyl benzoate", "alkyl benzoate", "phenethyl benzoate", "dicaprylyl carbonate", "diethylhexyl carbonate", "dicaprylyl ether", "coco-caprylate", "cetyl ethylhexanoate", "cetearyl ethylhexanoate", "cetearyl octanoate", "isononyl isononanoate", "cetearyl isononanoate", "isodecyl neopentanoate", "isodecyl isononanoate", "isodecyl salicylate", "ethylhexyl isononanoate", "ethylhexyl hydroxystearate", "octyldodecyl neopentanoate", "isostearyl palmitate", "isostearyl glyceryl ether", "cetyl glyceryl ether", "cetyl acetate", "c12-13 alkyl lactate", "c12-15 alkyl lactate", "lauryl lactate", "lauryl olivate", "decyl cocoate", "decyl oleate", "caprylyl caprylate/caprate", "dicaprylate/dicaprate", "trimethylolpropane tricaprylate", "stearyl behenate", "stearyl caprylate", "stearyl heptanoate", "tridecyl stearate", "triethylhexyl trimellitate", "myreth-3 myristate", "di-c12-13 alkyl malate", "castoryl maleate", "castor isostearate succinate", "isoamyl laurate", "hexyl laurate", "neopentyl glycol", "diisostearyl malate", "propylheptyl caprylate", "oleyl erucate", "octyldodecyl myristate", "tridecyl trimellitate", "ethylhexyl olivate", "jojoba esters", "isopropyl jojobate", "cetyl esters", "ethyl esters", "ethyl macadamiate", "ethyl linoleate", "ethyl linolenate", "meadowfoam estolide", "pentaerythrityl", "dipentaerythrityl", "bis-diglyceryl", "phytosteryl", "isosorbide dicaprylate", "triethyl citrate", "trihydroxystearin", "dextrin palmitate", "methyl hydrogenated rosinate", "glyceryl ricinoleate", "glyceryl rosinate", "hydrogenated palm glycerides", "hydrogenated palm kernel glycerides"), "emollient", "Ester làm mềm nhẹ, giúp sản phẩm tán mượt và hỗ trợ hoà tan thành phần tan dầu.", "A light softening ester that improves spreadability and dissolves oil-soluble ingredients."),
    E(("hydrogenated polyisobutene", "polyisobutene", "polybutene", "hydrogenated polydecene", "polydecene", "hydrogenated didecene", "hydrogenated poly", "dodecane", "isododecane", "isohexadecane", "isoparaffin", "alkane", "olefin", "undecane", "tridecane", "tetradecene", "hexadecene", "octadecene"), "emollient", "Hydrocarbon làm mềm nhẹ hoặc bay hơi nhanh, giúp sản phẩm mịn và ráo.", "A light emollient or fast-evaporating hydrocarbon that gives a smooth, dry finish."),
    E("butyrospermum parkii", "occlusive", "Bơ hạt mỡ (shea), nuôi dưỡng và khoá ẩm cho da khô.", "Shea butter; nourishes and seals in moisture for dry skin."),
    E("simmondsia chinensis", "emollient", "Dầu jojoba, gần giống dầu tự nhiên của da.", "Jojoba oil, very close to skin's own oil."),
    E("olea europaea", "emollient", "Dầu ô liu, nuôi dưỡng da và hoà tan bụi bẩn, lớp trang điểm.", "Olive oil; nourishes and dissolves dirt and makeup."),
    # ---- surfactants
    E("sodium laureth sulfate", "surfactant", "Chất làm sạch tạo bọt nhiều, dịu hơn SLS.", "A high-foaming cleanser, gentler than SLS."),
    E(("sodium lauryl sulfate", "ammonium lauryl sulfate", "sodium c14-16 olefin sulfonate", "sodium cetearyl sulfate", "sodium dodoxynol-40 sulfate", "zinc coceth sulfate", "diethylhexyl sodium sulfosuccinate", "docusate sodium", "disodium lauryl sulfosuccinate"), "surfactant", "Chất làm sạch tạo bọt mạnh hoặc vừa.", "A strong-to-moderate foaming cleansing surfactant."),
    E(("cocamidopropyl betaine", "cocamidopropyl hydroxysultaine", "coco-betaine", "lauryl betaine", "capryl/capramidopropyl betaine", "lauryl hydroxysultaine", "cocoamphodiacetate", "cocoamphoacetate", "disodium laureth sulfosuccinate"), "surfactant", "Chất làm sạch lưỡng tính/dịu nhẹ, thường dùng để giảm độ gắt của chất tạo bọt.", "A mild cleanser, often used to soften harsher foaming agents."),
    E(("sarcosinate", "sarcosin", "isethionate", "glutamate", "stearoyl glutamic acid", "cocoyl taurate", "stearoyl taurate", "methyltaurate", "cocoyl glycinate", "lauroyl aspartate", "tea-cocoyl alaninate", "cocoyl alaninate", "glucoside", "cocoyl methyl glucamide", "cocoyl apple amino acids", "sodium cocoyl amino acids", "lauroyl methylaminopropionate", "disodium 2-sulfolaurate", "sodium methyl 2-sulfolaurate", "sodium surfactin", "saponins"), "surfactant", "Chất làm sạch dịu, gốc axit amin hoặc đường.", "A gentle amino-acid or sugar-based cleanser."),
    E(("sodium palmitate", "sodium laurate", "sodium myristate", "sodium oleate", "sodium olivate", "potassium laurate", "potassium myristate", "potassium palmitate", "potassium cocoate"), "surfactant", "Muối xà phòng từ axit béo, tạo bọt làm sạch sâu.", "A fatty-acid soap salt that creates rich cleansing foam."),
    E(("cetrimonium", "behentrimonium", "bentrimonium", "steartrimonium", "myrtrimonium", "dicocodimonium", "laurylpyridinium", "cetylpyridinium", "benzalkonium", "cocamidopropyl dimethylamine", "cocamidopropyl pg-dimonium", "hydroxypropyltrimonium", "stearamine"), "surfactant", "Chất hoạt động bề mặt cation, làm mềm hoặc kháng khuẩn ở lượng nhỏ.", "A cationic surfactant; conditions or provides antimicrobial support in small amounts."),
    E(("cocamide dea", "cocamide mea", "lauramide dea", "lauramidopropylamine oxide"), "surfactant", "Chất tăng bọt và ổn định bọt trong sữa rửa mặt.", "A foam booster and stabilizer in cleansers."),
    # ---- emulsifiers and solubilizers
    E(("poloxamer", "polysorbate", "polyglyceryl", "tween 20", "tween 60", "cremophor rh 40"), "emulsifier", "Chất nhũ hoá nhẹ, giúp hoà tan dầu vào nước hoặc làm sạch dịu.", "A mild emulsifier that dissolves oil in water or cleanses gently."),
    E(("peg-", "peg/", "ppg-", "ceteareth", "cetearyl olivate", "isoceteth", "sorbeth", "steareth", "laureth-", "laureth 23", "beheneth-", "choleth-", "oleth-", "ceteth-", "trideceth-", "octyldodeceth-", "pareth-", "pareth -", "buteth-", "alketh-", "octoxynol-", "polyoxyl 40 stearate", "glyceryl stearate", "glyceryl oleate", "glyceryl laurate", "glyceryl behenate", "glyceryl dibehenate", "glyceryl linoleate", "glyceryl linolenate", "glyceryl arachidonate", "glyceryl palmitate", "glyceryl citrate", "glyceryl isostearate", "glyceryl mono", "glycol stearate", "glycol distearate", "acetylated glycol stearate", "hydrogenated vegetable glycerides citrate", "stearoyl macrogolglycerides", "sorbitan", "potassium cetyl phosphate", "cetyl phosphate", "cethyl phosphate", "sodium dihydroxycetyl phosphate", "sodium lauryl phosphate", "potassium laureth phosphate", "c20-22 alkyl phosphate", "dicetyl phosphate", "sodium lauroyl lactylate", "sodium stearoyl lactylate", "lauroyl lactylate", "sucrose stearate", "sucrose distearate", "sucrose laurate", "methyl glucose sesquistearate", "inulin lauryl carbamate", "sodium cholate", "tributyl citrate"), "emulsifier", "Chất nhũ hoá, giúp dầu và nước hoà quyện đều trong công thức.", "An emulsifier that helps oil and water blend smoothly in the formula."),
    E(("dimethyl isosorbide", "ethoxydiglycol", "diethoxyethyl succinate", "tetrahydropiperine", "tetrahydromethylpiperidine carboxamide"), "solvent", "Dung môi hoặc chất tăng thấm giúp hoạt chất đi vào da tốt hơn.", "A solvent or penetration enhancer that helps actives absorb better."),
    # ---- texture
    E(("xanthan gum", "xanthangummi", "carbomer", "carbopol", "carboxyvinyl polymer", "hydroxyethylcellulose", "hydroxypropyl methylcellulose", "hydroxypropyl guar", "microcrystalline cellulose", "cellulose", "polyacrylate", "polyacrylic acid", "alkyl acrylate", "acrylates/c 10-30 alkyl", "hydroxyethyl acrylate", "polyacrylamide", "acryloyldimethyl", "sclerotium gum", "succinoglycan", "crosspolymer", "copolymer", "polyvinyl alcohol", "polyether-", "polystyrene", "polyamide-", "polyester-", "polyurethane", "triacontanyl pvp", "glyceryl polymethacrylate", "hectorite", "starch", "arrowroot", "tapioca", "amylopectin", "polyethylene", "propylene carbonate", "aluminum hydroxide", "aluminium hydroxide", "aluminum stearate", "aluminum/magnesium hydroxide stearate", "magnesium stearate", "isopropyl titanium triisostearate", "dibutyl ethylhexanoyl glutamide", "dibutyl lauroyl glutamide", "polyphosphorylcholine", "viscosity adjuster", "viscosity modifier"), "texture", "Chất tạo gel, tạo màng hoặc ổn định độ đặc cho sản phẩm.", "Gives the product its gel feel, film or stable thickness."),
    E("pvp", "texture", "Polymer tạo màng giúp sản phẩm bám mịn trên da.", "A film-forming polymer that helps the product sit smoothly.", exact=True),
    E(("maltodextrin", "dextrin", "cyclodextrin"), "texture", "Đường phức tạo độ đặc, bọc ổn định hoạt chất và giúp bề mặt mịn.", "A complex sugar that thickens, stabilizes actives and gives a smooth finish."),
    E(("sodium chloride", "potassium chloride", "magnesium chloride", "calcium chloride", "magnesium sulfate", "magnesium sulphate", "sodium sulfate", "potassium sulfate", "calcium sulfate", "potassium alum", "maris sal", "sea salt"), "texture", "Muối khoáng giúp điều chỉnh độ đặc và ổn định công thức.", "A mineral salt that adjusts thickness and stabilizes the formula."),
    # ---- preservatives
    E("phenoxyethanol", "preservative", "Chất bảo quản phổ biến và an toàn ở nồng độ tối đa 1%.", "A common preservative, safe at up to 1%."),
    E("paraben", "preservative", "Chất bảo quản có lịch sử dài, an toàn ở nồng độ cho phép.", "A long-used preservative, safe at permitted levels."),
    E(("methylisothiazolinone", "methylchloroisothiazolinone"), "preservative", "Chất bảo quản mạnh (MI/MCI), dễ gây dị ứng tiếp xúc nhất là trong sản phẩm lưu trên da.", "A strong preservative (MI/MCI) linked to contact allergy, especially in leave-on products."),
    E(("hydroxyacetophenone", "glyceryl caprylate", "caprylhydroxamic acid", "levulinic acid", "sodium levulinate", "p-anisic acid", "sodium anisate", "phenylpropanol", "phenethyl alcohol", "tropolone", "tropolon", "hydroxymethoxyphenyl decanone"), "preservative", "Chất hỗ trợ bảo quản dịu nhẹ kèm tính chống oxy hoá hoặc làm mềm.", "A gentle preservative booster with antioxidant or conditioning properties."),
    E(("chlorphenesin", "sodium benzoate", "potassium benzoate", "benzoic acid", "potassium sorbate", "sorbic acid", "sodium dehydroacetate", "benzyl alcohol", "polyaminopropyl biguanide", "dehydroacetic acid", "iodopropynyl butylcarbamate", "lodopropyny butylcarbamate", "quaternium-15", "quaternium-60", "quaternium-80", "chlorhexidine digluconate", "sodium thiosulfate", "silver citrate", "silver oxide", "potassium thiocyanate", "lactoperoxidase", "lactoferrin"), "preservative", "Chất bảo quản, ngăn vi khuẩn và nấm mốc phát triển.", "A preservative that stops bacteria and mould growing."),
    E("piroctone olamine", "preservative", "Chất chống nấm, hỗ trợ bảo quản và giảm mụn do nấm.", "An antifungal; helps preserve and reduces fungal acne."),
    # ---- pH and chelators
    E(("sodium hydroxide", "natriumhydroxid", "potassium hydroxide", "k hydroxide", "hydroxide k", "ammonium hydroxide", "calcium hydroxide", "triethanolamine", "triethanol-amine", "aminomethyl propanol", "diisopropanolamine", "triisopropanolamine", "tromethamine", "tetrahydroxypropyl ethylenediamine", "sodium citrate", "na citrate", "sodium carbonate", "potassium carbonate", "calcium carbonate", "disodium phosphate", "sodium phosphate", "potassium phosphate", "dipotassium phosphate", "sodium metaphosphate", "tricalcium phosphate", "sodium glycerophosphate", "sodium bicarbonate", "sodium acetate", "sodium malate", "sodium succinate", "disodium succinate", "calcium lactate", "sodium borate", "ph adjuster"), "ph_adjuster", "Điều chỉnh và đệm độ pH của sản phẩm, lượng dùng rất nhỏ.", "Adjusts and buffers the product's pH, used in tiny amounts."),
    E(("citric acid", "acid citric", "acidum citricum", "citric 'acid", "acetic acid", "gluconic acid", "adipic acid", "hydrochloric acid", "toluene sulfonic acid", "sodium salicylate"), "ph_adjuster", "Axit/muối hữu cơ dùng ở lượng nhỏ để cân bằng pH hoặc bảo quản sản phẩm.", "An acid or salt used in tiny amounts to balance pH or stabilize the formula."),
    E(("edta", "edetate", "sodium phytate", "trisodium ethylenediamine disuccinate", "sodium gluconate", "tetrasodium pyrophosphate", "sodium polyphosphate", "etidronic acid", "ammonium xylenesulfonate"), "chelator", "Giữ công thức ổn định, giúp chất bảo quản hiệu quả hơn.", "Keeps the formula stable and helps the preservatives work."),
    # ---- colorants, shimmer, propellants & scent compounds
    E(("iron oxide", "ci 77", "ci 75", "ci 73", "ci 40", "ci 19", "ci 42", "ci 15", "ci 14", "ci 17", "ci 16", "ci 45", "ci 60", "ci 61", "ci 12", "cl 42090", "yellow 4", "yellow 5", "red 33", "red 4", "blue 1", "green 3", "green 5", "green 6", "violet 2", "ext. violet 2", "chromium oxide green", "sunset yellow", "tartrazine", "ultramarines", "caramel", "melanin", "amino esters-1"), "other", "Chất tạo màu mỹ phẩm (màu khoáng hoặc màu thực phẩm an toàn ở liều cho phép).", "A cosmetic colorant used to tint the formula."),
    E(("mica", "synthetic fluorphlogopite", "tin oxide", "magnesium oxide"), "texture", "Khoáng tạo độ bắt sáng nhẹ và hiệu ứng bề mặt mịn.", "A mineral powder that adds subtle radiance and a smooth finish."),
    E(("gold", "colloidal gold", "colloidal silver"), "other", "Hạt kim loại/keo siêu mịn tạo hiệu ứng thẩm mỹ hoặc hỗ trợ kháng khuẩn nhẹ.", "Fine metal or colloidal particles for cosmetic appeal or mild antimicrobial support."),
    E(("nitrogen", "isobutane", "carbon dioxide", "carbonic acid", "methyl perfluoroisobutyl ether"), "other", "Khí đẩy hoặc khí sủi bọt dùng trong xịt khoáng/mặt nạ sủi bọt.", "A propellant or effervescent gas used in mists or bubbling masks."),
    E(("perfume", "flavor", "fragrance+", "parfum/fragrance++", "aromatics", "cedrol", "benzyl benzoate", "benzyl cinnamate", "amyl cinnamal", "cinnamal", "cinnamyl alcohol", "d-limonene", "linalol", "ethyl linalool", "linalyl acetate", "terpineol", "eucalyptol", "hydroxycitronellal", "farnesol", "butylphenyl methylpropional", "raspberry ketone", "methyldihydrojasmonate", "citronellyl methylcrotonate", "acetyl cedrene", "ethylene brassylate", "gamma-undecalactone", "hexenyl acetate", "3-hexenol", "2-t-butylcyclohexyl acetate", "2,4-dimethyl-3-cyclohexene carboxaldehyde", "methylenedioxyphenyl methylpropanal", "tetramethyl acetyloctahydronaphthalenes"), "fragrance", "Hợp chất tạo mùi hương trong mỹ phẩm.", "A scent compound used for fragrance."),
    # ---- named plant extracts
    E("benincasa hispida", "extract", "Chiết xuất bí đao, làm dịu và hỗ trợ kiểm soát dầu.", "Winter melon extract; soothes and helps control oil."),
    E("cucumis sativus", "extract", "Chiết xuất dưa leo, làm dịu và cấp ẩm.", "Cucumber extract; soothes and hydrates."),
    E("panax ginseng", "extract", "Chiết xuất nhân sâm, chống oxy hoá.", "Ginseng extract; antioxidant."),
    E("camellia oleifera", "extract", "Chiết xuất lá trà dầu, chống oxy hoá.", "Camellia oleifera leaf extract; antioxidant."),
    E("oryza sativa", "extract", "Chiết xuất gạo, giúp da mềm và sáng hơn.", "Rice extract; helps skin feel softer and look brighter."),
    E("citrus junos", "extract", "Chiết xuất quả yuzu, giàu vitamin C, giúp da tươi sáng.", "Yuzu extract; rich in vitamin C, brightens the skin."),
    E("aloe barbadensis", "soothing", "Lô hội, làm dịu và cấp ẩm.", "Aloe; soothes and hydrates."),
    E(("juglans regia shell powder", "rosa damascena flower", "rosa centifolia flower", "calendula officinalis", "white willow bark", "witch hazel", "hamamelis virginiana", "azadirachta indica", "melaleuca", "corallina officinalis", "acacia", "taraxacum officinale", "theobroma cacao", "triticum vulgare", "zea mays", "cucurbita pepo", "carthamus tinctorius", "prunus dulcis", "citrus aurantium dulcis", "hippophae rhamnoides water", "turmeric", "curcuma longa root powder", "houttuynia cordata powder", "artemisia capillaris powder", "artemisia princeps leaf powder", "coffea arabica seed powder", "cicer arietinum seed powder", "phaseolus angularis seed powder", "phaseolus radiatus seed powder", "caesalpinia sappan stem powder", "cocos nucifera shell powder", "chlorella vulgaris powder", "eggplant", "grapefruit", "lemon", "lime", "orange", "spearmint", "mentha piperita", "lavandula angustifolia", "salvia sclarea", "ocimum basilicum", "niaouli", "bamboo vinegar", "vinegar"), "extract", "Thành phần nguồn gốc thực vật giúp làm dịu, chống oxy hoá hoặc tẩy tế bào chết nhẹ.", "A plant-derived ingredient offering soothing, antioxidant or mild exfoliating care."),
    E("tea", "ph_adjuster", "Viết tắt của Triethanolamine, chất điều chỉnh pH dùng lượng nhỏ.", "Short for triethanolamine, a pH adjuster used in small amounts.", exact=True),
    E("bee venom", "soothing", "Nọc ong liều thấp hỗ trợ săn chắc; cần thận trọng nếu dị ứng ong.", "Low-dose bee venom for firming; use caution if allergic to bee stings."),
    E("milk", "humectant", "Sữa/protein sữa giúp làm mềm và cấp ẩm nhẹ.", "Milk proteins and lipids that soften and lightly hydrate.", exact=True),
    # ---- fallbacks
    E(("hyaluron", "hyalouronate"), "humectant", "Dạng hyaluronic acid, giữ nước giúp da căng mọng.", "A form of hyaluronic acid that holds water for plump skin."),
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
    spf: bool | None = None,
) -> IngredientInfo:
    """`position` is 0-based; the result uses 1-based positions like a label. `spf` says whether the
    product is a sunscreen or sold with an SPF (None: a single ingredient looked up on its own).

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
    elif active is not None and (entry is None or entry.role not in ("active", "soothing")) and not (
        # The 55-active-table classes group many ingredients; the dictionary's own line for the
        # ingredient (a particular UV filter, lecithin, kaolin...) says more than the group note.
        entry is not None and active.cls in PREFER_ENTRY_TEXT
    ):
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
    if active is not None and active.cls == ActiveClass.uv_filter and spf is False:
        # Same rule as the scorer: a UV filter outside a sunscreen or SPF product is not a sunscreen.
        pass
    elif active is not None and spf is True and active.cls in kb.LOW_DOSE_IN_SUNSCREEN and kb.is_trace(active.cls, position, line, declared, raw, True):
        info.irritation = 0
        info.notes.append(T(
            f"Trong kem chống nắng, {ACTIVE[active.cls]} chỉ có lượng nhỏ (làm mịn, chống oxy hoá hoặc chỉnh pH), "
            "không phải để tẩy da chết hay trị liệu, nên không được tính khi chấm điểm routine.",
            f"In a sunscreen, {ACTIVE[active.cls]} is only a small amount (texture, antioxidant or pH), "
            "not an exfoliating or treatment dose, so it doesn't count when scoring the routine.",
        ))
    elif active is not None and kb.is_trace(active.cls, position, line, declared, raw, spf is True):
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
    spf = kb.is_spf_product(product.category.value, product.name)
    details = [explain_one(raw, i, declared, avoid, line, spf) for i, raw in enumerate(product.ingredients) if raw.strip()]
    return ProductDetail(**product.model_dump(), ingredient_details=details, roles={k: ROLE_LABELS[k] for k in ROLE_LABELS})
