module tb;
    reg clk=0,clear,valid,positive;
    reg signed [7:0] weight;
    wire signed [15:0] acc;
    neuron dut(clk,clear,valid,weight,positive,acc);
    reg [31:0] vectors[0:20000];
    integer i,n;
    initial begin
        if(!$value$plusargs("N=%d",n)) $fatal(1,"missing count");
        $readmemh("vectors.hex",vectors,0,n-1);
        $dumpfile("first_digit.vcd"); $dumpvars(0,dut);
        for(i=0;i<n;i=i+1)begin
            if(i==170)$dumpoff;
            clear=vectors[i][26]; valid=vectors[i][25]; positive=vectors[i][24]; weight=vectors[i][23:16];
            #5;clk=1;#1;
            if(acc !== vectors[i][15:0])$fatal(1,"cycle %0d",i);
            #4;clk=0;
        end
        $display("PASS %0d clock edges",n);$finish;
    end
endmodule
