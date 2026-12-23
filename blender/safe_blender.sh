#!/bin/bash
# Run Blender without hurting the laptop. Use this instead of `blender`, same arguments.
#  - only one Blender at a time (others wait for their turn, up to WAIT seconds)
#  - does not start below START MB of free memory
#  - stops only its own Blender if free memory falls below FLOOR MB (graphics memory counts too on this machine)
WAIT=${WAIT:-600} START=${START:-6000} FLOOR=${FLOOR:-3500}
free_mb() { awk '/MemAvailable/ {print int($2/1024)}' /proc/meminfo; }
exec 9>"${XDG_RUNTIME_DIR:-/tmp}/bob-blender.lock"
flock -w "$WAIT" 9 || { echo "SAFE: another Blender is still running, gave up after ${WAIT}s" >&2; exit 75; }
if [ "$(free_mb)" -lt "$START" ]; then echo "SAFE: only $(free_mb) MB free, need $START. Not started." >&2; exit 76; fi
low=$(free_mb); first=$low
systemd-run --user --scope -q -p MemoryMax=6G -p MemorySwapMax=256M choom -n 900 -- nice -n 10 blender "$@" 9>&- &
pid=$!
trap 'kill $pid 2>/dev/null; wait $pid 2>/dev/null; exit 143' TERM INT HUP
while kill -0 $pid 2>/dev/null; do
  m=$(free_mb); [ "$m" -lt "$low" ] && low=$m
  if [ "$m" -lt "$FLOOR" ]; then
    echo "SAFE: free memory down to $m MB, stopping this Blender" >&2
    kill $pid; sleep 2; kill -9 $pid 2>/dev/null; wait $pid 2>/dev/null; exit 77
  fi
  sleep 0.5
done
wait $pid; code=$?
echo "SAFE: used $((first - low)) MB at most, lowest free $low MB" >&2
exit $code
