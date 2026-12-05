
# ⚡ Assistant d'appareillage de départ-moteur

À partir de quelques informations (puissance, tension, démarrage, protection, Icc, coordination, fabricant),
l'application trouve **disjoncteur + contacteur + relais thermique** (références, réglages, normes, recommandations)
dans les tables **Schneider Electric (catalogue 2002, K124–K142 + TeSys)** et **ABB (guide technique BT, 7/106–7/113)**.

## Installation (Windows / VS Code)
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app/main.py
```
Tests : `pip install pytest` puis `pytest`.

## Pages
| Page | Usage |
|---|---|
| 🎯 Assistant de sélection | Tri en direct (fabricant → coordination → démarrage → protection → tension → puissance → Icc), fiche réponse à copier, schémas. Exemples du TD préchargés. |
| 🏭 Installation multi-moteurs | Type exercice 2 : choix justifié du démarrage pour chaque moteur, appareillage, commande semi-automatique et voyants. |
| 📚 Tables du catalogue | Toutes les lignes extraites (295 Schneider, 222 ABB), filtrables. |
| 🔌 Contacteurs TeSys | Puissances AC-3, courants AC-1, repères de bobine (ex. LC1 D32 + 24 V ~ = LC1D32B7). |
| ℹ️ Aide & normes | Définitions (type 1/2, normal/difficile…), méthode. |
| 🗂️ Ma bibliothèque | Base SQLite personnelle (Pydantic + recherche floue). |

## Ce qui vient des documents, ce qui est déduit
- Données **extraites automatiquement** du PDF Schneider (`tools/extract_schneider.py`) et **retranscrites** des pages ABB (`tools/build_abb.py`) → `app/data/*.json`.
- Schneider **étoile-triangle type 2** : absent du catalogue fourni → solution **déduite** (note (2) K124 : LC1→LC3, relais recalculé sur Ie/√3), clairement signalée. ABB fournit la table officielle.
- Tables **démarrage difficile Schneider** (classe 20, page K120) : non fournies → signalé.
- ABB : 400/415 V uniquement, moteurs à cage 4 pôles. Un choix valable pour Icc donné couvre les Icc inférieurs (ABB p. 7/104).
- Règles de choix du démarrage (≤ 5,5 kW direct, Y/Δ impossible si couplage Y…) = pratique courante, **hors documents**.

Toujours vérifier sur la plaque signalétique et dans le catalogue à jour avant toute commande.
=======
# bibliotheque_electrique
bibliotheque des reference pour depart moteur 
 
