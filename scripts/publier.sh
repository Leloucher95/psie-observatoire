#!/usr/bin/env bash
# Commite le relevé (data/) et le pousse. Utilisé par scrape.yml et par le repli VPS.
# Argument facultatif : le message de commit (par défaut « data: relevé du … UTC »).
# Si le rebase bute sur data/psie.sqlite (binaire, modifié des deux côtés), on garde une version
# quelconque puis on la reconstruit depuis data/raw/, qui contient alors les deux relevés.
set -euo pipefail

git add data/
if git diff --cached --quiet; then
  echo "Rien à commiter."
  exit 0
fi
git commit -m "${1:-data: relevé du $(date -u +'%Y-%m-%d %H:%M') UTC}"

if ! git pull --rebase; then
  conflits=$(git diff --name-only --diff-filter=U)
  if [ "$conflits" != "data/psie.sqlite" ]; then
    git rebase --abort
    echo "::error::Conflit inattendu au rebase (${conflits}) : relevé non poussé."
    exit 1
  fi
  echo "Conflit sur data/psie.sqlite : reconstruction de la base depuis data/raw/."
  git checkout --ours data/psie.sqlite
  uv run --locked python -m psie_observatoire reprocess
  git add data/psie.sqlite
  GIT_EDITOR=true git rebase --continue
fi
git push
