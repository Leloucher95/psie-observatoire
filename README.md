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
| v0.1 | Relevé, archive HTML brute, base SQLite, cron GitHub Actions | en cours |
| v0.2 | Alertes Telegram des nouvelles offres | à venir |
| v0.3 | Classement des postes par famille de métiers (règles + LLM) | à venir |
| v0.4 | Dashboard public | à venir |

## Fonctionnement

GitHub Actions lance le relevé à 9 h et 17 h (heure du Bénin). La page brute est gardée dans
`data/raw/`, les offres dans `data/psie.sqlite`, et le tout est commité : l'historique git est
l'archive. Détails dans [docs/architecture.md](docs/architecture.md).

## En local

Il faut [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run python -m psie_observatoire run        # un relevé
uv run python -m psie_observatoire reprocess  # reconstruit la base depuis data/raw/
uv run python -m psie_observatoire backfill   # importe les anciennes vagues (Wayback Machine)
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

## Données

> **Avant le 20/12/2026, les données sont partielles.** Elles viennent de copies de la page faites
> par la Wayback Machine (archive.org), espacées de plusieurs jours à plusieurs mois : des vagues
> entières peuvent manquer, et les dates de première et de dernière détection ne sont pas fiables
> pour cette période (utiliser la date de publication). Les relevés réguliers commencent le
> 20/12/2026.

- Données publiques d'un programme gouvernemental. Les coordonnées des entreprises que la page
  contient (e-mail, téléphone, adresse, numéros d'identification) sont retirées avant
  l'archivage : aucune donnée personnelle n'est gardée.
- Une requête par relevé, deux relevés par jour, User-Agent qui nomme ce projet.

## Licence

MIT, voir [LICENSE](LICENSE).
