# Observatoire PSIE

Archive quotidienne des offres d'emploi publiées sur [psie.bj/postes-ouverts](https://psie.bj/postes-ouverts),
le Programme Spécial d'Insertion dans l'Emploi du Bénin.

Le site n'affiche que les offres ouvertes et les retire après la clôture. Ce projet les relève
deux fois par jour et les garde toutes, pour pouvoir mesurer ce qui revient le plus : métiers,
diplômes, villes, rythme de publication.

> Projet indépendant, non officiel. Pour candidater, passez toujours par [psie.bj](https://psie.bj).

## État

| Version | Contenu | État |
|---|---|---|
| v0.1 | Relevé, archive HTML brute, base SQLite, cron GitHub Actions, garde-fous sur les données personnelles | **fait**, en production depuis le 20/12/2026 |
| Historique | Import des anciennes vagues depuis la Wayback Machine (2021 à 2026) | **fait**, données partielles (voir plus bas) |
| v0.2 | Alertes Telegram des nouvelles offres | **fait**, en service depuis le 21/12/2026 |
| v0.3 | Classement des postes par famille de métiers, niveau de diplôme et département (règles fixes, sans LLM) | **fait** le 21/12/2026 |
| v0.4 | Site public : offres ouvertes avec leur fiche métier, tendances et répartitions | **en ligne** : [psie-observatoire-site.vercel.app](https://psie-observatoire-site.vercel.app/) |
| v0.5 | Bot Telegram : alertes par domaine en message privé, relevés déclenchés à l'heure | **code prêt**, déploiement sur le VPS à faire |

Le [site](https://psie-observatoire-site.vercel.app/) (`site/`) se lit sur téléphone : offres
ouvertes groupées par jour de clôture, recherche et filtres, fiche métier en extrait, puis
tendances mois par mois. L'archive complète reste dans ce dépôt (`data/`).

## Fonctionnement

Le bot lance le relevé dans GitHub Actions à 9 h 17 et 17 h 17 (heure du Bénin) ; un cron GitHub
prend le relais s'il ne l'a pas fait. Chaque passage :

1. télécharge la page de psie.bj (une seule requête, User-Agent qui nomme ce projet) ;
2. retire les coordonnées des entreprises, puis garde la page dans `data/raw/` ;
3. lit les offres et met à jour la base `data/psie.sqlite` ;
4. exporte les JSON du site dans `site/data/` ;
5. vérifie qu'aucune coordonnée n'est restée dans les données, puis commite et pousse.

L'historique git est l'archive : chaque commit est le relevé du moment, sans base à payer.
Si le site change sa page, `reprocess` reconstruit toute la base depuis les pages gardées.
Détails dans [docs/architecture.md](docs/architecture.md) ; les choix techniques sont notés dans
[docs/decisions/journal.md](docs/decisions/journal.md).

## En local

Il faut [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run python -m psie_observatoire run        # un relevé
uv run python -m psie_observatoire reprocess  # reconstruit la base depuis data/raw/
uv run python -m psie_observatoire backfill   # importe les anciennes vagues (Wayback Machine)
uv run python -m psie_observatoire controle   # vérifie qu'aucune coordonnée n'est dans les pages
uv run python -m psie_observatoire export     # écrit les JSON du site dans site/data/
uv run python -m psie_observatoire bot        # bot Telegram (variables dans docs/bot.md)
uv run pytest
node --test site/tests/*.test.mjs             # tests des fonctions pures de site/js
uv run ruff check . && uv run ruff format --check .
```

## Site

HTML, CSS et JavaScript sans framework ni dépendance, aucune requête externe. Couleurs, polices et
règles d'affichage : [docs/DESIGN.md](docs/DESIGN.md). Les polices Sofia Sans Extra Condensed et
Public Sans sont sous licence SIL OFL 1.1 (`site/fonts/`). Aperçu local :

```bash
uv run python -m psie_observatoire export
python -m http.server -d site 8000            # puis http://localhost:8000
```

Mise en ligne : un projet Vercel relié à ce dépôt, dossier racine `site`, sans commande de build
ni framework (`site/vercel.json` fixe les en-têtes). Chaque relevé commite de nouveaux JSON, donc
redéploie le site. Pour postuler, le site renvoie toujours vers
[psie.bj/postes-ouverts](https://psie.bj/postes-ouverts).

## Bot Telegram

[@psie_observatoire_bot](https://t.me/psie_observatoire_bot) : on coche ses domaines, on reçoit en
message privé les offres ouvertes qui y correspondent. Le bot ne garde que l'identifiant Telegram,
les domaines et la liste des offres déjà envoyées ; `/stop` efface tout. Variables, déploiement et
sauvegarde : [docs/bot.md](docs/bot.md).

## Données

> **Avant le 20/12/2026, les données sont partielles.** Elles viennent de copies de la page faites
> par la Wayback Machine (archive.org), espacées de plusieurs jours à plusieurs mois : des vagues
> entières peuvent manquer, et les dates de première et de dernière détection ne sont pas fiables
> pour cette période (utiliser la date de publication). Les relevés réguliers commencent le
> 20/12/2026.

- **Contenu** : pour chaque offre, le poste, le code métier et le secteur, le diplôme, le nombre de
  postes, le lieu, la date de publication et la date de clôture, ainsi que la fiche de son métier
  (résumé, activités, qualifications, capacités).
- **Données personnelles** : la page de psie.bj contient dans son code source la fiche complète des
  entreprises (e-mail, téléphone, adresse, numéros d'identification), alors qu'elle n'en affiche qu'une
  partie. Ces coordonnées sont retirées **avant** tout archivage ; seuls l'identifiant, le code, le nom,
  le sigle, la forme juridique, la nature, le secteur et l'état de l'entreprise sont gardés. Les e-mails
  et téléphones saisis dans d'autres champs sont masqués, et un contrôle automatique bloque tout commit
  qui en contiendrait. Le nom d'une entreprise individuelle peut être celui d'une personne : il est
  public sur psie.bj.
- **Politesse** : une requête par relevé, deux relevés par jour, aucun contournement de protection.
  Si Cloudflare bloque le site, le relevé s'arrête.

## Licence

MIT, voir [LICENSE](LICENSE).
