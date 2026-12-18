"""The AI advisor's reference tables for the 55 actives (backend/app/ai/data/).

`load_kb()` reads the 55x55 interaction matrix, the details of each pair, the 55 actives x 15 skin
problems matrix and the metadata of each active. The chat, RAG, follow-ups and product search read
it. (It used to live in the CP-SAT routine solver, which was removed: routines are built and scored
in the Routine builder.)
"""

from __future__ import annotations

import csv
import functools
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..models import ActiveClass
from ..scoring.table import TABLE_ID_TO_CLASS

DATA_DIR = Path(__file__).resolve().parent / "data"
P_55X55 = DATA_DIR / "ma_tran_tuong_khac_55x55_fixed.csv"
P_PAIRS = DATA_DIR / "chi_tiet_cap_tuong_tac_fixed.csv"
P_55X15 = DATA_DIR / "ma_tran_55x15_numeric.csv"
P_META = DATA_DIR / "metadata_55_hoat_chat.csv"

# Table id (#1-#55) -> active class: the one mapping in scoring/table.py.
ACTIVE_ID_TO_CLASS: dict[int, ActiveClass] = TABLE_ID_TO_CLASS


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
