"""Étape 11 : prépare la fiche des 20 tickets à vérifier à la main.

Pour chaque ticket, la fiche montre :
  - les lignes BRUTES du fichier d'origine (data/raw/uci_498/incident_event_log.csv),
    lues directement dans le CSV, sans passer par la base ;
  - ce que le programme en a tiré (tables etoile et makigami).
La personne qui vérifie compare les deux et coche « juste » ou « erreur ».

Choix des tickets (graine fixe, donc toujours les mêmes) : 14 tirés au hasard parmi les
24 644 incidents, plus 6 cas difficiles (2 résolutions déduites, 2 retours vers une
équipe déjà vue, 2 réouvertures). Une première relecture a montré que ces 20 tickets
finissent tous en priorité 3 (94 % des incidents) : 3 tickets sont ajoutés, un par
priorité finale 1, 2 et 4. Les 20 premiers ne changent pas (mêmes tirages).

La fiche reste dans data/verification/ (ignoré par Git) : elle contient des lignes du
journal, et le dépôt ne copie pas les données. Seul le résultat de la vérification est
publié, dans docs/resultats/11_tickets_verifies.json.

Utilisation : python outils/preparer_20_tickets.py
"""
import csv
import html
import json
import random
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "src"))
from config import connexion  # noqa: E402

CSV_BRUT = RACINE / "data" / "raw" / "uci_498" / "incident_event_log.csv"
SORTIE = RACINE / "data" / "verification"
LISTE = RACINE / "docs" / "resultats" / "11_tickets_choisis.json"
GRAINE = 2016
COLONNES = ["incident_state", "sys_mod_count", "sys_updated_at", "opened_at", "priority",
            "assignment_group", "made_sla", "resolved_at", "closed_at"]
PRIO_EN = {1: "1 - Critical", 2: "2 - High", 3: "3 - Moderate", 4: "4 - Low"}


def choisir(cur):
    rnd = random.Random(GRAINE)
    cur.execute("select incident from etoile.fait_incident order by incident")
    tous = [r[0] for r in cur.fetchall()]
    choix = rnd.sample(tous, 14)
    cas = [
        ("résolution déduite", "select incident from etoile.fait_incident "
         "where resolution_deduite order by incident"),
        ("retour vers une équipe déjà vue", "select incident from makigami.parcours_incident "
         "where retour_equipe order by incident"),
        ("réouverture", "select incident from etoile.fait_incident "
         "where reopen_count_final > 0 order by incident"),
    ]
    raisons = {i: "tiré au hasard" for i in choix}
    for raison, sql in cas:
        cur.execute(sql)
        candidats = [r[0] for r in cur.fetchall() if r[0] not in raisons]
        for i in rnd.sample(candidats, 2):
            raisons[i] = raison
    for prio in (1, 2, 4):
        cur.execute("select incident from etoile.fait_incident where priorite_id = %s "
                    "order by incident", (prio,))
        candidats = [r[0] for r in cur.fetchall() if r[0] not in raisons]
        raisons[rnd.choice(candidats)] = f"priorité finale {PRIO_EN[prio]}"
    return raisons


def calcule(cur, incident):
    cur.execute(
        "select ouvert_le, resolu_le_effectif, resolution_deduite, priorite_id, sla_respecte, "
        "delai_resolution_h from etoile.fait_incident where incident = %s", (incident,))
    ouvert, resolu, deduite, prio, sla, delai = cur.fetchone()
    cur.execute("select equipe_id from makigami.passage where incident = %s "
                "order by num_passage", (incident,))
    equipes = []
    for (e,) in cur.fetchall():
        nom = f"Group {e}" if e else "aucune équipe"
        if not equipes or equipes[-1] != nom:
            equipes.append(nom)
    return {
        "ouvert_le": ouvert.strftime("%d/%m/%Y %H:%M") if ouvert else "—",
        "resolu_le": (resolu.strftime("%d/%m/%Y %H:%M") if resolu else "aucune résolution"),
        "resolution_deduite": bool(deduite),
        "priorite": PRIO_EN.get(prio, str(prio)),
        "sla_respecte": "oui" if sla else "non",
        "delai_h": float(delai) if delai is not None else None,
        "equipes": equipes,
    }


def lire_brut(numeros):
    lignes = {n: [] for n in numeros}
    with CSV_BRUT.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["number"] in lignes:
                lignes[r["number"]].append(r)
    return lignes


CSS = """
body { font-family: "Segoe UI", Arial, sans-serif; color: #191919; margin: 24px auto; max-width: 1200px; padding: 0 16px; }
h1 { font-size: 26px; } h2 { font-size: 20px; margin: 0 0 6px 0; }
.aide { background: #f3f6f9; border-radius: 8px; padding: 14px 18px; font-size: 15px; line-height: 1.5; }
.ticket { border: 1px solid #d5dbe1; border-radius: 10px; padding: 16px 18px; margin: 22px 0; }
.raison { color: #5c5c5c; font-size: 14px; margin-bottom: 8px; }
table { border-collapse: collapse; font-size: 13px; margin: 6px 0 12px 0; }
th, td { border: 1px solid #e3e3e3; padding: 4px 7px; text-align: left; white-space: nowrap; }
th { background: #f3f6f9; }
.calc td:first-child { font-weight: 600; background: #fafbfc; }
.choix { font-size: 15px; display: flex; gap: 22px; align-items: center; flex-wrap: wrap; }
.choix input[type=text] { width: 520px; padding: 4px 6px; font-size: 14px; }
textarea { width: 100%; height: 120px; font-size: 14px; }
button { font-size: 16px; padding: 8px 16px; cursor: pointer; }
"""

JS = """
function resultat() {
  const lignes = [];
  let manquants = 0;
  document.querySelectorAll('.ticket').forEach(t => {
    const id = t.dataset.id;
    const c = t.querySelector('input[type=radio]:checked');
    const note = t.querySelector('input[type=text]').value.trim();
    if (!c) { manquants++; lignes.push(id + ' : pas encore vérifié'); return; }
    lignes.push(id + ' : ' + c.value + (note ? ' (' + note + ')' : ''));
  });
  const zone = document.getElementById('resultat');
  zone.value = lignes.join('\\n');
  zone.select();
  document.getElementById('etat').textContent = manquants
    ? manquants + ' ticket(s) pas encore vérifié(s).'
    : 'Tous les tickets sont vérifiés. Fais Ctrl+C, puis colle le texte dans la conversation.';
}
"""


def ordre(raisons):
    """Les 20 tickets prévus (T01-T20), puis les 3 ajoutés par priorité (T21-T23)."""
    ajoutes = [i for i, r in raisons.items() if r.startswith("priorité finale")]
    return sorted(i for i in raisons if i not in ajoutes) + ajoutes


def fiche(raisons, brut, calc):
    blocs = []
    for k, inc in enumerate(ordre(raisons), start=1):
        raison = raisons[inc]
        tid = f"T{k:02d}"
        c = calc[inc]
        entete = "".join(f"<th>{html.escape(col)}</th>" for col in COLONNES)
        lignes = "".join(
            "<tr>" + "".join(f"<td>{html.escape(r[col])}</td>" for col in COLONNES) + "</tr>"
            for r in brut[inc])
        resolu = c["resolu_le"] + (
            " <i>(colonne resolved_at vide ou « ? » : on prend l'heure sys_updated_at de "
            "la dernière ligne « Resolved »)</i>" if c["resolution_deduite"] else "")
        blocs.append(f"""
<div class="ticket" data-id="{tid}">
  <h2>{tid} · {html.escape(inc)}</h2>
  <div class="raison">Pourquoi ce ticket : {html.escape(raison)} · {len(brut[inc])} lignes dans le fichier brut</div>
  <b>Les lignes brutes du fichier d'origine</b> (dans l'ordre du fichier)
  <table><tr>{entete}</tr>{lignes}</table>
  <b>Ce que le programme a calculé</b>
  <table class="calc">
    <tr><td>1. Ouvert le</td><td>{c['ouvert_le']}</td><td>à comparer avec <b>opened_at</b></td></tr>
    <tr><td>2. Résolu le</td><td>{resolu}</td><td>à comparer avec <b>resolved_at</b> de la dernière ligne</td></tr>
    <tr><td>3. Priorité finale</td><td>{c['priorite']}</td><td>à comparer avec <b>priority</b> de la dernière ligne</td></tr>
    <tr><td>4. SLA respecté</td><td>{c['sla_respecte']}</td><td><b>made_sla</b> de la dernière ligne : true = oui, false = non</td></tr>
    <tr><td>5. Équipes, dans l'ordre</td><td>{html.escape(' → '.join(c['equipes']))}</td><td>colonne <b>assignment_group</b>, de haut en bas</td></tr>
  </table>
  <div class="choix">
    <label><input type="radio" name="{tid}" value="juste"> Les 5 points sont justes</label>
    <label><input type="radio" name="{tid}" value="erreur"> Il y a une erreur</label>
    <input type="text" placeholder="Si erreur : quel point (1 à 5) et ce que tu vois">
  </div>
</div>""")
    return f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8">
<title>Flux Clair - vérification de 20 tickets</title><style>{CSS}</style></head><body>
<h1>Vérification à la main de 23 tickets</h1>
<div class="aide">
<b>Ce que tu fais, pour chaque ticket :</b> regarde le tableau du haut (le fichier d'origine) et
vérifie les 5 points du tableau du bas (ce que le programme a calculé). Puis coche
« Les 5 points sont justes » ou « Il y a une erreur ».<br><br>
<b>3 règles à connaître :</b><br>
• Les dates du fichier sont écrites jour/mois/année (29/2/2016 = 29 février 2016).<br>
• Dans la colonne <b>assignment_group</b>, un « ? » veut dire « pas renseigné » : le ticket reste
dans l'équipe d'avant. On ne compte qu'une fois une équipe qui revient sur plusieurs lignes de suite.
Si les premières lignes ont « ? » alors qu'aucune équipe n'est encore connue, le programme écrit
« aucune équipe » au début de la liste (ce n'est pas compté comme un passage entre équipes).<br>
• « ? » dans <b>resolved_at</b> veut dire « vide ».<br><br>
À la fin, clique sur le bouton tout en bas, puis copie le texte et colle-le dans la conversation.
</div>
{''.join(blocs)}
<p><button onclick="resultat()">Préparer mon résultat</button> <span id="etat"></span></p>
<textarea id="resultat" readonly></textarea>
<script>{JS}</script>
</body></html>"""


def main():
    with connexion() as c, c.cursor() as cur:
        raisons = choisir(cur)
        calc = {i: calcule(cur, i) for i in raisons}
    brut = lire_brut(raisons)
    SORTIE.mkdir(parents=True, exist_ok=True)
    page = SORTIE / "fiche_20_tickets.html"
    page.write_text(fiche(raisons, brut, calc), encoding="utf-8")
    liste = [{"id": f"T{k:02d}", "incident": inc, "raison": raisons[inc], **calc[inc]}
             for k, inc in enumerate(ordre(raisons), start=1)]
    LISTE.write_text(json.dumps(liste, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Fiche écrite : {page}")
    print(f"Liste des tickets : {LISTE.relative_to(RACINE)}")


if __name__ == "__main__":
    main()
