#!/usr/bin/env bash
# One-off: generate yonder from Hsenrab/app-starter v0.1.6 in a codespace on this repo.
# Run from the repo root:  bash go.sh
# It removes itself in the generated commit, then pushes to main.
set -e
cd "$(dirname "$0")"

unset GITHUB_TOKEN
gh auth login -h github.com -p https -w -s workflow
pip install --user copier

git config user.email >/dev/null || git config --global user.email "$(gh api user -q .id)+$(gh api user -q .login)@users.noreply.github.com"
git config user.name >/dev/null || git config --global user.name "$(gh api user -q .login)"

python -m copier copy --defaults --vcs-ref v0.1.6 \
  --data app_name=yonder \
  --data app_title=Yonder \
  --data "description=Plan, explore and record places and experiences" \
  --data "accent_colour=#2c7a4b" \
  --data heading_font=device \
  gh:Hsenrab/app-starter .

git rm -q go.sh
git add -A
git commit -m "A-YON-004 Generate yonder from app-starter v0.1.6"
git -c credential.helper= -c "credential.helper=!gh auth git-credential" push origin HEAD:main
echo "✅ Pushed to Hsenrab/yonder"
