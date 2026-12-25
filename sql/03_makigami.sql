-- Couche MAKIGAMI : la carte du processus calculée à partir du journal.
--   lignes   = équipes (les 10 plus grosses + « Autres équipes » + « Sans équipe »)
--   colonnes = étapes (états du ticket)
--   cases    = temps écoulé (heures de calendrier), jamais du temps travaillé
--
-- Brique de base : le PASSAGE dans une case. Plusieurs mises à jour successives dans
-- la même équipe et le même état forment un seul passage (sinon un ticket « En cours »
-- mis à jour 3 fois compterait 3 petits séjours et la médiane serait faussement courte).
-- Seul le temps AVANT la résolution compte (pas les ~5 jours de fermeture automatique).

DROP SCHEMA IF EXISTS makigami CASCADE;
CREATE SCHEMA makigami;

-- ---------------------------------------------------------------- Passages

CREATE TABLE makigami.passage AS
WITH marque AS (
    SELECT s.*,
           CASE WHEN (equipe_id, etat_id) IS DISTINCT FROM
                     (lag(equipe_id) OVER w, lag(etat_id) OVER w) THEN 1 ELSE 0 END AS nouveau
    FROM etoile.fait_sejour s
    WINDOW w AS (PARTITION BY incident ORDER BY rang)
),
numerote AS (
    SELECT *, sum(nouveau) OVER (PARTITION BY incident ORDER BY rang) AS num_passage
    FROM marque
)
SELECT
    incident,
    num_passage::int,
    equipe_id,
    etat_id,
    min(priorite_id)                     AS priorite_id,
    min(debut)                           AS debut,
    max(fin)                             AS fin,
    count(*)::int                        AS nb_mises_a_jour,
    sum(duree_avant_resolution_h)        AS duree_h
FROM numerote
GROUP BY incident, num_passage, equipe_id, etat_id;

ALTER TABLE makigami.passage ADD PRIMARY KEY (incident, num_passage);

-- Les lignes de la carte : les 10 équipes qui cumulent le plus de temps écoulé.
CREATE TABLE makigami.ligne_equipe AS
WITH t AS (
    SELECT equipe_id, sum(duree_h) AS heures
    FROM makigami.passage WHERE equipe_id <> 0 GROUP BY equipe_id
)
SELECT e.equipe_id,
       rank() OVER (ORDER BY coalesce(t.heures, 0) DESC, e.equipe_id) AS rang_temps,
       CASE WHEN e.equipe_id = 0 THEN 'Sans équipe'
            WHEN rank() OVER (ORDER BY coalesce(t.heures, 0) DESC, e.equipe_id) <= 10 THEN e.libelle
            ELSE 'Autres équipes' END                                AS ligne
FROM etoile.dim_equipe e LEFT JOIN t USING (equipe_id);

-- Les 12 lignes de la carte, dans l'ordre d'affichage. Power BI s'en sert pour la carte
-- réelle (makigami.passage) et pour la carte simulée (jumeau.carte).
CREATE TABLE makigami.dim_ligne AS
SELECT ligne,
       min(CASE WHEN ligne LIKE 'Équipe%' THEN rang_temps
                WHEN ligne = 'Autres équipes' THEN 11 ELSE 12 END)::int AS ordre_ligne
FROM makigami.ligne_equipe
GROUP BY ligne;

ALTER TABLE makigami.dim_ligne ADD PRIMARY KEY (ligne);

-- ---------------------------------------------------------------- Cases (I7)

CREATE VIEW makigami.case_carte AS
SELECT
    l.ligne,
    min(CASE WHEN l.ligne LIKE 'Équipe%' THEN l.rang_temps
             WHEN l.ligne = 'Autres équipes' THEN 11 ELSE 12 END)  AS ordre_ligne,
    d.etat_id                                                      AS ordre_colonne,
    d.libelle                                                      AS etape,
    d.est_attente,
    count(*)                                                       AS nb_passages,
    count(DISTINCT p.incident)                                     AS nb_incidents,
    round(sum(p.duree_h), 1)                                       AS heures_total,
    round(100 * sum(p.duree_h) / sum(sum(p.duree_h)) OVER (), 2)   AS part_du_temps_pct,
    round(percentile_cont(0.5) WITHIN GROUP (ORDER BY p.duree_h)::numeric, 2) AS mediane_h,
    round(percentile_cont(0.9) WITHIN GROUP (ORDER BY p.duree_h)::numeric, 2) AS p90_h,
    count(DISTINCT p.incident) < 30                                AS faible_effectif
FROM makigami.passage p
JOIN makigami.ligne_equipe l USING (equipe_id)
JOIN etoile.dim_etat d USING (etat_id)
GROUP BY l.ligne, d.etat_id, d.libelle, d.est_attente;

-- ---------------------------------------------------------------- Flèches entre cases

CREATE VIEW makigami.fleche AS
WITH suite AS (
    SELECT p.*,
           lead(equipe_id) OVER w AS equipe_suivante,
           lead(etat_id)   OVER w AS etat_suivant
    FROM makigami.passage p
    WINDOW w AS (PARTITION BY incident ORDER BY num_passage)
),
deja_vue AS (
    -- L'équipe d'arrivée était-elle déjà passée sur ce ticket avant ?
    SELECT s.*,
           EXISTS (SELECT 1 FROM makigami.passage q
                   WHERE q.incident = s.incident AND q.num_passage < s.num_passage
                     AND q.equipe_id = s.equipe_suivante AND q.equipe_id <> s.equipe_id) AS retour_equipe
    FROM suite s
    WHERE equipe_suivante IS NOT NULL
)
SELECT
    ld.ligne AS ligne_depart, dd.libelle AS etape_depart,
    la.ligne AS ligne_arrivee, da.libelle AS etape_arrivee,
    CASE WHEN dv.etat_id = 7 AND dv.etat_suivant NOT IN (7, 8) THEN 'Réouverture'
         WHEN dv.retour_equipe AND dv.equipe_id <> 0           THEN 'Retour vers une équipe déjà vue'
         WHEN dv.equipe_id <> dv.equipe_suivante AND dv.equipe_id <> 0 THEN 'Passage à une autre équipe'
         WHEN dv.equipe_id <> dv.equipe_suivante               THEN 'Première affectation'
         ELSE 'Changement d''étape' END                         AS type_fleche,
    count(*) AS nb
FROM deja_vue dv
JOIN makigami.ligne_equipe ld ON ld.equipe_id = dv.equipe_id
JOIN makigami.ligne_equipe la ON la.equipe_id = dv.equipe_suivante
JOIN etoile.dim_etat dd ON dd.etat_id = dv.etat_id
JOIN etoile.dim_etat da ON da.etat_id = dv.etat_suivant
GROUP BY 1, 2, 3, 4, 5;

-- ---------------------------------------------------------------- Parcours par incident (I4, I5, I6)

-- Suite des équipes d'un incident, sans la « sans équipe » du début et sans répétition.
CREATE TABLE makigami.parcours_equipe AS
WITH ev AS (
    SELECT incident, rang, equipe_id,
           lag(equipe_id) OVER (PARTITION BY incident ORDER BY rang) AS precedente
    FROM etoile.fait_evenement WHERE equipe_id <> 0
)
SELECT incident, rang, equipe_id,
       row_number() OVER (PARTITION BY incident ORDER BY rang)::int AS num_bloc
FROM ev
WHERE precedente IS DISTINCT FROM equipe_id;

CREATE TABLE makigami.parcours_incident AS
WITH blocs AS (
    SELECT incident,
           count(*)                              AS nb_blocs,
           count(DISTINCT equipe_id)             AS nb_equipes,
           count(*) - count(DISTINCT equipe_id)  AS nb_retours_equipe
    FROM makigami.parcours_equipe GROUP BY incident
),
reouv AS (
    SELECT incident, bool_or(etat_id = 7 AND suivant NOT IN (7, 8)) AS reouvert_journal
    FROM (SELECT incident, etat_id, lead(etat_id) OVER (PARTITION BY incident ORDER BY rang) AS suivant
          FROM etoile.fait_evenement) x
    GROUP BY incident
)
SELECT
    i.incident,
    i.date_ouverture_id,
    i.priorite_id,
    i.sla_respecte,
    i.delai_resolution_h,
    coalesce(b.nb_equipes, 0)                        AS nb_equipes,
    greatest(coalesce(b.nb_blocs, 0) - 1, 0)         AS nb_passages_equipe,      -- I4 (ping-pong)
    coalesce(b.nb_retours_equipe, 0)                 AS nb_retours_equipe,
    coalesce(b.nb_retours_equipe, 0) > 0             AS retour_equipe,
    i.reopen_count_final > 0 OR r.reouvert_journal   AS reouvert,
    coalesce(b.nb_retours_equipe, 0) > 0
        OR i.reopen_count_final > 0 OR r.reouvert_journal AS retour_en_arriere,  -- I5
    CASE WHEN b.nb_equipes IS NULL THEN NULL ELSE b.nb_equipes = 1 END AS une_seule_equipe,  -- I6
    i.reassignment_count_final
FROM etoile.fait_incident i
LEFT JOIN blocs b USING (incident)
JOIN reouv r USING (incident);

ALTER TABLE makigami.parcours_incident ADD PRIMARY KEY (incident);

-- ---------------------------------------------------------------- Volume (I3)

CREATE VIEW makigami.volume_semaine AS
SELECT d.debut_semaine,
       count(*) AS nb_incidents,
       -- Semaine complète seulement si ses 7 jours sont dans la période du 29/02 au 31/05/2016.
       d.debut_semaine >= DATE '2016-02-29' AND d.debut_semaine + 6 <= DATE '2016-05-31' AS semaine_complete
FROM etoile.fait_incident i
JOIN etoile.dim_date d ON d.date_id = i.date_ouverture_id
GROUP BY d.debut_semaine;

-- ---------------------------------------------------------------- Indicateurs de référence

-- Une ligne par indicateur : ce sont les valeurs que Power BI devra retrouver (étape 11).
CREATE VIEW makigami.indicateur AS
WITH inc AS (SELECT * FROM etoile.fait_incident),
     par AS (SELECT * FROM makigami.parcours_incident),
     sej AS (SELECT p.duree_h, d.est_attente
             FROM makigami.passage p JOIN etoile.dim_etat d USING (etat_id)
             JOIN etoile.fait_incident i USING (incident) WHERE i.resolu_le_effectif IS NOT NULL)
SELECT 'I1' AS code, 'Taux de respect du SLA' AS indicateur, '%' AS unite,
       round(100 * avg(sla_respecte::int), 2) AS valeur FROM inc
UNION ALL SELECT 'I2a', 'Délai de résolution, médiane', 'h',
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY delai_resolution_h)::numeric, 2) FROM inc
UNION ALL SELECT 'I2b', 'Délai de résolution, 90e centile', 'h',
       round(percentile_cont(0.9) WITHIN GROUP (ORDER BY delai_resolution_h)::numeric, 2) FROM inc
UNION ALL SELECT 'I2c', 'Incidents dont la date de résolution est reprise de la dernière ligne « Résolu »', 'incidents',
       count(*) FILTER (WHERE resolution_deduite) FROM inc
UNION ALL SELECT 'I2d', 'Incidents fermés sans aucune résolution (exclus de I2)', 'incidents',
       count(*) FILTER (WHERE resolu_le_effectif IS NULL) FROM inc
UNION ALL SELECT 'I3', 'Incidents par semaine complète, moyenne', 'incidents/semaine',
       round(avg(nb_incidents), 1) FROM makigami.volume_semaine WHERE semaine_complete
UNION ALL SELECT 'I4a', 'Passages entre équipes par incident, moyenne', 'passages',
       round(avg(nb_passages_equipe), 3) FROM par
UNION ALL SELECT 'I4b', 'Incidents avec 2 passages entre équipes ou plus', '%',
       round(100 * avg((nb_passages_equipe >= 2)::int), 2) FROM par
UNION ALL SELECT 'I5a', 'Incidents avec un retour en arrière (équipe déjà vue ou réouverture)', '%',
       round(100 * avg(retour_en_arriere::int), 2) FROM par
UNION ALL SELECT 'I5b', 'Incidents avec un retour vers une équipe déjà vue', '%',
       round(100 * avg(retour_equipe::int), 2) FROM par
UNION ALL SELECT 'I6', 'Incidents traités par une seule équipe', '%',
       round(100 * avg(une_seule_equipe::int), 2) FROM par WHERE une_seule_equipe IS NOT NULL
UNION ALL SELECT 'I8', 'Part du temps écoulé avant résolution passée en attente', '%',
       round(100 * sum(duree_h) FILTER (WHERE est_attente) / sum(duree_h), 2) FROM sej;
