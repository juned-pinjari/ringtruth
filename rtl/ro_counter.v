// ro_counter.v -- gated edge counter living in a ring-oscillator clock domain.
//
//   ro_clk --> /4 prescaler --> pclk --> CW-bit counter (counts while gate)
//
// gate comes from the REF_CLK domain and is synchronised into pclk with
// two flops; the same latency applies at window open and close, so it
// cancels to within +/-1 count. gate_ack (= synchronised gate) goes back to
// the REF domain so the engine knows the window has closed on this side.
//
// clr is an asynchronous, active-high clear driven straight from a flop in
// the REF domain. It is only toggled while the RO is disabled (no clock), so
// release timing does not matter.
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
        if (clr) pre <= 2'd0; else pre <= pre + 2'd1;
    wire pclk = pre[1];

    reg g1, g2;
    always @(posedge pclk or posedge clr)
        if (clr) begin g1 <= 1'b0; g2 <= 1'b0; end
        else     begin g1 <= gate; g2 <= g1;  end
    assign gate_ack = g2;

    always @(posedge pclk or posedge clr) begin
        if (clr) begin
            count <= {CW{1'b0}};
            ovf   <= 1'b0;
        end else if (g2) begin
            count <= count + {{(CW-1){1'b0}}, 1'b1};
            if (&count) ovf <= 1'b1;
        end
    end
endmodule

`default_nettype wire
