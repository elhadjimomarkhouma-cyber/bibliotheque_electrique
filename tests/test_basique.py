import pytest
from pydantic import ValidationError

from app.models import construire
from app.search import rechercher


def test_moteur_valide():
    m = construire("Moteur asynchrone", {"reference": "X", "fabricant": "Y", "puissance_kw": 2.2})
    assert m.categorie == "Moteur asynchrone"


def test_tension_negative_refusee():
    with pytest.raises(ValidationError):
        construire("Disjoncteur", {"reference": "X", "fabricant": "Y",
                                    "pouvoir_de_coupure_ka": 6, "tension_v": -5})


def test_recherche_floue():
    items = [{"fabricant": "Schneider Electric", "reference": "LC1D09M7", "categorie": "Contacteur"}]
    assert rechercher("schneider lc1d", items)
    assert rechercher("schnieder lc1d", items)
