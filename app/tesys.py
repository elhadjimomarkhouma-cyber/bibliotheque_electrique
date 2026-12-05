"""Contacteurs TeSys D (catalogue Telemecanique p. 24501/2-3 et 24502/2-5) : puissances AC-3, courants AC-1, codes de bobine."""
from .selector import COIL_AC, COIL_DC

COLS = ["230", "400", "415", "440", "500", "690"]
# réf : (Ie AC-3 à 440 V, kW AC-3 [220/230, 380/400, 415, 440, 500, 660/690], AC-1 A)
AC3 = {
    "LC1 D09": (9, (2.2, 4, 4, 4, 5.5, 5.5), 25), "LC1 D12": (12, (3, 5.5, 5.5, 5.5, 7.5, 7.5), 25),
    "LC1 D18": (18, (4, 7.5, 9, 9, 10, 10), 32), "LC1 D25": (25, (5.5, 11, 11, 11, 15, 15), 40),
    "LC1 D32": (32, (7.5, 15, 15, 15, 18.5, 18.5), 50), "LC1 D38": (38, (9, 18.5, 18.5, 18.5, 18.5, 18.5), 50),
    "LC1 D40A": (40, (11, 18.5, 22, 22, 22, 30), 60), "LC1 D50A": (50, (15, 22, 25, 30, 30, 33), 80),
    "LC1 D65A": (65, (18.5, 30, 30, 30, 37, 37), 80), "LC1 D80": (80, (22, 37, 45, 45, 55, 45), 125),
    "LC1 D95": (95, (25, 45, 45, 45, 55, 45), 125), "LC1 D115": (115, (30, 55, 59, 59, 75, 80), 200),
    "LC1 D150": (150, (40, 75, 80, 80, 90, 100), 200),
}


def contacteur_ac3(p_kw: float, tension_v: int = 400, sens: int = 1, bobine_v: int = 24, dc: bool = False):
    col = {230: 0, 400: 1, 415: 2, 440: 3, 500: 4, 690: 5}.get(tension_v, 1)
    for ref, (ie, kws, ac1) in AC3.items():
        if kws[col] >= p_kw:
            base = ref.replace("LC1", "LC2") if sens == 2 else ref
            code = (COIL_DC if dc else COIL_AC).get(bobine_v)
            return {"base": base, "complete": base.replace(" ", "") + code if code else None,
                    "kw": kws[col], "ie_ac3": ie, "ac1": ac1}
    return None
