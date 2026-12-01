// Gated counter in a ring-oscillator clock domain.
// ro_clk -> divide by 4 -> counter that counts while the synchronised gate is high.
// clr is an async clear; it only changes while the RO is stopped.
`timescale 1ns/1ps
`default_nettype none

module ro_counter #(
    parameter integer CW = 24
) (
    input  wire          ro_clk,
    input  wire          clr,
    input  wire          gate,
    output reg  [CW-1:0] count,
    output reg           ovf,
    output wire          gate_ack
);
    reg [1:0] pre;
    always @(posedge ro_clk or posedge clr)
        if (clr) pre <= 2'd0;
        else     pre <= pre + 2'd1;

    wire pclk = pre[1];

    reg g1, g2;
    always @(posedge pclk or posedge clr)
        if (clr) {g2, g1} <= 2'b00;
        else     {g2, g1} <= {g1, gate};

    assign gate_ack = g2;

    always @(posedge pclk or posedge clr) begin
        if (clr) begin
            count <= {CW{1'b0}};
            ovf   <= 1'b0;
        end else if (g2) begin
            count <= count + 1'b1;
            if (&count) ovf <= 1'b1;
        end
    end
endmodule

`default_nettype wire
