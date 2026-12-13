"""Stress-test the routine scorer on the real catalog.

Builds thousands of sensible routines for many skin profiles and reports how often each issue
fires. A "minimal" routine (gentle cleanser, gentle moisturizer, sunscreen) should raise no
warning at all, so any warning there is a false alarm worth a look. Also checks that swapping a
gentle moisturizer for a similar one moves the score only a little.

    python -m scripts.audit_scorer            # from backend/
    python -m scripts.audit_scorer --n 3000
"""

import argparse
import collections
import random
import statistics

from app.models import Profile, Routine
from app.repository import load_seed
from app.scoring import analyze, score

CONCERNS = ["acne", "dark_spots", "aging", "dehydration", "redness", "pores", "dullness", "oiliness"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--n", type=int, default=1500, help="routines per kind")
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()
    rng = random.Random(args.seed)

    products = {p.id: p for p in load_seed()}
    by_cat: dict[str, list[str]] = collections.defaultdict(list)
    for p in products.values():
        by_cat[p.category.value].append(p.id)

    def gentle(pid: str) -> bool:
        return analyze(products[pid]).irritation_load() < 1

    def pick(cat: str, only_gentle: bool = False) -> str:
        return rng.choice([i for i in by_cat[cat] if not only_gentle or gentle(i)])

    profiles = [
        Profile(skin_type=st, sensitivity=sens, experience=exp, concerns=rng.sample(CONCERNS, 2))
        for st in ("oily", "dry", "combination", "normal")
        for sens in ("low", "medium", "high")
        for exp in ("beginner", "intermediate", "advanced")
    ]

    def minimal() -> Routine:
        c, m, s = pick("cleanser", True), pick("moisturizer", True), pick("sunscreen")
        return Routine(am=[c, m, s], pm=[c, m])

    def basic() -> Routine:
        c, m = pick("cleanser", True), pick("moisturizer", True)
        return Routine(am=[c, pick("serum"), m, pick("sunscreen")], pm=[c, pick("treatment"), m])

    false_alarms = 0
    for kind, make in (("minimal", minimal), ("basic", basic)):
        totals, codes = [], collections.Counter()
        for _ in range(args.n):
            result = score(rng.choice(profiles), make(), products)
            totals.append(result.total)
            found = {(i.severity, i.code) for i in result.issues if i.severity != "info"}
            codes.update(found)
            if kind == "minimal" and found:
                false_alarms += 1
        q = statistics.quantiles(totals, n=10)
        print(f"\n== {kind}: mean {statistics.mean(totals):.1f}  p10 {q[0]:.0f}  median {statistics.median(totals):.0f}  p90 {q[-1]:.0f}")
        for (severity, code), n in codes.most_common(12):
            print(f"   {n / args.n * 100:5.1f}%  {severity:7} {code}")

    moist = [p for p in products.values() if p.category.value == "moisturizer" and gentle(p.id)]
    deltas = []
    for _ in range(min(args.n, 800)):
        r, profile = minimal(), rng.choice(profiles)
        m = r.am[1]
        alt = rng.choice([p for p in moist if p.texture == products[m].texture and p.id != m] or moist)
        swapped = Routine(am=[alt.id if x == m else x for x in r.am], pm=[alt.id if x == m else x for x in r.pm])
        deltas.append(abs(score(profile, swapped, products).total - score(profile, r, products).total))
    print(f"\n== swap a gentle moisturizer for a similar one: |change| mean {statistics.mean(deltas):.1f}, max {max(deltas)}")
    print(f"== minimal routines with a warning (false alarms): {false_alarms}/{args.n}")


if __name__ == "__main__":
    main()
