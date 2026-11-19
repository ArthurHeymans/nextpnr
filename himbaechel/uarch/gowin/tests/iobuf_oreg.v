module top(input clk, input data, input enable, inout pad, output sense);
    wire q, readback;
    DFFN outgoing(.D(data), .CLK(clk), .Q(q));
    IOBUF buffer(.I(q), .O(readback), .OEN(!enable), .IO(pad));
    assign sense = readback ^ data;
endmodule
