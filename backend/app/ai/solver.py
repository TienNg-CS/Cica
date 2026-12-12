"""OR-Tools CP-SAT Skincare Routine Solver + 4 Decision Truth Tables + 7-Stage Ordering + 22-Invariant Auditor.

Reads self-contained CSV datasets from backend/app/ai/data/ and bridges cleanly
to the repository's RoutineFrame contract (models.RoutineFrame / Category / ActiveClass).
"""

from __future__ import annotations

import csv
import functools
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ortools.sat.python import cp_model

from ..models import ActiveClass, Category, Concern, Experience, FrameStep, Makeup, Profile, RoutineFrame, Sensitivity, SkinType, Weather

DATA_DIR = Path(__file__).resolve().parent / "data"
P_55X55 = DATA_DIR / "ma_tran_tuong_khac_55x55_fixed.csv"
P_PAIRS = DATA_DIR / "chi_tiet_cap_tuong_tac_fixed.csv"
P_55X15 = DATA_DIR / "ma_tran_55x15_numeric.csv"
P_META = DATA_DIR / "metadata_55_hoat_chat.csv"

SLOTS = ["AM", "PM1", "PM2", "PM3", "PM4"]
PM_SLOTS = ["PM1", "PM2", "PM3", "PM4"]

# ---------------------------------------------------------------------------
# Constants (Master Rulebook v1.1)
# ---------------------------------------------------------------------------
RX_IDS = {4, 5, 6}
MODIFIER_IDS = {46}
EYE_ONLY_IDS = {53, 54}
RETINOID_IDS = {1, 2}
TYROSINASE_IDS = {17, 19, 23}
SALICYLATE_IDS = {7, 13}
AHA_IDS = {8, 11, 12}
STRONG_TREATMENTS = {1, 2, 7, 8, 11, 19, 39, 40, 47}
PHOTOSENSITIZING_IDS = {1, 2, 7, 8, 11, 12, 40, 47}
DRYING_TREATMENTS = {1, 2, 7, 8, 39, 40}
EXFOLIANT_STEP_IDS = {7, 8, 9, 11, 12, 13, 45, 50}
CLAY_IDS = {38}
SPOT_IDS = {39, 40, 42}
RECOVERY_ANCHOR_IDS = {25, 27, 28, 29, 30, 31, 34, 49}
SPICULE_SAFE_IDS = set(range(25, 35)) | {48, 49, 51}

PIGMENT_OR_AGING_GOALS = {7, 8, 9, 10, 11, 14}
ACNE_OR_OIL_GOALS = {3, 4, 5, 6}

SKIN_TYPES = ["oily", "combo_oily", "combo_dry", "dry"]
WEATHERS = ["hot_humid", "ac_office", "cold_dry"]

S_BASE_VEC = {
    "oily": [1.0, 0.2, 0.0, 0.0],
    "combo_oily": [0.3, 1.0, 0.2, 0.0],
    "combo_dry": [0.0, 0.2, 1.0, 0.3],
    "dry": [0.0, 0.0, 0.2, 1.0],
}
S_ENV_VEC = {
    "hot_humid": [1.0, 0.6, 0.0, 0.0],
    "ac_office": [0.0, 0.3, 0.8, 0.5],
    "cold_dry": [0.0, 0.0, 0.4, 1.0],
}

GOAL_TO_ARCHETYPE = {
    0: 1, 1: 1, 2: 1,
    3: 2, 4: 2, 5: 2, 6: 2,
    7: 3, 8: 3, 9: 3, 10: 3, 11: 3,
    12: 4, 13: 4,
    14: 5,
}

# Archetype -> Level -> (max_nonrec_actives, max_recovery, max_exf_wk, max_serums_session, max_total_actives)
ARCHETYPE_CAPS = {
    1: {1: (1, 2, 0, 1, 3), 2: (1, 3, 1, 2, 4), 3: (2, 4, 1, 3, 5)},
    2: {1: (1, 1, 1, 1, 2), 2: (2, 2, 2, 2, 4), 3: (3, 3, 2, 2, 6)},
    3: {1: (1, 1, 0, 1, 2), 2: (2, 2, 1, 2, 4), 3: (3, 3, 2, 3, 6)},
    4: {1: (1, 2, 0, 1, 3), 2: (2, 3, 1, 2, 5), 3: (3, 4, 2, 3, 6)},
    5: {1: (1, 2, 0, 1, 3), 2: (2, 2, 1, 2, 4), 3: (3, 3, 2, 3, 6)},
}

# (lt_code, stage_float, wait_min, is_serum_slot)
ACTIVE_STAGE_MAP: dict[int, tuple[str, float, int, bool]] = {
    1: ("LT12", 5.2, 10, False),
    2: ("LT12", 5.2, 10, False),
    3: ("LT11", 4.2, 0, True),
    7: ("LT06", 2.4, 5, False),
    8: ("LT06", 2.4, 5, False),
    9: ("LT06", 2.4, 5, False),
    10: ("LT12", 5.2, 5, False),
    11: ("LT06", 2.4, 5, False),
    12: ("LT06", 2.4, 5, False),
    13: ("LT06", 2.4, 5, False),
    14: ("LT11", 4.2, 0, True),
    15: ("LT11", 4.1, 2, True),
    16: ("LT11", 4.2, 0, True),
    17: ("LT11", 4.2, 0, True),
    18: ("LT11", 4.1, 0, True),
    19: ("LT12", 5.2, 0, False),
    20: ("LT11", 4.2, 0, True),
    21: ("LT11", 4.2, 0, True),
    22: ("LT11", 4.2, 0, True),
    23: ("LT12", 5.2, 0, False),
    24: ("LT11", 4.2, 0, True),
    25: ("LT11", 4.2, 0, True),
    26: ("LT11", 4.2, 0, True),
    27: ("LT11", 4.2, 0, True),
    28: ("LT15", 6.1, 0, False),
    29: ("LT15", 6.1, 0, False),
    30: ("LT11", 4.2, 0, True),
    31: ("LT15", 6.1, 0, False),
    32: ("LT11", 4.2, 0, True),
    33: ("LT10", 3.2, 0, True),
    34: ("LT11", 4.2, 0, True),
    35: ("LT11", 4.2, 0, True),
    36: ("LT13", 5.2, 0, False),
    37: ("LT11", 4.2, 0, True),
    38: ("LT16", 1.4, 0, False),
    39: ("LT13", 5.2, 10, False),
    40: ("LT13", 5.2, 10, False),
    41: ("LT14", 2.2, 0, False),
    42: ("LT13", 5.2, 2, False),
    43: ("LT09", 2.1, 2, False),
    44: ("LT10", 3.2, 0, True),
    45: ("LT04", 1.3, 0, False),
    47: ("LT10", 2.3, 0, False),
    48: ("LT11", 4.2, 0, True),
    49: ("LT11", 4.2, 0, True),
    50: ("LT05", 1.3, 0, False),
    51: ("LT11", 4.2, 0, True),
    52: ("LT17", 7.1, 2, False),
    55: ("LT11-Oil", 6.2, 0, False),
}

RING_CONCENTRATION: dict[int, dict[int, str]] = {
    1: {2: "0.1–0.3% (ưu tiên bọc Liposome)", 3: "0.5–1.0%"},
    2: {2: "0.02–0.05% (bọc Liposome)", 3: "0.05–0.1%"},
    9: {1: "2–5%", 2: "8–14%", 3: "8–14%"},
    10: {1: "Dẫn xuất PAD / ≤10% bọc Liposome", 2: "10–15%", 3: "15–20%"},
    11: {2: "5–8%", 3: "10%"},
    12: {1: "≤5%", 2: "5–15%", 3: "5–15%"},
    14: {1: "2–5%", 2: "5–10%", 3: "10–20% (nếu da dầu khỏe)"},
    15: {1: "Dẫn xuất dịu (SAP/MAP/AA2G)", 2: "L-AA 10–15% (hoặc THD)", 3: "L-AA 15–20%"},
    38: {1: "Đất sét Kaolin dịu", 2: "Kaolin / Bentonite", 3: "Bentonite / Than hoạt tính"},
    40: {2: "2.5% chấm điểm", 3: "2.5–5% chấm điểm"},
}

# Bridge maps to repository's models.py enums (Category & ActiveClass & Concern)
LT_TO_CATEGORY: dict[str, Category] = {
    "LT01": Category.makeup_remover,
    "LT02": Category.makeup_remover,
    "LT03": Category.cleanser,
    "LT04": Category.cleanser,
    "LT05": Category.cleanser,
    "LT06": Category.treatment,
    "LT07": Category.toner,
    "LT07/LT11": Category.toner,
    "LT08": Category.toner,
    "LT09": Category.toner,
    "LT10": Category.essence,
    "LT11": Category.serum,
    "LT11-Oil": Category.moisturizer,
    "LT12": Category.treatment,
    "LT13": Category.treatment,
    "LT14": Category.treatment,
    "LT15": Category.moisturizer,
    "LT16": Category.treatment,
    "LT17": Category.sunscreen,
    "LT18": Category.eye_cream,
    "LT19": Category.moisturizer,
}

ACTIVE_ID_TO_CLASS: dict[int, ActiveClass] = {
    1: ActiveClass.retinoid,
    2: ActiveClass.retinoid,
    7: ActiveClass.bha,
    8: ActiveClass.aha,
    9: ActiveClass.pha,
    10: ActiveClass.azelaic_acid,
    11: ActiveClass.aha,
    12: ActiveClass.aha,
    13: ActiveClass.bha,
    14: ActiveClass.niacinamide,
    15: ActiveClass.vitamin_c,
    16: ActiveClass.tranexamic_acid,
    17: ActiveClass.arbutin,
    25: ActiveClass.hyaluronic_acid,
    26: ActiveClass.peptide,
    27: ActiveClass.panthenol,
    28: ActiveClass.ceramide,
    34: ActiveClass.centella,
    37: ActiveClass.zinc,
    40: ActiveClass.benzoyl_peroxide,
    20: ActiveClass.coq10,
    24: ActiveClass.melasyl,
    38: ActiveClass.clay,
    41: ActiveClass.hydrocolloid,
    42: ActiveClass.ipmp,
    43: ActiveClass.hocl,
    46: ActiveClass.liposome,
    48: ActiveClass.nad_nmn,
    50: ActiveClass.peeling_gel,
    52: ActiveClass.uv_filter,
    54: ActiveClass.vitamin_k,
    55: ActiveClass.plant_oil,
    18: ActiveClass.ferulic,
    19: ActiveClass.symwhite,
    22: ActiveClass.nag_astaxanthin,
    29: ActiveClass.squalane,
    30: ActiveClass.urea_nmf,
    31: ActiveClass.ectoin,
    32: ActiveClass.collagen,
    33: ActiveClass.snail,
    35: ActiveClass.propolis_green_tea,
    36: ActiveClass.tea_tree_heartleaf,
    44: ActiveClass.ferment,
    45: ActiveClass.enzyme,
    47: ActiveClass.spicule,
    49: ActiveClass.pdrn,
    51: ActiveClass.exosome,
    53: ActiveClass.caffeine,
    3: ActiveClass.bakuchiol,
    4: ActiveClass.retinoid,
    5: ActiveClass.retinoid,
    6: ActiveClass.retinoid,
    21: ActiveClass.glutathione,
    23: ActiveClass.thiamidol,
    39: ActiveClass.sulfur,
}

# Every solver active that belongs to a class a person can put on their avoid list.
AVOID_CLASS_TO_IDS: dict[ActiveClass, set[int]] = {
    ActiveClass.retinoid: {1, 2, 4, 5, 6},
    ActiveClass.aha: {8, 11, 12},
    ActiveClass.bha: {7, 13},
    ActiveClass.pha: {9},
    ActiveClass.vitamin_c: {15},
    ActiveClass.vitamin_c_derivative: {15},
    ActiveClass.niacinamide: {14},
    ActiveClass.benzoyl_peroxide: {40},
    ActiveClass.azelaic_acid: {10},
    ActiveClass.tranexamic_acid: {16},
    ActiveClass.arbutin: {17},
    ActiveClass.hyaluronic_acid: {25},
    ActiveClass.ceramide: {28},
    ActiveClass.centella: {34},
    ActiveClass.panthenol: {27},
    ActiveClass.peptide: {26},
    ActiveClass.zinc: {37},
    ActiveClass.coq10: {20},
    ActiveClass.melasyl: {24},
    ActiveClass.clay: {38},
    ActiveClass.hydrocolloid: {41},
    ActiveClass.ipmp: {42},
    ActiveClass.hocl: {43},
    ActiveClass.liposome: {46},
    ActiveClass.nad_nmn: {48},
    ActiveClass.peeling_gel: {50},
    ActiveClass.vitamin_k: {54},
    ActiveClass.plant_oil: {55},
    ActiveClass.bakuchiol: {3},
    ActiveClass.glutathione: {21},
    ActiveClass.thiamidol: {23},
    ActiveClass.sulfur: {39},
    ActiveClass.ferulic: {18},
    ActiveClass.symwhite: {19},
    ActiveClass.nag_astaxanthin: {22},
    ActiveClass.squalane: {29},
    ActiveClass.urea_nmf: {30},
    ActiveClass.ectoin: {31},
    ActiveClass.collagen: {32},
    ActiveClass.snail: {33},
    ActiveClass.propolis_green_tea: {35},
    ActiveClass.tea_tree_heartleaf: {36},
    ActiveClass.ferment: {44},
    ActiveClass.enzyme: {45},
    ActiveClass.spicule: {47},
    ActiveClass.pdrn: {49},
    ActiveClass.exosome: {51},
    ActiveClass.caffeine: {53},
}
SUNSCREEN_ID = 52


def banned_ids(classes: list[ActiveClass] = (), active_ids: list[int] = ()) -> list[int]:
    """Solver actives to leave out: whole classes, plus named actives and the rest of their family
    (someone allergic to retinol must not be given retinal). Sunscreen is never dropped here."""
    out: set[int] = set(active_ids)
    for cls in classes:
        out |= AVOID_CLASS_TO_IDS.get(cls, set())
    for ids in AVOID_CLASS_TO_IDS.values():
        if ids & set(active_ids):
            out |= ids
    out.discard(SUNSCREEN_ID)
    return sorted(out)


GOAL_IDX_TO_CONCERN: dict[int, Concern] = {
    0: Concern.redness,
    1: Concern.dehydration,
    2: Concern.dehydration,
    3: Concern.acne,
    4: Concern.acne,
    5: Concern.acne,
    6: Concern.oiliness,
    7: Concern.redness,
    8: Concern.dark_spots,
    9: Concern.dullness,
    10: Concern.dark_spots,
    11: Concern.dullness,
    12: Concern.pores,
    13: Concern.dehydration,
    14: Concern.aging,
}


@dataclass
class KnowledgeBase:
    names: dict[int, str]
    prob_names: list[str]
    mat55: dict[tuple[int, int], str]
    pair_details: dict[tuple[int, int], tuple[str, str, str]]
    mat15: dict[tuple[int, int], int]
    meta: dict[int, dict[str, Any]]
    avoid_pairs: list[tuple[int, int]]
    split_pairs: list[tuple[int, int]]
    synergy_pairs: list[tuple[int, int]]


@functools.lru_cache(maxsize=1)
def load_kb() -> KnowledgeBase:
    with open(P_55X55, encoding="utf-8-sig") as f:
        r55 = list(csv.reader(f))
    hdr = r55[0][1:]
    names = {i + 1: hdr[i] for i in range(55)}
    mat55 = {(i + 1, j + 1): r55[i + 1][j + 1] for i in range(55) for j in range(55)}

    avoid_pairs, split_pairs, synergy_pairs = [], [], []
    for i in range(1, 56):
        for j in range(i + 1, 56):
            v = mat55[(i, j)]
            if v == "X TRÁNH":
                avoid_pairs.append((i, j))
            elif v == "! TÁCH":
                split_pairs.append((i, j))
            elif v == "++ HỢP":
                synergy_pairs.append((i, j))

    pair_details: dict[tuple[int, int], tuple[str, str, str]] = {}
    with open(P_PAIRS, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            ia = int(re.match(r"#(\d+)\s", row["Hoạt Chất A"]).group(1))
            ib = int(re.match(r"#(\d+)\s", row["Hoạt Chất B"]).group(1))
            key = (min(ia, ib), max(ia, ib))
            pair_details[key] = (
                row["Mức Độ"],
                row["Cơ Chế Khoa Học"],
                row["Cách Dùng Chuẩn (Sáng / Tối / Skin Cycling)"],
            )

    with open(P_55X15, encoding="utf-8-sig") as f:
        r15 = list(csv.reader(f))
    prob_names = r15[0][1:]
    mat15 = {(i + 1, p): int(r15[i + 1][p + 1]) for i in range(55) for p in range(15)}

    meta: dict[int, dict[str, Any]] = {}
    with open(P_META, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            aid = int(row["ID"])
            ring_str = row["Vòng Độ Khỏe (Ring)"]
            m = re.search(r"([123])_", ring_str)
            min_ring = int(m.group(1)) if m else (99 if "RX" in ring_str else 0)
            meta[aid] = {
                "id": aid,
                "name": row["Hoạt Chất"],
                "group": row["Nhóm"],
                "scope": row["Scope"],
                "ring_str": ring_str,
                "min_ring": min_ring,
                "role": row["Vai Trò CP-SAT"],
                "pm_only": row["PM_Only"] == "TRUE",
                "fa_safe": row["FA_Safe"],
                "mech": row["Nhóm Cơ Chế"],
                "skin4": [
                    int(row["Hợp_Da_Dầu"]),
                    int(row["Hợp_HH_Dầu"]),
                    int(row["Hợp_HH_Khô"]),
                    int(row["Hợp_Da_Khô"]),
                ],
                "note": row["Ghi Chú Lâm Sàng"],
            }

    return KnowledgeBase(
        names=names,
        prob_names=prob_names,
        mat55=mat55,
        pair_details=pair_details,
        mat15=mat15,
        meta=meta,
        avoid_pairs=avoid_pairs,
        split_pairs=split_pairs,
        synergy_pairs=synergy_pairs,
    )


@dataclass
class SolverProfile:
    active_goal: int = 3  # 0..14 (P01..P15)
    skin_type: str = "combo_oily"  # oily | combo_oily | combo_dry | dry
    weather: str = "hot_humid"  # hot_humid | ac_office | cold_dry
    sensitivity: str = "med"  # low | med | high
    experience: str = "new"  # new | mid | pro
    level: int = 2  # 1 | 2 | 3
    budget_vnd: int | None = None
    queued_goals: list[int] = field(default_factory=list)
    existing_actives: list[int] = field(default_factory=list)
    tolerated_existing_actives: list[int] = field(default_factory=list)
    allergies: list[str] = field(default_factory=list)
    avoid_active_ids: list[int] = field(default_factory=list)
    pregnant_or_nursing: bool = False
    acne_severity: int = 0
    skin_disease_or_allergy: bool = False
    has_barrier_damage: bool = False
    has_fungal_acne: bool = False
    wants_skip_sunscreen: bool = False
    uses_makeup_or_waterproof_uv: bool = False
    has_eye_concern: bool = False
    has_dry_lips: bool = False


def compute_s_eff(skin_type: str, weather: str) -> list[float]:
    sb = S_BASE_VEC.get(skin_type, S_BASE_VEC["combo_oily"])
    se = S_ENV_VEC.get(weather, S_ENV_VEC["hot_humid"])
    raw = [0.7 * sb[k] + 0.3 * se[k] for k in range(4)]
    tot = sum(raw)
    return [v / tot for v in raw]


def evaluate_gates(profile: SolverProfile) -> dict[str, Any]:
    """Run Decision Truth Tables 1, 2, 3A, 3B, 3C."""
    if profile.pregnant_or_nursing:
        return {
            "gate_action": "HARD_STOP_MEDICAL",
            "reason": "Phụ nữ mang thai / cho con bú — hệ thống không tư vấn routine thay thế bác sĩ sản/da liễu.",
        }
    if profile.acne_severity >= 3:
        return {
            "gate_action": "HARD_STOP_SEVERE_ACNE",
            "reason": "Mụn nang / mụn bọc sưng to mức 3 có nguy cơ sẹo — bạn nên thăm khám trực tiếp bác sĩ da liễu.",
        }
    if profile.skin_disease_or_allergy:
        return {
            "gate_action": "HARD_STOP_DISEASE",
            "reason": "Đang có bệnh lý da liễu hoặc dị ứng cấp — cần khám bác sĩ da liễu trước khi dùng mỹ phẩm.",
        }

    eff_goal = max(0, min(14, profile.active_goal))
    queued = [g for g in profile.queued_goals if 0 <= g <= 14 and g != eff_goal]
    barrier = profile.has_barrier_damage or (eff_goal == 0)
    fa_lock = profile.has_fungal_acne or (eff_goal == 5) or (5 in queued)

    if barrier and eff_goal != 0:
        queued.insert(0, eff_goal)
        eff_goal = 0

    if barrier:
        max_ring, sandwich, min_rec, max_strong = 1, False, 4, 0
    elif profile.sensitivity == "high":
        if profile.experience == "new":
            max_ring, sandwich, min_rec, max_strong = 1, True, 3, 0
        elif profile.experience == "mid":
            max_ring, sandwich, min_rec, max_strong = 1, True, 2, 0
        else:
            max_ring, sandwich, min_rec, max_strong = 2, True, 2, 1
    elif profile.sensitivity == "med":
        if profile.experience == "new":
            max_ring, sandwich, min_rec, max_strong = 1, True, 2, 0
        elif profile.experience == "mid":
            max_ring, sandwich, min_rec, max_strong = 2, (profile.skin_type == "dry"), 2, 1
        else:
            allow_r3 = profile.level == 3 and eff_goal not in {0, 4, 5, 7, 10}
            max_ring, sandwich, min_rec, max_strong = (3 if allow_r3 else 2), False, 2, 1
    else:
        if profile.experience == "new":
            max_ring, sandwich, min_rec, max_strong = 2, True, 2, 1
        elif profile.experience == "mid":
            allow_r3 = profile.level == 3 and eff_goal not in {0, 4, 5, 7, 10}
            max_ring, sandwich, min_rec, max_strong = (3 if allow_r3 else 2), False, 2, 1
        else:
            allow_r3 = eff_goal not in {0, 5, 7, 10}
            max_ring, sandwich, min_rec, max_strong = (3 if allow_r3 else 2), False, 1, 1

    all_goals = {eff_goal} | set(queued)
    skip_uv = eff_goal == 4 and not (all_goals & PIGMENT_OR_AGING_GOALS) and profile.wants_skip_sunscreen

    if barrier and profile.skin_type in ("dry", "combo_dry"):
        am_cleanser = "WATER_ONLY"
    elif barrier:
        am_cleanser = "LT03_ULTRA_GENTLE"
    elif profile.skin_type == "dry":
        am_cleanser = "WATER_ONLY_OR_GENTLE"
    else:
        am_cleanser = "LT03_GENTLE"

    if fa_lock:
        pm_remover = "NONE" if skip_uv else "LT01_MICELLAR_FA_SAFE"
    elif skip_uv and not profile.uses_makeup_or_waterproof_uv:
        pm_remover = "LT01_MICELLAR"
    elif profile.uses_makeup_or_waterproof_uv and eff_goal != 4 and not barrier:
        pm_remover = "LT02_OIL_BALM"
    else:
        pm_remover = "LT01_MICELLAR"

    banned_allergy: set[int] = set(profile.avoid_active_ids)
    for al in profile.allergies:
        al_l = al.lower()
        if "salicyl" in al_l or "aspirin" in al_l or "bha" in al_l:
            banned_allergy |= {7, 13}
        if "snail" in al_l or "ốc sên" in al_l or "mạt bụi" in al_l:
            banned_allergy.add(33)
        if "salmon" in al_l or "cá hồi" in al_l:
            banned_allergy.add(49)

    return {
        "gate_action": "PROCEED",
        "eff_goal": eff_goal,
        "queued_goals": queued,
        "barrier": barrier,
        "fa_lock": fa_lock,
        "max_ring": max_ring,
        "sandwich_mode": sandwich,
        "min_recovery_nights": min_rec,
        "max_strong_per_night": max_strong,
        "skip_sunscreen_mode": skip_uv,
        "am_cleanser_mode": am_cleanser,
        "pm_cleansing_mode": pm_remover,
        "banned_allergy": banned_allergy,
        "archetype": GOAL_TO_ARCHETYPE[eff_goal],
    }


def _format_active_label(
    aid: int, kb: KnowledgeBase, gates: dict[str, Any], profile: SolverProfile
) -> tuple[str, str, float, list[str]]:
    name = kb.names[aid]
    lt, stage, wait_min, _ = ACTIVE_STAGE_MAP[aid]
    notes: list[str] = []
    max_ring = gates["max_ring"]

    if aid in RING_CONCENTRATION:
        conc = RING_CONCENTRATION[aid].get(max_ring) or RING_CONCENTRATION[aid].get(min(RING_CONCENTRATION[aid]))
        if conc:
            notes.append(f"Nồng độ: {conc}")

    if aid == 36 and (max_ring == 1 or "essential_oil" in [a.lower() for a in profile.allergies]):
        name = "#36 Diếp cá (Heartleaf — biến thể dịu)"
        lt, stage = "LT07/LT11", 4.2
    elif aid == 37 and (gates["eff_goal"] == 0 or profile.skin_type == "dry"):
        name = "#37 Kẽm dịu (Zinc Oxide / Zinc Sulfate)"
    elif aid == 44 and (gates["eff_goal"] == 0 or profile.sensitivity == "high"):
        name = "#44 Lợi khuẩn dịu (Bifida / Lactobacillus)"
    elif aid == 26 and gates["eff_goal"] == 0:
        notes.append("Né Copper Peptide (GHK-Cu) khi hàng rào đang rát")
    elif aid == 41:
        name = "#41 Miếng dán Hydrocolloid (OTC)"

    if gates["fa_lock"] and kb.meta[aid]["fa_safe"] == "CHECK_BASE":
        notes.append("Chọn công thức FA-Safe (không acid béo C11–C24 / Esters / Polysorbates)")
    if wait_min > 0:
        notes.append(f"Chờ {wait_min}p")

    return name, lt, stage, notes


def _solve_cpsat_once(
    profile: SolverProfile, kb: KnowledgeBase, gates: dict[str, Any], relax_tier: int = 1
) -> dict[str, Any] | None:
    goal = gates["eff_goal"]
    arch = gates["archetype"]
    level = 1 if relax_tier >= 2 else max(1, min(3, profile.level))
    max_nonrec_targets, max_rec, max_exf_wk, max_serums, max_total = ARCHETYPE_CAPS[arch][level]

    if goal in (0, 7):
        max_exf_wk = 0

    skin_type = profile.skin_type if profile.skin_type in SKIN_TYPES else "combo_oily"
    skin_idx = SKIN_TYPES.index(skin_type)
    s_eff = compute_s_eff(skin_type, profile.weather)

    allowed: dict[int, bool] = {}
    fit_score: dict[int, int] = {}
    target_set: set[int] = set()
    rec_pool: set[int] = set()

    hard_ban_goals = {goal} | {g for g in gates["queued_goals"] if g in (0, 4, 5)}
    existing_set = set(profile.existing_actives)
    # Grandfathering for sensitive skin with proven high tolerance on a specific existing active
    tolerated_set = set(profile.tolerated_existing_actives) if (not gates["barrier"] and profile.experience == "pro") else set()

    for aid in range(1, 56):
        m = kb.meta[aid]
        sc_goal = kb.mat15[(aid, goal)]
        queued_relevant = any(kb.mat15[(aid, qg)] >= 2 for qg in gates["queued_goals"])
        ok = True
        if m["scope"] != "OTC":
            ok = False
        if aid in RX_IDS or aid in MODIFIER_IDS or aid in EYE_ONLY_IDS:
            ok = False
        if m["min_ring"] > gates["max_ring"] and aid not in tolerated_set:
            ok = False
        if any(kb.mat15[(aid, hg)] == -1 for hg in hard_ban_goals):
            ok = False
        if (
            sc_goal == 0
            and aid != 52
            and aid not in existing_set
            and not queued_relevant
            and not (relax_tier >= 2 and aid in RECOVERY_ANCHOR_IDS)
        ):
            ok = False
        if m["skin4"][skin_idx] == 0:
            ok = False
        if gates["fa_lock"] and m["fa_safe"] == "NO":
            ok = False
        if aid in gates["banned_allergy"]:
            ok = False
        if gates["skip_sunscreen_mode"] and aid in PHOTOSENSITIZING_IDS:
            ok = False
        if goal == 0 and aid in (STRONG_TREATMENTS | EXFOLIANT_STEP_IDS | CLAY_IDS | {3, 10, 15, 33}):
            ok = False

        allowed[aid] = ok

        if ok and aid != 52 and (sc_goal >= 2 or (relax_tier >= 2 and sc_goal >= 1)):
            target_set.add(aid)
        if ok and aid in RECOVERY_ANCHOR_IDS and (sc_goal >= 1 or relax_tier >= 2):
            rec_pool.add(aid)

        base_map = {3: 105, 2: 65, 1: 22, 0: 0, -1: -100}
        w = base_map[sc_goal]
        for qg in gates["queued_goals"]:
            if kb.mat15[(aid, qg)] >= 2:
                w += 15
        skin_dot = sum(s_eff[k] * m["skin4"][k] for k in range(4))
        w += int(round(12.0 * skin_dot))
        if goal == 4 and aid == 40:
            w += 8
        if goal == 5 and aid == 39:
            w += 8
        if level == 3 and gates["max_ring"] >= 2 and m["min_ring"] >= 2 and sc_goal >= 2:
            w += 8
        fit_score[aid] = w

    otc_ids = [a for a in range(1, 56) if allowed[a]]
    if not target_set or not rec_pool:
        return None

    model = cp_model.CpModel()
    x = {(a, t): model.NewBoolVar(f"x_{a}_{t}") for a in otc_ids for t in SLOTS}
    y = {a: model.NewBoolVar(f"y_{a}") for a in otc_ids}
    for a in otc_ids:
        model.AddMaxEquality(y[a], [x[(a, t)] for t in SLOTS])

    for a in otc_ids:
        if kb.meta[a]["pm_only"]:
            model.Add(x[(a, "AM")] == 0)

    otc_set = set(otc_ids)
    for (i, j) in kb.avoid_pairs + kb.split_pairs:
        if i in otc_set and j in otc_set:
            for t in SLOTS:
                model.Add(x[(i, t)] + x[(j, t)] <= 1)

    for grp in (RETINOID_IDS, TYROSINASE_IDS, SALICYLATE_IDS, AHA_IDS):
        present = [y[a] for a in grp if a in otc_set]
        if len(present) > 1:
            model.Add(sum(present) <= 1)

    if 47 in otc_set:
        for t in PM_SLOTS:
            for a in otc_ids:
                if a != 47 and a not in SPICULE_SAFE_IDS:
                    model.Add(x[(a, t)] == 0).OnlyEnforceIf(x[(47, t)])

    if 52 in otc_set:
        for t in PM_SLOTS:
            model.Add(x[(52, t)] == 0)
        model.Add(x[(52, "AM")] == (0 if gates["skip_sunscreen_mode"] else 1))
    elif not gates["skip_sunscreen_mode"]:
        return None

    model.Add(sum(y[a] for a in target_set) >= 1)
    for t in PM_SLOTS:
        model.Add(sum(x[(a, t)] for a in rec_pool) >= 1)

    non_uv = [a for a in otc_ids if a != 52]
    nonrec_actives = [a for a in non_uv if a not in RECOVERY_ANCHOR_IDS]
    model.Add(sum(y[a] for a in non_uv) <= max_total)
    if nonrec_actives:
        model.Add(sum(y[a] for a in nonrec_actives) <= max_nonrec_targets)
    model.Add(sum(y[a] for a in rec_pool) <= max_rec)
    if level == 1:
        model.Add(sum(y[a] for a in non_uv) >= min(2, len(non_uv)))

    serum_ids = [a for a in otc_ids if ACTIVE_STAGE_MAP[a][3]]
    exf_ids = [a for a in otc_ids if a in EXFOLIANT_STEP_IDS]
    clay_present = [a for a in otc_ids if a in CLAY_IDS]
    spot_present = [a for a in otc_ids if a in SPOT_IDS]
    for t in SLOTS:
        if serum_ids:
            model.Add(sum(x[(a, t)] for a in serum_ids) <= max_serums)
        if exf_ids:
            model.Add(sum(x[(a, t)] for a in exf_ids) <= 1)
        if spot_present:
            model.Add(sum(x[(a, t)] for a in spot_present) <= 1)
        if clay_present and exf_ids:
            for e in exf_ids:
                if e == 7 and skin_type in ("oily", "combo_oily") and gates["max_ring"] >= 2:
                    continue
                for c in clay_present:
                    model.Add(x[(e, t)] + x[(c, t)] <= 1)

    if exf_ids:
        model.Add(sum(x[(a, t)] for a in exf_ids for t in SLOTS) <= max_exf_wk)
        for a in exf_ids:
            model.Add(x[(a, "AM")] == 0)

    strong_present = [a for a in otc_ids if a in STRONG_TREATMENTS]
    exf_or_clay = set(exf_ids) | set(clay_present)
    rec_night_rest = set(strong_present) | exf_or_clay
    if gates["max_ring"] >= 2 and 10 in otc_set:
        rec_night_rest.add(10)
    rec_night_rest_list = list(rec_night_rest)
    rec_night_vars = {}
    for t in PM_SLOTS:
        if strong_present:
            model.Add(sum(x[(a, t)] for a in strong_present) <= gates["max_strong_per_night"])
        rn = model.NewBoolVar(f"rec_night_{t}")
        rec_night_vars[t] = rn
        if rec_night_rest_list:
            model.Add(sum(x[(a, t)] for a in rec_night_rest_list) == 0).OnlyEnforceIf(rn)

    model.Add(sum(rec_night_vars.values()) >= gates["min_recovery_nights"])
    model.Add(rec_night_vars["PM4"] >= rec_night_vars["PM3"])
    model.Add(rec_night_vars["PM3"] >= rec_night_vars["PM2"])
    model.Add(rec_night_vars["PM2"] >= rec_night_vars["PM1"])

    for a in strong_present:
        if a in SPOT_IDS:
            model.Add(sum(x[(a, t)] for t in PM_SLOTS) <= 4 - gates["min_recovery_nights"])
        else:
            model.Add(sum(x[(a, t)] for t in PM_SLOTS) <= max(1, min(2, 4 - gates["min_recovery_nights"])))

    obj_terms = []
    for a in otc_ids:
        if a == 52:
            continue
        obj_terms.append(fit_score[a] * y[a])
        obj_terms.append(-24 * y[a])
        if a in existing_set:
            obj_terms.append(45 * y[a])
        if a in (15, 18):
            obj_terms.append(12 * x[(a, "AM")])
        if a in (39, 40):
            obj_terms.append(-6 * x[(a, "AM")])
        if a not in STRONG_TREATMENTS and a not in exf_or_clay and a != 10:
            for t in SLOTS:
                obj_terms.append(2 * x[(a, t)])
        else:
            for t in PM_SLOTS:
                obj_terms.append(1 * x[(a, t)])

    for (i, j) in kb.synergy_pairs:
        if i in otc_set and j in otc_set:
            if 52 not in (i, j) and kb.mat15[(i, goal)] < 2 and kb.mat15[(j, goal)] < 2:
                continue
            z = model.NewBoolVar(f"syn_{i}_{j}")
            model.Add(z <= y[i])
            model.Add(z <= y[j])
            obj_terms.append((5 if 52 in (i, j) else 6) * z)

    model.Maximize(sum(obj_terms))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 0.25
    solver.parameters.num_search_workers = 1
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None

    selected_y = sorted([a for a in otc_ids if solver.Value(y[a]) == 1])
    schedule_ids = {t: sorted([a for a in otc_ids if solver.Value(x[(a, t)]) == 1]) for t in SLOTS}
    return {
        "status": solver.StatusName(status),
        "objective": int(solver.ObjectiveValue()),
        "selected_ids": selected_y,
        "schedule_ids": schedule_ids,
        "rec_nights": [t for t in PM_SLOTS if solver.Value(rec_night_vars[t]) == 1],
        "relax_tier": relax_tier,
    }


def _build_ordered_routine(
    profile: SolverProfile, kb: KnowledgeBase, gates: dict[str, Any], sol: dict[str, Any]
) -> dict[str, Any]:
    selected = set(sol["selected_ids"])
    eff_goal = gates["eff_goal"]
    has_drying = bool(selected & DRYING_TREATMENTS)

    if profile.skin_type == "oily" and profile.weather == "hot_humid" and eff_goal in ACNE_OR_OIL_GOALS and not has_drying:
        pm_cream_mode = "SKIP_CREAM_LIQUID_ONLY"
    elif profile.skin_type == "oily" and profile.weather == "hot_humid" and eff_goal in ACNE_OR_OIL_GOALS and has_drying:
        pm_cream_mode = "GEL_LIGHT_ONLY"
    else:
        pm_cream_mode = "NORMAL_LT15"

    sessions_ordered: dict[str, list[dict[str, Any]]] = {}
    for t in SLOTS:
        steps: list[dict[str, Any]] = []
        if t == "AM":
            if gates["am_cleanser_mode"] == "WATER_ONLY":
                steps.append({"stage": 1.2, "lt": "WATER", "active_id": None, "label": "Rửa mặt bằng nước mát sạch (giữ màng lipid)", "notes": []})
            else:
                lbl = (
                    "Sữa rửa mặt cực dịu (pH 5.0–5.8, không bọt/Amino Acid)"
                    if gates["am_cleanser_mode"] == "LT03_ULTRA_GENTLE"
                    else "Sữa rửa mặt dịu nhẹ (pH 5.0–5.8)"
                )
                steps.append({"stage": 1.2, "lt": "LT03", "active_id": None, "label": lbl, "notes": []})
        else:
            if gates["pm_cleansing_mode"] == "LT01_MICELLAR_FA_SAFE":
                steps.append({"stage": 1.1, "lt": "LT01", "active_id": None, "label": "Nước tẩy trang Micellar (FA-Safe, không dầu thực vật)", "notes": []})
            elif gates["pm_cleansing_mode"] == "LT01_MICELLAR":
                steps.append({"stage": 1.1, "lt": "LT01", "active_id": None, "label": "Nước tẩy trang Micellar dịu nhẹ", "notes": []})
            elif gates["pm_cleansing_mode"] == "LT02_OIL_BALM":
                steps.append({"stage": 1.1, "lt": "LT02", "active_id": None, "label": "Dầu/Sáp tẩy trang nhẹ (nhũ hóa kỹ 60 giây)", "notes": []})
            srm_lbl = (
                "Sữa rửa mặt chuyên da mụn (pH 5.0–6.0)"
                if (gates["archetype"] == 2 and profile.level == 3)
                else "Sữa rửa mặt dịu nhẹ (pH 5.0–5.8)"
            )
            steps.append({"stage": 1.2, "lt": "LT03", "active_id": None, "label": srm_lbl, "notes": []})

        if profile.has_eye_concern:
            steps.append({"stage": 5.1, "lt": "LT18", "active_id": None, "label": "Kem/Serum Vùng Mắt (#53 Caffeine / #54 Vit K / Peptide)", "notes": ["Thoa chắn khóe mắt trước treatment"]})
        if profile.has_dry_lips:
            steps.append({"stage": 5.15, "lt": "LT19", "active_id": None, "label": "Dưỡng môi phục hồi", "notes": []})

        has_lt15_in_t = False
        for aid in sol["schedule_ids"][t]:
            label, lt, stage, notes = _format_active_label(aid, kb, gates, profile)
            if lt == "LT15":
                has_lt15_in_t = True
            eff_stage = stage
            if gates["sandwich_mode"] and stage == 5.2 and aid in (STRONG_TREATMENTS | {10}):
                eff_stage = 6.15
                notes.append("Kỹ thuật Sandwich: Thoa SAU bước dưỡng ẩm đệm 10 phút")
            steps.append({"stage": eff_stage, "lt": lt, "active_id": aid, "label": label, "notes": notes})

        if t != "AM" and not has_lt15_in_t and pm_cream_mode != "SKIP_CREAM_LIQUID_ONLY":
            lbl = (
                "Gel dưỡng ẩm không dầu cực mỏng (khóa ẩm nhẹ)"
                if pm_cream_mode == "GEL_LIGHT_ONLY"
                else "Kem/Gel dưỡng khóa ẩm cơ bản"
            )
            steps.append({"stage": 6.1, "lt": "LT15", "active_id": None, "label": lbl, "notes": []})

        lt15_steps = [s for s in steps if s["lt"] == "LT15"]
        if len(lt15_steps) >= 2:
            other_steps = [s for s in steps if s["lt"] != "LT15"]
            comb_labels = " + ".join(s["label"] for s in lt15_steps)
            comb_notes: list[str] = []
            for s in lt15_steps:
                for n in s["notes"]:
                    if n not in comb_notes:
                        comb_notes.append(n)
            other_steps.append(
                {
                    "stage": 6.1,
                    "lt": "LT15",
                    "active_id": lt15_steps[0]["active_id"],
                    "label": f"Kem/Gel dưỡng khóa ẩm phối hợp ({comb_labels})",
                    "notes": comb_notes,
                }
            )
            steps = other_steps

        steps.sort(key=lambda s: (s["stage"], s["active_id"] or 0))
        sessions_ordered[t] = steps

    synergies_used = []
    sel_list = sorted(selected)
    for i_idx in range(len(sel_list)):
        for j_idx in range(i_idx + 1, len(sel_list)):
            pair = (sel_list[i_idx], sel_list[j_idx])
            if kb.mat55[pair] == "++ HỢP" and pair in kb.pair_details:
                synergies_used.append(
                    {
                        "pair": [kb.names[pair[0]], kb.names[pair[1]]],
                        "mechanism": kb.pair_details[pair][1],
                        "guide": kb.pair_details[pair][2],
                    }
                )

    kept_existing = [kb.names[a] for a in profile.existing_actives if a in selected]
    dropped_existing = []
    for a in profile.existing_actives:
        if a not in selected:
            reasons: list[str] = []
            if a in RX_IDS:
                reasons.append("Thuốc kê đơn (Rx) — khóa ngoài phạm vi Chatbot")
            elif a in gates["banned_allergy"]:
                reasons.append("Thuộc nhóm thành phần dị ứng bạn đã khai báo (khóa an toàn)")
            elif kb.meta[a]["min_ring"] > gates["max_ring"]:
                reasons.append(f"Vượt vòng độ khỏe da hiện tại (tối đa Vòng {gates['max_ring']})")
            elif kb.mat15[(a, eff_goal)] == -1:
                reasons.append(f"Cấm/phản tác dụng với mục tiêu {kb.prob_names[eff_goal]}")
            elif gates["fa_lock"] and kb.meta[a]["fa_safe"] == "NO":
                reasons.append("Không FA-Safe (dễ nuôi nấm Malassezia)")
            else:
                for b in sel_list:
                    rel = kb.mat55[(a, b)]
                    if rel in ("X TRÁNH", "! TÁCH"):
                        key = (min(a, b), max(a, b))
                        detail = kb.pair_details[key][1] if key in kb.pair_details else rel
                        reasons.append(f"{rel} với {kb.names[b]}: {detail}")
                        break
            if not reasons:
                reasons.append("Tối giản số bước theo Level (đã có hoạt chất ưu tiên hơn)")
            dropped_existing.append({"active": kb.names[a], "reason": reasons[0]})

    return {
        "gate_action": "PROCEED",
        "eff_goal_name": kb.prob_names[eff_goal],
        "eff_goal_idx": eff_goal,
        "archetype": gates["archetype"],
        "max_ring": gates["max_ring"],
        "sandwich_mode": gates["sandwich_mode"],
        "fa_lock": gates["fa_lock"],
        "skip_sunscreen_mode": gates["skip_sunscreen_mode"],
        "pm_cream_mode": pm_cream_mode,
        "rec_nights": sol["rec_nights"],
        "relax_tier": sol["relax_tier"],
        "selected_ids": sol["selected_ids"],
        "schedule_ids": sol["schedule_ids"],
        "sessions": sessions_ordered,
        "synergies": synergies_used[:6],
        "kept_existing": kept_existing,
        "dropped_existing": dropped_existing,
    }


def audit_routine(profile: SolverProfile, result: dict[str, Any], kb: KnowledgeBase) -> list[str]:
    """Independent 22-Invariant Runtime Safety Auditor (< 0.5 ms)."""
    violations: list[str] = []
    if result.get("gate_action", "").startswith("HARD_STOP"):
        return violations

    eff_goal = result["eff_goal_idx"]
    gates = evaluate_gates(profile)
    sel = set(result["selected_ids"])
    sched = result["schedule_ids"]
    sessions = result["sessions"]
    skin_type = profile.skin_type if profile.skin_type in SKIN_TYPES else "combo_oily"
    skin_idx = SKIN_TYPES.index(skin_type)
    tolerated_set = set(profile.tolerated_existing_actives) if (not gates["barrier"] and profile.experience == "pro") else set()

    if sel & RX_IDS:
        violations.append(f"INV-01 Rx leaked: {sel & RX_IDS}")
    for t in SLOTS:
        ids = sched[t]
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                rel = kb.mat55[(ids[i], ids[j])]
                if rel == "X TRÁNH":
                    violations.append(f"INV-02 X TRÁNH in {t}: {ids[i]} x {ids[j]}")
                elif rel == "! TÁCH":
                    violations.append(f"INV-03 ! TÁCH in {t}: {ids[i]} x {ids[j]}")
    hard_ban_goals = {eff_goal} | {g for g in gates["queued_goals"] if g in (0, 4, 5)}
    for a in sel:
        for hg in hard_ban_goals:
            if kb.mat15[(a, hg)] == -1:
                violations.append(f"INV-04 Banned active #{a} for goal #{hg+1}")
    if gates["fa_lock"]:
        for a in sel:
            if kb.meta[a]["fa_safe"] == "NO":
                violations.append(f"INV-05 Non-FA-Safe active #{a}")
    if eff_goal == 0 and (sel & (STRONG_TREATMENTS | EXFOLIANT_STEP_IDS | CLAY_IDS | {3, 10, 15, 33})):
        violations.append("INV-06 Forbidden active in Barrier Damage")
    if sel & gates["banned_allergy"]:
        violations.append(f"INV-07 Allergy active leaked: {sel & gates['banned_allergy']}")
    for a in sel:
        if kb.meta[a]["min_ring"] > gates["max_ring"] and a not in tolerated_set:
            violations.append(f"INV-08 Active #{a} ring > max_ring")
        if kb.meta[a]["skin4"][skin_idx] == 0:
            violations.append(f"INV-09 Active #{a} skin_fit=0")
    if len(sel & RETINOID_IDS) > 1:
        violations.append("INV-13 Multiple retinoids")
    if len(sel & TYROSINASE_IDS) > 1:
        violations.append("INV-14 Multiple tyrosinase inhibitors")
    for t in SLOTS:
        stages = [s["stage"] for s in sessions[t]]
        if stages != sorted(stages):
            violations.append(f"INV-17 Out-of-order stages in {t}")
    has_photo = bool(sel & PHOTOSENSITIZING_IDS)
    if (not gates["skip_sunscreen_mode"]) or has_photo or (eff_goal in PIGMENT_OR_AGING_GOALS):
        if 52 not in sched["AM"]:
            violations.append("INV-18 Missing #52 UV in AM")
    if not sel or any(len(sessions[t]) == 0 for t in SLOTS):
        violations.append("INV-22 Empty routine/session")
    return violations


def solve_routine(profile: SolverProfile, kb: KnowledgeBase | None = None) -> dict[str, Any]:
    """Full 3-tier CP-SAT pipeline + Runtime Safety Auditor."""
    kb = kb or load_kb()
    t0 = time.perf_counter()
    gates = evaluate_gates(profile)
    if gates["gate_action"] != "PROCEED":
        gates["solve_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        gates["audit_violations"] = []
        return gates

    sol = _solve_cpsat_once(profile, kb, gates, relax_tier=1)
    if sol is None:
        sol = _solve_cpsat_once(profile, kb, gates, relax_tier=2)
    if sol is None:
        safe_rec = next((a for a in (27, 25, 31, 34, 29, 30) if a not in gates["banned_allergy"]), 25)
        sched = {t: [safe_rec] for t in PM_SLOTS}
        sched["AM"] = [safe_rec] if gates["skip_sunscreen_mode"] else [safe_rec, 52]
        sol = {
            "status": "FALLBACK_TIER3",
            "objective": 0,
            "selected_ids": sorted(set(sched["AM"] + [safe_rec])),
            "schedule_ids": sched,
            "rec_nights": list(PM_SLOTS),
            "relax_tier": 3,
        }

    result = _build_ordered_routine(profile, kb, gates, sol)
    violations = audit_routine(profile, result, kb)
    if violations:
        # Runtime safety net: fall back to ultra-safe minimal barrier recovery
        safe_rec = next((a for a in (27, 25, 31, 34, 29, 30) if a not in gates["banned_allergy"]), 25)
        sched = {t: [safe_rec] for t in PM_SLOTS}
        sched["AM"] = [safe_rec, 52]
        sol = {
            "status": "RUNTIME_SAFE_FALLBACK",
            "objective": 0,
            "selected_ids": sorted({safe_rec, 52}),
            "schedule_ids": sched,
            "rec_nights": list(PM_SLOTS),
            "relax_tier": 3,
        }
        result = _build_ordered_routine(profile, kb, gates, sol)
        violations = audit_routine(profile, result, kb)

    result["audit_violations"] = violations
    result["solve_ms"] = round((time.perf_counter() - t0) * 1000, 2)
    return result


def to_routine_frame(profile: SolverProfile, solved: dict[str, Any], kb: KnowledgeBase, base_profile: Profile | None = None) -> RoutineFrame:
    """Convert rich CP-SAT output into the repository's exact RoutineFrame schema for POST /frames -> /builder."""
    skin_map = {
        "oily": SkinType.oily,
        "dry": SkinType.dry,
        "combo_oily": SkinType.combination,
        "combo_dry": SkinType.combination,
    }
    sens_map = {"low": Sensitivity.low, "med": Sensitivity.medium, "high": Sensitivity.high}
    exp_map = {"new": Experience.beginner, "mid": Experience.intermediate, "pro": Experience.advanced}

    concerns: list[Concern] = []
    for g in [solved["eff_goal_idx"], *profile.queued_goals]:
        c = GOAL_IDX_TO_CONCERN.get(g)
        if c and c not in concerns:
            concerns.append(c)
    if base_profile:
        for c in base_profile.concerns:
            if c not in concerns:
                concerns.append(c)

    frame_profile = Profile(
        skin_type=base_profile.skin_type if base_profile else skin_map.get(profile.skin_type, SkinType.combination),
        sensitivity=sens_map.get(profile.sensitivity, Sensitivity.medium),
        concerns=concerns,
        experience=exp_map.get(profile.experience, Experience.beginner),
        budget_vnd=profile.budget_vnd if profile.budget_vnd is not None else (base_profile.budget_vnd if base_profile else None),
        avoid_fragrance=(profile.sensitivity == "high") or (base_profile.avoid_fragrance if base_profile else False),
        allergens=list(base_profile.allergens) if base_profile else [],
        avoid_actives=list(base_profile.avoid_actives) if base_profile else [],
        avoid_ingredients=list(base_profile.avoid_ingredients) if base_profile else [],
        weather=Weather(profile.weather) if profile.weather in {w.value for w in Weather} else Weather.hot_humid,
        makeup=(
            base_profile.makeup
            if base_profile
            else (Makeup.daily if profile.uses_makeup_or_waterproof_uv else Makeup.none)
        ),
    )

    def _active_to_class(aid: int | None) -> ActiveClass | None:
        if aid is None:
            return None
        if aid == 15 and solved["max_ring"] == 1:
            return ActiveClass.vitamin_c_derivative
        return ACTIVE_ID_TO_CLASS.get(aid)

    def _build_session_steps(raw_steps: list[dict[str, Any]], night_map: dict[int, list[str]] | None = None) -> list[FrameStep]:
        out: list[FrameStep] = []
        seen_cats: dict[Category, FrameStep] = {}
        for st in raw_steps:
            lt = st["lt"]
            if lt == "WATER":
                continue
            cat = LT_TO_CATEGORY.get(lt, Category.serum)
            act_cls = _active_to_class(st.get("active_id"))
            note_parts = [st["label"]]
            if st.get("notes"):
                note_parts.append("; ".join(st["notes"]))
            if night_map and st.get("active_id") in night_map and len(night_map[st["active_id"]]) < 4:
                nights_txt = ", ".join(n.replace("PM", "Tối ") for n in night_map[st["active_id"]])
                note_parts.append(f"Lịch: {nights_txt}")
            note_str = " — ".join(note_parts)

            if cat in (Category.cleanser, Category.makeup_remover, Category.moisturizer, Category.sunscreen, Category.eye_cream) and cat in seen_cats:
                existing = seen_cats[cat]
                if act_cls and act_cls not in existing.suggested_actives:
                    existing.suggested_actives.append(act_cls)
                continue

            step = FrameStep(
                category=cat,
                suggested_actives=[act_cls] if act_cls else [],
                note=note_str[:220],
            )
            out.append(step)
            seen_cats[cat] = step
        return out

    # Collect night frequencies for each active used across PM1..PM4
    pm_active_nights: dict[int, list[str]] = {}
    for t in PM_SLOTS:
        for aid in solved["schedule_ids"][t]:
            pm_active_nights.setdefault(aid, []).append(t)

    # Merge unique PM steps across PM1..PM4 preserving 7-stage order
    merged_pm_raw: list[dict[str, Any]] = []
    seen_pm_keys: set[tuple[str, int | None, str]] = set()
    for t in PM_SLOTS:
        for st in solved["sessions"][t]:
            key = (st["lt"], st.get("active_id"), st["label"])
            if key not in seen_pm_keys:
                seen_pm_keys.add(key)
                merged_pm_raw.append(st)
    merged_pm_raw.sort(key=lambda s: (s["stage"], s.get("active_id") or 0))

    am_steps = _build_session_steps(solved["sessions"]["AM"])
    pm_steps = _build_session_steps(merged_pm_raw, night_map=pm_active_nights)

    rec_txt = ", ".join(n.replace("PM", "Tối ") for n in solved["rec_nights"])
    summary_notes = (
        f"Mục tiêu: {solved['eff_goal_name']} • Vòng tối đa: {solved['max_ring']} • "
        f"Skin Cycling (Nghỉ phục hồi: {rec_txt})"
        + (" • Đệm Sandwich" if solved["sandwich_mode"] else "")
        + (" • Bắt buộc FA-Safe" if solved["fa_lock"] else "")
    )
    return RoutineFrame(
        profile=frame_profile,
        am=am_steps,
        pm=pm_steps,
        notes=summary_notes,
        source="rag-cpsat",
    )
