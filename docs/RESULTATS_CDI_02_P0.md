# CDI-02-P0 — Premier bilan technique

Exécution locale du 31/12/2026, Python 3.12.16, graine 0, version CDI-02-P0/1.
Paramètres : [protocole](PROTOCOLE_CDI_02_P0.md). Aucun paramètre ajusté après observation du résultat.

| Condition | Missions | Score moyen | Réussites | Échecs | Expositions collectives | Décisions modifiées |
|---|---:|---:|---:|---:|---:|---:|
| A — Isolement | 5 | 53,048586 | 379 | 71 | 0 | 0 |
| B — Communication temporaire | 5 | 53,048586 | 379 | 71 | 180 | 0 |
| C — Mémoire partagée | 5 | 53,048586 | 379 | 71 | 450 | 0 |

Les 15 missions ont produit 450 tours et 1 350 événements. Une répétition à paramètres identiques a produit les mêmes fichiers ; une exécution sans observateur a donné les mêmes résultats et checkpoints.

| Mémoire en fin de chaîne | A | B | C |
|---|---:|---:|---:|
| Observations privées (3 agents) | 450 | 450 | 450 |
| Observations privées par agent | 150 | 150 | 150 |
| Observations collectives persistantes | 0 | 0 | 450 |

Les transferts positifs et négatifs sont nuls dans cette campagne, car aucune action n'a changé sous l'influence du canal collectif par rapport au contrefactuel local. Le test contrôlé avec des croyances proches et une mémoire collective informative produit en revanche des changements de décision et des transferts des deux signes. Il valide le mécanisme, pas les performances en conditions naturelles.

**Interprétation :** la spécialisation initiale, le modèle de récompense et la pondération limitée des connaissances partagées peuvent expliquer la stabilité des choix. Il faut étudier ces hypothèses sans retoucher ce résultat. Une seule chaîne appariée de cinq missions par condition ne permet ni d'établir l'équivalence, ni de conclure à l'absence générale de bénéfice de la coopération.

Les 11 tests dédiés ont réussi localement. Les résultats détaillés sont régénérables avec la commande du protocole et le workflow dédié. Ce bilan n'atteste pas de l'exécution distante de GitHub Actions.
