# CDI-02-P1 — Campagne comparative de 1 800 missions

**Statut : proposition prête à valider avant la campagne complète.** Préparée le 31/12/2026.
La version CDI-02-P0 et son résultat nul (graine 0, 15 missions) restent la référence technique.
P1 utilise les fichiers P0 sans changement et n'introduit aucune optimisation des mécanismes pour obtenir une différence. CDI-01 et CDI-TRADER sont hors périmètre.

## 1. Questions de recherche

- Primaire : la mémoire collective persistante (C) modifie-t-elle le score moyen par rapport à l'isolement (A) ?
- Secondaires : l'échange temporaire (B) modifie-t-il le score par rapport à A ? C diffère-t-il de B ?
- Exploratoire : dans quels environnements le canal est-il consulté, quelles décisions change-t-il, quels transferts attendus sont positifs ou négatifs ?

Les effets peuvent être positifs, négatifs ou nuls. Aucun classement n'est attendu à l'avance.

## 2. Plan figé proposé

| Élément | Définition |
|---|---|
| Graines de la campagne complète | 101 à 120 incluses |
| Conditions | A : isolés ; B : communication temporaire ; C : mémoire partagée |
| Missions par condition et graine | 30 |
| Tours par mission | 30 |
| Agents par tour | 3 |
| Total missions | 1 800 |
| Total tours | 54 000 |
| Total actions | 162 000 |

Les graines 0 (pilote) et 999–1000 (test technique) sont exclues de la campagne complète.
Chaque graine est un bloc apparié : mêmes scénarios et tirages potentiels dans les trois conditions. Chaque couple graine-condition démarre sans expérience passée et conserve ses mémoires selon sa politique pendant ses 30 missions. Aucune mémoire n'est transmise entre graines ou conditions.

### Environnements

Les 15 premières missions de chaque bloc sont mixtes. Les suivantes parcourent les 4 autres environnements dans l'ordre abondant, rare, dispersé, instable, avec un décalage initial égal à graine modulo 4. La rotation équilibre les 15 missions restantes sur les 20 graines. Le scénario réellement appliqué est enregistré dans chaque ligne du jeu de données et dans le manifeste.

| Environnement | Missions par condition | Total trois conditions |
|---|---:|---:|
| Mixte | 300 | 900 |
| Abondant | 75 | 225 |
| Rare | 75 | 225 |
| Dispersé | 75 | 225 |
| Instable | 75 | 225 |
| Total | 600 | 1 800 |

L'ordre n'est pas randomisé librement (bloc mixte d'abord) : les comparaisons entre environnements peuvent donc être confondues avec l'expérience accumulée. Ne pas interpréter une différence environnementale comme un effet causal isolé.

### Paramètres

Tous les paramètres biologiques abstraits et règles du moteur sont ceux de P0 : compétences initiales fixes, apprentissage 0,08, exploration 0,12, poids du canal au plus 0,30, mêmes récompenses, mécanismes de mémoire et mesure contrefactuelle de l'influence. Aucune adaptation de paramètres pendant P1. Voir [PROTOCOLE_CDI_02_P0.md](PROTOCOLE_CDI_02_P0.md).

## 3. Analyse annoncée avant exécution

L'unité statistique est le bloc de graine apparié, soit **20 blocs** et non 1 800 observations indépendantes. Les missions qui se suivent partagent de la mémoire.

Pour chaque graine et condition, calculer la moyenne des scores collectifs des 30 missions. Calculer ensuite les différences intra-graine C−A, B−A et C−B. Moyenne, écart type, nombre de différences positives/négatives/nulles et intervalle bootstrap percentile à 95 % par rééchantillonnage de 20 blocs appariés avec remise (10 000 réplications, graine d'analyse 21022027 indépendante du moteur).

C−A est le seul contraste primaire. B−A et C−B sont secondaires et descriptifs : pas de déclaration confirmatoire multiple. Les intervalles sont approximatifs avec 20 blocs ; ils caractérisent uniquement la variabilité de la simulation selon ces graines. Un effet nul ou un intervalle recouvrant zéro ne démontre ni l'équivalence ni l'absence générale de bénéfice de la coopération. Pas de seuil post-hoc ni de suppression de blocs défavorables.

Les scores par environnement, taux de réussite, expositions, décisions modifiées, transferts et trajectoires sont descriptifs. Une éventuelle étude d'apprentissage sans mise à jour des croyances demanderait un contrôle distinct (hors des 1 800 missions) et un nouveau protocole. A reste le contrôle de l'effet du canal collectif, et non de l'apprentissage individuel.

## 4. Exécution et vérifications

Depuis la racine du dépôt contenant P0 et P1, Python 3.10+ avec bibliothèque standard :

```bash
python -m simulations.cdi_02_p1 --describe
python -m unittest discover -s tests -p 'test_cdi_02_p*.py' -v
python -m simulations.cdi_02_p1 --smoke --output results/cdi_02_p1_smoke
```

Le test technique comporte 2 graines hors campagne, 5 missions par condition et graine : 30 missions, 900 tours, 2 700 actions. Ses sorties sont marquées `smoke_non_inferential` et ne contiennent pas d'intervalle de confiance.

**Seulement après validation du plan :**

```bash
python -m simulations.cdi_02_p1 --run-full --output results/cdi_02_p1
```

Le dossier de sortie doit être neuf ou vide. Le manifeste enregistre les graines, le plan, la version de Python et les empreintes SHA-256 du moteur et de l'analyse ; les résultats incluent `missions.csv`, `paired_seed_scores.csv`, `paired_effects.csv`, `environment_summary.csv`, les journaux JSONL et les checkpoints pour chaque graine/condition. Le fichier `COMPLETE.json` n'est écrit qu'après les contrôles de volume et de cohérence. Un répertoire partiel sans ce fichier ne doit pas servir à l'analyse.

Le workflow P1 lance uniquement le test technique lors des changements de la branche dédiée. L'option manuelle `full` est réservée à l'autorisation humaine et dépend de la disponibilité du workflow sur la branche par défaut. Aucun workflow de trading n'est ajouté ou changé.

## 5. Règles d'arrêt et limites

Une anomalie de mémoire, un volume incomplet, une condition non appariée, un fichier écrasé ou un jeu de données corrompu invalide l'exécution. Conserver les traces, corriger la cause et relancer intégralement avec les mêmes graines ; documenter les corrections. Pas d'arrêt anticipé en fonction du score.

Les agents restent un modèle mathématique simplifié : compétences fixes, pas de reproduction, pas de mutation, pas de véritable monde spatial, et pas de dépendance productive entre agents. Une différence de score ne prouve pas une intelligence émergente. L'expérience précède toute évolution génétique du laboratoire (CDI-03).

Aucune connexion externe, aucun courtier, aucun accès aux trades personnels, aucun ordre.
