"""
La liste des tâches du projet Flux Clair, étape par étape.

Elle est utilisée par outils/creer_taches_github.py pour créer les tâches
("issues") dans GitHub et les ranger dans le tableau GitHub Projects.

Chaque tâche : étape, titre, description, fait (True si déjà terminée).
Les codes F1…F7 et I1…I10 renvoient à docs/03_cahier_des_charges.md.
L'étape 12 (candidature) n'a volontairement aucune tâche dans GitHub.
"""

ETAPES = {
    0: "Préparation",
    1: "Besoin",
    2: "Faisabilité",
    3: "Cahier des charges",
    4: "Architecture",
    5: "Organisation",
    6: "Données",
    7: "Makigami SQL",
    8: "Alerte précoce",
    9: "Jumeau numérique",
    10: "Power BI et décision",
    11: "Évaluation et mise en ligne",
    99: "Plus tard",
}

TACHES = [
    # --- Déjà faites ---
    (0, "Créer le dépôt, le .gitignore et le .env.example",
     "Dépôt GitHub privé relié au dossier, .gitignore qui bloque données et secrets, "
     "Power BI Desktop installé (Microsoft Store, 2.161.851.0).", True),
    (1, "Rédiger la page besoin",
     "Utilisatrice, problème, décisions, objectifs chiffrés fixés avant les résultats : docs/01_besoin.md.", True),
    (2, "Télécharger les données et vérifier leur empreinte",
     "UCI n° 498, licence CC BY 4.0, zip vérifié par SHA-256 : src/telecharger_donnees.py.", True),
    (2, "Vérifier les dates, les manques, les doublons et le sens de made_sla",
     "made_sla : true = respecté, false = dépassé, écrit à la fermeture. "
     "src/faisabilite.py et docs/02_faisabilite.md.", True),
    (3, "Rédiger le cahier des charges et les 10 fiches d'indicateurs",
     "F1 à F7, 3 actions Lean, règle de jugement de l'alerte, I1 à I10 : docs/03_cahier_des_charges.md.", True),
    (4, "Rédiger l'architecture",
     "Schéma, couches de la base, rôle des outils, risques : docs/04_architecture.md.", True),
    (5, "Créer la liste des tâches dans GitHub Projects",
     "Script outils/creer_taches_github.py et page docs/05_organisation.md.", True),

    # --- 6. Données (F1) ---
    (6, "Lancer PostgreSQL 17 dans Docker",
     "docker-compose.yml qui lit le mot de passe dans .env. Une commande pour démarrer. (F1)", False),
    (6, "Charger le CSV dans le schéma brut",
     "Copie fidèle, tout en texte, 141 712 lignes attendues. (F1)", False),
    (6, "Nettoyer dans le schéma propre",
     "Types, ? remplacé par une valeur vide, 5 doublons et état -100 retirés, période du 29/02 au 31/05/2016. (F1)", False),
    (6, "Construire le schéma en étoile",
     "Faits (événement, séjour, incident) et dimensions (équipe, état, priorité, catégorie, canal, date). (F1)", False),
    (6, "Écrire les tests de qualité des données",
     "pytest : nombre de lignes, aucun doublon, dates dans l'ordre, sens de made_sla, aucune personne exposée. (F1)", False),
    (6, "Rejouer le chargement et les tests dans GitHub Actions",
     "Base jetable, données retéléchargées depuis l'UCI, tests à chaque push. (F1)", False),

    # --- 7. Makigami SQL (F2) ---
    (7, "Calculer le temps écoulé par case du Makigami",
     "Vue SQL équipe × état, médiane et 90e centile, cases à faible effectif signalées. (I7)", False),
    (7, "Calculer les passages, les retours et l'indice ping-pong",
     "Vues SQL des passages entre équipes, retours A→B→A, réouvertures, bon du premier coup. (I4, I5, I6)", False),
    (7, "Calculer les indicateurs généraux en SQL",
     "Taux de SLA, délai de résolution, volume, part du temps en attente. (I1, I2, I3, I8)", False),
    (7, "Contrôler la carte avec PM4Py",
     "Passages d'une étape à l'autre comptés par PM4Py, cible : 100 % identiques au SQL. (F2)", False),

    # --- 8. Alerte précoce (F3) ---
    (8, "Préparer les informations connues 1 h après l'ouverture",
     "Une ligne par ticket encore ouvert à + 1 h, avec un test automatique contre les fuites d'information. (F3)", False),
    (8, "Calculer la règle simple",
     "Score 0 à 3 : priorité 1 ou 2, au moins 2 équipes, attente de l'utilisateur. (F3)", False),
    (8, "Entraîner le modèle d'alerte",
     "scikit-learn, apprentissage sur le 29/02-30/04, test sur mai 2016. (F3)", False),
    (8, "Comparer le modèle à la règle simple",
     "Précision moyenne et rappel à 20 %, intervalle bootstrap à 95 %, verdict écrit même s'il est négatif. (I9)", False),
    (8, "Expliquer chaque risque et l'écrire dans la base",
     "Les 3 raisons principales par ticket, dans le schéma alerte. (F3)", False),

    # --- 9. Jumeau numérique (F4, F5) ---
    (9, "Écrire les hypothèses de la simulation",
     "Taille et horaires des équipes, règles de file d'attente, période de chauffe. (F4)", False),
    (9, "Construire le jumeau avec SimPy",
     "Arrivées, orientation vers les équipes, durées par état, tirées des données de mars-avril. (F4)", False),
    (9, "Vérifier le jumeau sur mai 2016",
     "Écart sur le délai médian ≤ 15 % et réalité dans la fourchette simulée. (I10)", False),
    (9, "Mesurer l'effet des hypothèses",
     "Faire varier la taille et les horaires des équipes, et montrer ce qui change. (F4)", False),
    (9, "Simuler les 3 actions Lean",
     "Situation actuelle + 3 actions × 3 niveaux = 10 scénarios, au moins 100 simulations chacun, dans le schéma jumeau. (F5)", False),

    # --- 10. Power BI et décision (F6, F7) ---
    (10, "Connecter Power BI à la base",
     "Mode Import, format .pbip ; sinon, fichiers Parquet. Mot de passe saisi dans Power BI seulement. (F6)", False),
    (10, "Créer les relations et les mesures DAX",
     "Avec le serveur MCP Power BI Authoring de Microsoft, après une sauvegarde du modèle. (F6)", False),
    (10, "Construire la page Direction",
     "SLA, délai, volume et tendance. (F6)", False),
    (10, "Construire la page Makigami",
     "Équipes en lignes, étapes en colonnes, temps écoulé, retours, ping-pong. (F6)", False),
    (10, "Construire la page Tickets à risque",
     "Liste des tickets ouverts triés par risque, avec leurs raisons. (F6)", False),
    (10, "Construire la page Simulateur",
     "Choix d'une action et de son niveau : la carte, le SLA et le délai changent, en fourchette. (F6)", False),
    (10, "Rédiger la fiche A3",
     "Problème, causes, actions, suivi. (F7)", False),
    (10, "Préparer 5 diapositives en anglais",
     "Pour un comité de décision. (F7)", False),

    # --- 11. Évaluation et mise en ligne ---
    (11, "Comparer 15 chiffres de Power BI au SQL",
     "Cible : 15 sur 15 identiques. (objectif de l'étape 1)", False),
    (11, "Vérifier 20 tickets à la main",
     "Vérification faite par moi, ticket par ticket, dans le journal brut.", False),
    (11, "Faire le bilan de l'écart entre la simulation et la réalité",
     "Résultat de I10, sans arrondir dans le sens qui arrange.", False),
    (11, "Vérifier ce que permet le compte étudiant Power BI",
     "La publication sur le web demande une licence Pro ou PPU selon Microsoft. Sinon : vidéo et captures.", False),
    (11, "Écrire le README final en français et en anglais",
     "Résultats, captures, limites, citation des auteurs, avertissement d'absence de lien avec ServiceNow.", False),
    (11, "Enregistrer la vidéo de démo de 90 secondes",
     "Choisir une action dans Power BI et montrer la carte, le SLA et le délai qui changent.", False),
    (11, "Vérifier tout l'historique Git puis rendre le dépôt public",
     "Aucun secret, aucune donnée brute, aucun e-mail personnel dans aucun commit.", False),

    # --- Plus tard ---
    (99, "Version 2 : ajouter les changements (BPI Challenge 2014)",
     "Seulement quand la version 1 marche bien. Lire d'abord la licence sur data.4tu.nl.", False),
]
