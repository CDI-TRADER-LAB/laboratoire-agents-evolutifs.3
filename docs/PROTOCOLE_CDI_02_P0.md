# CDI-02-P0 — Validation technique de l'apprentissage et de la mémoire

Protocole approuvé le 31/12/2026. Base historique : `b5d425a755ad517680bf0c1d81cbf4880ac985cd`.
Le projet CDI-02-P0 est distinct de CDI-TRADER. CDI-01 et le moteur CDI-02 historique restent inchangés.

## Objectif et périmètre

Vérifier que trois agents spécialisés peuvent conserver des estimations apprises, échanger de l'information selon une condition contrôlée et modifier leurs décisions sans que l'observateur influence la simulation. Les résultats négatifs ou nuls sont conservés sans ajustement post-hoc.

Ce pilote ne démontre ni intelligence émergente, ni évolution génétique, ni supériorité du collectif.

## Plan expérimental

Une chaîne de cinq missions pour chaque condition, graine initiale 0.
Les trois groupes partagent les mêmes compétences initiales, scénarios, paramètres et tirages potentiels, mais pas leur mémoire.

| Condition | Mémoire privée | Canal collectif | Persistance collective |
|---|---|---|---|
| A — isoles | Entre missions | Aucun | Aucune |
| B — communication_temporaire | Entre missions | Deux tours tous les cinq | Reset à chaque fenêtre |
| C — memoire_partagee | Entre missions | Tous les tours | Entre missions |

Les agents sont créés une fois par groupe ; leurs estimations et compteurs privés sont sauvegardés puis rechargés sur disque après chacune des cinq missions. Il n'y a pas de partage entre groupes, ni de lecture d'une exécution précédente. Les checkpoints sont des états de mémoire agrégés et non une reprise automatique après interruption ; le journal des événements conserve l'historique détaillé.

| Mission | Environnement |
|---|---|
| 1 | mixte |
| 2 | abondant |
| 3 | rare |
| 4 | disperse |
| 5 | instable |

30 tours par mission ; 3 actions par tour. Total : 15 missions, 450 tours et 1 350 actions. Les cinq missions d'une condition sont dépendantes par construction ; elles ne sont pas cinq répétitions statistiques indépendantes. Les environnements sont des poids abstraits par action ; seul l'environnement instable varie au fil des tours. Aucune carte physique, ressource consommable ou interdépendance de production n'est simulée à ce stade.

## Paramètres et règles

| Agent | Observation | Analyse | Construction |
|---|---:|---:|---:|
| Explorateur | 0,90 | 0,25 | 0,20 |
| Analyste | 0,25 | 0,90 | 0,25 |
| Constructeur | 0,20 | 0,25 | 0,90 |

- Compétences fixes. Les estimations initiales sont égales aux compétences ; mise à jour après récompense par moyenne exponentielle de taux 0,08.
- Exploration aléatoire : 12 %. Sinon, choisir l'action dont l'estimation est maximale, avec contribution collective éventuelle (poids maximal 30 %, augmenté selon le nombre d'observations).
- La mémoire collective agrège les récompenses terminées par type d'action, sans distinction d'identité ni de contexte. Cette simplification peut produire des transferts négatifs.
- Probabilité vraie de réussite : bornée entre 0,05 et 0,95, égale à 0,8 × compétence fixe + 0,2 × poids environnemental. Les croyances ne modifient pas la probabilité vraie.
- Récompense uniforme entre 0,65 et 1 en cas de réussite, entre 0 et 0,40 sinon. Contribution = récompense × poids de l'action dans l'environnement.
- Tirages indexés par SHA-256 de la graine et des coordonnées mission/tour/agent/action/usage (sans condition). Les tirages de l'exploration, de l'issue et de la récompense sont séparés. Une divergence de choix ne décale pas les tirages ultérieurs.
- Toutes les décisions d'un tour voient la mémoire collective du début de ce tour. Les récompenses sont ajoutées au canal après les trois actions. En B, le premier tour d'une fenêtre échange ses résultats avec le deuxième ; les données du canal sont ensuite effacées. Les croyances individuelles restent privées et ne sont pas directement modifiées par la lecture du canal.
- Les agents ne consultent jamais les résultats futurs ni les journaux de l'observateur. Ce dernier reçoit des événements immuables après décision.

## Indicateurs

- Score collectif, contributions par agent, actions, réussites et échecs, tours dont le score atteint 1,5.
- Nombre de consultations du canal (exposition) séparé du nombre de décisions effectivement changées.
- Contrefactuel : proposer avec et sans mémoire collective en conservant la même mémoire privée et le même tirage exploratoire. Influence uniquement si les actions diffèrent.
- Transfert positif ou négatif si l'écart de contribution attendue (calculée par l'environnement, non donnée à l'agent) dépasse +0,02 ou est inférieur à -0,02. Sinon neutre.
- Traces des croyances avant/après, des comptes privés et collectifs, et du résultat de chaque action pour analyser changements de stratégie et erreurs répétées.

## Lancement et sorties

Depuis la racine du dépôt, Python 3.10+ sans dépendance externe :

```bash
python -m unittest discover -s tests -p test_cdi_02_p0.py -v
python -m simulations.cdi_02_p0 --seed 0 --output results/cdi_02_p0
```

Le dossier de sortie doit être neuf ou vide pour préserver les campagnes précédentes.

- `manifest.json` : paramètres et version.
- `missions.csv` : 15 lignes détaillées.
- `summary.csv` : 3 lignes de synthèse.
- `events.jsonl` : 1 350 événements.
- `checkpoints/<condition>/mission-XX.json` : 15 états de mémoire.

Le workflow dédié produit un artefact de ces fichiers (conservation 30 jours). Il ne contacte aucun service de trading, n'utilise aucun secret et ne transmet aucun ordre. Le workflow s'exécute sur les modifications ciblées de la branche dédiée ; le déclenchement manuel dépend de la disponibilité du workflow sur la branche par défaut.

## Critères de passage

- Volume exact, politiques de mémoire, séparation des conditions, scénarios appariés, absence de fuite temporelle.
- Reproductibilité des fichiers à graine et environnement Python identiques.
- Résultats inchangés sans observateur.
- Test contrôlé montrant que le canal peut changer une décision, indépendamment du résultat de la campagne.
- Conservation de tous les résultats, y compris absence d'influence. Aucune optimisation des paramètres sur ce pilote.
- Comparaison Git confirmant que tous les fichiers historiques sont inchangés.

Le succès du pilote est technique. Avant 1 800 missions, préenregistrer les graines, le plan d'analyse, des répétitions indépendantes, une condition de référence et les critères de comparaison. Évaluer ensuite les profils par environnement et la sensibilité aux paramètres sans modifier les hypothèses pour obtenir un résultat voulu.
