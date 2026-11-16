from app.engine.conflicts import tokens
from app.engine.models import SkinProfile


def pa_pluses(pa: str | None) -> int:
    return (pa or "").count("+")


def rejection(p: dict, profile: SkinProfile, rules: dict, period: str, state: dict) -> str | None:
    """Lọc cứng. Trả về lý do loại, hoặc None nếu sản phẩm hợp lệ."""
    tk = tokens(p)
    for tag in profile.avoid_tags:
        if p.get(tag):
            return f"tránh {tag}"
    raw = (p.get("ingredients_raw") or "").lower()
    for t in profile.avoid_tokens:
        if t in tk or t in raw:
            return f"chứa {t}"
    if profile.sensitive_mode:
        if any(p.get(t) for t in rules["sensitive_block_tags"]):
            return "da nhạy cảm: hương liệu/cồn/tinh dầu"
        if p.get("strength") in rules["sensitive_block_strength"]:
            return "da nhạy cảm: hoạt chất mạnh"

    strong = p.get("strength") == "strong"
    if strong:
        if profile.sensitivity == "medium" and not profile.experienced:
            return "hoạt chất mạnh, da khá nhạy cảm"
        if not profile.experienced and state["strong_count"] >= 1:
            return "người mới: tối đa 1 hoạt chất mạnh"

    if period == "am":
        if any(t in tk for t in rules["pm_only_tokens"]):
            return "chỉ dùng buổi tối"
    elif period in ("pm", "weekly"):
        if any(t in tk for t in rules["am_only_tokens"]):
            return "chỉ dùng buổi sáng"

    if p["category"] == "sunscreen":
        if (p.get("spf") or 0) < rules["min_spf"] or pa_pluses(p.get("pa")) < rules["min_pa_pluses"]:
            return "chống nắng chưa đủ SPF/PA"
    return None


def concern_matches(p: dict, profile: SkinProfile, rules: dict) -> dict[str, list[str]]:
    """concern -> danh sách hoạt chất khớp (rỗng nếu chỉ khớp theo thẻ)."""
    tk = tokens(p)
    out = {}
    for c in profile.concerns:
        actives = [a for a in rules["concern_actives"].get(c, []) if a in tk]
        if actives or c in (p.get("concerns") or []):
            out[c] = actives
    return out


def score(p: dict, profile: SkinProfile, rules: dict) -> tuple[float, list[str]]:
    w = rules["weights"]
    s, reasons = 0.0, []

    for c, actives in concern_matches(p, profile, rules).items():
        s += w["concern"]
        label = rules["concern_labels"][c]
        names = ", ".join(a for a in actives if a not in ("humectant", "soothing"))[:60] or ", ".join(actives)
        reasons.append(f"Hỗ trợ {label}" + (f" (có {names})" if names else ""))

    skin_types = p.get("skin_types") or []
    if profile.skin_type in skin_types:
        s += w["skin_type"]
        reasons.append(f"Phù hợp {rules['skin_type_labels'][profile.skin_type]}")
    if profile.sensitive_mode and "sensitive" in skin_types:
        s += w["sensitive_tag"]
        reasons.append("Có nhãn phù hợp da nhạy cảm")

    tex = p.get("texture")
    humid = profile.climate == "humid" or profile.skin_type == "oily"
    dry = profile.climate == "dry" or profile.skin_type == "dry"
    if (humid and tex in rules["humid_textures"]) or (dry and not humid and tex in rules["dry_textures"]):
        s += w["texture_climate"]
        reasons.append("Kết cấu hợp khí hậu/loại da")

    if profile.style != "neutral" and p.get("style") == profile.style:
        s += w["style"]
        reasons.append(f"Đúng trường phái {rules['style_labels'][profile.style]}")

    if p.get("strength") == "strong" and not profile.experienced:
        s += w["strong_beginner_penalty"]
    if profile.sensitivity == "medium" and p.get("has_fragrance"):
        s += w["fragrance_medium_penalty"]

    if p["category"] == "sunscreen":
        reasons.append(f"SPF {p.get('spf')} {p.get('pa') or ''}".strip())
        if profile.sensitive_mode and p.get("sunscreen_type") == "mineral":
            s += w["mineral_sensitive"]
            reasons.append("Chống nắng vật lý, dịu nhẹ")
    if profile.sensitive_mode:
        reasons.append("Không hương liệu/cồn/tinh dầu")
    return s, reasons
