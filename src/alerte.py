"""Étape 8 : alerte précoce. Risque de dépasser le SLA, 1 heure après l'ouverture.

Protocole fixé AVANT les résultats (docs/03_cahier_des_charges.md) :
  * apprentissage : incidents ouverts du 29/02 au 30/04/2016 ; test : mai 2016 (jamais vu) ;
  * informations : seulement la table alerte.situation_t (tout est connu à T = ouverture + 1 h) ;
  * règle simple à battre : score de 0 à 3 (score_regle) ;
  * mesure principale : précision moyenne ; mesure concrète : rappel à 20 % ;
  * verdict : « meilleur » seulement si l'intervalle bootstrap à 95 % de l'écart de
    précision moyenne (modèle - règle) est entièrement au-dessus de zéro.

Le choix entre les deux modèles candidats se fait sur une validation prise DANS la
période d'apprentissage (16-30 avril), jamais sur mai.

Usage :  python src/alerte.py
Résultats : docs/resultats/08_alerte.json et table alerte.score
"""

import json
import sys

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

from config import RACINE, connexion

SORTIE = RACINE / "docs" / "resultats" / "08_alerte.json"
GRAINE = 0
DEBUT_VALIDATION = pd.Timestamp("2016-04-16")
PART_ALERTE = 0.20          # l'équipe regarde les 20 % de tickets les plus risqués
TIRAGES_BOOTSTRAP = 1000
MIN_FREQUENCE = 30          # une valeur vue moins de 30 fois à l'apprentissage devient « autre »

CATEGORIELLES = ["etat_a_t", "categorie_a_t", "sous_categorie_a_t", "symptome_a_t", "lieu",
                 "canal", "equipe_a_t"]
NUMERIQUES = ["priorite_a_t", "impact_a_t", "urgence_a_t", "nb_maj_a_t", "nb_equipes_a_t",
              "reassignment_count_a_t", "reopen_count_a_t", "sys_mod_count_a_t",
              "minutes_depuis_derniere_maj", "heure_ouverture", "jour_ouverture",
              "charge_service_a_t", "en_attente_utilisateur_a_t", "deja_attente_utilisateur",
              "priorite_confirmee_a_t", "priorite_changee"]
VARIABLES = CATEGORIELLES + NUMERIQUES

# Libellés en français pour les raisons affichées dans Power BI.
LIBELLES = {
    "etat_a_t": "étape", "categorie_a_t": "catégorie", "sous_categorie_a_t": "sous-catégorie",
    "symptome_a_t": "symptôme", "lieu": "lieu", "canal": "canal", "equipe_a_t": "équipe",
    "priorite_a_t": "priorité", "impact_a_t": "impact", "urgence_a_t": "urgence",
    "nb_maj_a_t": "nombre de mises à jour", "nb_equipes_a_t": "nombre d'équipes",
    "reassignment_count_a_t": "réaffectations", "reopen_count_a_t": "réouvertures",
    "sys_mod_count_a_t": "compteur de mises à jour",
    "minutes_depuis_derniere_maj": "minutes sans mise à jour",
    "heure_ouverture": "heure d'ouverture", "jour_ouverture": "jour d'ouverture",
    "charge_service_a_t": "charge du service", "en_attente_utilisateur_a_t": "attente utilisateur",
    "deja_attente_utilisateur": "déjà en attente utilisateur",
    "priorite_confirmee_a_t": "priorité confirmée", "priorite_changee": "priorité modifiée",
}


# ---------------------------------------------------------------- Données

def charger() -> pd.DataFrame:
    with connexion() as conn, conn.cursor() as cur:
        cur.execute("SELECT * FROM alerte.situation_t ORDER BY incident")
        df = pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
    for c in NUMERIQUES:
        df[c] = pd.to_numeric(df[c].map(lambda v: float(v) if v is not None else np.nan))
    df["equipe_a_t"] = df["equipe_a_t"].map(lambda v: "inconnue" if pd.isna(v) else f"Équipe {int(v)}")
    for c in CATEGORIELLES:
        df[c] = df[c].fillna("inconnu").astype(str)
    df["cible"] = df["cible_depasse"].astype(int)
    return df


def regrouper_rares(apprentissage: pd.DataFrame, *autres: pd.DataFrame) -> None:
    """Valeurs rares -> « autre ». Les fréquences viennent de l'apprentissage seulement."""
    for c in CATEGORIELLES:
        gardees = set(apprentissage[c].value_counts()[lambda s: s >= MIN_FREQUENCE].index)
        for d in (apprentissage, *autres):
            d[c] = d[c].where(d[c].isin(gardees), "autre")


# ---------------------------------------------------------------- Modèles candidats

def modele_logistique():
    # Médiane de l'apprentissage pour les 156 tickets sans mise à jour à T.
    prep = ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORIELLES),
        ("num", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), NUMERIQUES)])
    return make_pipeline(prep, LogisticRegression(max_iter=2000, alpha=2.0))


def modele_arbres():
    prep = ColumnTransformer([
        ("cat", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1,
                               encoded_missing_value=-1), CATEGORIELLES),
        ("num", "passthrough", NUMERIQUES)])
    arbres = HistGradientBoostingClassifier(
        categorical_features=list(range(len(CATEGORIELLES))), learning_rate=0.05,
        max_iter=300, l2_regularization=1.0, random_state=GRAINE)
    return make_pipeline(prep, arbres)


# ---------------------------------------------------------------- Mesures

def rappel_a(score: np.ndarray, cible: np.ndarray, part: float = PART_ALERTE) -> float:
    """Part des dépassements trouvés en regardant les `part` tickets au score le plus haut.
    Les ex aequo à la frontière sont comptés en proportion (utile pour la règle, qui n'a que 4 valeurs)."""
    k = part * len(score)
    ordre = np.sort(np.unique(score))[::-1]
    trouves, pris = 0.0, 0
    for s in ordre:
        groupe = score == s
        n = groupe.sum()
        if pris + n <= k:
            trouves += cible[groupe].sum()
            pris += n
        else:
            trouves += cible[groupe].sum() * (k - pris) / n
            break
    return float(trouves / cible.sum())


def mesures(score, cible) -> dict:
    rappel = rappel_a(score, cible)
    return {"precision_moyenne": round(float(average_precision_score(cible, score)), 4),
            "rappel_a_20_pct": round(rappel, 4),
            # Parmi les tickets signalés, part qui dépasse vraiment le SLA.
            "precision_a_20_pct": round(rappel * cible.sum() / (PART_ALERTE * len(cible)), 4),
            "auc_roc": round(float(roc_auc_score(cible, score)), 4)}


def bootstrap_ecart(score_a, score_b, cible) -> dict:
    """Intervalle à 95 % de l'écart (a - b), en retirant les mêmes tickets pour les deux."""
    rng = np.random.default_rng(GRAINE)
    n = len(cible)
    ecarts_pm, ecarts_rappel = [], []
    for _ in range(TIRAGES_BOOTSTRAP):
        i = rng.integers(0, n, n)
        if cible[i].min() == cible[i].max():
            continue
        ecarts_pm.append(average_precision_score(cible[i], score_a[i]) - average_precision_score(cible[i], score_b[i]))
        ecarts_rappel.append(rappel_a(score_a[i], cible[i]) - rappel_a(score_b[i], cible[i]))
    q = lambda v: [round(float(np.percentile(v, 2.5)), 4), round(float(np.percentile(v, 97.5)), 4)]
    return {"ecart_precision_moyenne_ic95": q(ecarts_pm), "ecart_rappel_20_pct_ic95": q(ecarts_rappel),
            "tirages": len(ecarts_pm)}


# ---------------------------------------------------------------- Raisons

def raisons(modele, X: pd.DataFrame, reference: pd.DataFrame, n: int = 3) -> list[list[str]]:
    """Pour chaque ticket : les variables qui font le plus MONTER son risque.
    Méthode : on remplace une variable par sa valeur « typique » de l'apprentissage
    (la plus fréquente, ou la médiane) et on regarde de combien le risque baisse."""
    base = modele.predict_proba(X)[:, 1]
    effets = {}
    for v in VARIABLES:
        typique = reference[v].mode().iloc[0] if v in CATEGORIELLES else reference[v].median()
        X2 = X.copy()
        X2[v] = typique
        effets[v] = base - modele.predict_proba(X2)[:, 1]
    effets = pd.DataFrame(effets, index=X.index)
    sorties = []
    for idx, ligne in effets.iterrows():
        top = ligne[ligne > 0.01].sort_values(ascending=False).head(n)
        sorties.append([f"{LIBELLES[v]} : {formater(v, X.at[idx, v])} (+{eff * 100:.0f} pts)" for v, eff in top.items()])
    return sorties


PRIORITES = {1: "1 - Critique", 2: "2 - Haute", 3: "3 - Modérée", 4: "4 - Basse"}
JOURS = {1: "lundi", 2: "mardi", 3: "mercredi", 4: "jeudi", 5: "vendredi", 6: "samedi", 7: "dimanche"}
TRADUCTION = {"Category ": "Catégorie ", "Subcategory ": "Sous-catégorie ", "Symptom ": "Symptôme ",
              "Location ": "Lieu ", "Awaiting User Info": "attente utilisateur", "New": "nouveau",
              "Active": "en cours", "Awaiting Vendor": "attente fournisseur", "Phone": "téléphone"}
OUI_NON = {"en_attente_utilisateur_a_t", "deja_attente_utilisateur", "priorite_confirmee_a_t", "priorite_changee"}


def formater(variable: str, v) -> str:
    """Valeur lisible pour un responsable d'équipe (« 2 - Haute » plutôt que « 2 »)."""
    if isinstance(v, (float, np.floating)) and np.isnan(v):
        return "inconnu"
    if variable == "priorite_a_t":
        return PRIORITES.get(int(v), str(v))
    if variable == "jour_ouverture":
        return JOURS.get(int(v), str(v))
    if variable == "heure_ouverture":
        return f"{int(v)} h"
    if variable in OUI_NON:
        return "oui" if v else "non"
    if isinstance(v, (float, np.floating)):
        return f"{v:.0f}" if float(v).is_integer() else f"{v:.1f}"
    texte = str(v)
    for anglais, francais in TRADUCTION.items():
        texte = texte.replace(anglais, francais)
    return texte


# ---------------------------------------------------------------- Programme

def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    df = charger()
    appr = df[df.periode == "apprentissage"].copy()
    test = df[df.periode == "test"].copy()
    regrouper_rares(appr, test)

    # 1. Choisir le modèle sur une validation interne (16-30 avril), sans toucher à mai.
    a1 = appr[appr.ouvert_le < DEBUT_VALIDATION].copy()
    va = appr[appr.ouvert_le >= DEBUT_VALIDATION].copy()
    candidats = {"régression logistique": modele_logistique, "arbres boostés": modele_arbres}
    validation = {}
    for nom, fabrique in candidats.items():
        m = fabrique().fit(a1[VARIABLES], a1.cible)
        validation[nom] = mesures(m.predict_proba(va[VARIABLES])[:, 1], va.cible.to_numpy())
    validation["règle simple"] = mesures(va.score_regle.to_numpy(), va.cible.to_numpy())
    choisi = max(candidats, key=lambda k: validation[k]["precision_moyenne"])

    # 2. Réentraîner le modèle choisi sur toute la période d'apprentissage, puis tester UNE fois sur mai.
    modele = candidats[choisi]().fit(appr[VARIABLES], appr.cible)
    y = test.cible.to_numpy()
    risque = modele.predict_proba(test[VARIABLES])[:, 1]
    regle = test.score_regle.to_numpy().astype(float)
    res_modele, res_regle = mesures(risque, y), mesures(regle, y)
    ic = bootstrap_ecart(risque, regle, y)
    meilleur = ic["ecart_precision_moyenne_ic95"][0] > 0

    # 3. Analyse ajoutée APRÈS avoir vu la rupture de mars (exploratoire, hors protocole) :
    #    apprendre seulement sur avril.
    avril = appr[appr.ouvert_le >= pd.Timestamp("2016-04-01")].copy()
    m_avril = candidats[choisi]().fit(avril[VARIABLES], avril.cible)
    res_avril = mesures(m_avril.predict_proba(test[VARIABLES])[:, 1], y)

    # 4. Raisons et écriture dans la base (tickets de mai, pour la page Power BI).
    test["risque"] = risque
    test["raisons"] = raisons(modele, test[VARIABLES], appr[VARIABLES])
    test["rang_risque"] = test.risque.rank(ascending=False, method="first").astype(int)
    test["dans_les_20_pct"] = test.rang_risque <= PART_ALERTE * len(test)
    ecrire_scores(test)

    resultat = {
        "protocole": "apprentissage 29/02-30/04/2016, test mai 2016, informations connues à ouverture + 1 h",
        "tickets": {"apprentissage": len(appr), "test": len(test)},
        "taux_depassement": {"apprentissage": round(float(appr.cible.mean()), 4),
                             "test": round(float(test.cible.mean()), 4)},
        "validation_interne_16_30_avril": validation,
        "modele_choisi": choisi,
        "test_mai": {"modele": res_modele, "regle_simple": res_regle, "hasard_precision_moyenne": round(float(y.mean()), 4)},
        "bootstrap_modele_moins_regle": ic,
        "verdict": ("le modèle fait mieux que la règle simple" if meilleur
                    else "le modèle ne fait PAS mieux que la règle simple de façon prouvée"),
        "exploratoire_apprentissage_avril_seul": {"modele": res_avril,
            "attention": "analyse ajoutée après avoir vu la rupture de mars : ne remplace pas le protocole"},
        "tickets_alerte_mai": int(test.dans_les_20_pct.sum()),
    }
    SORTIE.write_text(json.dumps(resultat, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(resultat, ensure_ascii=False, indent=2))


def ecrire_scores(test: pd.DataFrame) -> None:
    with connexion() as conn, conn.cursor() as cur:
        cur.execute("""DROP TABLE IF EXISTS alerte.score;
                       CREATE TABLE alerte.score (
                           incident text PRIMARY KEY REFERENCES etoile.fait_incident,
                           ouvert_le timestamp NOT NULL,
                           instant_t timestamp NOT NULL,
                           risque numeric(6, 4) NOT NULL,
                           rang_risque int NOT NULL,
                           dans_les_20_pct boolean NOT NULL,
                           score_regle smallint NOT NULL,
                           raison_1 text, raison_2 text, raison_3 text,
                           depasse_reellement boolean NOT NULL)""")
        with cur.copy("COPY alerte.score FROM STDIN") as copie:
            for r in test.itertuples():
                rs = (list(r.raisons) + [None] * 3)[:3]
                copie.write_row((r.incident, r.ouvert_le, r.instant_t, round(float(r.risque), 4),
                                 int(r.rang_risque), bool(r.dans_les_20_pct), int(r.score_regle),
                                 *rs, bool(r.cible)))


if __name__ == "__main__":
    main()
