module tb;
    reg [6:0] x, bx;
    reg [5:0] y, by, ly, ry;
    wire [1:0] colour;
    pong_pixel dut(x,bx,y,by,ly,ry,colour);
    reg [7:0] frames[0:2939];
    reg [31:0] expected[0:419];
    reg [31:0] hash;
    integer f, row, col;
    initial begin
        $readmemh("frames.hex",frames);
        $readmemh("hash.hex",expected);
        for(f=0; f<420; f=f+1) begin
            bx=frames[7*f][6:0]; by=frames[7*f+1][5:0];
            ly=frames[7*f+2][5:0]; ry=frames[7*f+3][5:0];
            hash=32'h811c9dc5;
            for(row=0;row<36;row=row+1) for(col=0;col<80;col=col+1) begin
                x=col[6:0]; y=row[5:0]; #1;
                hash=(hash ^ {30'd0,colour})*32'h01000193;
            end
            if (hash !== expected[f]) $fatal(1,"pixel hash mismatch at frame %0d",f);
        end
        $display("PASS 420 frame hashes, 1209600 simulated pixels");
        $finish;
    end
endmodule
