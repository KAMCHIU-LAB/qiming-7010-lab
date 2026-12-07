// Pixel colour selection for an 80 by 36 logical playing field.
module pong_pixel(input wire [6:0] x, ball_x,
                  input wire [5:0] y, ball_y, left_y, right_y,
                  output reg [1:0] colour);
    always @* begin
        colour = 0;
        if (x == 40 && y[1:0] < 2) colour = 1;
        if ((x == 3 && y + 6'd4 >= left_y && y <= left_y + 6'd4) ||
            (x == 76 && y + 6'd4 >= right_y && y <= right_y + 6'd4)) colour = 2;
        if (x == ball_x && y == ball_y) colour = 3;
    end
endmodule
