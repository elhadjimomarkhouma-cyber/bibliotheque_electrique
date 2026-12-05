"""Importe des CSV (data/*.csv) dans la base, avec validation Pydantic.

Usage :  python -m scripts.import_data [fichier.csv ...]
Sans argument, importe tous les CSV du dossier data/.
"""
import csv
import sys
from pathlib import Path

from pydantic import ValidationError

from app import database
from app.models import construire

DATA = Path(__file__).resolve().parent.parent / "data"


def importer_csv(chemin: Path) -> tuple[int, int, int]:
    ajoutes = doublons = erreurs = 0
    with open(chemin, newline="", encoding="utf-8") as f:
        for n, ligne in enumerate(csv.DictReader(f), start=2):
            donnees = {k: v for k, v in ligne.items() if v not in ("", None)}
            categorie = donnees.pop("categorie", None)
            try:
                eq = construire(categorie, donnees)
            except (ValidationError, ValueError) as e:
                print(f"  ! {chemin.name} ligne {n} : {e}")
                erreurs += 1
                continue
            if database.ajouter(eq):
                ajoutes += 1
            else:
                doublons += 1
    return ajoutes, doublons, erreurs


if __name__ == "__main__":
    fichiers = [Path(a) for a in sys.argv[1:]] or sorted(DATA.glob("*.csv"))
    for fichier in fichiers:
        a, d, e = importer_csv(fichier)
        print(f"{fichier.name} : {a} ajouté(s), {d} doublon(s), {e} erreur(s)")
