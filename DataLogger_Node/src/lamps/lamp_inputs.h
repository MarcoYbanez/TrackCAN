/* Dash-lamp inputs of the Datalogger Rev B (TCAN-8): polarity, debounce and the DataLogger_Lights bit order. Pure logic, no hardware. */
#ifndef LAMP_INPUTS_H
#define LAMP_INPUTS_H

#include <stdint.h>

#define LAMP_COUNT 12u            /* OPT1..OPT12 */
#define LAMP_SAMPLE_MS 10u        /* the caller samples at this period */
#define LAMP_DEBOUNCE_SAMPLES 3u  /* a change must hold this many samples in a row (30 ms) to be accepted */
/* DataLogger_Lights (0x201) defines 10 inputs in bits 0-9 (can/trackcan.dbc). ASSUMED wiring: OPTn feeds bit n-1, so OPT10 is the
 * parking lights (dash dimming), OPT11-12 are spare and are not published. The owner has not fixed which lamp goes on which J5/J6 pin: change the mask/order here if it differs. */
#define LAMP_LIGHTS_MASK 0x03FFu

typedef struct {
	uint16_t on;                    /* debounced: bit n-1 set = OPTn lamp on */
	uint8_t run[LAMP_COUNT];        /* consecutive samples that disagree with `on` */
} lamp_inputs_t;

void lamp_inputs_init(lamp_inputs_t *s);

/* levels: bit n-1 = the raw Teensy pin of OPTn, 1 = high. The optocoupler output has a pull-up, so a lamp ON pulls the pin LOW.
 * Returns the debounced lamp-on mask (bit n-1 = OPTn). Bits above LAMP_COUNT are ignored. */
uint16_t lamp_inputs_update(lamp_inputs_t *s, uint16_t levels);

/* The DataLogger_Lights bit field for a lamp-on mask. */
static inline uint16_t lamp_inputs_lights(uint16_t on) { return on & LAMP_LIGHTS_MASK; }

/* Hardware side (src/lamps/lamp_gpio.c), the only part that touches pins: the raw levels of all 12 pins in one word, or a negative
 * errno if any pin could not be read. */
int lamp_hw_read_levels(uint16_t *levels);

#endif
