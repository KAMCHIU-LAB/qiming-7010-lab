module tb;
    reg clk=0, reset=0, valid=0;
    reg [7:0] data;
    wire [15:0] value;
    crc16 dut(clk,reset,valid,data,value);
    reg [31:0] steps[0:1023];
    integer i, n;
    task pulse;
        begin #1;clk=1;#1;clk=0;#1;end
    endtask
    initial begin
        if (!$value$plusargs("N=%d",n)) $fatal(1,"Missing step count");
        $readmemh("steps.hex",steps,0,n-1);
        for(i=0;i<n;i=i+1) begin
            reset=steps[i][25]; valid=steps[i][24]; data=steps[i][23:16];
            pulse;
            if (value !== steps[i][15:0]) $fatal(1,"CRC mismatch at cycle %0d",i);
        end
        $display("PASS %0d clock edges, reset/valid/hold checked",n);
        $finish;
    end
endmodule
