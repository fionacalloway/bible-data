#!/bin/bash
# Polite background crawl + periodic rebuild/deploy to Cloudflare Pages.
set -u
cd /root/bible
LOG=/root/bible/deploy_daemon.log
TOTAL=$(python3 -c "import json;print(len(json.load(open('data/versions_all.json'))))")

while :; do
  DONE=$(ls .done 2>/dev/null | wc -l)
  echo "$(date -Is) progress $DONE/$TOTAL" >> "$LOG"
  if [ "$DONE" -ge "$TOTAL" ]; then
    break
  fi
  RPS=6 CHUNK=16 WORKERS=6 DELAY=0.05 python3 -u scrape_versions.py --limit 12 >> scrape_all_run.log 2>&1

  rm -rf dist
  python3 -m pipeline.biblekit.build --src data --out dist --report dist/_report.json >> "$LOG" 2>&1
  python3 pipeline/verify_dist.py >> "$LOG" 2>&1
  python3 pipeline/prepare_deploy.py dist >> "$LOG" 2>&1

  source /root/.cloudflare/env
  export CLOUDFLARE_API_TOKEN=$CF_API_TOKEN
  export CLOUDFLARE_ACCOUNT_ID=$CF_ACCOUNT_ID
  npx -y wrangler@4 pages deploy dist --project-name bible-data --branch main \
    --commit-dirty=true >> "$LOG" 2>&1
  echo "$(date -Is) deployed $(ls .done | wc -l)/$TOTAL" >> "$LOG"

  git add data >> "$LOG" 2>&1
  git -c user.name=fionacalloway -c user.email=fiona@example.com \
      commit -q -m "Scrape batch: $(ls .done | wc -l) versi" >> "$LOG" 2>&1 || true
  git push -q origin main >> "$LOG" 2>&1 || true
  sleep 5
done

echo "$(date -Is) ALL_DONE" >> "$LOG"
touch /root/bible/ALL_DONE
