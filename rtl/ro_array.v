// ro_array.v -- all ring oscillators, as black-box hard macros.
//
// Flat RO index map (SEL_A / SEL_B value):
//   0x00-0x07  Bank A  cell-type ROs        rt_ro_a0 .. rt_ro_a7
//   0x08-0x0F  Bank B  path-replica ROs     rt_ro_b0 .. rt_ro_b7
//   0x10-0x4F  Bank C  PUF ROs (64 copies)  rt_ro_puf
//   0x50-0x53  Bank D  TRNG ROs             rt_ro_trng0 .. rt_ro_trng3
// Banks B/C/D are compiled in only when EN_B/EN_C/EN_D = 1 (milestones
// M2/M3); otherwise their outputs are tied low and selecting them reads 0.
//
// Each macro has ports (en, out): en = 1 runs the ring, en = 0 stops it with
// out at a constant level. Implementations: tb/models (simulation) and
// macros/<name>/ (hand-instantiated SCL cells, hardened separately).
`timescale 1ns/1ps
`default_nettype none

module ro_array #(
    parameter integer N_RO = 84,
    parameter integer EN_B = 0,
    parameter integer EN_C = 0,
    parameter integer EN_D = 0
) (
    input  wire [N_RO-1:0] ro_en,
    output wire [N_RO-1:0] ro_out
);
    // ---- Bank A (always present, milestone M1)
    rt_ro_a0 u_a0 (.en(ro_en[0]), .out(ro_out[0]));
    rt_ro_a1 u_a1 (.en(ro_en[1]), .out(ro_out[1]));
    rt_ro_a2 u_a2 (.en(ro_en[2]), .out(ro_out[2]));
    rt_ro_a3 u_a3 (.en(ro_en[3]), .out(ro_out[3]));
    rt_ro_a4 u_a4 (.en(ro_en[4]), .out(ro_out[4]));
    rt_ro_a5 u_a5 (.en(ro_en[5]), .out(ro_out[5]));
    rt_ro_a6 u_a6 (.en(ro_en[6]), .out(ro_out[6]));
    rt_ro_a7 u_a7 (.en(ro_en[7]), .out(ro_out[7]));

    // ---- Bank B
    generate if (EN_B) begin : g_b
        rt_ro_b0 u_b0 (.en(ro_en[8]),  .out(ro_out[8]));
        rt_ro_b1 u_b1 (.en(ro_en[9]),  .out(ro_out[9]));
        rt_ro_b2 u_b2 (.en(ro_en[10]), .out(ro_out[10]));
        rt_ro_b3 u_b3 (.en(ro_en[11]), .out(ro_out[11]));
        rt_ro_b4 u_b4 (.en(ro_en[12]), .out(ro_out[12]));
        rt_ro_b5 u_b5 (.en(ro_en[13]), .out(ro_out[13]));
        rt_ro_b6 u_b6 (.en(ro_en[14]), .out(ro_out[14]));
        rt_ro_b7 u_b7 (.en(ro_en[15]), .out(ro_out[15]));
    end else begin : g_no_b
        assign ro_out[15:8] = 8'd0;
    end endgenerate

    // ---- Bank C (PUF): 64 copies of one macro
    genvar k;
    generate if (EN_C) begin : g_c
        for (k = 0; k < 64; k = k + 1) begin : g_puf
            rt_ro_puf u_puf (.en(ro_en[16+k]), .out(ro_out[16+k]));
        end
    end else begin : g_no_c
        assign ro_out[79:16] = 64'd0;
    end endgenerate

    // ---- Bank D (TRNG)
    generate if (EN_D) begin : g_d
        rt_ro_trng0 u_t0 (.en(ro_en[80]), .out(ro_out[80]));
        rt_ro_trng1 u_t1 (.en(ro_en[81]), .out(ro_out[81]));
        rt_ro_trng2 u_t2 (.en(ro_en[82]), .out(ro_out[82]));
        rt_ro_trng3 u_t3 (.en(ro_en[83]), .out(ro_out[83]));
    end else begin : g_no_d
        assign ro_out[83:80] = 4'd0;
    end endgenerate
endmodule

`default_nettype wire
