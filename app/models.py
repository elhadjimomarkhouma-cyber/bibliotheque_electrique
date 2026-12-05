"""Modèles Pydantic : un modèle de base + des modèles spécialisés par catégorie."""
from __future__ import annotations

from typing import Literal, Optional, Type

from pydantic import BaseModel, Field


class EquipementElectrique(BaseModel):
    """Attributs communs à tous les appareils."""

    categorie: str
    reference: str = Field(min_length=1)
    fabricant: str = Field(min_length=1)
    description: str = ""
    tension_v: Optional[float] = Field(default=None, gt=0, description="Tension nominale (V)")
    courant_a: Optional[float] = Field(default=None, gt=0, description="Courant nominal (A)")

    def specifiques(self) -> dict:
        """Champs propres à la sous-classe (stockés en JSON en base)."""
        communs = set(EquipementElectrique.model_fields)
        return {
            k: v for k, v in self.model_dump().items() if k not in communs and v is not None
        }


class MoteurAsynchrone(EquipementElectrique):
    categorie: Literal["Moteur asynchrone"] = "Moteur asynchrone"
    puissance_kw: float = Field(gt=0)
    vitesse_tr_min: Optional[int] = Field(default=None, gt=0)
    nb_poles: Optional[int] = Field(default=None, gt=0)
    couplage: Optional[Literal["Y", "D", "Y/D"]] = None
    cos_phi: Optional[float] = Field(default=None, gt=0, le=1)
    rendement_pct: Optional[float] = Field(default=None, gt=0, le=100)
    classe_rendement: Optional[str] = None  # IE1..IE4
    indice_protection: Optional[str] = None  # ex: IP55


class Disjoncteur(EquipementElectrique):
    categorie: Literal["Disjoncteur"] = "Disjoncteur"
    pouvoir_de_coupure_ka: float = Field(gt=0)
    nb_poles: Optional[int] = Field(default=None, gt=0)
    courbe: Optional[Literal["B", "C", "D", "K", "Z"]] = None
    norme: Optional[str] = None  # ex: IEC 60898-1


class Contacteur(EquipementElectrique):
    categorie: Literal["Contacteur"] = "Contacteur"
    puissance_ac3_kw: Optional[float] = Field(default=None, gt=0)
    tension_bobine_v: Optional[float] = Field(default=None, gt=0)
    nb_poles: Optional[int] = Field(default=None, gt=0)
    contacts_auxiliaires: Optional[str] = None  # ex: 1F+1O


# Registre catégorie -> modèle (ajouter ici une nouvelle catégorie)
CATEGORIES: dict[str, Type[EquipementElectrique]] = {
    "Moteur asynchrone": MoteurAsynchrone,
    "Disjoncteur": Disjoncteur,
    "Contacteur": Contacteur,
}


def construire(categorie: str, donnees: dict) -> EquipementElectrique:
    """Valide un dictionnaire et renvoie le bon modèle (lève ValidationError sinon)."""
    if categorie not in CATEGORIES:
        raise ValueError(f"Catégorie inconnue : {categorie}")
    return CATEGORIES[categorie](**donnees)
