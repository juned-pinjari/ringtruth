// ro_models.v -- behavioural ring-oscillator models (SIMULATION ONLY).
// Placeholder periods; update after SPICE characterisation.
//
// Each wrapper has the same ports as the hard macro it stands in for.
// Half-periods are placeholders until SPICE results exist; the testbench
// reads the actual per-instance value (u_m.half) through hierarchy.
`timescale 1ns/1ps

module rt_ro_model #(
    parameter real HALF_NS = 20.0,  // nominal half period
    parameter real VAR     = 0.0,   // static mismatch, +/- fraction (uniform)
    parameter real JIT_NS  = 0.0    // per-half-cycle jitter, +/- ns (uniform)
) (
    input  wire en,
    output reg  out
);
    real half;
    real d;
    initial begin
        out  = 1'b0;
        half = HALF_NS * (1.0 + VAR * ((($random & 32'h7fffffff) % 2001) - 1000.0) / 1000.0);
    end
    always begin
        wait (en === 1'b1);
        while (en === 1'b1) begin
            d = half + JIT_NS * ((($random & 32'h7fffffff) % 2001) - 1000.0) / 1000.0;
            #(d);
            if (en === 1'b1) out = ~out;
        end
        out = 1'b0;
    end
endmodule

module rt_ro_a0 (input wire en, output wire out);
    rt_ro_model #(.HALF_NS(18.0), .VAR(0.0), .JIT_NS(0.0)) u_m (.en(en), .out(out));
endmodule

module rt_ro_a1 (input wire en, output wire out);
    rt_ro_model #(.HALF_NS(14.5), .VAR(0.0), .JIT_NS(0.0)) u_m (.en(en), .out(out));
endmodule

module rt_ro_a2 (input wire en, output wire out);
    rt_ro_model #(.HALF_NS(22.0), .VAR(0.0), .JIT_NS(0.0)) u_m (.en(en), .out(out));
endmodule

module rt_ro_a3 (input wire en, output wire out);
    rt_ro_model #(.HALF_NS(31.0), .VAR(0.0), .JIT_NS(0.0)) u_m (.en(en), .out(out));
endmodule

module rt_ro_a4 (input wire en, output wire out);
    rt_ro_model #(.HALF_NS(26.0), .VAR(0.0), .JIT_NS(0.0)) u_m (.en(en), .out(out));
endmodule

module rt_ro_a5 (input wire en, output wire out);
    rt_ro_model #(.HALF_NS(40.0), .VAR(0.0), .JIT_NS(0.0)) u_m (.en(en), .out(out));
endmodule

module rt_ro_a6 (input wire en, output wire out);
    rt_ro_model #(.HALF_NS(35.0), .VAR(0.0), .JIT_NS(0.0)) u_m (.en(en), .out(out));
endmodule

module rt_ro_a7 (input wire en, output wire out);
    rt_ro_model #(.HALF_NS(24.0), .VAR(0.0), .JIT_NS(0.0)) u_m (.en(en), .out(out));
endmodule

module rt_ro_b0 (input wire en, output wire out);
    rt_ro_model #(.HALF_NS(45.0), .VAR(0.0), .JIT_NS(0.0)) u_m (.en(en), .out(out));
endmodule

module rt_ro_b1 (input wire en, output wire out);
    rt_ro_model #(.HALF_NS(52.0), .VAR(0.0), .JIT_NS(0.0)) u_m (.en(en), .out(out));
endmodule

module rt_ro_b2 (input wire en, output wire out);
    rt_ro_model #(.HALF_NS(38.0), .VAR(0.0), .JIT_NS(0.0)) u_m (.en(en), .out(out));
endmodule

module rt_ro_b3 (input wire en, output wire out);
    rt_ro_model #(.HALF_NS(60.0), .VAR(0.0), .JIT_NS(0.0)) u_m (.en(en), .out(out));
endmodule

module rt_ro_b4 (input wire en, output wire out);
    rt_ro_model #(.HALF_NS(48.0), .VAR(0.0), .JIT_NS(0.0)) u_m (.en(en), .out(out));
endmodule

module rt_ro_b5 (input wire en, output wire out);
    rt_ro_model #(.HALF_NS(41.0), .VAR(0.0), .JIT_NS(0.0)) u_m (.en(en), .out(out));
endmodule

module rt_ro_b6 (input wire en, output wire out);
    rt_ro_model #(.HALF_NS(55.0), .VAR(0.0), .JIT_NS(0.0)) u_m (.en(en), .out(out));
endmodule

module rt_ro_b7 (input wire en, output wire out);
    rt_ro_model #(.HALF_NS(66.0), .VAR(0.0), .JIT_NS(0.0)) u_m (.en(en), .out(out));
endmodule

module rt_ro_puf (input wire en, output wire out);
    rt_ro_model #(.HALF_NS(20.0), .VAR(0.02), .JIT_NS(0.0)) u_m (.en(en), .out(out));
endmodule

module rt_ro_trng0 (input wire en, output wire out);
    rt_ro_model #(.HALF_NS(17.0), .VAR(0.0), .JIT_NS(0.8)) u_m (.en(en), .out(out));
endmodule

module rt_ro_trng1 (input wire en, output wire out);
    rt_ro_model #(.HALF_NS(19.0), .VAR(0.0), .JIT_NS(0.8)) u_m (.en(en), .out(out));
endmodule

module rt_ro_trng2 (input wire en, output wire out);
    rt_ro_model #(.HALF_NS(23.0), .VAR(0.0), .JIT_NS(0.8)) u_m (.en(en), .out(out));
endmodule

module rt_ro_trng3 (input wire en, output wire out);
    rt_ro_model #(.HALF_NS(29.0), .VAR(0.0), .JIT_NS(0.8)) u_m (.en(en), .out(out));
endmodule
