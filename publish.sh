#!/bin/bash
# Publishes the site. Run it the first time to set everything up, and again after any change.
set -euo pipefail
cd "$(dirname "$0")"
REPO=husharts
DOMAIN=$(sed -n 's/.*"domain": *"\([^"]*\)".*/\1/p' site.json)
REWIND_PATH="appr/priyanka/2026-rewind"

command -v gh >/dev/null || { echo "GitHub's command line tool is missing. Run: brew install gh"; exit 1; }
gh auth status >/dev/null 2>&1 || gh auth login --hostname github.com --git-protocol https --web --scopes workflow
ME=$(gh api user --jq .login)
gh auth setup-git

[ -d .git ] || git init -q -b main
git config user.name >/dev/null || git config user.name "$ME"
git config user.email >/dev/null || git config user.email "$ME@users.noreply.github.com"
git add -A

URL="https://github.com/$ME/$REPO.git"
if ! git remote get-url origin >/dev/null 2>&1; then
  git remote add origin "$URL"
  if gh repo view "$ME/$REPO" >/dev/null 2>&1; then
    # a fresh copy of the folder, but the site is already on GitHub: carry on from there
    echo "Updating github.com/$ME/$REPO"
    git fetch -q origin main && git reset -q --soft origin/main
    for dir in paintings rewind; do
      if git ls-tree -r --name-only origin/main -- "$dir" | grep -q .; then
        git ls-tree -r --name-only -z origin/main -- "$dir" | while IFS= read -r -d '' f; do
          [ -e "$f" ] || { mkdir -p "$(dirname "$f")"; git show "origin/main:$f" > "$f"; }    # keep paintings & rewind media added on github.com
        done
      fi
    done
    git add -A
    git diff --cached --quiet || git commit -qm "Update site"
  else
    echo "Setting up github.com/$ME/$REPO"
    git diff --cached --quiet || git commit -qm "First version [skip ci]"
    gh repo create "$REPO" --public
  fi
else
  git diff --cached --quiet || git commit -qm "Update site"
  # bring in anything added on github.com
  if git ls-remote --exit-code origin main >/dev/null 2>&1; then git pull -q --rebase origin main; fi
fi
git push -q -u origin main || {
  echo "GitHub refused the push. If it mentions 'workflow scope', run: gh auth refresh -s workflow"; exit 1; }

# Hosting and domain. Both are safe to repeat.
gh api "repos/$ME/$REPO/pages" >/dev/null 2>&1 || gh api -X POST "repos/$ME/$REPO/pages" -f build_type=workflow >/dev/null
gh api -X PUT "repos/$ME/$REPO/pages" -f cname="$DOMAIN" -f build_type=workflow >/dev/null
gh api -X PUT "repos/$ME/$REPO/pages" -F https_enforced=true >/dev/null 2>&1 || true   # works once the certificate exists

echo "Building"
for i in 1 2 3 4 5 6; do
  gh workflow run publish.yml --repo "$ME/$REPO" --ref main >/dev/null 2>&1 && break
  [ "$i" = 6 ] && { echo "Could not start the build. Open https://github.com/$ME/$REPO/actions"; exit 1; }
  sleep 5
done
sleep 6
RUN=$(gh run list --repo "$ME/$REPO" --workflow publish.yml --event workflow_dispatch --limit 1 --json databaseId --jq '.[0].databaseId')
gh run watch "$RUN" --repo "$ME/$REPO" --exit-status >/dev/null || { echo "The build failed: https://github.com/$ME/$REPO/actions/runs/$RUN"; exit 1; }

if dig +short "$DOMAIN" A 2>/dev/null | grep -q '^185\.199\.1'; then
  echo "Live at https://$DOMAIN"
  [ -d rewind ] && echo "Rewind page: https://$DOMAIN/$REWIND_PATH/"
else
  cat <<EOF

Published. One thing left, once only: point $DOMAIN at GitHub.
Namecheap > Domain List > Manage > Advanced DNS > Host Records.
Delete the parking records that are there, then add:

  A Record      @     185.199.108.153
  A Record      @     185.199.109.153
  A Record      @     185.199.110.153
  A Record      @     185.199.111.153
  CNAME Record  www   $ME.github.io

It usually works within the hour. Then run ./publish.sh again to switch on https.
Once live, the rewind page will be at: https://$DOMAIN/$REWIND_PATH/
EOF
fi
if grep -q '"impressum_address": *""' site.json; then
  echo; echo "Before you sell: fill in impressum_address in site.json. German law asks for it."
fi
