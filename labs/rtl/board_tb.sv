`timescale 1us/1ns
module board_tb;
    localparam integer CLK_HZ = 400;
    localparam integer PRESS_CYCLES = 4; // Two synchronizer stages and two debounce samples.
    localparam [2:0] WAITING=0, TIMING=1, HIT=2, EARLY=3, TIMEOUT=4;
    reg clk=0, reset=0, pressed=0;
    wire led_low, led_high;
    always #(500_000 / CLK_HZ) clk = ~clk;

    board_top #(.CLK_HZ(CLK_HZ), .KEY_ACTIVE_LOW(1), .RESET_ACTIVE_LOW(1), .LED_ACTIVE_LOW(1))
        low_board(.clk(clk), .key_pin(~pressed), .reset_pin(~reset), .led_pin(led_low));
    board_top #(.CLK_HZ(CLK_HZ), .KEY_ACTIVE_LOW(0), .RESET_ACTIVE_LOW(0), .LED_ACTIVE_LOW(0))
        high_board(.clk(clk), .key_pin(pressed), .reset_pin(reset), .led_pin(led_high));

    task tick;
        begin @(posedge clk); #1; end
    endtask

    task check_round(input [2:0] state, input [31:0] result, input string context_msg);
        reg lit;
        begin
            lit = state == TIMING;
            if ({low_board.state, low_board.result_cycles, led_low} !== {state, result, ~lit})
                $fatal(1, "active-low %s: state=%0d result=%0d led=%b",
                       context_msg, low_board.state, low_board.result_cycles, led_low);
            if ({high_board.state, high_board.result_cycles, led_high} !== {state, result, lit})
                $fatal(1, "active-high %s: state=%0d result=%0d led=%b",
                       context_msg, high_board.state, high_board.result_cycles, led_high);
        end
    endtask

    task check_reset(input [1:0] stages);
        if (low_board.reset_sync !== stages || high_board.reset_sync !== stages)
            $fatal(1, "reset synchronizers: expected %b, got active-low %b and active-high %b",
                   stages, low_board.reset_sync, high_board.reset_sync);
    endtask

    task reset_round;
        begin
            @(negedge clk); #1;
            pressed = 0;
            reset = 1;
            #1; check_reset(2'b11); // Asserts before the next clock edge.
            tick;
            check_round(WAITING, 0, "reset asserted");
            reset = 0;
            #1; check_reset(2'b11);
            tick;
            check_reset(2'b10);
            check_round(WAITING, 0, "first reset release edge");
            tick;
            check_reset(2'b00);
            check_round(WAITING, 0, "second reset release edge");
        end
    endtask

    initial begin
        $dumpfile("reaction_board.vcd"); $dumpvars(0, board_tb);
        reset_round;
        pressed = 1; tick; pressed = 0;
        repeat (CLK_HZ-2) begin
            tick;
            check_round(WAITING, 0, "waiting after key glitch");
        end
        tick;
        check_round(TIMING, 0, "cue at wait deadline");
        repeat (3) tick;
        pressed = 1;
        repeat (PRESS_CYCLES-1) begin
            tick;
            check_round(TIMING, 0, "press propagating through synchronizer and debounce");
        end
        tick;
        check_round(HIT, 7, "valid hit");
        pressed = 0; repeat (PRESS_CYCLES) tick;
        pressed = 1; repeat (PRESS_CYCLES) tick;
        check_round(HIT, 7, "result latched across a second press");

        reset_round;
        pressed = 1;
        repeat (PRESS_CYCLES-1) begin
            tick;
            check_round(WAITING, 0, "early press still propagating");
        end
        tick;
        check_round(EARLY, 0, "early press");
        pressed = 0; repeat (CLK_HZ) tick;
        check_round(EARLY, 0, "early state latched past the cue deadline");

        reset_round;
        repeat (CLK_HZ) tick;
        check_round(TIMING, 0, "cue before timeout");
        repeat (3*CLK_HZ-1) tick;
        check_round(TIMING, 0, "last timing cycle");
        tick;
        check_round(TIMEOUT, 0, "timeout");
        pressed = 1; repeat (PRESS_CYCLES) tick;
        check_round(TIMEOUT, 0, "late press ignored");
        reset_round;
        $display("PASS board_top active-low and active-high: reset, glitch, cue, hit=7, result latch, early, timeout");
        $finish;
    end
endmodule
