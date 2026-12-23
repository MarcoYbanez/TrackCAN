/* Host render of the two 1280x480 layouts with the real LVGL software renderer, RGB565 (TCAN-76).
 * Writes one PPM per scenario, then a sweep that counts redrawn pixels. Not for the target.
 *   dash1280_render <output dir>   */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "common.h"

#define W 1280
#define H 480

static uint16_t l_fb[W * H];
static uint32_t l_px; /* pixels flushed since the last reset */

static void flush(lv_display_t *d, const lv_area_t *a, uint8_t *px)
{
    (void)px;
    l_px += (uint32_t)lv_area_get_size(a);
    lv_display_flush_ready(d);
}

static dash_snapshot_t normal(void)
{
    dash_snapshot_t s;

    memset(&s, 0, sizeof(s));
    s.display.oil_pressure_state = TCAN_RX_FRESH;
    s.display.analog_state = TCAN_RX_FRESH;
    s.display.lights_state = TCAN_RX_FRESH;
    s.display.gps_state = TCAN_RX_FRESH;
    s.display.gps_status = 3; /* Ok */
    s.display.ethanol_state = TCAN_RX_FRESH;
    s.display.oil_pressure_psi_x10 = 520;
    s.display.oil_temp_degf_x10 = 2050;
    s.display.coolant_temp_degf_x10 = 1860;
    s.display.fuel_level_pct_x10 = 640;
    s.display.ethanol_pct = 72;
    s.display.ethanol_signal_valid = true;
    s.rpm = 3400;
    s.speed_kmh_x100 = 10300;
    s.boost_psi_x10 = 64;
    s.battery_volts_x10 = 141;
    s.afr_x10 = 121;
    s.extra_valid = DASH_EXTRA_BOOST | DASH_EXTRA_BATTERY | DASH_EXTRA_AFR | DASH_EXTRA_ENGINE |
                    DASH_EXTRA_SPEED | DASH_EXTRA_CAN;
    s.can_state = DASH_CAN_HW_ACTIVE;
    return s;
}

/* A value that wraps loses its last digit and reads as a different number, so fail instead. */
static void check_no_wrap(lv_obj_t *o)
{
    if (lv_obj_check_type(o, &lv_label_class) && !strchr(lv_label_get_text(o), '\n') &&
        lv_obj_get_height(o) > lv_font_get_line_height(lv_obj_get_style_text_font(o, 0))) {
        fprintf(stderr, "label wraps: \"%s\"\n", lv_label_get_text(o));
        exit(1);
    }
    for (uint32_t i = 0; i < lv_obj_get_child_count(o); i++) {
        check_no_wrap(lv_obj_get_child(o, i));
    }
}

static void save(const char *dir, const char *layout, const char *name)
{
    char path[512];
    FILE *f;

    lv_refr_now(NULL);
    check_no_wrap(lv_screen_active());
    snprintf(path, sizeof(path), "%s/%s-%s.ppm", dir, layout, name);
    f = fopen(path, "wb");
    assert(f);
    fprintf(f, "P6\n%d %d\n255\n", W, H);
    for (int i = 0; i < W * H; i++) {
        uint16_t p = l_fb[i];
        int r = (p >> 11) & 31, g = (p >> 5) & 63, b = p & 31;

        fputc((r << 3) | (r >> 2), f);
        fputc((g << 2) | (g >> 4), f);
        fputc((b << 3) | (b >> 2), f);
    }
    fclose(f);
}

typedef void (*update_t)(const dash_snapshot_t *, bool, uint32_t);

static void scenarios(const char *dir, const char *layout, update_t update)
{
    dash_snapshot_t s = normal();
    uint32_t t = 0;

    update(&s, true, t);
    save(dir, layout, "normal");

    s.rpm = 8100;
    s.speed_kmh_x100 = 19000;
    s.boost_psi_x10 = 172;
    update(&s, true, t);
    save(dir, layout, "redline");

    /* Widest text each field can reasonably show, to check nothing clips. */
    s = normal();
    s.rpm = 9000;
    s.speed_kmh_x100 = 40000;
    s.boost_psi_x10 = -147;
    s.battery_volts_x10 = 188;
    s.afr_x10 = 220;
    s.display.ethanol_pct = 100;
    s.display.fuel_level_pct_x10 = 1000;
    s.display.coolant_temp_degf_x10 = 2880;
    s.display.oil_temp_degf_x10 = 3000;
    s.display.oil_pressure_psi_x10 = 1450;
    update(&s, true, t);
    save(dir, layout, "widest");

    /* Hot coolant and oil, low oil pressure box (not the full screen: rpm below is irrelevant since
     * the hold time has not passed), low fuel, check engine, ethanol fault. */
    s = normal();
    s.display.coolant_temp_degf_x10 = 2310;
    s.display.oil_temp_degf_x10 = 2440;
    s.display.oil_pressure_psi_x10 = 130;
    s.display.fuel_level_pct_x10 = 80;
    s.display.lights = 0x0001u | 0x0020u;
    s.display.ethanol_fault_code = 2;
    update(&s, true, t);
    save(dir, layout, "warnings");

    s = normal();
    s.display.ethanol_dac_warning = true;
    update(&s, true, t);
    save(dir, layout, "eth-degraded");
    s = normal();
    s.display.ethanol_state = TCAN_RX_STALE;
    update(&s, true, t);
    save(dir, layout, "eth-stale");

    s = normal();
    s.display.lights = 0x0084u; /* left turn, high beam */
    update(&s, true, t);
    save(dir, layout, "turn-highbeam");
    s = normal();
    s.display.gps_status = 2; /* NoFix */
    update(&s, true, t);
    save(dir, layout, "gps-searching");
    s = normal();
    s.display.lights = 0x0100u;
    s.battery_volts_x10 = 119;
    update(&s, true, t);
    save(dir, layout, "charge");
    s.display.lights = 0x01FFu; /* every lamp, with a three-digit speed beside the arrows */
    s.can_state = DASH_CAN_HW_PASSIVE;
    s.display.gps_status = 5; /* CommError */
    s.speed_kmh_x100 = 20600;
    update(&s, true, t);
    save(dir, layout, "all-lamps");

    /* No data: nothing is shown as normal. */
    memset(&s, 0, sizeof(s));
    update(&s, true, t);
    save(dir, layout, "no-data");

    s = normal();
    s.display.oil_pressure_psi_x10 = 60;
    update(&s, true, 10000);
    update(&s, true, 11200); /* held past DASH_OIL_CRIT_HOLD_MS */
    save(dir, layout, "low-oil-fullscreen");
    s = normal();
    update(&s, false, 12000);
    save(dir, layout, "link-lost");
    s.flags = DASH_FLAG_DEMO;
    update(&s, true, 0);
    save(dir, layout, "demo");
}

/* Redraw cost: a 0 to redline pull sampled at 20 Hz (main.c reads every 50 ms). */
static void cost(const char *layout, update_t update)
{
    dash_snapshot_t s = normal();
    uint64_t sum = 0;
    uint32_t worst = 0;
    int n = 200;

    update(&s, true, 0);
    lv_refr_now(NULL);
    for (int i = 0; i < n; i++) {
        s.rpm = (uint16_t)(1000 + i * 40);
        s.speed_kmh_x100 = (uint16_t)(3000 + i * 80);
        s.boost_psi_x10 = (int16_t)(i);
        l_px = 0;
        update(&s, true, (uint32_t)i * 50u);
        lv_refr_now(NULL);
        sum += l_px;
        worst = l_px > worst ? l_px : worst;
    }
    printf("%s: redrawn pixels per update: mean %u, worst %u (screen %u)\n", layout,
           (unsigned)(sum / n), (unsigned)worst, W * H);
}

static lv_display_t *l_disp;

static void mode(lv_display_render_mode_t m)
{
    lv_display_set_buffers(l_disp, l_fb, NULL, sizeof(l_fb), m);
}

static lv_obj_t *fresh_screen(void)
{
    lv_obj_t *s = lv_obj_create(NULL);

    lv_obj_remove_flag(s, LV_OBJ_FLAG_SCROLLABLE);
    lv_screen_load(s);
    return s;
}

static void mem(const char *layout, size_t before)
{
    lv_mem_monitor_t m;

    lv_mem_monitor(&m);
    printf("%s: LVGL heap used %u bytes\n", layout,
           (unsigned)(m.total_size - m.free_size - before));
}

static size_t used(void)
{
    lv_mem_monitor_t m;

    lv_mem_monitor(&m);
    return m.total_size - m.free_size;
}

int main(int argc, char **argv)
{
    const char *dir = argc > 1 ? argv[1] : ".";
    size_t base;

    /* The warning rules the pictures claim to show. */
    {
        vm_state_t st;
        vm_t vm;
        dash_snapshot_t s = normal();

        vm_init(&st);
        vm_update(&st, &vm, &s, true, 0);
        assert(!vm.coolant_warn && !vm.oil_t_warn && !vm.oil_p_warn && !vm.alert);
        s.display.coolant_temp_degf_x10 = 2200;
        s.display.oil_temp_degf_x10 = 2350;
        s.display.oil_pressure_psi_x10 = 149;
        vm_update(&st, &vm, &s, true, 0);
        assert(vm.coolant_warn && vm.oil_t_warn && vm.oil_p_warn && !vm.alert);
        s.display.lights = 0x0084u; /* left turn + high beam, as in test_logger_core.c */
        vm_update(&st, &vm, &s, true, 0);
        assert(vm.turn_l == DASH_LAMP_ACTIVE && vm.high_beam == DASH_LAMP_ACTIVE &&
               vm.turn_r == DASH_LAMP_NORMAL);
        assert(vm.lamp[LAMP_GPS] == DASH_LAMP_NORMAL);
        s.display.gps_status = 1;
        vm_update(&st, &vm, &s, true, 0);
        assert(vm.lamp[LAMP_GPS] == DASH_LAMP_ACTIVE && vm.gps_searching);
        s.display.gps_status = 0;
        vm_update(&st, &vm, &s, true, 0);
        assert(vm.lamp[LAMP_GPS] == DASH_LAMP_ACTIVE && !vm.gps_searching);
        s.display.gps_state = TCAN_RX_STALE;
        vm_update(&st, &vm, &s, true, 0);
        assert(vm.lamp[LAMP_GPS] == DASH_LAMP_NOT_LIT);
        s.display.lights = 0x0008u;
        vm_update(&st, &vm, &s, true, 0);
        assert(vm.turn_l == DASH_LAMP_NORMAL && vm.high_beam == DASH_LAMP_NORMAL &&
               vm.turn_r == DASH_LAMP_ACTIVE);
        memset(&s, 0, sizeof(s));
        vm_update(&st, &vm, &s, true, 0);
        assert(vm.turn_l == DASH_LAMP_NOT_LIT && vm.turn_r == DASH_LAMP_NOT_LIT &&
               vm.high_beam == DASH_LAMP_NOT_LIT);
        assert(!strcmp(vm.coolant, "--") && !strcmp(vm.speed, "--") && vm.rpm < 0);
        vm_update(&st, &vm, &s, false, 0);
        assert(vm.alert);
    }

    lv_init();
    l_disp = lv_display_create(W, H);
    lv_display_set_color_format(l_disp, LV_COLOR_FORMAT_RGB565);
    mode(LV_DISPLAY_RENDER_MODE_DIRECT);
    lv_display_set_flush_cb(l_disp, flush);

    base = used();
    dash1280_s2k_create(fresh_screen());
    mem("s2k", base);
    scenarios(dir, "s2k", dash1280_s2k_update);
    cost("s2k", dash1280_s2k_update);

    base = used();
    dash1280_blue_create(fresh_screen());
    mem("blue", base);
    scenarios(dir, "blue", dash1280_blue_update);
    cost("blue", dash1280_blue_update);

    /* What the app gets from this build. */
    dash1280_create(fresh_screen());
    {
        dash_snapshot_t s = normal();

        /* The dash's own failures, raised by m7/src/main.c. */
        dash1280_alert("REFLASH\nBOTH CORES");
        assert(dash1280_alert_on());
        save(dir, "selected", "reflash");
        dash1280_alert("WATCHDOG\nFAILED");
        save(dir, "selected", "watchdog");
        dash1280_update(&s, true, 0);
        assert(!dash1280_alert_on());
        save(dir, "selected", "normal");
    }
    return 0;
}
