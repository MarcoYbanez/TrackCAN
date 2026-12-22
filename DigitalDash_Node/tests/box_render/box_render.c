/* Host render of the REAL ethanol box code (dash_eth_box.c) on top of the real SquareLine screen (TCAN-73).
 * Software renderer into a RAM framebuffer, no window. Writes one PPM per state. Not for the target.
 *   box_render <output dir> */
#include <stdio.h>

#include "dash_eth_box.h"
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

static void snap(const char *dir, const char *name, const char *text, dash_eth_state_t st, uint32_t t)
{
    char path[512];
    FILE *f;

    lv_label_set_text(ui_Ethanol, text);
    dash_eth_box_show(ui_Ethanol_Overlay, st, t);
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

    lv_init();
    d = lv_display_create(W, H);
    lv_display_set_color_format(d, LV_COLOR_FORMAT_RGB565);
    lv_display_set_buffers(d, l_fb, NULL, sizeof(l_fb), LV_DISPLAY_RENDER_MODE_DIRECT);
    lv_display_set_flush_cb(d, flush);
    ui_init();
    /* main.c ui_build(): the tile overlays go just above the background, under every label. */
    {
        lv_obj_t *const ov[] = {ui_Oil_Pressure_Overlay, ui_Oil_Temp_Overlay, ui_AFR_Overlay, ui_Ethanol_Overlay,
                                ui_Battery_Overlay, ui_Fuel_Overlay, ui_Coolant_Overlay};

        for (unsigned i = 0; i < sizeof(ov) / sizeof(ov[0]); i++) {
            lv_obj_move_to_index(ov[i], 1);
        }
    }
    snap(dir, "no_data", "--", DASH_ETH_NO_DATA, 0);
    snap(dir, "normal", "E85", DASH_ETH_NORMAL, 0);
    snap(dir, "degraded", "E85", DASH_ETH_DEGRADED, 0);
    snap(dir, "fault", "E85", DASH_ETH_FAULT, 0);
    snap(dir, "fault_off", "E85", DASH_ETH_FAULT, 512);
    snap(dir, "stale_on", "--", DASH_ETH_STALE, 0);
    snap(dir, "stale_off", "--", DASH_ETH_STALE, 512);
    return 0;
}
