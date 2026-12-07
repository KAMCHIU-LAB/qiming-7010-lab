// Logical ports must be mapped to verified PL pins from the carrier schematic.
module board_top #(
    parameter integer CLK_HZ=50_000_000,
    parameter KEY_ACTIVE_LOW=1,
    parameter RESET_ACTIVE_LOW=1,
    parameter LED_ACTIVE_LOW=1
) (
    input wire clk, key_pin, reset_pin,
    output wire led_pin
);
    wire reset_requested = RESET_ACTIVE_LOW ? ~reset_pin : reset_pin;
    (* ASYNC_REG="TRUE" *) reg [1:0] reset_sync;
    always @(posedge clk or posedge reset_requested)
        if (reset_requested) reset_sync <= 2'b11;
        else reset_sync <= {reset_sync[0], 1'b0};

    (* MARK_DEBUG="TRUE" *) wire cue;
    (* MARK_DEBUG="TRUE" *) wire [2:0] state;
    (* MARK_DEBUG="TRUE" *) wire [31:0] result_cycles;
    reaction_timer #(.WAIT_CYCLES(CLK_HZ), .DEBOUNCE_CYCLES(CLK_HZ/200),
                     .LIMIT_CYCLES(CLK_HZ*3)) timer(
        .clk(clk), .rst(reset_sync[1]), .key(KEY_ACTIVE_LOW ? ~key_pin : key_pin),
        .cue(cue), .state(state), .result_cycles(result_cycles)
    );
    assign led_pin = LED_ACTIVE_LOW ? ~cue : cue;
endmodule
