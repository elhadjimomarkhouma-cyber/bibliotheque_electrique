"""Recherche floue (tolérante aux fautes de frappe et à la casse)."""
from __future__ import annotations

from rapidfuzz import fuzz


def _texte(item: dict) -> str:
    champs = ("fabricant", "reference", "categorie", "description")
    return " ".join(str(item.get(c, "")) for c in champs).lower()


def rechercher(requete: str, items: list[dict], seuil: int = 70) -> list[dict]:
    """Renvoie les items triés par pertinence (score >= seuil)."""
    requete = requete.strip().lower()
    if not requete:
        return items
    scores = []
    for it in items:
        score = fuzz.partial_token_set_ratio(requete, _texte(it))
        if score >= seuil:
            scores.append((score, it))
    scores.sort(key=lambda t: t[0], reverse=True)
    return [it for _, it in scores]
