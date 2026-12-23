/* Lamp inputs (TCAN-8): active low, 3-sample debounce, DataLogger_Lights bit order. Expected values worked out by hand. */
#include "lamp_inputs.h"

#include <stdio.h>

static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)

#define ALL_HIGH 0x0FFFu /* every pin pulled up: no lamp on */

int main(void)
{
	lamp_inputs_t s;

	/* Idle: all pins high stays off, forever. */
	lamp_inputs_init(&s);
	for (int i = 0; i < 5; i++) CHECK(lamp_inputs_update(&s, ALL_HIGH) == 0);

	/* OPT1 (bit 0) pin low: off after samples 1 and 2, on at sample 3. 0xFFE = 1111 1111 1110. */
	CHECK(lamp_inputs_update(&s, 0x0FFE) == 0);
	CHECK(lamp_inputs_update(&s, 0x0FFE) == 0);
	CHECK(lamp_inputs_update(&s, 0x0FFE) == 0x001);
	CHECK(lamp_inputs_lights(0x001) == 0x001);
	/* Release: stays on for 2 samples, off at the 3rd. */
	CHECK(lamp_inputs_update(&s, ALL_HIGH) == 0x001);
	CHECK(lamp_inputs_update(&s, ALL_HIGH) == 0x001);
	CHECK(lamp_inputs_update(&s, ALL_HIGH) == 0);

	/* A 2-sample glitch resets the count: low, low, high, low, low is still off; the 3rd low in a row turns on. */
	lamp_inputs_init(&s);
	lamp_inputs_update(&s, 0x0FFE); lamp_inputs_update(&s, 0x0FFE); lamp_inputs_update(&s, ALL_HIGH);
	CHECK(lamp_inputs_update(&s, 0x0FFE) == 0);
	CHECK(lamp_inputs_update(&s, 0x0FFE) == 0);
	CHECK(lamp_inputs_update(&s, 0x0FFE) == 0x001);

	/* Channels are independent: OPT3 (bit 2) low = 0xFFB; OPT9 (bit 8, charge) low = 0xEFF. Both low: 0xEFB. */
	lamp_inputs_init(&s);
	for (int i = 0; i < 3; i++) lamp_inputs_update(&s, 0x0EFB);
	CHECK(s.on == 0x104);
	CHECK(lamp_inputs_lights(s.on) == 0x104); /* byte 0 = 0x04 left turn, byte 1 = 0x01 charge, as in test_trackcan */

	/* OPT10 (bit 9, parking lights) low = 0xDFF: published. */
	lamp_inputs_init(&s);
	for (int i = 0; i < 3; i++) lamp_inputs_update(&s, 0x0DFF);
	CHECK(lamp_inputs_lights(s.on) == 0x200);

	/* Spare lamps OPT11-12 (bits 10-11) are tracked but not published; OPT12 low = 0x7FF. */
	lamp_inputs_init(&s);
	for (int i = 0; i < 3; i++) lamp_inputs_update(&s, 0x07FF);
	CHECK(s.on == 0x800);
	CHECK(lamp_inputs_lights(s.on) == 0);

	/* Every pin low: 12 lamps on, 10 published. */
	lamp_inputs_init(&s);
	for (int i = 0; i < 3; i++) lamp_inputs_update(&s, 0x0000);
	CHECK(s.on == 0x0FFF);
	CHECK(lamp_inputs_lights(s.on) == 0x03FF);

	/* Bits above 12 in the input word are ignored. */
	lamp_inputs_init(&s);
	for (int i = 0; i < 5; i++) CHECK(lamp_inputs_update(&s, 0xF000 | ALL_HIGH) == 0);
	for (int i = 0; i < 5; i++) lamp_inputs_update(&s, 0xF000);
	CHECK(s.on == 0x0FFF);

	puts(fails ? "lamp_inputs: FAILED" : "lamp_inputs: all passed");
	return fails != 0;
}
