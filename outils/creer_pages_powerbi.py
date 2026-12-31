"""Écrit les pages Makigami, Tickets à risque et Simulateur du rapport Power BI (format PBIR).

Le serveur MCP Power BI ne crée pas les pages. Le format .pbip enregistre chaque visuel dans
un fichier JSON : ce script les écrit, à partir des noms exacts des tables et des mesures.

Usage (Power BI Desktop FERMÉ, sinon il écrasera ces fichiers en enregistrant) :
    python outils/creer_pages_powerbi.py
Relancer le script remplace les 3 pages (mêmes identifiants). Sur la page Direction, faite dans Power BI Desktop,
il ne change que des noms affichés.
"""

import json
from pathlib import Path

RAPPORT = Path(__file__).resolve().parent.parent / "powerbi" / "Flux Clair.Report" / "definition"
SCHEMA_VISUEL = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.16.0/schema.json"
SCHEMA_PAGE = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.2.0/schema.json"

ROUGE = "'#D64550'"
BLANC = "'#FFFFFF'"
VERT = "'#2E9E5B'"


# ---------------------------------------------------------------- Champs

def mesure(table, nom):
    return {"field": {"Measure": {"Expression": {"SourceRef": {"Entity": table}}, "Property": nom}},
            "queryRef": f"{table}.{nom}", "nativeQueryRef": nom}


def colonne(table, nom, active=False, affiche=None):
    p = {"field": {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": nom}},
         "queryRef": f"{table}.{nom}", "nativeQueryRef": nom}
    if active:
        p["active"] = True
    if affiche:
        p["displayName"] = affiche  # nom lisible dans le visuel, à la place du nom technique
    return p


def somme(table, nom, affiche=None):
    p = {"field": {"Aggregation": {"Expression": {"Column": {"Expression": {"SourceRef": {"Entity": table}},
                                                                 "Property": nom}}, "Function": 0}},
         "queryRef": f"Sum({table}.{nom})", "nativeQueryRef": f"Somme de {nom}"}
    if affiche:
        p["displayName"] = affiche
    return p


def litteral(v):
    return {"expr": {"Literal": {"Value": v}}}


def degrade(table, nom, couleur_max=ROUGE):
    """Couleur de fond de 0 (blanc) au maximum : la carte de chaleur du Makigami."""
    return [{
        "properties": {"backColor": {"solid": {"color": {"expr": {"FillRule": {
            "Input": {"Measure": {"Expression": {"SourceRef": {"Entity": table}}, "Property": nom}},
            "FillRule": {"linearGradient2": {
                "min": {"color": {"Literal": {"Value": BLANC}}},
                "max": {"color": {"Literal": {"Value": couleur_max}}},
                "nullColoringStrategy": {"strategy": {"Literal": {"Value": "'asZero'"}}}}}}}}}}},
        "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": f"{table}.{nom}"},
    }]


# ---------------------------------------------------------------- Visuels

def conteneur(nom, x, y, w, h, z, visuel, filtres=None):
    v = {"$schema": SCHEMA_VISUEL, "name": nom,
         "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z},
         "visual": visuel}
    if filtres:
        v["filterConfig"] = {"filters": filtres}
    return v


def titre(texte):
    return {"title": [{"properties": {"show": litteral("true"), "text": litteral("'" + texte.replace("'", "''") + "'")}}]}


def carte(table, nom):
    # Remarque : Power BI Desktop affiche les grands nombres en milliers (« 4K »). Une propriété
    # « displayUnits » écrite ici a été retirée par Power BI à l'enregistrement : elle n'est pas
    # reconnue pour ce visuel, on garde donc l'affichage par défaut.
    return {"visualType": "cardVisual",
            "query": {"queryState": {"Data": {"projections": [mesure(table, nom)]}}},
            "drillFilterOtherVisuals": True}


def segment(table, nom, choix_unique=False, entete=None):
    objets = {"data": [{"properties": {"mode": litteral("'Basic'")}}], "general": [{"properties": {}}]}
    if entete:
        objets["header"] = [{"properties": {"text": litteral("'" + entete.replace("'", "''") + "'")}}]
    if choix_unique:
        objets["selection"] = [{"properties": {"singleSelect": litteral("true")}}]
    return {"visualType": "slicer",
            "query": {"queryState": {"Values": {"projections": [colonne(table, nom, active=True)]}}},
            "objects": objets, "drillFilterOtherVisuals": True}


def texte(t, taille="14pt", gras=False):
    style = {"fontSize": taille}
    if gras:
        style["fontWeight"] = "bold"
    return {"visualType": "textbox",
            "objects": {"general": [{"properties": {"paragraphs": [
                {"textRuns": [{"value": ligne, "textStyle": style}]} for ligne in t.split("\n")]}}]},
            "drillFilterOtherVisuals": True}


def matrice(valeurs, titre_txt, couleur=None):
    objets = {"values": degrade(*couleur)} if couleur else {}
    return {"visualType": "pivotTable",
            "query": {"queryState": {
                "Rows": {"projections": [colonne("Lignes de la carte", "ligne", active=True)]},
                "Columns": {"projections": [colonne("Étapes", "libelle", active=True)]},
                "Values": {"projections": valeurs}}},
            "objects": objets, "visualContainerObjects": titre(titre_txt),
            "drillFilterOtherVisuals": True}


def tableau(colonnes, titre_txt, tri=None):
    q = {"queryState": {"Values": {"projections": colonnes}}}
    if tri:
        q["sortDefinition"] = {"sort": [{"field": tri[0], "direction": tri[1]}], "isDefaultSort": False}
    return {"visualType": "tableEx", "query": q, "visualContainerObjects": titre(titre_txt),
            "drillFilterOtherVisuals": True}


def barres(categorie, valeur, titre_txt):
    return {"visualType": "clusteredBarChart",
            "query": {"queryState": {"Category": {"projections": [categorie]},
                                     "Y": {"projections": [valeur]}}},
            "visualContainerObjects": titre(titre_txt), "drillFilterOtherVisuals": True}


def filtre_egal(table, nom, valeur_dax, id_filtre):
    return {"name": id_filtre,
            "field": {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": nom}},
            "type": "Categorical",
            "filter": {"Version": 2, "From": [{"Name": "f", "Entity": table, "Type": 0}],
                       "Where": [{"Condition": {"In": {
                           "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "f"}}, "Property": nom}}],
                           "Values": [[{"Literal": {"Value": valeur_dax}}]]}}}]}}


# ---------------------------------------------------------------- Les 3 pages

NOTE_DONNEES = "Données issues de ServiceNow (UCI, CC BY 4.0). Projet personnel, sans lien officiel avec ServiceNow."


def page_makigami():
    v = []
    v.append(("a1b2c3d4e5f60718a001", 20, 10, 1400, 60, texte("Carte Makigami : équipes en lignes, étapes en colonnes, part du temps écoulé", "24pt", True)))
    v.append(("a1b2c3d4e5f60718a002", 1440, 0, 220, 190, segment("Dates", "libelle_mois", entete="Mois d'ouverture")))
    v.append(("a1b2c3d4e5f60718a003", 1680, 0, 220, 190, segment("Priorités", "libelle", entete="Priorité finale")))
    cartes = [("Parcours", "Passages entre équipes par incident"), ("Parcours", "Part avec 2 passages ou plus"),
              ("Parcours", "Part avec retour vers une équipe déjà vue"), ("Passages", "Part du temps en attente")]
    for i, (t, m) in enumerate(cartes):
        v.append((f"a1b2c3d4e5f60718a01{i}", 20 + i * 350, 80, 330, 110, carte(t, m)))
    v.append(("a1b2c3d4e5f60718a020", 20, 205, 1880, 560, matrice(
        [mesure("Passages", "Part du temps"), mesure("Passages", "Temps médian par passage (h)")],
        "Part du temps écoulé et temps médian d'un passage, par case (équipe x étape)",
        couleur=("Passages", "Part du temps"))))
    v.append(("a1b2c3d4e5f60718a021", 20, 780, 900, 290, barres(
        colonne("Flèches", "type_fleche", active=True, affiche="Type de flèche"),
        somme("Flèches", "nb", affiche="Nombre de flèches"),
        "Flèches entre cases, par type (toute la période)")))
    v.append(("a1b2c3d4e5f60718a022", 940, 780, 960, 290, texte(
        "Lecture : plus la case est rouge, plus le service y passe de temps écoulé (avant la résolution).\n"
        "Temps écoulé, pas temps travaillé. Une case de moins de 30 incidents est fragile.\n"
        "Le niveau le plus fin est l'équipe : aucune personne n'est analysée ni classée.\n"
        "Compare mars et avril-mai avec le filtre des mois.\n" + NOTE_DONNEES, "13pt")))
    return "makigami0000000000001", "Makigami", v


def page_risque():
    v = []
    v.append(("b1b2c3d4e5f60718b001", 20, 10, 1400, 60, texte("Tickets à risque : mai 2016, risque de dépasser le SLA, calculé 1 h après l'ouverture", "24pt", True)))
    v.append(("b1b2c3d4e5f60718b002", 1440, 0, 220, 190, segment("Alertes", "dans_les_20_pct", entete="Parmi les 20 % les plus risqués")))
    v.append(("b1b2c3d4e5f60718b003", 1680, 0, 220, 190, segment("Priorités", "libelle", entete="Priorité finale")))
    cartes = [("Alertes", "Tickets notés"), ("Alertes", "Tickets signalés"), ("Alertes", "Précision des alertes"),
              ("Alertes", "Dépassements trouvés"), ("Alertes", "Part des tickets à risque qui dépassent")]
    for i, (t, m) in enumerate(cartes):
        v.append((f"b1b2c3d4e5f60718b01{i}", 20 + i * 282, 80, 270, 110, carte(t, m)))
    cols = [colonne("Alertes", "rang_risque", affiche="Rang"), colonne("Alertes", "incident", affiche="Incident"),
            colonne("Alertes", "ouvert_le", affiche="Ouvert le"), colonne("Priorités", "libelle", affiche="Priorité"),
            colonne("Alertes", "risque", affiche="Risque"), colonne("Alertes", "raison_1", affiche="Raison 1"),
            colonne("Alertes", "raison_2", affiche="Raison 2"), colonne("Alertes", "raison_3", affiche="Raison 3"),
            colonne("Alertes", "depasse_reellement", affiche="A vraiment dépassé")]
    tri = ({"Column": {"Expression": {"SourceRef": {"Entity": "Alertes"}}, "Property": "rang_risque"}}, "Ascending")
    v.append(("b1b2c3d4e5f60718b020", 20, 205, 1880, 720, tableau(cols, "Tickets triés du plus risqué au moins risqué, avec les 3 raisons", tri)))
    v.append(("b1b2c3d4e5f60718b021", 20, 935, 1880, 135, texte(
        "« Parmi les 20 % les plus risqués » = True : les 821 tickets jugés les plus risqués. Le modèle ne voit que ce qui est connu 1 h après l'ouverture.\n"
        "« A vraiment dépassé » n'est connu qu'après coup : il sert seulement à vérifier l'alerte. « Part des tickets à risque qui dépassent » = ce que donnerait le hasard.\n"
        "Raisons = effet estimé de chaque information sur le risque (en points). Une aide pour choisir quoi regarder en premier, pas une décision automatique. " + NOTE_DONNEES, "12pt")))
    return "risque000000000000001", "Tickets à risque", v


def page_simulateur():
    v = []
    v.append(("c1b2c3d4e5f60718c001", 20, 10, 1880, 60, texte("Simulateur : choisis une action Lean et son efficacité, la carte, le SLA et le délai de mai 2016 changent", "24pt", True)))
    v.append(("c1b2c3d4e5f60718c002", 20, 80, 420, 430, segment("Scénarios", "libelle", choix_unique=True, entete="Action et efficacité")))
    v.append(("c1b2c3d4e5f60718c003", 20, 520, 420, 190, segment("Résultats simulés", "hypothese", choix_unique=True,
                                                                  entete="Hypothèse")))
    ligne1 = ["SLA simulé", "Fourchette du SLA simulé", "Gain de SLA (points)", "Fourchette du gain de SLA"]
    ligne2 = ["Délai médian simulé (h)", "Fourchette du délai médian simulé", "Gain de délai médian (h)",
              "Fourchette du gain de délai médian"]
    for i, m in enumerate(ligne1):
        v.append((f"c1b2c3d4e5f60718c01{i}", 460 + i * 362, 80, 350, 110, carte("Résultats simulés", m)))
    for i, m in enumerate(ligne2):
        v.append((f"c1b2c3d4e5f60718c02{i}", 460 + i * 362, 200, 350, 110, carte("Résultats simulés", m)))
    v.append(("c1b2c3d4e5f60718c030", 460, 320, 710, 482, matrice(
        [mesure("Carte simulée", "Heures simulées")], "Carte simulée de mai : heures écoulées par case",
        couleur=("Carte simulée", "Heures simulées"))))
    v.append(("c1b2c3d4e5f60718c031", 1190, 320, 710, 482, matrice(
        [mesure("Carte simulée", "Heures gagnées par case")], "Heures gagnées par case par rapport à la référence",
        couleur=("Carte simulée", "Heures gagnées par case", VERT))))
    v.append(("c1b2c3d4e5f60718c040", 20, 720, 420, 100, carte("Incidents", "SLA réel de mai")))
    v.append(("c1b2c3d4e5f60718c041", 20, 830, 420, 100, carte("Incidents", "Délai médian réel de mai (h)")))
    noms = {"reglage": "Réglage", "indicateur": "Indicateur", "reel": "Réel (mai)", "p5": "Bas (5e centile)",
            "p50": "Médiane", "p95": "Haut (95e centile)", "ecart_relatif_pct": "Écart (%)",
            "dans_fourchette": "Réel dans la fourchette"}
    cols = [colonne("Vérification du jumeau", c, affiche=n) for c, n in noms.items()]
    v.append(("c1b2c3d4e5f60718c050", 460, 810, 1440, 175, tableau(
        cols, "Le jumeau sans action comparé à la réalité de mai (hypothèses de base)"),
        [filtre_egal("Vérification du jumeau", "hypothese", "'base'", "c1b2c3d4e5f60718cf01")]))
    v.append(("c1b2c3d4e5f60718c060", 20, 990, 1880, 85, texte(
        "Estimations sous hypothèses, jamais des promesses. La fourchette (5e-95e centile de 100 simulations) ne mesure que le hasard des tirages, pas l'erreur des hypothèses.\n"
        "Hypothèses : base = celles de docs/09_jumeau.md ; charge_observee / charge_forte = le temps dépend de la charge de l'équipe ; cout_checklist = la check-list prend 15 min par ticket (action C seulement). Réglage sur avril 2016. " + NOTE_DONNEES, "11pt")))
    return "simulateur00000000001", "Simulateur", v


# ---------------------------------------------------------------- Écriture

def ecrire_page(nom_page, titre_page, visuels):
    dossier = RAPPORT / "pages" / nom_page
    if (dossier / "visuals").exists():
        for f in (dossier / "visuals").glob("*/visual.json"):
            f.unlink()
    for i, (nom, x, y, w, h, *reste) in enumerate(visuels):
        visuel, filtres = reste[0], (reste[1] if len(reste) > 1 else None)
        z = (i + 1) * 1000
        chemin = dossier / "visuals" / nom / "visual.json"
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(json.dumps(conteneur(nom, x, y, w, h, z, visuel, filtres), ensure_ascii=False, indent=2),
                          encoding="utf-8")
    (dossier / "page.json").write_text(json.dumps(
        {"$schema": SCHEMA_PAGE, "name": nom_page, "displayName": titre_page, "displayOption": "FitToPage",
         "height": 1080, "width": 1920}, ensure_ascii=False, indent=2), encoding="utf-8")


def retoucher_direction():
    """Page Direction (faite dans Power BI Desktop) : seulement des noms lisibles."""
    dossier = RAPPORT / "pages" / "780fd9759230b4a8dc3c" / "visuals"
    noms = {"libelle_mois": "Mois d'ouverture", "debut_semaine": "Semaine", "libelle": "Priorité finale"}
    for f in dossier.glob("*/visual.json"):
        c = json.loads(f.read_text(encoding="utf-8"))
        v = c["visual"]
        for role in v.get("query", {}).get("queryState", {}).values():
            for proj in role["projections"]:
                if proj.get("nativeQueryRef") in noms and "Column" in proj["field"]:
                    proj["displayName"] = noms[proj["nativeQueryRef"]]
        if v["visualType"] == "slicer":
            v.setdefault("objects", {})["header"] = [{"properties": {"text": litteral("'Mois d''ouverture'")}}]
        if v["visualType"] == "cardVisual" and "value" in v.get("objects", {}):
            del v["objects"]["value"]  # propriété non reconnue par Power BI (voir carte())
            if not v["objects"]:
                del v["objects"]
        f.write_text(json.dumps(c, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    pages = [page_makigami(), page_risque(), page_simulateur()]
    for p in pages:
        ecrire_page(*p)
    retoucher_direction()
    meta_chemin = RAPPORT / "pages" / "pages.json"
    meta = json.loads(meta_chemin.read_text(encoding="utf-8"))
    for nom, _, _ in pages:
        if nom not in meta["pageOrder"]:
            meta["pageOrder"].append(nom)
    meta["activePageName"] = "780fd9759230b4a8dc3c"  # le rapport s'ouvre sur la page Direction
    meta_chemin.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Pages écrites :", ", ".join(t for _, t, _ in pages))


if __name__ == "__main__":
    main()
