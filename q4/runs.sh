#!/bin/bash
cd /tmp/claude-0/s/778154233091/scratchpad
k="$(echo "$1" | tr ' ' '_')"
python3 dense_sum.py "$1" "ds_$k.json" 2500 >> ds.log 2>&1
python3 fast.py "ds_$k.json" 2>/dev/null | sed "s/^/[$1] /" >> ds.match
