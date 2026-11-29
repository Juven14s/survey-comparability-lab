# Protocole expérimental

## Question de recherche

Un modèle de langue de 1,5 milliard de paramètres exécuté localement détecte-t-il
des différences sémantiques que des règles simples ne peuvent pas détecter, et avec
quel coût en fausses alertes et abstentions ?

## Unité d’analyse

Une observation est une paire de questions appartenant au même libellé
Infra4NextGen mais à deux programmes d’enquête distincts. Chaque côté contient le
texte anglais, les modalités codées et un lien vers l’instrument source. Aucune
réponse individuelle n’est utilisée.

La sélection prend une paire par libellé Green disposant de deux programmes, puis
ajoute neuf variantes difficiles. Cette stratégie couvre les cas très proches, les
recodages nécessaires et les voisins lexicaux qui mesurent autre chose. Elle n’est
pas un échantillon probabiliste de toutes les questions européennes.

## Annotation et prévention de la fuite

La grille est écrite avant l’exécution du modèle. Les dimensions sont : concept,
population/portée, période, direction de l’échelle et nombre de modalités. Les
verdicts autorisés sont `identical`, `different` et `indeterminate`.

Le prompt reçoit uniquement :

- la liste des dimensions demandées ;
- le texte original A et B ;
- les modalités A et B.

Il ne reçoit jamais le libellé harmonisé, le verdict gold, la décision de recodage,
le programme, l’année ou la documentation d’harmonisation. Les tests vérifient ce
contrat.

## Split

Les libellés suivants sont réservés intégralement au test : Climate Change Cause,
Energy Prices, Ethical Product Purchase, Global Warming Perception, Most Important
Environmental Problem, Personal Responsibility for Climate Change, Science Will
Solve Environmental Problems et Water Pollution Worries. Les autres paires forment
le développement. Aucun réglage de prompt ne doit être motivé par une erreur
observée sur ce test.

## Métriques

Pour chaque dimension, `different` est la classe positive. Le rapport contient TP,
FP, FN, TN et abstentions. Précision et rappel sont fournis à côté des comptes bruts.
Les gold `indeterminate` ne sont pas interprétés comme de vrais négatifs
sémantiques ; ils servent surtout à quantifier si le modèle invente une certitude.

Avec 11 paires de test, les intervalles sont trop larges pour classer finement les
méthodes. Le résultat attendu est une étude de faisabilité et une taxonomie
d’erreurs, pas une preuve de supériorité générale.

## Reproductibilité LLM

- Modèle : Qwen2.5-1.5B-Instruct-GGUF
- Fichier : `qwen2.5-1.5b-instruct-q4_k_m.gguf`
- Quantification : Q4_K_M
- Température : 0
- Seed : 42
- Contexte serveur : 4096 tokens
- Sortie : JSON Schema contraint par llama.cpp

Compose utilise par défaut le digest immuable observé pendant le run. La variable
`LLAMA_CPP_IMAGE` permet d’essayer une autre version ; dans ce cas, consigner son
digest et `llama-server --version` dans le nouveau rapport.

Le run fourni a utilisé le snapshot modèle
`91cad51170dc346986eccefdc2dd33a9da36ead9`, llama.cpp
`b12602-418fe97b5` et l’image locale
`sha256:ae28f5c2046de51dfd00c9116a36fe44b5e8703ef730d0aea69082781eecb1f7`.

## Itération v2

L’itération technique ajoute : définitions explicites des dimensions, deux exemples
issus uniquement de libellés de développement, garde-fous sur les périodes et
populations, suppression des citations non exactes, cache SQLite versionné et batch
de un à quatre workers.

Les alertes `population=different` et `reference_period=different` sont rétrogradées
à `indeterminate` si un côté ne contient pas de référent explicite correspondant.
Une alerte sans extrait exact est également rétrogradée. Chaque intervention est
conservée dans `warnings` dans le rapport brut.

Le test `v0` ayant déjà été lu avant cette itération, les métriques `v2` sont une
analyse post-hoc et non un test final indépendant. Elles servent à choisir un profil
opérationnel et à préparer un futur holdout.

