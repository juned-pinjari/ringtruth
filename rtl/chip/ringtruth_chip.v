// Chip top: I/O pads + ringtruth_top. Pad positions in the SCL frame are
// listed in docs/pinmap.md; unused frame pads stay as stock pads.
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
    input  wire REF_CLK,
    input  wire RST_N,
    input  wire SCLK,
    input  wire CS_N,
    input  wire MOSI,
    output wire MISO,
    output wire DONE,
    output wire OBS_OUT,
    output wire AUX_OUT
);
    wire ref_clk, rst_n, sclk, cs_n, mosi;
    wire miso, done, obs_out, aux_out;
    wire miso_n, done_n, obs_n, aux_n;

    IPAD3U u_pad_ref  (.IN1(REF_CLK),  .OUT1(ref_clk));
    IPAD3U u_pad_rst  (.IN1(RST_N),  .OUT1(rst_n));
    IPAD3U u_pad_sclk (.IN1(SCLK),  .OUT1(sclk));
    IPAD3U u_pad_cs   (.IN1(CS_N),  .OUT1(cs_n));
    IPAD3U u_pad_mosi (.IN1(MOSI), .OUT1(mosi));

    INVR01 u_drv_miso (.IN1(miso),    .OUT1(miso_n));
    INVR01 u_drv_done (.IN1(done),    .OUT1(done_n));
    INVR01 u_drv_obs  (.IN1(obs_out), .OUT1(obs_n));
    INVR01 u_drv_aux  (.IN1(aux_out), .OUT1(aux_n));

    OPAD02 u_pad_miso (.IN1(miso_n), .PAD(MISO));
    OPAD02 u_pad_done (.IN1(done_n), .PAD(DONE));
    OPAD02 u_pad_obs  (.IN1(obs_n),  .PAD(OBS_OUT));
    OPAD02 u_pad_aux  (.IN1(aux_n),  .PAD(AUX_OUT));

    ringtruth_top #(.EN_B(EN_B), .EN_C(EN_C), .EN_D(EN_D)) u_top (
        .ref_clk(ref_clk), .rst_n(rst_n),
        .sclk(sclk), .cs_n(cs_n), .mosi(mosi), .miso(miso),
        .obs_out(obs_out), .aux_out(aux_out), .done(done));
endmodule

`default_nettype wire
