# TCAN-8: Rev B dash-lamp inputs in the DataLogger firmware

Nothing here is hardware-tested, and the Zephyr side (`lamp_gpio.c`, overlay, `datalogger_can_set_lights`) was first compiled by the independent verifier after merging main (default and `gpsimu` variants build, no new warnings from the lamp files). Only the pure logic has host tests.

- **Pins [verified from files]:** OPT1-OPT11 = Teensy pins 2-12, OPT12 = pin 24 (Rev B `design.py` pad list, pads mapped through `lib/Teensy41.kicad_sym`). Port/bit from PJRC `cores/teensy4/core_pins.h` (fast GPIO9/7/6 = GPIO4/2/1): 2,3,4,5 = gpio4 4,5,6,8; 6..12 = gpio2 10,17,16,11,0,2,1; 24 = gpio1 12. Pins 6/7 agree with the old scaffold overlay. In `boards/teensy41.overlay` as `zephyr,user { lamp-gpios }`.
- **Polarity [verified from design notes + `design.py`]:** phototransistor to GND, 10k pull-up to 3.3 V: pin LOW = lamp ON, whichever way the HI/LO jumper is set. `lamp_inputs.c` inverts.
- **Debounce:** sampled every 10 ms, a change must hold 3 samples. Does not filter a flashing lamp (turn signals stay square).
- **Scaffold removed:** `user { out-pin pin 7, in-pin pin 6 }` and its `GPIO_OUTPUT_ACTIVE` in `main.c` (it drove OPT6). The bring-up ADC loop now reads CH0-CH7 (Rev B AIN1-AIN8); no CAN signal exists for the new ADC channels, so nothing more was mapped.
- **Lamp to bit:** ASSUMED OPTn = DataLogger_Lights bit n-1 (DBC order); OPT10-12 spare, not sent. Change `LAMP_LIGHTS_MASK` / the order if the harness differs.
- **Not done (TCAN-8 scope):** an unplugged or dead input reads as "lamp off" (pull-up), and 0x201 has no "invalid" encoding, so the ticket's "stale input must show as no data" is not met. Fuel level calibration is separate.
- Logging: 0x201 is already recorded by the tap (1 Hz daily, 10 Hz high-res); no record format change.
- **Verified by a second reader (2026-12-21):** pin to pad and GPIO port/bit (PJRC `core_pins.h`, Teensy 4.1 block; GPIO9=GPIO4, GPIO7=GPIO2, GPIO6=GPIO1), pull-up rail +3V3 and optocoupler collector/emitter (`design.py`), no overlap with the GPS/IMU pins (15, 20, 21, 22, 26, 27, 37, 39, 40), no enabled peripheral in the merged devicetree uses pins 2-12 or 24.
