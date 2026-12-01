// spi_slave.v -- SPI mode-0 slave, oversampled in the REF_CLK domain.
//
// Frame (CS_N low, MSB first):
//   byte 0 : {RW, ADDR[6:0]}   RW = 1 write, 0 read
//   byte 1+: data. Address auto-increments after every data byte, so a
//            burst read/write keeps going for as long as CS_N stays low.
//
// Requirement: SCLK high and low phases each >= 3 clk cycles
// (i.e. f_SCLK <= f_REF / 8). All inputs pass through 2-flop syncs.
`timescale 1ns/1ps
`default_nettype none

module spi_slave (
    input  wire       clk,
    input  wire       rst_n,
    // pins
    input  wire       sclk,
    input  wire       cs_n,
    input  wire       mosi,
    output wire       miso,
    // register-file side
    output reg        wr_en,     // 1-cycle pulse
    output reg  [6:0] wr_addr,
    output reg  [7:0] wr_data,
    output reg        rd_en,     // 1-cycle pulse when rd_data@rd_addr is captured
    output wire [6:0] rd_addr,
    input  wire [7:0] rd_data    // combinational read of rd_addr
);
    wire sclk_s, cs_n_s, mosi_s;
    rt_sync #(.W(3), .RST_VAL(3'b010)) u_sync (
        .clk(clk), .rst_n(rst_n),
        .d({sclk, cs_n, mosi}), .q({sclk_s, cs_n_s, mosi_s})
    );

    reg sclk_d;
    always @(posedge clk or negedge rst_n)
        if (!rst_n) sclk_d <= 1'b0; else sclk_d <= sclk_s;
    wire rise = sclk_s & ~sclk_d;
    wire fall = ~sclk_s & sclk_d;

    reg [2:0] bitcnt;
    reg [6:0] sh_in;
    reg       data_phase;
    reg       rw;
    reg [6:0] addr;
    reg [7:0] tx;
    reg       load_pend;
    reg       just_loaded;

    assign rd_addr = addr;
    assign miso    = tx[7];

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            bitcnt      <= 3'd0;
            sh_in       <= 7'd0;
            data_phase  <= 1'b0;
            rw          <= 1'b0;
            addr        <= 7'd0;
            tx          <= 8'd0;
            load_pend   <= 1'b0;
            just_loaded <= 1'b0;
            wr_en       <= 1'b0;
            wr_addr     <= 7'd0;
            wr_data     <= 8'd0;
            rd_en       <= 1'b0;
        end else begin
            wr_en <= 1'b0;
            rd_en <= 1'b0;
            if (cs_n_s) begin
                bitcnt      <= 3'd0;
                data_phase  <= 1'b0;
                load_pend   <= 1'b0;
                just_loaded <= 1'b0;
                tx          <= 8'd0;
            end else begin
                // load read data one cycle after the address is known
                if (load_pend) begin
                    tx          <= rd_data;
                    rd_en       <= 1'b1;
                    load_pend   <= 1'b0;
                    just_loaded <= 1'b1;
                end
                if (rise) begin
                    sh_in  <= {sh_in[5:0], mosi_s};
                    bitcnt <= bitcnt + 3'd1;
                    if (bitcnt == 3'd7) begin
                        if (!data_phase) begin
                            rw         <= sh_in[6];
                            addr       <= {sh_in[5:0], mosi_s};
                            data_phase <= 1'b1;
                            if (!sh_in[6]) load_pend <= 1'b1;
                        end else begin
                            if (rw) begin
                                wr_en   <= 1'b1;
                                wr_addr <= addr;
                                wr_data <= {sh_in, mosi_s};
                            end else begin
                                load_pend <= 1'b1;
                            end
                            addr <= addr + 7'd1;
                        end
                    end
                end
                // shift out on falling edges (mode 0); skip the fall that
                // directly follows a load, since tx[7] is already valid.
                if (fall && data_phase && !load_pend) begin
                    if (just_loaded) just_loaded <= 1'b0;
                    else             tx <= {tx[6:0], 1'b0};
                end
            end
        end
    end
endmodule

`default_nettype wire
