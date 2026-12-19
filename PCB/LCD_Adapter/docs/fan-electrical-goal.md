# TrackCAN — LCD Cooling Fan Electrical Integration

**Revision:** A (draft requirements)  
**Date:** 2026-12-17  
**Application:** 2002 Subaru WRX TrackCAN digital instrument cluster  
**Host:** STM32H745I-DISCO, custom LCD adapter PCB, Youritech ET088BA01-GL 8.8-inch LVDS display  
**Status:** Proposed design baseline; not a released schematic or validated automotive design.

## 1. Electrical goal

Integrate one independently powered, four-wire 12 V brushless fan into the TrackCAN LCD adapter/power PCB. The STM32 shall control the fan speed from measured temperatures and monitor actual fan RPM. Cooling shall be quiet at normal temperatures, increase as needed, and report faults without disrupting display rendering, RPM/VSS processing or CAN communication.

The fan shall draw air from the cooler side intake, across the LCD rear surface/electronics, and out the rear of the enclosure. The thermal design shall be validated using the installed enclosure, not rated free-air airflow alone.

## 2. Selected component

| Parameter | Specification |
|---|---|
| Manufacturer | Same Sky (formerly CUI Devices) |
| MPN | CFM-6025BG68-135-253-22 |
| DigiKey part number | 2223-CFM-6025BG68-135-253-22-ND |
| Size | 60 × 60 × 25 mm |
| Nominal supply | 12 V DC |
| Allowed operating voltage | 10.8–13.2 V |
| Current | 60 mA typical; 90 mA maximum specified steady-state |
| Nominal power | 0.72 W |
| Rated speed | 3500 RPM ±10% |
| Free-air flow | 14.7 CFM |
| Maximum static pressure | 0.15 in H2O (37.3 Pa), at zero flow |
| Rated noise | 25.3 dBA at rated operating conditions |
| Bearings | Dual ball bearing |
| Ingress rating | IP68 (fan component only) |
| Operating temperature | −10°C to +70°C |
| Functions | PWM speed input, tachometer output, automatic restart after rotor obstruction |

The display is rated for −30°C to +85°C operation, while this fan is rated for −10°C to +70°C. Do **not** treat the fan as qualified over the entire display operating range. The fan is a conditional selection pending thermal qualification in the enclosure, including parked-car solar heat soak.

## 3. Functional architecture

```text
Vehicle 12 V / ignition-controlled power
         |
   Fuse / automotive input protection
         |
   Protected, regulated 12 V rail
         |
   Fan branch protection / optional load switch
         |
         +-------------------------- Fan RED (12 V)
System GND ------------------------- Fan BLACK (GND)
STM32 timer -> PWM interface ------- Fan BLUE (PWM)
STM32 timer <- tach conditioning --- Fan YELLOW (TACH)

LCD NTC (CN1 pins 40, 42) -> analog interface -> STM32 ADC
Fan-inlet / enclosure sensor -----------> STM32 ADC

Thermal-control firmware -> fan duty / backlight derating
                         -> CAN-FD health telemetry
```

Exact circuit topology, components, MCU pin assignments and connector design are implementation decisions to be reviewed before PCB fabrication.

## 4. Power requirements

- Supply fan from a protected **regulated 12 V rail**, maintaining 10.8–13.2 V during specified operation. Do not connect directly to the raw vehicle battery/charging supply.
- Account for charging voltage, reverse battery, cranking/brownout, load dump, conducted transients and shorts in the vehicle input power architecture. Select and verify protection against the project's defined transient test profile.
- Budget at least 0.2 A continuous capacity for the fan branch as a proposed margin. Characterize startup/transient current before selecting the final branch current limit and regulator.
- Provide local supply bypassing near the fan connector; select values and ESR with the regulator, harness and fan characteristics in mind.
- If a load switch is provided, design for controlled power sequencing and isolation of signal wires when power is absent. The fan shall not back-power the STM32.
- Prevent fan current ripple and switching noise from contaminating the LCD logic, LVDS interface and analog sensor grounds. Use a continuous reference plane and intentional placement/return-current paths.
- Fan failure or short circuit shall not collapse the LCD logic power rail or reset the MCU.

## 5. Four-wire electrical interface

| Wire | Function | PCB connection |
|---|---|---|
| Red | Supply | Protected regulated +12 V |
| Black | Return | System ground |
| Blue | PWM | STM32 timer output via compatible interface |
| Yellow | TACH / FG | STM32 timer input capture via open-collector pull-up |

Verify colors against the delivered fan and manufacturer drawing before energizing. Use a keyed, locking four-position service connector and strain relief. Label all four signals.

### PWM output

- Generate PWM using a hardware timer; nominal frequency **25 kHz** (40 µs period).
- Model-specific datasheet PWM input range: 10–60 kHz; high level 2.5–6 V; low level 0–0.7 V. The chosen 25 kHz is also within the generic guidance on datasheet page 6.
- A 3.3 V logic interface is compatible with the published input levels; verify actual output voltage, signal loading and power-off behavior.
- Preliminary design: 3.3 V CMOS buffer or appropriately engineered open-drain interface. Provide a series damping resistor footprint (e.g., 100 Ω provisional) and test point. Confirm whether the fan contains an internal pull-up and its voltage before selecting the topology.
- Design a verified reset/default state that commands full speed when cooling is needed and the fan is within its temperature limits. Do not assume floating PWM, 0% duty, or a particular minimum duty has a defined behavior without testing.
- Use the dedicated PWM input; do not PWM-switch the fan's main supply at 25 kHz.

### Tachometer input

- Manufacturer specifies an open-collector tachometer output, rated for up to 5 mA sink current. Pull up to MCU 3.3 V; provisional 4.7 kΩ yields approximately 0.7 mA.
- Use an STM32 timer input-capture channel, with suitable input filtering/ESD protection. Keep the MCU input within its allowable voltage range at all times.
- Datasheet waveform specifies two pulses per revolution. Calculate RPM = 30 × tach frequency (Hz), or RPM = 30 / pulse period (seconds).
- At nominal 3500 RPM expect approximately 116.7 Hz or 8.57 ms between equivalent edges.
- Confirm pulse count, duty polarity, electrical levels and behavior at stall on the physical fan.
- Provide accessible PWM, tach, 12 V and GND test points.

## 6. Temperature measurement and control

The LCD exposes thermistor terminals on CN1 pins 40 and 42. Obtain its resistance-temperature characteristic (R25, Beta or table), wiring details and self-heating limits from Youritech before sizing its ADC divider. Calibrate temperature readings and detect sensor open/short conditions.

Add an independent temperature sensor positioned near the fan inlet/housing to qualify the fan's local ambient temperature. During development, instrument the display rear surface, fan inlet, adapter power stage and MCU enclosure as needed.

Proposed firmware behavior (initial tuning values, not manufacturer thresholds):

| LCD temperature | Cooling request |
|---|---|
| Below 40°C | Off or lowest verified stable speed |
| 40–50°C | 35% duty or verified minimum |
| 50–60°C | Ramp from 35% to 80% |
| 60°C and above | 100% duty, within fan operating limits |

- Apply approximately 3°C hysteresis or equivalent filtered control to avoid cycling.
- Give the fan an adequate initial full-speed start window; the datasheet notes a soft-start interval of roughly 15 seconds. Determine the actual spin-up interval and minimum stable duty on the bench.
- Begin backlight reduction when fan local ambient approaches its maximum (provisional 65°C warning threshold), or when the LCD approaches its thermal limit.
- If fan local ambient is outside −10°C to +70°C, inhibit operation outside rating, report the condition and invoke validated thermal mitigation. Do not assume airflow can cool below incoming air temperature.
- If measurements show the fan routinely exceeds its rating during required operation, replace it with a suitable wide-temperature fan or change the enclosure/intake design. Do not use fan shutdown as a substitute for thermal qualification.
- Preserve required vehicle instrumentation and warnings during degraded cooling. Any display shutdown or loss of essential instrumentation requires a validated fallback/driver warning strategy.

## 7. Firmware diagnostics and CAN telemetry

Use a non-blocking thermal-control task and hardware timer PWM/capture. The existing M7 LVGL and M4 signal-processing architecture should not be disrupted; final core ownership and timers are TBD.

Suggested telemetry signals: panel temperature (°C), fan local temperature (°C), commanded PWM duty (%), measured RPM, fan state, cooling fault, sensor validity and backlight derating state. Log health/status over the existing TrackCAN network; CAN identifiers, encoding and update rate remain TBD.

Detect a missing or implausible tach signal when rotation is commanded, using a timeout that allows for startup and low speed. On cooling fault, report it and derate the backlight as appropriate; keep required instrument functions available. On temperature sensor failure, flag the invalid measurement and enter a validated conservative thermal mode rather than assuming the panel is cool.

## 8. Acceptance tests before release

- [ ] Confirm actual wire pinout, supply polarity and operating current.
- [ ] Verify regulated supply remains 10.8–13.2 V under defined conditions, including fan startup.
- [ ] Scope PWM: 25 kHz, compatible logic levels, correct duty and safe reset behavior.
- [ ] Measure tach output voltage/frequency and compare with an independent RPM reference.
- [ ] Characterize startup time, minimum duty, stop/restart behavior and duty-to-RPM relationship.
- [ ] Test rotor obstruction, unplugged fan, tach wire disconnect, signal shorts and sensor faults safely on a current-limited bench.
- [ ] Confirm electrical noise does not cause display corruption, resets, CAN errors or sensor artifacts.
- [ ] Measure installed airflow, noise and temperatures with the LCD at full brightness and electronics active.
- [ ] Perform representative solar heat soak, cold startup and vibration testing; verify every component remains within its rating during required operation.
- [ ] Review protection, power sequencing and DRC/ERC before ordering the PCB.
- [ ] Verify all required driver warnings remain available in degraded cooling states.

## 9. References

1. Same Sky, *CFM-60BG68 DC Axial Fan Series Datasheet*, 2024-09-12, pp. 1, 6–7: https://www.sameskydevices.com/product/resource/cfm-60bg68.pdf
2. Same Sky, exact part specifications: https://www.sameskydevices.com/product/thermal-management/dc-fans/axial-fans/cfm-6025bg68-135-253-22
3. DigiKey, exact part: https://www.digikey.com/en/products/detail/same-sky-formerly-cui-devices/CFM-6025BG68-135-253-22/21777300
4. Youritech, *ET088BA01-GL LCD Datasheet*, rev. 10, sections 2–4 and 6–7: https://youritech-online.com/cdn/shop/files/ET088BA01-GL.pdf?v=1788158044

**Design note:** The exact fan was selected for cost, PWM/tach support and low rated noise. It is not established as automotive-qualified, and its 70°C temperature limit is the principal unresolved integration constraint. The pin assignments, protection circuitry and thermal thresholds are proposed requirements rather than tested results.
