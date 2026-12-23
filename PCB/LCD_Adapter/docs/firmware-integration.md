# TCAN-33 firmware integration requirements (Discovery M7, Zephyr)

Requirements for driving the ET088BA01-GL through the adapter. Implemented in `DigitalDash_Node/m7`
(TCAN-80), not run on hardware: `panel_1280x480.overlay` (timing), `panel_adapter.overlay` (pins),
`src/panel_power.c` (power-up, dimming from the parking lights, TCAN-83) and `src/panel_speed_test.c` (F0). Not implemented: the power-down sequence and F1. Sources: design-notes.md (S1 panel, S4 STM32H745, S11 Zephyr board files).

## Pins (all on the Discovery LCD connector, now the flex)

| MCU pin | U33 pin | Adapter function | Direction / idle state |
|---|---|---|---|
| PG2 | 38 | PANEL_PWR_EN: panel 3.3 V load switch (U4 ON) | output, low = off; adapter has a 100k pull-down |
| PB12 | 37 | panel RESET (via U5), active low | output, low = reset; adapter 100k pull-down |
| PD7 | 31 | panel STBYB (via U5), low = standby | output; Discovery R142 4k7 pull-down |
| PD12 | 39 | TIM4_CH1 (AF2) backlight PWM, **inverted** (Q1) | PWM; idle HIGH = backlight off (adapter 100k pull-up) |
| PD13 | 40 | BL_FAULT_N: TPS61194 FAULT, open drain | input, adapter 10k pull-up; low = LED fault |
| PK0 | (none) | Discovery's own STLD40D backlight boost enable | **must be held low** (its load is gone) |
| LTDC | 5-30, 32-34 | RGB888 + HS/VS/DE/CLK into the serializer | unchanged pinmux |

## Devicetree overlay (M7)

```dts
/* I2C4 (PD12/PD13) and the FT5336 touch driver must go: the touch driver toggles PB12, now the panel RESET. */
&i2c4 { status = "disabled"; };

/* PLL3: HSE 25 MHz / 5 = 5 MHz (2-16 MHz OK) x 81 = 405 MHz VCO (192-960 OK) / 10 = 40.5 MHz pixel clock.
 * Check that nothing else uses PLL3 P/Q (both become 202.5 MHz). */
&pll3 { div-m = <5>; mul-n = <81>; div-p = <2>; div-q = <2>; div-r = <10>; };

&ltdc {
	/delete-property/ disp-on-gpios;   /* the application sequences PD7 (STBYB) itself */
	/delete-property/ bl-ctrl-gpios;   /* PK0 is the Discovery's own backlight: held low by the hog below */
	width = <1280>;
	height = <480>;
	/* Panel-side (LTDC output) format: 24-bit into the serializer. The Zephyr driver only accepts RGB_888
	 * here (#error otherwise); the frame buffer is RGB565 via CONFIG_STM32_LTDC_RGB565. */
	pixel-format = <PANEL_PIXEL_FORMAT_RGB_888>;
	display-timings {
		compatible = "zephyr,panel-timing";
		/* Panel S1 p10: Th = 1346, Tv = 502, 40.5 MHz -> 59.94 Hz. The split of sync/porch is not given by
		 * the panel (LVDS panels use DE); these values only have to add up. */
		hsync-len = <8>;  hback-porch = <30>; hfront-porch = <28>;
		vsync-len = <2>;  vback-porch = <10>; vfront-porch = <10>;
		de-active = <0>;      /* RM0399 Rev 5 33.7.5: LTDC_GCR.DEPOL is "NOT data enable polarity", 0 = nDE active
		                       * low, i.e. DE HIGH during active video, as the serializer/panel need. Do not use 1. */
		pixelclk-active = <0>; /* same as the working 4.3" config; serializer samples on the rising edge
		                        * (CLKSEL high). Confirm on the scope: data must be stable at the rising edge. */
		hsync-active = <0>;
		vsync-active = <0>;
	};
};

&gpiok {
	discovery_bl_off: discovery-bl-off {
		gpio-hog;
		gpios = <0 GPIO_ACTIVE_HIGH>;
		output-low;
		line-name = "DISCO_BL_EN (keep off)";
	};
};

&timers4 {
	status = "okay";
	st,prescaler = <9>;   /* 1 kHz does not fit the 16-bit counter undivided */
	bl_pwm: pwm {
		status = "okay";
		pinctrl-0 = <&tim4_ch1_pd12>;
		pinctrl-names = "default";
	};
};
```

**Compile-verified 2026-12-02** (Zephyr in /opt/toolchains/zephyr_support, the existing `DigitalDash_Node/m7` app
plus this overlay and `CONFIG_STM32_LTDC_RGB565=y`, `CONFIG_PWM=y` as EXTRA_DTC_OVERLAY_FILE / EXTRA_CONF_FILE, built
in a scratch directory; firmware sources untouched): build OK, FLASH 74.8 %, RAM 56.2 %, SDRAM2 1200 KB (= one
1280 x 480 RGB565 frame buffer). Final devicetree checked: PLL3 5/81/10, i2c4 disabled, PK0 hog low, TIM4 enabled.
Only the LTDC uses PLL3 (board DTS: `STM32_SRC_PLL3_R`), so changing P/Q affects nothing else. Not run on hardware.
The Zephyr LTDC driver requires `pixel-format = RGB_888` (the panel-side format) and takes the frame-buffer format
from Kconfig; the first attempt with RGB_565 in the devicetree failed with its `#error`, now fixed.

Notes:
- `de-active = <0>` is verified against RM0399 (DEPOL is the polarity of NOT-DE); the working 4.3" config uses the
  same value. Still glance at LCD_DE on the scope during bring-up: high during active pixels.
- Kconfig: `CONFIG_STM32_LTDC_RGB565=y`, `CONFIG_PWM=y`. LVGL colour depth 16.
- GPIO output speed for the LTDC pins: if TP8 (LCD_CLK) rings on the bench, lower the pin speed (pinctrl
  `slew-rate = "high-speed"` instead of very-high) before fitting R11/C21.

## Power sequence (panel S1 p14; times are minimums unless noted)

Power-up (application, after the LTDC driver has started and is sending black frames):
1. At boot keep PG2 = 0, PB12 = 0, PD7 = 0, PD12 = 1 (backlight off). If the panel was on before a reset,
   keep VDD off for **>= 500 ms** (T7) before step 2.
2. PG2 = 1. LCD_VDD rises in about 2.8 ms (T1 0.5-20 ms). The serializer's SHTDN follows about 2 ms later
   through R7/C11, so LVDS data starts right after VDD (T4 <= 50 ms).
3. Wait 10 ms, PB12 = 1 (T2 >= 100 us after VDD).
4. Wait 20 ms, PD7 = 1 (T3 >= 14 ms after RESET; T5 >= 1 ms after data).
5. Send real frames for >= 2 frames, then start the PWM on PD12 (inverted; duty = brightness).

Power-down:
1. PWM off (PD12 = 1). Send black frames for >= 2 frames.
2. PD7 = 0.
3. Wait 40 ms (T8 33-50 ms: data must stop 33-50 ms after STBYB low; T6 VDD off <= 83 ms after STBYB low).
4. PG2 = 0 (LCD_VDD falls in 3-16 ms, T9 0.5-30 ms; SHTDN falls with it, LVDS goes high-Z). PB12 = 0.

Watchdog/reset: an IWDG reset releases all pins (pull-downs => panel off, backlight off). The next boot must
respect the 500 ms off time (step 1).

## Bench test builds

- **F0 (before ordering):** LTDC at 1280 x 480 RGB565 40.5 MHz on the unmodified board with the 4.3" panel in
  standby (PD7 low, PK0 low). Enable the LTDC FIFO-underrun interrupt (LTDC_IER.FUIE) and count events; measure
  the LVGL frame rate with the real dash UI. Pass: zero underruns over 10 minutes. Bandwidth estimate: 74 MB/s
  averaged for scan-out at RGB565 (110 MB/s at RGB888) out of the 16-bit FMC SDRAM's ~220 MB/s raw at 110 MHz.
- **F1 (adapter bring-up):** the overlay above + a shell command or button that runs the power-up and power-down
  sequences, prints BL_FAULT_N, and sets PWM duty 0-100 %.
