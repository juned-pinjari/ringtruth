// Chip top: SCL C1D 3x3 mm pad frame signals + ringtruth_top.
// Pad numbers follow the SCL 28-pad frame (PAD1-7 bottom, 8-12 right,
// 13-19 top, 20-24 left). Unused frame pads stay as stock pads.
//
// Inputs use Schmitt pads with pull-up (IPAD3U), so a floating pin reads 1.
// OPAD02 inverts, so each output is driven through an INVR01 (PDK rule).
`timescale 1ns/1ps
`default_nettype none

module ringtruth_chip #(
    parameter integer EN_B = 1,
    parameter integer EN_C = 1,
    parameter integer EN_D = 1
) (
    input  wire PAD2,    // REF_CLK
    input  wire PAD4,    // RST_N
    input  wire PAD6,    // SCLK
    input  wire PAD8,    // CS_N
    input  wire PAD10,   // MOSI
    output wire PAD12,   // MISO
    output wire PAD14,   // DONE
    output wire PAD16,   // OBS_OUT
    output wire PAD18    // AUX_OUT
);
    wire ref_clk, rst_n, sclk, cs_n, mosi;
    wire miso, done, obs_out, aux_out;
    wire miso_n, done_n, obs_n, aux_n;

    IPAD3U u_pad_ref  (.IN1(PAD2),  .OUT1(ref_clk));
    IPAD3U u_pad_rst  (.IN1(PAD4),  .OUT1(rst_n));
    IPAD3U u_pad_sclk (.IN1(PAD6),  .OUT1(sclk));
    IPAD3U u_pad_cs   (.IN1(PAD8),  .OUT1(cs_n));
    IPAD3U u_pad_mosi (.IN1(PAD10), .OUT1(mosi));

    INVR01 u_drv_miso (.IN1(miso),    .OUT1(miso_n));
    INVR01 u_drv_done (.IN1(done),    .OUT1(done_n));
    INVR01 u_drv_obs  (.IN1(obs_out), .OUT1(obs_n));
    INVR01 u_drv_aux  (.IN1(aux_out), .OUT1(aux_n));

    OPAD02 u_pad_miso (.IN1(miso_n), .PAD(PAD12));
    OPAD02 u_pad_done (.IN1(done_n), .PAD(PAD14));
    OPAD02 u_pad_obs  (.IN1(obs_n),  .PAD(PAD16));
    OPAD02 u_pad_aux  (.IN1(aux_n),  .PAD(PAD18));

    ringtruth_top #(.EN_B(EN_B), .EN_C(EN_C), .EN_D(EN_D)) u_top (
        .ref_clk(ref_clk), .rst_n(rst_n),
        .sclk(sclk), .cs_n(cs_n), .mosi(mosi), .miso(miso),
        .obs_out(obs_out), .aux_out(aux_out), .done(done));
endmodule

`default_nettype wire
