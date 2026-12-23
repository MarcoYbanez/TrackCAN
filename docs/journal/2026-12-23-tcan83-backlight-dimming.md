# TCAN-83: dash backlight dimming

The 1280x480 panel follows the car's parking lights. Nothing here has run on hardware.

- **Path:** parking light wire -> Datalogger Rev B lamp input OPT10 -> `ParkingLights`, bit 9 of `DataLogger_Lights` (0x201)
  -> M4 snapshot (`lights`, layout unchanged) -> M7 -> TIM4 PWM on PD12.
- **Levels:** 100 % day, 20 % night, 1 s fade. 20 % is a guess to be tuned in the car.
- **Lost data:** lamp data never received = day. Lost later = the last level is kept, so a Datalogger failure neither blinds the
  driver at night nor darkens the dash by day.
- **Boot:** starts at the night level and fades up, so a night start does not flash at full brightness.
- **Alerts** do not change the brightness.
- **Known limits:** lights on in daylight also dims the dash. An unplugged OPT10 wire reads as "lights off" = bright.
- **4.3" LCD:** not dimmed, its backlight is on/off only.
- **Demo build:** every second loop runs with the parking lights on.
- **Reflash:** the Datalogger, for the new bit, and both Dash cores. An older Datalogger just leaves the dash bright.
