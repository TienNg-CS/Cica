def tokens(product: dict) -> set[str]:
    """Nhóm hoạt chất + tên INCI viết thường của sản phẩm."""
    out = set()
    for ing in product.get("ingredient_list", []):
        out.add(ing["inci_name"].lower())
        if ing.get("group"):
            out.add(ing["group"])
    return out


def conflicts_with(candidate: dict, chosen: list[dict], rules: dict) -> bool:
    """Sản phẩm không rửa trôi không được xung đột với những sản phẩm đã chọn cùng buổi."""
    rinse = set(rules["rinse_off_categories"])
    if candidate["category"] in rinse:
        return False
    ct = tokens(candidate)
    for other in chosen:
        if other["category"] in rinse:
            continue
        ot = tokens(other)
        for a, b in rules["conflicts"]:
            if (a in ct and b in ot) or (b in ct and a in ot):
                return True
        if any(g in ct and g in ot for g in rules["unique_group_per_period"]):
            return True
    return False
