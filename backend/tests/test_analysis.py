from app.models import ActiveClass as A
from app.scoring import analyze
from app.scoring.kb import fold_vietnamese, normalize_inci

from .conftest import make_product


def test_normalize_inci_drops_common_names():
    assert normalize_inci("Cocos Nucifera (Coconut) Oil") == "cocos nucifera oil"
    assert normalize_inci("  Retinol ") == "retinol"


def test_detects_actives_from_inci():
    p = make_product("x", "serum", ["Aqua", "Niacinamide", "Salicylic Acid", "Sodium Hyaluronate", "Retinol"])
    assert {A.niacinamide, A.bha, A.hyaluronic_acid, A.retinoid} <= analyze(p).active_classes


def test_vitamin_c_derivatives_are_not_l_ascorbic_acid():
    derivative = analyze(make_product("d", "serum", ["Water", "3-O-Ethyl Ascorbic Acid"]))
    pure = analyze(make_product("p", "serum", ["Water", "Ascorbic Acid"]))
    assert A.vitamin_c_derivative in derivative.actives and A.vitamin_c not in derivative.actives
    assert A.vitamin_c in pure.actives


def test_fatty_alcohols_are_not_drying_alcohols():
    fatty = analyze(make_product("f", "moisturizer", ["Aqua", "Cetearyl Alcohol", "Cetyl Alcohol"]))
    drying = analyze(make_product("d", "sunscreen", ["Aqua", "Alcohol Denat."]))
    assert not fatty.drying_alcohol
    assert drying.drying_alcohol


def test_drying_alcohol_low_in_the_list_is_ignored():
    filler = [f"Ingredient {i}" for i in range(12)]
    p = analyze(make_product("x", "serum", ["Aqua", *filler, "Alcohol"]))
    assert not p.drying_alcohol


def test_irritant_flags():
    p = analyze(make_product("x", "moisturizer", [
        "Aqua", "Parfum", "Melaleuca Alternifolia (Tea Tree) Leaf Oil", "Isopropyl Myristate", "Sodium Lauryl Sulfate",
    ]))
    assert p.fragrance
    assert p.essential_oils
    assert p.comedogenic
    assert p.harsh_surfactants


def test_tea_tree_water_is_not_an_essential_oil():
    p = analyze(make_product("x", "toner", ["Melaleuca Alternifolia (Tea Tree) Leaf Water"]))
    assert not p.essential_oils


def test_declared_percent_raises_irritation_points():
    weak = analyze(make_product("w", "serum", ["Aqua", "Niacinamide"], actives=[{"name": "niacinamide", "percent": 5}]))
    strong = analyze(make_product("s", "serum", ["Aqua", "Niacinamide"], actives=[{"name": "niacinamide", "percent": 10}]))
    assert weak.actives[A.niacinamide] == 0
    assert strong.actives[A.niacinamide] == 1


def test_declared_active_missing_from_inci_is_kept():
    p = analyze(make_product("x", "treatment", ["Water"], actives=[{"name": "benzoyl_peroxide", "percent": 2.5}]))
    assert A.benzoyl_peroxide in p.actives


def test_rinse_off_halves_irritation_load():
    leave_on = analyze(make_product("a", "serum", ["Water", "Salicylic Acid"]))
    rinse_off = analyze(make_product("b", "cleanser", ["Water", "Salicylic Acid"]))
    assert rinse_off.irritation_load() == leave_on.irritation_load() / 2


def test_fold_vietnamese():
    assert fold_vietnamese("Gel Bí Đao  rửa mặt") == "gel bi dao rua mat"


# ---- full catalog: strengths on the label, traces below the 1% line, new actives


def test_strength_written_on_the_label_is_read():
    p = analyze(make_product("c", "serum", ["Water", "Ethoxydiglycol", "L Ascorbic Acid 15.0%", "Phenoxyethanol"]))
    assert p.actives[A.vitamin_c] == 3  # L-AA, raised for 15%
    assert normalize_inci("Retinal 300ppm") == "retinal"


def test_acid_below_the_one_percent_line_is_only_a_trace():
    p = analyze(make_product("m", "makeup_remover", ["Aqua", "Hexylene Glycol", "Glycerin", "Phenoxyethanol", "Lactic Acid"]))
    assert A.aha not in p.actives
    assert p.trace_actives[A.aha] == ["Lactic Acid"]


def test_retinoids_and_bha_count_even_below_the_line():
    # Retinol works at 0.1-1% and salicylic acid at 0.5-2%, often listed after the preservative.
    p = analyze(make_product("r", "serum", ["Aqua", "Glycerin", "Squalane", "Phenoxyethanol", "Retinol", "Salicylic Acid"]))
    assert {A.retinoid, A.bha} <= p.active_classes


def test_unordered_label_has_no_one_percent_line():
    p = analyze(make_product("g", "treatment", ["Deionized Water", "Carbomer", "Glycolic Acid", "Sodium Hydroxide", "Potassium Sorbate"]))
    assert A.aha in p.actives


def test_declared_active_below_the_line_still_counts():
    p = analyze(make_product("s", "serum", ["Aqua", "Glycerin", "Squalane", "Phenoxyethanol", "Glycolic Acid"], actives=[{"name": "aha", "percent": 7}]))
    assert A.aha in p.actives and not p.trace_actives


def test_supporting_actives_count_wherever_they_are():
    p = analyze(make_product("n", "serum", ["Aqua", "Glycerin", "Squalane", "Phenoxyethanol", "Niacinamide", "Panthenol"]))
    assert {A.niacinamide, A.panthenol} <= p.active_classes


def test_new_actives_from_the_full_catalog():
    p = analyze(make_product("x", "treatment", ["Sulfur", "Bakuchiol", "Kojic Acid", "Isobutylamido Thiazolyl Resorcinol", "Glutathione"]))
    assert {A.sulfur, A.bakuchiol, A.kojic_acid, A.thiamidol, A.glutathione} <= p.active_classes
    # Sulfates are not sulfur.
    assert A.sulfur not in analyze(make_product("y", "cleanser", ["Sodium Laureth Sulfate"])).actives


def test_vitamin_c_far_down_a_long_label_is_a_trace():
    filler = [f"Filler {i}" for i in range(30)]
    p = analyze(make_product("s", "sunscreen", ["Water", *filler, "Ascorbic Acid", *filler]))
    assert A.vitamin_c not in p.actives and A.vitamin_c in p.trace_actives


# ---- classes from the AI advisor's 55-active table


def test_actives_from_the_55_active_table_are_detected():
    p = analyze(make_product("x", "serum", [
        "Aqua", "Ubiquinone", "2-Mercaptonicotinoyl Glycine", "Isopropyl Methylphenol", "Hypochlorous Acid",
        "Nicotinamide Mononucleotide", "Hydrogenated Lecithin", "Phytonadione",
    ]))
    assert {A.coq10, A.melasyl, A.ipmp, A.hocl, A.nad_nmn, A.liposome, A.vitamin_k} <= p.active_classes
    # Not to be confused with niacinamide.
    assert A.niacinamide not in p.active_classes


def test_clay_uv_filters_and_oils_only_count_in_a_real_amount():
    mask = analyze(make_product("m", "moisturizer", ["Kaolin", "Bentonite", "Aqua"], name="Clay Mask"))
    tinted = analyze(make_product("t", "moisturizer", ["Aqua", "Glycerin", "Titanium Dioxide"], name="Tone Up Cream"))
    spf = analyze(make_product("s", "moisturizer", ["Aqua", "Zinc Oxide", "Glycerin"], name="Day Cream SPF 30"))
    oil = analyze(make_product("o", "moisturizer", ["Simmondsia Chinensis (Jojoba) Seed Oil", "Squalane"], texture="oil"))
    serum = analyze(make_product("e", "serum", ["Aqua", "Glycerin", "Niacinamide", "Rosa Canina Fruit Oil"]))
    assert A.clay in mask.actives and A.plant_oil in oil.actives and A.uv_filter in spf.actives
    assert A.uv_filter not in tinted.actives and A.plant_oil not in serum.actives


def test_patches_and_peeling_gels_are_told_by_name():
    patch = analyze(make_product("p", "treatment", ["Cellulose Gum", "Polyisobutylene"], name="Acne Pimple Master Patch"))
    gel = analyze(make_product("g", "treatment", ["Aqua", "Cellulose"], name="Apricot Peeling Gel"))
    assert A.hydrocolloid in patch.actives and A.peeling_gel in gel.actives and not gel.peel


def test_liposome_makes_a_retinoid_gentler():
    plain = analyze(make_product("r", "serum", ["Aqua", "Retinol", "Glycerin"]))
    lipo = analyze(make_product("l", "serum", ["Aqua", "Retinol", "Hydrogenated Lecithin"]))
    assert lipo.actives[A.retinoid] == plain.actives[A.retinoid] - 1


def test_remaining_table_actives_are_detected():
    p = analyze(make_product("x", "serum", [
        "Aqua", "Ferulic Acid", "Phenylethyl Resorcinol", "Acetyl Glucosamine", "Ectoin", "Snail Secretion Filtrate",
        "Propolis Extract", "Houttuynia Cordata Extract", "Galactomyces Ferment Filtrate", "Papain", "Hydrolyzed Sponge",
        "Sodium DNA", "Exosomes", "Caffeine", "Hydrolyzed Collagen", "Squalane", "Urea",
    ]))
    assert {
        A.ferulic, A.symwhite, A.nag_astaxanthin, A.ectoin, A.snail, A.propolis_green_tea, A.tea_tree_heartleaf,
        A.ferment, A.enzyme, A.spicule, A.pdrn, A.exosome, A.caffeine, A.collagen, A.squalane, A.urea_nmf,
    } <= p.active_classes
    # A preservative is not the moisturizing urea.
    assert A.urea_nmf not in analyze(make_product("y", "moisturizer", ["Aqua", "Diazolidinyl Urea"])).active_classes


def test_cached_analysis_follows_the_product_and_cannot_be_corrupted():
    from tests.conftest import make_product

    plain = make_product("cache-x", "serum", ["Aqua", "Glycerin"])
    first = analyze(plain)
    first.actives["retinoid"] = 9  # a caller changing its copy must not change the cache
    assert analyze(plain).actives == {}
    # Same id with a new INCI list (catalog updated) is analysed afresh.
    updated = make_product("cache-x", "serum", ["Aqua", "Retinol"])
    assert analyze(updated).active_classes == {"retinoid"}
    assert analyze(updated).product is updated
