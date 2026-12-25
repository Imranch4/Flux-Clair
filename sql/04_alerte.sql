-- Couche ALERTE (partie données) : ce qu'on sait de chaque ticket 1 heure après son ouverture.
--
-- Règle d'or : chaque information vient d'une mise à jour dont l'heure est <= T
-- (T = ouverture + 1 h). La colonne derniere_maj_utilisee permet de le tester.
--
-- Colonnes INTERDITES (connues seulement à la fermeture, ou recopiées avec leur valeur
-- finale sur toutes les lignes du journal) : made_sla avant la fermeture, resolved_at,
-- closed_at, closed_code, resolved_by, knowledge, et les compteurs finaux de fait_incident.

DROP SCHEMA IF EXISTS alerte CASCADE;
CREATE SCHEMA alerte;

-- Charge du service : +1 à chaque ouverture, -1 à chaque résolution (ou fermeture sans résolution).
CREATE TABLE alerte.charge_service AS
WITH mouvement AS (
    SELECT ouvert_le AS t, 1 AS d FROM etoile.fait_incident
    UNION ALL
    SELECT coalesce(resolu_le_effectif, ferme_le), -1 FROM etoile.fait_incident
)
SELECT t, sum(sum(d)) OVER (ORDER BY t) AS en_cours FROM mouvement GROUP BY t;
CREATE INDEX ON alerte.charge_service (t);

CREATE TABLE alerte.situation_t AS
WITH pop AS (
    -- Tickets encore ouverts à T : pas encore résolus (ni fermés sans résolution).
    SELECT i.incident, i.ouvert_le, i.ouvert_le + interval '1 hour' AS instant_t,
           NOT i.sla_respecte AS cible_depasse,
           CASE WHEN i.ouvert_le < DATE '2016-05-01' THEN 'apprentissage' ELSE 'test' END AS periode,
           i.canal_id
    FROM etoile.fait_incident i
    WHERE coalesce(i.resolu_le_effectif, i.ferme_le) > i.ouvert_le + interval '1 hour'
),
connu AS (
    -- Toutes les mises à jour faites avant T (incluse).
    SELECT e.*, f.equipe_id AS equipe_remplie
    FROM pop p
    JOIN propre.evenement e ON e.incident = p.incident AND e.sys_updated_at <= p.instant_t
    JOIN etoile.fait_evenement f ON f.evenement_id = e.ligne_fichier
),
agrege AS (
    SELECT incident,
           count(*)                                                  AS nb_maj_a_t,
           count(DISTINCT equipe_remplie) FILTER (WHERE equipe_remplie <> 0) AS nb_equipes_a_t,
           bool_or(incident_state = 'Awaiting User Info')            AS deja_attente_utilisateur,
           count(DISTINCT priority) > 1                              AS priorite_changee,
           max(sys_updated_at)                                       AS derniere_maj_utilisee
    FROM connu GROUP BY incident
),
derniere AS (
    -- La photo du ticket à T : sa dernière mise à jour connue.
    SELECT DISTINCT ON (incident) incident, incident_state, priority, impact, urgency,
           category, subcategory, u_symptom, location, u_priority_confirmation,
           reassignment_count, reopen_count, sys_mod_count,
           -- Équipe complétée à l'étape 6 (une ligne vide garde la précédente) ; 0 = sans équipe.
           equipe_remplie                                            AS equipe
    FROM connu c
    ORDER BY incident, rang DESC

)
SELECT
    p.incident, p.ouvert_le, p.instant_t, p.periode, p.cible_depasse,
    a.derniere_maj_utilisee,
    -- Ce qu'on sait du ticket à T
    d.incident_state                         AS etat_a_t,
    d.incident_state = 'Awaiting User Info'  AS en_attente_utilisateur_a_t,
    coalesce(a.deja_attente_utilisateur, false) AS deja_attente_utilisateur,
    d.priority                               AS priorite_a_t,
    d.impact                                 AS impact_a_t,
    d.urgency                                AS urgence_a_t,
    d.category                               AS categorie_a_t,
    d.subcategory                            AS sous_categorie_a_t,
    d.u_symptom                              AS symptome_a_t,
    d.location                               AS lieu,
    c.code                                   AS canal,
    d.equipe                                 AS equipe_a_t,
    d.u_priority_confirmation                AS priorite_confirmee_a_t,
    coalesce(a.priorite_changee, false)      AS priorite_changee,
    coalesce(a.nb_maj_a_t, 0)                AS nb_maj_a_t,
    coalesce(a.nb_equipes_a_t, 0)            AS nb_equipes_a_t,
    d.reassignment_count                     AS reassignment_count_a_t,
    d.reopen_count                           AS reopen_count_a_t,
    d.sys_mod_count                          AS sys_mod_count_a_t,
    round((extract(epoch FROM p.instant_t - a.derniere_maj_utilisee) / 60)::numeric, 1)
                                             AS minutes_depuis_derniere_maj,
    extract(hour FROM p.ouvert_le)::int      AS heure_ouverture,
    extract(isodow FROM p.ouvert_le)::int    AS jour_ouverture,
    -- Tickets ouverts et pas encore résolus dans tout le service à T.
    -- (Au début de la période, la charge est sous-estimée : les tickets d'avant le 29/02 manquent.)
    (SELECT ch.en_cours FROM alerte.charge_service ch WHERE ch.t <= p.instant_t ORDER BY ch.t DESC LIMIT 1)
                                             AS charge_service_a_t,
    -- Règle simple de l'étape 3 : 1 point par condition vraie à T (score de 0 à 3).
    (coalesce(d.priority IN (1, 2), false))::int
      + (coalesce(a.nb_equipes_a_t, 0) >= 2)::int
      + (coalesce(d.incident_state = 'Awaiting User Info', false))::int
                                             AS score_regle
FROM pop p
JOIN etoile.dim_canal c ON c.canal_id = p.canal_id
LEFT JOIN agrege a USING (incident)
LEFT JOIN derniere d USING (incident);

ALTER TABLE alerte.situation_t ADD PRIMARY KEY (incident);
