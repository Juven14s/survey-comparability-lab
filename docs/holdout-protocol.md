# Évaluation sur de nouvelles questions

Le lot du 29 novembre 2026 contient 20 paires, 35 questions distinctes et cinq
groupes de cas. Il utilise les questionnaires source anglais CRONOS-3 du volet
« Make it Green! », vagues 1, 2, 4 et 5. Chaque paire compare deux vagues.
La sélection s'appuie sur les textes, avant toute prédiction sur ce lot.

| Groupe | Paires |
|---|---:|
| Responsabilité, confiance et action | 6 |
| Générations | 1 |
| Équité des politiques | 3 |
| Impacts climatiques | 3 |
| Jugements différents sur une même politique | 7 |

Les 35 libellés, après normalisation de la casse, des espaces et de la
ponctuation, sont distincts de ceux du pilote. Certains thèmes se recoupent.
Quelques questions sont réutilisées au sein d'un groupe et sept comparaisons
partagent une structure de questionnaire. Le lot teste ces cas ciblés. Il couvre
un seul programme d'enquête et sa répartition dépend de la sélection des
questions. Conserver les comptes par groupe et vérifier la présence de cas
équivalents et de différences mécaniques avant d'interpréter la précision et le
rappel. Une dimension sans exemple positif a un rappel indéfini. Pour une
validation inter-programmes, prévoir ensuite des instruments issus d'autres
programmes du volet Green.

## Annotation à l'aveugle

1. Donner à chaque annotateur une des deux copies `annotation-1.xlsx` et
   `annotation-2.xlsx`. Chacun lit les paires dans **Questions**, puis saisit
   ses cinq verdicts, raisons et extraits dans **Annotations**. Les consignes
   figurent dans le fichier. Les annotations de l'autre personne et les sorties
   modèles deviennent accessibles après ce premier passage.
2. Récupérer les deux fichiers remplis. Calculer l'accord brut et le kappa de
   Cohen par dimension. Conserver les deux fichiers et le rapport d'accord.
3. Discuter les désaccords avant d'examiner les prédictions. Ouvrir une copie
   vierge comme fichier d'arbitrage et remplir seulement les lignes signalées.
   Conserver le motif de chaque décision. Le script produit ensuite la
   référence à partir des accords et de ces arbitrages.
4. Geler la référence (fichier, empreinte et date). Évaluer les règles, puis les
   deux profils hybrides déjà définis. Publier la matrice des trois verdicts
   par dimension, le rappel sur les différences et les alertes non vérifiables
   séparément. La précision utilise les alertes pour lesquelles la référence
   tranche. Les abstentions sur des différences établies comptent comme
   différences manquées.

Message à transmettre séparément à chaque annotateur avec sa copie.

> Bonjour, peux-tu comparer ces 20 paires de questions d'enquête en suivant
> l'onglet Consignes ? Pour chaque paire, renseigne les cinq dimensions dans
> l'onglet Annotations et retourne-moi ta copie avant de discuter des verdicts
> avec l'autre personne. Tu peux utiliser « indeterminate » quand les textes
> ne permettent pas de trancher.

Depuis la racine du dépôt, avec l'environnement installé, utiliser des noms de
sortie uniques pour conserver les résultats de chaque étape.

```powershell
$python = '.\.venv\Scripts\python.exe'
& $python scripts/review_holdout.py reconcile annotation-1-remplie.xlsx annotation-2-remplie.xlsx --report data/holdout/accord.json
& $python scripts/review_holdout.py reconcile annotation-1-remplie.xlsx annotation-2-remplie.xlsx --arbitration arbitrage.xlsx --reference data/holdout/reference.jsonl --report data/holdout/arbitrage.json
```

Quand les deux annotateurs s'accordent sur tous les verdicts, omettre
`--arbitration`. Vérifier le modèle chargé réellement avant chaque run hybride
et utiliser un chemin de cache distinct par profil. `PAIRS_PATH` doit pointer
vers la nouvelle référence. Les prédictions du CLI alimentent la commande
`score`, qui produit les chiffres à retenir pour ce lot.

```powershell
$env:PAIRS_PATH = 'data/holdout/reference.jsonl'
& $python -m survey_guard.cli evaluate --method rules --split test --output data/holdout/regles.json
& $python scripts/review_holdout.py score data/holdout/reference.jsonl data/holdout/regles.json data/holdout/regles-scores.json
Remove-Item Env:PAIRS_PATH
```

Répéter avec `--method hybrid` et des fichiers distincts pour le 1,5B et le
3B. Relever la révision du modèle, le moteur, le nombre de workers et les
cache hits. Conserver le prompt v2 pendant la comparaison.

## Essai avec un chercheur

Choisir une paire pilote que la personne découvre, avec une alerte de recodage
et une décision de sens à prendre. La paire *Energy Prices* convient si la personne
ne la connaît pas. Préparer l'affichage des résultats hybrides avant de partager
l'écran pour que l'annotation de référence et le temps d'inférence restent hors
de la mesure de lecture. Chronométrer aussi le délai de génération séparément.

Lire cette consigne, puis démarrer le chrono de lecture à l'affichage des résultats.

> Vous souhaitez comparer les résultats de ces deux questions. En une minute,
> expliquez comment vous interpréteriez les codes, ce qui demanderait une
> décision méthodologique et quel passage justifie votre interprétation.

Relever les secondes écoulées, si la personne identifie le recodage (oui / partiel /
non), si elle formule une décision de sens ou un doute justifié, et si elle cite un
passage pertinent. Relever aussi une difficulté de navigation ou de compréhension.
Comparer ensuite avec les justifications de référence. Un seul essai indique où
clarifier l'interface. Pour estimer la fréquence des réussites, répéter avec
plusieurs personnes et des paires différentes.

| Paire | Lecture (s) | Génération (s) | Recodage | Décision de sens | Extrait cité | Difficulté |
|---|---:|---:|---|---|---|---|
| | | | | | | |

## Sources et reconstruction

Les fichiers locaux ont été téléchargés le 29 novembre 2026. Les quatre
empreintes PDF figurent dans `scripts/prepare_holdout.py`. Chaque question du
JSONL stocke l'identifiant exact et la page du PDF. L'extraction remet les
sauts de ligne en forme, réunit les mots coupés et conserve les choix de réponse
et leurs codes. Les notes de traduction, les sauts de routage et les notes de
programmation sont hors du périmètre de comparaison de texte et modalités.

- [Infra4NextGen, présentation du volet Green dans CRONOS-3](https://infra4nextgen.com/resources/topline-reports/green/introduction/)
- [Questionnaire vague 1](https://stessrelpubprodwe.blob.core.windows.net/data/cronos3/CRONOS3_w1_questionnaires.pdf)
- [Questionnaire vague 2](https://stessrelpubprodwe.blob.core.windows.net/data/cronos3/CRONOS3_w2_questionnaires.pdf)
- [Questionnaire vague 4](https://stessrelpubprodwe.blob.core.windows.net/data/cronos3/CRONOS3_w4_questionnaires.pdf)
- [Questionnaire vague 5](https://stessrelpubprodwe.blob.core.windows.net/data/cronos3/CRONOS3_w5_questionnaires.pdf)

Déposer ces quatre PDF dans `.cache/holdout-sources/` puis lancer
`python scripts/prepare_holdout.py` avec `pypdf`. Le corpus sans annotations se
reconstruit dans `data/holdout/pairs.jsonl`. Son SHA-256 au gel est
`2a79155f41d84cc203404eefabb9f16bbc0b197523d2ebe52802e0333c19fe5b`.
Les classeurs sont générés par `scripts/build_holdout_workbooks.mjs` à partir de
ce fichier et de `@oai/artifact-tool`.
