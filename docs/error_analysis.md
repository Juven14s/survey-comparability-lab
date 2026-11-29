# Analyse de cinq erreurs observées

Run final du 28 novembre 2026 sur les 11 paires de test gelées. Modèle :
Qwen2.5-1.5B-Instruct-GGUF Q4_K_M, snapshot Hugging Face
`91cad51170dc346986eccefdc2dd33a9da36ead9`, llama.cpp
`b12602-418fe97b5`, température 0, seed 42, contexte 4096.

## 1. Energy Prices — différence conceptuelle manquée

Gold : `different`. Qwen et l’hybride : `indeterminate`.

Le modèle répète que le concept n’est « pas clairement défini » au lieu de comparer
les actes de jugement visibles : s’inquiéter que l’énergie soit trop chère pour
beaucoup de gens et évaluer la gravité du niveau des prix. Il évite une fausse
certitude, mais manque précisément le cas central du projet. Les règles récupèrent
néanmoins l’inversion de l’échelle et le 4-contre-5.

## 2. Most Important Environmental Problem — différence de tâche manquée

Gold : `different`. Qwen et l’hybride : `indeterminate`.

Le premier instrument demande de sélectionner quatre enjeux ; le second impose un
seul problème le plus important. Le vocabulaire thématique commun domine le
raisonnement du petit modèle, qui ne transforme pas la différence de consigne en
différence de construit mesuré (sélection large versus priorité absolue).

## 3. Science Will Solve Environmental Problems — condition sémantique manquée

Gold : `different`. Qwen et l’hybride : `indeterminate`.

« Modern science can be relied on to solve » et « will solve … with little change to
our way of life » ne posent pas la même proposition : le second ajoute une condition
sur l’absence de changement de mode de vie. Qwen déclare pourtant que le concept
n’est pas fourni, alors que les deux propositions sont explicites.

## 4. Ethical Product Purchase — deux fausses alertes par inférence abusive

Gold population et période : `indeterminate`. Hybride : `different` pour les deux.

Le modèle infère une population à partir de « personal opinion » et propage
incorrectement la fenêtre « last 12 months » de la question A vers son explication
de B. La grille exige au contraire une abstention dès qu’un côté ne fournit pas
l’information. Le verdict conceptuel `different` est, lui, le seul vrai positif
sémantique de l’hybride.

## 5. Personal Responsibility — sur-différenciation et période inventée

Gold concept : `identical`; population/période : `indeterminate`. Qwen seul prédit
`different` sur les trois.

Le modèle oppose « responsibility to reduce climate change » à « responsibility to
act to limit climate change », une nuance insuffisante dans cette annotation pour
changer de construit. Plus grave, il traite « climate change » comme une période de
référence. Cet exemple motive une règle de validation sémantique future : une preuve
de période doit contenir une expression temporelle.

## Fidélité des preuves

Les 54 extraits produits par l’hybride et les 75 extraits de Qwen seul sont tous des
sous-chaînes exactes du texte ou des modalités du côté indiqué. Le problème observé
n’est donc pas une citation fabriquée, mais une interprétation insuffisante ou
abusive d’un passage réel.

## Après l’itération v2 — 29 novembre 2026

Les garde-fous suppriment les fausses alertes de population et de période observées
dans `v0`. Les citations paraphrasées sont retirées ; une différence dépourvue de
preuve exacte est rétrogradée à `indeterminate` et tracée dans `warnings`.

Avec Qwen 1,5B, le rappel conceptuel passe de 1/4 à 2/4 sans faux positif. Les deux
erreurs restantes sont révélatrices : *Energy Prices* est déclaré identique car le
modèle reformule les deux questions comme une mesure de gravité, et *Science Will
Solve Environmental Problems* est déclaré identique parce qu’il se concentre sur le
format accord/désaccord au lieu de la condition « with little change to our way of
life ».

Qwen 3B retrouve les quatre différences mais produit cinq fausses alertes : deux sur
*Climate Change Cause*, puis sur *Global Warming Perception*, *Personal
Responsibility for Climate Change* et *Water Pollution Worries*. Le modèle plus
grand est donc un profil de rappel, pas un remplacement automatique du profil 1,5B.

Ces résultats sont post-hoc : ils décrivent l’effet des corrections d’ingénierie sur
le test déjà observé et devront être confirmés sur un nouveau holdout.

