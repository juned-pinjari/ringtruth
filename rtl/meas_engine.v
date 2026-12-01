// meas_engine.v -- measurement engine (REF_CLK domain) for RingTruth.
//
// Modes (latched at START):
//   0 SINGLE : count RO sel_a for WINDOW REF_CLK cycles
//   1 PAIR   : count sel_a and sel_b in the same window, puf_bit = A > B
//   2 TRNG   : run bank D, sample XOR of its outputs every TRNG_DIV+1 cycles
//   3 FREE   : keep RO sel_a running (for OBS_OUT on a scope) until STOP
//
// Single/pair sequence:
//   IDLE -> CLR (counters held clear, ROs off)
//        -> SETTLE (RO(s) enabled, SETTLE cycles)
//        -> GATE (gate high for exactly WINDOW cycles)
//        -> DRAIN (gate low; wait until both RO-side gate_acks drop, min 8
//                  cycles, timeout -> STATUS.timeout)
//        -> DIS (ROs disabled, 4 cycles: RO domain is now frozen)
//        -> LATCH (quasi-static counts copied into REF domain) -> IDLE, done=1
//
// f_RO = 4 * count / (WINDOW / f_REF)
`timescale 1ns/1ps
`default_nettype none

module meas_engine #(
    parameter integer N_RO   = 84,
    parameter integer SELW   = 7,
    parameter integer D_BASE = 80,   // first TRNG RO index
    parameter integer N_D    = 4,    // number of TRNG ROs (0 = no TRNG)
    parameter integer CW     = 24,
    parameter integer SETTLE = 16
) (
    input  wire            clk,
    input  wire            rst_n,
    // control
    input  wire            start,
    input  wire            stop,
    input  wire [1:0]      mode,
    input  wire [SELW-1:0] sel_a,
    input  wire [SELW-1:0] sel_b,
    input  wire [15:0]     window,
    input  wire [7:0]      trng_div,
    input  wire [3:0]      obs_k,
    input  wire            trng_pop,
    // status / results
    output reg             busy,
    output reg             done,
    output reg             timeout,
    output reg  [CW-1:0]   count_a,
    output reg  [CW-1:0]   count_b,
    output reg             ovf_a,
    output reg             ovf_b,
    output reg             puf_bit,
    output reg  [7:0]      trng_data,
    output reg             trng_valid,
    output reg             trng_ovf,
    output reg             trng_bit,
    // RO array
    output reg  [N_RO-1:0] ro_en,
    input  wire [N_RO-1:0] ro_out,
    output wire            obs_out
);
    localparam [1:0] M_SINGLE = 2'd0, M_PAIR = 2'd1, M_TRNG = 2'd2, M_FREE = 2'd3;
    localparam [2:0] S_IDLE = 3'd0, S_CLR = 3'd1, S_SETTLE = 3'd2, S_GATE = 3'd3,
                     S_DRAIN = 3'd4, S_DIS = 3'd5, S_LATCH = 3'd6, S_RUN = 3'd7;

    reg [2:0]      st;
    reg [15:0]     tcnt;
    reg [1:0]      mode_l;
    reg [SELW-1:0] sel_a_l, sel_b_l;
    reg            en_a, en_b, en_trng;
    reg            clr;
    reg            gate;
    wire           gate_b = gate && (mode_l == M_PAIR);

    // ------------------------------------------------------------ RO enables
    // Combinational decode of registered signals. sel_*_l only changes in
    // IDLE while en_a/en_b/en_trng are all low, so the decode cannot glitch
    // an unselected RO on.
    integer i;
    always @(*) begin
        for (i = 0; i < N_RO; i = i + 1)
            ro_en[i] = (en_a && (sel_a_l == i)) ||
                       (en_b && (sel_b_l == i)) ||
                       (en_trng && (i >= D_BASE) && (i < D_BASE + N_D));
    end

    // ------------------------------------------------------- RO clock muxes
    wire ro_clk_a = (sel_a_l < N_RO) ? ro_out[sel_a_l] : 1'b0;
    wire ro_clk_b = (sel_b_l < N_RO) ? ro_out[sel_b_l] : 1'b0;

    wire [CW-1:0] cnt_a_raw, cnt_b_raw;
    wire          ovf_a_raw, ovf_b_raw, ack_a, ack_b;

    ro_counter #(.CW(CW)) u_cnt_a (
        .ro_clk(ro_clk_a), .clr(clr), .gate(gate),
        .count(cnt_a_raw), .ovf(ovf_a_raw), .gate_ack(ack_a));
    ro_counter #(.CW(CW)) u_cnt_b (
        .ro_clk(ro_clk_b), .clr(clr), .gate(gate_b),
        .count(cnt_b_raw), .ovf(ovf_b_raw), .gate_ack(ack_b));

    wire ack_a_s, ack_b_s;
    rt_sync #(.W(2)) u_ack_sync (.clk(clk), .rst_n(rst_n),
        .d({ack_a, ack_b}), .q({ack_a_s, ack_b_s}));

    // ------------------------------------------------ OBS_OUT = RO_A / 2^k
    reg [15:0] obs_div;
    always @(posedge ro_clk_a or negedge rst_n)
        if (!rst_n) obs_div <= 16'd0; else obs_div <= obs_div + 16'd1;
    wire [16:0] obs_taps = {obs_div, ro_clk_a};
    assign obs_out = obs_taps[obs_k];

    // ------------------------------------------------------------- TRNG
    wire trng_raw;
    generate
        if (N_D > 0) begin : g_trng
            assign trng_raw = ^ro_out[D_BASE +: N_D];
        end else begin : g_no_trng
            assign trng_raw = 1'b0;
        end
    endgenerate

    wire trng_s;
    rt_sync #(.W(1)) u_trng_sync (.clk(clk), .rst_n(rst_n), .d(trng_raw), .q(trng_s));

    reg [7:0] trng_divcnt;
    reg [6:0] trng_sh;
    reg [2:0] trng_n;
    wire      trng_run  = (st == S_RUN) && (mode_l == M_TRNG);
    wire      trng_tick = trng_run && (trng_divcnt == 8'd0);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            trng_divcnt <= 8'd0;
            trng_sh     <= 7'd0;
            trng_n      <= 3'd0;
            trng_data   <= 8'd0;
            trng_valid  <= 1'b0;
            trng_ovf    <= 1'b0;
            trng_bit    <= 1'b0;
        end else begin
            if (trng_pop) trng_valid <= 1'b0;
            if (!trng_run) begin
                trng_divcnt <= trng_div;
                trng_n      <= 3'd0;
                if (start && mode == M_TRNG) trng_ovf <= 1'b0;
            end else if (trng_tick) begin
                trng_divcnt <= trng_div;
                trng_bit    <= trng_s;
                trng_sh     <= {trng_sh[5:0], trng_s};
                trng_n      <= trng_n + 3'd1;
                if (trng_n == 3'd7) begin
                    trng_data  <= {trng_sh, trng_s};
                    trng_valid <= 1'b1;
                    if (trng_valid && !trng_pop) trng_ovf <= 1'b1;
                end
            end else begin
                trng_divcnt <= trng_divcnt - 8'd1;
            end
        end
    end

    // -------------------------------------------------------------- FSM
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            st      <= S_IDLE;
            tcnt    <= 16'd0;
            mode_l  <= 2'd0;
            sel_a_l <= {SELW{1'b0}};
            sel_b_l <= {SELW{1'b0}};
            en_a    <= 1'b0;
            en_b    <= 1'b0;
            en_trng <= 1'b0;
            clr     <= 1'b1;
            gate    <= 1'b0;
            busy    <= 1'b0;
            done    <= 1'b0;
            timeout <= 1'b0;
            count_a <= {CW{1'b0}};
            count_b <= {CW{1'b0}};
            ovf_a   <= 1'b0;
            ovf_b   <= 1'b0;
            puf_bit <= 1'b0;
        end else if (stop && st != S_IDLE) begin
            // abort / end of a continuous mode
            st      <= S_IDLE;
            en_a    <= 1'b0;
            en_b    <= 1'b0;
            en_trng <= 1'b0;
            gate    <= 1'b0;
            clr     <= 1'b1;
            busy    <= 1'b0;
        end else begin
            case (st)
            S_IDLE: begin
                clr <= 1'b1;
                if (start) begin
                    mode_l  <= mode;
                    sel_a_l <= sel_a;
                    sel_b_l <= sel_b;
                    busy    <= 1'b1;
                    done    <= 1'b0;
                    timeout <= 1'b0;
                    case (mode)
                    M_TRNG: begin en_trng <= 1'b1; st <= S_RUN; end
                    M_FREE: begin en_a    <= 1'b1; st <= S_RUN; end
                    default: begin tcnt <= 16'd2; st <= S_CLR; end
                    endcase
                end
            end
            S_CLR: begin
                if (tcnt == 16'd0) begin
                    clr  <= 1'b0;
                    en_a <= 1'b1;
                    en_b <= (mode_l == M_PAIR);
                    tcnt <= SETTLE - 1;
                    st   <= S_SETTLE;
                end else tcnt <= tcnt - 16'd1;
            end
            S_SETTLE: begin
                if (tcnt == 16'd0) begin
                    gate <= 1'b1;
                    tcnt <= (window == 16'd0) ? 16'd0 : window - 16'd1;
                    st   <= S_GATE;
                end else tcnt <= tcnt - 16'd1;
            end
            S_GATE: begin
                if (tcnt == 16'd0) begin
                    gate <= 1'b0;
                    tcnt <= 16'd1023;
                    st   <= S_DRAIN;
                end else tcnt <= tcnt - 16'd1;
            end
            S_DRAIN: begin
                if (tcnt <= 16'd1015 && !ack_a_s && !ack_b_s) begin
                    en_a <= 1'b0; en_b <= 1'b0; tcnt <= 16'd3; st <= S_DIS;
                end else if (tcnt == 16'd0) begin
                    timeout <= 1'b1;
                    en_a <= 1'b0; en_b <= 1'b0; tcnt <= 16'd3; st <= S_DIS;
                end else tcnt <= tcnt - 16'd1;
            end
            S_DIS: begin
                if (tcnt == 16'd0) st <= S_LATCH;
                else tcnt <= tcnt - 16'd1;
            end
            S_LATCH: begin
                count_a <= cnt_a_raw;
                count_b <= cnt_b_raw;
                ovf_a   <= ovf_a_raw;
                ovf_b   <= ovf_b_raw;
                puf_bit <= (cnt_a_raw > cnt_b_raw);
                done    <= 1'b1;
                busy    <= 1'b0;
                clr     <= 1'b1;
                st      <= S_IDLE;
            end
            S_RUN: ;  // leaves only via stop
            default: st <= S_IDLE;
            endcase
        end
    end
endmodule

`default_nettype wire
