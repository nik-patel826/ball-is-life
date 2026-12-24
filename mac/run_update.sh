#!/bin/zsh
# The Clinik: one refresh on the spare Mac.
# Pulls the latest code, runs the scrapers, and pushes new data to GitHub,
# which then publishes the site (deploy.yml). launchd runs this at
# ~6:17am, 2:17pm and 5:47pm (see install.sh). Safe to run by hand too.

set -u
cd "${0:A:h}/.."                       # project folder (this script lives in mac/)
mkdir -p logs
exec >>"logs/update-$(date +%F).log" 2>&1
echo "=== $(date) ==="

export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
caffeinate -is -w $$ &                 # keep the Mac awake until this run finishes

git pull --rebase --autostash || { echo "git pull failed, stopping"; exit 1; }
source .venv/bin/activate

# If a source is down, the scraper exits with an error and leaves the last good data alone
python scraper/scrape_stats.py   || echo "!! stats refresh failed (keeping last good data)"
python scraper/watch_model.py   || echo "!! watch model refit failed (keeping last model)"
python scraper/build_schedule.py || echo "!! schedule refresh failed (keeping last good data)"

git add site/data site/img data
if git diff --cached --quiet; then
  echo "No changes."
else
  git commit -q -m "Update stats $(date '+%F %H:%M')" && git push -q && echo "Pushed."
fi
find logs -name 'update-*.log' -mtime +30 -delete   # keep a month of logs
echo "=== done $(date) ==="
