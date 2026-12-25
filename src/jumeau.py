"""Étape 9 : le jumeau numérique du service informatique (SimPy).

Le principe (les hypothèses et leurs effets sont dans docs/09_jumeau.md) :
  * les ARRIVÉES sont les vraies ouvertures de tickets, rejouées telles quelles :
    le jumeau ne prédit pas le volume, il prédit ce que devient le flux ;
  * chaque ticket simulé suit le PARCOURS d'un ticket réel « comparable » de la période
    de réglage (même priorité d'ouverture, même première ligne d'équipe, même créneau
    d'ouverture), tiré au hasard. Un parcours = la suite des passages (équipe, étape, temps écoulé) ;
  * hypothèse de CHARGE : sur les étapes « Nouveau » et « En cours », le temps est multiplié par
    (charge de l'équipe / charge de référence) ** gamma. Avec gamma = 0 (choix de base),
    le temps d'une case ne dépend pas de la charge ;
  * le VERDICT SLA d'un ticket simulé : délai <= seuil de sa priorité finale, le seuil étant
    appris sur la période de réglage (le délai promis n'est pas dans les données) ;
  * les ACTIONS Lean modifient le parcours tiré, sur une part des tickets concernés
    (efficacité supposée 25, 50 ou 75 %).

Protocole (fixé à l'étape 3, complété avant les résultats à l'étape 9) :
  * réglage officiel sur mars-avril, vérification sur mai ;
  * variante annoncée, ajoutée après avoir vu la rupture de mars : réglage sur avril seul ;
  * le simulateur (Power BI) utilise le réglage dont l'écart sur le délai médian de mai est le plus petit.

Usage :  python src/jumeau.py [--simulations 100]
Résultats : schéma jumeau dans PostgreSQL et docs/resultats/09_jumeau.json
"""

import argparse
import json
import os
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
import simpy

from config import RACINE, connexion

SORTIE = RACINE / "docs" / "resultats" / "09_jumeau.json"
GRAINE = 0

REGLAGES = {
    "mars_avril": (pd.Timestamp("2016-02-29"), pd.Timestamp("2016-05-01")),  # protocole écrit
    "avril": (pd.Timestamp("2016-04-01"), pd.Timestamp("2016-05-01")),       # variante annoncée
}
CIBLE = (pd.Timestamp("2016-05-01"), pd.Timestamp("2016-06-01"))
# Le jumeau démarre vide : on rejoue aussi les 2 semaines d'avant, sans les mesurer (chauffe).
DEBUT_CHAUFFE = pd.Timestamp("2016-04-17")

ETATS_EQUIPE = (1, 2)          # Nouveau, En cours : l'équipe a le ticket en main
ATTENTE_UTILISATEUR = 3
DEBUT_NON_ENREGISTRE = 0       # temps entre l'ouverture et la 1re mise à jour enregistrée
EFFECTIF_MIN = 30              # un groupe de tickets comparables doit en compter au moins 30
EFFICACITES = (25, 50, 75)
GAMMA_FORT = 0.5
COUT_CHECKLIST_H = 0.25        # sensibilité : remplir la check-list prend 15 minutes par ticket

ACTIONS = {
    "A": "Bonne équipe dès l'ouverture",
    "B": "Fin du ping-pong",
    "C": "Check-list à l'ouverture",
}

# Clés de tirage : du plus précis au plus large (repli si moins de EFFECTIF_MIN tickets).
CLES = {
    "base": [("prio", "ligne", "creneau"), ("prio", "creneau"), ("prio",)],
    "sans_horaires": [("prio", "ligne"), ("prio",)],
    "sans_ligne": [("prio", "creneau"), ("prio",)],
}


# ---------------------------------------------------------------- Données

def creneau(t: pd.Timestamp) -> str:
    if t.day_of_week >= 5:
        return "week-end"
    h = t.hour
    if h < 7:
        return "nuit (0-7 h)"
    if h < 12:
        return "matin (7-12 h)"
    if h < 15:
        return "début d'après-midi (12-15 h)"
    if h < 19:
        return "fin de journée (15-19 h)"
    return "soir (19-24 h)"


def lire(cur, sql: str) -> pd.DataFrame:
    cur.execute(sql)
    return pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])


def charger() -> tuple[pd.DataFrame, dict, dict]:
    """Les tickets résolus, leur parcours, et la ligne Makigami de chaque équipe."""
    with connexion() as conn, conn.cursor() as cur:
        inc = lire(cur, """
            SELECT incident, ouvert_le, delai_resolution_h::float8 AS delai_h, sla_respecte,
                   priorite_id, coalesce(priorite_ouverture_id, priorite_id) AS prio
            FROM etoile.fait_incident
            WHERE resolu_le_effectif IS NOT NULL
            ORDER BY ouvert_le, incident""")
        pas = lire(cur, """
            SELECT p.incident, p.equipe_id, p.etat_id, coalesce(p.duree_h, 0)::float8 AS duree_h
            FROM makigami.passage p JOIN etoile.fait_incident i USING (incident)
            WHERE i.resolu_le_effectif IS NOT NULL AND p.debut < i.resolu_le_effectif
            ORDER BY p.incident, p.num_passage""")
        # La première équipe, lue sur tout le journal (certains tickets sont résolus dès la 1re mise à jour).
        prem = dict(lire(cur, """
            SELECT DISTINCT ON (incident) incident, equipe_id FROM makigami.passage
            WHERE equipe_id <> 0 ORDER BY incident, num_passage""").itertuples(index=False))
        lignes = dict(lire(cur, "SELECT equipe_id, ligne FROM makigami.ligne_equipe").itertuples(index=False))

    parcours = defaultdict(list)
    for k, eq, et, d in zip(pas.incident, pas.equipe_id.astype(int), pas.etat_id.astype(int), pas.duree_h):
        parcours[k].append((eq, et, float(d)))
    inc["parcours"] = [ajuster(parcours.get(k, []), d) for k, d in zip(inc.incident, inc.delai_h)]
    inc["ligne"] = [lignes[prem[k]] if k in prem else "Sans équipe" for k in inc.incident]
    inc["creneau"] = inc.ouvert_le.map(creneau)
    inc["sla_respecte"] = inc.sla_respecte.astype(bool)
    return inc, lignes


def ajuster(p: list, delai_h: float) -> list:
    """Rend la somme du parcours égale au vrai délai.
    Il manque du temps : c'est celui d'avant la 1re mise à jour enregistrée, gardé en tête.
    Il y a trop de temps : la 1re mise à jour est datée avant l'ouverture ; on retire ce surplus au début."""
    reste = delai_h - sum(d for _, _, d in p)
    if reste > 1e-9:
        return [(0, DEBUT_NON_ENREGISTRE, reste)] + p
    p, a_retirer = list(p), -reste
    for i, (eq, et, d) in enumerate(p):
        if a_retirer <= 1e-9:
            break
        coupe = min(d, a_retirer)
        p[i] = (eq, et, d - coupe)
        a_retirer -= coupe
    return p


# ---------------------------------------------------------------- Actions Lean (sur un parcours)

def action_a(p: list) -> list:
    """Bonne équipe dès l'ouverture : seule l'équipe qui résout garde ses passages."""
    equipes = {eq for eq, _, _ in p if eq}
    if len(equipes) < 2:
        return p
    resolveur = next(eq for eq, _, _ in reversed(p) if eq)
    return [x for x in p if x[0] in (0, resolveur)]


def action_b(p: list) -> list:
    """Fin du ping-pong : les détours A -> B -> A sont supprimés (le ticket reste chez A)."""
    p = list(p)
    i = 0
    while i < len(p):
        eq = p[i][0]
        if eq:
            j = max(k for k in range(i, len(p)) if p[k][0] == eq)
            p = p[:i] + [x for x in p[i:j] if x[0] == eq] + p[j:]
        i += 1
    return p


def action_c(p: list) -> list:
    """Check-list à l'ouverture : plus d'attente des informations de l'utilisateur."""
    return [x for x in p if x[1] != ATTENTE_UTILISATEUR]


FONCTIONS = {"A": action_a, "B": action_b, "C": action_c}


# ---------------------------------------------------------------- Verdict SLA

def seuil_optimal(delais: np.ndarray, respecte: np.ndarray) -> tuple[float, float]:
    """Le seuil de délai qui reproduit le mieux le verdict : (seuil, part d'accord)."""
    ordre = np.argsort(delais, kind="stable")
    d, r = delais[ordre], respecte[ordre].astype(int)
    n = len(d)
    # accord(t = d[i]) = respectés avec délai <= t  +  dépassés avec délai > t
    resp_cum = np.cumsum(r)
    dep_apres = (n - np.arange(1, n + 1)) - (resp_cum[-1] - resp_cum)
    accord = resp_cum + dep_apres
    # un seuil ne peut couper qu'entre deux délais différents
    dernier = np.r_[d[1:] != d[:-1], True]
    i = np.flatnonzero(dernier)[np.argmax(accord[dernier])]
    return float(d[i]), float(accord[i] / n)


def apprendre_seuils(reglage: pd.DataFrame) -> dict:
    return {int(p): seuil_optimal(g.delai_h.to_numpy(), g.sla_respecte.to_numpy())
            for p, g in reglage.groupby("priorite_id")}


# ---------------------------------------------------------------- Élasticité observée

def estimer_elasticite(inc: pd.DataFrame) -> float:
    """Lien observé (pas une cause) entre la charge d'une équipe et le temps de ses étapes
    « Nouveau » / « En cours » : pente de log(temps) sur log(charge), à l'intérieur de chaque équipe."""
    lignes = []
    for ouvert, p in zip(inc.ouvert_le, inc.parcours):
        t = ouvert.timestamp() / 3600          # en heures
        for eq, et, d in p:
            if eq and et in ETATS_EQUIPE:
                lignes.append((eq, et, t, t + d, d))
            t = t + d
    a = pd.DataFrame(lignes, columns=["equipe", "etape", "debut", "fin", "d"])
    morceaux = []
    for _, g in a.groupby("equipe"):
        if len(g) < 500:
            continue
        deb, fin = np.sort(g.debut.to_numpy()), np.sort(g.fin.to_numpy())
        charge = (np.searchsorted(deb, g.debut.to_numpy(), side="right")
                  - np.searchsorted(fin, g.debut.to_numpy(), side="right"))
        morceaux.append(g.assign(charge=charge))
    x = pd.concat(morceaux)
    x = x[(x.d > 0) & (x.charge > 0)]
    ly, lc = np.log(x.d), np.log(x.charge)
    ly = ly - ly.groupby([x.equipe, x.etape]).transform("mean")
    lc = lc - lc.groupby([x.equipe, x.etape]).transform("mean")
    return float((ly * lc).sum() / (lc ** 2).sum())


# ---------------------------------------------------------------- Le jumeau (SimPy)

def simuler(parcours: list, debuts_h: np.ndarray, mesure: np.ndarray, gamma: float = 0.0,
            charge_ref: dict | None = None):
    """Rejoue les tickets. Renvoie les délais, les heures par case et la charge vue par équipe."""
    env = simpy.Environment()
    charge = defaultdict(int)
    delais = np.zeros(len(parcours))
    heures = defaultdict(float)
    vue = defaultdict(list)

    def ticket(i):
        yield env.timeout(debuts_h[i])
        for eq, et, d in parcours[i]:
            if eq and et in ETATS_EQUIPE:
                charge[eq] += 1
                if mesure[i]:
                    vue[eq].append(charge[eq])
                if gamma and charge_ref and eq in charge_ref:
                    d = d * (charge[eq] / charge_ref[eq]) ** gamma
                yield env.timeout(d)
                charge[eq] -= 1
            else:
                yield env.timeout(d)
            if mesure[i] and et != DEBUT_NON_ENREGISTRE:
                heures[(eq, et)] += d
        delais[i] = env.now - debuts_h[i]

    for i in range(len(parcours)):
        env.process(ticket(i))
    env.run()
    return delais, heures, vue


# Données partagées par les processus de calcul (remplies une fois par processus).
_D: dict = {}


def _init(donnees: dict) -> None:
    _D.update(donnees)


def tirer(reglage: str, hypothese_tirage: str, s: int) -> np.ndarray:
    """Pour chaque arrivée, l'indice d'un ticket comparable de la période de réglage."""
    rng = np.random.default_rng([GRAINE, s])
    groupes = _D["groupes"][(reglage, hypothese_tirage)]
    return np.array([g[rng.integers(len(g))] for g in groupes])


def un_run(tache: tuple) -> dict:
    reglage, hyp, scenario, s = tache
    tirage = "base" if hyp not in CLES else hyp
    gamma = {"charge_observee": _D["gamma_estime"][reglage], "charge_forte": GAMMA_FORT}.get(hyp, 0.0)
    idx = tirer(reglage, tirage, s)
    modele = _D["modeles"][reglage]
    if scenario == "REF":
        parcours = [modele["parcours"][k] for k in idx]
    else:
        action, eff = scenario[0], int(scenario[1:]) / 100
        u = np.random.default_rng([GRAINE, s, 1]).random(len(idx))
        modifie = modele["actions"][action]
        parcours = [modifie[k] if u[i] < eff else modele["parcours"][k] for i, k in enumerate(idx)]
        if hyp == "cout_checklist" and action == "C":
            parcours = [[(p[0][0], p[0][1], p[0][2] + COUT_CHECKLIST_H)] + p[1:] if p else p
                        for p in parcours]
    mesure = _D["mesure"]
    delais, heures, vue = simuler(parcours, _D["debuts_h"], mesure, gamma,
                                  _D["charge_ref"].get(reglage) if gamma else None)
    d = delais[mesure]
    prio = modele["prio_finale"][idx][mesure]
    seuils = np.array([modele["seuils"].get(int(p), (np.inf, 0))[0] for p in prio])
    return {
        "reglage": reglage, "hypothese": hyp, "scenario": scenario, "simulation": s,
        "delai_median_h": float(np.median(d)), "delai_p90_h": float(np.quantile(d, 0.9)),
        "taux_sla_pct": float(100 * np.mean(d <= seuils)), "nb_tickets": int(mesure.sum()),
        "heures": dict(heures) if hyp == "base" else None,
        "charge_vue": {k: float(np.mean(v)) for k, v in vue.items()} if (hyp == "base" and scenario == "REF") else None,
    }


# ---------------------------------------------------------------- Préparation

def preparer(inc: pd.DataFrame) -> dict:
    arr = inc[(inc.ouvert_le >= DEBUT_CHAUFFE) & (inc.ouvert_le < CIBLE[1])].reset_index(drop=True)
    debuts_h = ((arr.ouvert_le - DEBUT_CHAUFFE).dt.total_seconds() / 3600).to_numpy()
    mesure = (arr.ouvert_le >= CIBLE[0]).to_numpy()

    modeles, groupes, gamma_estime = {}, {}, {}
    for nom, (debut, fin) in REGLAGES.items():
        reg = inc[(inc.ouvert_le >= debut) & (inc.ouvert_le < fin)].reset_index(drop=True)
        modeles[nom] = {
            "parcours": list(reg.parcours),
            "actions": {a: [f(p) for p in reg.parcours] for a, f in FONCTIONS.items()},
            "prio_finale": reg.priorite_id.to_numpy(),
            "seuils": apprendre_seuils(reg),
            "n": len(reg),
        }
        gamma_estime[nom] = round(estimer_elasticite(reg), 2)
        for hyp, niveaux in CLES.items():
            index = {cle: {(k if isinstance(k, tuple) else (k,)): v
                           for k, v in reg.groupby(list(cle)).indices.items()} for cle in niveaux}
            liste = []
            for r in arr.itertuples():
                for cle in niveaux:
                    g = index[cle].get(tuple(getattr(r, c) for c in cle))
                    if g is not None and len(g) >= EFFECTIF_MIN:
                        break
                else:
                    g = np.arange(len(reg))
                liste.append(g)
            groupes[(nom, hyp)] = liste
    return {"debuts_h": debuts_h, "mesure": mesure, "modeles": modeles, "groupes": groupes,
            "gamma_estime": gamma_estime, "charge_ref": {}}


def lancer(executeur, taches: list) -> list:
    return list(executeur.map(un_run, taches, chunksize=4))


def fourchette(x) -> tuple[float, float, float]:
    q = np.quantile(np.asarray(x, dtype=float), [0.05, 0.5, 0.95])
    return tuple(round(float(v), 4) for v in q)


# ---------------------------------------------------------------- Programme

def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--simulations", type=int, default=100)
    ap.add_argument("--processus", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    args = ap.parse_args()
    n = args.simulations

    inc, lignes = charger()
    donnees = preparer(inc)
    cible = inc[(inc.ouvert_le >= CIBLE[0]) & (inc.ouvert_le < CIBLE[1])]
    reel = {"delai_median_h": float(cible.delai_h.median()),
            "delai_p90_h": float(cible.delai_h.quantile(0.9)),
            "taux_sla_pct": float(100 * cible.sla_respecte.mean())}

    # Erreur propre au verdict : la règle « délai <= seuil » appliquée aux VRAIS délais de mai.
    erreur_verdict = {}
    for nom, m in donnees["modeles"].items():
        s = cible.priorite_id.map(lambda p: m["seuils"].get(int(p), (np.inf, 0))[0])
        erreur_verdict[nom] = {
            "taux_sla_regle_sur_vrais_delais_pct": round(float(100 * (cible.delai_h <= s).mean()), 2),
            "accord_ticket_par_ticket_pct": round(float(100 * ((cible.delai_h <= s) == cible.sla_respecte).mean()), 2),
        }

    resultats = []
    with ProcessPoolExecutor(args.processus, initializer=_init, initargs=(donnees,)) as ex:
        # 1. Charge de référence (pour l'hypothèse de charge) : jumeau sans action, gamma = 0.
        # 2. Vérification sur mai, pour chaque réglage et chaque hypothèse.
        hyps_verif = ["base", "sans_horaires", "sans_ligne", "charge_observee", "charge_forte"]
        base = lancer(ex, [(r, "base", "REF", s) for r in REGLAGES for s in range(n)])
        charge_ref = {}
        for r in REGLAGES:
            cumul = defaultdict(list)
            for x in base:
                if x["reglage"] == r:
                    for k, v in x["charge_vue"].items():
                        cumul[k].append(v)
            charge_ref[r] = {k: float(np.mean(v)) for k, v in cumul.items()}
        donnees["charge_ref"] = charge_ref
    # Les processus doivent connaître la charge de référence : on relance un pool.
    with ProcessPoolExecutor(args.processus, initializer=_init, initargs=(donnees,)) as ex:
        autres = lancer(ex, [(r, h, "REF", s) for r in REGLAGES for h in hyps_verif[1:] for s in range(n)])
        resultats = base + autres

        validation = []
        for r in REGLAGES:
            for h in hyps_verif:
                runs = [x for x in resultats if x["reglage"] == r and x["hypothese"] == h]
                for ind in ("delai_median_h", "delai_p90_h", "taux_sla_pct"):
                    p5, p50, p95 = fourchette([x[ind] for x in runs])
                    v = reel[ind]
                    validation.append({
                        "reglage": r, "hypothese": h, "indicateur": ind, "reel": round(v, 4),
                        "p5": p5, "p50": p50, "p95": p95,
                        "ecart_relatif_pct": round(100 * abs(p50 - v) / v, 2),
                        "dans_fourchette": bool(p5 <= v <= p95),
                    })

        def ecart(r):
            return next(v["ecart_relatif_pct"] for v in validation
                        if v["reglage"] == r and v["hypothese"] == "base" and v["indicateur"] == "delai_median_h")
        retenu = min(REGLAGES, key=lambda r: (ecart(r), r != "mars_avril"))

        # 3. Les 3 actions x 3 niveaux, sur le réglage retenu, avec les mêmes tirages que la référence.
        scenarios = ["REF"] + [f"{a}{e}" for a in ACTIONS for e in EFFICACITES]
        taches = [(retenu, "base", sc, s) for sc in scenarios[1:] for s in range(n)]
        taches += [(retenu, h, sc, s) for h in ("charge_observee", "charge_forte") for sc in scenarios[1:] for s in range(n)]
        taches += [(retenu, "cout_checklist", sc, s) for sc in scenarios if sc.startswith("C") for s in range(n)]
        actions_res = lancer(ex, taches)
    resultats += actions_res

    # Référence de chaque hypothèse (cout_checklist : la référence est celle de base).
    def runs(h, sc):
        return {x["simulation"]: x for x in resultats
                if x["reglage"] == retenu and x["hypothese"] == h and x["scenario"] == sc}

    resume = []
    for h in ("base", "charge_observee", "charge_forte", "cout_checklist"):
        ref = runs("base" if h == "cout_checklist" else h, "REF")
        for sc in scenarios:
            cur = runs(h, sc) if not (h == "cout_checklist" and sc == "REF") else ref
            if not cur or (h == "cout_checklist" and not sc.startswith("C") and sc != "REF"):
                continue
            for ind in ("delai_median_h", "delai_p90_h", "taux_sla_pct"):
                niveau = fourchette([cur[s][ind] for s in cur])
                gain = fourchette([cur[s][ind] - ref[s][ind] for s in cur])
                resume.append({"reglage": retenu, "hypothese": h, "scenario": sc, "indicateur": ind,
                               "p5": niveau[0], "p50": niveau[1], "p95": niveau[2],
                               "gain_p5": gain[0], "gain_p50": gain[1], "gain_p95": gain[2]})

    carte = carte_moyenne([x for x in resultats if x["reglage"] == retenu and x["hypothese"] == "base"], lignes)

    ecrire(resultats, validation, resume, carte, scenarios, retenu, n)

    sortie = {
        "principe": "arrivées réelles rejouées ; parcours tirés parmi des tickets comparables du réglage ; SimPy",
        "nb_simulations_par_cas": n,
        "periode_mesuree": "tickets ouverts en mai 2016 (chauffe : 17-30 avril, non mesurée)",
        "tickets": {"reglage_" + k: m["n"] for k, m in donnees["modeles"].items()} | {"mai": int(donnees["mesure"].sum())},
        "reel_mai": {k: round(v, 4) for k, v in reel.items()},
        "seuils_sla_h": {r: {str(p): {"seuil_h": round(s, 3), "accord_pct": round(100 * a, 2)}
                             for p, (s, a) in m["seuils"].items()} for r, m in donnees["modeles"].items()},
        "erreur_du_verdict_sur_mai": erreur_verdict,
        "elasticite_charge_observee": donnees["gamma_estime"],
        "gamma_fort": GAMMA_FORT,
        "validation": validation,
        "cible_ecart_delai_median_pct": 15,
        "reglage_retenu_pour_le_simulateur": retenu,
        "regle_de_choix": "le plus petit écart sur le délai médian de mai (fixée avant les résultats)",
        "actions": resume,
    }
    print(json.dumps({k: v for k, v in sortie.items() if k not in ("actions",)}, ensure_ascii=False, indent=2))
    if n >= 100:
        SORTIE.write_text(json.dumps(sortie, ensure_ascii=False, indent=2), encoding="utf-8")
    else:
        # Mode rapide (GitHub Actions) : la base est remplie pour les tests, mais le résultat
        # publié, calculé sur au moins 100 simulations, n'est pas écrasé.
        print(f"Mode rapide ({n} simulations) : {SORTIE.name} n'est pas réécrit.")


def carte_moyenne(runs_base: list, lignes: dict) -> list:
    """Heures moyennes par case (ligne x étape) pour chaque scénario, sur les tickets de mai."""
    par_sc = defaultdict(lambda: defaultdict(float))
    nb = defaultdict(int)
    for x in runs_base:
        nb[x["scenario"]] += 1
        for (eq, et), h in x["heures"].items():
            par_sc[x["scenario"]][(lignes.get(eq, "Autres équipes"), et)] += h
    lignes_sortie = []
    for sc, cases in par_sc.items():
        total = sum(cases.values())
        for (ligne, et), h in cases.items():
            lignes_sortie.append((sc, ligne, et, round(h / nb[sc], 2), round(100 * h / total, 3)))
    return lignes_sortie


def ecrire(resultats, validation, resume, carte, scenarios, retenu, n) -> None:
    with connexion() as conn, conn.cursor() as cur:
        cur.execute("""
            DROP SCHEMA IF EXISTS jumeau CASCADE;
            CREATE SCHEMA jumeau;
            CREATE TABLE jumeau.parametre (cle text PRIMARY KEY, valeur text NOT NULL);
            CREATE TABLE jumeau.scenario (
                scenario_id text PRIMARY KEY, ordre int NOT NULL, action text,
                efficacite_pct int, libelle text NOT NULL);
            CREATE TABLE jumeau.simulation (
                reglage text, hypothese text, scenario_id text REFERENCES jumeau.scenario,
                simulation int, delai_median_h numeric, delai_p90_h numeric, taux_sla_pct numeric,
                nb_tickets int, PRIMARY KEY (reglage, hypothese, scenario_id, simulation));
            CREATE TABLE jumeau.validation (
                reglage text, hypothese text, indicateur text, reel numeric,
                p5 numeric, p50 numeric, p95 numeric, ecart_relatif_pct numeric,
                dans_fourchette boolean, PRIMARY KEY (reglage, hypothese, indicateur));
            CREATE TABLE jumeau.resume (
                reglage text, hypothese text, scenario_id text REFERENCES jumeau.scenario,
                indicateur text, p5 numeric, p50 numeric, p95 numeric,
                gain_p5 numeric, gain_p50 numeric, gain_p95 numeric,
                PRIMARY KEY (reglage, hypothese, scenario_id, indicateur));
            CREATE TABLE jumeau.carte (
                scenario_id text REFERENCES jumeau.scenario, ligne text, etat_id smallint
                REFERENCES etoile.dim_etat, heures_moyennes numeric, part_du_temps_pct numeric,
                PRIMARY KEY (scenario_id, ligne, etat_id));""")
        for i, sc in enumerate(scenarios):
            if sc == "REF":
                cur.execute("INSERT INTO jumeau.scenario VALUES (%s, %s, NULL, NULL, %s)",
                            (sc, i, "Référence (sans action)"))
            else:
                cur.execute("INSERT INTO jumeau.scenario VALUES (%s, %s, %s, %s, %s)",
                            (sc, i, ACTIONS[sc[0]], int(sc[1:]), f"{sc[0]}. {ACTIONS[sc[0]]} ({sc[1:]} %)"))
        cur.executemany("INSERT INTO jumeau.parametre VALUES (%s, %s)", [
            ("nb_simulations", str(n)), ("reglage_retenu", retenu),
            ("periode_mesuree", "mai 2016"), ("cout_checklist_h", str(COUT_CHECKLIST_H))])
        with cur.copy("COPY jumeau.simulation FROM STDIN") as c:
            for x in resultats:
                c.write_row((x["reglage"], x["hypothese"], x["scenario"], x["simulation"],
                             x["delai_median_h"], x["delai_p90_h"], x["taux_sla_pct"], x["nb_tickets"]))
        with cur.copy("COPY jumeau.validation FROM STDIN") as c:
            for v in validation:
                c.write_row(tuple(v.values()))
        with cur.copy("COPY jumeau.resume FROM STDIN") as c:
            for v in resume:
                c.write_row(tuple(v.values()))
        with cur.copy("COPY jumeau.carte FROM STDIN") as c:
            for row in carte:
                c.write_row(row)


if __name__ == "__main__":
    main()
