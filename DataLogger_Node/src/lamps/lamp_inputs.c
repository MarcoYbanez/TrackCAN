#include "lamp_inputs.h"

#include <string.h>

void lamp_inputs_init(lamp_inputs_t *s)
{
	memset(s, 0, sizeof(*s));
}

uint16_t lamp_inputs_update(lamp_inputs_t *s, uint16_t levels)
{
	/* Active low: pin low = lamp on. */
	uint16_t now = (uint16_t)(~levels) & ((1u << LAMP_COUNT) - 1u);

	for (unsigned i = 0; i < LAMP_COUNT; i++) {
		uint16_t bit = (uint16_t)(1u << i);

		if ((now & bit) == (s->on & bit)) {
			s->run[i] = 0;
		} else if (++s->run[i] >= LAMP_DEBOUNCE_SAMPLES) {
			s->on ^= bit;
			s->run[i] = 0;
		}
	}
	return s->on;
}
