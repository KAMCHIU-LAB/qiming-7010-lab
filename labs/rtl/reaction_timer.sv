// One round per synchronous reset. All inputs and outputs use active high logic.
module reaction_timer #(
    parameter integer WAIT_CYCLES = 50_000_000,
    parameter integer DEBOUNCE_CYCLES = 250_000,
    parameter integer LIMIT_CYCLES = 150_000_000
) (
    input wire clk, rst, key,
    output wire cue,
    (* FSM_ENCODING = "none" *) output reg [2:0] state, // Preserve the ILA state values.
    output reg [31:0] result_cycles
);
    localparam WAITING=3'd0, TIMING=3'd1, HIT=3'd2, EARLY=3'd3, TIMEOUT=3'd4;
    (* ASYNC_REG = "TRUE" *) reg key_meta, key_sync;
    reg stable;
    reg [31:0] same_count;
    reg [31:0] elapsed;
    // The final matching sample generates a single press while stable is still low.
    wire press_edge = key_sync && !stable && same_count == DEBOUNCE_CYCLES-1;
    assign cue = state == TIMING;

    always @(posedge clk) begin
        if (rst) begin
            key_meta <= 0;
            key_sync <= 0;
            stable <= 0;
            same_count <= 0;
        end else begin
            key_meta <= key;
            key_sync <= key_meta;
            if (key_sync == stable) begin
                same_count <= 0;
            end else if (same_count == DEBOUNCE_CYCLES-1) begin
                stable <= key_sync;
                same_count <= 0;
            end else begin
                same_count <= same_count + 1;
            end
        end
    end

    always @(posedge clk) begin
        if (rst) begin
            state <= WAITING;
            elapsed <= 0;
            result_cycles <= 0;
        end else case (state)
            WAITING: begin
                if (press_edge) state <= EARLY;
                else if (elapsed == WAIT_CYCLES-1) begin
                    state <= TIMING;
                    elapsed <= 0;
                end else elapsed <= elapsed + 1;
            end
            TIMING: begin
                if (press_edge) begin
                    result_cycles <= elapsed + 1;
                    state <= HIT;
                end else if (elapsed == LIMIT_CYCLES-1) begin
                    state <= TIMEOUT;
                end else elapsed <= elapsed + 1;
            end
            default: ; // Keep the verdict until the next round.
        endcase
    end
endmodule
