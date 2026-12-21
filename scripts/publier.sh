#!/usr/bin/env bash
# Commite le relevé (data/ et les JSON du site) et le pousse. Utilisé par scrape.yml et le repli VPS.
# Argument facultatif : le message de commit (par défaut « data: relevé du … UTC »).
# Si le rebase bute sur data/psie.sqlite (binaire) ou sur site/data/*.json (modifiés des deux
# côtés), on garde la version distante puis on reconstruit la base depuis data/raw/, qui contient
# alors les deux relevés, et on réexporte les JSON depuis cette base.
set -euo pipefail
psie=${PSIE_COMMANDE:-uv run --locked python -m psie_observatoire} # remplacé par les tests

git add data/ site/data/
if git diff --cached --quiet; then
  echo "Rien à commiter."
  exit 0
fi
git commit -m "${1:-data: relevé du $(date -u +'%Y-%m-%d %H:%M') UTC}"

if ! git pull --rebase; then
  conflits=$(git diff --name-only --diff-filter=U)
  if [ -z "$conflits" ] || grep -qvE '^(data/psie\.sqlite|site/data/[^/]+\.json)$' <<<"$conflits"; then
    git rebase --abort
    echo "::error::Conflit inattendu au rebase (${conflits}) : relevé non poussé."
    exit 1
  fi
  echo "Conflit sur la base ou les JSON du site : reconstruction depuis data/raw/ et nouvel export."
  # Pendant un rebase, « ours » est la version distante.
  git checkout --ours -- $conflits
  $psie reprocess
  $psie export
  $psie controle
  git add data/psie.sqlite site/data
  GIT_EDITOR=true git rebase --continue
fi
git push
