"""The AI advisor's 55-active table (#1 ... #55), as active classes.

One mapping for everyone: the scorer reads the interaction matrix through it, the AI solver and
product search use it to turn table ids into the classes the builder and catalog know.
"""

import csv
import re
from pathlib import Path

from ..models import ActiveClass

DATA_DIR = Path(__file__).resolve().parents[1] / "ai" / "data"
INTERACTIONS_CSV = DATA_DIR / "chi_tiet_cap_tuong_tac_fixed.csv"

TABLE_ID_TO_CLASS: dict[int, ActiveClass] = {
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


def table_id(label: str) -> int:
    """'#8 AHA Glycolic' -> 8."""
    m = re.match(r"\s*#(\d+)", label)
    if not m:
        raise ValueError(f"Not a table active: {label!r}")
    return int(m.group(1))


def interaction_rows() -> list[dict[str, str]]:
    """The 55x55 interaction matrix of the AI advisor, one row per pair (same file the AI reads)."""
    with open(INTERACTIONS_CSV, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))
