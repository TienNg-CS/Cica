from app.engine.conflicts import conflicts_with
from app.engine.models import SkinProfile
from app.engine.rules import load_rules
from app.engine.scoring import rejection, score

PUBLIC_FIELDS = ["id", "name", "brand", "category", "price_vnd", "size_ml", "style", "texture",
                 "spf", "pa", "buy_url", "image_url", "strength"]


def _compatible_tod(p: dict, period: str) -> bool:
    tod = p.get("time_of_day", "both")
    if period == "both":
        return tod == "both"
    if period == "am":
        return tod in ("am", "both")
    return tod in ("pm", "both")  # pm, weekly


def _budget_levels(profile: SkinProfile, rules: dict) -> list[str]:
    order = rules["budget_relax_order"]
    if profile.budget in order:
        return order[order.index(profile.budget):]
    return [profile.budget]


def _pick(profile, rules, products, category, period, chosen, state):
    """Chọn sản phẩm tốt nhất cho một bước. Trả về (product, reasons, flags) hoặc None."""
    reuse_ok = category == "moisturizer"
    used_ids = {p["id"] for ps in chosen.values() for p in ps if p["category"] == category}
    check = {"both": ["am", "pm"], "am": ["am"], "pm": ["pm"], "weekly": ["pm"]}[period]
    min_score = rules["min_score"].get(category, -999)
    w = rules["weights"]["budget"]

    levels = _budget_levels(profile, rules)
    for i, level in enumerate(levels):
        cap = rules["budget_caps"].get(level)
        ranked = []
        for p in products:
            if p["category"] != category or not _compatible_tod(p, period):
                continue
            if not reuse_ok and p["id"] in used_ids:
                continue
            if cap is not None and p["price_vnd"] > cap:
                continue
            if rejection(p, profile, rules, "am" if period == "am" else "pm" if period in ("pm", "weekly") else "both", state):
                continue
            # chuẩn "both": áp luật buổi sáng và buổi tối đều được
            if period == "both" and (rejection(p, profile, rules, "am", state) or rejection(p, profile, rules, "pm", state)):
                continue
            conflict = any(conflicts_with(p, chosen[c], rules) for c in check)
            if conflict and period != "weekly":
                continue
            s, reasons = score(p, profile, rules)
            if cap is not None and rules["budget_floor"].get(level, 0) <= p["price_vnd"]:
                s += w
            if s < min_score:
                continue
            ranked.append((s, p["price_vnd"], p, reasons, conflict))
        if ranked:
            ranked.sort(key=lambda x: (-x[0], x[1]))
            _, _, p, reasons, conflict = ranked[0]
            return p, reasons, {"conflict": conflict, "relaxed_budget": i > 0}
    return None


def build_routine(profile: SkinProfile, products: list[dict], data_source: str = "sample") -> dict:
    rules = load_rules()
    state = {"strong_count": 0}
    chosen = {"am": [], "pm": []}
    picks = []  # (category, period, product, reasons, flags)
    notes = []

    slots = [("sunscreen", "am"), ("cleanser", "both"), ("moisturizer", "am"), ("moisturizer", "pm")]
    if profile.oil_cleanser == "nightly":
        slots.append(("oil_cleanser", "pm"))
    elif profile.oil_cleanser == "on_makeup_days":
        slots.append(("oil_cleanser", "weekly"))
    n_extra = rules["extras_count"][profile.routine_size]
    extras = [tuple(x.split(":")) for x in rules["extras_order"][profile.style][:n_extra]]
    core = set(slots)
    slots += extras

    for category, period in slots:
        res = _pick(profile, rules, products, category, period, chosen, state)
        if not res:
            if (category, period) in core:
                notes.append(f"Chưa có sản phẩm phù hợp cho bước: {rules['step_labels'][category]}.")
            continue
        p, reasons, flags = res
        picks.append((category, period, p, reasons, flags))
        for c in {"both": ["am", "pm"], "am": ["am"], "pm": ["pm"], "weekly": ["pm"]}[period]:
            if period != "weekly":
                chosen[c].append(p)
        if period == "weekly":
            chosen.setdefault("weekly", []).append(p)
        if p.get("strength") == "strong":
            state["strong_count"] += 1

    order = {c: i for i, c in enumerate(rules["step_order"])}

    def entry(category, period, p, reasons, flags):
        note = []
        if p.get("strength") == "strong":
            note.append(rules["notes"]["strong"])
        if period == "weekly":
            note.append(rules["notes"]["makeup_days"] if category == "oil_cleanser" else rules["notes"]["weekly"])
            if flags["conflict"]:
                note.append(rules["notes"]["alternate_night"])
        if flags["relaxed_budget"]:
            note.append("Giá cao hơn mức ngân sách bạn chọn vì chưa có lựa chọn phù hợp trong tầm giá.")
        return {
            "step": category,
            "label": rules["step_labels"][category],
            "product": {k: p.get(k) for k in PUBLIC_FIELDS},
            "reasons": reasons,
            "note": " ".join(note) or None,
        }

    def period_steps(*periods):
        rows = [x for x in picks if x[1] in periods]
        rows.sort(key=lambda x: order[x[0]])
        return [entry(*x) for x in rows]

    unique = {x[2]["id"]: x[2]["price_vnd"] for x in picks}
    return {
        "data_source": data_source,
        "profile": profile.model_dump(),
        "am": period_steps("am", "both"),
        "pm": period_steps("pm", "both"),
        "weekly": period_steps("weekly"),
        "total_price_vnd": sum(unique.values()),
        "notes": notes,
        "warnings": rules["warnings"],
    }
