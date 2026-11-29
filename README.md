# SurveyLens — Survey Comparability Lab

Un prototype reproductible pour repérer les pièges de comparaison entre deux
questions d’enquêtes européennes sur le climat et l’énergie. L’outil affiche les
instruments originaux côte à côte, produit un verdict sur cinq dimensions et cite le
texte qui justifie chaque alerte. La décision finale reste humaine.

![Statut](https://img.shields.io/badge/corpus-50%20paires-17664b)
![Python](https://img.shields.io/badge/python-3.11%2B-315d76)
![Modèle](https://img.shields.io/badge/Qwen2.5--3B-Q4__K__M-a85f0a)

## Ce que le dépôt teste

Trois méthodes travaillent sur les mêmes paires :

| Méthode | Concept, population, période | Sens et nombre de modalités |
|---|---|---|
| Règles Python | abstention volontaire | parsing déterministe des codes et extrémités |
| Qwen local | jugement avec extraits | jugement avec extraits |
| Hybride | Qwen | règles Python |

Le corpus pilote contient 50 paires issues exclusivement du volet **Make it
Green!** de la base publique Infra4NextGen : 39 paires de développement et 11 de
test. Les groupes répétés d’un même libellé restent dans le même split. Les notes
d’harmonisation sont utilisées pour la vérification humaine seulement et ne sont
jamais concaténées aux prompts.

> La grille est une annotation pilote par une seule personne. Les métriques ne
> doivent pas être présentées comme résultat scientifique avant double annotation
> indépendante du test et adjudication des désaccords.

## Résultat du run local

Sur les 11 paires de test gelées, les règles détectent 5/5 inversions et 9/9 écarts
de nombre de modalités, sans fausse alerte. Elles manquent volontairement les quatre
différences conceptuelles. Qwen seul n’en détecte qu’une (rappel 25 %, précision
33 %) et génère deux fausses alertes conceptuelles. L’hybride garde 100 % de rappel
et de précision sur les dimensions mécaniques, supprime ces fausses alertes
conceptuelles, mais reste à 1/4 sur le sens.

La latence médiane observée est de 30,88 s par paire pour Qwen seul contre 20,14 s
pour l’hybride sur CPU. Le [rapport du pilote](reports/README.md) donne les
résultats agrégés. L’[analyse de cinq erreurs](docs/error_analysis.md) documente
les limites observées.

Les références du pilote pour la direction et le nombre de modalités proviennent
des règles elles-mêmes. Les scores de ces règles sur ces deux dimensions mesurent
donc leur cohérence avec ces références. La nouvelle évaluation prévoit une
annotation humaine pour les cinq dimensions.

### Itération technique v2

Le prompt défini par dimension, deux exemples issus du développement, les
garde-fous et le batch parallèle améliorent le compromis :

| Profil hybride | Concept TP / FP / FN | Direction | Modalités | Médiane à froid | Mur, 11 paires / 2 workers |
|---|---:|---:|---:|---:|---:|
| **Précision** · Qwen 1,5B | 2 / 0 / 2 | 5/5 | 9/9 | 16,14 s | 91,97 s |
| **Rappel** · Qwen 3B | 4 / 5 / 0 | 5/5 | 9/9 | 27,98 s | 173,23 s |

Le **3B hybride est le profil par défaut**. Sur un [lot ultérieur de 20 paires](reports/holdout-assiste.md),
il a repéré 19 différences conceptuelles, contre 7 pour le 1,5B. Ce lot contient
uniquement des paires jugées différentes sur le concept. Sur le pilote, le 3B a
produit cinq fausses alertes conceptuelles. Le 1,5B reste disponible comme option
plus rapide. Les résultats v2 du tableau réutilisent le test du pilote.

## Démarrage rapide sans modèle

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\uvicorn.exe survey_guard.api:app --reload
```

Ouvrir <http://localhost:8000>. Une paire fictive illustre le fonctionnement dès le
clonage. Sans serveur LLM, l’interface affiche l’annotation de référence et la
méthode « Règles Python » reste disponible.

## Démo complète avec Docker

Docker Desktop doit être lancé. La première exécution télécharge le GGUF 3B
d’environ 2,1 Go dans un volume Docker. L’application utilise la paire fictive
jusqu’à ce que le corpus reconstruit soit disponible dans `data/processed/`.

```powershell
.\scripts\docker.ps1 up
```

Ou directement :

```powershell
docker compose up --build
```

L’application est disponible sur <http://localhost:8000>. La méthode hybride est
présélectionnée. Le service `llm` charge `Qwen/Qwen2.5-3B-Instruct-GGUF:Q4_K_M`
via `llama.cpp`. Le client utilise une température de 0, une seed de 42 et une
sortie JSON contrainte au schéma.

Pour utiliser le profil rapide 1,5B, définir `QWEN_HF_MODEL` avant de démarrer
Compose. Cette variable sélectionne le modèle côté serveur et côté application.

```powershell
$env:QWEN_HF_MODEL = 'Qwen/Qwen2.5-1.5B-Instruct-GGUF:Q4_K_M'
.\scripts\docker.ps1 up
```

Pour utiliser un serveur `llama.cpp` déjà lancé :

```powershell
$env:LLM_BASE_URL = 'http://localhost:8080/v1'
# Définir LLM_MODEL si le serveur charge un modèle différent du 3B par défaut.
.\.venv\Scripts\uvicorn.exe survey_guard.api:app --reload
```

## Reproduire le corpus

Le script peut télécharger le classeur dans `data/raw/` et vérifie l’empreinte
SHA-256 de l’édition utilisée. Le classeur, le corpus généré et les sorties
détaillées restent en local. Le dépôt contient les résultats agrégés.

```powershell
.\.venv\Scripts\python.exe scripts\rebuild_corpus.py --download
.\.venv\Scripts\survey-guard.exe validate
```

Si le téléchargement automatique échoue, récupérer le classeur depuis la page
[Make it Green!](https://infra4nextgen.com/harmonisationgateway/db_green.html),
l’enregistrer comme `data/raw/infra4nextgen-variable-database.xlsx` et relancer
`scripts/rebuild_corpus.py` avec Python. L’application utilise alors les 50 paires
après redémarrage et `pytest` inclut les tests du corpus pilote.

Le script :

1. filtre `Pillar == Green` dans le classeur ;
2. extrait les URL DOI des formules de l’onglet `Download Links` ;
3. forme les paires inter-programmes à l’intérieur de chaque libellé ;
4. conserve une paire par libellé et neuf cas supplémentaires difficiles ;
5. applique la grille versionnée et écrit `data/processed/pairs.jsonl`.

Les identifiants sont des SHA-1 courts dérivés du contenu, pas des numéros de ligne.

## Évaluer

Un [protocole d'évaluation](docs/holdout-protocol.md) couvre 20 nouvelles paires
CRONOS-3. Les [résultats sur cette référence assistée](reports/holdout-assiste.md)
s'appuient sur deux lectures par IA et une validation humaine des 16 désaccords.

Baseline règles, uniquement sur le test :

```powershell
.\.venv\Scripts\survey-guard.exe evaluate --method rules --split test
```

Modèle et hybride (serveur local requis) :

```powershell
.\.venv\Scripts\survey-guard.exe evaluate --method llm --split test --output reports/qwen-test.json
.\.venv\Scripts\survey-guard.exe evaluate --method hybrid --split test --output reports/hybrid-test.json
```

Benchmark reproductible avec cache et deux workers :

```powershell
.\scripts\benchmark_models.ps1 -Model 1.5b -Workers 2 -Cold
.\scripts\benchmark_models.ps1 -Model 3b -Workers 2 -Cold
```

Les réponses sont mises en cache dans `.cache/` à partir du modèle, du prompt, des
dimensions et des deux instruments. Toute modification de ces éléments invalide
automatiquement la clé.

Le rapport donne, par dimension, les vrais positifs, faux positifs, différences
manquées, vrais négatifs, abstentions, précision et rappel, puis conserve chaque
prédiction et sa latence. Les comptes bruts sont toujours présents. Ici, « positif »
signifie `different` ; une abstention sur une vraie différence compte à la fois comme
abstention et comme différence manquée, afin de ne pas gonfler artificiellement le
rappel.

## Structure

```text
data/annotations/   grille et protocole d’annotation
data/processed/     50 paires JSONL, questions, modalités, sources et gold
data/raw/           classeur public et empreinte
docs/               méthode, démo, limites et analyse d’erreurs
scripts/            reconstruction et wrapper Docker Windows
src/survey_guard/   règles, client llama.cpp, hybride, API et interface
tests/              contrats, non-fuite, règles, API et métriques
```

L’interface permet aussi d’exporter chaque comparaison en JSON/CSV et d’enregistrer
la décision du chercheur (`confirm`, `reject`, `unsure`) dans un journal JSONL
horodaté et haché. Sous Compose, cache et revues sont conservés dans des volumes.

## Sources et versions

- [Infra4NextGen Variable Database — Make it Green!](https://infra4nextgen.com/harmonisationgateway/db_green.html)
- [Documentation des variables harmonisées](https://infra4nextgen.com/harmonisationgateway/documentation_green.html)
- [Qwen2.5-3B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF), Q4_K_M, [licence de recherche Qwen](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/blob/main/LICENSE)
- [Qwen2.5-1.5B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF), Q4_K_M, licence Apache-2.0
- [llama.cpp HTTP server](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md)

La licence MIT couvre le code du projet. Les questionnaires et modèles relèvent
des conditions de leurs éditeurs. Le projet analyse les textes et les modalités
des questionnaires publics.

