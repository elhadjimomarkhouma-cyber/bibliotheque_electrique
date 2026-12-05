"""Extrait les tables de coordination Schneider (K124-K142) du PDF vers app/data/schneider.json.
Usage : python tools/extract_schneider.py chemin/vers/protection_moteurs_synthese_tab-Coord12.pdf
"""
import json, re, sys
from pathlib import Path
import pdfplumber

NUMRE = re.compile(r"^\d+(?:,\d+)?$")
DEVRE = re.compile(r"^(NS|NG|C60|C80|C100|C125)")
def num(s): return float(s.replace(",", "."))

def cols(pts, fields):
    c = []
    for v, xp, xi in pts:
        c += [(f"P:{v}", xp), (f"I:{v}", xi)]
    return c + fields

L6 = lambda xs, f: cols(list(zip(["230","380","415","440","500","690"], xs[0], xs[1])), f)
T2A = [("P:380",42),("I:380",99),("I:415",156),("f:iemax",212),("f:device",256)]
LAYOUTS = {  # page -> (type, demarrage, src, [layouts par tableau])
 0: (2,"DOL","K124",[
    T2A+[("f:decl",310),("f:irth",374),("f:irm",428),("f:contactor",473)],
    T2A+[("f:cal",315),("f:irm",356),("f:contactor",401),("f:relay",462),("f:code",492),("f:irth",523)]]),
 1: (2,"DOL","K125",[
    T2A+[("f:cal",313),("f:irm",355),("f:contactor",401),("f:relay",465),("f:code",495),("f:irth",524)]]),
 2: (1,"DOL","K136",[
    cols([("230",42,68),("380",91,127),("415",153,184),("440",207,235)],
         [("f:device",256),("f:cal",334),("f:irm",374),("f:contactor",411),("f:relay",468),("f:irth",524)]),
    L6(([44,88,132,177,222,267],[65,110,155,200,244,289]),
       [("f:device",312),("f:cal",360),("f:contactor",400),("f:relay",465),("f:code",495),("f:irth",516)])]),
 3: (1,"DOL","K137",[L6(([42,87,132,177,222,266],[65,110,154,199,244,289]),
       [("f:device",312),("f:cal",375),("f:contactor",400),("f:relay",465),("f:code",495),("f:irth",516)])]),
 4: (1,"DOL","K138",[L6(([42,85,126,169,212,258],[62,103,146,188,232,277]),
       [("f:device",302),("f:cal",395),("f:contactor",419),("f:relay",479),("f:code",509),("f:irth",523)])]),
 5: (1,"DOL","K139",[L6(([42,87,132,177,222,266],[65,110,154,199,244,289]),
       [("f:device",312),("f:decl",381),("f:irth",435),("f:contactor",478)])]),
 6: (1,"YD","K140",[cols([("230",42,68),("380",93,118),("415",146,171),("440",201,227)],
       [("f:device",256),("f:cal",338),("f:contactor",380),("f:relay",437),("f:code",467),("f:irth",494)])]),
 7: (1,"YD","K141",[cols([("230",42,70),("380",93,122),("415",147,176),("440",198,227)],
       [("f:device",256),("f:cal",352),("f:contactor",396),("f:relay",451),("f:code",482),("f:irth",512)])]),
 8: (1,"YD","K142",[cols([("230",42,71),("380",96,122),("415",147,173),("440",198,224)],
       [("f:device",256),("f:decl",335),("f:irth",403),("f:contactor",471)])]),
}

def lines_of(page):
    d = {}
    for w in page.extract_words():
        d.setdefault(round(w["top"]/2), []).append(w)
    return [sorted(v, key=lambda w: w["x0"]) for _, v in sorted(d.items())]

def assign(words, layout):
    starts = sorted(layout, key=lambda t: t[1])
    out = {}
    for w in words:
        name = None
        for n, x in starts:
            if x - 4 <= w["x0"]:
                name = n
        if name: out.setdefault(name, []).append(w["text"])
    return out

def parse_page(pdf, pi):
    typ, dem, src, layouts = LAYOUTS[pi]
    entries, tbl, active, prev = [], -1, False, None
    for ws in lines_of(pdf.pages[pi]):
        first = ws[0]["text"]
        if first == "moteurs":
            tbl += 1; active = tbl < len(layouts); continue
        if not active: continue
        if re.match(r"^\(\d\)", first) and ws[0]["x0"] < 60:
            active = False; continue
        if any(w["text"] == "kA" for w in ws): continue
        a = assign(ws, layouts[tbl])
        pts = {}
        for k in list(a):
            if k.startswith("P:"):
                v = k[2:]
                if ws[0]["x0"] < 60 and v == "380" and "I:380" not in a and typ == 2: pass
        volts = {k[2:] for k in a if k[:2] in ("P:", "I:")}
        for v in volts:
            p, i = a.get(f"P:{v}"), a.get(f"I:{v}")
            if v == "415" and typ == 2 and a.get("P:380"): p = a["P:380"]
            if p and i and NUMRE.match(p[0]) and NUMRE.match(i[0]):
                pts[v] = [num(p[0]), num(i[0])]
        if not pts and typ == 2 and a.get("P:380") and a.get("I:380"): pass
        f = {k[2:]: " ".join(v) for k, v in a.items() if k.startswith("f:")}
        dev = f.get("device", "").replace("NS100MA","NS100-MA")
        if dev and not DEVRE.match(dev): f.pop("device"); dev = ""
        ctc = f.get("contactor", ""); ctc = ctc if re.match(r"^LC[123]", ctc) else ""
        rel = f.get("relay", ""); rel = rel if re.match(r"^LR", rel) else ""
        if not (pts or dev or ctc or rel): continue
        ctcs = [c.strip() for c in ctc.split(" ou ")] if ctc else []
        relais = []
        if rel:
            ref = (rel + " " + f.get("code", "")).strip() if not rel.startswith("LR2 ") else rel
            relais = [{"ref": ref, "plage": f.get("irth", "")}]
        if f.get("iemax") and not pts:  # ligne sans points (ex. "NS400 ...") : réutilise
            pass
        e = None
        if pts and (dev or ctcs) and not (dev and not ctcs and not relais and prev):
            e = {"type": typ, "demarrage": dem, "src": src, "points": pts}
            for k_ in ("device",):
                e["disj"] = dev or (prev or {}).get("disj", "")
            if dev:
                e["cal"] = f.get("cal"); e["decl"] = f.get("decl"); e["irm"] = f.get("irm")
                e["irth_decl"] = f.get("irth") if f.get("decl") else None
            else:
                for k_ in ("cal", "decl", "irm", "irth_decl"): e[k_] = (prev or {}).get(k_)
            e["contacteurs"], e["relais"], e["alts"] = ctcs, relais, []
        elif pts and prev and not dev:
            prev["points"].update(pts)
            if relais: prev["alts"].append({"contacteurs": [], "relais": relais})
            continue
        elif dev and prev:
            e = {"type": typ, "demarrage": dem, "src": src, "points": {**prev["points"], **pts},
                 "disj": dev, "cal": f.get("cal"), "decl": f.get("decl"), "irm": f.get("irm"),
                 "irth_decl": f.get("irth") if f.get("decl") else None,
                 "contacteurs": ctcs or list(prev["contacteurs"]),
                 "relais": relais or list(prev["relais"]), "alts": []}
        elif prev and (ctcs or relais):
            prev["alts"].append({"contacteurs": ctcs, "relais": relais}); continue
        if e: entries.append(e); prev = e
    return entries

if __name__ == "__main__":
    pdf = pdfplumber.open(sys.argv[1])
    allr = []
    for pi in LAYOUTS: allr += parse_page(pdf, pi)
    out = Path(__file__).resolve().parent.parent / "app" / "data" / "schneider.json"
    out.write_text(json.dumps(allr, ensure_ascii=False, indent=1), encoding="utf-8")
    from collections import Counter
    print(len(allr), Counter(e["src"] for e in allr))
