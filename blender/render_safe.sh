#!/bin/bash
# Render frames in small batches through safe_blender.sh, restarting Blender so memory never piles up. Resumes by itself.
#   ./render_safe.sh file.blend outdir "580,581,582" [batch size] [lite]
blend=$1; out=$2; batch=${4:-16}; mode=${5:-lite}
mkdir -p "$out"; cd "$(dirname "$0")" || exit 1
todo() { for f in ${1//,/ }; do [ -s "$(printf '%s/%04d.png' "$out" "$f")" ] || echo "$f"; done; }
tries=0
while left=$(todo "$3"); [ -n "$left" ]; do
  now=$(echo "$left" | head -n "$batch" | paste -sd,)
  before=$(echo "$left" | wc -l)
  WAIT=3600 ./safe_blender.sh -b "$blend" --python bob_render.py -- "$out" "$now" 0/1 new "$mode" 2>&1 | grep -E "SAFE|Error|Traceback" | sort -u | tail -4
  if [ "$(todo "$3" | wc -l)" -eq "$before" ]; then
    tries=$((tries + 1)); [ $tries -ge 5 ] && { echo "STOPPED: no progress after 5 tries"; exit 1; }
    sleep 60  # give the machine back for a while
  else tries=0; fi
done
echo "ALL FRAMES DONE"
