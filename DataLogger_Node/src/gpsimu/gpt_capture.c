#include "gpt_capture.h"

void gpt_capture_init(struct gpt_capture *c, struct gpt_regs *regs, struct spsc_ring *pps, struct spsc_ring *imu)
{
	c->r = regs;
	c->pps = pps;
	c->imu = imu;
	c->pps_edges = 0;
	c->imu_edges = 0;
}

void gpt_capture_begin_reset(struct gpt_capture *c)
{
	/* RM 52.6.1 steps 1-4: disable, no interrupts, no output compare, no capture. SWR then resets the other registers, CLKSRC included (p.3025). */
	c->r->CR = 0u;
	c->r->IR = 0u;
	c->r->CR = GPTC_CR_SWR;
}

bool gpt_capture_reset_done(const struct gpt_capture *c)
{
	return (c->r->CR & GPTC_CR_SWR) == 0u;
}

void gpt_capture_start(struct gpt_capture *c)
{
	uint32_t cr = GPTC_CR_EN_24M | GPTC_CR_CLKSRC_24M | GPTC_CR_FRR | GPTC_CR_ENMOD | GPTC_CR_DBGEN | GPTC_CR_IM1_RISING | GPTC_CR_IM2_RISING;

	c->r->SR = GPTC_SR_ALL; /* step 7 */
	c->r->PR = GPTC_PR_24M_DIV24;
	c->r->CR = cr; /* clock and capture modes while EN = 0 ... */
	c->r->CR = cr | GPTC_CR_EN; /* ... then enable (step 9); ENMOD restarts the counter at 0 */
	c->r->IR = GPTC_IR_IF1IE | GPTC_IR_IF2IE; /* step 10 */
}

void gpt_capture_isr(struct gpt_capture *c)
{
	uint32_t sr = c->r->SR;

	if ((sr & GPTC_SR_IF2) != 0u) {
		uint32_t t = c->r->ICR[1];

		c->r->SR = GPTC_SR_IF2;
		c->pps_edges++;
		(void)spsc_push(c->pps, &t); /* a full ring is counted by the ring itself */
	}
	if ((sr & GPTC_SR_IF1) != 0u) {
		uint32_t t = c->r->ICR[0];

		c->r->SR = GPTC_SR_IF1;
		c->imu_edges++;
		(void)spsc_push(c->imu, &t);
	}
}

uint32_t gpt_capture_now_us(const struct gpt_capture *c)
{
	return c->r->CNT;
}
