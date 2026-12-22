#!/bin/bash
# Keeps the 6 downloader shards alive, consolidates and packs finished stocks. Runs ~28 min then exits (so the session is re-invoked).
cd /home/user/Mark_Garg
end=$(( $(date +%s) + 1680 ))
while [ $(date +%s) -lt $end ]; do
  for i in 0 1 2 3 4 5; do
    pgrep -f "shard $i/6" >/dev/null || { setsid nohup python3 -m src.data.fetch_minutes --shard $i/6 >> state/min1_dl6_$i.log 2>&1 < /dev/null & sleep 13; }
  done
  python3 scripts/consolidate_stock.py >/dev/null 2>&1
  pgrep -f drive_pack.py >/dev/null || python3 scripts/drive_pack.py >> state/drive_pack.log 2>&1
  sleep 60
done
python3 scripts/progress_summary.py | tail -1
