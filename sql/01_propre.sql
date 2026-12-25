-- Couche PROPRE : bons types, "?" remplacé par une valeur vide (NULL), période retenue.
--
-- Choix (voir docs/06_donnees.md) :
--  * "?" = information inconnue -> NULL.
--  * Les 5 lignes à l'état "-100" (code inconnu, 2 incidents) sont retirées.
--  * Seuls les incidents ouverts du 29/02/2016 au 31/05/2016 sont gardés (98,9 % du fichier).
--  * Les 5 lignes qui partagent un compteur sys_mod_count ne sont PAS des doublons :
--    ce sont des mises à jour différentes (autre heure, autre équipe). On les garde.
--  * Ordre des événements : heure de mise à jour, puis compteur, puis ligne du fichier.
--  * Colonnes sur des personnes (caller_id, opened_by, assigned_to, resolved_by,
--    sys_created_by, sys_updated_by) : retirées. Le projet n'analyse que des équipes.
--  * Colonnes vides à 98-100 % (cmdb_ci, problem_id, rfc, vendor, caused_by) et
--    sys_created_at (37,5 % vide, doublon de opened_at) : retirées.

DROP SCHEMA IF EXISTS propre CASCADE;
CREATE SCHEMA propre;

CREATE FUNCTION propre.vide(x text) RETURNS text
    LANGUAGE sql IMMUTABLE AS $$ SELECT NULLIF(NULLIF(btrim(x), '?'), '') $$;

CREATE FUNCTION propre.horodatage(x text) RETURNS timestamp
    LANGUAGE sql IMMUTABLE AS
    $$ SELECT to_timestamp(propre.vide(x), 'DD/MM/YYYY HH24:MI') AT TIME ZONE 'UTC' $$;

-- "2 - Medium" -> 2
CREATE FUNCTION propre.niveau(x text) RETURNS smallint
    LANGUAGE sql IMMUTABLE AS $$ SELECT split_part(propre.vide(x), ' - ', 1)::smallint $$;

CREATE TABLE propre.evenement AS
WITH typee AS (
    SELECT
        ligne_fichier,
        number                                    AS incident,
        incident_state,
        active::boolean                           AS active,
        reassignment_count::int                   AS reassignment_count,
        reopen_count::int                         AS reopen_count,
        sys_mod_count::int                        AS sys_mod_count,
        made_sla::boolean                         AS made_sla,
        propre.horodatage(opened_at)              AS opened_at,
        propre.horodatage(sys_updated_at)         AS sys_updated_at,
        propre.vide(contact_type)                 AS contact_type,
        propre.vide(location)                     AS location,
        propre.vide(category)                     AS category,
        propre.vide(subcategory)                  AS subcategory,
        propre.vide(u_symptom)                    AS u_symptom,
        propre.niveau(impact)                     AS impact,
        propre.niveau(urgency)                    AS urgency,
        propre.niveau(priority)                   AS priority,
        propre.vide(assignment_group)             AS assignment_group,
        knowledge::boolean                        AS knowledge,
        u_priority_confirmation::boolean          AS u_priority_confirmation,
        propre.vide(notify)                       AS notify,
        propre.vide(closed_code)                  AS closed_code,
        propre.horodatage(resolved_at)            AS resolved_at,
        propre.horodatage(closed_at)              AS closed_at
    FROM brut.evenement
    WHERE incident_state <> '-100'
)
SELECT
    *,
    row_number() OVER (PARTITION BY incident
                       ORDER BY sys_updated_at, sys_mod_count, ligne_fichier)::int AS rang
FROM typee
WHERE opened_at >= DATE '2016-02-29'
  AND opened_at <  DATE '2016-06-01';

ALTER TABLE propre.evenement ADD PRIMARY KEY (ligne_fichier);
ALTER TABLE propre.evenement ADD UNIQUE (incident, rang);
