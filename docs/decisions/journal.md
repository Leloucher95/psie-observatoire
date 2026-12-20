# Journal des décisions

Une ligne par choix, du plus ancien au plus récent.

- 2026-12-20 · Les offres ne sont pas dans un tableau HTML : psie.bj est une application Inertia.js, et elles sont dans le JSON de l'attribut `data-page` (`props.offers`) du HTML initial. Le parseur lit ce JSON, sans navigateur.
- 2026-12-20 · Noms des champs d'une offre inconnus (aucune offre publiée au 20/12/2026) : `normalise.py` essaie une liste de noms probables par champ ; si l'intitulé est introuvable, le run échoue en listant les clés reçues, le brut est gardé, on corrige puis on lance `reprocess`.
- 2026-12-20 · Fichier brut écrit seulement pour une réponse 200 qui n'est pas un challenge Cloudflare ; `reprocess` met donc `statut_http = 200` aux relevés reconstruits.
- 2026-12-20 · Deux runs dans la même minute UTC écrasent le même fichier brut (impossible en pratique avec `concurrency`).
- 2026-12-20 · Un échec de parsing n'ajoute pas de ligne dans `releve` (le nombre de lignes est inconnu) ; le relevé apparaît au prochain `reprocess`.
- 2026-12-20 · Une date de clôture illisible donne `date_cloture = NULL` et un avertissement, l'offre est gardée ; une date seule (JJ/MM/AAAA ou AAAA-MM-JJ…) est acceptée.
- 2026-12-20 · Clé de repli quand le code manque : `h-` + 12 premiers caractères du SHA-1 de « poste|lieu|date de clôture » en minuscules.
- 2026-12-20 · Pagination : forme Laravel `{data, next_page_url}` acceptée sur une seule page ; une page suivante fait échouer le run au lieu de perdre des offres en silence.
- 2026-12-20 · Fuseau du Bénin codé en dur (UTC+1, pas d'heure d'été) plutôt que `zoneinfo`, qui demande le paquet tzdata sous Windows.
- 2026-12-20 · `reprocess` reprend de l'ancienne base `notifiee_le`, `famille` et le cache `classification`, qui ne viennent pas du HTML, pour ne jamais renotifier ni reclasser ; il refuse de tourner si `data/raw/` est vide.
- 2026-12-20 · Une migration et son `PRAGMA user_version` sont dans la même transaction ; une migration déjà appliquée n'est jamais rejouée et la base n'est jamais supprimée.
- 2026-12-20 · Commits du cron signés avec l'adresse noreply GitHub du propriétaire (`github.actor`), pas avec le bot `github-actions`, pour respecter la règle d'attribution sans publier d'adresse e-mail.
- 2026-12-20 · `git pull --rebase` avant le push du cron, pour ne pas perdre un relevé si un commit est arrivé pendant le run.
- 2026-12-20 · Aucune dépendance d'exécution : `urllib`, `json`, `re`, `sqlite3` de la bibliothèque standard ; pytest et ruff en dépendances de développement seulement.
- 2026-12-20 · Challenge Cloudflare : aucun nouvel essai, aucun contournement, sortie en code 2 avec un message `::error::` ; repli prêt dans [repli-vps.md](repli-vps.md).
- 2026-12-20 · Fixture de test : la vraie page vide du 20/12/2026 ; les pages avec offres sont synthétiques jusqu'à la première vague, à remplacer alors par une vraie page.
- 2026-12-20 · Licence MIT.
- 2026-12-20 · `.gitattributes` : les pages brutes et les fixtures sont en `-text`, pour que git ne change pas leurs fins de ligne (archive octet pour octet).
