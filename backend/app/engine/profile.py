from app.engine.models import QuizAnswers, SkinProfile
from app.engine.rules import load_rules


def build_profile(a: QuizAnswers) -> SkinProfile:
    rules = load_rules()
    skin_type, inferred = a.skin_type, False
    if skin_type == "unsure":
        inferred = True
        c = set(a.concerns)
        if c & {"oiliness", "acne", "blackheads"}:
            skin_type = "combination"
        elif "dehydration" in c:
            skin_type = "dry"
        else:
            skin_type = "normal"

    avoid_tags = [rules["avoid_tags"][x] for x in a.avoid if x in rules["avoid_tags"]]
    avoid_tokens = [t for x in a.avoid for t in rules["avoid_tokens"].get(x, [])]
    avoid_tokens += [s.strip().lower() for s in a.avoid_other if s.strip()]

    style = "neutral" if a.style == "no_preference" else a.style
    experienced = bool(set(a.experience) - {"none", "vitamin_c"})
    climate = {"outdoor": "humid", "indoor_ac": "dry", "mixed": "mixed"}[a.environment]
    needs_oil = a.makeup == "makeup" or (style == "korean" and a.makeup == "sunscreen_only")

    return SkinProfile(
        skin_type=skin_type,
        skin_type_inferred=inferred,
        concerns=list(dict.fromkeys(a.concerns)),
        sensitivity=a.sensitivity,
        sensitive_mode=a.sensitivity == "high",
        avoid_tags=avoid_tags,
        avoid_tokens=avoid_tokens,
        experienced=experienced,
        experience=a.experience,
        budget=a.budget,
        routine_size=a.routine_size,
        needs_cleansing_oil=needs_oil,
        climate=climate,
        style=style,
    )
