# Pre-layout STA estimate of one ring's loop delay (open-loop netlist).
# Env: LIB, NETLIST, TOP, SLEW (input slew at loop_in, ns)
read_liberty $::env(LIB)
read_verilog $::env(NETLIST)
link_design $::env(TOP)

set_case_analysis 1 [get_ports en]
set cap [get_property [get_lib_pins */NND201/IN1] capacitance]
set_load $cap [get_ports loop_out]
set_input_transition $::env(SLEW) [get_ports loop_in]

foreach edge {rise fall} {
    puts "EDGE $edge"
    report_checks -unconstrained -path_delay max -${edge}_from [get_ports loop_in] \
        -to [get_ports loop_out] -fields {slew} -digits 4
}
