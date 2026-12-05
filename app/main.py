"""Assistant de choix d'appareillage de départ-moteur.   Lancer :  streamlit run app/main.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import streamlit as st
from pydantic import ValidationError

from app import database, selector as S, tesys
from app.models import CATEGORIES, construire
from app.search import rechercher

st.set_page_config(
    page_title="Assistant d'appareillage de départ-moteur",
    page_icon=":material/bolt:",
    layout="wide",
)

DEM = {"Démarrage direct (DOL) – 1 sens": ("DOL", 1), "Démarrage direct (DOL) – 2 sens": ("DOL", 2),
       "Étoile-triangle – 1 sens": ("YD", 1)}
EXEMPLES = {
    "— choisir un exemple —": None,
    "Ex. 1 · ligne 1 : 7,5 kW/230 V, DOL, combinée, 50 kA, type 1, Schneider": dict(pw=7.5, tens=230, dem="Démarrage direct (DOL) – 1 sens", serv="normal", prot="Combinée (magnétothermique / MP)", icc=50.0, coord=1, fab="Schneider"),
    "Ex. 1 · ligne 2 : 5,5 kW/400 V, DOL 2 sens, séparée, 20 kA, type 1, Schneider": dict(pw=5.5, tens=400, dem="Démarrage direct (DOL) – 2 sens", serv="normal", prot="Séparée (disjoncteur + relais thermique)", icc=20.0, coord=1, fab="Schneider"),
    "Ex. 1 · ligne 3 : 5,5 kW/400 V, DOL 2 sens difficile, séparée, 40 kA, type 2, ABB": dict(pw=5.5, tens=400, dem="Démarrage direct (DOL) – 2 sens", serv="difficile", prot="Séparée (disjoncteur + relais thermique)", icc=40.0, coord=2, fab="ABB"),
    "Ex. 1 · ligne 4 : 22 kW/400 V, étoile-triangle, séparée, 30 kA, type 2, Schneider + ABB": dict(pw=22.0, tens=400, dem="Étoile-triangle – 1 sens", serv="normal", prot="Séparée (disjoncteur + relais thermique)", icc=30.0, coord=2, fab="Schneider + ABB"),
}
SEP = "Séparée (disjoncteur + relais thermique)"
COMB = "Combinée (magnétothermique / MP)"


def _preset():
    p = EXEMPLES.get(st.session_state.get("exemple"))
    if p:
        for k, v in p.items(): st.session_state[k] = v
        st.session_state["pw_mode"] = "valeur libre"


def afficher_resultats(b, res, trace, msgs):
    for m in msgs: st.error(m)
    if len(res) > 1: st.caption("Solutions classées : contacteur le plus petit, puis pouvoir de coupure le plus proche de l'Icc.")
    for k, r in enumerate(res[:4]):
        with st.container(border=True):
            st.markdown(f"### {'✅ Solution' if k == 0 else 'Autre solution'} — {r['fabricant']}")
            st.caption(f"{r['source']}  ·  {r['norme']}  ·  ligne {S._fmt(r['puissance_tab'])} kW, Ie = {S._fmt(r['ie'])} A")
            st.dataframe(pd.DataFrame(r["composants"]).rename(columns={"repere": "Repère", "role": "Rôle", "ref": "Référence", "detail": "Réglage / remarque"}), hide_index=True)
            for w in r["warnings"]: st.warning(w)
            if r["alternatives"]: st.info("Alternative(s) du catalogue : " + " ; ".join(r["alternatives"]))
            if r["notes"]:
                with st.expander("Recommandations et remarques"):
                    for n in r["notes"]: st.markdown(f"- {n}")
            with st.expander("Fiche réponse (à copier)"):
                st.code(S.fiche_texte(b, r), language=None)
            if k == 0:
                sch = S.schema_texte(b.demarrage, b.sens, b.tension_commande_v or 24)
                with st.expander("Schémas (puissance et commande)"):
                    st.markdown("**Circuit de puissance**"); st.code(sch["puissance"], language=None)
                    st.markdown("**Circuit de commande**"); st.code(sch["commande"], language=None)


def page_assistant():
    st.header("Assistant de sélection", icon=":material/target:")
    st.caption("Renseigne ton besoin de haut en bas : le tri se fait en direct dans les tables Schneider et ABB.")
    st.selectbox("Charger un exemple du TD", list(EXEMPLES), key="exemple", on_change=_preset)
    left, right = st.columns([1, 1.15])
    with left:
        st.subheader("1 · Ton besoin")
        fab = st.segmented_control("Fabricant", ["Schneider", "ABB", "Schneider + ABB"], default="Schneider", key="fab")
        coord = st.segmented_control("Coordination", [1, 2], default=1, key="coord", format_func=lambda x: f"Type {x}")
        dem_lab = st.selectbox("Mode de démarrage", list(DEM), key="dem")
        serv = st.segmented_control("Service de démarrage", ["normal", "difficile"], default="normal", key="serv",
                        help="Normal : classe 10, ≤ 2 s. Difficile : classe 30, ≤ 9 s (ABB p. 7/104).")
        prot = st.segmented_control("Protection thermique", [SEP, COMB], default=SEP, key="prot")
        tens = st.selectbox("Tension réseau (V)", S.TENSIONS, index=1, key="tens")
        demarrage, sens = DEM[dem_lab]
        base = S.Besoin(tension_v=tens, demarrage=demarrage, sens=sens, service=serv, coordination=coord,
                        protection="combinee" if prot == COMB else "separee", fabricant="ABB" if fab == "ABB" else "Schneider")
        dispo = S.puissances_disponibles(base) or S.puissances_disponibles(S.Besoin(fabricant="ABB"))
        st.segmented_control("Puissance du moteur", ["valeur du catalogue", "valeur libre"], default="valeur du catalogue", key="pw_mode")
        if st.session_state.get("pw_mode") == "valeur du catalogue":
            pw = st.selectbox("Puissance (kW) — lignes disponibles pour tes choix", dispo, index=min(8, len(dispo) - 1), key="pw_sel")
        else:
            pw = st.number_input("Puissance (kW)", 0.1, 1000.0, key="pw", value=st.session_state.get("pw", 5.5), step=0.5)
            if dispo and pw > max(dispo): st.warning(f"Au-delà de la dernière ligne ({S._fmt(max(dispo))} kW).")
        icc = st.number_input("Courant de court-circuit Icc (kA)", 0.1, 200.0, key="icc", value=st.session_state.get("icc", 10.0), step=1.0)
        with st.expander("Options (courant plaque, circuit de commande)"):
            inom = st.number_input("Courant nominal plaque (A), 0 = inconnu", 0.0, 2000.0, 0.0, step=0.5)
            c1, c2 = st.columns(2)
            dc = c1.segmented_control("Commande", ["AC", "DC"], default="AC") == "DC"
            vcmd = c2.selectbox("Tension de commande (V)", sorted((S.COIL_DC if dc else S.COIL_AC)), index=1 if not dc else 1)
    b = S.Besoin(puissance_kw=pw, tension_v=tens, demarrage=demarrage, sens=sens, service=serv, protection="combinee" if prot == COMB else "separee",
                 icc_ka=icc, coordination=coord, fabricant="Schneider", tension_commande_v=vcmd, commande_dc=dc, courant_nominal_a=inom or None)
    with right:
        st.subheader("2 · Tri en direct")
        fabs = ["Schneider", "ABB"] if fab == "Schneider + ABB" else [fab]
        sorties = {f: S.selectionner(S.Besoin(**{**b.__dict__, "fabricant": f})) for f in fabs}
        tabs = st.tabs(fabs) if len(fabs) > 1 else [st.container()]
        for tab, f in zip(tabs, fabs):
            res, trace, msgs = sorties[f]
            with tab:
                if len(fabs) == 1 or True:
                    t0 = trace[0]["restant"] if trace else 1
                    for t in trace:
                        c1, c2 = st.columns([3, 2])
                        c1.markdown(f"**{t['etape']}** · {t['choix']}")
                        c2.progress(min(1.0, t["restant"] / max(t0, 1)), text=f"{t['restant']} ligne(s)")
                afficher_resultats(S.Besoin(**{**b.__dict__, "fabricant": f}), res, trace, msgs)


def page_installation():
    st.header("Installation multi-moteurs", icon=":material/factory:", help="Exercice 2")
    st.caption("Saisis les moteurs : l'application propose le mode de démarrage (justifié) puis l'appareillage de chaque départ.")
    g1, g2, g3, g4 = st.columns(4)
    reseau = g1.selectbox("Réseau triphasé (V)", S.TENSIONS, index=1)
    vcmd = g2.selectbox("Commande AC (V)", sorted(S.COIL_AC), index=0)
    icc = g3.number_input("Icc (kA)", 0.5, 200.0, 10.0, step=1.0)
    fab = g4.selectbox("Fabricant", ["Schneider", "ABB"])
    prot = st.segmented_control("Protection thermique", [SEP, COMB], default=SEP)
    df0 = pd.DataFrame([["M1", "Tapis / convoyeur", 4.0, "230/400", 1, 1], ["M2", "Ventilateur", 2.2, "400/690", 2, 1], ["M3", "Grue / levage", 15.0, "400/690", 2, 2]],
                       columns=["Moteur", "Charge", "P (kW)", "Plaque (V)", "Coordination", "Sens"])
    df = st.data_editor(df0, num_rows="dynamic", hide_index=True, column_config={
        "Charge": st.column_config.SelectboxColumn(options=list(S.CHARGES)), "Plaque (V)": st.column_config.SelectboxColumn(options=["230/400", "400/690", "380/660"]),
        "Coordination": st.column_config.SelectboxColumn(options=[1, 2]), "Sens": st.column_config.SelectboxColumn(options=[1, 2])})
    rows, details = [], []
    for _, m in df.dropna(subset=["P (kW)"]).iterrows():
        g = S.guide_demarrage(float(m["P (kW)"]), m["Plaque (V)"], reseau, m["Charge"])
        b = S.Besoin(float(m["P (kW)"]), reseau, g["demarrage"], int(m["Sens"]), g["service"], "combinee" if prot == COMB else "separee",
                     icc, int(m["Coordination"]), fab, vcmd)
        res, trace, msgs = S.selectionner(b)
        r = res[0] if res else None
        comp = {c["repere"][:2]: c["ref"] for c in r["composants"]} if r else {}
        rows.append({"Moteur": m["Moteur"], "Couplage": g["couplage"], "Démarrage": ("DOL" if g["demarrage"] == "DOL" else "Étoile-triangle") + f" {int(m['Sens'])} sens" * (g["demarrage"] == "DOL"),
                     "Service": g["service"], "Q1": comp.get("Q1", "—"), "KM": comp.get("KM", "—"), "F1": comp.get("F1", "intégré" if r else "—"),
                     "Coord.": f"Type {int(m['Coordination'])}", "Source": r["source"].split(",")[-1].strip()[:40] if r else "—"})
        details.append((m, g, b, res, trace, msgs))
    st.subheader("Résultat")
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    for m, g, b, res, trace, msgs in details:
        with st.expander(f"{m['Moteur']} — {m['P (kW)']} kW, {m['Charge']} : détail et schémas"):
            st.markdown("**Choix du mode de démarrage (justifié)**")
            for j in g["justification"]: st.markdown(f"- {j}")
            st.markdown(f"- Service retenu : **{g['service']}**, sens de marche : **{b.sens}**.")
            afficher_resultats(b, res, trace, msgs)
    with st.expander("Commande semi-automatique et signalisation (consignes de l'énoncé)", expanded=True):
        st.markdown(f"""- Chaque départ : bouton **arrêt S0 (NF)** + bouton **marche S1 (NO)** avec auto-maintien par le contact 13-14 du contacteur, circuit de commande en **{vcmd} V / 50 Hz** (transformateur d'isolement + fusibles ; bobines ref. …{S.COIL_AC.get(vcmd, '')}).
- **Voyant de rotation H1** : alimenté par les contacts auxiliaires NO (13-14) de KM1, KM2, KM3 **en parallèle** → allumé dès qu'un moteur tourne.
- **Voyant de défaut thermique H2** : alimenté par les contacts de signalisation (97-98, NO) des relais F1, F2, F3 **en parallèle** → allumé dès qu'un relais a déclenché.
- Réseau 400 V avec neutre et terre : le neutre alimente l'éclairage/le transformateur de commande ; la terre (PE) est reliée aux carcasses.""")


def page_tables():
    st.header("Tables du catalogue", icon=":material/table_chart:")
    src = st.segmented_control("Source", ["Schneider (K124–K142)", "ABB (7/106–7/113)"], default="Schneider (K124–K142)")
    if src.startswith("Schneider"):
        c = st.columns(4)
        typ = c[0].selectbox("Coordination", ["Toutes", 1, 2]); dem = c[1].selectbox("Démarrage", ["Tous", "DOL", "YD"])
        vcol = c[2].selectbox("Colonne tension", ["380", "230", "415", "440", "500", "690"]); pmax = c[3].number_input("Puissance max (kW)", 0.0, 1000.0, 1000.0)
        rows = []
        for e in S.SCHN:
            if (typ != "Toutes" and e["type"] != typ) or (dem != "Tous" and e["demarrage"] != dem) or vcol not in e["points"]: continue
            p, i = e["points"][vcol]
            if p > pmax: continue
            rows.append({"Page": e["src"], "Type": e["type"], "Dém.": e["demarrage"], f"P {vcol} V (kW)": p, "I (A)": i, "Disjoncteur": e["disj"],
                         "Calibre / déclencheur": e.get("cal") or f"{e.get('decl')} {e.get('irth_decl')}", "Contacteur": " ou ".join(e["contacteurs"]),
                         "Relais": " | ".join(f"{r['ref']} ({r['plage']})" for r in e["relais"])})
        st.caption(f"{len(rows)} ligne(s)"); st.dataframe(pd.DataFrame(rows), hide_index=True)
    else:
        t = st.selectbox("Table", S.ABB, format_func=lambda t: f"{t['page']} · {t['titre']}")
        if t["note"]: st.info(t["note"])
        st.dataframe(pd.DataFrame(t["rows"]).astype(str).replace({"None": "", "nan": ""}), hide_index=True)


def page_contacteurs():
    st.header("Contacteurs TeSys D", icon=":material/electrical_services:")
    c = st.columns(4)
    p = c[0].number_input("Puissance (kW)", 0.1, 150.0, 5.5, step=0.5); u = c[1].selectbox("Tension (V)", S.TENSIONS, index=1)
    sens = c[2].segmented_control("Sens", [1, 2], default=1); v = c[3].selectbox("Bobine AC (V)", sorted(S.COIL_AC), index=0)
    r = tesys.contacteur_ac3(p, u, sens, v)
    if r: st.success(f"**{r['base']}** — référence complète : **{r['complete']}** (AC-3 : {S._fmt(r['kw'])} kW sous {u} V, Ie = {r['ie_ac3']} A à 440 V ; AC-1 : {r['ac1']} A)")
    else: st.error("Au-delà de LC1 D150 (75 kW sous 400 V) : série LC1-F (hors extrait).")
    df = pd.DataFrame([{"Référence": k, "Ie AC-3 440 V (A)": v[0], "230 V": v[1][0], "400 V": v[1][1], "415 V": v[1][2], "440 V": v[1][3], "500 V": v[1][4], "690 V": v[1][5], "AC-1 (A)": v[2]} for k, v in tesys.AC3.items()])
    st.subheader("Puissances normalisées AC-3 (kW)"); st.dataframe(df, hide_index=True)
    st.subheader("Repères de tension de commande")
    st.dataframe(pd.DataFrame({"Tension (V)": list(S.COIL_AC), "Alternatif ~": list(S.COIL_AC.values())}), hide_index=True)
    st.dataframe(pd.DataFrame({"Tension (V)": list(S.COIL_DC), "Continu =": list(S.COIL_DC.values())}), hide_index=True)
    st.caption("Ex. LC1 D32 + 24 V alternatif → LC1D32B7. Inverseur de sens : LC2 ; démarreur étoile-triangle : LC3 (notes du catalogue).")


def page_aide():
    st.header("Aide, définitions et normes", icon=":material/menu_book:")
    for k, v in S.DEFINITIONS.items(): st.markdown(f"**{k}** — {v}")
    st.subheader("Normes"); st.table(pd.DataFrame(S.NORMES, columns=["Norme", "Objet"]))
    st.subheader("Méthode (comme dans les catalogues)")
    st.markdown("""1. Connaître la puissance, la tension, le courant de court-circuit, le mode de démarrage et le type de coordination (ABB p. 7/105).
2. Dans le tableau du bon mode, lire la ligne de la puissance (sinon la ligne supérieure).
3. Prendre le disjoncteur dont le pouvoir de coupure ≥ Icc ; un choix valable pour 50 kA l'est aussi pour 40 kA.
4. Relever contacteur et relais ; régler le relais sur **Ie** (ou **Ie/√3** en étoile-triangle).
5. Inverseur de sens : 2 contacteurs (LC2 chez Schneider). Étoile-triangle : 3 contacteurs (LC3).""")
    st.warning("Les tables couvrent des moteurs normalisés à cage 4 pôles. Vérifie toujours sur la plaque signalétique et dans le catalogue à jour avant de commander.")


def page_bibliotheque():
    st.header("Ma bibliothèque d'appareils", icon=":material/inventory_2:")
    t1, t2 = st.tabs(["🔍 Recherche", "➕ Ajouter"])
    with t1:
        c1, c2 = st.columns([3, 1])
        q = c1.text_input("Recherche", placeholder="ex : schneider lc1d"); f = c2.selectbox("Catégorie", ["Toutes"] + list(CATEGORIES))
        res = rechercher(q, database.lister(None if f == "Toutes" else f))
        if res: st.dataframe(pd.DataFrame(res).dropna(axis=1, how="all"), hide_index=True)
        else: st.info("Aucun appareil enregistré.")
    with t2:
        cat = st.selectbox("Catégorie", list(CATEGORIES), key="cat_ajout"); mod = CATEGORIES[cat]
        with st.form(f"f_{cat}"):
            d = {}
            for n, ch in mod.model_fields.items():
                if n == "categorie": continue
                d[n] = st.text_input(n + (" *" if ch.is_required() else ""), key=f"{cat}_{n}") or None
            ok = st.form_submit_button("Enregistrer")
        if ok:
            try:
                eq = construire(cat, {k: v for k, v in d.items() if v is not None})
                st.success("Ajouté.") if database.ajouter(eq) else st.warning("Existe déjà.")
            except ValidationError as e:
                for err in e.errors(): st.error(f"{'.'.join(map(str, err['loc']))} : {err['msg']}")


PAGES = {"Assistant de sélection": page_assistant, "Installation multi-moteurs": page_installation, "Tables du catalogue": page_tables,
         "Contacteurs TeSys": page_contacteurs, "Aide & normes": page_aide, "Ma bibliothèque": page_bibliotheque}
st.sidebar.title("Départ-moteur", icon=":material/bolt:")
PAGES[st.sidebar.radio("Navigation", list(PAGES))]()
st.sidebar.caption("Sources : catalogue Schneider Electric 2002 (K124–K142, TeSys) · guide technique ABB BT (7/102–7/113)")
