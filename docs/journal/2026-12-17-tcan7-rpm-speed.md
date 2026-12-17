# TCAN-7: Dash RPM and speed from timer input capture

Date: 2026-12-17. Tags: **[verified]** read from a primary source or built and run on the host this session, **[doc]** from a
document or the Zephyr source, not checked on the car, **[unverified]** a guess or an engineering choice, not checked.
**Nothing here has run on hardware.** The M4 images (live, loopback, demo) and the M7 image compile; the conversion is host tested.

## Decisions

- **The M4 owns the capture** (same rule the owner set for the fan: M4 owns timers and CAN). Reasons: the M4 already runs
  the 20 ms publish loop and the CAN logic that sends `Dash_Engine`, so the value reaches CAN with no cross-core hop; the M7
  stays a pure display with a watchdogged render loop; a capture interrupt cannot disturb LVGL. The M7 must not enable TIM1
  or TIM15 [verified: the M7 build has `CONFIG_PWM` not set, so its driver never touches them, although its board file
  declares a pwm LED on TIM1_CH1 / PA8].
- **Pins** (shield design notes, branch TCAN-35, [doc] UM2488 table 8): RPM on D5 = PA8 = TIM1_CH1, speed on D6 = PE6 = TIM15_CH2,
  both the H11L1 open collector output with 4.7k to 3.3 V, LOW while the input is high. Only the period between two
  edges of the same kind is used, so the inversion does not matter.
- **Driver:** Zephyr's STM32 PWM capture API (`pwm_configure_capture`, period, continuous), `m4/src/dash_capture.c`. The driver
  resets the counter in hardware (slave mode) on each edge and reports the period in timer ticks plus `-ERANGE` when the 16-bit
  counter overflowed [doc, `drivers/pwm/pwm_stm32.c`]. TIM1 and TIM15 are both 16 bit; prescaler 1999 gives a 10 us tick if the
  timer clock is 200 MHz [unverified], so the counter overflows after 655 ms, above the 150 ms period of the 100 rpm floor.
- **Conversion** is the pure module `shared/dash_pulse.c`: rpm = 60 * tick_hz / (period * pulses_per_rev); km/h x100 =
  tick_hz * 1000 * circumference_mm * 9 / (period * pulses_per_shaft_rev * shaft_per_wheel_x1000 * 25). Tick rate is read from the driver
  at run time, limits are given in rpm and km/h and converted to ticks, so a different prescaler needs no other change.
- **Fail closed.** A tracker per signal: a period inside the window is accepted; too short (glitch) is dropped and the
  next period too (it is a cut-short remainder); too long, or a timer overflow, is not a pulse. No accepted pulse for 250 ms
  is NO_PULSES. NO_PULSES shows `--`, never 0 and never the old value; a glitch never refreshes the timer.
- **Engine stopped and signal lost cannot be told apart** [verified by reasoning on the circuit: both are an optocoupler output
  that stays at one level, the timer sees no edges]. So with the engine off the RPM shows `--`, and the speed shows `--` when the car
  stands still. This is deliberate. Telling them apart needs another signal (ignition on, or the engine ECU's RPM
  over CAN); an owner decision. With RPM invalid the full-screen low oil alert cannot fire, which is correct with the engine
  off and a known limit if the tach wire breaks while running.
- **Separate valid bits.** `DASH_EXTRA_SPEED` (0x40) added; `DASH_EXTRA_ENGINE` now means RPM only, because the two signals
  fail independently. Snapshot layout version 6, M7 draws the speed from the new bit. Demo and loopback set both.
- **Build modes (TCAN-10):** the capture is compiled in the live image only. Loopback and demo keep the simulator.

## Defaults that are UNCONFIRMED (owner to-dos in `docs/user-todo/dash-todo.md`)

- Tach pulses per revolution: 4 (`DASH_RPM_PULSES_PER_REV`), [doc] service manual lead, not confirmed on this car.
- Speed pulses per shaft turn, shaft turns per wheel turn (final drive x1000), tyre rolling circumference: **0 = not set**, so
  the speed shows `--` until the owner sets them (`-DDASH_SPEED_PULSES_PER_SHAFT_REV=` etc). No guess was made.
- RPM window 100 to 20000 rpm, speed window 1 to 400 km/h, timeout 250 ms: [unverified] engineering choices.

## Tests

`DigitalDash_Node/tests/test_dash_pulse.c`: 162 checks with hand-worked expectations (3000 rpm at 4 ppr = 5000 us at 1 MHz,
72 km/h = 7200 etc.), the window edges (749 / 750 and 150000 / 150001), 16 and 32 bit wrap, counter and millisecond clock wrap,
glitch, overflow, timeout at exactly 250 ms, and a 3000 rpm stream whose signal is removed (invalid at the first 20 ms poll
260 ms after the last pulse, i.e. within 250 ms + one poll). `tests/mutation_dash_pulse.sh` applies 24 deliberate bugs;
all 24 are caught.

## Open questions for the owner

1. Are the tach (4?) and speed pulse counts, the final drive and the tyre size right? Only the car or a scope on it can say.
2. Show `0` or `--` for a stopped car and a stopped engine? Needs a second source to be safe.
3. `Dash_Engine` (0x100): invalid values still go out as 0 on CAN (DBC has no invalid code), as before; TCAN-7's comment asks whether
   the Dash should stay silent until a real source exists, and for a 10 ms cycle with the watchdog window retuned. Not changed here.
4. Does the M4 read the right timer clock? The M7 owns the clock tree (see TCAN-6 for FDCAN). If the tick rate is wrong every value is
   scaled; the bench test with a signal generator shows it at once.
5. Voltage of the car's tach and speed signals at the shield input (shield notes, item 3): not known.
