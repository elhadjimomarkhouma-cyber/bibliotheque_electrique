"""Transcription des tableaux ABB (guide technique BT, pages 7/106 à 7/113) -> app/data/abb.json."""
import json
from pathlib import Path

P  = [0.37,0.55,0.75,1.1,1.5,2.2,3,4,5.5,7.5,11,15,18.5,22,30,37,45,55,75,90,110,132,160,200,250,290,315,355]
IE = [1.1,1.5,1.9,2.8,3.5,5,6.6,8.6,11.5,15.2,22,28.5,36,42,56,68,83,98,135,158,193,232,282,349,430,520,545,610]
IM = [21,21,26,42,52,65,110,145,163,210,288,392,469,547,840,960,1200,1440,1800,2400,2720,3200,4000,5040,6300,8000,9600,9600]
LETTER = {35: "N", 50: "S", 65: "H", 80: "L"}
MF = ["1.6","1.6","2","3.2","4","5","8.5","11","12.5"]
MA = {9:"20",10:"32",11:"52",12:"52",13:"52",14:"80",15:"80",16:"100"}

def mccb(i, kA, hi=False):
    L = LETTER[kA]
    if i <= 8: return f"T2{L}160 MF {MF[i]}"
    if i in MA: return f"T2{L}160 MA {MA[i]}"
    if hi and kA >= 65:
        return {17:f"T4{L}250 PR221-I In160",18:f"T4{L}250 PR221-I In250",19:f"T4{L}250 PR221-I In250"}.get(i) or mccb_big(i, L)
    return {17:f"T3{L}250 MA 160",18:f"T3{L}250 MA 200",19:f"T3{L}250 MA 200"}.get(i) or mccb_big(i, L)

def mccb_big(i, L):
    return {20:f"T4{L}320 PR221-I In320",21:f"T5{L}400 PR221-I In400",22:f"T5{L}400 PR221-I In400",
            23:f"T5{L}630 PR221-I In630",24:f"T5{L}630 PR221-I In630"}.get(i, f"S6{L}800 PR211-I In800")

CTC_N = "A9 A9 A9 A9 A16 A26 A26 A30 A30 A30 A30 A50 A50 A50 A63 A75 A95 A110 A145 A185 A210 A260 A300 AF400 AF460 AF580 AF580 AF750".split()
REL_N = [("TA25DU1.4",1,1.4,1.4),("TA25DU1.8",1.3,1.8,1.6),("TA25DU2.4",1.7,2.4,2),("TA25DU4",2.8,4,3.2),
 ("TA25DU5",3.5,5,4),("TA25DU6.5",4.5,6.5,5),("TA25DU8.5",6,8.5,8.5),("TA25DU11",7.5,11,11),
 ("TA25DU14",10,14,12.5),("TA25DU19",13,19,19),("TA42DU25",18,25,25),("TA75DU42",29,42,42),
 ("TA75DU52",36,52,50),("TA75DU52",36,52,50),("TA75DU80",60,80,65),("TA75DU80",60,80,75),
 ("TA110DU110",80,110,96),("TA110DU110",80,110,110),("TA200DU175",130,175,145),("TA200DU200",150,200,185),
 ("E320DU320",100,320,210),("E320DU320",100,320,260),("E320DU320",100,320,300),("E500DU500",150,500,400),
 ("E500DU500",150,500,430),("E800DU800",250,800,580),("E800DU800",250,800,580),("E800DU800",250,800,750)]

def dol_normal(kA):
    rows = []
    for i in range(28):
        ctc, rel = CTC_N[i], REL_N[i]
        im = IM[i]
        if kA == 65 and i in (8,9,10): ctc = "A50"
        if kA == 80:
            ctc = {3:"A16",4:"A26",7:"A30",8:"A50",9:"A50",10:"A50"}.get(i, ctc)
            if i == 3: ctc = "A16"
        if kA >= 65:
            im = {17:1360,18:1875,19:2500}.get(i, im)
            if i in (18,19): rel = ("E200DU200",60,200,rel[3])
        imax = rel[3]
        if kA == 65 and i == 27: imax = 650
        rows.append(dict(p=P[i], ie=IE[i], mccb=mccb(i,kA,hi=True), im=im, ctc=ctc,
                         relais=rel[0], rmin=rel[1], rmax=rel[2], imax=imax))
    if kA == 80:
        for i,c in ((0,"A9"),(1,"A9"),(2,"A9"),(3,"A16"),(4,"A26"),(5,"A26"),(6,"A26"),(7,"A30")): rows[i]["ctc"] = c
    return rows

DIF = [  # 5,5 kW -> 355 kW  (idx 8..27) : ctc, relais, spires, min, max, imax
 ("A30","TA450SU60",4,10,15,12.5),("A30","TA450SU60",3,13,20,20),("A30","TA450SU60",2,20,30,32),
 ("A50","TA450SU80",2,23,40,40),("A50","TA450SU80",2,23,40,40),("A50","TA450SU60",None,40,60,50),
 ("A63","TA450SU80",None,55,80,65),("A95","TA450SU80",None,55,80,80),("A110","TA450SU105",None,70,105,100),
 ("A145","TA450SU140",None,95,140,140),("A185","TA450SU185",None,130,185,185),("A210","TA450SU185",None,130,185,185),
 ("A260","E320DU320",None,100,320,220),("A300","E320DU320",None,100,320,300),("AF400","E500DU500",None,150,500,400),
 ("AF460","E500DU500",None,150,500,430),("AF580","E500DU500",None,150,500,430),
 ("AF750","E800DU800",None,250,800,750),("AF750","E800DU800",None,250,800,750),("AF750","E800DU800",None,250,800,750)]

def dol_diff(kA):
    rows = []
    for i in range(28):
        if i < 8:
            r = REL_N[i]
            rows.append(dict(p=P[i], ie=IE[i], mccb=mccb(i,kA), im=IM[i], ctc=CTC_N[i], relais=r[0]+"*",
                             rmin=r[1], rmax=r[2], imax=r[3], note="* prévoir un contacteur de by-pass de même taille pendant le démarrage"))
        else:
            c, rel, sp, mn, mx, imx = DIF[i-8]
            rows.append(dict(p=P[i], ie=IE[i], mccb=mccb(i,kA), im=IM[i], ctc=c, relais=rel, spires=sp, rmin=mn, rmax=mx, imax=imx,
                             note=("régler la classe de déclenchement 30 sur les relais type E" if rel.startswith("E") else None)))
    return rows

YD = [(18.5,36,"MA52",469,"A50","A50","A26","TA75DU25",18,25),(22,42,"MA52",547,"A50","A50","A26","TA75DU32",22,32),
 (30,56,"MA80",720,"A63","A63","A30","TA75DU42",29,42),(37,68,"MA80",840,"A75","A75","A30","TA75DU52",36,52),
 (45,83,"MA100",1050,"A75","A75","A30","TA75DU63",45,63),(55,98,"MA100",1200,"A75","A75","A40","TA75DU63",45,63),
 (75,135,"MA160",1700,"A95","A95","A75","TA110DU90",66,90),(90,158,"MA200",2000,"A110","A110","A95","TA110DU110",80,110),
 (110,193,"MA200",2400,"A145","A145","A95","TA200DU135",100,135),(132,232,"PR221-I In320",2880,"A145","A145","A110","E200DU200",60,200),
 (160,282,"PR221-I In400",3600,"A185","A185","A145","E200DU200",60,200),(200,349,"PR221-I In630",4410,"A210","A210","A185","E320DU320",100,320),
 (250,430,"PR221-I In630",5670,"A260","A260","A210","E320DU320",100,320)]

def yd(kA):
    L = LETTER[kA]; rows = []
    for p, ie, m, im, cl, ct, ce, rel, mn, mx in YD:
        frame = "T2%s160" % L if p <= 55 else ("T3%s250" % L if p <= 110 and m.startswith("MA") else
                ("T4%s320" % L if p == 132 else ("T5%s400" % L if p == 160 else "T5%s630" % L)))
        if p == 110: frame = "T3%s250" % L
        rows.append(dict(p=p, ie=ie, mccb=f"{frame} {m}", im=im, ctc=dict(ligne=cl, triangle=ct, etoile=ce),
                         relais=rel, rmin=mn, rmax=mx, imax=None))
    return rows

MP = [(30,56,"T4{L}250PR222MP In100","40-100",600,"A95",95),(37,68,"T4{L}250PR222MP In100","40-100",700,"A95",95),
 (45,83,"T4{L}250PR222MP In100","40-100",800,"A95",95),(55,98,"T4{L}250PR222MP In160","64-160",960,"A145",145),
 (75,135,"T4{L}250PR222MP In160","64-160",1280,"A145",145),(90,158,"T4{L}250PR222MP In200","80-200",1600,"A185",185),
 (110,193,"T5{L}320PR222MP In320","128-320",1920,"A210",210),(132,232,"T5{L}320PR222MP In320","128-320",2240,"A260",260),
 (160,282,"T5{L}320PR222MP In320","128-320",2560,"AF400",320),(200,349,"T5{L}400PR222MP In400","160-400",3200,"AF400",400),
 (250,430,"S6{M}800 PR212-MP In630","252-630",5040,"AF460",460),(290,520,"S6{M}800 PR212-MP In630","252-630",5670,"AF580",580),
 (315,545,"S6{M}800 PR212-MP In630","252-630",5670,"AF580",580),(355,610,"S6{M}800 PR212-MP In630","252-630",5670,"AF750",630)]

def mp(kA):
    L = LETTER[kA]; M = "N" if kA == 35 else "H"; rows = []
    for p, ie, m, i1, i3, ctc, imax in MP:
        r = dict(p=p, ie=ie, mccb=m.format(L=L, M=M), i1=i1, i3=i3, ctc=ctc, imax=imax)
        if p == 160: r["note"] = "pour un démarrage normal, utiliser AF300"
        rows.append(r)
    return rows

def table(id_, titre, page, dem, service, prot, kA, rows, note=None):
    return dict(id=id_, titre=titre, page=page, demarrage=dem, service=service, protection=prot, icc=kA, coordination=2, rows=rows, note=note)

T = []
for kA, pg in ((35,"7/106"),(50,"7/107"),(65,"7/108"),(80,"7/109")):
    T.append(table(f"DOL-N-{kA}", f"DOL @400/415 V - {kA} kA - Type 2 - Démarrage normal", pg, "DOL", "normal", "separee", kA, dol_normal(kA)))
for kA, pg in ((35,"7/110"),(50,"7/111")):
    T.append(table(f"DOL-D-{kA}", f"DOL @400/415 V - {kA} kA - Type 2 - Démarrage difficile", pg, "DOL", "difficile", "separee", kA, dol_diff(kA)))
for kA in (35,50):
    T.append(table(f"YD-N-{kA}", f"Étoile-triangle - Type 2 @400/415 V - {kA} kA - 50/60 Hz", "7/112", "YD", "normal", "separee", kA, yd(kA)))
for kA, pg in ((35,"7/113"),(50,"7/113")):
    T.append(table(f"MP-{kA}", f"DOL @400/415 V - {kA} kA - Type 2 - Relais MP - Démarrage normal et difficile", pg, "DOL", "normal+difficile", "integree", kA, mp(kA),
                   note="Pour un démarrage difficile, régler la classe de déclenchement 30 sur les relais MP."))
out = Path(__file__).resolve().parent.parent / "app" / "data" / "abb.json"
out.write_text(json.dumps(T, ensure_ascii=False, indent=1), encoding="utf-8")
print(len(T), "tables;", sum(len(t["rows"]) for t in T), "lignes")
