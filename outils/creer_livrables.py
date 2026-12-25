"""Étape 10 : fabrique la fiche A3 (français) et les 5 diapositives (anglais).

Les deux documents sont écrits en HTML, puis imprimés en PDF par Microsoft Edge
en mode sans fenêtre. Les chiffres du jumeau sont lus dans
docs/resultats/09_jumeau.json ; les autres viennent des étapes 7 et 8
(docs/07_makigami.md, docs/08_alerte.md), vérifiés dans Power BI à l'étape 10.

Utilisation : python outils/creer_livrables.py [--captures]
  --captures : écrit aussi une image PNG par page, pour la vérification visuelle.
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
SORTIE = RACINE / "docs" / "livrables"
JUMEAU = RACINE / "docs" / "resultats" / "09_jumeau.json"

EDGE = [
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
]

# Couleurs : une teinte par action (palette catégorielle validée, 3 premières places).
COUL = {"A": "#257de0", "B": "#f47230", "C": "#00b894"}
ENCRE = "#191919"
ENCRE_2 = "#5c5c5c"
GRILLE = "#e3e3e3"
FOND_SOMBRE = "#13233a"

AVERTISSEMENT_EN = (
    "Personal portfolio project. Public, anonymised incident log, data from ServiceNow "
    "(Amaral, Fantinato &amp; Peres, 2018, UCI Machine Learning Repository, CC BY 4.0). "
    "Not affiliated with Framatome or ServiceNow."
)
AVERTISSEMENT_FR = (
    "Projet personnel de portfolio. Journal d'incidents public et anonyme, données issues de "
    "ServiceNow (Amaral, Fantinato et Peres, 2018, UCI Machine Learning Repository, CC BY 4.0). "
    "Aucun lien officiel avec Framatome ni avec ServiceNow. Nadia est un personnage inventé."
)


def arrondi(x, dec=1):
    """Arrondi au plus proche, 0,5 vers le haut (2,025 donne 2,03, comme Power BI)."""
    return f"{x + (1e-9 if x >= 0 else -1e-9):.{dec}f}"


def nombre_fr(x, dec=1):
    return arrondi(x, dec).replace(".", ",")


def lire_jumeau():
    d = json.loads(JUMEAU.read_text(encoding="utf-8"))
    res = {}
    for a in d["actions"]:
        if a["reglage"] == "avril" and a["hypothese"] == "base":
            res[(a["scenario"], a["indicateur"])] = a
    val = {
        (v["indicateur"]): v
        for v in d["validation"]
        if v["reglage"] == "avril" and v["hypothese"] == "base"
    }
    return d, res, val


# ---------------------------------------------------------------- graphiques SVG

def svg_fourchettes(res, langue):
    """Gain de SLA (points) : médiane et fourchette p5-p95, 9 scénarios."""
    noms = {
        "en": {"A": "A. First-time-right routing", "B": "B. No ping-pong",
               "C": "C. Opening check-list"},
        "fr": {"A": "A. Bonne équipe dès l'ouverture", "B": "B. Fin du ping-pong",
               "C": "C. Check-list à l'ouverture"},
    }[langue]
    l, h = 700, 400
    g, d = 230, 175         # marges gauche et droite (la droite garde la place des étiquettes)
    haut, bas = 20, 50
    xmax = 5.0
    sx = lambda v: g + (l - g - d) * v / xmax
    lignes = []
    y = haut
    pas, saut = 30, 22
    for act in "ABC":
        lignes.append(("titre", act, y))
        y += 26
        for eff in (25, 50, 75):
            lignes.append(("ligne", f"{act}{eff}", y))
            y += pas
        y += saut - pas + 12
    h = y + bas - 10
    out = [f'<svg viewBox="0 0 {l} {h}" width="{l}" height="{h}" role="img" '
           f'aria-label="SLA gain ranges">']
    # grille et axe
    for v in range(0, 6):
        x = sx(v)
        out.append(f'<line x1="{x:.1f}" y1="{haut - 6}" x2="{x:.1f}" y2="{h - bas + 6}" '
                   f'stroke="{GRILLE}" stroke-width="1"/>')
        lab = f"+{v}" if v else "0"
        out.append(f'<text x="{x:.1f}" y="{h - bas + 26}" text-anchor="middle" '
                   f'class="axe">{lab}</text>')
    titre_axe = ("SLA gain vs. no action (percentage points)" if langue == "en"
                 else "Gain de respect du SLA par rapport à « aucune action » (points)")
    out.append(f'<text x="{sx(2.5):.1f}" y="{h - 4}" text-anchor="middle" class="axe">'
               f'{titre_axe}</text>')
    for genre, cle, yy in lignes:
        if genre == "titre":
            out.append(f'<text x="0" y="{yy + 14}" class="groupe">'
                       f'<tspan fill="{COUL[cle]}">&#9679;</tspan> {noms[cle]}</text>')
            continue
        a = res[(cle, "taux_sla_pct")]
        eff = cle[1:]
        c = COUL[cle[0]]
        lab_eff = f"{eff} % efficacy" if langue == "en" else f"efficacité {eff} %"
        out.append(f'<text x="{g - 14}" y="{yy + 5}" text-anchor="end" class="eff">'
                   f'{lab_eff}</text>')
        x1, x2, xm = sx(a["gain_p5"]), sx(a["gain_p95"]), sx(a["gain_p50"])
        out.append(f'<line x1="{x1:.1f}" y1="{yy}" x2="{x2:.1f}" y2="{yy}" stroke="{c}" '
                   f'stroke-width="8" stroke-linecap="round" opacity="0.45"/>')
        out.append(f'<circle cx="{xm:.1f}" cy="{yy}" r="6" fill="{c}" stroke="#ffffff" '
                   f'stroke-width="2"/>')
        if langue == "en":
            txt = f'+{a["gain_p50"]:.1f} [{a["gain_p5"]:+.1f} to {a["gain_p95"]:+.1f}]'
        else:
            txt = (f'+{nombre_fr(a["gain_p50"])} [{nombre_fr(a["gain_p5"])} ; '
                   f'{nombre_fr(a["gain_p95"])}]')
        out.append(f'<text x="{x2 + 12:.1f}" y="{yy + 5}" class="val">{txt}</text>')
    out.append("</svg>")
    return "\n".join(out)


def svg_mois():
    """Respect du SLA par mois d'ouverture (février exclu : 207 incidents)."""
    mois = [("Mar 2016", 39.9, "8,995"), ("Apr 2016", 76.7, "7,934"),
            ("May 2016", 77.5, "7,508")]
    l, h = 520, 330
    g, haut, bas = 50, 24, 62
    sy = lambda v: haut + (h - haut - bas) * (1 - v / 100)
    out = [f'<svg viewBox="0 0 {l} {h}" width="{l}" height="{h}" role="img" '
           f'aria-label="SLA met by month">']
    for v in (0, 25, 50, 75, 100):
        y = sy(v)
        out.append(f'<line x1="{g}" y1="{y:.1f}" x2="{l}" y2="{y:.1f}" stroke="{GRILLE}"/>')
        out.append(f'<text x="{g - 10}" y="{y + 5:.1f}" text-anchor="end" class="axe">{v} %</text>')
    larg, ecart = 96, 58
    x = g + 44
    for nom, v, n in mois:
        y = sy(v)
        coul = "#9aa7b4" if nom.startswith("Mar") else "#3d5a80"
        out.append(f'<path d="M{x},{sy(0)} V{y + 4} q0,-4 4,-4 h{larg - 8} q4,0 4,4 '
                   f'V{sy(0)} Z" fill="{coul}"/>')
        out.append(f'<text x="{x + larg / 2}" y="{y - 10:.1f}" text-anchor="middle" '
                   f'class="val gras">{v:.1f} %</text>')
        out.append(f'<text x="{x + larg / 2}" y="{sy(0) + 24:.1f}" text-anchor="middle" '
                   f'class="axe fort">{nom}</text>')
        out.append(f'<text x="{x + larg / 2}" y="{sy(0) + 44:.1f}" text-anchor="middle" '
                   f'class="axe">{n} incidents</text>')
        x += larg + ecart
    out.append("</svg>")
    return "\n".join(out)


def svg_etapes(langue):
    """Part du temps écoulé avant résolution, par étape (étape 7)."""
    if langue == "en":
        etapes = [("Active", 34.1, False), ("Awaiting user", 29.6, True),
                  ("New", 25.9, False), ("Awaiting vendor", 6.5, True),
                  ("Awaiting problem", 2.3, True), ("Other states", 1.6, False)]
    else:
        etapes = [("En cours", 34.1, False), ("Attente utilisateur", 29.6, True),
                  ("Nouveau", 25.9, False), ("Attente fournisseur", 6.5, True),
                  ("Attente problème", 2.3, True), ("Autres états", 1.6, False)]
    l = 560
    g, pas, haut = 170, 42, 6
    h = haut + pas * len(etapes) + 4
    sx = lambda v: (l - g - 70) * v / 40
    out = [f'<svg viewBox="0 0 {l} {h}" width="{l}" height="{h}" role="img" '
           f'aria-label="Share of elapsed time by stage">']
    y = haut
    for nom, v, attente in etapes:
        coul = "#c2410c" if attente else "#b9c2cc"
        w = max(sx(v), 3)
        out.append(f'<text x="{g - 12}" y="{y + 20}" text-anchor="end" class="eff">{nom}</text>')
        out.append(f'<path d="M{g},{y + 4} h{w - 4:.1f} q4,0 4,4 v16 q0,4 -4,4 h-{w - 4:.1f} Z" '
                   f'fill="{coul}"/>')
        lab = f"{v:.1f} %" if langue == "en" else f"{nombre_fr(v)} %"
        out.append(f'<text x="{g + w + 10:.1f}" y="{y + 21}" class="val">{lab}</text>')
        y += pas
    out.append("</svg>")
    return "\n".join(out)


# ---------------------------------------------------------------- diapositives

CSS_DIAPOS = f"""
@page {{ size: 13.333in 7.5in; margin: 0; }}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; }}
body {{ font-family: "Segoe UI", Arial, sans-serif; color: {ENCRE}; background: #fff; }}
.diapo {{ width: 1280px; height: 720px; position: relative; overflow: hidden;
          page-break-after: always; break-after: page; padding: 52px 64px 0 64px; }}
.diapo:last-child {{ page-break-after: auto; break-after: auto; }}
body.une .diapo {{ display: none; }}
body.une .diapo.vue {{ display: block; }}
h1 {{ font-size: 38px; line-height: 1.15; margin: 0 0 8px 0; font-weight: 700; max-width: 1120px; }}
.sous {{ font-size: 20px; color: {ENCRE_2}; margin: 0 0 26px 0; max-width: 1100px; }}
.pied {{ position: absolute; left: 64px; right: 64px; bottom: 18px; font-size: 12px;
         color: #8a8a8a; display: flex; justify-content: space-between; gap: 24px; }}
.sombre {{ background: {FOND_SOMBRE}; color: #fff; }}
.sombre .pied {{ color: #9fb0c4; }}
.sombre .sous {{ color: #c9d6e6; }}
.grille2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 40px; }}
.chiffres {{ display: grid; gap: 22px; align-content: start; }}
.chiffre .n {{ font-size: 44px; font-weight: 700; line-height: 1; }}
.chiffre .t {{ font-size: 17px; color: {ENCRE_2}; margin-top: 6px; line-height: 1.35; }}
.note {{ font-size: 15px; color: {ENCRE_2}; line-height: 1.4; }}
.carte {{ background: #f3f6f9; border-radius: 10px; padding: 20px 22px; }}
.carte h3 {{ margin: 0 0 8px 0; font-size: 21px; }}
.carte p, .carte li {{ font-size: 16.5px; line-height: 1.42; margin: 0; }}
.carte ul {{ margin: 0; padding-left: 20px; }}
.num {{ display: inline-flex; width: 34px; height: 34px; border-radius: 50%;
        background: #3d5a80; color: #fff; font-weight: 700; font-size: 18px;
        align-items: center; justify-content: center; margin-bottom: 10px; }}
svg text {{ font-family: "Segoe UI", Arial, sans-serif; }}
svg .axe {{ font-size: 13px; fill: {ENCRE_2}; }}
svg .axe.fort {{ font-size: 15px; fill: {ENCRE}; font-weight: 600; }}
svg .val {{ font-size: 14px; fill: {ENCRE}; }}
svg .val.gras {{ font-size: 18px; font-weight: 700; }}
svg .eff {{ font-size: 14px; fill: {ENCRE}; }}
svg .groupe {{ font-size: 15px; font-weight: 700; fill: {ENCRE}; }}
"""

SCRIPT_UNE = """
<script>
const s = new URLSearchParams(location.search).get('s');
if (s) { document.body.classList.add('une');
  document.querySelectorAll('.diapo')[Number(s) - 1].classList.add('vue'); }
</script>
"""


def diapos(d, res, val):
    reel = d["reel_mai"]
    med = val["delai_median_h"]
    sla = val["taux_sla_pct"]
    pied = lambda n: (f'<div class="pied"><span>{AVERTISSEMENT_EN}</span>'
                      f'<span>{n} / 5</span></div>')
    s1 = f"""
<section class="diapo sombre" style="padding-top: 120px;">
  <p class="sous" style="font-size:18px; letter-spacing:.04em; text-transform:uppercase; margin-bottom:18px;">
    Flux Clair &middot; decision committee</p>
  <h1 style="font-size:46px; max-width:1050px;">Test a Lean action on a digital twin before changing the real IT service</h1>
  <p class="sous" style="font-size:22px; margin-top:22px; max-width:1000px;">
    From 24,644 real incidents: where time is lost, what each of 3 actions could gain,
    and which open tickets to watch first.</p>
  <div style="margin-top:56px; display:grid; grid-template-columns: repeat(3, 1fr); gap:28px; max-width:1120px;">
    <div><div style="font-size:44px; font-weight:700;">38.6 %</div>
      <div style="font-size:17px; color:#c9d6e6;">of elapsed time before resolution is spent waiting</div></div>
    <div><div style="font-size:44px; font-weight:700;">+1.5 to +4.5 pts</div>
      <div style="font-size:17px; color:#c9d6e6;">simulated SLA gain of an opening check-list, from 25 % to 75 % efficacy</div></div>
    <div><div style="font-size:44px; font-weight:700;">67.0 %</div>
      <div style="font-size:17px; color:#c9d6e6;">of tickets flagged 1 h after opening really breach the SLA (40.6 % by chance)</div></div>
  </div>
  {pied(1)}
</section>"""

    s2 = f"""
<section class="diapo">
  <h1>SLA compliance recovered after March 2016, but long tickets still weigh heavily</h1>
  <p class="sous">Share of incidents resolved within the SLA, by month of opening</p>
  <div class="grille2" style="grid-template-columns: 560px 1fr;">
    <div>{svg_mois()}
      <p class="note" style="margin-top:6px;">February 2016 left out (207 incidents only).
      Why March is so low is not in the data: a question for the business.</p></div>
    <div class="chiffres" style="padding-top:8px;">
      <div class="chiffre"><div class="n">63.4 %</div>
        <div class="t">SLA met over the whole period. This total mixes a very bad March with two stable months: watch the trend, not the total.</div></div>
      <div class="chiffre"><div class="n">{reel['delai_median_h']:.1f} h</div>
        <div class="t">median elapsed time from opening to resolution, May 2016</div></div>
      <div class="chiffre"><div class="n">{reel['delai_p90_h']:.0f} h</div>
        <div class="t">90th percentile in May: 1 ticket in 10 takes more than about 12 days</div></div>
    </div>
  </div>
  {pied(2)}
</section>"""

    s3 = f"""
<section class="diapo">
  <h1>Over a third of the elapsed time is waiting, mostly for the user</h1>
  <p class="sous">Makigami map computed from the ticket history: share of elapsed time before resolution, by stage</p>
  <div class="grille2" style="grid-template-columns: 600px 1fr;">
    <div>{svg_etapes('en')}
      <p class="note" style="margin-top:4px;"><span style="color:#c2410c; font-weight:700;">&#9632;</span>
      waiting stages: 38.6 % in total. Elapsed time between updates, not worked time.</p></div>
    <div class="chiffres">
      <div class="chiffre"><div class="n">61.1 %</div>
        <div class="t">of incidents stay with a single team</div></div>
      <div class="chiffre"><div class="n">25.8 % &rarr; 75.1 %</div>
        <div class="t">SLA breach rate with 1 team vs. 4 or more hand-offs between teams</div></div>
      <div class="chiffre"><div class="n">70.9 %</div>
        <div class="t">breach rate of incidents that wait for the user (22.0 % of incidents), vs. 27.0 % for the others</div></div>
      <p class="note">These are links, not proven causes: hard tickets may wait and move more.
      A Gemba with the teams is needed before acting.</p>
    </div>
  </div>
  {pied(3)}
</section>"""

    s4 = f"""
<section class="diapo">
  <h1>In the twin, the check-list and better routing gain the most; ending ping-pong gains little</h1>
  <p class="sous">May 2016 replayed 100 times per scenario. Dot = median, bar = 5th to 95th percentile of the runs.</p>
  <div class="grille2" style="grid-template-columns: 700px 1fr; gap: 36px;">
    <div>{svg_fourchettes(res, 'en')}</div>
    <div class="chiffres" style="gap:18px;">
      <div class="carte"><h3>Is the twin credible?</h3>
        <p>Tuned on April, checked on May (never seen):</p>
        <ul>
          <li>median delay: {arrondi(med['p50'], 2)} h simulated vs. {arrondi(med['reel'], 2)} h real,
          a {med['ecart_relatif_pct']:.0f} % gap (target &le; 15 %)</li>
          <li>SLA: {sla['p50']:.1f} % simulated [{sla['p5']:.1f} to {sla['p95']:.1f}] vs.
          {sla['reel']:.1f} % real, just outside the range</li>
        </ul></div>
      <div class="carte"><h3>Read with care</h3>
        <ul>
          <li>Efficacy (25, 50, 75 %) is an assumption: the data cannot tell it.</li>
          <li>Ranges show the randomness of the runs only, not the error of the assumptions.</li>
          <li>Team hours and sizes are unknown. With a strong workload effect, A at 75 % reaches +4.0 pts.</li>
        </ul></div>
    </div>
  </div>
  {pied(4)}
</section>"""

    s5 = f"""
<section class="diapo sombre">
  <h1 style="margin-top:10px;">Decision requested: go and see, then pilot one action</h1>
  <p class="sous">The ranking of A and C depends on their real efficacy, so the next step is fieldwork, not more computing.</p>
  <div style="display:grid; grid-template-columns: repeat(3, 1fr); gap:26px; margin-top:12px;">
    <div class="carte" style="background:#1f3553; color:#fff;"><div class="num" style="background:#fff; color:{FOND_SOMBRE};">1</div>
      <h3>Gemba</h3>
      <p>Watch, with the teams, why tickets wait for the user and why they change team.
      Estimate the share each action could really remove.</p></div>
    <div class="carte" style="background:#1f3553; color:#fff;"><div class="num" style="background:#fff; color:{FOND_SOMBRE};">2</div>
      <h3>Pilot for a few weeks</h3>
      <p>Pilot the action the Gemba finds most feasible: opening check-list (C) or
      first-time-right routing (A). Not ping-pong removal (B): +0.3 to +1.0 pts (+1.4 with a strong workload effect).
      Compare the result with the twin's range.</p></div>
    <div class="carte" style="background:#1f3553; color:#fff;"><div class="num" style="background:#fff; color:{FOND_SOMBRE};">3</div>
      <h3>Daily risk list</h3>
      <p>1 h after opening, rank the open tickets by risk, with 3 reasons each. In May, the
      riskiest 20 % (821 tickets) held 33.0 % of all breaches, with a precision of 67.0 %.</p></div>
  </div>
  <p class="sous" style="font-size:16px; margin-top:30px; max-width:1150px;">
    Limits: one test month (May 2016); March 2016 unexplained; the alert's AUC is 0.695,
    modest (1 flagged ticket in 3 will not breach); no ranking of people, teams are coded.</p>
  {pied(5)}
</section>"""

    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
            f'<title>Flux Clair - decision committee</title><style>{CSS_DIAPOS}</style></head>'
            f'<body>{s1}{s2}{s3}{s4}{s5}{SCRIPT_UNE}</body></html>')


# ---------------------------------------------------------------- fiche A3

CSS_A3 = f"""
@page {{ size: 420mm 297mm; margin: 0; }}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; }}
body {{ font-family: "Segoe UI", Arial, sans-serif; color: {ENCRE}; }}
.page {{ width: 1587px; height: 1122px; padding: 34px 40px 0 40px; position: relative; overflow: hidden; }}
header {{ display: flex; justify-content: space-between; align-items: flex-end;
          border-bottom: 2px solid {ENCRE}; padding-bottom: 10px; margin-bottom: 16px; }}
header h1 {{ font-size: 30px; margin: 0; }}
header .meta {{ font-size: 14px; color: {ENCRE_2}; text-align: right; line-height: 1.4; }}
.cols {{ display: grid; grid-template-columns: 1fr 1fr; gap: 28px; }}
.bloc {{ margin-bottom: 14px; }}
.bloc h2 {{ font-size: 18px; margin: 0 0 6px 0; display: flex; align-items: center; gap: 8px; }}
.bloc h2 .n {{ display: inline-flex; width: 26px; height: 26px; border-radius: 50%; background: #3d5a80;
               color: #fff; font-size: 14px; align-items: center; justify-content: center; }}
.bloc p, .bloc li {{ font-size: 14px; line-height: 1.42; margin: 0 0 4px 0; }}
.bloc ul {{ margin: 0; padding-left: 18px; }}
table {{ border-collapse: collapse; width: 100%; font-size: 13.5px; }}
th, td {{ text-align: left; padding: 5px 8px; border-bottom: 1px solid {GRILLE}; vertical-align: top; }}
th {{ font-weight: 700; background: #f3f6f9; }}
td.c, th.c {{ text-align: right; white-space: nowrap; }}
.chiffres {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin: 6px 0 8px 0; }}
.chiffre {{ background: #f3f6f9; border-radius: 8px; padding: 9px 11px; }}
.chiffre .v {{ font-size: 24px; font-weight: 700; }}
.chiffre .t {{ font-size: 12.5px; color: {ENCRE_2}; line-height: 1.3; }}
.pied {{ position: absolute; left: 40px; right: 40px; bottom: 14px; font-size: 11.5px; color: #8a8a8a; }}
svg text {{ font-family: "Segoe UI", Arial, sans-serif; }}
svg .axe {{ font-size: 12px; fill: {ENCRE_2}; }}
svg .val {{ font-size: 13px; fill: {ENCRE}; }}
svg .eff {{ font-size: 13px; fill: {ENCRE}; }}
svg .groupe {{ font-size: 14px; font-weight: 700; fill: {ENCRE}; }}
"""


def fiche_a3(d, res, val):
    med = val["delai_median_h"]
    sla = val["taux_sla_pct"]
    f = nombre_fr
    lignes = []
    noms = {"A": "A. Bonne équipe dès l'ouverture", "B": "B. Fin du ping-pong",
            "C": "C. Check-list à l'ouverture"}
    for act in "ABC":
        for eff in (25, 50, 75):
            s = res[(f"{act}{eff}", "taux_sla_pct")]
            m = res[(f"{act}{eff}", "delai_median_h")]
            nom = noms[act] if eff == 25 else ""
            lignes.append(
                f"<tr><td>{nom}</td><td class='c'>{eff} %</td>"
                f"<td class='c'>+{f(s['gain_p50'])} [{f(s['gain_p5'])} ; {f(s['gain_p95'])}]</td>"
                f"<td class='c'>{f(m['gain_p50'], 2)} h [{f(m['gain_p5'], 2)} ; {f(m['gain_p95'], 2)}]</td></tr>")
    tableau = "\n".join(lignes)
    return f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8">
<title>Flux Clair - fiche A3</title><style>{CSS_A3}</style></head><body>
<div class="page">
<header>
  <h1>Fiche A3 : réduire les dépassements de SLA du support informatique</h1>
  <div class="meta">Responsable : Nadia, performance IT (personnage inventé)<br>
  Données : incidents ouverts de mars à mai 2016, issus de ServiceNow</div>
</header>
<div class="cols">
<div>
  <div class="bloc"><h2><span class="n">1</span>Contexte</h2>
    <p>Chaque mois, la direction suit le respect des SLA. On choisit une action d'amélioration
    sans savoir ce qu'elle rapportera, on dessine la carte du processus à la main, et on voit les
    dépassements trop tard.</p></div>

  <div class="bloc"><h2><span class="n">2</span>Situation actuelle</h2>
    <div class="chiffres">
      <div class="chiffre"><div class="v">63,4 %</div><div class="t">SLA respecté sur toute la période (24 644 incidents)</div></div>
      <div class="chiffre"><div class="v">39,9 %</div><div class="t">SLA respecté en mars 2016, puis 76,7 % en avril et 77,5 % en mai</div></div>
      <div class="chiffre"><div class="v">2,0 h</div><div class="t">délai médian en mai, de l'ouverture à la résolution</div></div>
      <div class="chiffre"><div class="v">291 h</div><div class="t">90ᵉ centile en mai : 1 ticket sur 10 dépasse 12 jours</div></div>
    </div>
    <p>La chute de mars n'est pas expliquée par les données (vague d'incidents, démarrage de l'outil,
    règle de SLA ?) : question posée au métier.</p></div>

  <div class="bloc"><h2><span class="n">3</span>Objectif</h2>
    <p>Faire monter le respect du SLA au-dessus de son niveau d'avril-mai (77,5 % en mai), en
    agissant d'abord sur le temps d'attente. Le jumeau juge plausible un gain de +0,3 à +4,5 points
    selon l'action et son efficacité. Ce n'est pas une promesse.</p></div>

  <div class="bloc"><h2><span class="n">4</span>Analyse des causes (carte Makigami calculée)</h2>
    {svg_etapes('fr')}
    <ul>
      <li><b>38,6 %</b> du temps écoulé avant résolution est de l'attente, dont 29,6 points en attente de l'utilisateur.</li>
      <li>Seuls <b>61,1 %</b> des incidents restent dans une seule équipe. Le taux de dépassement passe de 25,8 % (1 équipe) à 75,1 % (4 passages ou plus).</li>
      <li><b>10,5 %</b> des incidents reviennent vers une équipe déjà vue (ping-pong).</li>
      <li>Ce sont des liens, pas des causes prouvées : un ticket difficile attend et change d'équipe plus souvent. À vérifier au Gemba.</li>
    </ul></div>
</div>
<div>
  <div class="bloc"><h2><span class="n">5</span>Contre-mesures testées dans le jumeau numérique</h2>
    <p>Mai 2016 rejoué 100 fois par scénario, réglage sur avril. Gain médian et fourchette du 5ᵉ au 95ᵉ centile.
    Vérification sur mai : délai médian simulé {f(med['p50'], 2)} h contre {f(med['reel'], 2)} h réel
    (écart {f(med['ecart_relatif_pct'], 0)} %, cible ≤ 15 %) ; SLA simulé {f(sla['p50'])} %
    [{f(sla['p5'])} ; {f(sla['p95'])}] contre {f(sla['reel'])} % réel, juste en dehors.</p>
    <table>
      <tr><th>Action</th><th class="c">Efficacité supposée</th><th class="c">Gain de SLA (points)</th><th class="c">Gain de délai médian</th></tr>
      {tableau}
    </table>
    <p style="margin-top:6px;">Si la charge pèse fort sur les délais, A à 75 % monte à +4,0 points.
    Si la check-list prend 15 min par ticket, C à 25 % ne fait plus gagner de délai médian.</p></div>

  <div class="bloc"><h2><span class="n">6</span>Plan d'action</h2>
    <table>
      <tr><th>Quoi</th><th>Qui</th><th>Quand</th></tr>
      <tr><td>Gemba : observer pourquoi les tickets attendent l'utilisateur et changent d'équipe ; estimer l'efficacité réelle de A et de C</td><td>Nadia et les responsables d'équipe</td><td>semaines 1 et 2</td></tr>
      <tr><td>Choisir l'action la plus faisable (C ou A) et définir le périmètre de l'essai</td><td>Nadia et la direction</td><td>fin de semaine 2</td></tr>
      <tr><td>Essai sur quelques semaines, sur une partie des tickets</td><td>équipes concernées</td><td>à partir de la semaine 3</td></tr>
      <tr><td>Liste quotidienne des tickets à risque, 1 h après l'ouverture, avec 3 raisons</td><td>responsables d'équipe</td><td>dès la semaine 1</td></tr>
    </table></div>

  <div class="bloc"><h2><span class="n">7</span>Suivi</h2>
    <ul>
      <li>Chaque semaine : SLA respecté, délai médian et 90ᵉ centile, part du temps en attente (page Direction et page Makigami de Power BI).</li>
      <li>Fin d'essai : comparer le gain réel à la fourchette du jumeau. Hors fourchette : revoir les hypothèses.</li>
      <li>Alerte : en mai, les 20 % de tickets les plus risqués (821) contenaient 33,0 % des dépassements, avec une précision de 67,0 % (40,6 % au hasard). Suivre ces deux chiffres chaque mois.</li>
      <li>Pas de classement des personnes : on suit des équipes et des étapes.</li>
    </ul></div>
</div>
</div>
<div class="pied">{AVERTISSEMENT_FR}</div>
</div></body></html>"""


# ---------------------------------------------------------------- impression

def trouver_edge():
    for p in EDGE:
        if p.exists():
            return p
    sys.exit("Microsoft Edge introuvable : impossible de créer les PDF.")


def edge(args, profil):
    subprocess.run([str(trouver_edge()), "--headless=new", "--disable-gpu",
                    "--no-first-run", f"--user-data-dir={profil}", *args],
                   check=True, capture_output=True, timeout=120)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--captures", action="store_true")
    parser.add_argument("--dossier-captures", default=None)
    args = parser.parse_args()

    d, res, val = lire_jumeau()
    SORTIE.mkdir(parents=True, exist_ok=True)
    html_diapos = SORTIE / "slides_en.html"
    html_a3 = SORTIE / "fiche_a3.html"
    html_diapos.write_text(diapos(d, res, val), encoding="utf-8")
    html_a3.write_text(fiche_a3(d, res, val), encoding="utf-8")

    profil = Path(tempfile.mkdtemp(prefix="edge_flux_clair_"))
    try:
        for html in (html_diapos, html_a3):
            pdf = html.with_suffix(".pdf")
            edge(["--no-pdf-header-footer", f"--print-to-pdf={pdf}", html.as_uri()], profil)
            print("PDF écrit :", pdf.relative_to(RACINE))
        if args.captures:
            cap = Path(args.dossier_captures or tempfile.gettempdir())
            cap.mkdir(parents=True, exist_ok=True)
            for i in range(1, 6):
                png = cap / f"diapo_{i}.png"
                edge(["--hide-scrollbars", "--window-size=1280,720", f"--screenshot={png}",
                      html_diapos.as_uri() + f"?s={i}"], profil)
            png = cap / "fiche_a3.png"
            edge(["--hide-scrollbars", "--window-size=1587,1122", f"--screenshot={png}",
                  html_a3.as_uri()], profil)
            print("Captures écrites dans :", cap)
    finally:
        shutil.rmtree(profil, ignore_errors=True)


if __name__ == "__main__":
    main()
