# Hooks called inside the legacy loader's checked snapshot/restore transaction.
set io_saved 0
proc bit7 {a} {expr {([rd $a]>>7)&1}}
proc set7 {a v} {wr $a [expr {([rd $a]&~128)|($v<<7)}]}
proc pinmux7 {value} {
    set lock [expr {[rd 0xf800000c]&1}]
    if {$lock} {wr 0xf8000008 0xdf0d}
    set bad [catch {wr 0xf800071c $value} msg]
    if {$lock} {wr 0xf8000004 0x767b}
    if {$bad || [rd 0xf800071c]!=$value} {error "MIO7 mux failed $msg"}
}
proc observer_prepare {} {
    global wants_led wants_gpio io_saved pin dir oe latch lock
    if {$wants_gpio && (([rd 0xf800012c]&0x400000)==0 || ([rd 0xe000a204]&0x1800)!=0 || ([rd 0xf800072c]&0xfe)!=0 || ([rd 0xf8000730]&0xfe)!=0)} {error "Input GPIO unavailable"}
    if {!$wants_led} {return}
    set pin [rd 0xf800071c]
    if {([rd 0xf800012c]&0x400000)==0 || ($pin&0xfe)!=0} {error "LED GPIO unavailable"}
    set dir [bit7 0xe000a204]; set oe [bit7 0xe000a208]; set latch [bit7 0xe000a040]
    set lock [expr {[rd 0xf800000c]&1}]; set io_saved 1
    wr 0xe000a000 0xff7f0000; set7 0xe000a204 1; set7 0xe000a208 1
    pinmux7 [expr {$pin&~1}]
}
proc observer_restore {} {
    global io_saved pin dir oe latch lock
    if {!$io_saved} {return}
    set7 0xe000a208 0; pinmux7 $pin
    wr 0xe000a000 [expr {0xff7f0000|($latch<<7)}]
    set7 0xe000a204 $dir; set7 0xe000a208 $oe
    if {[rd 0xf800071c]!=$pin || [bit7 0xe000a204]!=$dir || [bit7 0xe000a208]!=$oe || [bit7 0xe000a040]!=$latch || ([rd 0xf800000c]&1)!=$lock} {error "GPIO restore mismatch"}
    echo "GPIO_RESTORED"
}
proc observer_run {} {
    global interactive
    set last 0;set deadline [expr {[clock milliseconds]+10000}]
    while {[rd 0x22014]!=0x52454144} {
        if {[file exists abort]} {error "Observer stopped"}
        set data [read_memory 0x22100 32 8]
        lassign $data seq ack id step a b c d
        if {$seq!=$last} {
            if {$seq!=$last+1 || $ack!=$last} {error "Trace handshake sequence mismatch"}
            echo "TRACE $seq $id $step $a $b $c $d"
            if {$interactive} {
                set stepno [expr {$seq+0}];set captured 0
                set limit [expr {[clock milliseconds]+180000}]
                while {1} {
                    if {[file exists abort]} {error "Observer stopped"}
                    if {!$captured && [file exists regs-request] && [string trim [contents regs-request]]==$seq} {
                        targets a9
                        halt 1000
                        set registers [get_reg {pc sp cpsr r0 r1}]
                        resume
                        targets bus
                        set words {}
                        foreach name {pc sp cpsr r0 r1} {lappend words [dict get $registers $name]}
                        set f [open regs-$stepno.tmp w];puts $f $words;close $f
                        file rename regs-$stepno.tmp regs-$stepno.txt
                        set captured 1
                        echo "REGISTER_SNAPSHOT $stepno $words"
                    }
                    if {[file exists permit] && [string trim [contents permit]]==$seq} {break}
                    if {[clock milliseconds]>$limit} {error "Observer paused for 180s"}
                    sleep 30
                }
            }
            wr 0x22104 $seq
            set last [expr {$seq+0}]
            set deadline [expr {[clock milliseconds]+10000}]
        } elseif {[clock milliseconds]>$deadline} {error "No next checkpoint"}
        sleep 2
    }
}
