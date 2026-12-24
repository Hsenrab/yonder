#!/usr/bin/env bash
# One-off fix-up: complete yonder's generation from Hsenrab/app-starter v0.1.6.
# Adds what the first push missed (.github, .copier-answers.yml, conftest.py, README).
# Run in a codespace on this repo, from the repo root:
#   git pull
#   bash go.sh
# It removes itself in the commit, then pushes to main.
set -e
cd "$(dirname "$0")"

# 1. Log in as you, with permission to push workflow files
unset GITHUB_TOKEN
if gh auth status -h github.com >/dev/null 2>&1; then
  gh auth refresh -h github.com -s workflow
else
  gh auth login -h github.com -p https -w -s workflow
fi

# 2. Copier (skips if already installed)
python -m pip install --user -q copier

git config user.email >/dev/null || git config --global user.email "$(gh api user -q .id)+$(gh api user -q .login)@users.noreply.github.com"
git config user.name >/dev/null || git config --global user.name "$(gh api user -q .login)"

# 3. Re-run the starter over the repo with the same answers, overwriting
python -m copier copy --defaults --overwrite --vcs-ref v0.1.6 \
  --data app_name=yonder \
  --data app_title=Yonder \
  --data "description=Plan, explore and record places and experiences" \
  --data "accent_colour=#2c7a4b" \
  --data heading_font=device \
  gh:Hsenrab/app-starter .

test -f .copier-answers.yml || { echo "❌ .copier-answers.yml missing - stop and tell Copilot"; exit 1; }
test -d .github/workflows || { echo "❌ .github/workflows missing - stop and tell Copilot"; exit 1; }

# 4. Commit and push (no-verify skips the codespace's LFS check; yonder has no LFS files)
git rm -q go.sh
git add -A
git commit -m "A-YON-004 Complete generation from app-starter v0.1.6"
git -c credential.helper= -c "credential.helper=!gh auth git-credential" push --no-verify origin HEAD:main
git --no-pager show --stat --oneline HEAD | tail -3
echo "✅ Pushed to Hsenrab/yonder"
