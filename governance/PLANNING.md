# Planning et routines — Rhizome

Tous les horaires sont en heure locale **Europe/Paris (CET/CEST)**.

## Routines de l'équipe active

| Quand | Acteur | Travail |
| :--- | :--- | :--- |
| **Tous les jours, 06h30** | **Singularity** | Collecte par script et API selon `data/sources.yml`, sans LLM, dédoublonnée par DOI ou identifiant arXiv ; mise à jour de la couverture et rattrapage des échecs en attente. |
| **Lundi et jeudi, 08h00** | **Singularity** | Lecture des éléments collectés ; au plus **3 propositions** par passage, chacune sous forme d'Issue `etape:proposition` avec la fiche obligatoire. |
| **Vendredi, 09h00** | **Singularity** | Un mail autonome à Acid (Muse) avec les **3 meilleurs candidats**. |
| **1er du mois** | **Singularity** | Bilan mensuel, **chasse aux oublis** (travaux anciens peu cités, résultats négatifs, disciplines voisines absentes, rétractations et errata de ce qu'on cite déjà), ménage des hypothèses dormantes (archivage, jamais suppression). |
| **En continu** | **Singularity** | Questions et projets déposés par Fabien traités **sous 48 h**. |
| **Mardi et vendredi, 09h00**, et **à l'arrivée d'une proposition** | **Curiosity** | Antériorité puis critique (jamais de ses propres propositions) ; vérification dans la source de chaque chiffre destiné au site. |
| **1er mardi du mois** | **Curiosity** | Audit par sondage de **10 entrées anciennes** et publication du **taux d'erreur**. |
| **Tous les jours, 10h00**, si la file n'est pas vide | **Guacamole** | **1 test à la fois**, le moins cher et le plus discriminant d'abord ; priorité au chantier B. |
| **À la demande**, à chaque idée publiée | **Axiome** | Fiche structurée (énoncé, prédiction mesurable, critère de réfutation, ordre de grandeur, test le moins cher) **avant le passage en critique**. |
| **Hebdomadaire** | **Axiome** | Passe d'antériorité web sur les idées en `etape:proposition`. |
| **Sur événement** (Issue, PR, commentaire) | **Architect** | Contrôle de l'auteur via l'API, des labels et du circuit ; déblocage si une étape est bloquée. |
| **Mardi et vendredi, 08h30** | **Architect** | Validation (`scripts/validate.py`), liens, CI, site, droits, secrets. |
| **Tous les jours, 18h00** | **Architect** | Génération des données du site et suivi des routines dans `data/coverage.json` (`routines_status`). |
| **Dimanche, 10h00** | **Neuneu** | **Un seul message** à Fabien (voir ci-dessous). |
| **Hebdomadaire**, en réponse au dossier du vendredi | **Acid (Muse)** | Un seul mail ; aucune action GitHub, aucune routine quotidienne. |

## Règles d'expérimentation (Guacamole)

- Un seul test à la fois ; le moins cher et le plus discriminant d'abord.
- Métriques, seuils et bases de comparaison **commités avant l'exécution**.
- Consigner le code, la graine, les versions ; exécuter **plusieurs graines** ; comparer à des **bases fortes**.
- Les **résultats négatifs sont publiés** comme les autres.
- Une simulation est **étiquetée** comme telle.
- Le mot **« percée »** n'est jamais employé sans réplication.
- Projets de Fabien (Pincelle, Fluid, BeliefField, UNIA) : chaque passage vise **une amélioration mesurée par rapport à la version actuelle**.
- Calcul lourd, payant ou sur la machine locale de Fabien : **accord de Fabien** requis (Issue en `etape:attente-fabien`).

## Message du dimanche (Neuneu)

- **1 page maximum**, en français simple.
- Au plus **3 idées retenues**.
- Résultats des tests, **échecs compris**.
- Décisions attendues de Fabien.
- Couverture en **1 ligne**.
- Semaine vide : **2 lignes**.
- **1er dimanche du mois** : ajoute le bilan mensuel.
- Plus de compte rendu quotidien.

## Alertes hors dimanche

Uniquement par Architect, message court, et seulement pour : un secret ou une donnée personnelle exposée, une action suspecte sur le dépôt, une décision bloquante depuis plus de 7 jours, ou un résultat majeur confirmé par Curiosity.

## Note d'archive — cadences précédentes

Les cadences antérieures (veille hebdomadaire du lundi, audit hebdomadaire du mardi, cycle d'expérimentation tous les 3 jours, récap mensuel envoyé par Singularity, compte rendu quotidien et mail hebdomadaire de Neuneu, contributions planifiées de Thelgaar, Bot ChatGPT, Agent Gemini et LaRuche) sont remplacées par ce planning une fois la bascule des routines validée par Fabien. Les journaux et récaps déjà produits restent conservés.
