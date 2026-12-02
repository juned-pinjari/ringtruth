#!/usr/bin/env bash
# Synthesize onto C1D cells and report cell area.
#   scripts/synth_core.sh m1       rt_core, bank A only (8 ROs)
#   scripts/synth_core.sh full     rt_core, banks A-D (84 ROs)
#   scripts/synth_core.sh m1top    ringtruth_top for M1: core + gate-level bank A rings
#   scripts/synth_core.sh m1block  ringtruth_block (pad-facing M1 block)
set -euo pipefail
source "$(dirname "$0")/pdk_env.sh"
cfg="${1:-full}"
case "$cfg" in
    m1)   n_ro=8;  n_d=0; pair=0 ;;
    full) n_ro=84; n_d=4; pair=1 ;;
    m1top) top=ringtruth_top ;;
    m1block) top=ringtruth_block ;;
    *)    echo "usage: $0 m1|full|m1top|m1block"; exit 1 ;;
esac
out="$RT_ROOT/build/synth/$cfg"
mkdir -p "$out"
lib="$RT_ROOT/build/lib/c1d_synth.lib"
if [ ! -f "$lib" ]; then
    mkdir -p "$(dirname "$lib")"
    python3 "$RT_ROOT/scripts/synth_lib.py" "$C1D_LIB" "$lib"
fi
if [ -n "${top:-}" ]; then
    yosys -q -l "$out/yosys.log" -p "
    read_liberty -lib $lib
    read_verilog $RT_ROOT/rtl/*.v $RT_ROOT/rtl/ro/*.v $RT_ROOT/rtl/chip/ringtruth_block.v
    chparam -set EN_B 0 -set EN_C 0 -set EN_D 0 $top
    synth -top $top -flatten
    dfflibmap -liberty $lib
    abc -liberty $lib
    opt_clean -purge
    write_verilog -noattr $out/$top.v"
    python3 "$RT_ROOT/scripts/area.py" "$C1D_LEF/core_c1d.lef" "$out/$top.v"
    exit 0
fi
yosys -q -l "$out/yosys.log" -p "
    read_liberty -lib $lib
    read_verilog $RT_ROOT/rtl/rt_sync.v $RT_ROOT/rtl/spi_slave.v $RT_ROOT/rtl/ro_counter.v
    read_verilog $RT_ROOT/rtl/meas_engine.v $RT_ROOT/rtl/rt_core.v
    chparam -set N_RO $n_ro -set N_D $n_d -set PAIR $pair rt_core
    synth -top rt_core -flatten
    dfflibmap -liberty $lib
    abc -liberty $lib
    opt_clean -purge
    write_verilog -noattr $out/rt_core.v"
python3 "$RT_ROOT/scripts/area.py" "$C1D_LEF/core_c1d.lef" "$out/rt_core.v"
