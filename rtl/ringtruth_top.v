// ringtruth_top.v -- core-level top (inside the pad ring): digital core +
// RO array. The pad frame is added at GDS level (see openlane/ and gds/).
//
// Default build = full chip (banks A-D). For the M1-only chip set
// EN_B = EN_C = EN_D = 0.
`timescale 1ns/1ps
`default_nettype none

module ringtruth_top #(
    parameter integer EN_B = 1,
    parameter integer EN_C = 1,
    parameter integer EN_D = 1
) (
    input  wire ref_clk,
    input  wire rst_n,
    input  wire sclk,
    input  wire cs_n,
    input  wire mosi,
    output wire miso,
    output wire obs_out,
    output wire trng_bit,
    output wire done
);
    localparam integer N_RO = 84;
    wire [N_RO-1:0] ro_en, ro_out;

    rt_core #(.N_RO(N_RO), .D_BASE(80), .N_D(EN_D ? 4 : 0)) u_core (
        .ref_clk(ref_clk), .rst_n_pad(rst_n),
        .sclk(sclk), .cs_n(cs_n), .mosi(mosi), .miso(miso),
        .obs_out(obs_out), .trng_bit(trng_bit), .done(done),
        .ro_en(ro_en), .ro_out(ro_out));

    ro_array #(.N_RO(N_RO), .EN_B(EN_B), .EN_C(EN_C), .EN_D(EN_D)) u_ro (
        .ro_en(ro_en), .ro_out(ro_out));
endmodule

`default_nettype wire
