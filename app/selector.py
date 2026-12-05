"""Moteur de sélection d'appareillage de départ-moteur (Schneider + ABB).

Sources : catalogue Schneider Electric 2002 (K124-K142, TeSys) et guide technique ABB (7/102-7/113).
Tout ce qui n'est pas dans ces documents est signalé « (hors documents) » ou « déduit ».
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Optional

DATA = Path(__file__).resolve().parent / "data"
SCHN: list[dict] = json.loads((DATA / "schneider.json").read_text(encoding="utf-8"))
ABB: list[dict] = json.loads((DATA / "abb.json").read_text(encoding="utf-8"))

VOLT_COL = {230: "230", 400: "380", 415: "415", 440: "440", 500: "500", 690: "690"}
TENSIONS = list(VOLT_COL)
KA = {"NS80": {"H": 70}, "NS100": {"N": 25, "H": 70, "L": 130}, "NS160": {"N": 35, "H": 70, "L": 130},
      "NS250": {"N": 35, "H": 70, "L": 130}, "NS400": {"N": 45, "H": 70, "L": 130},
      "NS630": {"N": 45, "H": 70, "L": 130}}
COIL_AC = {24: "B7", 42: "D7", 48: "E7", 110: "F7", 115: "FE7", 220: "M7", 230: "P7",
           240: "U7", 380: "Q7", 400: "V7", 415: "N7", 440: "R7", 500: "S7"}
COIL_DC = {12: "JD", 24: "BD", 36: "CD", 48: "ED", 60: "ND", 72: "SD", 110: "FD", 125: "GD",
           220: "MD", 250: "UD", 440: "RD"}
S3 = math.sqrt(3)


@dataclass
class Besoin:
    puissance_kw: float = 5.5
    tension_v: int = 400
    demarrage: str = "DOL"        # DOL | YD
    sens: int = 1                 # 1 ou 2 sens de marche
    service: str = "normal"       # normal | difficile
    protection: str = "separee"   # separee | combinee
    icc_ka: float = 10.0
    coordination: int = 1         # 1 | 2
    fabricant: str = "Schneider"  # Schneider | ABB
    tension_commande_v: Optional[int] = 24
    commande_dc: bool = False
    courant_nominal_a: Optional[float] = None


def _f(x) -> Optional[float]:
    return None if x in (None, "") else float(str(x).replace(",", "."))


def _plage(s: str) -> Optional[tuple[float, float]]:
    m = re.match(r"^([\d,\.]+)\s*[/-]\s*([\d,\.]+)$", (s or "").strip())
    return (_f(m.group(1)), _f(m.group(2))) if m else None


def _fmt(x) -> str:
    if x is None: return "?"
    x = float(x)
    return str(int(x)) if x == int(x) else str(x).replace(".", ",")


def _step(trace, etape, valeur, restant):
    trace.append({"etape": etape, "choix": valeur, "restant": restant})


# --------------------------------------------------------------------------- Schneider
def _disj(e: dict, icc: float):
    """Renvoie (ref, kA_retenu, statut) ; statut = ok | inconnu | trop_faible."""
    d, decl = e["disj"], e.get("decl")
    m = re.match(r"^(NS\d+)(N/H/L|[NHL])?(.*)$", d)
    if not m:
        return (d + (f" {decl}" if decl else ""), None, "inconnu")
    frame, lett, suf = m.groups()
    tab = dict(KA.get(frame, {}))
    if not tab:
        ref = d + (f" {decl}" if decl and decl not in d else "")
        return (ref, None, "inconnu")
    if e["src"] == "K125" and frame in ("NS400", "NS630"): tab.pop("N", None)
    if lett in ("H", "L"): tab = {lett: tab[lett]}
    ok = [(k, v) for k, v in tab.items() if v >= icc]
    ok.sort(key=lambda t: t[1])
    pick = ok[0] if ok else max(tab.items(), key=lambda t: t[1])
    ref = f"{frame}{pick[0]}{suf}"
    if decl and decl not in ref: ref += f" {decl}"
    return (ref, pick[1], "ok" if ok else "trop_faible")


def _coil(ref: str, b: Besoin):
    m = re.match(r"^(LC[123])-?(D\d+A?)$", ref)
    if not m: return None
    table = COIL_DC if b.commande_dc else COIL_AC
    code = table.get(b.tension_commande_v or 0)
    return f"{m.group(1)}{m.group(2)}{code}" if code else None


def _contacteur(ref: str, b: Besoin, derive_yd: bool) -> str:
    if derive_yd: ref = ref.replace("LC1", "LC3", 1)
    if b.sens == 2 and b.demarrage == "DOL": ref = ref.replace("LC1", "LC2", 1)
    return ref


def _relais_ydcalc(i_ph: float, famille: str = ""):
    pool = {}
    for e in SCHN:
        for r in e["relais"] + [x for a in e["alts"] for x in a["relais"]]:
            pl = _plage(r["plage"])
            if pl and r["ref"].startswith(("LR2-D", "LR9-F")): pool[(r["ref"], r["plage"])] = pl
    for fam in (famille, ""):
        ok = [(k, v) for k, v in pool.items() if k[0].startswith(fam) and v[0] <= i_ph <= v[1] * 0.97]
        ok.sort(key=lambda t: (t[1][1], t[1][1] - t[1][0]))
        if ok: return ok[0][0]
    return None


def _schn_filtre(b: Besoin, trace=None):
    ents = SCHN
    derive = False
    _step(trace, "Base Schneider", "toutes tables", len(ents)) if trace is not None else None
    typ = b.coordination
    dem = b.demarrage
    if typ == 2 and dem == "YD":   # pas de table Y/Δ type 2 : déduit de la table DOL type 2 (note (2) K124)
        derive, dem = True, "DOL"
    ents = [e for e in ents if e["type"] == typ and e["demarrage"] == dem]
    if trace is not None: _step(trace, "Coordination / démarrage", f"Type {typ} – {b.demarrage}" + (" (déduit)" if derive else ""), len(ents))
    if b.protection == "combinee": ents = [e for e in ents if e.get("decl")]
    else: ents = [e for e in ents if not e.get("decl") and e["relais"]]
    if trace is not None: _step(trace, "Protection thermique", "combinée (magnétothermique)" if b.protection == "combinee" else "séparée (MA + relais)", len(ents))
    col = VOLT_COL.get(b.tension_v, "380")
    ents = [e for e in ents if col in e["points"]]
    if trace is not None: _step(trace, "Tension réseau", f"{b.tension_v} V", len(ents))
    return ents, col, derive


def puissances_disponibles(b: Besoin) -> list[float]:
    if b.fabricant == "ABB":
        return sorted({r["p"] for t in ABB for r in t["rows"]})
    ents, col, _ = _schn_filtre(b)
    return sorted({e["points"][col][0] for e in ents})


def selection_schneider(b: Besoin):
    trace: list = []
    ents, col, derive = _schn_filtre(b, trace)
    res, notes_g = [], []
    if not ents:
        return [], trace, ["Aucune ligne du catalogue Schneider ne correspond à ces critères."]
    dispo = sorted({e["points"][col][0] for e in ents})
    sup = [p for p in dispo if p >= b.puissance_kw - 1e-9]
    if not sup:
        _step(trace, "Puissance", f"{_fmt(b.puissance_kw)} kW", 0)
        return [], trace, [f"Puissance supérieure à la dernière ligne du catalogue ({_fmt(dispo[-1])} kW)."]
    ptab = sup[0]
    ents = [e for e in ents if e["points"][col][0] == ptab]
    _step(trace, "Puissance", f"{_fmt(b.puissance_kw)} kW" + (f" → ligne {_fmt(ptab)} kW" if ptab != b.puissance_kw else ""), len(ents))
    out = []
    for e in ents:
        ref, kA, st = _disj(e, b.icc_ka)
        if st == "trop_faible": continue
        out.append((e, ref, kA, st))
    _step(trace, "Pouvoir de coupure", f"Icc = {_fmt(b.icc_ka)} kA", len(out))
    if not out:
        return [], trace, [f"Icc de {_fmt(b.icc_ka)} kA supérieure au pouvoir de coupure des disjoncteurs de cette ligne : prévoir un disjoncteur plus performant, une filiation ou la limitation (hors documents)."]
    for e, ref, kA, st in out:
        res.append(_fiche_schneider(b, e, ref, kA, st, col, ptab, derive))
    res.sort(key=lambda r: r["_rang"])
    return res, trace, notes_g


def _fiche_schneider(b, e, dref, kA, st, col, ptab, derive):
    ie = e["points"][col][1]
    typ = e["type"]
    yd = b.demarrage == "YD"
    i_set = ie / S3 if yd else ie
    comps, warns, notes = [], [], []
    # -- disjoncteur
    if e.get("decl"):
        det = f"déclencheur {e['decl']}, plage Ir {e['irth_decl']} A → régler Ir = Ie ≈ {_fmt(round(ie, 1))} A"
        if e.get("irm"): det += f" ; Irm = {e['irm']}"
    else:
        det = f"calibre {_fmt(_f(e.get('cal')))} A (déclencheur magnétique MA)"
        if e.get("irm"): det += f" ; Irm = {e['irm']} A"
    if kA: det += f" ; pouvoir de coupure {kA} kA ≥ Icc {_fmt(b.icc_ka)} kA"
    else: warns.append("Pouvoir de coupure non indiqué dans l'extrait de catalogue pour ce disjoncteur : à vérifier.")
    comps.append({"repere": "Q1", "role": "Disjoncteur (court-circuit" + (" + surcharge)" if e.get("decl") else ")"), "ref": dref, "detail": det})
    # -- contacteur(s)
    cts = [_contacteur(c, b, derive) for c in e["contacteurs"]]
    cref = cts[0] if cts else "?"
    bob = _coil(cref, b)
    det = ("ou ".join(cts[1:]) and "alternative : " + " ou ".join(cts[1:])) or ""
    if bob: det = (det + " ; " if det else "") + f"référence complète bobine {b.tension_commande_v} V {'=' if b.commande_dc else '~'} : {bob}"
    elif cts: det = (det + " ; " if det else "") + "code de bobine à compléter dans le catalogue (série LC1-F)" if "-F" in cref else det
    if b.sens == 2 and b.demarrage == "DOL":
        det += (" ; " if det else "") + "inverseur de sens : LC2 = 2 contacteurs + verrouillage mécanique/électrique"
    comps.append({"repere": "KM1" if b.sens == 1 else "KM1/KM2", "role": "Contacteur" + (" inverseur" if b.sens == 2 and b.demarrage == "DOL" else (" étoile-triangle (démarreur)" if yd else "")),
                  "ref": cref, "detail": det})
    # -- relais thermique
    rel = e["relais"][0] if e["relais"] else None
    if rel and derive:
        k = _relais_ydcalc(i_set, rel["ref"].split(" ")[0])
        if k: rel = {"ref": k[0], "plage": k[1]}
    if e.get("decl"):
        pass
    elif rel:
        pl = _plage(rel["plage"])
        det = f"plage {rel['plage']} A → régler à " + (f"Ie/√3 = {_fmt(round(i_set,1))} A" if yd else f"Ie = {_fmt(round(i_set,1))} A")
        comps.append({"repere": "F1", "role": "Relais thermique (surcharge)", "ref": rel["ref"], "detail": det})
        if pl and not (pl[0] <= i_set <= pl[1]): warns.append("Le courant de réglage est hors de la plage du relais.")
        if b.courant_nominal_a and pl and not (pl[0] <= b.courant_nominal_a / (S3 if yd else 1) <= pl[1]):
            warns.append(f"Le courant plaque ({_fmt(b.courant_nominal_a)} A) n'entre pas dans la plage du relais : prendre le relais couvrant ce courant.")
    # -- alternatives
    alts = []
    for a in e["alts"]:
        txt = " + ".join(_contacteur(c, b, derive) for c in a["contacteurs"]) if a["contacteurs"] else ""
        rr = " + ".join(f"{r['ref']} ({r['plage']} A)" for r in a["relais"])
        if txt or rr: alts.append((txt + (" avec " if txt and rr else "") + rr).strip())
    if b.courant_nominal_a and abs(b.courant_nominal_a - ie) / ie > 0.15 and not e.get("decl"):
        notes.append(f"Courant plaque {_fmt(b.courant_nominal_a)} A ≠ courant du catalogue {_fmt(ie)} A : régler le relais sur le courant plaque.")
    # -- notes
    norme = f"IEC 60947-4-1 — coordination type {typ}"
    if derive:
        notes.append("Schneider ne donne pas de table étoile-triangle type 2 : solution déduite de la table DOL type 2 (note (2) du catalogue : remplacer LC1 par LC3), relais recalculé sur Ie/√3. À valider ; ABB fournit une table officielle.")
    if b.tension_v == 230: notes.append("Pouvoir de coupure donné à 380/415 V : valeur prudente à 230 V.")
    if ptab != b.puissance_kw: notes.append(f"Puissance normalisée supérieure retenue : {_fmt(ptab)} kW (demandé {_fmt(b.puissance_kw)} kW).")
    if b.service == "difficile": notes.append("Démarrage difficile (classe 20) : voir la table de correspondance des relais thermiques p. K120 (non fournie) ; les tables du catalogue sont en démarrage normal (classe 10).")
    mc = re.search(r"-([DF])(\d+)", e["contacteurs"][0]) if e["contacteurs"] else None
    rang = (0 if kA else 1, (mc.group(1) == "F", int(mc.group(2))) if mc else (True, 999), kA or 0, len(dref))
    return {"fabricant": "Schneider Electric", "norme": norme, "source": f"Catalogue distribution électrique 2002, p. {e['src']}", "puissance_tab": ptab,
            "ie": ie, "composants": comps, "alternatives": alts, "notes": notes, "warnings": warns, "_rang": rang, "type": typ}


# --------------------------------------------------------------------------- ABB
def selection_abb(b: Besoin):
    trace, warns = [], []
    total = sum(len(t["rows"]) for t in ABB)
    _step(trace, "Base ABB", "toutes tables", total)
    if b.tension_v not in (400, 415):
        _step(trace, "Tension réseau", f"{b.tension_v} V", 0)
        return [], trace, ["Les tableaux ABB fournis sont établis pour 400/415 V uniquement."]
    _step(trace, "Tension réseau", f"{b.tension_v} V", total)
    prot = "integree" if b.protection in ("combinee", "integree") else "separee"
    tabs = [t for t in ABB if t["protection"] == prot]
    if prot == "separee":
        tabs = [t for t in tabs if t["demarrage"] == b.demarrage and (b.demarrage == "YD" or t["service"] == b.service)]
        if b.demarrage == "YD" and b.service == "difficile":
            tabs = []
    else:
        tabs = [t for t in tabs if b.demarrage == "DOL"]
    n = sum(len(t["rows"]) for t in tabs)
    _step(trace, "Démarrage / service / protection", f"{b.demarrage} – {b.service} – {'MP intégrée' if prot=='integree' else 'relais séparé'}", n)
    if not tabs:
        return [], trace, ["Pas de table ABB pour cette combinaison (ex. étoile-triangle difficile ou MP avec Y/Δ)."]
    ok = sorted([t for t in tabs if t["icc"] >= b.icc_ka], key=lambda t: t["icc"])
    _step(trace, "Pouvoir de coupure", f"Icc = {_fmt(b.icc_ka)} kA", sum(len(t["rows"]) for t in ok[:1]))
    if not ok:
        return [], trace, [f"Icc de {_fmt(b.icc_ka)} kA > {max(t['icc'] for t in tabs)} kA (maximum des tableaux) : contacter ABB."]
    t = ok[0]
    rows = [r for r in t["rows"] if r["p"] >= b.puissance_kw - 1e-9]
    if not rows:
        _step(trace, "Puissance", f"{_fmt(b.puissance_kw)} kW", 0)
        return [], trace, [f"Puissance supérieure à {_fmt(t['rows'][-1]['p'])} kW (dernière ligne)."]
    r = rows[0]
    _step(trace, "Puissance", f"{_fmt(b.puissance_kw)} kW" + (f" → ligne {_fmt(r['p'])} kW" if r["p"] != b.puissance_kw else ""), 1)
    yd = b.demarrage == "YD"
    i_set = r["ie"] / S3 if yd else r["ie"]
    comps, notes = [], []
    mccb_det = f"seuil magnétique Im = {r['im']} A" if "im" in r else f"I1 = {r['i1']} A, I3 = {r['i3']} A"
    if r["mccb"].find("PR22") >= 0 or "PR21" in r["mccb"]: mccb_det += " (déclencheur électronique)"
    mccb_det += f" ; pouvoir de coupure ≥ {t['icc']} kA"
    comps.append({"repere": "Q1", "role": "Disjoncteur boîtier moulé (court-circuit" + (" + protection moteur MP)" if prot == "integree" else ")"), "ref": r["mccb"], "detail": mccb_det})
    if isinstance(r["ctc"], dict):
        c = r["ctc"]
        comps.append({"repere": "KM1 / KM2 / KM3", "role": "Contacteurs de ligne / triangle / étoile", "ref": f"{c['ligne']} / {c['triangle']} / {c['etoile']}",
                      "detail": "ligne et triangle identiques, étoile plus petit"})
    else:
        det = "à doubler (2 contacteurs identiques + verrouillage) pour l'inversion de sens" if b.sens == 2 else ""
        comps.append({"repere": "KM1" if b.sens == 1 else "KM1/KM2", "role": "Contacteur" + (" (inverseur)" if b.sens == 2 else ""), "ref": r["ctc"] + (" ×2" if b.sens == 2 else ""), "detail": det or f"courant AC-3 max du groupe : {r.get('imax')} A"})
    if prot == "separee":
        det = f"plage {_fmt(r['rmin'])}–{_fmt(r['rmax'])} A → régler à " + (f"Ie/√3 = {_fmt(round(i_set,1))} A" if yd else f"Ie = {_fmt(r['ie'])} A")
        if r.get("spires"): det += f" ; {r['spires']} spires primaires sur le TC"
        if r["relais"].startswith("E"): det += " ; régler la classe de déclenchement 30" if b.service == "difficile" else ""
        comps.append({"repere": "F1", "role": "Relais thermique (surcharge, manque de phase)", "ref": r["relais"].rstrip("*"), "detail": det})
        if not (r["rmin"] <= i_set <= r["rmax"]): warns.append("Courant de réglage hors plage du relais.")
        if b.courant_nominal_a and not (r["rmin"] <= b.courant_nominal_a / (S3 if yd else 1) <= r["rmax"]):
            warns.append(f"Le courant plaque ({_fmt(b.courant_nominal_a)} A) sort de la plage du relais proposé.")
    if r.get("note"): notes.append(r["note"].capitalize() if not r["note"][0].isupper() else r["note"])
    if t.get("note"): notes.append(t["note"])
    if b.icc_ka < t["icc"]: notes.append(f"Icc demandé {_fmt(b.icc_ka)} kA : on retient la table {t['icc']} kA (le choix valable pour une valeur couvre aussi les niveaux inférieurs — ABB p. 7/104).")
    if b.coordination == 1: notes.append("Les tableaux ABB sont en coordination type 2, qui satisfait aussi le type 1.")
    if prot == "integree" and b.protection == "combinee": notes.append("Protection « combinée » : chez ABB, c'est le déclencheur électronique MP intégré qui assure court-circuit + surcharge.")
    if b.demarrage == "YD": notes.append("Étoile-triangle normal : vitesse > 85 % de la nominale à la fin du démarrage et transition < 80 ms (ABB p. 7/104).")
    if r["p"] != b.puissance_kw: notes.append(f"Puissance normalisée supérieure retenue : {_fmt(r['p'])} kW (demandé {_fmt(b.puissance_kw)} kW).")
    notes.append("Tableaux établis pour moteurs asynchrones à cage 4 pôles, température ambiante 40 °C, appareils en version fixe.")
    return [{"fabricant": "ABB", "norme": "IEC 60947-4-1 — coordination type 2", "source": f"Guide technique BT, p. {t['page']} — {t['titre']}", "puissance_tab": r["p"], "ie": r["ie"],
             "composants": comps, "alternatives": [], "notes": notes, "warnings": warns, "type": 2, "_rang": (0,)}], trace, []


def selectionner(b: Besoin):
    return selection_abb(b) if b.fabricant == "ABB" else selection_schneider(b)


# --------------------------------------------------------------------------- guide & schémas
NORMES = [
    ("IEC 60947-4-1", "Contacteurs et démarreurs de moteurs ; définit la coordination type 1 et type 2 (citée dans les deux documents)."),
    ("IEC 60947-2", "Disjoncteurs (hors documents fournis)."),
    ("IEC 60947-5-1", "Appareils de circuits de commande : boutons-poussoirs, voyants (hors documents fournis)."),
    ("IEC 60204-1", "Équipement électrique des machines (hors documents fournis)."),
]

DEFINITIONS = {
    "Coordination type 1": "Après un court-circuit, aucun danger pour les personnes et l'installation ; le contacteur et/ou le relais peuvent être endommagés et nécessiter remplacement ou remise en état.",
    "Coordination type 2": "Après un court-circuit, aucun dommage ni dérèglement ; seul un léger soudage des contacts est admis s'ils se séparent facilement. Le départ-moteur redémarre sans remplacement (hors documents : définition usuelle de la norme).",
    "Démarrage normal": "Temps de démarrage jusqu'à 2 s, relais thermique classe 10 A (ABB p. 7/104).",
    "Démarrage difficile": "Temps de démarrage jusqu'à 9 s, relais thermique classe 30 (ABB p. 7/104).",
    "Protection séparée": "Disjoncteur magnétique (MA/MF) pour le court-circuit + relais thermique séparé pour la surcharge + contacteur (schéma A ABB).",
    "Protection combinée / intégrée": "Disjoncteur magnétothermique (Schneider STR22ME/STR43ME) ou déclencheur électronique MP (ABB PR222MP/PR212MP) assurant court-circuit + surcharge ; le contacteur ne fait que la manœuvre.",
}

CHARGES = {
    "Tapis / convoyeur": {"couple": "constant", "service": "normal", "sens": 1},
    "Ventilateur": {"couple": "quadratique", "service": "normal", "sens": 1},
    "Pompe centrifuge": {"couple": "quadratique", "service": "normal", "sens": 1},
    "Grue / levage": {"couple": "élevé au démarrage", "service": "difficile", "sens": 2},
    "Compresseur à piston": {"couple": "élevé au démarrage", "service": "difficile", "sens": 1},
    "Concasseur / broyeur": {"couple": "élevé au démarrage", "service": "difficile", "sens": 1},
    "Machine-outil": {"couple": "constant", "service": "normal", "sens": 1},
}


def guide_demarrage(p_kw: float, plaque: str, reseau_v: int, charge: str, rotor: str = "cage"):
    """Aide au choix du mode de démarrage (règles d'ingénierie courantes, hors documents)."""
    ch = CHARGES.get(charge, {"couple": "constant", "service": "normal", "sens": 1})
    u1, u2 = (int(x) for x in plaque.split("/"))
    just = []
    coup = "étoile (Y)" if abs(reseau_v - u2) < 0.1 * reseau_v else ("triangle (Δ)" if abs(reseau_v - u1) < 0.1 * reseau_v else "?")
    just.append(f"Plaque {plaque} V sur réseau {reseau_v} V triphasé → couplage {coup}.")
    yd_possible = "triangle" in coup
    if not yd_possible: just.append("Le démarrage étoile-triangle est impossible : en triangle, chaque enroulement recevrait la tension du réseau, supérieure à sa tension nominale.")
    if rotor != "cage": mode = "DOL"; just.append("Rotor bobiné : démarrage par résistances rotoriques (hors tables fournies).")
    elif p_kw <= 5.5 or ch["couple"] == "élevé au démarrage" and not yd_possible:
        mode = "DOL"
        just.append("Puissance faible (≤ 5,5 kW, règle usuelle des distributeurs d'énergie) : démarrage direct, appel de courant admissible, appareillage le plus simple." if p_kw <= 5.5 else "Charge à fort couple de démarrage et Y/Δ impossible : démarrage direct.")
    elif ch["couple"] == "élevé au démarrage":
        mode = "DOL"
        just.append("Charge à fort couple de démarrage : le démarrage Y/Δ divise le couple par 3 (le moteur ne décollerait pas) → démarrage direct ou démarreur progressif.")
    elif yd_possible:
        mode = "YD"
        just.append("Puissance > 5,5 kW, charge à couple résistant faible au démarrage et couplage triangle possible : étoile-triangle (courant de démarrage ÷3).")
    else:
        mode = "DOL"
    return {"demarrage": mode, "service": ch["service"], "sens": ch["sens"], "couplage": coup, "justification": just}


def schema_texte(demarrage: str, sens: int, tension_commande: int = 24) -> dict:
    """Schémas de puissance et de commande (texte), repères normalisés."""
    if demarrage == "DOL" and sens == 1:
        puis = ("L1 L2 L3 ─┬─ Q1 (disjoncteur) ─ KM1 (contacteur) ─ F1 (relais thermique) ─ M 3~\n"
                "          └─ PE ───────────────────────────────────────────────────── borne PE du moteur")
        cmd = (f"+{tension_commande} V ─ F2 (fusible) ─ S1 (arrêt, NF) ─┬─ S2 (marche, NO) ─┬─ F1 (95-96, NF) ─ KM1 (A1-A2) ─ 0 V\n"
               "                                                  └─ KM1 (13-14, auto-maintien) ┘\n"
               f"Voyant marche H1 : en parallèle sur KM1 (ou contact 13-14 de KM1) ; voyant défaut H2 : contact F1 (97-98, NO).")
    elif demarrage == "DOL":
        puis = ("L1 L2 L3 ─ Q1 ─┬─ KM1 (sens 1) ─┬─ F1 ─ M 3~\n"
                "              └─ KM2 (sens 2, 2 phases croisées) ┘")
        cmd = (f"+{tension_commande} V ─ S0 (arrêt) ─┬─ S1 (sens 1) ─ KM2 (21-22, NF) ─ F1 (95-96) ─ KM1\n"
               "                       └─ S2 (sens 2) ─ KM1 (21-22, NF) ─ F1 (95-96) ─ KM2   (+ auto-maintien 13-14 de KM1 / KM2)\n"
               "Verrouillage électrique par contacts NF croisés ; verrouillage mécanique conseillé (LC2).")
    else:
        puis = ("L1 L2 L3 ─ Q1 ─ KM1 (ligne) ─ F1 ─┬─ KM3 (triangle) ─ bornes moteur en triangle\n"
                "                                 └─ KM2 (étoile)  ─ point neutre de l'étoile")
        cmd = (f"+{tension_commande} V ─ S0 ─ S1 ─ F1(95-96) ─ KM1 (+ auto-maintien) ─ KA/KT : temporisation d'étoile\n"
               "KM1 + KM2 enclenchés (étoile) puis, après temporisation (≈ 85 % de la vitesse), KM2 retombe et KM3 colle (triangle)\n"
               "Verrouillage KM2 / KM3 par contacts NF croisés (pas d'étoile et triangle ensemble) ; temps de transition < 80 ms.")
    return {"puissance": puis, "commande": cmd}


def fiche_texte(b: Besoin, r: dict) -> str:
    dem = {"DOL": "démarrage direct", "YD": "étoile-triangle"}[b.demarrage] + (f" {b.sens} sens" if b.demarrage == "DOL" else "")
    L = [f"Départ-moteur : {_fmt(b.puissance_kw)} kW – {b.tension_v} V – {dem} ({b.service}) – Icc {_fmt(b.icc_ka)} kA – coordination type {b.coordination}",
         f"Fabricant : {r['fabricant']} — {r['source']}", f"Norme : {r['norme']}", f"Courant nominal retenu : Ie = {_fmt(r['ie'])} A", ""]
    for c in r["composants"]: L.append(f"{c['repere']:<16} {c['role']} : {c['ref']}" + (f"  ({c['detail']})" if c["detail"] else ""))
    if r["alternatives"]: L += ["", "Alternatives : " + " ; ".join(r["alternatives"])]
    if r["notes"]: L += [""] + [f"- {n}" for n in r["notes"]]
    if r["warnings"]: L += [""] + [f"⚠ {w}" for w in r["warnings"]]
    return "\n".join(L)
