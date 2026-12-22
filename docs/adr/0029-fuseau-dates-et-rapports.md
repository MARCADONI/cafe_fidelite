# ADR-0029 — Fuseau, dates inclusives et coût estimé

## Statut

Accepté

## Contexte

Les promotions dépendent de dates, de récurrence et d'indicateurs statistiques. Le système doit produire des résultats cohérents au Québec.

## Décision

Le fuseau de référence est `America/Toronto`.

Les périodes promotionnelles sont inclusives.

Les rapports du devoir 5 calculent le nombre net d'étampes bonus attribuées, hors achats annulés.

Pour estimer un équivalent en cafés gratuits, le rapport utilise les seuils historiques applicables. Cette valeur est présentée comme une estimation et ne prétend pas attribuer exactement une récompense particulière à une promotion.

## Conséquences

- Les achats doivent utiliser une date de transaction aware dans Django.
- Les opérations autour des frontières horaires doivent être testées.
- Les récompenses mélangées à des étampes normales ne doivent pas être réparties arbitrairement entre promotions.

## Décisions complémentaires

- Les étampes bonus nettes sont les étampes bonus attribuées par les achats non annulés, moins les inversions historiques réellement enregistrées.
- L'estimation en cafés gratuits est calculée comme la somme des étampes bonus nettes divisée par les seuils historiques respectifs.
