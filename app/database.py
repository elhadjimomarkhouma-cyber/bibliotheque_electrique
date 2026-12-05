"""Accès SQLite. Table unique : colonnes communes + JSON pour les champs spécifiques."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Optional

from .models import EquipementElectrique

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "catalogue.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS equipements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    categorie TEXT NOT NULL,
    reference TEXT NOT NULL,
    fabricant TEXT NOT NULL,
    description TEXT DEFAULT '',
    tension_v REAL,
    courant_a REAL,
    specs TEXT NOT NULL DEFAULT '{}',
    UNIQUE (fabricant, reference)
);
"""


def connexion(path: Path = DB_PATH) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute(SCHEMA)
    return conn


def ajouter(eq: EquipementElectrique, conn: Optional[sqlite3.Connection] = None) -> bool:
    """Insère un appareil. Renvoie False s'il existe déjà (fabricant + référence)."""
    conn = conn or connexion()
    try:
        conn.execute(
            "INSERT INTO equipements (categorie, reference, fabricant, description,"
            " tension_v, courant_a, specs) VALUES (?,?,?,?,?,?,?)",
            (eq.categorie, eq.reference, eq.fabricant, eq.description,
             eq.tension_v, eq.courant_a, json.dumps(eq.specifiques(), ensure_ascii=False)),
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False


def lister(categorie: Optional[str] = None, conn: Optional[sqlite3.Connection] = None) -> list[dict]:
    """Renvoie les appareils sous forme de dictionnaires « à plat »."""
    conn = conn or connexion()
    if categorie:
        rows = conn.execute("SELECT * FROM equipements WHERE categorie=?", (categorie,)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM equipements").fetchall()
    resultat = []
    for r in rows:
        d = dict(r)
        d.update(json.loads(d.pop("specs")))
        resultat.append(d)
    return resultat


def supprimer(id_: int, conn: Optional[sqlite3.Connection] = None) -> None:
    conn = conn or connexion()
    conn.execute("DELETE FROM equipements WHERE id=?", (id_,))
    conn.commit()
