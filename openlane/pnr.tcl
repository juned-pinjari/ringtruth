# Place and route a hard block with OpenROAD, following SCL's C1D templates
# (cell rows separated by routing channels, as SCL's template does).
#
# Environment:
#   SCL        PDK sclc1d directory
#   DESIGN     top module name
#   NETLIST    mapped Verilog netlist
#   OUT        output directory
#   CORE_W/H   block size in um
#   DENSITY    global placement target density
#   CLOCK      clock port (optional; CTS is skipped without it)
#   PERIOD     clock period in ns (default 250)
#   CELL_LEF   cell LEF (on-grid copy from scripts/fix_lef_grid.py)
#   TECH_LEF   tech LEF (copy whose CORE site is 4.2 um wide, see scripts/pnr.sh)
#   THREADS    router threads (default 4)
#   PAD_CELLS  cell types that get two empty sites on each side (pin access)
#   PAD_ALL    1 = every cell gets one empty site on each side
#   ROW_PITCH  row pitch in um, a multiple of 4.2 (default 100.8)
#   GR_ONLY    stop after global routing and report congestion
#   PIN_TCL    fixed pin positions and power-strap keep-outs (scripts/chip_plan.py)
#   DRT_END_ITER  stop detailed routing after this many iterations; if violations
#              remain, write $design.route.odb and exit (resume with RESUME)
#   FINISH     1 = no routing: finish a RESUME checkpoint (fillers, outputs)
#   RESUME     continue detailed routing from a $design.route.odb checkpoint

set scl      $::env(SCL)
set design   $::env(DESIGN)
set out      $::env(OUT)
set core_w   $::env(CORE_W)
set core_h   $::env(CORE_H)
set density  $::env(DENSITY)
set clock    [expr {[info exists ::env(CLOCK)]  ? $::env(CLOCK)  : ""}]
set period   [expr {[info exists ::env(PERIOD)] ? $::env(PERIOD) : 250}]
set lib      $scl/digital_c1d/lib/c1d_core_typ.lib
set fillers  {FILLER1 FILLER2 FILLER3 FILLER4 FILLER5}

# Fill every gap in every row, widest filler first. Done by hand because the
# fillers are not multiples of the 4.2 um placement site.
proc fill_rows {names} {
    set block [ord::get_db_block]
    set masters {}
    foreach n $names { lappend masters [[ord::get_db] findMaster $n] }
    set masters [lsort -decreasing -command {apply {{a b} {expr {[$a getWidth] - [$b getWidth]}}}} $masters]
    set spans [dict create]
    foreach inst [$block getInsts] {
        set b [$inst getBBox]
        dict lappend spans [$b yMin] [list [$b xMin] [$b xMax]]
    }
    set k 0
    foreach row [$block getRows] {
        set rb [$row getBBox]
        set y [$rb yMin]
        set used [expr {[dict exists $spans $y] ? [lsort -integer -index 0 [dict get $spans $y]] : {}}]
        lappend used [list [$rb xMax] [$rb xMax]]
        set x [$rb xMin]
        foreach span $used {
            lassign $span x0 x1
            while {$x < $x0} {
                foreach m $masters {
                    if {[$m getWidth] <= $x0 - $x} break
                }
                set inst [odb::dbInst_create $block $m "FILL_$k"]
                $inst setOrient [$row getOrient]
                $inst setLocation $x $y
                $inst setPlacementStatus PLACED
                set x [expr {$x + [$m getWidth]}]
                incr k
            }
            if {$x1 > $x} { set x $x1 }
        }
    }
    puts "fill_rows: $k fillers"
}

file mkdir $out
set_thread_count [expr {[info exists ::env(THREADS)] ? $::env(THREADS) : 4}]

read_liberty $lib
set resume [expr {[info exists ::env(RESUME)] ? $::env(RESUME) : ""}]
if {$resume ne ""} {
    read_db $resume
} else {
    read_lef $::env(TECH_LEF)
    read_lef $::env(CELL_LEF)
    read_verilog $::env(NETLIST)
    link_design $design
}

if {$clock ne ""} {
    create_clock -name clk -period $period [get_ports $clock]
}

if {$resume eq ""} {

# Floorplan: power ring sits in the 40 um margin.
set m 40
initialize_floorplan -site CORE \
    -die_area  "0 0 $core_w $core_h" \
    -core_area "$m $m [expr {$core_w - $m}] [expr {$core_h - $m}]"

# Rows: one cell row every ROW_PITCH um (k x 4.2), leaving a routing channel
# between rows. All rows share one orientation, so cell pins (on a 4.2 um
# grid) land on the same metal1 tracks in every row.
set block [ord::get_db_block]
set site  [[lindex [$block getRows] 0] getSite]
set dbu   [$block getDbUnitsPerMicron]
set rb    [[lindex [$block getRows] 0] getBBox]
set x0    [$rb xMin]
set nsite [[lindex [$block getRows] 0] getSiteCount]
set y0    [$rb yMin]
set ytop  [[$block getCoreArea] yMax]
foreach row [$block getRows] { odb::dbRow_destroy $row }
set row_pitch [expr {[info exists ::env(ROW_PITCH)] ? $::env(ROW_PITCH) : 100.8}]
set step [expr {round($row_pitch * $dbu)}]
set rowh [$site getHeight]
set k 0
for {set y $y0} {$y + $rowh <= $ytop} {incr y $step} {
    odb::dbRow_create $block ROW_$k $site $x0 $y R0 HORIZONTAL $nsite [$site getWidth]
    incr k
}
puts "Rows: $k"

set m1_off [expr {($y0 + round(22.25 * $dbu)) % round(4.2 * $dbu) / double($dbu)}]
make_tracks metal1 -x_offset 0 -x_pitch 4.2 -y_offset $m1_off -y_pitch 4.2
make_tracks metal2 -x_offset 2.1 -x_pitch 4.2 -y_offset 0 -y_pitch 4.2
set strap_keepout {}
if {[info exists ::env(PIN_TCL)] && $::env(PIN_TCL) ne ""} {
    source $::env(PIN_TCL)
} else {
    place_pins -hor_layers metal1 -ver_layers metal2 -min_distance 20
}

# Power
add_global_connection -net VDD -pin_pattern VDD -power
add_global_connection -net VSS -pin_pattern VSS -ground
global_connect
set_voltage_domain -name CORE -power VDD -ground VSS
define_pdn_grid -name core -voltage_domain CORE -pins metal2
add_pdn_ring   -grid core -layers {metal1 metal2} -widths {6 6} -spacings {4 4} -core_offsets {10 10}
# Fillers go in after routing; scripts/fix_fillers.py swaps any whose rails
# would touch a route for a rail-less copy.
add_pdn_stripe -grid core -layer metal1 -width 9.0 -followpins -extend_to_core_ring
add_pdn_connect -grid core -layers {metal1 metal2}
pdngen

# Keep signal metal2 out of the areas where the chip-level power straps run
# from the block edge to their core ring.
set m2 [[[ord::get_db] getTech] findLayer metal2]
set m1 [[[ord::get_db] getTech] findLayer metal1]
set die [$block getDieArea]
foreach k $strap_keepout {
    lassign $k edge net x0 x1
    set ys {}
    foreach sw [[$block findNet $net] getSWires] {
        foreach w [$sw getWires] {
            if {[$w isVia] || [$w getTechLayer] ne $m1} continue
            if {[$w getDX] > [$w getDY]} { lappend ys [list [$w yMin] [$w yMax]] }
        }
    }
    set ys [lsort -integer -index 0 $ys]
    if {$edge eq "bottom"} {
        set ylo 0; set yhi [lindex $ys 0 1]
    } else {
        set ylo [lindex $ys end 0]; set yhi [$die yMax]
    }
    odb::dbObstruction_create $block $m2 [expr {round($x0 * $dbu)}] $ylo [expr {round($x1 * $dbu)}] $yhi
    puts "Strap keep-out: $edge $net x $x0..$x1 y [expr {$ylo / double($dbu)}]..[expr {$yhi / double($dbu)}]"
}

# Output pad drivers (instances u_pad_*): fixed in the row nearest their pin,
# centred on it, so each OPAD02 is driven by an INVR01 next to the pad.
foreach inst [$block getInsts] {
    if {![string match "u_pad_*" [$inst getName]]} continue
    set bt ""
    foreach it [$inst getITerms] {
        if {[$it isOutputSignal] && [$it getNet] ne "NULL"} {
            foreach b [[$it getNet] getBTerms] { set bt $b }
        }
    }
    if {$bt eq ""} { puts "Pad driver [$inst getName]: no pin"; continue }
    set pb [$bt getBBox]
    set px [expr {([$pb xMin] + [$pb xMax]) / 2}]
    set py [expr {([$pb yMin] + [$pb yMax]) / 2}]
    set best ""; set bd -1
    foreach row [$block getRows] {
        set r [$row getBBox]
        set d [expr {abs(([$r yMin] + [$r yMax]) / 2 - $py)}]
        if {$bd < 0 || $d < $bd} { set bd $d; set best $row }
    }
    set r [$best getBBox]
    set site [[$best getSite] getWidth]
    set w [[$inst getMaster] getWidth]
    set x [expr {max([$r xMin], min([$r xMax] - $w, $px - $w / 2))}]
    set x [expr {[$r xMin] + (($x - [$r xMin]) / $site) * $site}]
    $inst setOrient [$best getOrient]
    $inst setLocation $x [$r yMin]
    $inst setPlacementStatus FIRM
    puts [format "Pad driver %s at (%.1f, %.1f), pin (%.1f, %.1f)" [$inst getName] \
        [expr {$x / double($dbu)}] [expr {[$r yMin] / double($dbu)}] [expr {$px / double($dbu)}] [expr {$py / double($dbu)}]]
}

# Placement: target density at least 5% above the real row utilisation.
set cell_area 0
foreach inst [[ord::get_db_block] getInsts] {
    set master [$inst getMaster]
    set cell_area [expr {$cell_area + double([$master getWidth]) * [$master getHeight]}]
}
set row_area 0
foreach row [[ord::get_db_block] getRows] {
    set b [$row getBBox]
    set row_area [expr {$row_area + double([$b dx]) * [$b dy]}]
}
set util [expr {$cell_area / $row_area}]
set density [expr {min(0.95, max($density, $util + 0.05))}]
puts [format "Row utilisation %.1f%%, placement density %.2f" [expr {100 * $util}] $density]
if {[info exists ::env(PAD_ALL)] && $::env(PAD_ALL) eq "1"} {
    set_placement_padding -global -left 1 -right 1
    puts "Padding: all cells"
}
if {[info exists ::env(PAD_CELLS)] && $::env(PAD_CELLS) ne ""} {
    set_placement_padding -masters $::env(PAD_CELLS) -left 2 -right 2
    puts "Padding: $::env(PAD_CELLS)"
}
# GPL_ROUTABILITY=1: congestion-driven cell inflation in global placement.
set gpl_args {}
if {[info exists ::env(GPL_ROUTABILITY)] && $::env(GPL_ROUTABILITY) eq "1"} {
    lappend gpl_args -routability_driven
}
global_placement -density $density {*}$gpl_args
detailed_placement -max_displacement {2000 500}
check_placement

if {$clock ne ""} {
    clock_tree_synthesis -root_buf INVR01 -buf_list INVR01 -sink_clustering_enable
    set_propagated_clock [all_clocks]
    detailed_placement -max_displacement {2000 500}
}

write_db $out/$design.place.odb

# Routing
set_routing_layers -signal metal1-metal2 -clock metal1-metal2
# Compute pin access first so global routing plans around real access points.
pin_access
global_route -allow_congestion -congestion_iterations 2 -verbose -congestion_report_file $out/congestion.rpt
if {[info exists ::env(GR_ONLY)] && $::env(GR_ONLY) eq "1"} {
    puts "GR_DONE"
    exit
}
} else {
    if {$clock ne ""} { set_propagated_clock [all_clocks] }
    set_routing_layers -signal metal1-metal2 -clock metal1-metal2
}

# Detailed routing, optionally in chunks: a checkpoint is written after each
# call so a long route can continue from where it stopped.
set drt_args {}
set end_iter [expr {[info exists ::env(DRT_END_ITER)] ? $::env(DRT_END_ITER) : ""}]
if {$end_iter ne ""} { lappend drt_args -droute_end_iter $end_iter }
# FINISH=1 skips routing and writes out a RESUME checkpoint as it stands
# (sign-off DRC/LVS then decide whether it is clean).
if {[info exists ::env(FINISH)] && $::env(FINISH) eq "1"} {
    set drvs 0
} else {
    detailed_route -output_drc $out/route_drc.rpt \
        -via_in_pin_bottom_layer metal1 -via_in_pin_top_layer metal2 -verbose 1 {*}$drt_args
    write_db $out/$design.route.odb
    set drvs [detailed_route_num_drvs]
}
puts "ROUTE_DRVS $drvs"
if {$end_iter ne "" && $drvs > 0} {
    puts "ROUTE_PARTIAL"
    exit
}

# Fillers after routing: they carry no signal pins, and inserting thousands
# of them before routing slows pin access badly.
fill_rows $fillers
global_connect

write_def $out/$design.def
write_db  $out/$design.odb
write_verilog -include_pwr_gnd $out/${design}_pwr.v
write_verilog -remove_cells $fillers $out/${design}.v

# Summary
report_design_area
if {$clock ne ""} {
    report_worst_slack -max
    report_worst_slack -min
}
puts "PNR_DONE"
