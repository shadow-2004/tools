#!/bin/bash
cd /tmp/claude-0/s/778154233091/scratchpad
k="$(echo "$1" | tr ' ' '_')"
while [ -e "da_$k.collecting" ]; do sleep 5; done
[ -s "da_$k.json" ] || python3 dense_all.py "$1" "da_$k.json" 2500 >> da.log 2>&1
python3 fast.py "da_$k.json" 2>/dev/null | sed "s/^/[$1] /" >> da.match
