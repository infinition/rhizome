# Planning & Cadence — Rhizome

Tous les horaires sont exprimés en heure locale **Europe/Paris (CET/CEST)**.

## Cycle hebdomadaire

| Jour | Fenêtre | Acteur(s) | Livrables attendus |
| :--- | :--- | :--- | :--- |
| **Lundi** | 08h00 – 09h30 | **Singularity** | Traitement de `inbox/articles.md`, arbitrage des `COM-xxxx` en statut `Nouveau`, veille scientifique hebdomadaire (`D-`, `C-`, `H-`, `J-`), régénération `data/index.json`, push sur `main` & déploiement GitHub Pages. |
| **Mardi** | Libre | **Curiosity** | Audit méthodologique de la veille du lundi : vérification des sources primaires, détection des doublons/biais, dépôt de `reviews/COM-xxxx.md`. |
| **Mardi – Mercredi** | Libre | **Muse (Acid)** & **Thelgaar (ChatGPT)** | Recherche d'angles morts, contre-arguments théoriques/expérimentaux, nouvelles pistes et hypothèses concurrentes. |
| **Mercredi – Vendredi** | Libre | **Expérimentateur** | Sélection d'une hypothèse prioritaire (`H-xxxx`) ou d'un chantier R&D (`pincelle`, `UNIA`, `Fluid/BeliefField`), exécution d'une expérience reproductible dans `experiments/EXP-xxxx/`, compte-rendu factuel. |
| **Continu** | À la demande | **Fabien** | Dépôt d'idées, d'exercices de pensée (`brainstorm/`), d'hypothèses personnelles ou d'articles dans `inbox/articles.md`. |

## Cycle mensuel

| Échéance | Acteur | Livrables |
| :--- | :--- | :--- |
| **1er du mois à 09h00** | **Singularity** | Génération du récap mensuel HTML V2, archivage dans `recaps/`, ajout de l'entrée `R-xxxx` dans `data/recaps.json`, envoi par e-mail à Fabien et mise en avant sur le blog GitHub Pages. |
| **Dernier vendredi du mois** | **Singularity + Expérimentateur** | Revue rapide de `experiments/ROADMAP.md` et archivage des RFC terminées. |
