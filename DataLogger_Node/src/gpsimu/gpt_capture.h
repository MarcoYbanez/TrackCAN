/*******************************************************
 * @file gpt_capture.h
 * @brief GPT2 input capture for the GNSS PPS (capture channel 2, Teensy pin 40) and the IMU INT1 (capture channel 1, pin 15) (TCAN-44, TCAN-49).
 *        Register-level, but behind a register block POINTER: firmware passes the real GPT2 base, the host tests pass a struct in memory.
 *
 * The counter is clocked from the 24 MHz oscillator through the GPT's own 24 MHz prescaler (divide by 24), so CNT counts MICROSECONDS in a free-running
 * 32-bit register: it IS the producer clock of the schema (wraps at 2^32 us = 71.58 min), gi_us_diff and the time-sync code take it unchanged, and
 * the capture registers need no conversion. Resolution 1 us; the capture itself is synchronised to the counter clock with up to one clock of
 * uncertainty (RM 52.5, p.3019-3020), so +-1 us [doc], far below the 25 us tick of the IMU timestamp.
 *
 * Source: i.MX RT1060 Reference Manual Rev. 3, chapter 52 (local copy, not committed): memory map p.3023 (GPT2 base 401F_0000h), CR p.3024-3027, PR p.3027,
 * SR p.3028, IR p.3029, clock source sequence 52.6.1 p.3023. Pad mux (ALT8 on GPIO_AD_B1_03 = pin 15, GPIO_AD_B1_04 = pin 40): RM table 10-1 p.303.
 * NOTHING HERE HAS RUN ON THE CHIP.
 *
 * The ISR does the minimum: read the capture register, clear that flag, push the 32-bit value into a ring. A capture that arrives before the previous
 * one of the same channel was read overwrites it and cannot be detected (no overflow flag exists for capture): PPS is 1 Hz and INT1 at least 1.2 ms apart, so this cannot happen unless
 * interrupts are blocked for more than 1.2 ms [unverified: longest blocked section in this firmware not measured].
 *******************************************************/
#ifndef GPT_CAPTURE_H
#define GPT_CAPTURE_H

#include <stdbool.h>
#include <stdint.h>

#include "spsc_ring.h"

#define GPT2_BASE_ADDR 0x401F0000u /* RM p.3023 */

struct gpt_regs {
	volatile uint32_t CR;      /* 00h */
	volatile uint32_t PR;      /* 04h */
	volatile uint32_t SR;      /* 08h, write 1 to clear */
	volatile uint32_t IR;      /* 0Ch */
	volatile uint32_t OCR[3];  /* 10h..18h */
	volatile uint32_t ICR[2];  /* 1Ch, 20h: input capture 1 and 2 */
	volatile uint32_t CNT;     /* 24h */
};

/* CR (RM p.3025-3027) */
#define GPTC_CR_EN (1u << 0)
#define GPTC_CR_ENMOD (1u << 1) /* 1 = counter restarts from 0 when enabled */
#define GPTC_CR_DBGEN (1u << 2)
#define GPTC_CR_CLKSRC_24M (5u << 6) /* 101b: oscillator as reference clock (ipg_clk_24M) */
#define GPTC_CR_FRR (1u << 9)        /* free-run: the counter is not reset by a compare event */
#define GPTC_CR_EN_24M (1u << 10)
#define GPTC_CR_SWR (1u << 15)
#define GPTC_CR_IM1_RISING (1u << 16) /* 01b: capture on rising edge only */
#define GPTC_CR_IM2_RISING (1u << 18)
/* PR: PRESCALER 11..0 divides by value + 1 (1-4096), PRESCALER24M 15..12 divides the 24 MHz oscillator by value + 1 (1-16, a 4-bit field: 23 does NOT fit there,
 * verified in the NXP SDK header PERI_GPT.h). The two divide in series, so 24 MHz / 1 / 24 = 1 MHz is PRESCALER = 23, PRESCALER24M = 0. [unverified on hardware] */
#define GPTC_PR_DIV24 23u
/* SR (p.3028) and IR (p.3029) */
#define GPTC_SR_IF1 (1u << 3)
#define GPTC_SR_IF2 (1u << 4)
#define GPTC_SR_ALL 0x3Fu
#define GPTC_IR_IF1IE (1u << 3)
#define GPTC_IR_IF2IE (1u << 4)

struct gpt_capture {
	struct gpt_regs *r;
	struct spsc_ring *pps;  /* uint32_t capture values (us) of capture channel 2 */
	struct spsc_ring *imu;  /* uint32_t capture values (us) of capture channel 1 */
	uint32_t pps_edges, imu_edges; /* seen by the ISR, including those the ring dropped */
};

void gpt_capture_init(struct gpt_capture *c, struct gpt_regs *regs, struct spsc_ring *pps, struct spsc_ring *imu);
/* Start in three steps so the caller (not this file) waits for the software reset: begin_reset, then poll reset_done, then start. */
void gpt_capture_begin_reset(struct gpt_capture *c);
bool gpt_capture_reset_done(const struct gpt_capture *c);
void gpt_capture_start(struct gpt_capture *c);
void gpt_capture_isr(struct gpt_capture *c);
/* The producer clock now, in microseconds (CNT). */
uint32_t gpt_capture_now_us(const struct gpt_capture *c);

#endif /* GPT_CAPTURE_H */
