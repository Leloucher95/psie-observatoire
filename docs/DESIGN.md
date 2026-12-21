# Design du site : « L'éphéméride »

Règles du site public (`site/`). La feuille de style est `site/css/style.css`.

## Idée

Le site est un calendrier qu'on effeuille. Le jour de clôture est l'élément le plus gros de la
page et rapetisse quand l'échéance s'éloigne. L'en-tête bleu nuit a un bord perforé.

Le site ne doit pas passer pour psie.bj : ni logo, ni armoiries, ni photo, ni orange, et
« Site indépendant, non officiel » reste visible en haut de chaque page.

## Couleurs

Fond clair seulement ; le mode sombre du site précédent n'est pas repris.

| Nom | Valeur | Usage |
|---|---|---|
| nuit | `#0B1B45` | textes, en-tête, filets forts |
| bleu | `#1A4FF0` | liens, actions, niveau de diplôme, relevés directs |
| bleu foncé | `#0F3AC4` | survol des boutons |
| ciel | `#A9C1FF` | accents sur le bleu nuit, filtre actif |
| clair | `#D6E1FF` | textes secondaires sur le bleu nuit |
| brume | `#EAF0FF` | fond de fiche, survol, chargement |
| gris | `#4B5878` | textes secondaires |
| trait | `#C9D4EE` | filets décoratifs |
| bord | `#7685A8` | séparateurs utiles, « aucune vague » |
| alerte | `#B0123E` | clôture aujourd'hui ou demain, rien d'autre |
| alerte claire | `#FF9DB2` | la même alerte, sur le bleu nuit |

L'alerte est toujours doublée d'un texte (« Ferme aujourd'hui », « Ferme demain »).

### Contrastes (WCAG AA : 4,5 pour le texte, 3 pour les objets)

| Paire | Ratio | Paire | Ratio |
|---|---|---|---|
| nuit / blanc | 16,7 | gris / blanc | 7,1 |
| nuit / brume | 14,6 | gris / brume | 6,2 |
| nuit / ciel | 9,4 | alerte / blanc | 7,0 |
| bleu / blanc | 6,1 | alerte claire / nuit | 8,5 |
| bleu / brume | 5,4 | clair / nuit | 12,8 |
| bleu foncé / blanc | 8,7 | bord / blanc (objet) | 3,7 |

## Polices

Deux fichiers `woff2` dans `site/fonts/`, avec leur licence SIL Open Font License 1.1 :

| Police | Graisse | Poids du fichier | Usage |
|---|---|---|---|
| Sofia Sans Extra Condensed | 800 | 14 Ko | dates, titres |
| Public Sans | 400 à 800 (variable) | 23 Ko | tout le reste |

Sous-ensembles faits avec fontTools (`varLib.instancer`, puis `pyftsubset`) depuis les fichiers
de `google/fonts` : latin, tous les accents français (« Ÿ » compris), guillemets et tirets.

Les zéros ne sont pas barrés. Aucun texte sous 14 px ; niveau de diplôme en 16 px.

## Largeurs

Une seule feuille de style. Paliers en `em` : ils suivent la taille de texte du navigateur.

| À partir de | Changement |
|---|---|
| (base) | une colonne, jours repliables, bouton « Filtrer » |
| 480 px (30em) | filtres sur deux colonnes |
| 720 px (45em) | dates à gauche et fixes au défilement, offres à droite, tous les jours ouverts, filtres toujours visibles |
| 1040 px (65em) | offres en colonnes, recherche et filtres sur une ligne, fiche sur deux colonnes |

Sous 340 px, marges et chiffres réduits. Contenu limité à 1280 px.

## Règles

- **Titre** : l'urgence la plus proche d'abord. « 26 offres ouvertes, 6 ferment aujourd'hui »,
  sinon « demain », sinon le premier jour de clôture (« 6 ferment vendredi », « 4 ferment le
  4 janvier »). « Toutes ferment… » si une seule date, « elle ferme… » si une seule offre.
- **Heures** : si les clôtures d'un même jour diffèrent, chaque offre affiche la sienne.
- **Jours** (téléphone) : le premier est ouvert. Avec un filtre qui laisse 12 offres ou moins,
  tous le sont.
- **Grosse vague** : au-delà de 12 offres le même jour, 10 sont montrées, puis un bouton.
- **Nombre de postes** : affiché dès qu'une offre en compte plus d'un.
- **Aucun résultat** : proposer de retirer chaque filtre, avec le nombre d'offres obtenu.
- **Aucune offre** : prochain relevé en grand, dernière vague, 10 dernières offres closes.
- **Offres par mois** : bleu plein pour les relevés directs, hachures pour les archives
  partielles, simple trait pour un mois sans vague retrouvée. Même échelle pour toutes les années.
- **Zones tactiles** : 44 px au moins. **Focus clavier** : contour de 3 px, bleu sur blanc,
  blanc sur bleu nuit.
- Les coupures de ligne sont permises après « ) » et « / » dans les intitulés de poste.
