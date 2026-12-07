// One signed multiply-accumulate lane. Activation is +1 or -1.
// Ten neurons can reuse this lane sequentially, or instantiate ten lanes.
module neuron(input wire clk, clear, valid, input wire signed [7:0] weight,
              input wire positive, output reg signed [15:0] acc);
    wire signed [15:0] w={{8{weight[7]}},weight};
    always @(posedge clk)
        if(clear) acc<=16'sd0;
        else if(valid) acc<=positive ? acc+w : acc-w;
endmodule
