// Core block for the pad frame: ringtruth_top with the outputs inverted,
// because OPAD02 inverts. The block is placed and routed on its own and
// dropped into the frame; see docs/pinmap.md.
`timescale 1ns/1ps
`default_nettype none

module ringtruth_block #(
    parameter integer EN_B = 1,
    parameter integer EN_C = 1,
    parameter integer EN_D = 1
) (
    input  wire ref_clk,
    input  wire rst_n,
    input  wire sclk,
    input  wire cs_n,
    input  wire mosi,
    output wire miso_n,
    output wire done_n,
    output wire obs_n,
    output wire aux_n
);
    wire miso, done, obs_out, aux_out;

    ringtruth_top #(.EN_B(EN_B), .EN_C(EN_C), .EN_D(EN_D)) u_top (
        .ref_clk(ref_clk), .rst_n(rst_n),
        .sclk(sclk), .cs_n(cs_n), .mosi(mosi), .miso(miso),
        .obs_out(obs_out), .aux_out(aux_out), .done(done));

    assign miso_n = ~miso;
    assign done_n = ~done;
    assign obs_n  = ~obs_out;
    assign aux_n  = ~aux_out;
endmodule

`default_nettype wire
