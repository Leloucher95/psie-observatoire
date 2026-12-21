# Structure de psie.bj (reconnaissance du 21/12/2026)

Reconnaissance faite une seule fois, avec un navigateur sans tête (Playwright, hors dépôt et hors
CI), pour savoir d'où viennent les données que le site affiche. Règles suivies :
`https://psie.bj/robots.txt` lu d'abord (`User-agent: *` / `Disallow:` vide, tout est permis),
10 pages chargées et 2 requêtes JSON, 3 s entre deux, User-Agent du projet, aucune connexion,
aucun compte, aucune candidature. Aucune vérification Cloudflare n'a été rencontrée.

## a) `/liste-des-metiers`

- Page Inertia `Site/ListeMetier` : HTML de 56 309 octets, `data-page` sans données
  (`props` = `errors`, `loggedIn`, `flash`).
- **Le tableau** (48 codes dans 14 branches : GCTP, IAGRO, PIAI, ENER, HYAS, HORT, TLGC, BFIN,
  TICM, ACOM, C-G, ADRH, ESP, SE-AD) n'est ni dans `data-page` ni dans une requête : il est écrit
  en dur dans le JavaScript de la page. Colonnes : code, métier ou emploi générique, niveau
  d'accès.
- **La fenêtre « Liste des métiers »** d'un code vient d'une requête XHR :

  ```
  GET https://psie.bj/load-metier-by-code/{code}      (ex. …/GCTP%2001)
  → 200 application/json  {"statut": true, "data": [ {métier}, … ]}
  ```

  Pour `GCTP 01` : 62 350 octets, 19 métiers. Le navigateur envoie `X-Requested-With` et
  `X-XSRF-TOKEN`, mais **aucun en-tête n'est nécessaire** : un GET simple avec le User-Agent du
  projet reçoit la même réponse. Pas de pagination.
- Chaque métier a les mêmes champs que `work` dans les offres : `id`, `code`, `name`,
  `occupation`, `resume`, `qualifications`, `activities`, `capacities`, `degree`, `sector`
  (`id`, `code`, `name`).
- **La fenêtre « Fiche métier »** ne fait aucune requête : elle affiche un élément de cette
  même réponse. Une fiche n'a donc pas d'adresse propre.
- Nombre total de métiers du référentiel : non mesuré (il faudrait les 48 requêtes). Les offres
  archivées de 2021 à 2026 en contiennent déjà 248 distincts (`work.id`), sous 51 codes.
- Les codes ne sont pas homogènes entre le tableau et les offres : le tableau écrit `ENER 04`,
  les offres `ENER 4` ; les offres portent aussi `SEAD 01`, `TICM 01M`, `HYAS 03HSE`, `ES 03` et
  `ETPT 01`, absents du tableau.

## b) Fiche d'une offre et nombre de postes

- `https://psie.bj/show-offer/{id}` (route `front.offer.show`) répond **« 500 Server Error »**
  à un visiteur non connecté, pour les 5 offres essayées. Ce n'est pas une page publique.
- La fiche publique est une fenêtre de `/postes-ouverts` (icône œil) : elle s'ouvre **sans
  requête**, à partir de `props.offers` déjà présent dans `data-page`. Lignes affichées :
  secteur d'activité, métier / poste, effectif, lieux, résumé du poste, principales activités,
  compétences requises, aptitudes, diplôme.
- Pour D132846/IAGRO-01, D131070/IAGRO-01, D124768/IAGRO-02, D134468/ACOM-01 et D134584/C-G-03
  (`number_of_position` = 2, `number_of_position_approved` = 1), le site affiche deux nombres
  différents :

  | Endroit | Valeur | Champ |
  |---|---|---|
  | Tableau, colonne « Nombre de postes » | 1 | `number_of_position_approved` |
  | Fiche de poste, ligne « Effectif » | 2 | `number_of_position` |

## c) Bouton « Postuler »

- C'est un bouton sans lien (`<button>`), dans le tableau et dans la fiche.
- Visiteur non connecté : le clic ne fait aucune requête et ouvre une fenêtre
  « Authentification » sur la même page.
- La table des routes du site donne la cible pour un candidat connecté :
  `GET https://psie.bj/postes-ouverts/{id}/postuler` (route `site.postuler`), le dépôt se faisant
  par `POST /postes-ouverts/postuler`. Non visité : il faut un compte.

## Ce que le projet en tire

- Les fiches métier sont remplies depuis `work.*` des pages déjà archivées (table `metier`),
  sans nouvelle requête.
- `nb_postes` est le nombre approuvé (`number_of_position_approved`, le chiffre de la liste
  publique) ; le nombre demandé (l'« Effectif » de la fiche) est gardé dans
  `nb_postes_demandes`.
- Les alertes Telegram ne pointent plus vers `show-offer/{id}`, qui ne s'ouvre pas.
- Pas de commande `referentiel` pour l'instant : il faudrait 48 requêtes et une liste de codes
  recopiée du JavaScript, pas une ou deux requêtes simples.
