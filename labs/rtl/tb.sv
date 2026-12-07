`timescale 1ns/1ps
module tb;
    reg clk=0, rst=1, key=0;
    wire cue;
    wire [2:0] state;
    wire [31:0] result_cycles;
    always #5 clk=~clk;
    reaction_timer #(.WAIT_CYCLES(12), .DEBOUNCE_CYCLES(3), .LIMIT_CYCLES(15))
        dut(clk,rst,key,cue,state,result_cycles);
    task tick;
        begin @(posedge clk); #1; end
    endtask
    task reset_round;
        begin rst=1; key=0; tick; rst=0;
            if (state!==0 || cue!==0 || result_cycles!==0) $fatal(1,"reset");
        end
    endtask
    initial begin
        $dumpfile("reaction.vcd"); $dumpvars(0,tb);
        reset_round;
        key=1; tick; key=0; // A one-clock glitch must not score.
        repeat(10) tick;
        if (state!==0) $fatal(1,"early cue or false press");
        tick;
        if (cue!==1) $fatal(1,"cue missing at clock 12");
        repeat(2) tick;
        key=1; repeat(5) tick; // Two synchronizer stages plus three debounce samples.
        if (state!==2 || result_cycles!==7 || cue!==0) $fatal(1,"hit timing");
        repeat(5) tick;
        if (result_cycles!==7) $fatal(1,"result not held");
        $display("HIT result_cycles=7");
        reset_round;
        key=1; repeat(5) tick;
        if (state!==3 || cue!==0) $fatal(1,"early press");
        $display("EARLY confirmed");
        reset_round;
        repeat(26) tick;
        if (cue!==1) $fatal(1,"premature timeout");
        tick;
        if (state!==4 || result_cycles!==0) $fatal(1,"no timeout");
        $display("TIMEOUT confirmed");
        reset_round;
        repeat(22) tick; key=1; repeat(5) tick;
        if (state!==2 || result_cycles!==15) $fatal(1,"last allowed cycle");
        $display("PASS glitch, cue, valid hit, hold, early press, timeout, deadline hit");
        $finish;
    end
endmodule
