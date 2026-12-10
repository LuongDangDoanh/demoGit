#!/bin/bash
# wait until >=N unreviewed images, or rate-limit STOP / finished-all, or log stale for 15 min, or timeout
cd /home/doanhld/vsf/lay; N=${1:-16}; T=${2:-3000}; t=0; reason=count
while [ $t -lt $T ]; do
  n=$(ls generated/inbox/f*.png 2>/dev/null | xargs -n1 basename | sed 's/.png$//' | grep -vxFf qa/reviewed.txt | wc -l)
  [ $n -ge $N ] && break
  if tail -1 driver.log | grep -qE 'rate-limit STOP'; then reason=ratelimit; break; fi
  age=$(( $(date +%s) - $(stat -c %Y driver.log) ))
  if [ $age -gt 900 ]; then reason=stale; break; fi
  sleep 30; t=$((t+30))
done
echo "reason=$reason unreviewed=$n total_png=$(ls generated/inbox/f*.png | wc -l)"; tail -4 driver.log
