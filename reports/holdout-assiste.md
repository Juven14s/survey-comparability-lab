# Évaluation sur 20 nouvelles paires CRONOS-3

La référence du 29 novembre 2026 rassemble 84 verdicts communs à Claude et GPT
et 16 arbitrages validés par l'utilisateur. Les arbitrages retiennent 14
verdicts de GPT et deux de Claude. La référence est issue de deux lectures par
IA suivies d'une validation humaine des désaccords. Les autres verdicts
proviennent de l'accord des modèles.

[Protocole, sources et grille de décision](../docs/holdout-protocol.md)

## Répartition de la référence

| Dimension | Identique | Différent | Indéterminé |
|---|---:|---:|---:|
| Concept | 0 | 20 | 0 |
| Population | 9 | 3 | 8 |
| Période de référence | 0 | 0 | 20 |
| Sens du codage | 4 | 0 | 16 |
| Nombre de modalités | 13 | 7 | 0 |

Sur le concept, le lot permet d'estimer le rappel par rapport à cette
référence. L'estimation des fausses alertes conceptuelles exige des paires
dont le concept a été jugé identique. Sur le codage, une alerte face à une
référence indéterminée est comptabilisée séparément comme non vérifiable.
Le lot couvre un seul programme d'enquête. Sept paires comparent les mêmes
types de jugements sur des politiques différentes.

Une méthode qui attribuerait systématiquement le verdict `different` au concept
obtiendrait 20/20 sur ce lot. Le nombre de différences détectées décrit donc
la sensibilité sur les cas sélectionnés. Pour mesurer la capacité à distinguer
les concepts, il faut aussi des cas jugés équivalents par la référence.

SHA-256 de la référence au moment du calcul :
`53196699d91ed982f8e92c2b87baba9857816a45667342e4c166e0b050e0ad87`.

## Résultats

| Méthode | Différences de concept repérées | Écarts du nombre de modalités repérés | Latence médiane par paire | Temps total |
|---|---:|---:|---:|---:|
| Règles | 0/20 | 7/7 | < 1 ms | < 1 s |
| Hybride 1,5B | 7/20 | 7/7 | 12,19 s | 135,82 s |
| Hybride 3B | 19/20 | 7/7 | 24,01 s | 262,05 s |

Le 1,5B a cité les deux côtés pour ses sept alertes conceptuelles. Le 3B a
cité les deux côtés pour 15 de ses 19 alertes. Les quatre autres alertes ont
un extrait exact d'un seul côté. Pour CR-19, le système a rétrogradé l'alerte
du 3B à `indeterminate`, faute d'extrait exact. Cette paire compare le soutien
aux aides au chauffage bas carbone et la confiance dans l'équité de ces aides.

Les deux profils hybrides manquent les trois écarts de population. Sur la
période, la référence est indéterminée sur les 20 paires. Le 1,5B conclut à
l'identité sur 19 de ces lignes, et le 3B sur 14. Ces verdicts restent non
vérifiables. Les règles d'échelle utilisées dans les trois méthodes signalent
huit inversions sur des lignes dont la référence est indéterminée. Elles
reconnaissent les quatre échelles de même sens. Les trois méthodes reconnaissent
aussi les 13 paires dont le nombre de modalités est identique.

## Configuration de l'expérience

Les deux profils hybrides utilisent le prompt `semantic-v2`, ses deux
exemples de développement, les garde-fous et deux workers sur CPU. Chaque run
démarre avec un cache SQLite vide. Les règles produisent le sens du codage et
le nombre de modalités dans les deux profils, et la baseline règles s'abstient
sur les trois dimensions sémantiques.

- Qwen2.5 1,5B Q4_K_M, révision `91cad51170dc346986eccefdc2dd33a9da36ead9`.
- Qwen2.5 3B Q4_K_M, révision `7dabda4d13d513e3e842b20f0d435c732f172cbe`.
- llama.cpp `b12602-418fe97b5`, contexte 4096 tokens, température 0, seed 42.

Les prédictions, les avertissements et les mesures par dimension sont
conservés dans les fichiers locaux `data/holdout/*-assistee.json` et
`data/holdout/*-assistee-scores.json`. Les décisions et le désaccord initial
sont dans `data/holdout/arbitrage-valide.json`.
