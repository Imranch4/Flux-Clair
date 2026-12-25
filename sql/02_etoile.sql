-- Couche ETOILE : le schéma en étoile lu par Power BI et par les analyses.
--
-- Dimensions (les « qui, quoi, quand ») : equipe, etat, priorite, categorie, canal, date.
-- Faits (ce qui s'est passé, avec des chiffres) :
--   fait_evenement : 1 ligne = 1 mise à jour d'un incident
--   fait_sejour    : 1 ligne = le temps écoulé entre deux mises à jour successives,
--                    rangé dans une case du Makigami (équipe × état)
--   fait_incident  : 1 ligne = 1 incident
-- Les durées sont des TEMPS ÉCOULÉS (heures de calendrier), jamais du temps travaillé.

DROP SCHEMA IF EXISTS etoile CASCADE;
CREATE SCHEMA etoile;

-- ---------------------------------------------------------------- Dimensions

CREATE TABLE etoile.dim_etat (
    etat_id      smallint PRIMARY KEY,
    code         text NOT NULL UNIQUE,
    libelle      text NOT NULL,
    famille      text NOT NULL,
    est_attente  boolean NOT NULL
);
INSERT INTO etoile.dim_etat VALUES
    (1, 'New',                'Nouveau',             'Ouverture',  false),
    (2, 'Active',             'En cours',            'Traitement', false),
    (3, 'Awaiting User Info', 'Attente utilisateur', 'Attente',    true),
    (4, 'Awaiting Vendor',    'Attente fournisseur', 'Attente',    true),
    (5, 'Awaiting Problem',   'Attente problème',    'Attente',    true),
    (6, 'Awaiting Evidence',  'Attente preuve',      'Attente',    true),
    (7, 'Resolved',           'Résolu',              'Résolution', false),
    (8, 'Closed',             'Fermé',               'Clôture',    false);

CREATE TABLE etoile.dim_priorite (
    priorite_id  smallint PRIMARY KEY,
    libelle      text NOT NULL
);
INSERT INTO etoile.dim_priorite VALUES
    (1, '1 - Critique'), (2, '2 - Haute'), (3, '3 - Modérée'), (4, '4 - Basse');

-- Équipe 0 = « sans équipe » (début de parcours avant toute affectation).
CREATE TABLE etoile.dim_equipe (
    equipe_id  int PRIMARY KEY,
    code       text NOT NULL UNIQUE,
    libelle    text NOT NULL
);
INSERT INTO etoile.dim_equipe VALUES (0, '(aucune)', 'Sans équipe');
INSERT INTO etoile.dim_equipe
SELECT split_part(g, ' ', 2)::int, g, 'Équipe ' || split_part(g, ' ', 2)
FROM (SELECT DISTINCT assignment_group AS g FROM propre.evenement WHERE assignment_group IS NOT NULL) s;

CREATE TABLE etoile.dim_categorie (
    categorie_id  int PRIMARY KEY,
    code          text NOT NULL UNIQUE,
    libelle       text NOT NULL
);
INSERT INTO etoile.dim_categorie VALUES (0, '(inconnue)', 'Catégorie inconnue');
INSERT INTO etoile.dim_categorie
SELECT split_part(c, ' ', 2)::int, c, 'Catégorie ' || split_part(c, ' ', 2)
FROM (SELECT DISTINCT category AS c FROM propre.evenement WHERE category IS NOT NULL) s;

CREATE TABLE etoile.dim_canal (
    canal_id  smallint PRIMARY KEY,
    code      text NOT NULL UNIQUE,
    libelle   text NOT NULL
);
INSERT INTO etoile.dim_canal VALUES
    (1, 'Phone', 'Téléphone'), (2, 'Self service', 'Libre-service'), (3, 'Email', 'E-mail'),
    (4, 'IVR', 'Serveur vocal'), (5, 'Direct opening', 'Ouverture directe');

CREATE TABLE etoile.dim_date (
    date_id        date PRIMARY KEY,
    annee          smallint NOT NULL,
    mois           smallint NOT NULL,
    libelle_mois   text NOT NULL,
    semaine_iso    smallint NOT NULL,
    debut_semaine  date NOT NULL,
    jour_semaine   smallint NOT NULL,  -- 1 = lundi … 7 = dimanche
    est_week_end   boolean NOT NULL
);
INSERT INTO etoile.dim_date
SELECT d::date,
       extract(year FROM d), extract(month FROM d), to_char(d, 'YYYY-MM'),
       extract(week FROM d), date_trunc('week', d)::date,
       extract(isodow FROM d), extract(isodow FROM d) IN (6, 7)
FROM generate_series(
        (SELECT min(least(opened_at, sys_updated_at))::date FROM propre.evenement),
        (SELECT max(greatest(sys_updated_at, closed_at))::date FROM propre.evenement),
        interval '1 day') AS d;

-- ---------------------------------------------------------------- Faits

-- Une ligne sans équipe garde l'équipe précédente du même incident (choix de l'étape 3).
CREATE TABLE etoile.fait_evenement AS
WITH avec_bloc AS (
    SELECT e.*,
           count(assignment_group) OVER (PARTITION BY incident ORDER BY rang) AS bloc_equipe
    FROM propre.evenement e
)
SELECT
    a.ligne_fichier                                           AS evenement_id,
    a.incident,
    a.rang,
    a.sys_updated_at                                          AS horodatage,
    a.sys_updated_at::date                                    AS date_id,
    et.etat_id,
    coalesce(split_part(first_value(a.assignment_group) OVER (
                 PARTITION BY a.incident, a.bloc_equipe ORDER BY a.rang), ' ', 2)::int, 0) AS equipe_id,
    a.assignment_group IS NOT NULL                            AS equipe_renseignee,
    a.priority::smallint                                      AS priorite_id,
    coalesce(split_part(a.category, ' ', 2)::int, 0)          AS categorie_id,
    a.made_sla,
    a.reassignment_count,
    a.reopen_count,
    a.sys_mod_count
FROM avec_bloc a
JOIN etoile.dim_etat et ON et.code = a.incident_state;

ALTER TABLE etoile.fait_evenement
    ADD PRIMARY KEY (evenement_id),
    ADD UNIQUE (incident, rang),
    ADD FOREIGN KEY (date_id)      REFERENCES etoile.dim_date,
    ADD FOREIGN KEY (etat_id)      REFERENCES etoile.dim_etat,
    ADD FOREIGN KEY (equipe_id)    REFERENCES etoile.dim_equipe,
    ADD FOREIGN KEY (priorite_id)  REFERENCES etoile.dim_priorite,
    ADD FOREIGN KEY (categorie_id) REFERENCES etoile.dim_categorie;

CREATE TABLE etoile.fait_incident AS
WITH ordonne AS (
    SELECT e.*,
           sys_mod_count - lag(sys_mod_count) OVER (PARTITION BY incident ORDER BY sys_mod_count, rang) AS saut
    FROM propre.evenement e
),
par_incident AS (
    SELECT
        incident,
        min(opened_at)                                              AS ouvert_le,
        min(resolved_at)                                            AS resolu_le,
        max(sys_updated_at) FILTER (WHERE incident_state = 'Resolved') AS derniere_ligne_resolu,
        min(closed_at)                                              AS ferme_le,
        count(*)                                                    AS nb_evenements,
        sum(greatest(coalesce(saut, 1) - 1, 0))::int                AS nb_maj_absentes,
        (array_agg(incident_state ORDER BY rang))[1] = 'New'        AS commence_par_new,
        (array_agg(made_sla ORDER BY rang DESC))[1]                 AS sla_respecte,
        (array_agg(priority ORDER BY rang))[1]                      AS priorite_ouverture_id,
        (array_agg(priority ORDER BY rang DESC))[1]                 AS priorite_id,
        (array_agg(category ORDER BY rang DESC))[1]                 AS categorie_finale,
        (array_agg(contact_type ORDER BY rang))[1]                  AS canal_code,
        (array_agg(location ORDER BY rang))[1]                      AS lieu,
        (array_agg(reassignment_count ORDER BY rang DESC))[1]       AS reassignment_count_final,
        (array_agg(reopen_count ORDER BY rang DESC))[1]             AS reopen_count_final,
        (array_agg(closed_code ORDER BY rang DESC))[1]              AS code_cloture
    FROM ordonne
    GROUP BY incident
)
SELECT
    p.incident,
    p.ouvert_le,
    p.ouvert_le::date                                               AS date_ouverture_id,
    p.resolu_le,                                                    -- valeur officielle (resolved_at)
    -- resolved_at est TOUJOURS l'heure de la dernière ligne « Resolved » quand les deux existent
    -- (vérifié par un test). Quand resolved_at manque, on reprend donc cette ligne.
    coalesce(p.resolu_le, p.derniere_ligne_resolu)                  AS resolu_le_effectif,
    p.resolu_le IS NULL AND p.derniere_ligne_resolu IS NOT NULL     AS resolution_deduite,
    p.ferme_le,
    round((extract(epoch FROM coalesce(p.resolu_le, p.derniere_ligne_resolu) - p.ouvert_le) / 3600)::numeric, 4)
                                                                    AS delai_resolution_h,
    p.sla_respecte,
    p.priorite_id::smallint,
    p.priorite_ouverture_id::smallint,
    coalesce(split_part(p.categorie_finale, ' ', 2)::int, 0)        AS categorie_id,
    c.canal_id,
    p.lieu,
    p.nb_evenements,
    p.nb_maj_absentes,
    p.nb_maj_absentes = 0                                           AS journal_complet,
    p.commence_par_new,
    p.reassignment_count_final,
    p.reopen_count_final,
    p.code_cloture  -- connu seulement à la fermeture : interdit dans le modèle d'alerte
FROM par_incident p
JOIN etoile.dim_canal c ON c.code = p.canal_code;

ALTER TABLE etoile.fait_incident
    ADD PRIMARY KEY (incident),
    ADD FOREIGN KEY (date_ouverture_id)     REFERENCES etoile.dim_date,
    ADD FOREIGN KEY (priorite_id)           REFERENCES etoile.dim_priorite,
    ADD FOREIGN KEY (priorite_ouverture_id) REFERENCES etoile.dim_priorite,
    ADD FOREIGN KEY (categorie_id)          REFERENCES etoile.dim_categorie,
    ADD FOREIGN KEY (canal_id)              REFERENCES etoile.dim_canal;

ALTER TABLE etoile.fait_evenement ADD FOREIGN KEY (incident) REFERENCES etoile.fait_incident;

-- Le temps entre une mise à jour et la suivante est rangé dans l'état et l'équipe de la
-- première. La dernière ligne (Closed) n'a pas de suivante : elle n'a pas de séjour.
CREATE TABLE etoile.fait_sejour AS
WITH suite AS (
    SELECT e.*,
           lead(horodatage) OVER (PARTITION BY incident ORDER BY rang) AS fin
    FROM etoile.fait_evenement e
)
SELECT
    s.evenement_id                                                  AS sejour_id,
    s.incident,
    s.rang,
    s.etat_id,
    s.equipe_id,
    s.priorite_id,
    s.horodatage                                                    AS debut,
    s.fin,
    s.date_id,
    round((extract(epoch FROM s.fin - s.horodatage) / 3600)::numeric, 4) AS duree_h,
    -- Part du séjour avant la résolution : c'est elle qui compte dans le délai et le Makigami.
    round((greatest(extract(epoch FROM
             least(s.fin, coalesce(i.resolu_le_effectif, s.fin)) - s.horodatage), 0) / 3600)::numeric, 4)
                                                                    AS duree_avant_resolution_h,
    i.resolu_le_effectif IS NOT NULL AND s.horodatage >= i.resolu_le_effectif AS apres_resolution
FROM suite s
JOIN etoile.fait_incident i USING (incident)
WHERE s.fin IS NOT NULL;

ALTER TABLE etoile.fait_sejour
    ADD PRIMARY KEY (sejour_id),
    ADD FOREIGN KEY (incident)    REFERENCES etoile.fait_incident,
    ADD FOREIGN KEY (etat_id)     REFERENCES etoile.dim_etat,
    ADD FOREIGN KEY (equipe_id)   REFERENCES etoile.dim_equipe,
    ADD FOREIGN KEY (priorite_id) REFERENCES etoile.dim_priorite,
    ADD FOREIGN KEY (date_id)     REFERENCES etoile.dim_date;

CREATE INDEX ON etoile.fait_evenement (incident, rang);
CREATE INDEX ON etoile.fait_sejour (equipe_id, etat_id);

ANALYZE;
