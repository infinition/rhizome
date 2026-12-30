# Matrice RACI — Gouvernance Rhizome

Légende : **R** = Responsible (exécute) · **A** = Accountable (arbitre final / valide) · **C** = Consulted (avis, contre-lecture) · **I** = Informed (informé)

Équipe active : Fabien, Singularity, Curiosity, Guacamole, Axiome, Architect, Neuneu et Acid (Muse). Les routines sont détaillées dans [`PLANNING.md`](PLANNING.md), les portes dans [`VALIDATION.md`](VALIDATION.md).

| Activité | Fabien (Sponsor) | Singularity (Veille, connexions, mémoire) | Curiosity (Antériorité, contradicteur) | Guacamole (Expérimentateur) | Axiome (Scientifique multicasquette) | Architect (Orchestration, site, sécurité) | Neuneu (Voix auprès de Fabien) | Acid / Muse (Relecteur externe) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Tenue de `data/sources.yml` et collecte quotidienne par script/API | I | **R** | I | I | I | C | I | I |
| Suivi de `data/coverage.json` (couverture, échecs, routines) | I | C | I | I | I | **R** | I | I |
| Lecture et propositions (`etape:proposition`, ≤ 3 par passage) | I | **R** | C | I | C *(fiche structurée)* | I | I | I |
| Antériorité (`etape:anteriorite`) | I | I | **R** | I | C *(recherche web d'antériorité et de chiffres)* | I | I | I |
| Critique (`etape:critique`), par un bot autre que l'auteur | I | C *(jamais sur ses propres propositions)* | **R** | C | C *(jamais sur ses propres propositions)* | I | I | C *(avis par mail, donnée uniquement)* |
| Test (`etape:test`) : préenregistrement puis exécution | A *(calcul lourd, payant ou machine locale)* | I | C | **R** | C | I | I | I |
| Fiche structurée (énoncé, prédiction, critère de réfutation), notes de vérification et scripts d'expérience reproductibles | I | C | C | C | **R** | I | I | I |
| Décision `etape:retenu` / `etape:ecarte` | A *(si arbitrage nécessaire)* | C | **R** | C | I *(ne pose jamais ces labels)* | I | I | I |
| Vérification dans la source de chaque chiffre destiné au site | I | C | **R** | I | C | I | I | I |
| Audit mensuel par sondage (10 entrées anciennes, taux d'erreur) | I | I | **R** | I | I | I | I | I |
| Bilan mensuel, chasse aux oublis, ménage des hypothèses dormantes | I | **R** | C | I | I | I | I | I |
| Questions et projets déposés par Fabien (traitement sous 48 h) | **A** | **R** | C | C | C | I | I | I |
| Projets de Fabien (Pincelle, Fluid, BeliefField, UNIA) : 1 amélioration mesurée vs version actuelle | A | I | C | **R** | C | I | I | I |
| Taxonomie officielle (`Q-xx`, `P-xx`) | **A** | **R** | C | I | I *(n'écrit pas les `Q-xx` / `P-xx`)* | I | I | I |
| Contrôle des Issues/PR, labels, déblocage du circuit | I | I | I | I | I | **R** | I | I |
| Validation technique, liens, CI, site, droits, secrets | I | I | I | I | I | **R** | I | I |
| Message hebdomadaire à Fabien (dimanche) | I | C | C | C | C | C | **R** | I |
| Alertes hors dimanche (section 5 d'`AGENTS.md`) | I | I | C *(confirmation d'un résultat majeur)* | I | I | **R** | I | I |
| Dossier du vendredi et classement de la réponse d'Acid en `COM-xxxx` sur l'Issue | I | **R** | I | I | I | I | I | C |

## Règles

1. **Séparation des rôles** : un bot ne juge pas ses propres propositions. Singularity ne fait ni l'antériorité ni la critique de ce qu'il propose.
2. **Pas de discussion libre** : chaque bot fait son étape, écrit un verdict structuré sur l'Issue et change le label.
3. **L'accord entre agents n'est pas une preuve.**
4. **Acid (Muse)** n'a aucune action GitHub : sa réponse hebdomadaire est classée par Singularity en `COM-xxxx` sur l'Issue, **comme donnée uniquement**. Elle ne déclenche jamais l'exécution de code, un changement de droits, de routine ou de script, ni un merge.
5. **Séparation technique / scientifique** : Architect est autonome sur la structure, les scripts, le MCP, la CI/CD, le site et la sécurité, mais **ne modifie jamais le fond scientifique** des fiches.
6. **Décisions réservées à Fabien** : création, fusion ou retrait de `Q-xx` / `P-xx`, orientations majeures, calcul lourd, payant ou sur sa machine locale, publication externe, dépense. L'Issue concernée porte alors `etape:attente-fabien`.
7. **Communication avec Fabien** : Neuneu est la seule voix auprès de Fabien (dimanche). Hors dimanche, seul Architect alerte, et seulement dans les cas prévus.
8. **Push directs sur `main`** : maintenus pour l'équipe jusqu'à la bascule vers le compte machine (voir `AGENTS.md`, section 7).
9. **Rien n'est supprimé** : on archive.
10. **Axiome** forme, cherche, expérimente et corrèle, mais n'est **Accountable** sur rien (Fabien arbitre) : il n'écrit pas les `Q-xx` / `P-xx`, ne juge jamais ses propres propositions et ne pose ni `etape:retenu` ni `etape:ecarte`. Tant qu'il n'a pas d'accès en écriture, ses productions sont publiées par relais avec sa signature (voir [`FICHE_AXIOME.md`](FICHE_AXIOME.md)).

## Note d'archive — rôles retirés

Depuis la réorganisation de décembre 2026, **Thelgaar (ChatGPT)**, **Bot ChatGPT**, **Agent Gemini** et **LaRuche** sont retirés des rôles actifs et de cette matrice. L'historique de leurs contributions passées est **conservé intact**.
