// CRC-16/MODBUS accumulator. A rising edge with valid accepts one byte.
module crc16(input wire clk, reset, valid, input wire [7:0] data,
             output reg [15:0] value);
    integer bit_index;
    reg [15:0] next;
    always @* begin
        next = value ^ {8'b0, data};
        for (bit_index = 0; bit_index < 8; bit_index = bit_index + 1)
            next = next[0] ? (next >> 1) ^ 16'ha001 : (next >> 1);
    end
    always @(posedge clk)
        if (reset) value <= 16'hffff;
        else if (valid) value <= next;
endmodule
