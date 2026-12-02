#!/usr/bin/env bash
# SCL C1D LVS.  usage: scripts/lvs.sh <gds> <top_cell> <cdl> [out_dir]
set -euo pipefail
source "$(dirname "$0")/pdk_env.sh"
gds="$(realpath "$1")"; top="$2"; cdl="$(realpath "$3")"
out="$(realpath -m "${4:-$RT_ROOT/build/lvs/$top}")"
mkdir -p "$out"
klayout -b -r "$C1D_KLAYOUT/tech/lvs/lvs_os_scl_c1d.lvs" \
    -rd input="$gds" -rd top_cell="$top" -rd schematic1="$cdl" \
    -rd target_netlist1="$out/${top}_ext.cir" -rd report="$out/${top}.lvsdb" \
    > "$out/lvs.log" 2>&1
if grep -q "Congratulations! Netlists match." "$out/lvs.log"; then
    echo "LVS: match -> $out"
else
    echo "LVS: MISMATCH -> $out/lvs.log"; exit 1
fi
