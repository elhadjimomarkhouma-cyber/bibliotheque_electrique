from app.selector import Besoin, selectionner, guide_demarrage


def comp(res, repere):
    return next(c["ref"] for c in res[0]["composants"] if c["repere"].startswith(repere))


def test_ex1_ligne1_schneider_230v_combinee():
    res, _, _ = selectionner(Besoin(7.5, 230, "DOL", 1, "normal", "combinee", 50, 1, "Schneider"))
    assert comp(res, "Q1") == "NS100H STR22ME" and comp(res, "KM") == "LC1-D32"


def test_ex1_ligne2_schneider_inverseur():
    res, _, _ = selectionner(Besoin(5.5, 400, "DOL", 2, "normal", "separee", 20, 1, "Schneider"))
    assert comp(res, "Q1") == "NS100N-MA" and comp(res, "KM") == "LC2-D12" and comp(res, "F1") == "LR2-D13 16"


def test_ex1_ligne3_abb_difficile_40ka_prend_table_50ka():
    res, _, _ = selectionner(Besoin(5.5, 400, "DOL", 2, "difficile", "separee", 40, 2, "ABB"))
    assert comp(res, "Q1") == "T2S160 MF 12.5" and comp(res, "F1") == "TA450SU60"


def test_exemple_du_guide_abb_etoile_triangle_200kw():
    res, _, _ = selectionner(Besoin(200, 400, "YD", 1, "normal", "separee", 50, 2, "ABB"))
    assert comp(res, "Q1") == "T5S630 PR221-I In630" and comp(res, "KM") == "A210 / A210 / A185"
    assert "201,5" in res[0]["composants"][2]["detail"]  # Ie/√3 ≈ 202 A dans le guide


def test_icc_trop_elevee():
    res, _, msgs = selectionner(Besoin(5.5, 400, "DOL", 1, "normal", "separee", 90, 1, "ABB"))
    assert not res and msgs


def test_guide_demarrage_couplage():
    assert guide_demarrage(4, "230/400", 400, "Tapis / convoyeur")["couplage"].startswith("étoile")
    assert guide_demarrage(15, "400/690", 400, "Grue / levage")["couplage"].startswith("triangle")
