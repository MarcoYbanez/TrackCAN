# TCAN-80: the 1280x480 screens in the dash firmware

**Nothing here has run on hardware.** It builds, the host tests pass and the pictures are unchanged.

- The M7 now has four builds: 480x272 (default), 1280x480 S2000, 1280x480 blue, and the F0 speed test. How to build:
  `DigitalDash_Node/README.md`, Screens.
- The 480x272 drawing moved unchanged out of `main.c` into `screen_480x272.c`.
- Until the first data arrives the 1280 screens draw their no-data picture. Without that, blue showed a full boost bar
  and both screens hid the lamps, which reads as healthy.
- LVGL heap 256 KB (the S2000 layout needs 189 KB, counted on the host). The FPU is on in the 1280 builds.

| M7 build | Flash of 1 MB | RAM of 512 KB | SDRAM |
|---|---|---|---|
| 480x272 | 74.6 % | 37.8 % | 255 KB |
| 1280 S2000 | 41.8 % | 77.2 % | 1200 KB |
| 1280 blue | 45.7 % | 77.1 % | 1200 KB |
| speed test | 41.9 % | 77.2 % | 1200 KB |

Speed test: the LTDC's own error interrupt counts FIFO underruns. It is switched off after each hit until the next pass of
the main loop, so the count is "passes of about 20 ms with an underrun", not single underruns. Zero still means zero.

Open: frame time and underruns on the board, the panel itself, dimming, power-down, F1.
Tearing is possible: LVGL writes into the frame buffer that is being shown.
