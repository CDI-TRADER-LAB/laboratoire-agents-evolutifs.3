# CDI-02-P1 — Rapport de campagne comparative

**Date :** 31/12/2026, Guadeloupe.  
**Code expérimenté :** [91d1fc8](https://github.com/CDI-TRADER-LAB/laboratoire-agents-evolutifs.3/commit/91d1fc8984dae84a9fd38b0b7828e5760724fe60), Python 3.12.16.
**Protocole :** [CDI-02-P1](PROTOCOLE_CDI_02_P1.md), validé avant lancement. Paramètres et moteur P0 strictement inchangés.

## 1. Intégrité de la campagne

La campagne complète a été exécutée localement avec les graines 101 à 120. Aucun bloc supprimé, aucune optimisation post-hoc, aucune connexion externe ou financière. Le fichier COMPLETE.json confirme 1 800 missions, 54 000 tours et 162 000 actions. Les 1 800 checkpoints et tous les événements ont été contrôlés : ordre des agents et des tours, scénarios appariés, volume exact, compteurs de mémoire, fenêtres collectives, mise à jour des croyances, récompenses et contributions. Les tirages potentiels observés correspondent entre conditions lorsque la même action est choisie. Les fichiers sources des onze ajouts correspondent exactement au commit validé.

## 2. Résultats descriptifs

| Indicateur | A — Isolement | B — Communication | C — Mémoire collective |
|---|---:|---:|---:|
| Missions | 600 | 600 | 600 |
| Actions | 54 000 | 54 000 | 54 000 |
| Score moyen | 54,83858459 | 54,83858459 | 54,83423704 |
| Réussites | 45 683 | 45 683 | 45 676 |
| Échecs | 8 317 | 8 317 | 8 324 |
| Taux de réussite | 84,59815 % | 84,59815 % | 84,58519 % |
| Expositions collectives | 0 | 21 600 | 54 000 |
| Décisions effectivement modifiées | 0 | 0 | 22 |
| Transferts attendus positifs | 0 | 0 | 3 |
| Transferts attendus négatifs | 0 | 0 | 19 |

Les 22 changements dans C représentent 0,04074 % des actions. Les transferts sont des **écarts attendus de contribution** calculés par le contrefactuel local, pas des gains/pertes effectivement observés sur un même tirage. Ils sont distincts du score global.

## 3. Comparaison statistique préannoncée

Unité statistique : moyenne des 30 missions par condition pour chacune des 20 graines appariées. Bootstrap percentile 95 % sur les blocs, 10 000 réplications, graine d'analyse 21022027.

| Contraste | Statut | Différence moyenne | IC 95 % bootstrap | Blocs + / 0 / − |
|---|---|---:|---|---|
| C−A | Primaire | −0,00434755 | [−0,01033529 ; +0,00101761] | 1 / 15 / 4 |
| B−A | Secondaire | 0 | [0 ; 0] | 0 / 20 / 0 |
| C−B | Secondaire | −0,00434755 | [−0,01033529 ; +0,00101761] | 1 / 15 / 4 |

La différence C−A représente −0,00793 % du score moyen A. Son intervalle contient zéro. La campagne **ne démontre pas une amélioration ni une dégradation générale** de la performance sous mémoire partagée. Les deux autres contrastes sont descriptifs. Une différence nulle observée ne permet pas de conclure à l'équivalence. Le nombre d'unités statistiques indépendantes est 20, et non 1 800.

## 4. Analyse exploratoire des décisions

Les 22 décisions modifiées concernent exclusivement le **Constructeur** : 12 passages de construction vers analyse, 10 vers observation. Aucun changement détecté chez l'Explorateur et l'Analyste. Les cinq blocs affectés ont pour graines 103, 108, 113, 114, 118. Premier changement à la mission 17 ; aucun au cours des 15 premières missions mixtes. Les trois transferts positifs en espérance sont tous observés dans l'environnement instable, graine 118.

| Environnement | Changements | Transferts positifs | Transferts négatifs |
|---|---:|---:|---:|
| Mixte | 0 | 0 | 0 |
| Abondant | 5 | 0 | 5 |
| Rare | 0 | 0 | 0 |
| Dispersé | 9 | 0 | 9 |
| Instable | 8 | 3 | 5 |

Les 19 transferts négatifs attendus sur 22 correspondent à 86,36 % des décisions influencées, mais seulement 0,03519 % de toutes les actions de C. La somme des écarts de contribution attendue des 22 décisions est −4,2454 points. Cette quantité n'est pas le score collectif observé et ne doit pas lui être additionnée.

Le score du Constructeur est seul affecté dans les moyennes par agent ; le score moyen des deux autres agents est identique. Ce résultat suggère une **hypothèse** de transfert peu adapté à la spécialisation : la mémoire collective agrège les récompenses par action sans distinction d'identité ni de contexte. Le mécanisme de confiance partagée pourrait ainsi pousser un spécialiste à délaisser sa meilleure action dans certains contextes. Une expérience dédiée doit vérifier cette hypothèse, sans ajuster P1 a posteriori.

## 5. Conclusion et limites

- La mémoire a un effet comportemental mesurable dans ce modèle, bien que rare.
- Aucune supériorité du collectif n'est établie. La communication temporaire reste sans effet observé sous les paramètres retenus.
- Les différences entre environnements peuvent être confondues avec l'expérience accumulée (bloc mixte d'abord). L'absence de changement dans les 15 premières missions ne prouve donc pas un effet causal de l'âge ou du contexte.
- Les dispositions initiales restent fixes, la connaissance est agrégée, les ressources sont abstraites et les actions indépendantes. Cette expérience ne démontre ni intelligence émergente, ni mutation, ni apprentissage généralisable à des agents réels.
- Le contrôle A isole l'effet des canaux collectifs, pas celui de l'apprentissage individuel : une référence sans apprentissage est requise pour le mesurer.

Proposition de prochaine phase (non exécutée) : P2 contrôlée, comparer la mémoire collective indifférenciée à une mémoire contextualisée par agent/action/environnement, et ajouter une référence sans apprentissage dans une expérience distincte. Préenregistrer les nouvelles hypothèses et conserver intégralement P0 et P1. Ne pas modifier le moteur existant pour maximiser artificiellement le score.

## 6. Conservation des résultats

Les fichiers de synthèse, le manifeste et les traces des 22 décisions influencées sont versionnés avec ce rapport. L'archive complète remise au propriétaire contient les 1 800 lignes de missions, les 162 000 événements, les 1 800 checkpoints, toutes les analyses, le code exact validé et le script de vérification ; les données brutes volumineuses ne sont pas ajoutées au dépôt public.

Empreinte SHA-256 de l’archive complète : `72643905be94e651c14fea178ed47262cf10a9c9df2cb7162ee755a3f407ca99`.
