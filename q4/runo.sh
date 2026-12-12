#!/bin/bash
cd /tmp/claude-0/s/778154233091/scratchpad
k="$(echo "$1" | tr ' ' '_')"
python3 dense_old.py "$1" "do_$k.json" 2500 >> do.log 2>&1
python3 fast.py "do_$k.json" 2>/dev/null | sed "s/^/[$1 old] /" >> do.match
