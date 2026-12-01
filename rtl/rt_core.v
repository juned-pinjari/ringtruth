// rt_core.v -- synthesizable digital core: reset sync, SPI slave, register
// file and measurement engine. The ring oscillators live outside (ro_array)
// as hard macros; the core sees them only through ro_en / ro_out.
//
// Register map: see docs/regmap.md
`timescale 1ns/1ps
`default_nettype none

module rt_core #(
    parameter integer N_RO   = 84,
    parameter integer D_BASE = 80,
    parameter integer N_D    = 4,
    parameter [7:0]   CHIP_ID = 8'h52,   // 'R'
    parameter [7:0]   VERSION = 8'h01
) (
    input  wire            ref_clk,
    input  wire            rst_n_pad,
    input  wire            sclk,
    input  wire            cs_n,
    input  wire            mosi,
    output wire            miso,
    output wire            obs_out,
    output wire            trng_bit,
    output wire            done,
    output wire [N_RO-1:0] ro_en,
    input  wire [N_RO-1:0] ro_out
);
    localparam [6:0] A_CHIP_ID = 7'h00, A_VERSION = 7'h01, A_CTRL  = 7'h02,
                     A_STATUS  = 7'h03, A_SEL_A   = 7'h04, A_SEL_B = 7'h05,
                     A_WIN_L   = 7'h06, A_WIN_H   = 7'h07,
                     A_CNTA0   = 7'h08, A_CNTA1   = 7'h09, A_CNTA2 = 7'h0A,
                     A_CNTB0   = 7'h0B, A_CNTB1   = 7'h0C, A_CNTB2 = 7'h0D,
                     A_PUF     = 7'h0E, A_TRNG    = 7'h0F, A_TDIV  = 7'h10,
                     A_SCRATCH = 7'h11;

    // ---------------------------------------------- reset: async assert,
    // synchronous release
    reg [1:0] rst_sync;
    always @(posedge ref_clk or negedge rst_n_pad)
        if (!rst_n_pad) rst_sync <= 2'b00; else rst_sync <= {rst_sync[0], 1'b1};
    wire rst_n = rst_sync[1];

    // ----------------------------------------------------------- SPI
    wire       wr_en, rd_en;
    wire [6:0] wr_addr, rd_addr;
    wire [7:0] wr_data;
    reg  [7:0] rd_data;

    spi_slave u_spi (
        .clk(ref_clk), .rst_n(rst_n),
        .sclk(sclk), .cs_n(cs_n), .mosi(mosi), .miso(miso),
        .wr_en(wr_en), .wr_addr(wr_addr), .wr_data(wr_data),
        .rd_en(rd_en), .rd_addr(rd_addr), .rd_data(rd_data));

    // ------------------------------------------------------ registers
    reg [1:0]  mode;
    reg [3:0]  obs_k;
    reg [6:0]  sel_a, sel_b;
    reg [15:0] window;
    reg [7:0]  trng_div;
    reg [7:0]  scratch;
    reg        start, stop;

    always @(posedge ref_clk or negedge rst_n) begin
        if (!rst_n) begin
            mode     <= 2'd0;
            obs_k    <= 4'd4;
            sel_a    <= 7'd0;
            sel_b    <= 7'd1;
            window   <= 16'd1000;
            trng_div <= 8'd15;
            scratch  <= 8'd0;
            start    <= 1'b0;
            stop     <= 1'b0;
        end else begin
            start <= 1'b0;
            stop  <= 1'b0;
            if (wr_en) begin
                case (wr_addr)
                A_CTRL: begin
                    mode  <= wr_data[2:1];
                    obs_k <= wr_data[6:3];
                    start <= wr_data[0];
                    stop  <= wr_data[7];
                end
                A_SEL_A:   sel_a          <= wr_data[6:0];
                A_SEL_B:   sel_b          <= wr_data[6:0];
                A_WIN_L:   window[7:0]    <= wr_data;
                A_WIN_H:   window[15:8]   <= wr_data;
                A_TDIV:    trng_div       <= wr_data;
                A_SCRATCH: scratch        <= wr_data;
                default: ;
                endcase
            end
        end
    end

    // ------------------------------------------------------- engine
    wire        busy, timeout, ovf_a, ovf_b, puf_bit, trng_valid, trng_ovf;
    wire [23:0] count_a, count_b;
    wire [7:0]  trng_data;
    wire        trng_pop = rd_en && (rd_addr == A_TRNG);

    meas_engine #(.N_RO(N_RO), .SELW(7), .D_BASE(D_BASE), .N_D(N_D), .CW(24)) u_eng (
        .clk(ref_clk), .rst_n(rst_n),
        .start(start), .stop(stop), .mode(mode),
        .sel_a(sel_a), .sel_b(sel_b), .window(window),
        .trng_div(trng_div), .obs_k(obs_k), .trng_pop(trng_pop),
        .busy(busy), .done(done), .timeout(timeout),
        .count_a(count_a), .count_b(count_b), .ovf_a(ovf_a), .ovf_b(ovf_b),
        .puf_bit(puf_bit),
        .trng_data(trng_data), .trng_valid(trng_valid), .trng_ovf(trng_ovf),
        .trng_bit(trng_bit),
        .ro_en(ro_en), .ro_out(ro_out), .obs_out(obs_out));

    // ----------------------------------------------------- read mux
    always @(*) begin
        case (rd_addr)
        A_CHIP_ID: rd_data = CHIP_ID;
        A_VERSION: rd_data = VERSION;
        A_CTRL:    rd_data = {1'b0, obs_k, mode, busy};
        A_STATUS:  rd_data = {ovf_b, ovf_a, trng_ovf, timeout, puf_bit,
                              trng_valid, done, busy};
        A_SEL_A:   rd_data = {1'b0, sel_a};
        A_SEL_B:   rd_data = {1'b0, sel_b};
        A_WIN_L:   rd_data = window[7:0];
        A_WIN_H:   rd_data = window[15:8];
        A_CNTA0:   rd_data = count_a[7:0];
        A_CNTA1:   rd_data = count_a[15:8];
        A_CNTA2:   rd_data = count_a[23:16];
        A_CNTB0:   rd_data = count_b[7:0];
        A_CNTB1:   rd_data = count_b[15:8];
        A_CNTB2:   rd_data = count_b[23:16];
        A_PUF:     rd_data = {7'd0, puf_bit};
        A_TRNG:    rd_data = trng_data;
        A_TDIV:    rd_data = trng_div;
        A_SCRATCH: rd_data = scratch;
        default:   rd_data = 8'h00;
        endcase
    end
endmodule

`default_nettype wire
