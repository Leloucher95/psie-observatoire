# Repli sur un VPS si Cloudflare bloque GitHub Actions

À utiliser seulement si le run `scrape` échoue avec « bloqué par Cloudflare » : les adresses IP
de GitHub Actions sont parfois filtrées, celles d'un VPS ordinaire beaucoup moins. On ne
contourne rien : même requête, même User-Agent, depuis une autre machine.

Ce script fait la même chose que `.github/workflows/scrape.yml` : un seul run à la fois,
relevé, commit du HTML brut même si le parsing échoue, push.

## Mise en place (une fois)

1. Installer git et uv sur le VPS, cloner le dépôt avec une clé de déploiement en écriture.
2. Régler l'identité du propriétaire dans le clone :
   `git config user.name "…"` et `git config user.email "<id>+<login>@users.noreply.github.com"`.
3. Copier le script ci-dessous dans `~/psie-releve.sh`, puis `chmod +x ~/psie-releve.sh`.
4. Désactiver le `schedule` de `scrape.yml` (garder `workflow_dispatch`) pour éviter deux relevés.
5. `crontab -e`, puis ajouter la ligne (heure UTC du serveur, 9 h et 17 h au Bénin) :

```cron
0 8,16 * * * flock -n /tmp/psie-releve.lock $HOME/psie-releve.sh >> $HOME/psie-releve.log 2>&1
```

## Script

```bash
#!/usr/bin/env bash
# Relevé psie.bj depuis un VPS : équivalent du workflow GitHub Actions « scrape ».
set -u
cd "$HOME/psie-observatoire" || exit 1

git pull --rebase --quiet || exit 1
uv run --locked python -m psie_observatoire run
statut=$?

git add data/
if ! git diff --cached --quiet; then
  git commit --quiet -m "data: relevé du $(date -u +'%Y-%m-%d %H:%M') UTC"
  git pull --rebase --quiet && git push --quiet
fi
exit "$statut"
```
