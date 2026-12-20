# Journal des décisions

Une ligne par choix, du plus ancien au plus récent.

- 2026-12-20 · Les offres ne sont pas dans un tableau HTML : psie.bj est une application Inertia.js, et elles sont dans le JSON de l'attribut `data-page` (`props.offers`) du HTML initial. Le parseur lit ce JSON, sans navigateur.
- 2026-12-20 · ~~Noms des champs devinés~~ remplacé le jour même : vrais champs relevés sur la page archivée du 17/03/2026 (voir plus bas). Si l'intitulé est introuvable, le run échoue en listant les clés reçues, le brut est gardé, on corrige puis on lance `reprocess`.
- 2026-12-20 · Fichier brut écrit seulement pour une réponse 200 qui n'est pas un challenge Cloudflare ; `reprocess` met donc `statut_http = 200` aux relevés reconstruits.
- 2026-12-20 · Deux runs dans la même minute UTC écrasent le même fichier brut (impossible en pratique avec `concurrency`).
- 2026-12-20 · Un échec de parsing n'ajoute pas de ligne dans `releve` (le nombre de lignes est inconnu) ; le relevé apparaît au prochain `reprocess`.
- 2026-12-20 · Une date illisible donne `NULL` et un avertissement, l'offre est gardée.
- 2026-12-20 · Clé de repli quand le code manque : `h-` + 12 premiers caractères du SHA-1 de « poste|lieu|date de clôture » en minuscules.
- 2026-12-20 · Pagination : forme Laravel `{data, next_page_url}` acceptée sur une seule page ; une page suivante fait échouer le run au lieu de perdre des offres en silence.
- 2026-12-20 · Fuseau du Bénin codé en dur (UTC+1, pas d'heure d'été) plutôt que `zoneinfo`, qui demande le paquet tzdata sous Windows.
- 2026-12-20 · `reprocess` reprend de l'ancienne base `notifiee_le`, `famille` et le cache `classification`, qui ne viennent pas du HTML, pour ne jamais renotifier ni reclasser ; il refuse de tourner si `data/raw/` est vide.
- 2026-12-20 · Une migration et son `PRAGMA user_version` sont dans la même transaction ; une migration déjà appliquée n'est jamais rejouée et la base n'est jamais supprimée.
- 2026-12-20 · Commits du cron signés avec l'adresse noreply GitHub du propriétaire (`github.actor`), pas avec le bot `github-actions`, pour respecter la règle d'attribution sans publier d'adresse e-mail.
- 2026-12-20 · `git pull --rebase` avant le push du cron, pour ne pas perdre un relevé si un commit est arrivé pendant le run.
- 2026-12-20 · Aucune dépendance d'exécution : `urllib`, `json`, `re`, `sqlite3` de la bibliothèque standard ; pytest et ruff en dépendances de développement seulement.
- 2026-12-20 · Challenge Cloudflare : aucun nouvel essai, aucun contournement, sortie en code 2 avec un message `::error::` ; repli prêt dans [repli-vps.md](repli-vps.md).
- 2026-12-20 · Fixtures de test : la vraie page vide du 20/12/2026 et la vraie page du 17/03/2026 (86 offres, copie Wayback Machine `id_` = octets d'origine), expurgée comme le cron.
- 2026-12-20 · Licence MIT.
- 2026-12-20 · `.gitattributes` : les pages brutes et les fixtures sont en `-text`, pour que git ne change pas leurs fins de ligne.
- 2026-12-20 · Champs réels d'une offre : `offer_code` (clé), `id` (page `show-offer/{id}`), `title` toujours vide donc poste = `work.name`, diplôme = `level` sinon `work.degree`, `number_of_position`, `location.display_name`, `expired_at` (UTC), `published_at`, `work.code`, `work.sector.name`.
- 2026-12-20 · Données personnelles : chaque offre embarque l'objet `company` complet (e-mail, téléphone, adresse, numéros fiscal, RCCM et social). Avant d'écrire le brut, `expurger` ne garde que `id, code, name, sigle, legal_form, nature, sector_id, state` ; le brut n'est donc plus identique octet pour octet dans l'attribut `data-page`, tout le reste de la page l'est.
- 2026-12-20 · Migration `002_champs_psie.sql` : `id_psie`, `publiee_le`, `metier_code`, `secteur`.
- 2026-12-20 · Dates gardées avec l'heure, en heure du Bénin : `2026-03-20T16:30:00Z` devient `2026-03-20T17:30+01:00` ; `published_at` n'a pas de fuseau et est lu comme heure du Bénin (hypothèse non vérifiée).
- 2026-12-20 · Pour la v0.3 : psie.bj classe déjà chaque métier dans un de ses 13 secteurs (`work.sector`) ; à comparer à la liste fermée de la spécification avant d'ajouter un LLM. La page `liste-des-metiers` charge ses données après coup (props vides dans le HTML), non relevée pour l'instant.
- 2026-12-20 · Anciennes vagues : `backfill` importe les copies de la Wayback Machine (CDX `collapse=digest`, statut 200, mode `id_`). Politesse : une requête à la fois, 6 s entre deux, `Retry-After` respecté sur 429/503 (sinon 1, 2, 4 min), arrêt après 3 refus ; les copies sont mises en cache dans `.cache/wayback/` (ignoré par git, non expurgé) pour ne jamais retélécharger.
- 2026-12-20 · Seules les copies avec au moins une offre lisible sont écrites dans `data/raw/` (déjà expurgées), avec l'heure UTC de la copie ; une copie illisible (ancienne mise en page) est ignorée plutôt que de bloquer `reprocess`.
- 2026-12-20 · Les relevés antérieurs au 20/12/2026 viennent de la Wayback Machine, espacés de plusieurs jours ou mois : pour eux, `premiere_vue`/`derniere_vue` ne valent pas une date de publication ou de retrait (utiliser `publiee_le`), et le statut « retirée » ne doit pas leur être appliqué.
- 2026-12-20 · Une entreprise avait saisi son e-mail dans « sigle » (copies de 09/2025) : `expurger` remplace en plus toute adresse e-mail, dans tout le JSON des offres, par `[e-mail retiré]`. Contrôle fait sur les 50 vagues importées : 0 e-mail, 0 numéro de téléphone dans les textes.
- 2026-12-20 · Backfill du 20/12/2026 : 75 copies distinctes, 50 vagues avec offres importées (2021 à 2026), 11 copies sans `data-page` ignorées (autre page ou ancienne mise en page), le reste sans offre ; 1 439 offres distinctes. `data/raw/` pèse alors environ 21 Mo.
- 2026-12-20 · Caches de développement sur L: (variables utilisateur Windows) : `UV_CACHE_DIR=L:\.cache\uv`, `PIP_CACHE_DIR=L:\.cache\pip`, `UV_PYTHON_INSTALL_DIR=L:\.cache\uv-python`.
