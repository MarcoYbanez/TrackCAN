/* Zephyr side of the lamp inputs: polls the 12 pins every LAMP_SAMPLE_MS and hands the debounced result to the CAN thread.
 * Not host-tested, not hardware-tested. */
#include "lamp_inputs.h"
#include "datalogger.h"

#include <zephyr/devicetree.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>

LOG_MODULE_REGISTER(lamps, LOG_LEVEL_INF);

#define LAMP_NODE DT_PATH(zephyr_user)
#define LAMP_SPEC(node, prop, idx) GPIO_DT_SPEC_GET_BY_IDX(node, prop, idx)

BUILD_ASSERT(DT_PROP_LEN(LAMP_NODE, lamp_gpios) == LAMP_COUNT, "lamp-gpios must list OPT1..OPT12");

static const struct gpio_dt_spec l_lamp[LAMP_COUNT] = {
	DT_FOREACH_PROP_ELEM_SEP(LAMP_NODE, lamp_gpios, LAMP_SPEC, (,))};

int lamp_hw_read_levels(uint16_t *levels)
{
	uint16_t v = 0;

	for (unsigned i = 0; i < LAMP_COUNT; i++) {
		int r = gpio_pin_get_raw(l_lamp[i].port, l_lamp[i].pin); /* the physical level; polarity is lamp_inputs.c's job */

		if (r < 0) {
			return r;
		}
		v |= (uint16_t)((r ? 1u : 0u) << i);
	}
	*levels = v;
	return 0;
}

static void lamp_thread(void *a, void *b, void *c)
{
	lamp_inputs_t st;
	int64_t next = k_uptime_get() + LAMP_SAMPLE_MS;

	(void)a;
	(void)b;
	(void)c;
	lamp_inputs_init(&st);
	for (unsigned i = 0; i < LAMP_COUNT; i++) {
		/* Input only, no internal pull: the 10k pull-up is on the board. These pins must never be outputs. */
		if (!gpio_is_ready_dt(&l_lamp[i]) || gpio_pin_configure_dt(&l_lamp[i], GPIO_INPUT) < 0) {
			LOG_ERR("lamp input OPT%u not usable, lamps not published", i + 1u);
			return;
		}
	}
	while (1) {
		uint16_t levels;

		if (lamp_hw_read_levels(&levels) == 0) {
			datalogger_can_set_lights(lamp_inputs_lights(lamp_inputs_update(&st, levels)));
		}
		k_sleep(K_TIMEOUT_ABS_MS(next));
		next += LAMP_SAMPLE_MS;
	}
}

K_THREAD_DEFINE(lamp_tid, 1024, lamp_thread, NULL, NULL, NULL, 10, 0, 0);
