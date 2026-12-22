# Architecture

## Principe : git scraping

Deux fois par jour, GitHub Actions relève psie.bj, garde la page brute et met à jour une base
SQLite. Les deux sont commitées : le dépôt est l'archive, chaque commit est le relevé du moment,
et l'archive ne demande aucun serveur. Seul le bot Telegram (v0.5) tourne à part, sur un VPS.

```
psie.bj ──► scrape ──► expurger ──► parse ──► normalise ──┬─► data/raw/AAAA-MM-JJ-HHMM.html ──► db ──► data/psie.sqlite
  (HTML)    (réseau)   (e-mails,       (purs, sans réseau  │       (page lisible seulement)            (SQLite)
                        téléphones,     ni base)           └─► data/quarantaine/ (illisible, jamais commitée)
                        fiche entreprise)
```

Avant tout commit, `controle` revérifie `data/raw/` et `tests/fixtures/` (ni e-mail, ni
téléphone, ni champ d'entreprise hors de la liste blanche) ainsi que les JSON du site
(`site/data/`, lisibles, ni e-mail ni téléphone).

### Données personnelles

Le JSON de psie.bj contient, pour chaque offre, la fiche complète de l'entreprise : e-mail,
téléphone, adresse, numéros fiscal, RCCM et social. Pour une entreprise individuelle, ce sont les
coordonnées d'une personne. Le dépôt est public et l'historique git est permanent : `expurger`
ne garde de l'entreprise que son identifiant, son code, son nom, son sigle, sa forme juridique,
sa nature, son secteur et son état, **avant** l'écriture du fichier brut. Comme des entreprises
saisissent aussi leurs coordonnées dans d'autres champs, tout e-mail et tout numéro de téléphone
béninois trouvé dans les textes des offres est remplacé par `[e-mail retiré]` ou
`[téléphone retiré]`.

Le réseau et la base sont aux deux bouts ; `parse` et `normalise` ne font que transformer des
données, ce qui permet de les tester sur des fichiers et de retraiter tout l'historique.

## Modules (`src/psie_observatoire/`)

| Module | Rôle |
|---|---|
| `scrape.py` | Une requête GET, 3 tentatives (0 s, 30 s, 2 min), timeout 30 s, User-Agent qui nomme le projet. Un challenge Cloudflare arrête tout, sans contournement. |
| `parse.py` | Lit le JSON Inertia de l'attribut `data-page` (`props.offers`). Liste vide = résultat normal. `expurger` retire les coordonnées des entreprises. |
| `normalise.py` | `offer_code`, métier, secteur, diplôme, nombre de postes, lieu, dates de publication et de clôture en heure du Bénin ; appelle `classe.py`. |
| `classe.py` | Famille, niveau de diplôme et département par règles fixes (fonctions pures). |
| `db.py` | Connexion, migrations numérotées, enregistrement d'un relevé (offres et fiches métier) en une transaction. |
| `pipeline.py` | `executer` (relevé du jour, quarantaine des pages illisibles) et `reconstruire` (reprocess). |
| `controle.py` | Contrôle avant publication, sans jamais citer la valeur trouvée. |
| `wayback.py` | Import des anciennes vagues (backfill). |
| `notifie.py` | Alertes Telegram des nouvelles offres ouvertes (v0.2). |
| `export.py` | JSON du site public dans `site/data/` (v0.4). |
| `bot.py` | Bot Telegram d'abonnement par domaine et déclenchement des relevés (v0.5), service séparé. |
| `__main__.py` | `python -m psie_observatoire run`, `reprocess`, `backfill`, `controle`, `notifie`, `export` ou `bot`. |
| `scripts/publier.sh` | Commit et push de `data/` et `site/data/` (message en argument facultatif) ; reconstruit la base et réexporte les JSON en cas de conflit sur `data/psie.sqlite` ou `site/data/*.json`. |

## Base de données

- Schéma dans `src/psie_observatoire/migrations/NNN_nom.sql`, appliqué au démarrage : chaque
  fichier dont le numéro dépasse `PRAGMA user_version` est exécuté dans une transaction qui met
  aussi `user_version` à jour. La base n'est jamais supprimée ni recréée.
- Pour changer le schéma : ajouter un fichier `NNN_….sql`, ne jamais modifier une migration déjà
  publiée. Migrations : `001_init`, `002_champs_psie`, `003_metiers`, `004_postes_demandes`.
- `offre.nb_postes` est le nombre de postes approuvé, celui que psie.bj affiche dans sa liste
  publique ; `offre.nb_postes_demandes` est le nombre demandé par l'entreprise.
- `releve.fichier_brut` contient le chemin du HTML brut, `data/raw/AAAA-MM-JJ-HHMM.html` (UTC).
- Les dates `premiere_vue` et `derniere_vue` sont en heure du Bénin (UTC+1).

## Reprocess

`python -m psie_observatoire reprocess` reconstruit la base depuis tous les fichiers de
`data/raw/`, dans `data/psie.sqlite.tmp`. Il n'envoie jamais de notification. La vraie base n'est
remplacée que si tous les fichiers ont été relus sans erreur ; `notifiee_le` et le cache
`classification`, qui ne viennent pas du HTML, sont repris de l'ancienne base (et `notifiee_le`
de `data/notifiees.txt`). La famille, le niveau de diplôme et le département sont recalculés.

## Fiches métier

Chaque offre de psie.bj embarque la fiche de son métier (`work.*`). `normalise.fiche_metier` en
tire une ligne de la table `metier` (clé `work.id` ; code, nom, code du secteur, métier
générique, résumé, activités, qualifications, capacités, diplôme) et `offre.metier_id` y
renvoie. La table est remplie à chaque relevé et par `reprocess`, depuis les pages déjà
archivées, sans requête supplémentaire. La dernière fiche vue d'un métier remplace la
précédente.

- Les textes sont gardés entiers. `activites` et `capacites` sont des tableaux JSON : le texte
  d'origine est découpé sur « ; », ou ligne par ligne pour les quelques fiches sans « ; ».
- `controle` examine aussi ces textes : il parcourt toutes les chaînes de chaque offre, fiche
  métier comprise.
- La structure du site (liste des métiers, fiche de poste, bouton « Postuler ») est décrite
  dans [decisions/psie-structure.md](decisions/psie-structure.md).

## Classement

`classe.py` remplit trois colonnes à chaque relevé et à chaque `reprocess`, par règles fixes :
aucun LLM, aucun réseau, aucun coût. Ses fonctions sont pures et ne lèvent jamais d'exception ;
le relevé n'est jamais bloqué par le classement.

- **Famille** (`famille_de`) : table fixe préfixe du secteur officiel de psie.bj → famille
  (16 secteurs vus de 2021 à 2026). Secteur absent ou inconnu : « autre » et un avertissement.
- **Niveau de diplôme** (`niveau_diplome`) : « BAC+n » (5 et plus donnent BAC+5), puis
  « licence » (BAC+3), puis « master », « ingénieur » ou « DSCG » (BAC+5), puis le mot entier
  « bac » ou « baccalauréat » (BAC), sinon NULL. Une fourchette (« BAC+2/3 ») donne le niveau
  le plus bas : l'offre reste visible des candidats qui ont le niveau minimal.
- **Département** (`departement_de`) : commune = partie du lieu avant la virgule, sans
  « arrondissement » ni chiffre romain final ; table des 77 communes officielles et des
  arrondissements vus dans les offres, vérifiés sur la liste des arrondissements du Bénin.
  Un département n'est **jamais deviné** : en cas de doute, la colonne reste NULL et la
  localité est listée dans [decisions/journal.md](decisions/journal.md).

Les comparaisons passent par `cle()` : minuscules, sans accents, ponctuation remplacée par une
espace. Les alertes Telegram affichent le niveau de diplôme, ou à défaut le libellé coupé à
60 caractères.

## Notifie (alertes Telegram)

`python -m psie_observatoire notifie` publie sur un canal Telegram public les offres à notifier :
jamais notifiées (`notifiee_le` vide et code absent de `data/notifiees.txt`), vues le jour (heure
du Bénin) du dernier relevé, et dont la clôture est à venir. Les offres importées de la Wayback
Machine sont closes : elles ne sont jamais notifiées. Seul `scrape.yml` appelle cette commande,
jamais `reprocess` ni `backfill`.

- Message en texte brut : en-tête « 🆕 N nouvelle(s) offre(s) PSIE », offres groupées par
  secteur, une ligne par offre (poste, nombre de postes, lieu, diplôme, clôture, J-n ; un champ
  absent est omis), lien vers `postes-ouverts` (une offre n'a pas de page publique), pied
  « Projet indépendant, non officiel. ». Jamais le nom de l'entreprise, qui peut être celui
  d'une personne. Une grosse vague est coupée en messages de 4 000 caractères au plus, entre
  deux offres.
- **Au moins une fois** : une offre n'est marquée qu'après l'envoi réussi du message qui la
  contient. Si un envoi échoue en route, seules les offres des messages déjà partis sont
  marquées ; les autres repartent au relevé suivant. Un doublon rare (push refusé après un
  envoi, par exemple) vaut mieux qu'une offre manquée.
- `data/notifiees.txt` : une ligne « code<TAB>date ISO » par offre notifiée, en ajout seul et
  fusionné par `merge=union` (`.gitattributes`). Il survit à une reconstruction de la base :
  `reprocess` reprend `notifiee_le` de l'ancienne base puis de ce fichier.
- Secrets `TELEGRAM_BOT_TOKEN` et `TELEGRAM_CHAT_ID` en variables d'environnement. Absents :
  avertissement, rien n'est envoyé, code 0. Un échec (jeton invalide, Telegram injoignable)
  donne un avertissement `::warning::` qui ne cite jamais le jeton ni l'URL de l'API, et le
  code 0 : le relevé n'échoue jamais à cause de Telegram. 429 : attente de `retry_after`
  (60 s au plus) ; 429 et erreurs 5xx : 3 essais.
- `--dry-run` affiche les messages sans rien envoyer ni marquer ; `--test` envoie
  « ✅ Observatoire PSIE : canal relié ».

## Export et site public (v0.4)

```
data/psie.sqlite ──► export ──► site/data/{offres,metiers,stats,meta}.json ──► site/ (HTML, CSS, JS) ──► Vercel
                     (à chaque relevé, commités avec lui)                       (le navigateur recalcule « ouverte »)
```

`python -m psie_observatoire export` (`export.py`) écrit quatre JSON déterministes (clés triées,
UTF-8, saut de ligne final) :

- `offres.json` : les offres dont la clôture est après le moment de l'export, plus les 15
  dernières closes (affichées quand il n'y a plus d'offre ouverte). `postes` est le nombre
  approuvé ; ni `nb_postes_demandes`, ni lien par offre, ni rien de l'entreprise.
- `metiers.json` : la fiche des seuls métiers de ces offres, en extrait (résumé de 400 caractères
  au plus, compétences, cinq premières activités). Les textes complets restent en base.
- `stats.json` : totaux, offres par mois de publication (`fiable` à partir de décembre 2026,
  mois sans offre absents), répartitions par famille, niveau, département, commune et métier.
- `meta.json` : dernier relevé, dernière publication, début des relevés directs, offres et postes
  ouverts.

Le site (`site/`) est statique, sans framework ni dépendance : trois pages, un CSS, des modules ES
natifs, deux polices servies par le site, aucune requête externe. L'apparence suit
[DESIGN.md](DESIGN.md). Le navigateur refait le partage ouvertes/closes et le compte à
rebours avec l'heure réelle, en heure du Bénin (`js/format.js` et `js/selection.js`, testés par
`node --test`) : une offre disparaît à son heure de clôture, même page ouverte, et « demain »
devient « aujourd'hui » à minuit. Au retour sur l'onglet plus de 5 minutes après le chargement,
la page se recharge pour reprendre le dernier relevé. Une clôture sans heure vaut
jusqu'à 23 h 59 ; l'export écrit toujours l'heure. Si un JSON manque, la page
affiche un message de secours et un lien vers psie.bj. Le seul lien vers PSIE est
https://psie.bj/postes-ouverts (« Voir et postuler sur psie.bj », compte PSIE requis).

`site/vercel.json` : adresses sans `.html`, en-têtes de sécurité (CSP `default-src 'self'`, donc
aucun style ni script en ligne), cache de 5 min sur `/data/`. Vercel sert `site/` tel quel, sans
commande de build.

## Bot Telegram (v0.5)

```
GitHub (site/data/meta.json, offres.json) ──► bot (VPS) ──► messages privés Telegram
GitHub Actions (scrape.yml)               ◄── bot : workflow_dispatch à 08:17 et 16:17 UTC
```

`python -m psie_observatoire bot` (`bot.py`) est un seul processus et un seul fil. Chaque tour
relit les JSON publics (toutes les 5 min), tient le créneau de relevé, écoute Telegram
(`getUpdates`, 5 s), puis envoie les alertes dues. Le bot n'écrit rien dans le dépôt et n'ouvre
aucun port. Les messages viennent de `notifie.formater`, comme ceux du canal.

Les abonnés sont dans une base SQLite à part (volume `/donnees`), sans lien avec
`data/psie.sqlite` ni ses migrations. L'image (`bot/Dockerfile`) ne contient que le paquet Python.
Variables, déploiement, règles d'envoi et sauvegarde : [bot.md](bot.md).

## Anciennes vagues (backfill)

`python -m psie_observatoire backfill` (`wayback.py`) récupère les copies de la page faites par
la Wayback Machine, garde celles qui ont des offres, les expurge, les écrit dans `data/raw/` à
l'heure de la copie, puis lance `reprocess`. Une requête toutes les 6 s, `Retry-After` respecté,
arrêt après 3 refus, cache local `.cache/wayback/` : on peut le relancer sans rien retélécharger.

## Automatisation (`.github/workflows/`)

- `scrape.yml` : lancé par le bot à 08:17 et 16:17 UTC (`workflow_dispatch`, qui sert aussi au
  lancement manuel, avec l'entrée booléenne `telegram_test`). Secours : cron `47 8,16 * * *`, dont
  le job `garde` arrête tout si `meta.json` a moins de 3 h. Un seul run à la fois
  (`concurrency`), `contents: write`. Étapes : `run`, puis `export`, puis `controle`, puis `scripts/publier.sh`
  (les données sont poussées d'abord), puis `notifie` (`notifie --test` si `telegram_test`,
  `continue-on-error`), puis `scripts/publier.sh "data: notifications du …"`, sans effet si
  rien n'a été marqué. Le commit du relevé est fait même s'il est vide ; si `run` ou `controle`
  échoue, rien n'est commité et le run reste en échec. Si `export` échoue, un avertissement
  s'affiche, les anciens JSON du site sont gardés et le relevé est archivé quand même. Si le rebase bute sur
  `data/psie.sqlite` ou `site/data/*.json`, la base est reconstruite par `reprocess` et les JSON
  réexportés avant le push. Pendant ce rebase, un échec d'`export` garde les JSON distants ; un
  échec de `reprocess` ou de `controle` abandonne le rebase et fait échouer le run.
- `ci.yml` : formatage, lint (ruff), tests (pytest) et tests de `site/js/format.js`
  (`node --test`) à chaque push sur `main` et à chaque PR ; construit aussi l'image du bot et
  vérifie qu'elle démarre sans être root et s'arrête sur SIGTERM.

Si Cloudflare bloque GitHub Actions : voir [decisions/repli-vps.md](decisions/repli-vps.md).
Les autres choix sont notés dans [decisions/journal.md](decisions/journal.md).
