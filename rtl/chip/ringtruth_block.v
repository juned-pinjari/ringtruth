// Core block for the pad frame: ringtruth_top with the outputs inverted,
// because OPAD02 inverts. Each output goes through an INVR01 pad driver
// placed next to its pin (PDK note: OPAD02 is driven by INVR01).
// The block is placed and routed on its own and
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

    (* keep *) INVR01 u_pad_miso (.IN1(miso), .OUT1(miso_n));
    (* keep *) INVR01 u_pad_done (.IN1(done), .OUT1(done_n));
    (* keep *) INVR01 u_pad_obs (.IN1(obs_out), .OUT1(obs_n));
    (* keep *) INVR01 u_pad_aux (.IN1(aux_out), .OUT1(aux_n));
endmodule

`default_nettype wire
