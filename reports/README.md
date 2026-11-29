# Résultats du test gelé

Date : 2026-11-28. Corpus : 11 paires, regroupées par libellé. Le gold est une
annotation pilote à un seul annotateur ; ces chiffres décrivent ce prototype et ne
constituent pas encore une estimation scientifique généralisable.

## Résumé

| Méthode | Concept TP / FP / FN | Direction TP / FP / FN | Modalités TP / FP / FN | Abstentions sémantiques | Latence médiane / paire |
|---|---:|---:|---:|---:|---:|
| Règles | 0 / 0 / 4 | 5 / 0 / 0 | 9 / 0 / 0 | 33 / 33 | < 1 ms |
| Qwen seul | 1 / 2 / 3 | 3 / 0 / 2 | 3 / 0 / 6 | 21 / 33 | 30,88 s |
| Hybride | 1 / 0 / 3 | 5 / 0 / 0 | 9 / 0 / 0 | 30 / 33 | 20,14 s |

Ces trois lignes constituent la baseline `v0` gelée.

Les références mécaniques du pilote ont été produites par les règles Python.
Les résultats 5/5 et 9/9 mesurent l'accord des règles avec leurs propres
références. Le [protocole du nouveau lot](../docs/holdout-protocol.md) prévoit
des références humaines pour chacune des cinq dimensions.

## Itération v2 — post-hoc

| Profil hybride | Concept TP / FP / FN | Population FP | Période FP | Direction TP / FP / FN | Modalités TP / FP / FN | Médiane froide | Temps mur |
|---|---:|---:|---:|---:|---:|---:|---:|
| Qwen 1,5B + few-shot + garde-fous | 2 / 0 / 2 | 0 | 0 | 5 / 0 / 0 | 9 / 0 / 0 | 16,14 s | 91,97 s |
| Qwen 3B + few-shot + garde-fous | 4 / 5 / 0 | 0 | 0 | 5 / 0 / 0 | 9 / 0 / 0 | 27,98 s | 173,23 s |
| Qwen 3B, réponses en cache | identique | 0 | 0 | identique | identique | 279 ms | 1,63 s |

Sur ce pilote, le 3B retrouve les quatre écarts de concept et signale cinq des
sept cas jugés équivalents. Le 1,5B produit moins de fausses alertes sur ce lot.
Le [test de 20 nouvelles paires](holdout-assiste.md) complète ces mesures.

Attention : cette itération a été conçue après inspection du test `v0`. Elle ne doit
pas être présentée comme une nouvelle évaluation indépendante. Un nouveau holdout et
une deuxième annotation humaine restent nécessaires.

Pour la population et la période, le test ne contient aucune différence gold
positive : Qwen seul produit respectivement 3 et 3 fausses alertes ; l’hybride en
produit 1 et 1. Le rappel n’est donc pas défini sur ces deux dimensions.

Le résultat principal est négatif mais informatif : Qwen 1,5B ne récupère qu’une des
quatre différences conceptuelles (rappel 25 %). L’hybride préserve les performances
parfaites des règles sur les dimensions mécaniques, réduit les fausses alertes
conceptuelles de deux à zéro et diminue la latence médiane d’environ 35 %, mais ne
résout pas le faible rappel sémantique.

## Fichiers

Ces fichiers sont générés localement par le banc d’évaluation. Ils contiennent
des extraits des questionnaires. Les tableaux agrégés figurent dans ce rapport.

- `rules-test.json` — métriques, 55 verdicts et latences de la baseline ;
- `qwen-test.json` — métriques, sorties brutes de Qwen et latences ;
- `hybrid-test.json` — sorties Qwen sémantiques plus règles mécaniques.
- `hybrid-v2-qwen1.5b-test.json` — profil précision, deux workers, cache froid ;
- `hybrid-v2-qwen3b-test.json` — profil rappel, deux workers, cache froid ;
- `hybrid-v2-qwen3b-cached-test.json` — même 3B, cache entièrement chaud.

Une abstention sur une vraie différence est comptée à la fois comme abstention et
comme faux négatif. Cette convention empêche une méthode très prudente d’obtenir un
rappel artificiellement élevé.

## Environnement

- Qwen2.5-1.5B-Instruct-GGUF, Q4_K_M ;
- snapshot `91cad51170dc346986eccefdc2dd33a9da36ead9` ;
- llama.cpp `b12602-418fe97b5` ;
- image locale `sha256:ae28f5c2046de51dfd00c9116a36fe44b5e8703ef730d0aea69082781eecb1f7` ;
- contexte 4096, température 0, seed client 42 ;
- exécution CPU via Docker Desktop 29.9.3.

