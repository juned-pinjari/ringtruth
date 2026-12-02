// Measurement engine (REF_CLK domain).
//
// Modes:  0 SINGLE  count RO sel_a for WINDOW cycles
//         1 PAIR    count sel_a and sel_b together, puf_bit = A > B
//         2 TRNG    sample XOR of the TRNG ROs until STOP
//         3 FREE    keep RO sel_a running (for OBS_OUT) until STOP
//
// SINGLE/PAIR: IDLE -> CLR -> SETTLE -> GATE -> DRAIN -> DIS -> IDLE
// Counts are read straight from the RO-side counters; they are static
// once the RO is stopped. f_RO = 4 * count * f_REF / WINDOW
`timescale 1ns/1ps
`default_nettype none

module meas_engine #(
    parameter integer N_RO   = 84,
    parameter integer SELW   = 7,
    parameter integer D_BASE = 80,
    parameter integer N_D    = 4,
    parameter integer CW     = 20,
    parameter integer PAIR   = 1,    // build counter B (PUF pair mode)
    parameter integer SETTLE = 16
) (
    input  wire            clk,
    input  wire            rst_n,

    input  wire            start,
    input  wire            stop,
    input  wire [1:0]      mode,
    input  wire [SELW-1:0] sel_a,
    input  wire [SELW-1:0] sel_b,
    input  wire [15:0]     window,
    input  wire [7:0]      trng_div,
    input  wire [2:0]      obs_k,
    input  wire            trng_pop,

    output reg             busy,
    output reg             done,
    output reg             timeout,
    output wire [CW-1:0]   count_a,
    output wire [CW-1:0]   count_b,
    output wire            ovf_a,
    output wire            ovf_b,
    output wire            puf_bit,
    output wire [7:0]      trng_data,
    output wire            trng_valid,
    output wire            trng_ovf,
    output wire            trng_bit,

    output reg  [N_RO-1:0] ro_en,
    input  wire [N_RO-1:0] ro_out,
    output wire            obs_out
);
    localparam [1:0] M_SINGLE = 2'd0, M_PAIR = 2'd1, M_TRNG = 2'd2, M_FREE = 2'd3;

    localparam [2:0] S_IDLE  = 3'd0, S_CLR = 3'd1, S_SETTLE = 3'd2, S_GATE = 3'd3,
                     S_DRAIN = 3'd4, S_DIS = 3'd5, S_RUN    = 3'd7;

    reg [2:0]      st;
    reg [15:0]     tcnt;
    reg [1:0]      mode_l;
    reg [SELW-1:0] sel_a_l, sel_b_l;
    reg            en_a, en_b, en_trng;
    reg            clr;
    reg            gate;
    wire           gate_b = gate && (mode_l == M_PAIR);

    // RO enables. sel_*_l only changes while all enables are low, so no glitches.
    integer i;
    always @(*) begin
        for (i = 0; i < N_RO; i = i + 1)
            ro_en[i] = (en_a && (sel_a_l == i)) ||
                       (en_b && (sel_b_l == i)) ||
                       (en_trng && (i >= D_BASE) && (i < D_BASE + N_D));
    end

    // Counters
    wire ro_clk_a = (sel_a_l < N_RO) ? ro_out[sel_a_l] : 1'b0;
    wire ro_clk_b = (sel_b_l < N_RO) ? ro_out[sel_b_l] : 1'b0;

    wire ack_a, ack_b, ack_a_s, ack_b_s;

    ro_counter #(.CW(CW)) u_cnt_a (
        .ro_clk(ro_clk_a), .clr(clr), .gate(gate),
        .count(count_a), .ovf(ovf_a), .gate_ack(ack_a));

    generate
        if (PAIR) begin : g_cnt_b
            ro_counter #(.CW(CW)) u_cnt_b (
                .ro_clk(ro_clk_b), .clr(clr), .gate(gate_b),
                .count(count_b), .ovf(ovf_b), .gate_ack(ack_b));
            rt_sync u_ack_b_sync (.clk(clk), .rst_n(rst_n), .d(ack_b), .q(ack_b_s));
        end else begin : g_no_cnt_b
            assign count_b = {CW{1'b0}};
            assign ovf_b   = 1'b0;
            assign ack_b   = 1'b0;
            assign ack_b_s = 1'b0;
        end
    endgenerate

    assign puf_bit = (count_a > count_b);

    rt_sync u_ack_a_sync (.clk(clk), .rst_n(rst_n), .d(ack_a), .q(ack_a_s));

    // OBS_OUT = RO A divided by 2^obs_k
    reg [6:0] obs_div;
    always @(posedge ro_clk_a or negedge rst_n)
        if (!rst_n) obs_div <= 7'd0;
        else        obs_div <= obs_div + 7'd1;

    wire [7:0] obs_taps = {obs_div, ro_clk_a};
    assign obs_out = obs_taps[obs_k];

    // TRNG: sample the XOR of the TRNG ROs every trng_div+1 cycles.
    wire trng_run = (st == S_RUN) && (mode_l == M_TRNG);

    generate
        if (N_D > 0) begin : g_trng
            wire       trng_s;
            reg  [7:0] divcnt;
            reg  [6:0] sh;
            reg  [2:0] n;
            reg  [7:0] data_r;
            reg        valid_r, ovf_r, bit_r;
            wire       tick = trng_run && (divcnt == 8'd0);

            rt_sync u_sync (.clk(clk), .rst_n(rst_n),
                            .d(^ro_out[D_BASE +: N_D]), .q(trng_s));

            always @(posedge clk or negedge rst_n) begin
                if (!rst_n) begin
                    divcnt  <= 8'd0;
                    sh      <= 7'd0;
                    n       <= 3'd0;
                    data_r  <= 8'd0;
                    valid_r <= 1'b0;
                    ovf_r   <= 1'b0;
                    bit_r   <= 1'b0;
                end else begin
                    if (trng_pop)
                        valid_r <= 1'b0;

                    if (!trng_run) begin
                        divcnt <= trng_div;
                        n      <= 3'd0;
                        if (start && mode == M_TRNG)
                            ovf_r <= 1'b0;
                    end else if (tick) begin
                        divcnt <= trng_div;
                        bit_r  <= trng_s;
                        sh     <= {sh[5:0], trng_s};
                        n      <= n + 3'd1;
                        if (n == 3'd7) begin
                            data_r  <= {sh, trng_s};
                            valid_r <= 1'b1;
                            if (valid_r && !trng_pop)
                                ovf_r <= 1'b1;
                        end
                    end else begin
                        divcnt <= divcnt - 8'd1;
                    end
                end
            end

            assign trng_data  = data_r;
            assign trng_valid = valid_r;
            assign trng_ovf   = ovf_r;
            assign trng_bit   = bit_r;
        end else begin : g_no_trng
            assign trng_data  = 8'd0;
            assign trng_valid = 1'b0;
            assign trng_ovf   = 1'b0;
            assign trng_bit   = 1'b0;
        end
    endgenerate

    // Control FSM
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            st      <= S_IDLE;
            tcnt    <= 16'd0;
            mode_l  <= M_SINGLE;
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
        end else if (stop && st != S_IDLE) begin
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
                if (start) begin
                    mode_l  <= mode;
                    sel_a_l <= sel_a;
                    sel_b_l <= sel_b;
                    busy    <= 1'b1;
                    done    <= 1'b0;
                    timeout <= 1'b0;
                    case (mode)
                    M_TRNG:  begin en_trng <= 1'b1; st <= S_RUN; end
                    M_FREE:  begin en_a    <= 1'b1; st <= S_RUN; end
                    default: begin tcnt <= 16'd2; clr <= 1'b1; st <= S_CLR; end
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
                end else begin
                    tcnt <= tcnt - 16'd1;
                end
            end

            S_SETTLE: begin
                if (tcnt == 16'd0) begin
                    gate <= 1'b1;
                    tcnt <= (window == 16'd0) ? 16'd0 : window - 16'd1;
                    st   <= S_GATE;
                end else begin
                    tcnt <= tcnt - 16'd1;
                end
            end

            S_GATE: begin
                if (tcnt == 16'd0) begin
                    gate <= 1'b0;
                    tcnt <= 16'd1023;
                    st   <= S_DRAIN;
                end else begin
                    tcnt <= tcnt - 16'd1;
                end
            end

            // Wait (min 8 cycles) until both counters have seen the gate close.
            S_DRAIN: begin
                if (tcnt <= 16'd1015 && !ack_a_s && !ack_b_s) begin
                    en_a <= 1'b0;
                    en_b <= 1'b0;
                    tcnt <= 16'd3;
                    st   <= S_DIS;
                end else if (tcnt == 16'd0) begin
                    timeout <= 1'b1;
                    en_a    <= 1'b0;
                    en_b    <= 1'b0;
                    tcnt    <= 16'd3;
                    st      <= S_DIS;
                end else begin
                    tcnt <= tcnt - 16'd1;
                end
            end

            S_DIS: begin
                if (tcnt == 16'd0) begin
                    done <= 1'b1;
                    busy <= 1'b0;
                    st   <= S_IDLE;
                end else begin
                    tcnt <= tcnt - 16'd1;
                end
            end

            S_RUN: ;  // exits on stop

            default: st <= S_IDLE;
            endcase
        end
    end
endmodule

`default_nettype wire
