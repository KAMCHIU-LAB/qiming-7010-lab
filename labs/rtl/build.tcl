# vivado -mode batch -source labs/rtl/build.tcl -tclargs PART PINS.xdc HZ KEY_LOW RESET_LOW LED_LOW
if {$argc != 6} {error "Expected PART, verified XDC, clock Hz, and three active-low flags"}
lassign $argv part constraints hz key_low reset_low led_low
if {![file isfile $constraints]} {error "Board-specific XDC required"}
if {![string is integer -strict $hz] || $hz < 200 || $hz > 500000000} {error "Invalid clock rate"}
foreach flag [list $key_low $reset_low $led_low] {
    if {$flag ni {0 1}} {error "Polarity flags must be 0 or 1"}
}
set src [file dirname [file normalize [info script]]]
set out [file normalize [file join $src .. .. build vivado]]
file mkdir $out
set_part $part
read_verilog -sv [list [file join $src reaction_timer.sv] [file join $src board_top.sv]]
read_xdc $constraints
synth_design -top board_top -part $part -generic [list CLK_HZ=$hz KEY_ACTIVE_LOW=$key_low RESET_ACTIVE_LOW=$reset_low LED_ACTIVE_LOW=$led_low]
set clocks [get_clocks -quiet -of_objects [get_ports clk]]
if {[llength $clocks]!=1} {error "Define exactly one primary clock on port clk in the XDC"}
if {abs([get_property PERIOD $clocks] - 1.0e9/$hz) > 0.01} {error "Clock constraint and HZ differ"}
foreach name {clk key_pin reset_pin led_pin} {
    set p [get_ports $name]
    if {[get_property PACKAGE_PIN $p] eq "" || [get_property IOSTANDARD $p] in {"" DEFAULT}} {
        error "Missing package pin or I/O standard for $name"
    }
}
opt_design
place_design
route_design
report_timing_summary -file [file join $out timing.rpt]
report_drc -file [file join $out drc.rpt]
report_io -file [file join $out pins.rpt]
write_checkpoint -force [file join $out routed.dcp]
foreach delay {min max} {
    set path [get_timing_paths -quiet -delay_type $delay -max_paths 1]
    if {![llength $path] || [get_property SLACK $path] < 0} {error "Review timing.rpt before generating a bitstream"}
}
write_bitstream -force [file join $out reaction.bit]
