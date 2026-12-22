/* Host render of the REAL lamp code (dash_eth_lamp.c) on top of the real SquareLine screen (TCAN-73).
 * Software renderer into a RAM framebuffer, no window. Writes one PPM per state. Not for the target.
 *   lamp_render <output dir> */
#include <stdio.h>

#include "dash_eth_lamp.h"
#include "ui.h"

#define W 480
#define H 272

static uint16_t l_fb[W * H];

static void flush(lv_display_t *d, const lv_area_t *a, uint8_t *px)
{
    (void)a;
    (void)px;
    lv_display_flush_ready(d);
}

static void user(lv_obj_t *o, lv_state_t s)
{
    lv_obj_remove_state(o, LV_STATE_USER_1 | LV_STATE_USER_2);
    lv_obj_add_state(o, s);
    lv_obj_remove_flag(o, LV_OBJ_FLAG_HIDDEN);
}

static void snap(const char *dir, const char *name, lv_obj_t *lamp, dash_eth_state_t st, uint32_t t)
{
    char path[512];
    FILE *f;

    dash_eth_lamp_show(lamp, st, t);
    lv_refr_now(NULL);
    snprintf(path, sizeof(path), "%s/%s.ppm", dir, name);
    f = fopen(path, "wb");
    if (f == NULL) {
        perror(path);
        return;
    }
    fprintf(f, "P6\n%d %d\n255\n", W, H);
    for (int i = 0; i < W * H; i++) {
        uint16_t p = l_fb[i]; /* RGB565 to 8 bit, low bits replicated */
        int r = (p >> 11) & 31, g = (p >> 5) & 63, b = p & 31;

        fputc((r << 3) | (r >> 2), f);
        fputc((g << 2) | (g >> 4), f);
        fputc((b << 3) | (b >> 2), f);
    }
    fclose(f);
}

int main(int argc, char **argv)
{
    const char *dir = argc > 1 ? argv[1] : ".";
    lv_display_t *d;
    lv_obj_t *lamp;

    lv_init();
    d = lv_display_create(W, H);
    lv_display_set_color_format(d, LV_COLOR_FORMAT_RGB565);
    lv_display_set_buffers(d, l_fb, NULL, sizeof(l_fb), LV_DISPLAY_RENDER_MODE_DIRECT);
    lv_display_set_flush_cb(d, flush);
    ui_init();
    /* The other lamps as a healthy live car shows them (main.c): the CAN-sourced ones cyan, the rest dim. */
    user(ui_CEL_REG, LV_STATE_USER_1);
    user(ui_OIL_REG, LV_STATE_USER_1);
    user(ui_BAT_REG, LV_STATE_USER_1);
    user(ui_CAN_REG, LV_STATE_USER_1);
    lamp = dash_eth_lamp_create(ui_Screen1, 169, 74);
    if (lamp == NULL) {
        return 1;
    }
    snap(dir, "no_data", lamp, DASH_ETH_NO_DATA, 0);
    snap(dir, "normal", lamp, DASH_ETH_NORMAL, 0);
    snap(dir, "degraded", lamp, DASH_ETH_DEGRADED, 0);
    snap(dir, "fault", lamp, DASH_ETH_FAULT, 0);
    snap(dir, "stale_on", lamp, DASH_ETH_STALE, 0);
    snap(dir, "stale_off", lamp, DASH_ETH_STALE, 512);
    return 0;
}
