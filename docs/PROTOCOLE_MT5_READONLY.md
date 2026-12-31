# CDI-TRADER — Connexion MT5 Phase R0 (lecture seule)

Préparation du 31/12/2026. Périmètre révisé : l'utilisateur souhaite des cotations d'un **compte réel Vantage** pour dépasser les marchés synthétiques, depuis son iPhone. Le mode réel est explicitement sélectionnable en lecture seule ; le mode démo reste la valeur par défaut. Aucun accès aux trades personnels et aucun ordre, même démo, à ce stade. Une connexion réelle ne signifie pas une autorisation de trader. Branche séparée du laboratoire évolutif. Le moteur historique CDI-TRADER et CDI-01/P0/P1 restent inchangés.

## Prérequis

L'intégration Python officielle nécessite un terminal MetaTrader 5 installé sur Windows. L'iPhone sert à la supervision ; il n'héberge pas le connecteur Python officiel. Solution proposée : PC Windows disponible ou VPS Windows dédié, piloté à distance depuis iPhone. Aucun VPS n'est souscrit par ce projet. Aucun identifiant ou mot de passe n'est demandé dans GitHub, dans ChatGPT ou dans les paramètres du workflow.

Sur le terminal Windows dédié :

1. Installer MT5 auprès du courtier Vantage, puis Python 3.12 64 bits.
2. Connecter manuellement le compte Vantage choisi (réel pour l'expérience, ou démo), exclusivement avec le mot de passe **investisseur** (lecture seule), de préférence sur un compte dédié à l'observation. Ne jamais utiliser le mot de passe principal sur ce terminal.
3. Désactiver le trading algorithmique dans les paramètres MT5. Dans les options Expert Advisors, maintenir activé le blocage du trading via l'API Python externe.
4. Vérifier les noms exacts des symboles BTCUSD, ETHUSD, XAUUSD dans Market Watch. Le code n'ajoute pas les symboles automatiquement.
5. Lire le dépôt, checkout de la branche `integration/mt5-readonly`, puis installer localement la dépendance officielle :

```powershell
python -m pip install MetaTrader5==5.0.6231
```

Le numéro de compte et serveur attendus restent configurés localement, jamais dans le dépôt. Le mot de passe investisseur est saisi exclusivement dans MT5. Ne pas enregistrer de credentials dans un script ni un fichier versionné.

```powershell
$env:CDI_MT5_EXPECTED_LOGIN = Read-Host "Numéro du compte dédié"
$env:CDI_MT5_EXPECTED_SERVER = Read-Host "Nom exact du serveur Vantage associé"
$terminal = Read-Host "Chemin local du terminal64.exe"
python -m integrations.mt5_readonly --terminal "$terminal" --account-mode real --symbol BTCUSD --timeframe M5 --timeframe H1 --count 200 --output captures/mt5-real-observation-001.json
```

La commande ne doit pas être exécutée tant que le compte dédié en lecture seule, le VPS et les protections du terminal n'ont pas été vérifiés. Les symboles réels peuvent avoir un suffixe ; seules les familles BTCUSD/ETHUSD/XAUUSD et les suffixes explicites conformes au code sont admis. Toute incompatibilité doit être vérifiée sans assouplir les protections.

## Ce que fait le collecteur

- Vérifie la connexion du terminal, son mode de compte sélectionné, l'identité du compte/serveur attendus et la marque Vantage.
- Refuse tout mode autre que celui sélectionné, dont contest ; interdit le réel par défaut. L'option explicite `--account-mode real` ne change aucun verrou de trading. Refuse tous les comptes autorisant le trading. Refuse si le trading API Python ou le trading algorithmique ne sont pas explicitement bloqués.
- Revérifie avant et après chaque lecture ; en cas de changement, données incomplètes ou erreur, échec sans export de capture.
- Lit uniquement les bougies clôturées, à partir de la position 1.
- Vérifie les timestamps UTC, l'ordre chronologique, le nombre de bougies et la cohérence OHLC.
- Enregistre un fichier JSON local : prix, volumes, spread en points, heure UTC et ancienneté de la dernière bougie. L'ancienneté est informative et ne prouve pas l'actualité du flux.
- Ne lit ni les positions, ni les ordres, ni l'historique des transactions. La seule inspection du compte concerne les indicateurs nécessaires au verrou de sécurité ; aucun attribut du compte n'est exporté.
- Ne soumet, ne prévalide et ne modifie aucun ordre. Ne contacte pas Telegram. Aucune API de trading exposée. Ne transmet aucun fichier hors du VPS.
- Ne remplace pas un fichier de capture existant.

## Tests

```bash
python -m unittest discover -s tests -p test_mt5_readonly.py -v
```

Les tests remplacent MT5 par une doublure locale : démo, réel uniquement sur sélection explicite, comptes interdits, mauvais compte, paramètres de trading ouverts, changement de compte, bougies en cours, données incorrectes, absence de fuite d'informations de compte et protection contre écrasement. Le workflow CI ne possède aucun accès broker et n'installe pas la dépendance MT5. La connexion Vantage réelle reste à vérifier sur le terminal Windows dédié.

## Étapes à venir (non exécutées)

- R1 : première capture vérifiée avec le compte réel Vantage en lecture seule, inspection de la disponibilité et fraîcheur du flux.
- R2 : moteur d'évaluation historique indépendant. L'ancien simulateur V3 transmet la variation du tour courant aux analystes et l'utilise également pour déterminer le PnL de ce même tour ; ce biais temporel interdit d'interpréter ses performances comme prédictives. Séparer strictement observation disponible à t, décision à t et résultat sur la période suivante. Aucune modification du moteur historique dans R0.
- R3 : observation en direct et évaluations fictives, comparaison aux références passives, aléatoires et sans transaction, contrôle du risque et décideur unique. Notifications seulement après vérification indépendante.
- Aucun ordre réel ou démo n'est possible dans ce connecteur. Les cotations peuvent aider à mesurer les conditions de marché mais ne prouvent ni la qualité des exécutions, ni une rentabilité. L'approvisionnement de données n'est pas une autorisation de négocier.

## Critères de passage à la phase suivante (à valider avant le démarrage)

1. Observer les cotations du marché réel sur des sessions et régimes variés, conserver des captures horodatées et vérifier leur exhaustivité et fraîcheur.
2. Enregistrer chaque analyse avant la période évaluée : fenêtre réellement connue, prédiction et horizon, décision fictive, motif, version de l'agent et du moteur. Ne jamais corriger rétrospectivement une prédiction.
3. Comparer aux résultats ultérieurs constatés, sous les mêmes données et contraintes temporelles, avec un groupe témoin aux règles figées, une référence aléatoire et une référence sans position. Les coûts, spreads et limites des données doivent être documentés ; les exécutions restent fictives.
4. Isoler les périodes d'adaptation et d'évaluation hors échantillon. Présenter toutes les missions, erreurs, décisions HOLD, pertes fictives, résultats et incertitudes ; contrôler le biais temporel et comparer le comportement des agents plutôt que la seule rentabilité.
5. Présenter un rapport de validation à l'utilisateur. La durée, les critères quantitatifs et le plan statistique restent à préenregistrer. Une amélioration n'autorise aucun ordre automatiquement : toute phase de trading ferait l'objet d'une décision humaine ultérieure séparée.

Le collecteur R0 ne réalise pas ces analyses ; elles feront l'objet d'une implémentation indépendante après vérification de la première capture. Aucun capital réel n'est engagé.

P2 du laboratoire évolutif reste un chantier distinct : groupe témoin sans mise à jour des croyances, mémoire contextuelle et individuelle, protocole préenregistré avant expérience.

## Documentation officielle

- [Intégration Python MT5 : initialize](https://www.mql5.com/en/docs/python_metatrader5/mt5initialize_py)
- [Bougies : copy_rates_from_pos](https://www.mql5.com/en/docs/python_metatrader5/mt5copyratesfrompos_py)
- [Types de compte](https://www.mql5.com/en/docs/constants/environment_state/accountinformation)
- [Autorisation et mot de passe investisseur](https://www.metatrader5.com/en/terminal/help/startworking/authorization)
- [Protection API Python](https://www.metatrader5.com/en/terminal/help/algotrading/trade_robots_indicators)
- [Distribution officielle MetaTrader5](https://pypi.org/project/MetaTrader5/)
