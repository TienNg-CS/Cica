"""Grounded RAG knowledge extractor & NLU router (Vietnamese/English).

Fixes applied after 7-layer RAG audit:
  1. Compound pigment terms ('thâm mụn', 'mờ thâm') stripped before matching generic 'mụn'.
  2. Educational / troubleshooting queries ('tại sao', 'phân biệt', 'purging', 'pilling', INCI)
     route cleanly to Hybrid RAG Q&A instead of hijacking into Routine Advisory.
  3. Brand-specific product questions route to 'product_handoff' -> Routine Builder.
  4. 'chữ T dầu, 2 má khô' resolves to combo_dry; negated actives are NOT added to existing_actives.
"""

from __future__ import annotations

import functools
import re
from typing import Any

from ..scoring.kb import fold_vietnamese
from .active_kb import KnowledgeBase, load_kb

ACTIVE_ALIASES: list[tuple[str, int]] = [
    ("tazarotene", 6),
    ("tretinoin", 5),
    ("adapalene", 4),
    ("bakuchiol", 3),
    ("retinaldehyde", 2),
    ("retinal", 2),
    ("retinol", 1),
    ("salicylic", 7),
    ("bha", 7),
    ("glycolic", 8),
    ("gluconolactone", 9),
    ("lactobionic", 9),
    ("pha", 9),
    ("azelaic", 10),
    ("lactic", 11),
    ("mandelic", 12),
    ("lha", 13),
    ("niacinamide", 14),
    ("vitamin b3", 14),
    ("b3", 14),
    ("vitamin c", 15),
    ("vit c", 15),
    ("ascorbic", 15),
    ("l-aa", 15),
    ("tranexamic", 16),
    ("txa", 16),
    ("arbutin", 17),
    ("ferulic", 18),
    ("symwhite", 19),
    ("377", 19),
    ("idebenone", 20),
    ("coq10", 20),
    ("glutathione", 21),
    ("astaxanthin", 22),
    ("brightenyl", 22),
    ("thiamidol", 23),
    ("melasyl", 24),
    ("hyaluronic", 25),
    ("ha", 25),
    ("peptides", 26),
    ("peptide", 26),
    ("egf", 26),
    ("panthenol", 27),
    ("vitamin b5", 27),
    ("b5", 27),
    ("ceramide", 28),
    ("squalane", 29),
    ("glycerin", 29),
    ("urea", 30),
    ("nmf", 30),
    ("ectoin", 31),
    ("collagen", 32),
    ("oc sen", 33),
    ("snail", 33),
    ("rau ma", 34),
    ("centella", 34),
    ("cica", 34),
    ("madecassoside", 34),
    ("keo ong", 35),
    ("tra xanh", 35),
    ("ngai cuu", 35),
    ("cam thao", 35),
    ("tram tra", 36),
    ("tea tree", 36),
    ("diep ca", 36),
    ("heartleaf", 36),
    ("zinc pca", 37),
    ("zinc oxide", 37),
    ("zinc", 37),
    ("kem", 37),
    ("dat set", 38),
    ("kaolin", 38),
    ("bentonite", 38),
    ("clay", 38),
    ("luu huynh", 39),
    ("sulfur", 39),
    ("benzoyl peroxide", 40),
    ("bpo", 40),
    ("hydrocolloid", 41),
    ("dan mun", 41),
    ("ippn", 42),
    ("ipmp", 42),
    ("hocl", 43),
    ("hypochlorous", 43),
    ("galactomyces", 44),
    ("bifida", 44),
    ("len men", 44),
    ("loi khuan", 44),
    ("enzyme", 45),
    ("liposome", 46),
    ("spicule", 47),
    ("vi kim", 47),
    ("reedle", 47),
    ("nad+", 48),
    ("nmn", 48),
    ("pdrn", 49),
    ("peeling gel", 50),
    ("gommage", 50),
    ("exosome", 51),
    ("kem chong nang", 52),
    ("chong nang", 52),
    ("sunscreen", 52),
    ("kcn", 52),
    ("caffeine", 53),
    ("haloxyl", 54),
    ("vitamin k", 54),
    ("dau thuc vat", 55),
    ("aha", 8),
]

PREGNANCY_PATTERNS = [
    r"\bmang thai\b", r"\bco bau\b", r"\bme bau\b", r"\bdang bau\b", r"\bmang bau\b", r"\bco em be\b",
    r"\bco thai\b(?!\s+do\b)",  # not 'có thái độ'
    r"\bthai ky\b", r"\btam ca nguyet\b", r"\btrimester\b",
    r"\bbau (?:duoc )?\d+ (?:thang|tuan)\b", r"\bsap sinh\b",
    r"\bbau bi\b", r"\b(?:luc|khi|trong luc|thoi gian|thoi ky|dang) (?:mang )?bau\b",
    r"\bcho con bu\b", r"\bnuoi con bang sua me\b", r"\bem be.*bu\b", r"\bpregnant\b", r"\bpregnancy\b",
    r"\bexpecting a (?:baby|child)\b", r"\bbreast ?feeding\b", r"\bnursing\b",
]
# 'mình không mang thai' / 'I am not pregnant' must not stop the conversation.
NEGATED_PREGNANCY = (
    r"\b(?:khong|ko|chua|not|neither|nor)\s+(?:he\s+|phai\s+(?:la\s+)?|dang\s+)?"
    r"(?:mang thai|mang bau|co thai|co bau|bau|thai ky|cho con bu|nuoi con bang sua me|pregnant|breast ?feeding|nursing)\b"
)
SEVERE_ACNE_PATTERNS = [
    r"\bmun nang\b", r"\bmun boc\b", r"\bmun cuc\b", r"\bmun viem nang\b",
    # 'mức 3' only when it is about acne, not 'nồng độ ở mức 3%'.
    r"\bmun\b[^.!?%]{0,40}\bmuc 3\b(?!\s*%)", r"\bsevere acne\b", r"\bcystic acne\b", r"\bnodular\b",
]
DISEASE_PATTERNS = [
    r"\bviem da co dia\b", r"\bvay nen\b", r"\brosacea\b", r"\beczema\b",
    r"\bpsoriasis\b", r"\bdi ung cap\b", r"\bsung moi\b", r"\bsung mat\b",
    r"\bme day\b", r"\bchay nuoc vang\b", r"\bnhiem corticoid\b", r"\bisotretinoin\b",
    r"\bbong bo\b", r"\bbong nuoc soi\b", r"\bbong hoa chat\b", r"\bbong nhiet\b", r"\bbong rop\b",
    # 'bỏng' (burn) folds to 'bong', like 'bọng mắt' (puffy eyes), 'bong tróc' (peeling) and 'bóng dầu' (oily shine):
    # accented 'bị bỏng' is checked in detect_medical_stop; unaccented, only unambiguous burn contexts count.
    r"\bbi bong\s+(?:o|tren|nang|da|bo|nuoc|hoa chat|nhiet|dien|lua)\b",
    r"\bvet thuong ho\b",
    # 'chàm' (eczema) folds to 'cham', like 'chấm' (dab), 'chậm' (slow) and 'châm' (sting): the accented
    # word is checked in detect_medical_stop; unaccented, only these unambiguous forms count.
    r"\bbi cham\s+(?:o|tren)\s+(?:ma|mat|tay|co|chan|tran|cam)\b", r"\bcham sua\b", r"\bcham the tang\b",
]
_ECZEMA_ACCENTED = [r"(?<!\w)chàm(?!\w)"]
_BURN_ACCENTED = [r"(?<!\w)bị\s+bỏng(?!\w)"]

# A mole or spot that changes (grows, bleeds, changes colour, itches, has ragged edges) can be melanoma
# or another skin cancer: see a dermatologist, never a cosmetic routine.
LESION_PATTERNS = [
    r"\b(?:not ruoi|nut ruoi|mole)\b[^.!?]{0,40}"
    r"\b(?:to ra|lon ra|lan rong|phat trien nhanh|chay mau|ri mau|doi mau|chuyen mau|vien nham nho|"
    r"khong deu|ngua|loet|grow(?:s|ing)?|bigger|bleed(?:s|ing)?|chang(?:es|ing) colou?r|itch(?:es|y|ing)?)\b",
    r"\b(?:chay mau|ri mau|bleed(?:s|ing)?)\b[^.!?]{0,30}\b(?:not ruoi|nut ruoi|mole)\b",
    # Any spot that bleeds or ulcerates on its own (not a squeezed pimple).
    r"\b(?:dom|vet|mang)\b[^.!?]{0,30}\b(?:tu chay mau|loet|khong lanh)\b",
]

INTERACTION_CUES = [
    "dung chung", "xai chung", "boi chung", "thoa chung", "thoa chong", "boi chong", "xai cung", "boi cung",
    "chung vs", "chung voi", "ket hop", "xung dot", "mix", "cung luc", "cung buoi",
    "cung 1 toi", "cung mot toi", "cung 1 buoi", "cung mot buoi", "cung mot luot", "ngay sau do",
    "co hop khong", "duoc khong", "xong boi", "together", "combine", "conflict", "layer",
    "same routine", "same time", "use it with", "use with", "alongside", "mix with", "pair with", "safely pair",
]

COMPARE_CUES = [
    "so sanh", "khac nhau", "khac gi", "nen chon", "cai nao tot hon", "nao tot hon",
    "tot hon", "cai nao", "chon cai nao", "hay la", " vs ", "compare", "difference between",
    "better than", "which is better", "chon giua", "manh hon", "em hon",
]

SKIN_QUIZ_CUES = [
    "lam quiz", "skin quiz", "quiz lan da", "mo quiz", "bat dau quiz",
    "lam bai test", "bai test da", "test lan da", "test da", "khao sat da",
    "trac nghiem da", "trac nghiem lan da", "kiem tra loai da", "do loai da",
    "start quiz", "take quiz", "open quiz", "skin test",
]

ROUTINE_EXPLICIT_CUES = [
    "routine", "chu trinh", "bat dau tu dau", "len lich", "toi gian",
    "skin cycling", "ngan sach", "budget", "muon mo tham", "muon tri", "tu van giup",
    "len routine", "xay dung routine", "recommend a routine", "minimal routine",
    "nen dung gi", "dung gi", "dung san pham gi", "recommend", "suggest", "what should i use",
]

# A message shaped like a question ('... là sao?', 'how do I ...') asks for an explanation, even
# when it names a skin type or goal; it should not silently turn into a generated routine.
QUESTION_CUES = [
    "la sao", "the nao", "lam sao", "lam gi", "tai sao", "vi sao", "co nen", "co can", "co phai", "khac gi",
    "may buoc", "may lan", "buoc nao", "nhung buoc nao", "hay da kho", "hay thieu nuoc", "co hai",
    "co giup", "co bi", "co de", "co an toan", "ra sao", "mun gi",
    "how ", "what ", "why ", "is my ", "should i ", "do i ", "can i ", " vs ", "difference",
    " bao nhieu ", " khi nao ", " kieu gi ", " cho nao ", " duoc khong ", " la gi ",
]
# Vietnamese questions are often typed without '?'; they end in one of these words.
QUESTION_ENDINGS = ("khong", "ko", "k", "hong", "sao", "gi", "nao", "chua", "nhi")

EDUCATIONAL_QA_CUES = [
    "tai sao", "vi sao", "phan biet", "khac gi", "khac nhau", "la gi", "tac dung",
    "cach nhan biet", "nhan biet sao", "purging", "breakout", "day mun", "bung mun",
    "von cuc", "pilling", "ghet trang", "bao lau", "bao gio thay", "mat bao lau",
    "co can", "co nen", "hut am nguoc", "co hai khong", "tot hay xau",
    "cetearyl", "cetyl alcohol", "alcohol denat", "mi/mci", "methylisothiazolinone",
    "avobenzone", "octinoxate", "copper peptide", "ghk-cu", "soi ba nhon",
    "nhu hoa", "dam lai", "2 ngon tay", "cay mat", "vet trang", "spf", "ppd", "uva",
    "patch test", "short-contact", "short contact", "retinization",
    "mun vo", "vua vo", "bi vo", "nen lam gi", "xu ly sao", "seo ro", "seo loi",
    "tam giac nguy hiem", "nan mun", "lot mun",
    # A complaint that something will not go away is a question about why ('nặn hoài k hết').
    "nan hoai", "hoai khong het", "hoai k het", "hoai ko het", "mai khong het", "mai k het", "mai ko het",
    "mai khong khoi", "khong bot", "mai khong bot",
    "kem danh rang", "nuoc vo gao", "kem tron", "ruou thuoc", "baking soda",
    "chuom da", "nuoc da", "nha dam", "quang tham", "bong mat", "vung co",
    "day thi", "nam gioi", "oxy hoa", "doi mau", "nong do", "double cleansing",
    "cach dung", "thu tu", "before or after", "truoc hay sau",
    "cau truc da", "stratum corneum", "acid mantle", "microbiome", "he vi sinh",
    "photoaging", "glycation", "duong hoa", "test giay tham dau", "nhan dien loai da",
    "sau laser", "sau peel", "lan kim", "lay nhan mun", "sau thu thuat",
    "han su dung", "het han", "qua han", "expired", "pao", "bao quan", "bien chat", "moc nen", "cakey", "xuong tong",
    "sua bo", "whey", "thuc khuya", "cortisol", "vo goi", "an cay",
    "mun lung", "mun nguc", "viem nang long", "day sung nang long", "da ga", "keratosis",
    "slugging", "vaseline", "may led", "den led", "may rua mat", "dien di", "xit khoang",
    "mat na ngu", "mat na giay", "mat na dat set", "dau duong", "facial oil", "sunstick", "microdart", "ket cau",
    "do hai ben ma", "do ma", "hay bi do", "ung do",
    "di ung aspirin", "salicylate", "vo hang rao", "ton thuong hang rao", "do kich ung",
    "why ", "difference between", "how long", "what is ", "purging vs",
]

CHITCHAT_PATTERNS = [
    r"^\s*(?:xin\s+chao+|chao+(?:\s+buoi\s+(?:sang|chieu|toi))?|h+e+l+o+|h+i+|h+e+y+|a+l+o+(?:\s+a+l+o+)?|yo+|e+h+e+m+|cau\s+oi+|ban\s+oi+|bot\s+oi+|ad\s+oi+|shop\s+oi+|cica\s+oi+|good\s+morning|good\s+afternoon|good\s+evening)(?:\s+(?:ban|cau|ad|bot|shop|cica|em|anh|chi|moi\s+nguoi|nha+|nhe+|oi+|ne+|a|ha|hen))*\b[!?.,~\s]*$",
    r"^\s*(?:(?:ok+e*(?:la)?|oki+|da+|vang+|um+|uhm+|haha+|hehe+|hihi+|kkk+)\s+)?(?:cam\s+on+|thank\s+you|thanks|tks|tk|ok+e*(?:la)?|oki+|da\s+hieu|hieu\s+roi|da+|vang+|um+|uhm+|haha+|hehe+|hihi+|kkk+|tuyet\s+voi|hay\s+qua|gioi\s+qua)\b[^?]{0,30}$",
    r"^\s*(?:tam\s+biet|bye+|goodbye|hen\s+gap\s+lai)\b[^?]{0,20}$",
    r"\b(ban la ai|cau la ai|ban ten(?: la)? gi|cau ten(?: la)? gi|ten (?:ban|cau|em|bot|ai)(?: la)? gi|goi (?:ban|cau) la gi|ban co phai (?:ai|bot)|cau co phai (?:ai|bot)|ban la (?:ai|bot|nguoi|may|cica)|cau la (?:ai|bot|nguoi|may|cica)|ban lam duoc(?: nhung)? gi|cau lam duoc(?: nhung)? gi|ban giup duoc(?: nhung)? gi|cau giup duoc(?: nhung)? gi|co chuc nang gi|huong dan su dung|who are you|what is your name|what's your name|your name|what can you do|are you (?:an )?ai)\b",
    r"\b(ban khoe khong|cau khoe khong|khoe khong|hom nay (?:ban|cau|cica) sao|dang lam gi(?: do| vay| the)?|how are you|how's it going|what are you doing)\b",
    r"^\s*(?:(?:(?:xin\s+)?chao+|hi+|he+l+o+|he+y+)(?:\s+(?:ban|cau|cica|bot|ad|oi))?|cau\s+oi+|ban\s+oi+|cica\s+oi+)[,!\s]*(?:giup (?:minh|to|em)(?:\s+(?:chut|ti))?|minh (?:muon )?hoi(?: chut| ti)?|cho (?:minh|to) hoi(?: chut| ti)?|co the giup (?:minh|to)|help me|can i ask|can you help)\b[^a-z0-9]*(?:duoc khong|nhe|nha|voi)?[!?.,~\s]*$",
]

DOC_TYPE_CUES: dict[str, tuple[str, ...]] = {
    "troubleshooting_playbooks": (
        "purging", "breakout", "day mun", "bung mun", "von cuc", "pilling", "ghet trang",
        "vun", "vo hang rao", "cap cuu", "do rat", "mun vo", "vua vo", "bi vo", "seo ro",
        "seo loi", "tam giac nguy hiem", "di ung my pham", "72h", "han su dung", "het han",
        "qua han", "expired", "expire", "pao",
        "bao quan", "bien chat", "mo nap", "moc nen", "cakey", "xuong tong", "pill", "damaged", "repair",
        "cang rat", "rat do", "bong vay", "cham chich", "chau chich", "rat bong", "kho cang", "cang kho",
    ),
    "diagnosis_rubrics": (
        "loai da", "nhan dien loai da", "test giay tham dau", "test 2 tieng",
        "da dau that", "da thieu nuoc", "nhay cam bam sinh", "nhay cam mac phai",
        "nhan dien mun", "6 dang mun", "an ngon tay", "nam chan sau", "bot hori",
        "oily or dehydrated", "skin type",
        "do hai ben ma", "do ma", "hay bi do", "ung do",
    ),
    "routine_frameworks": (
        "thu tu", "7 tang", "cac buoc", "truoc hay sau", "before or after", "order", "layering",
        "skin cycling", "sandwich", "short-contact", "short contact", "patch test",
        "lam quen", "onboarding", "4 dot", "retinization", "den xanh", "den do",
        "bao lau", "how long", "28 ngay", "mua dong", "mua he", "hanh kho", "du lich",
        "sau laser", "sau peel", "lan kim", "lay nhan mun", "sau thu thuat", "clinic",
        "di peel", "lam peel", "peel o spa", "peel da", "di laser", "ban laser", "lam laser", "spa", "tham my vien",
        "mat na giay", "sheet mask", "sleeping mask", "mat na ngu", "mat na dat set", "clay mask",
        "microdart", "dau duong", "facial oil", "slugging", "vaseline", "petrolatum",
        "primer", "cushion", "sunstick", "xit khoang", "face mist", "may rua mat",
        "den led", "may led", "dien di", "texture matching", "emulsion",
        "tham moi", "moi tham", "cham soc moi", "son duong", "lip care",
    ),
    "lifestyle_and_vn_context": (
        "dieu hoa", "may lanh", "o nha", "indoors", "khau trang", "maskne", "tap gym", "workout",
        "hut am nguoc", "dinh duong", "che do an", "sua bo", "dairy", "sugar", "an duong", "duong huyet", "do ngot", "tra sua",
        "whey", "thuc khuya", "stress", "cortisol", "vo goi", "dien thoai", "mu bao hiem", "an cay",
        "mun lung", "mun nguc", "mun co the", "viem nang long", "folliculitis", "day sung nang long",
        "da ga", "keratosis", "quang tham", "bong mat", "vung mat", "vung co", "duong moi",
        "tham moi", "moi tham", "moi kho", "nut ne moi", "cham soc moi", "son duong", "lip care", "dark lips", "chapped lips",
        "noi tiet", "mun noi tiet",
        "day thi", "nam gioi", "kem danh rang", "kem tron", "ruou thuoc", "baking soda",
        "nuoc vo gao", "nha dam", "chuom da", "nuoc da", "lam tuong",
    ),
    "actives_and_layering": (
        "inci", "con beo", "con kho", "cetearyl", "cetyl", "alcohol denat", "mi/mci",
        "methylisothiazolinone", "avobenzone", "octinoxate", "copper peptide", "ghk-cu",
        "fragrance", "huong lieu", "so sanh", "khac nhau", "nong do", "oxy hoa", "doi mau",
        "liposome", "spicule", "vi kim", "pdrn", "exosome", "nad+", "nmn", "biotech",
        "kojic", "kojic acid", "bakuchiol", "thiamidol", "glutathione", "sulfur", "luu huynh",
        "duong sang", "lam sang", "sang da", "sang lai", "bat tone", "brightening", "brighten",
        "tay da chet", "tay te bao chet", "exfoliate", "exfoliating", "exfoliation", "exfoliant",
    ),
    "science_mechanisms": (
        "cau truc da", "thuong bi", "trung bi", "stratum corneum", "tewl", "acid mantle",
        "microbiome", "he vi sinh", "lao hoa", "photoaging", "glycation", "duong hoa",
        "kem chong nang", "kcn", "spf", "ppd", "uva", "uvb", "2 ngon tay", "dam lai", "boi lai", "reapply",
        "cay mat", "vet trang", "vat ly", "hoa hoc", "mang loc", "double cleansing",
        "nhu hoa", "dau tay trang", "micellar", "sua rua mat", "srm", "sls", "surfactant",
        "soi ba nhon", "sebaceous", "malassezia", "mun nam", "fungal", "pie", "pih",
        "nam nong", "nam mang", "aad 2024", "blackhead", "lot mun",
        "sam da", "sam den", "den sam", "xin mau", "chay nang", "khong deu mau", "tang sac to",
        "hyperpigmentation", "dullness", "tanning",
    ),
}

PRODUCT_AUDIT_EXPLICIT_CUES = [
    "cham diem routine", "check inci", "check kich ung", "kiem tra san pham",
    "bang thanh phan", "review san pham", "review thanh phan", "review chai",
    "soi thanh phan", "check thanh phan", "san pham nao", "mua chai nao", "loai nao tot",
    "goi y sua rua mat", "goi y srm", "goi y kem chong nang", "goi y kcn", "goi y serum",
    "goi y kem duong", "goi y toner", "goi y tay trang", "goi y san pham", "de xuat san pham",
    "tim sua rua mat", "tim srm", "tim kem chong nang", "tim kcn", "tim serum",
    "tim kem duong", "tim toner", "tim tay trang", "tim san pham", "tim chai",
    "tim xit", "tim mieng dan", "kho san pham",
    "goi y son duong", "goi y duong moi", "tim son duong", "tim duong moi", "goi y duong mi",
    "recommend cleanser", "recommend sunscreen", "recommend serum", "recommend moisturizer",
    "recommend lip balm", "find lip balm",
    "find cleanser", "find sunscreen", "find serum", "find moisturizer",
]

PRODUCT_HANDOFF_CUES = [
    *PRODUCT_AUDIT_EXPLICIT_CUES,
    "dupe", "ban dupe",
    "cerave", "paula's choice", "paulas choice", "paula", "la roche", "laroche", "lrp",
    "obagi", "the ordinary", "bioderma", "klairs", "cosrx", "anessa", "skin1004",
    "eucerin", "cocoon", "svr", "martiderm", "zo skin", "garnier", "loreal",
    "l'oreal", "vichy", "avene", "kiehl", "innisfree", "drceutics", "hada labo",
    "cetaphil", "simple", "torriden", "round lab", "murad", "medicube", "some by mi",
    "skin aqua", "biore", "senka", "neutrogena", "skinceuticals", "oh!oh!",
    "rohto", "melano cc", "effaclar", "cicaplast", "anthelios", "toleriane",
    "sensibio", "sebium", "hydrabio", "atoderm", "liquid exfoliant",
    "goodndoc", "megaduo", "derma forte", "klenzit", "azclear", "finacea",
]


# Product-search questions phrased naturally ('Toner cho da nhạy cảm', 'Có kem dưỡng ẩm nào dưới 200k
# không?', 'Recommend a sunscreen for oily skin'): a product category plus something that narrows the
# search (a price, a skin type, 'nào', 'gợi ý', 'mua', 'for ... skin').
PRODUCT_SEEKING_CUES = [
    "nao", "loai nao", "chai nao", "goi y", "de xuat", "tim", "mua", "nen mua", "nen chon", "chon",
    "cho da", "duoi", "tam gia", "gia re", "re", "tot nhat", "best", "recommend", "suggest",
    "find", "buy", "under", "cheap", "affordable", "for oily", "for dry", "for sensitive",
    "for combination", "for acne", "for my skin", "show me", "available", "suited for",
]
# Explicit shopping cues for active-only queries without a category noun ('Các PDRN hợp với mình', 'Gợi ý BHA cho da dầu')
ACTIVE_PRODUCT_SEEKING_CUES = [
    "cac", "nhung", "loai nao", "chai nao", "san pham", "goi y", "de xuat", "tim", "mua",
    "hop voi minh", "hop voi da", "hop da", "phu hop voi", "duoi", "tam gia", "gia re",
    "recommend", "suggest", "find", "buy", "products with", "which",
]
# Words that turn the message back into a knowledge question about the category.
PRODUCT_SEARCH_BLOCKERS = [
    "tai sao", "vi sao", "phan biet", "khac gi", "khac nhau", "su khac biet", "la gi", "tac dung", "cach dung",
    "cach", "thu tu", "bao lau", "co can", "co nen", "co can tranh", "co nen tranh", "co hai", "co hop",
    "truoc hay sau", "nen lam gi", "the nao", "lam sao", "tot hay xau", "chi so", "bao nhieu lop",
    "khi nao", "luc nao", "bao nhieu la du", "may lan", "bao nhieu lan", "thoa lai", "boi lai", "2 ngon tay",
    "dau hieu", "de biet", "doc bang thanh phan", "trong bang thanh phan", "can tranh", "la do",
    "do ph", "ph cao", "khong biet day la", "uu tien hoat chat nao", "nhom hoat chat", "quy trinh cham",
    "slugging", "cetyl alcohol", "cetearyl alcohol",
    "routine", "chu trinh", "skin cycling", "len lich",
    "why", "what is", "how to", "how long", "how much", "difference", "before or after",
]
# Ingredient/attribute filter phrases that narrow a product category into a catalog search
# ('Kem chống nắng không cồn khô', 'Sữa rửa mặt không hương liệu', 'Kem dưỡng dạng gel').
PRODUCT_FILTER_CUES = [
    "khong con", "khong huong lieu", "khong mui", "khong tinh dau",
    "khong sls", "khong sulfate", "khong paraben", "khong bit tac",
    "khong nang tong", "khong gay mun", "khong dau",
    "alcohol-free", "alcohol free", "fragrance-free", "fragrance free",
    "unscented", "sulfate-free", "sulfate free", "oil-free", "oil free",
    "non-comedogenic", "non comedogenic",
    "diu nhe", "lanh tinh", "em diu", "kiem dau", "cap am",
    "dang gel", "dang sua", "dang kem", "dang bot", "dang lotion",
]
# Colloquial post-application symptom complaints ('sao bôi kem dưỡng xong vẫn thấy da khô căng')
# ask why a product caused a reaction, never to shop for products.
_LEADING_WHY_RE = re.compile(r"^\s*sao\b")
_POST_APPLY_SYMPTOM_RE = re.compile(
    r"\b(?:boi|thoa|dung|xai|rua)\b.{0,30}\b(?:xong\s+(?:van\s+)?(?:thay|bi)|van\s+thay|lai\s+bi|bi\s+(?:rat|kho|cang|do|mun|ngua|cay|xot|bong|kich\s+ung|di\s+ung|vet\s+trang|von\s+cuc|cham\s+chich))\b"
)
# Two kinds of a product set against each other ('kcn vật lý vs hóa học cái nào tốt hơn') ask how
# they differ, not for products.
_KIND = r"(?:vat ly|hoa hoc|lai|vo co|huu co|physical|chemical|mineral|hybrid|dang gel|dang kem|dang dau|dang nuoc|nuoc micellar|micellar|dau tay trang|nuoc tay trang|gel|cream|lotion)"
_KIND_COMPARE_RE = re.compile(rf"\b{_KIND}\b\s+(?:vs|voi|hay|hoac|or|versus|va|and)\s+{_KIND}\b")
_NAO_NOT_WHICH = re.compile(
    r"\b(?:khi|luc|the|nao cung|bao gio|thanh phan|hoat chat|chat|nguyen nhan|ly do|cho|buoc|phan|giai doan|muc do|vung)\s+nao\b"
)


_COMMON_NON_BRAND_WORDS = frozenset(
    {
        "simple", "fresh", "good", "pure", "skin", "care", "plus", "true", "bare", "dear",
        "love", "home", "zero", "rich", "mild", "soft", "glow", "calm", "base", "drop",
        "real", "make", "some", "acne", "acnes", "vita", "medi", "herb", "rice", "milk",
        "tree", "leaf", "aqua", "cell", "gold", "pink", "blue", "dark", "tone", "best",
        "fine", "well", "free", "life", "more", "less", "only", "many", "most", "very",
        "natural", "nature", "organic", "beauty", "clinic", "secret", "origin", "white",
        "first", "second", "third", "daily", "clean", "clear", "round", "tower", "water",
        "light", "night", "happy", "hello", "thank", "after", "every", "never", "under",
        "three", "black", "green", "brown", "sweet", "house", "lab", "face", "body",
    }
)


@functools.lru_cache(maxsize=1)
def _catalog_brand_cues() -> list[str]:
    """Dynamically index all distinct brands from the live seed catalog for intent routing."""
    try:
        from ..repository import load_seed

        brands = {p.brand for p in load_seed() if p.brand}
    except Exception:
        return []
    cues: set[str] = set()
    for b in brands:
        fb = fold_vietnamese(b).strip()
        if not fb:
            continue
        plain = " ".join(re.sub(r"[^a-z0-9\s]", " ", fb).split())
        if len(fb) >= 4 and fb not in _COMMON_NON_BRAND_WORDS:
            cues.add(fb)
        if len(plain) >= 4 and plain not in _COMMON_NON_BRAND_WORDS:
            cues.add(plain)
        parts = plain.split()
        if len(parts) >= 2 and len(parts[0]) >= 5 and parts[0] not in _COMMON_NON_BRAND_WORDS:
            cues.add(parts[0])
    return sorted(cues, key=len, reverse=True)


def _category_cues() -> list[str]:
    from .products_tool import CATEGORY_CUES  # products_tool imports this module

    return [c for _, cues in CATEGORY_CUES for c in cues] + ["mat na", "mask"]


def _has_active_or_inci_cue(text: str) -> bool:
    if detect_actives(text):
        return True
    from .products_tool import EXTRA_ACTIVE_CLASS_CUES, EXTRA_INCI_ACTIVES

    folded = fold_vietnamese(text)
    if any(has_cue(list(cues), folded) for _, cues in EXTRA_ACTIVE_CLASS_CUES):
        return True
    return any(has_cue(list(cues), folded) for _, cues, _ in EXTRA_INCI_ACTIVES)


_EXPLICIT_SHOP_INTENT_RE = re.compile(
    r"\b(?:goi y|tim|mua|de xuat|chon giup|chon cho|recommend|suggest|find|show me|available|looking for|"
    r"loai nao|chai nao|san pham nao|sp nao|em nao|cai nao|duoi\s+\d|under\s+\d|tam gia|gia re|ngan sach)\b"
)
_CONCEPTUAL_YESNO_RE = re.compile(
    r"\b(?:co\s+(?:bi|de|an toan|hai|giup|lam|nen|can|gay|hop)|how\s+should|how\s+do|ra sao|dac diem|nguyen tac)\b"
)


def is_product_search(text: str, signals: dict[str, Any]) -> bool:
    """A request for products of a category ('Kem chống nắng cho da dầu dưới 200k') or an active
    ('Các PDRN hợp với mình'), not a conceptual question about it."""
    if asks_about_ingestion(text):
        return False
    folded = fold_vietnamese(text)
    if (
        has_cue(PRODUCT_SEARCH_BLOCKERS, folded)
        or _KIND_COMPARE_RE.search(folded)
        or _LEADING_WHY_RE.search(folded)
        or _POST_APPLY_SYMPTOM_RE.search(folded)
    ):
        return False
    # Principled guard: conceptual / yes-no skincare questions ('bôi serum HA lên da khô có bị hút ẩm ngược k',
    # 'phenoxyethanol trong kem dưỡng có an toàn cho da thường không', 'how should I care after chemical peel')
    # must NOT be hijacked into product_handoff unless the user explicitly asks to search/buy products.
    if _CONCEPTUAL_YESNO_RE.search(folded) and not _EXPLICIT_SHOP_INTENT_RE.search(folded):
        return False
    if has_cue(_category_cues(), folded):
        if "budget_vnd" in signals or "skin_type" in signals or "sensitivity" in signals:
            return True
        if has_cue(PRODUCT_SEEKING_CUES, _NAO_NOT_WHICH.sub(" ", folded)):
            return True
        # Short category + attribute/free-from filter phrase ('Kem chống nắng không cồn khô')
        if (
            has_cue(PRODUCT_FILTER_CUES, folded)
            and not is_question(text)
            and not has_cue(COMPARE_CUES, folded)
            and not has_cue(INTERACTION_CUES, folded)
        ):
            return True
        # Asking about a product category of a specific brand ('Cậu biết sửa rửa mặt bibola hong', 'Sửa rửa mặt của bibala á cậu')
        # Exclude 'hàng xóm' / 'hàng ngày' so 'hang' only matches 'hãng' (brand).
        if (
            not has_cue(EDUCATIONAL_QA_CUES, folded)
            and re.search(r"\b(?:biet|co biet|cua|brand)\b|\bhang\b(?!\s+(?:xom|ngay|tuan|thang|nam)\b)", folded)
        ):
            return True
        return False

    # Active-only product request without category noun ('Các PDRN hợp với mình', 'Gợi ý Retinol cho người mới')
    if (
        not has_cue(INTERACTION_CUES, folded)
        and not has_cue(COMPARE_CUES, folded)
        and not has_cue(EDUCATIONAL_QA_CUES, folded)
        and len(detect_actives(text)) <= 1
        and _has_active_or_inci_cue(text)
        and has_cue(ACTIVE_PRODUCT_SEEKING_CUES, _NAO_NOT_WHICH.sub(" ", folded))
    ):
        return True
    # General profile-based product request without naming a category ('Tìm 1 sản phẩm hợp với da tớ nhất', 'Gợi ý 1 sản phẩm cho da mình')
    if (
        not has_cue(["routine", "chu trinh", "len lich", "skin cycling"], folded)
        and re.search(r"\b(?:tim|goi y|de xuat|chon giup|chon cho|mua|recommend|suggest|find)\b", folded)
        and re.search(r"\b(?:san pham|sp|chai|product)\b", folded)
        and re.search(r"\b(?:hop|cho da|da to|da minh|da cua|my skin|for my skin|tot nhat|best)\b", folded)
    ):
        return True
    return False


# Aliases made only of digits ('377' for SymWhite 377) are skipped when they are part of an amount
# ('ngân sách 377.000đ', '377k').
_NUMBER_IN_AMOUNT = r"(?!\s*(?:[.,]\d|k\b|d\b|vnd\b|dong\b|nghin\b|ngan\b|trieu\b|tr\b))"


def has_cue(cues: list[str], folded: str) -> bool:
    """Whether a cue appears as whole words: 'co can' must not match inside 'có căng bóng'."""
    return any(
        re.search(r"(?<![a-z0-9])" + re.escape(c.strip()) + r"(?![a-z0-9])", folded) for c in cues
    )


# Aliases that are also everyday Vietnamese words ('Hà Nội' folds to 'ha noi', 'pha' means 'to mix'):
# they only count when typed as the upper-case abbreviation.
UPPERCASE_ONLY_ALIASES = {"ha": "HA", "pha": "PHA"}


def detect_actives(text: str) -> list[int]:
    """Detect canonical active IDs mentioned in free text (accent-insensitive)."""
    folded = fold_vietnamese(text)
    found: list[int] = []
    for alias, aid in sorted(ACTIVE_ALIASES, key=lambda x: -len(x[0])):
        if aid in found:
            continue
        if alias in UPPERCASE_ONLY_ALIASES:
            abbr = UPPERCASE_ONLY_ALIASES[alias]
            if re.search(r"(?<![A-Za-z0-9])" + abbr + r"(?![A-Za-z0-9])", text):
                found.append(aid)
            continue
        pattern = r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])"
        if alias.isdigit():
            pattern += _NUMBER_IN_AMOUNT
        if re.search(pattern, folded):
            if alias == "kem" and not re.search(r"\b(kem pca|kem oxit|kem zinc|kẽm)\b", text.lower()):
                continue
            found.append(aid)
    return found


def detect_owned_and_negated_actives(text: str) -> tuple[list[int], list[int]]:
    """Separate actives the user already owns vs actives the user says they cannot/avoid using."""
    folded = fold_vietnamese(text)
    negated: list[int] = []
    for aid in detect_actives(text):
        # Check if any negation cue appears closely before an alias of `aid`
        for alias, m_id in ACTIVE_ALIASES:
            if m_id != aid:
                continue
            if re.search(
                r"\b(?:khong dung|khong hop|di ung|kich ung|bi rat|tranh|ngung|bo qua|ne|allergic to|allergy to|cannot use|can't use|avoid)\b[^,.!;]{0,20}\b"
                + re.escape(alias)
                + r"\b",
                folded,
            ):
                if aid not in negated:
                    negated.append(aid)
                break

    owned: list[int] = []
    # Only extract owned actives if ownership clause is present
    for seg in re.split(r"[,.;!\n]+", text):
        seg_f = fold_vietnamese(seg)
        if re.search(r"\b(dang dung|co san|san co|o nha co|hien co|using|already have)\b", seg_f):
            for aid in detect_actives(seg):
                if aid not in negated and aid not in owned:
                    owned.append(aid)
    return owned, negated


# A negation right before the term ('không mang thai', 'không phải mụn bọc hay mụn nang', 'not pregnant').
# Anything uncertain ('không biết có phải mụn nang không') still stops: when unsure, see a doctor.
_NEGATION_BEFORE = re.compile(
    r"(?<![a-z0-9])(?:khong phai la|khong phai|khong con|khong he|khong|chua tung|chua|not|neither|nor|no longer|never)"
    r"\s+(?:(?:he|benh|dang|bi|co|la|phai|con|minh|toi|em|da|bao gio|been|be|currently|mun\s+boc|mun\s+an|cham|vay\s+nen|hay|hoac|va|ma\s+chi)\s+){0,6}$"
)
_PAST_RESOLVED_BEFORE = re.compile(
    r"(?<![a-z0-9])(?:tung bi|truoc day|hoi xua|hoi nam ngoai|nam ngoai|truoc kia|da tung|da ngung(?:\s+uong|\s+dung)?|ngung\s+uong|dung\s+uong)\s+(?:co\s+|bi\s+)?(?:[a-z0-9]+\s+){0,3}$"
)
_RESOLVED_AFTER = re.compile(
    r"^\s*(?:[a-z0-9]+\s+){0,4}(?:nhung\s+(?:gio\s+)?(?:da\s+)?(?:het|khoi)|da\s+(?:het|khoi)|het\s+roi|khoi\s+roi|khoi\s+han|(?:gio\s+)?(?:da\s+)?(?:sinh(?:\s+xong|\s+roi)?|cai\s+sua|ngung\s+cho\s+con\s+bu|het\s+cho\s+con\s+bu))\b"
)
_THIRD_PERSON_BEFORE = re.compile(
    r"(?<![a-z0-9])(?:(?:em|chi|anh|ban|vo|chong|me)(?:\s+(?:gai|trai|dau|re|than|hang\s+xom|dong\s+nghiep))?(?:\s+nha)?(?:\s+minh|\s+toi)?|co\s+ay|chi\s+ay|ban\s+ay|hang\s+xom(?:\s+nha\s+minh)?)(?:\s+(?:dang|moi|cung|bi))*\s+$"
)
_SELF_CONTRAST_CLAUSE = re.compile(
    r"\b(?:con\s+(?:ban\s+than\s+)?(?:minh|toi|em)|ban\s+than\s+(?:minh|toi|em)|minh\s+(?:chi|thi)|toi\s+(?:chi|thi))\b"
)


def _mentions(
    patterns: list[str],
    folded: str,
    *,
    allow_past_resolved: bool = False,
    skip_third_person: bool = False,
) -> bool:
    """True when a pattern occurs at least once without a negation (or resolved-past) guard."""
    for p in patterns:
        for m in re.finditer(p, folded):
            clause = re.split(r"[,.;!?\n]", folded[: m.start()])[-1]
            if _NEGATION_BEFORE.search(clause):
                continue
            if skip_third_person and _THIRD_PERSON_BEFORE.search(clause):
                continue
            if allow_past_resolved:
                after = re.split(r"[.!?\n]", folded[m.end() :])[0]
                if _PAST_RESOLVED_BEFORE.search(clause) or _RESOLVED_AFTER.search(after):
                    continue
            return True
    return False


def detect_medical_stop(text: str) -> tuple[str | None, str | None]:
    folded = fold_vietnamese(text)
    # Both guards: "không mang thai" phrases are removed first, then any other negation in the clause.
    without_negated = re.sub(NEGATED_PREGNANCY, " ", folded)
    has_self_denial = re.search(NEGATED_PREGNANCY, folded) is not None
    has_self_contrast = _SELF_CONTRAST_CLAUSE.search(folded) is not None
    if _mentions(
        PREGNANCY_PATTERNS,
        without_negated,
        allow_past_resolved=True,
        skip_third_person=has_self_denial or has_self_contrast,
    ):
        return (
            "HARD_STOP_MEDICAL",
            "Bạn đang mang thai hoặc cho con bú — để đảm bảo an toàn tuyệt đối cho mẹ và bé, hệ thống không tự kê routine đặc trị. Bạn nên tham khảo trực tiếp bác sĩ sản khoa hoặc bác sĩ da liễu nhé.",
        )
    if _mentions(SEVERE_ACNE_PATTERNS, folded, allow_past_resolved=True, skip_third_person=has_self_contrast):
        return (
            "HARD_STOP_SEVERE_ACNE",
            "Tình trạng mụn nang / mụn bọc sưng to (mức 3) có nguy cơ để lại sẹo lõm và thường cần phác đồ thuốc kê đơn. Bạn nên thăm khám trực tiếp bác sĩ da liễu thay vì tự xử lý bằng mỹ phẩm tại nhà nhé.",
        )
    if _mentions(LESION_PATTERNS, folded, skip_third_person=has_self_contrast):
        return (
            "HARD_STOP_LESION",
            "Nốt ruồi hay đốm da **to ra, chảy máu, đổi màu, ngứa hoặc viền nham nhở** là dấu hiệu cần được bác sĩ da liễu khám sớm (có thể cần soi da hoặc sinh thiết). Mỹ phẩm không xử lý được tình trạng này, bạn đặt lịch khám càng sớm càng tốt nhé.",
        )
    accented_disease = False
    for pat in (*_ECZEMA_ACCENTED, *_BURN_ACCENTED):
        for m in re.finditer(pat, text.lower()):
            clause = re.split(r"[,.;!?\n]", fold_vietnamese(text.lower()[: m.start()]))[-1]
            if not _NEGATION_BEFORE.search(clause.rstrip() + " "):
                accented_disease = True
    if accented_disease or _mentions(DISEASE_PATTERNS, folded, allow_past_resolved=True, skip_third_person=has_self_contrast):
        return (
            "HARD_STOP_DISEASE",
            "Các tình trạng bệnh lý da liễu nền, bỏng/vết thương hở hoặc dấu hiệu kích ứng cấp (viêm da cơ địa, Rosacea, vảy nến, sưng phù, nghi nhiễm corticoid, đang uống Isotretinoin) nằm ngoài phạm vi mỹ phẩm skincare thông thường. Bạn nên khám bác sĩ da liễu để được xử lý an toàn nhé.",
        )
    return None, None


def lookup_interactions(
    active_ids: list[int], kb: KnowledgeBase | None = None, *, lang: str = "vi"
) -> list[dict[str, Any]]:
    kb = kb or load_kb()
    results = []
    for i in range(len(active_ids)):
        for j in range(i + 1, len(active_ids)):
            a, b = min(active_ids[i], active_ids[j]), max(active_ids[i], active_ids[j])
            rel = kb.mat55[(a, b)]
            detail = kb.pair_details.get((a, b))
            if detail:
                lvl, mech, guide = detail
            else:
                lvl = "OK - DÙNG CHUNG AN TOÀN" if lang == "vi" else "OK - SAFE TO COMBINE"
                mech = (
                    "Hai hoạt chất này không xung đột hóa học hay pH khi dùng trong cùng chu trình."
                    if lang == "vi"
                    else "These two actives do not conflict chemically or by pH when layered in the same session."
                )
                guide = (
                    "Có thể dùng chung buổi theo đúng thứ tự lỏng → đặc (nhớ theo dõi phản ứng nếu da nhạy cảm)."
                    if lang == "vi"
                    else "Safe to use in the same routine from thinnest to thickest (monitor tolerance if sensitive)."
                )
            results.append(
                {
                    "active_a": kb.names[a],
                    "active_b": kb.names[b],
                    "relation": rel,
                    "level": lvl,
                    "mechanism": mech,
                    "guide": guide,
                }
            )
    return results


_RING_WORDS = {"1_Diu": "Dịu", "2_Chuan": "Tiêu chuẩn", "3_Manh": "Mạnh"}
_FA_SAFE_WORDS = {
    "YES": "An toàn với da mụn nấm",
    "CHECK_BASE": "Nếu bị mụn nấm, cần xem nền sản phẩm (dầu, este)",
    "NO": "Không hợp với da mụn nấm",
}
_RX_NOTE = (
    "THUỐC KÊ ĐƠN: chỉ dùng khi có bác sĩ da liễu chỉ định và theo dõi. "
    "Trợ lý chỉ giải thích và kiểm tra tương tác, không tự đưa vào routine."
)
# Clinical notes written for the solver team mention internal ids (#46, LT18, 'Bảng 3B'); these are
# the same notes in words a user understands.
_PUBLIC_NOTES: dict[int, str] = {
    1: "Ưu tiên dạng bọc Liposome; da khô nên kẹp ẩm với Ceramide; chỉ dùng buổi tối.",
    4: _RX_NOTE,
    5: _RX_NOTE,
    6: _RX_NOTE,
    17: "Ức chế Tyrosinase êm dịu; chỉ chọn 1 trong Alpha-Arbutin, SymWhite 377, Thiamidol để tránh trùng cơ chế.",
    19: "Ức chế Tyrosinase rất mạnh; tách buổi với acid mạnh và BPO; chỉ chọn 1 trong Alpha-Arbutin, SymWhite 377, Thiamidol.",
    37: "Zinc PCA kiềm dầu, kháng viêm êm cho da dầu mụn (bổ trợ); Zinc Oxide dịu, dùng được khi đang phục hồi hàng rào da.",
    46: "Không phải hoạt chất độc lập: là công nghệ bọc giúp giảm rát và tăng thấm cho Retinol, Retinal, Azelaic Acid, Vitamin C, NAD+/NMN, PDRN.",
    52: "Bước sống còn (khoảng 70% hiệu quả) khi trị thâm, nám và chống lão hóa; chọn kết cấu theo loại da.",
    53: "Dùng riêng cho vùng mắt để giảm bọng mắt; không thay các bước chăm da mặt.",
    54: "Dùng riêng cho vùng mắt để giảm quầng thâm xanh tím; không thay các bước chăm da mặt.",
    55: "Tránh khi bị mụn nấm hoặc da dầu thừa; chỉ hợp làm dầu dưỡng khóa ẩm buổi tối cho da hỗn hợp thiên khô và da khô (dầu tẩy trang là bước riêng).",
}


def public_active_name(name: str) -> str:
    """'#14 Niacinamide B3' -> 'Niacinamide B3'."""
    return re.sub(r"^#\d+\s+", "", name)


def public_ring(ring: str) -> str:
    """Strength/concentration text without the solver's ring codes ('1_Diu (2-5%)' -> 'Dịu (2-5%)')."""
    if ring.upper().startswith("RX"):
        return "Thuốc kê đơn (chỉ dùng theo chỉ định của bác sĩ)"
    if ring.lower().startswith("modifier"):
        return "Công nghệ dẫn truyền, không phải hoạt chất độc lập"
    out = re.sub(r"\b(1_Diu|2_Chuan|3_Manh)\b", lambda m: _RING_WORDS[m.group(1)], ring)
    out = out.replace("bọc #46", "bọc Liposome")
    out = re.sub(r"\s*LT\d+", "", out)
    return out.replace(" | ", " • ")


def public_fa_safe(code: str) -> str:
    return _FA_SAFE_WORDS.get(code, code)


def public_note(aid: int, note: str) -> str:
    if aid in _PUBLIC_NOTES:
        return _PUBLIC_NOTES[aid]
    return re.sub(r"#\d+\s+(?=[^\W\d_])", "", note)


def lookup_active_info(active_ids: list[int], kb: KnowledgeBase | None = None) -> list[dict[str, Any]]:
    kb = kb or load_kb()
    skin_labels = ["Da dầu", "Hỗn hợp dầu", "Hỗn hợp khô", "Da khô"]
    out = []
    for aid in active_ids[:4]:
        m = kb.meta[aid]
        top_goals = [public_active_name(kb.prob_names[p]) for p in range(15) if kb.mat15[(aid, p)] == 3][:4]
        banned_goals = [public_active_name(kb.prob_names[p]) for p in range(15) if kb.mat15[(aid, p)] == -1][:4]
        best_skins = [skin_labels[i] for i in range(4) if m["skin4"][i] >= 3]
        if not best_skins:
            best_skins = [skin_labels[i] for i in range(4) if m["skin4"][i] >= 2]
        out.append(
            {
                "id": aid,
                "name": public_active_name(m["name"]),
                "group": m["group"],
                "scope": m["scope"],
                "ring": public_ring(m["ring_str"]),
                "pm_only": m["pm_only"],
                "fa_safe": public_fa_safe(m["fa_safe"]),
                "best_skins": best_skins,
                "top_goals": top_goals,
                "banned_goals": banned_goals,
                "note": public_note(aid, m["note"]),
            }
        )
    return out


def lookup_top_active_relations(aid: int, kb: KnowledgeBase | None = None) -> dict[str, list[str]]:
    """Return top key synergies (++ HỢP) and conflicts (X TRÁNH / ! TÁCH) for a single OTC active."""
    kb = kb or load_kb()
    synergies: list[str] = []
    avoids: list[str] = []
    splits: list[str] = []
    for other in range(1, 56):
        if other == aid or kb.meta[other]["scope"] == "RX_BLOCKED":
            continue
        rel = kb.mat55[(aid, other)]
        if rel == "++ HỢP" and len(synergies) < 4:
            synergies.append(public_active_name(kb.names[other]))
        elif rel == "X TRÁNH" and len(avoids) < 4:
            avoids.append(public_active_name(kb.names[other]))
        elif rel == "! TÁCH" and len(splits) < 3:
            splits.append(public_active_name(kb.names[other]))
    return {"synergies": synergies, "avoids": avoids, "splits": splits}


def extract_profile_signals(text: str) -> dict[str, Any]:
    """Deterministic Vietnamese/English signal extractor with bug fixes applied."""
    folded = fold_vietnamese(text)
    signals: dict[str, Any] = {}

    # Skin type (check combo_dry BEFORE combo_oily; strip 'da đầu' scalp so it never folds into 'da dầu' oily!)
    folded_face = fold_vietnamese(re.sub(r"\bda\s+đầu\b", " ", text.lower()))
    if re.search(r"\b(hon hop thien kho|hon hop kho|combination dry|combo dry|chu t dau.{0,25}(?:ma|hai ben)\b[^,.]{0,15}kho|(?:ma|hai ben)\b[^,.]{0,15}kho)\b", folded_face):
        signals["skin_type"] = "combo_dry"
    elif re.search(r"\b(hon hop thien dau|hon hop dau|hon hop|combination|chu t dau)\b", folded_face):
        signals["skin_type"] = "combo_oily"
    elif re.search(r"\b(da dau|nhon|oily)\b", folded_face):
        signals["skin_type"] = "oily"
    elif re.search(r"\b(da kho|dry skin|rat kho|bong vay)\b", folded_face):
        signals["skin_type"] = "dry"

    # Weather
    if re.search(r"\b(dieu hoa|may lanh|van phong|office|ac)\b", folded):
        signals["weather"] = "ac_office"
    elif re.search(r"\b(lanh|hanh kho|mua dong|cold|winter)\b", folded):
        signals["weather"] = "cold_dry"
    elif re.search(r"\b(nong am|nang nong|humid|ngoai troi)\b", folded):
        signals["weather"] = "hot_humid"

    # Sensitivity
    if re.search(r"\b(sieu nhay cam|nhay cam cao|rat nhay cam|de kich ung|high sensitivity|very sensitive)\b", folded):
        signals["sensitivity"] = "high"
    elif re.search(r"\b(nhay cam|sensitive)\b", folded):
        signals["sensitivity"] = "med"
    elif re.search(r"\b(da khoe|it kich ung|low sensitivity)\b", folded):
        signals["sensitivity"] = "low"

    # Experience
    if re.search(r"\b(nguoi moi|moi bat dau|chua dung|beginner|lan dau)\b", folded):
        signals["experience"] = "new"
    elif re.search(r"\b(lau nam|quen treatment|advanced|dung lau)\b", folded):
        signals["experience"] = "pro"
    elif re.search(r"\b(co nen|da dung qua|intermediate|trung binh)\b", folded):
        signals["experience"] = "mid"

    # Level
    if re.search(r"\b(toi gian|co ban|it buoc|minimal|basic|level 1|3 buoc)\b", folded):
        signals["level"] = 1
    elif re.search(r"\b(chuyen sau|day du|skin cycling|level 3|nang cao)\b", folded):
        signals["level"] = 3

    # Budget
    m_tr = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:trieu|tr)\b", folded)
    m_k = re.search(r"(\d+)\s*(?:k|nghin|ngan)\b", folded)
    # '1.500.000' on its own, or '500.000' followed by a currency word.
    m_vnd = re.search(r"(\d{1,3}(?:[.,]\d{3}){2,})|(\d{1,3}[.,]\d{3})\s*(?:d|vnd|dong)\b", folded)
    if m_tr:
        signals["budget_vnd"] = int(float(m_tr.group(1).replace(",", ".")) * 1_000_000)
    elif m_vnd:
        signals["budget_vnd"] = int((m_vnd.group(1) or m_vnd.group(2)).replace(".", "").replace(",", ""))
    elif m_k and int(m_k.group(1)) >= 100:
        signals["budget_vnd"] = int(m_k.group(1)) * 1_000

    # Barrier & Fungal flags
    if re.search(
        r"\b(vo hang rao|ton thuong hang rao|do rat|rat do|bong rat|da rat|da mong do|cham chich|bong troc dau|bong troc sau peel|bong troc sau laser|barrier)\b",
        folded,
    ):
        signals["has_barrier_damage"] = True
    if re.search(r"\b(mun nam|malassezia|li ti ngua|ngua khi do mo hoi|fungal)\b", folded):
        signals["has_fungal_acne"] = True

    # Goals (0..14): match pigment/specific phrases cleanly BEFORE generic 'mun'
    # Strip compound mark phrases when checking standalone 'mun' so 'thâm mụn' -> PIH (#8), NOT Acne (#3)!
    folded_no_mark_acne = re.sub(r"\b(mo tham mun|tham mun|tham do sau mun|tham den sau mun|sau mun)\b", " ", folded)
    goals: list[int] = []
    goal_patterns = [
        (0, r"\b(vo hang rao|phuc hoi hang rao|ton thuong hang rao|redness.*barrier|barrier)\b", folded),
        (5, r"\b(mun nam|malassezia|fungal acne|li ti ngua)\b", folded),
        (4, r"\b(mun viem|mun do|mun mu|mun sung|inflammatory acne)\b", folded),
        (7, r"\b(tham do|pie|do sau mun)\b", folded),
        (8, r"\b(tham den|tham nau|tham mun|mo tham|pih|dark spots|acne marks)\b", folded),
        (10, r"\b(nam mang|nam nong|bi nam|tri nam|tan nhang|melasma)\b", folded),
        (9, r"\b(xin mau|sam moi|xin vang|dull)\b", folded),
        (3, r"\b(mun an|dau den|soi ba nhon|mun cam|mun o tran|noi mun|bi mun|mun|breakout|acne|clogged)\b", folded_no_mark_acne),
        (6, r"\b(dau thua|kiem dau|bong dau|oiliness)\b", folded),
        (1, r"\b(kho bong|bong vay|da rat kho|dryness)\b", folded),
        (2, r"\b(thieu nuoc|dehydrat)\b", folded),
        (11, r"\b(duong sang|bat tone|trang sang|brighten)\b", folded),
        (12, r"\b(lo chan long|thu nho lcl|lcl|pores)\b", folded),
        (13, r"\b(cang bong|glass skin)\b", folded),
        (14, r"\b(lao hoa|chong lao hoa|san chac|nep nhan|aging|wrinkle)\b", folded),
    ]
    for g_idx, pat, target_str in goal_patterns:
        if re.search(pat, target_str) and g_idx not in goals:
            goals.append(g_idx)
    if goals:
        signals["goals"] = goals

    allergies: list[str] = []
    if re.search(r"\b(di ung aspirin|di ung salicyl|di ung bha)\b", folded):
        allergies.append("salicylate")
    if re.search(r"\b(di ung oc sen|di ung mat bui|di ung hai san)\b", folded):
        allergies.append("snail")
    if re.search(r"\b(di ung ca hoi)\b", folded):
        allergies.append("salmon")
    if re.search(r"\b(di ung huong lieu|di ung tinh dau)\b", folded):
        allergies.append("essential_oil")
    if allergies:
        signals["allergies"] = allergies

    if re.search(r"\b(quang tham|bong mat|nhan mat|vung mat|eye)\b", folded):
        signals["has_eye_concern"] = True
    if re.search(r"\b(moi kho|duong moi|lip)\b", folded):
        signals["has_dry_lips"] = True

    return signals


# Questions about eating, drinking or supplements. The documents cover skincare put on the skin;
# only passages about diet may answer these, and an active's profile card never does
# ('uống collagen' is not the collagen serum in the 55-active table).
_INGESTION_CUES = re.compile(
    r"(?<![a-z0-9])(?:uong|an uong|an (?:nhieu|it|do|ngot|cay|chay|kieng)|thuc pham|vien uong|thuc uong"
    r"|che do an|ca phe|coffee|drink\w*|eat|eats|eating|diet\w*|supplement\w*)(?![a-z0-9])"
)
_DIET_PASSAGE_TERMS = re.compile(
    r"(?<![a-z0-9])(?:che do an|an uong|thuc pham|duong huyet|high-gi|sua bo|whey|nuoc ngot|tra sua"
    r"|cow'?s milk|dairy|glycemic|dietary|sugars?)(?![a-z0-9])"
)


def asks_about_ingestion(text: str) -> bool:
    # Past/current oral medication ('ngưng uống isotretinoin') is not a diet/supplement question.
    cleaned = re.sub(r"\b(?:da\s+)?(?:ngung|dung)?\s*uong\s+(?:thuoc\s+)?isotretinoin\b", " ", fold_vietnamese(text))
    return _INGESTION_CUES.search(cleaned) is not None


def is_diet_passage(content: str) -> bool:
    return _DIET_PASSAGE_TERMS.search(fold_vietnamese(content)) is not None


_MASCOT_CICA_ADDRESS = re.compile(
    r"\b(?:(?:xin\s+chao+|chao+|he+l+o+|hi+|he+y+|tam\s+biet|bye+|cam\s+on+|thanks)\s+cica|cica\s+oi+|(?:cau|ban|em|bot)\s+(?:la|ten(?:\s+la)?)\s+cica)\b"
)


def is_chitchat(text: str, mentioned_actives: list[int], signals: dict[str, Any]) -> bool:
    """Detect greetings, thanks, farewells, and assistant capability intros (routed to Direct LLM, no RAG)."""
    folded = fold_vietnamese(text).strip()
    # Pure emoticon / emoji reactions (':))))', ':D', '^^', '<3', '😂', '👍') -> friendly chitchat, never refusal
    if re.match(
        r"^\s*(?:[:;=8xX][-^']?[)D(pP3/\\|]+|\^[_.\-]?\^|<3+|[\U0001F300-\U0001FAFF\u2600-\u27BF]+)\s*$",
        (text or "").strip(),
    ):
        return True
    eff_actives = mentioned_actives
    if mentioned_actives == [34] and _MASCOT_CICA_ADDRESS.search(folded):
        eff_actives = detect_actives(_MASCOT_CICA_ADDRESS.sub(" ", folded))
    if eff_actives or signals:
        return False
    if has_cue(ROUTINE_EXPLICIT_CUES, folded) or has_cue(PRODUCT_HANDOFF_CUES, folded):
        return False
    # Generic question words ('la gi') also appear in bot small-talk like 'Cậu tên là gì?'.
    topic_edu_cues = [c for c in EDUCATIONAL_QA_CUES if c != "la gi"]
    if has_cue(topic_edu_cues, folded):
        return False
    return any(re.search(pat, folded) for pat in CHITCHAT_PATTERNS)


def infer_doc_types(text: str, intent: str, mentioned_actives: list[int]) -> set[str] | None:
    """Infer target KB `doc_type` metadata filter(s) for high-precision Hybrid RAG retrieval."""
    folded = fold_vietnamese(text)
    # Post-procedure clinic recovery (microneedling, laser, chemical peel) has a dedicated playbook in KB-RTN-03
    # even when the user asks about cleansers or sunscreen during recovery days.
    if has_cue(["lan kim", "sau laser", "sau peel", "sau thu thuat", "di laser", "di peel", "microneedling", "chemical peel"], folded):
        return {"routine_frameworks"}
    scores: dict[str, int] = {}
    for dtype, cues in DOC_TYPE_CUES.items():
        hit = sum(1 for c in cues if has_cue([c], folded))
        if hit > 0:
            scores[dtype] = hit

    if intent in ("compare_qa", "active_qa") and not scores:
        return {"actives_and_layering", "science_mechanisms"}
    if not scores:
        return {"actives_and_layering", "science_mechanisms"} if mentioned_actives else None

    ranked = sorted(scores.items(), key=lambda kv: -kv[1])
    top_score = ranked[0][1]
    selected = {dtype for dtype, sc in ranked[:2] if sc >= max(1, top_score - 1)}
    if mentioned_actives and len(selected) == 1 and "actives_and_layering" not in selected:
        selected.add("actives_and_layering")
    return selected


_TRAILING_VOCATIVES = frozenset(
    {"cau", "ban", "cica", "bot", "ad", "shop", "em", "anh", "chi", "mn", "mng", "nha", "nhe", "a", "vay", "zay", "z", "v", "the", "ha", "hen", "oi", "thui", "thoi"}
)


_ACCENTED_QUESTION_ENDING_RE = re.compile(r"(?<!\w)(?:hả|nhỉ|chứ|sao)\s*[!.]*$")
_SKINCARE_CONTEXT_RE = re.compile(
    r"\b(?:da|lan da|skincare|skin|routine|chu trinh|my pham|hoat chat|mun|tham|nam|lao hoa|lo chan long|"
    r"lcl|duong am|duong sang|chong nang|kcn|srm|rua mat|tay trang|toner|serum|kem|retinol|bha|aha|pha|"
    r"niacinamide|vitamin|ceramide|spf|barrier|hang rao|acne|sunscreen|cleanser|moisturizer|face|facial|lip|moi)\b"
)


def is_question(text: str) -> bool:
    stripped = text.strip()
    if _ACCENTED_QUESTION_ENDING_RE.search(stripped.lower()):
        return True
    folded = f" {fold_vietnamese(text)} "
    if _LEADING_WHY_RE.search(folded):
        return True
    words = re.findall(r"[a-z0-9]+", folded)
    while len(words) > 1 and words[-1] in _TRAILING_VOCATIVES:
        words.pop()
    return (
        stripped.endswith("?")
        or bool(words and words[-1] in QUESTION_ENDINGS)
        or has_cue(QUESTION_CUES, folded)
    )


def classify_intent(text: str, mentioned_actives: list[int], signals: dict[str, Any]) -> str:
    """Context-aware intent classifier:
    medical_stop | skin_quiz | chitchat | product_handoff | interaction_qa | compare_qa | knowledge_qa | routine_advisory | active_qa
    """
    stop_code, _ = detect_medical_stop(text)
    if stop_code:
        return "medical_stop"

    folded = fold_vietnamese(text)
    if has_cue(SKIN_QUIZ_CUES, folded):
        return "skin_quiz"

    if is_chitchat(text, mentioned_actives, signals):
        return "chitchat"

    # Scalp/hair queries ('gàu', 'da đầu', 'rụng tóc', 'dầu gội') belong to out-of-corpus refusal in knowledge_qa,
    # never facial routine_advisory or product_handoff. Note: unaccented 'da dau' is ambiguous with 'da dầu',
    # so only unambiguous unaccented hair/scalp terms are matched on folded text.
    is_scalp_query = bool(
        re.search(r"\b(?:da\s+đầu|gàu|nấm\s+da\s+đầu|rụng\s+tóc|dầu\s+gội|dầu\s+xả|dưỡng\s+tóc|tóc\s+tẩy|chẻ\s+ngọn)\b", text.lower())
        or re.search(
            r"\b(?:dau\s+goi|dau\s+xa|u\s+toc|duong\s+toc|toc\s+tay|toc\s+nhuom|toc\s+kho\s+xo|che\s+ngon|tri\s+gau|nam\s+da\s+dau|"
            r"rung\s+toc|toc\s+bet|shampoo|conditioner|hair\s+mask|dandruff|scalp|split\s+ends|"
            r"cang\s+chi|nang\s+co|tiem\s+meso|tiem\s+filler|botox)\b",
            folded,
        )
    ) and not re.search(
        r"\b(?:da\s+mat|kcn|kem\s+chong\s+nang|serum|retinol|bha|aha)\b", folded
    )
    if is_scalp_query:
        return "knowledge_qa"

    has_interaction_cue = has_cue(INTERACTION_CUES, folded)
    has_compare_cue = has_cue(COMPARE_CUES, folded)
    # 'tác dụng gì' (what does it do) contains 'dụng gì' but is not asking what to use.
    folded_no_tac_dung = re.sub(r"\btac dung\b", " ", folded)
    has_explicit_routine = has_cue(ROUTINE_EXPLICIT_CUES, folded_no_tac_dung)
    has_strict_routine_word = has_cue(
        ["routine", "chu trinh", "len lich", "skin cycling", "bat dau tu dau", "toi gian", "khung routine"],
        folded,
    )
    has_edu_cue = has_cue(EDUCATIONAL_QA_CUES, folded)
    # Domain-agnostic verbs ('recommend', 'suggest', 'budget', 'tư vấn giúp') must NOT hijack
    # out-of-scope queries ('Recommend a good laptop for students') into routine_advisory when
    # the message carries zero skincare/routine context.
    has_skincare_context = (
        has_strict_routine_word
        or bool(signals)
        or bool(mentioned_actives)
        or _SKINCARE_CONTEXT_RE.search(folded) is not None
    )
    if has_explicit_routine and not has_skincare_context:
        has_explicit_routine = False
    # Educational / informational questions *about* a routine ('cách dùng ... trong routine',
    # 'đắp ở bước nào trong chu trình', 'adjust my skincare routine during winter', 'tuổi dậy thì
    # giữ tối giản những bước nào', 'nam giới có cần xây dựng chu trình...') belong to knowledge_qa,
    # NOT routine_advisory (which is strictly for requests to build a personal routine frame).
    is_routine_knowledge_q = bool(
        re.search(
            r"\b(?:buoc nao|nhung buoc nao|may buoc|dieu chinh|adjust|trong routine|trong chu trinh|"
            r"rai lich|lam quen|co can xay dung|co can chu trinh|cach dung|nhu the nao|ra sao)\b",
            folded,
        )
    )
    if has_explicit_routine and is_routine_knowledge_q and not has_cue(
        ["tu van routine", "len routine", "xay dung routine", "recommend a routine", "minimal routine", "len lich skin cycling"],
        folded,
    ):
        has_explicit_routine = False

    # Clinical allergy / barrier / active-substitution / climate questions
    # ("Nếu không dùng BHA thì dùng gì cậu", "Nếu dị ứng Aspirin hoặc vỡ hàng rào thì dùng gì", "Thời tiết nóng ẩm thì cần làm gì")
    # contain generic 'dùng gì' but are educational clinical Q&A, NOT a request to spawn a full AM/PM Routine Builder.
    if has_explicit_routine and not has_strict_routine_word and (
        has_edu_cue
        or bool(mentioned_actives)
        or bool(signals.get("allergies"))
        or bool(signals.get("has_barrier_damage"))
        or bool(signals.get("weather"))
    ):
        has_explicit_routine = False
    has_audit_cue = has_cue(PRODUCT_AUDIT_EXPLICIT_CUES, folded)
    has_product_cue = has_cue(PRODUCT_HANDOFF_CUES, folded) or has_cue(_catalog_brand_cues(), folded)
    # General INCI reading education ('Đọc bảng thành phần cần tránh chất kích ứng nào?') or
    # method questions mentioning Vaseline ('slugging bằng vaseline có hợp da dầu mụn không')
    # are knowledge_qa, NOT a branded product audit.
    if has_audit_cue and has_cue(
        ["doc bang thanh phan", "nhom chat de kich ung", "trong bang thanh phan", "tren bang thanh phan", "cetyl alcohol", "cetearyl alcohol", "con beo"],
        folded,
    ):
        has_audit_cue = False
        has_product_cue = False
    if has_product_cue and not has_audit_cue and has_cue(
        ["slugging", "su khac biet", "trong bang thanh phan", "cetyl alcohol", "cetearyl alcohol"],
        folded,
    ):
        has_product_cue = False

    # 1. Two+ actives + interaction cue -> Pairwise interaction check
    #    (unless the user is asking a long conceptual question about biotech mechanisms / INCI comparison)
    if len(mentioned_actives) >= 2 and has_interaction_cue and not has_cue(["co che gi", "khac gi"], folded):
        return "interaction_qa"

    # 2. Branded products / explicit INCI/routine audit -> Hand off cleanly to Routine Builder
    #    (Never hijack oral-supplement / ingestion queries like 'uống viên collagen loại nào' into topical product search!)
    if not asks_about_ingestion(text) and (
        has_audit_cue or (has_product_cue and not has_explicit_routine) or is_product_search(text, signals)
    ):
        return "product_handoff"

    # 3. Two+ actives + comparison cue (and NOT asking for full routine or PAO/storage) -> Active comparison Q&A
    is_storage_pao = has_cue(["pao", "bao quan", "han su dung", "bien chat"], folded)
    is_category_concept_compare = has_cue(["chat hut am", "humectant", "chat khoa am", "occlusive", "emollient"], folded)
    if (
        len(mentioned_actives) >= 2
        and has_compare_cue
        and not has_explicit_routine
        and not is_storage_pao
        and not is_category_concept_compare
    ):
        return "compare_qa"

    # 'Skin cycling là gì' / 'Nhịp Skin Cycling 4 đêm hoạt động thế nào' asks how a concept works.
    asks_meaning = (
        re.search(r"\bla (gi|sao)\W*$", folded) is not None
        or ("skin cycling" in folded and has_cue(["hoat dong", "the nao", "may dem", "may toi", "la gi"], folded) and not has_cue(["len lich", "len routine", "tu van"], folded))
    )
    if asks_meaning and "routine" not in folded and "chu trinh" not in folded:
        has_explicit_routine = False

    # 4. Educational / troubleshooting questions ('tại sao', 'phân biệt', 'purging', 'pilling', INCI)
    #    MUST NOT be hijacked into spawning a routine card unless user explicitly asked for a routine!
    if has_edu_cue and not has_explicit_routine:
        return "knowledge_qa"

    # 4. A question that names a skin type or goal is still a question: answer it from the documents
    #    (handle_chat falls back to routine advisory when the documents have nothing on it).
    if not has_explicit_routine and is_question(text):
        return "knowledge_qa"

    # 5. Routine advisory (explicit cue, or user describes their skin/goal/budget to get guidance)
    if has_explicit_routine or "goals" in signals or "skin_type" in signals or "budget_vnd" in signals:
        return "routine_advisory"

    # 5. Implicit two+ actives question or single active lookup
    if len(mentioned_actives) >= 2:
        return "interaction_qa"
    if len(mentioned_actives) == 1:
        return "active_qa"

    # 6. Supervised ML Intent fallback for ambiguous colloquial queries (never overrides Layer-1 safety)
    from .ml_intent import get_intent_classifier

    ml_clf = get_intent_classifier()
    if ml_clf is not None:
        pred = ml_clf.predict(text, active_count=len(mentioned_actives))
        if pred.confidence >= 0.78 and pred.label in ("product_handoff", "chitchat"):
            return pred.label

    # 7. General skincare Q&A routed through Hybrid RAG store
    return "knowledge_qa"
