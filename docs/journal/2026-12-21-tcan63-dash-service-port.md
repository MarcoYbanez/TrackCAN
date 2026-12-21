# TCAN-63: dash service port (design only)

Date: 2026-12-21. Branch `TCAN-63-dash-service-port`. **Design only: no firmware, no PCB edit, no order.** Epic TCAN-14. Related: TCAN-5, TCAN-21, TCAN-29, TCAN-32, TCAN-57.

Tags: **[verified]** read in a primary source this session (file/page/URL given). **[doc]** stated by a page or listing I did not cross-check (vendor page, DigiKey listing). **[derived]** my arithmetic or inference from verified facts (method shown). **[unverified]** not read, or not obtainable. **OPEN** = needs the owner or the bench.

Sources read this session: ST UM2488 Rev 10 (local copy, pp. 9-15, 18-22, tables 4, 9, 13, 16, 17, 7 as rendered page 13); ST DS12923 Rev 3 (tables 45, 51-53, 113, section 3.40); the Zephyr tree at `/opt/toolchains/zephyr_support/zephyr` (v4.4.99, `boards/st/stm32h745i_disco`, `dts/arm/st/h7/stm32h745.dtsi`, `drivers/usb/udc/udc_stm32.c`, `drivers/usb/common/stm32/stm32_usb_pwr.c`, `drivers/clock_control`); Olimex USB-ISO user manual Rev E and product page (saved in scratchpad only); Adafruit product 2107 page and DigiKey datasheet (scratchpad); DigiKey API listings (live 2026-12-21); the repo files named in the ticket. **Not obtained:** the ADuM4160 datasheet (analog.com unreachable from this machine: curl error, WebFetch timed out twice), the STM32H745I-DISCO board schematic (UM2488 Rev 10 removed its schematics section, revision table; ST's schematic-pack URLs I tried returned 404), RM0399, AN2606. Every claim that needs one of those is tagged [unverified].

---

## One-page summary

**Recommendation.** Make the service port **USB CDC (virtual serial) on CN13, the H745's own USB OTG FS, served by the M7, always behind a USB isolator module, with the cable's VBUS wire cut.** The laptop never powers the dash and never shares its ground. CN14 (ST-LINK) stays a bench-only programming/debug port that is never connected in the car. Ethernet is a possible later second route, not v1. **Scope after the owner decisions of 2026-12-21 (section 9):** phase 1 settings and logs, phase 2 a CAN gateway (monitor-only first), phase 3 flashing any node through a CAN bootloader (Dash, then Datalogger, then Ethanol last and read-only until its own safety design). The system is switched 12 V, plug and play, **no physical arming switch**: safety comes from CAN-data interlocks (RPM = 0, speed = 0, key on) plus software confirmation. Gateway transmit is limited to the reserved 0x600-0x6FF block and rate-limited.

**Why this route.**
1. CN13 is firmware-mediated: the engine-on interlock, read-only Ethanol and the validation rules can be enforced in code. CN14 cannot: SWD goes around the firmware and UM2488 6.6 lists the ST-LINK as a reset source [verified, p. 14]. [derived]
2. The laptop's USB ground and 5 V never reach the car side if an isolator sits in the data path and VBUS is not wired to the dash. That removes safeguard 1 and 2 by construction instead of by careful jumper settings. (Remaining residual: the isolator's own limits, see section 3.)
3. The car-off case is decided by the numbers: the isolators supply only 100 mA (Adafruit 2107, [doc]) or up to 350 mA (Olimex USB-ISO, [verified, manual p. 3]), UM2488 says the board can need over 300 mA, and the 12 V LCD adapter (0.69-0.92 A [doc, shield notes]) is on the shield's 12 V. **So the laptop never powers the dash.** "Car off" means the dash runs on its own 12 V from the ignition/accessory position or from a bench supply on J1.

**Things I found that the owner must know before powering anything.**
- **UM2488 contradicts itself on JP8 and CN15.** Section 6.4 (p. 11) lists CN15 as "JP8 on USBPWR". Table 4 (p. 13) draws JP8 with five positions labelled CHGR, E5V, POE5V, USBFS, STLK: **there is no USBPWR label.** The caution on p. 12 says to set JP8 "in the E5V or CHGR position" when powering from CN3 pin 8 or CN15. The dash shield notes and to-do (`dash-shield-todo.md` line 53) say "JP8 = USBPWR" and cite 6.4. **Which JP8 position makes CN15 feed the +5 V rail is not established.** It is a bench step (section 6, step 0) before the shield is ever connected.
- **UM2488 omits** the CN13 power-switch part, whether it blocks reverse current, whether CN15 and CN14 are diode-OR'd with each other or only jumper-selected, and U24's reverse behaviour. Without the schematic these are unknown, so the design assumes nothing about them: no VBUS from the isolator reaches CN13.
- **PA5 (OTG_FS2_PSO) is the CN13 power-switch enable** [verified, UM2488 table 17; LD5/PH11 is its overcurrent flag]. If firmware ever drives it on, the board's own 5 V goes OUT of CN13. **Firmware requirement: PA5 stays at its safe (switch off) level; the polarity is unknown without the schematic, so measure it (step 3).**
- **The 48 MHz USB clock is a real gap.** Zephyr defaults OTG FS to HSI48, which is +-4.5 % over temperature (DS12923 table 45 [verified]); USB full speed needs far tighter (about 0.25 %, [unverified, spec not read]); the Zephyr H7 clock driver has no CRS (clock recovery) code [verified by grep]; and no M7 PLL output is 48 MHz. Either enable CRS in application code or change PLL1's Q divider (960 MHz / 20 = 48 MHz, [derived]). Section 2.3.
- **Settings cannot live in internal flash** with the current 300 ms watchdogs (128 KB sector erase 2 s typical, 4 s max, DS12923 table 52 [verified]). Use the QSPI NOR `storage_partition` the M7 board dts already defines [verified].
- **Isolator trap:** the Olimex USB-ISO has a DC jack for 8-15 V that is **not isolated** from its device-side connector [verified, manual p. 2-3]. Never connect car 12 V to it.

**"No risk" cannot be promised.** What this design gives: no galvanic path laptop-to-car through the port, no VBUS in either direction, a read-only/validated/interlocked firmware port, and a dash that keeps displaying with the port shorted, unplugged or flooded. What remains: the isolator's real ratings and hot-plug behaviour (datasheet not read), unknown board internals (no schematic), the unproven USB clock, an untested firmware path, and anything only a bench measurement retires (section 7).

**Follow-up tickets recommended:** (A) firmware: Zephyr USB CDC on the M7 + clock fix; (B) settings store + validation + host tests; (C) isolation hardware: bench-test the isolator and build the VBUS-cut cable, optional panel connector; (D) CAN gateway (monitor first); (E) dash firmware update path (later, optional). Independent audit before (C) hardware is mounted in the car: section 8.

---

## Traceability to the ticket

| Ticket item | Where |
|---|---|
| Safeguard 1 power, no back-feed, JP8 settings | 3.1-3.3, 3.2 table, bench 0, 3, 5 |
| Safeguard 2 ground loop, isolator | 3.2, 3.3, bench 2, 10 |
| Safeguard 3 hot plug, brown-out, NVM | 3.4, 4.1-4.3, bench 6, 7 |
| Safeguard 4 surge/ESD, no 12 V, port failure | 3.4, 4.1, bench 9 |
| Safeguard 5 validation, factory reset, Ethanol read-only, interlock | 1.1, 4.2, 4.4, 4.5 |
| Safeguard 6 cable and mounting | 3.5 |
| Safeguard 7 Teensy VIN/VUSB analysis for the dash | the dash's equivalent of the 1N5819 OR is the **VBUS cut** (3.3); a 1N5819 OR is only the fallback if VBUS is ever wired (3.4) |
| Scope: design doc, protocol/NVM, firmware, bench plan, audit | sections 1-5, 6, 7-8; follow-up tickets A-F |
| Acceptance (runs unchanged, no back-feed measured, settings survive power cuts, Ethanol protected, no flash while running) | bench 5-9, 12; 4.2, 4.4, 4.5 |

## 1. Use cases

### 1.1 Settings (what is changed, where)

Today every limit is a compile-time constant (`DigitalDash_Node/shared/dash_thresholds.h`, TCAN-5 phase 1 [verified, read]). Proposed settings, with the safe range firmware must enforce (ranges are my proposal [derived/choice], to be confirmed by the owner; all values stored in the same tenths units as `dash_view.h`):

| Setting | Today | Changed in the car? | Bench only? | Validation idea |
|---|---|---|---|---|
| Oil pressure red limit (14.9 psi, hysteresis 1.0) | const | yes (after a logged run) | | clamp 8.0-30.0 psi; never below the full-screen critical level + 2 psi |
| Oil pressure critical (10 psi, clear 11, min RPM 500, hold 1000 ms) | const | no | **yes, deliberate unlock** | clamp 5-14 psi, RPM min 300-1500, hold 200-5000 ms; cannot be disabled |
| Coolant high (220 F), oil temp high (235 F), hysteresis | const | yes | | clamp 180-260 F; "no limit" is not allowed |
| Units (mph/km/h, psi/bar, F/C) | mph, psi, F | yes | | enum only |
| Backlight | board has GPIO on/off only (README: "backlight pins are GPIOs") | n/a | n/a | dimming needs the future panel/driver: **not a v1 setting** [doc] |
| RPM pulses per rev, speed pulses per shaft rev, shaft per wheel x1000, tyre circumference mm | compile-time defines (`DASH_RPM_PULSES_PER_REV`, `DASH_SPEED_*`, `DASH_TYRE_CIRCUMFERENCE_MM`) [verified, `dash-todo.md`] | calibrate in the car | | RPM ppr 1-12; tyre 1500-2600 mm; wrong values show wrong speed, so the value read back is displayed after commit |
| Tank size, fuel box | const | no | yes | |
| Ethanol node settings | none exist | **no: read-only** | deliberate unlock only | see 4.5 |

Settings that decide whether a safety alert fires (oil critical, ethanol) are the dangerous ones: they get the tightest range, an explicit confirm, and a "reverts to the previous value in 60 s unless confirmed" window.

### 1.2 Logs and diagnostics read-out
- Today the M7 console (USART3 -> ST-LINK VCP, 115200) prints boot cause, link state, CAN controller state and error counters once a second [verified, README]. A service port should return the same facts as structured records: last reset cause (the M7/M4 watchdog already prints `boot: last reset cause 0x11 (WATCHDOG)`), CAN state and counters, per-box freshness, firmware version/build hash, settings version and which copy is active, count of rejected commands.
- A small persistent fault ring (reset causes with a counter, in the same QSPI partition) so a reset that happens in the car can be read afterwards. Bounded (e.g. 64 records) and written rarely (reset events only).
- DataLogger SD logs stay on the DataLogger (TCAN-21 USB copy); the dash port does not carry them in v1.

### 1.3 Firmware update
- **Dash itself.** Two images (M7 at 0x08000000, M4 at 0x08100000, flashed separately, both required [verified, README]). Today: ST-LINK with the dash on the bench. The ST system bootloader's USB DFU needs BOOT0 high, which on this board is a resistor move (R143/R144, UM2488 p. 12 [verified]) and the bootloader details are in AN2606 [unverified, not read]; so it is not an in-car method. An in-application update (MCUboot-style with a swap slot, two cores) is a project of its own and a failed update bricks the safety display. **Owner decision 2026-12-21: update of any node over the port IS wanted, in the car (phase 3).** The ST-LINK/CN14 bench route stays as the recovery path. The dash update needs an in-application scheme: two slots with rollback and image CRC/signature check (a failed update must never brick the safety display), one design ticket and one ticket per node (TCAN-67, 69, 70, 71).
- **Other nodes via the CAN bootloader (TCAN-29).** Not started (To Do) [verified, TCAN-32 journal section 0]. The dash is the host (laptop -> dash CDC -> ISO-TP on the reserved 0x600-0x6FF block, [verified, `can-id-registry.md`]); order Dash, Datalogger, Ethanol last. Wire time on classic CAN: 7 s DataLogger, 30 s Dash M7 image at 500 kbit/s [derived, TCAN-32 journal]. Interlock rules in 4.4. The Ethanol node stays read-only (no flashing) until a separate safety design exists (section 4.5).

### 1.4 USB-to-CAN gateway: yes or no
**Yes, phase 2, monitor-only first (owner decision 2026-12-21).** A laptop that can transmit on the car's bus can impersonate the Ethanol node (ID 0x300) or spam the bus. Bus facts: classic CAN 500 kbit/s, worst frame about 135 bits with stuffing, so at most 3704 frames/s; the existing top-rate logging load is about 23 % (900 frames/s worst length) [derived, TCAN-32 journal section 1].

If built (ticket D), the rules are:
1. **Monitor mode is the default and survives reset.** Received frames are forwarded to the laptop through a bounded ring; the oldest are dropped, with a drop counter. Receiving never affects the bus.
2. **Transmit is disabled until the interlock allows it and the host confirms**: no physical arming switch (owner decision). The CAN-data interlock of 4.4 must hold, then a software confirmation (host command plus a confirm on the dash screen), valid for a limited time (e.g. 60 s) and cancelled by unplug, engine running, or any fault.
3. **ID whitelist, enforced on the M4** (which owns the CAN controller), not in the host: transmit only IDs in the reserved 0x600-0x6FF block [verified reserved, registry]. Never 0x100-0x5FF, 0x700-0x7EF (heartbeats) or any Ethanol ID (0x300, 0x703). The Ethanol node also validates its own input (TCAN-57 acceptance filter) as a second line.
4. **Rate limit**: at most 50 frames/s average (50 x 135 / 500000 = 1.35 % of the bus [derived]), burst 8.
5. **Engine-on interlock** from the same signal as 4.4 and fail closed.
6. The M7 does not touch the CAN controller: it passes requests to the M4 through a separate versioned SRAM4 block under the existing HSEM lock (`dash_xcore.h`), so the display core never needs CAN authority.

---

## 2. Port choice, with evidence

### 2.1 Candidates

| | CN13 USB OTG FS | CN14 ST-LINK-V3E (VCP) | Ethernet CN1 |
|---|---|---|---|
| What it is | The H745's own USB, PA11 (D-)/PA12 (D+), PA9 VBUS sense, PA10 ID, PA5 power-switch enable, PH11 overcurrent [verified, UM2488 table 17 and 7.2 table 9] | Debug/programming MCU: USART3 PB10/PB11 as a 115200 8N1 virtual COM port [verified, UM2488 6.14, table 17]; also SWD and reset [verified 6.6] | 10/100 PHY on MII, RJ45; PoE module can make 5 V from 48 V [verified, 6.4, 6.10] |
| Who mediates it | Our firmware | ST-LINK firmware: SWD bypasses our code | Our firmware (needs a network stack) |
| Galvanic isolation | None on the board; add an isolator | None [derived: ST-LINK GND is the board GND] | Typically via magnetics [unverified: UM2488 does not say] |
| Power hazard | VBUS can power the board if JP8 is USBFS; the switch sources 5 V when enabled [verified 6.4, 6.8] | VBUS powers the ST-LINK, then U24 passes 5 V after enumeration [verified 6.4] | PoE 48 V reaches the PD module if the far end is a PoE source [derived, UM2488 table 10: pins 4,5,7,8 are NC, the PoE pairs] |
| Interlock enforceable | Yes | **No** (a probe can halt, flash, reset) | Yes |
| Zephyr state | Not enabled on this board (no `usbotg_fs` in the board dts; dtsi defines it disabled); needs an overlay | Console already on it (`zephyr,console = &usart3`) | `NET_L2_ETHERNET` defaults on [verified, `Kconfig.defconfig`]; needs a TCP/IP service |
| Laptop side | Any USB port | Any USB port | Needs an Ethernet port or adapter |

### 2.2 Recommendation
- **Primary: CN13 USB CDC ACM through an isolator.** CDC ACM is a standard class on all laptops with no driver; Zephyr's `usbd` next stack has CDC ACM with a sample (`samples/subsys/usb/cdc_acm`, `CONFIG_USB_DEVICE_STACK_NEXT=y`) [verified, files exist]. The STM32 UDC driver (`UDC_STM32`) is `default y` when an `st,stm32-otgfs` node is enabled [verified].
- **CN14: bench/programming only.** Even with an isolator in front, it would be an unmediated debug port; the HS/FS question (the ST-LINK-V3E is a high-speed device [doc, not in UM2488]) means a full-speed isolator may not carry it [unverified]. **Rule: never connect CN14 in the car; UM2488's own caution says the host PC can be damaged or the board malfunction if CN14 is connected while the board draws over 300 mA and is not already powered externally** [verified, p. 12]. Keep the existing sequence (power the dash first, then connect CN14).
- **Ethernet: not v1.** Possible later for bulk log transfer (it is isolated by the RJ45 magnetics probably, but that is unverified here, a PoE switch could inject 48 V, and it needs a stack, memory and security work).

### 2.3 CN13 on this board: what I read (core and clocks)
- **Board dts.** `stm32h745i_disco_stm32h745xx_m7.dts` has **no `usbotg_fs` node and no `zephyr_udc0`** [verified, grep]. The ST dtsi defines `usbotg_fs` at 0x40080000 (`st,stm32-otgfs`, full-speed, clock `STM32_SRC_HSI48 USB_SEL(3)`) disabled. A sibling board shows the working form: `zephyr_udc0: &usbotg_fs { pinctrl-0 = <&usb_otg_fs_dm_pa11 &usb_otg_fs_dp_pa12>; pinctrl-names = "default"; status = "okay"; };` (`nucleo_h745zi_q_..._m7.dts` line 152) [verified]. The Disco overlay needs the same, in the M7 image only.
- **Which core.** Proposed: **the M7**: it owns the clock tree, the QSPI NOR (the M4 board dts has no QSPI) and the thresholds it renders (`dash_view.c` is compiled into the M7 [verified: used by `m7/src/main.c`]). Whether the M4 may also use the OTG peripheral and which core takes its interrupts is RM0399 (peripheral/NVIC allocation), **not read: [unverified]**. The M4 keeps CAN and timers. Consequence: the USB thread runs on the render core, so it must run **below** the render loop priority and must **not** be a health-checked task (`dash_health.c`) whose stall resets the chip; a USB/ISR storm that starves rendering is the failure to bench-test (step 9).
- **48 MHz clock (the gap).**
  - The M7 board dts enables `clk_hsi48` [verified, line 69] so Zephyr's runtime check (`UDC_STM32_CLOCK_CHECK`: "USB Clock is not 48MHz", `-ENOTSUP`) passes on HSI48's nominal 48 MHz [verified, `udc_stm32.c` 541-553].
  - HSI48 is 47.5-48.5 MHz at 30 C and -4.5 % / +3.5 % over -40 to 125 C "factory calibrated" (DS12923 table 45, p. 135) [verified]. A cabin is hot. DS12923 3.40 says the OTG cores "are able to operate from the internal HSI48" but also "require a dedicated 48 MHz clock that is generated by a PLL connected to the HSE oscillator" [verified, p. section 3.40]: it does not claim the uncorrected HSI48 meets the USB bit-rate tolerance.
  - The Zephyr H7 clock driver has **no CRS** (recovery from SOF) code: `grep -i crs drivers/clock_control/clock_stm32_ll_h7.c` finds nothing; CRS appears only in the C0/G0/U0 drivers [verified]. The HAL LL header `stm32h7xx_ll_crs.h` exists in the Zephyr HAL [verified], so application code could enable CRS; whether CRS on the H745 can lock to the OTG FS SOF is RM0399 [unverified].
  - The M7 PLLs from the dts [derived]: HSE 25 MHz / M5 x N192 = 960 MHz VCO; **PLL1** P2 = 480 MHz, **Q15 = 64 MHz**, R4 = 240 MHz; **PLL2** Q12 = 80 MHz (FDCAN) ; **PLL3** (M8, N60, VCO 187.5 MHz) Q2 = 93.75 MHz, R20 = 9.375 MHz (LTDC pixel clock). None is 48 MHz. **Option: set `&pll { div-q = <20>; }` -> 960/20 = 48.000 MHz exactly** and select it for USB (`USB_SEL(1)` in the macro; that code 1 means PLL1Q is **[unverified]**, RM0399 D2CCIP2R not read). That is an M7 clock-tree change, so it needs the display re-verified (PLL1Q's current consumers, if any, are unknown). **PLL3 must not be touched** (it carries the LTDC clock).
  - The firmware ticket must pick CRS or PLL1Q, prove 48 MHz on a scope/with a USB analyser, and test over temperature (OPEN, bench).
- **VBUS sensing.** `udc_stm32.c` never sets `Init.vbus_sensing_enable` (grep finds no "vbus_sensing"), so the HAL's zero default applies: sensing disabled [derived; HAL struct not opened]. With sensing disabled the controller does not need VBUS on PA9. This is what makes the VBUS-cut cable (section 3) workable. Bench step 8 confirms the dash enumerates with CN13 VBUS open. **Firmware consequence of the cut:** the STM32 UDC driver sets no `can_detect_vbus` capability (grep of `udc_stm32.c`: no occurrence; the field is only declared in `udc.h`) [derived], so Zephyr's usbd-next flow should not wait for a VBUS-ready event; ticket A must still call `usbd_enable()` unconditionally and check `usbd_can_detect_vbus()` (`subsys/usb/device_next/usbd_device.c` line 409 [verified, exists]). The driver's `UDC_EVT_VBUS_READY`/`REMOVED` events come from the HAL connect/disconnect callbacks (`udc_stm32.c` 379/386 [verified]); what triggers those callbacks with sensing off was not traced. [unverified]
- **USB power domain.** The driver enables the USB voltage detector and waits in a 100 ms loop **with no timeout** until `LL_PWR_IsActiveFlag_USB()` (`stm32_usb_pwr.c`) [verified]; SB15 default connects VDD_USB to VDD_MCU [verified, UM2488 table 4], so it passes; the init must still run in its own thread so it can never block rendering.

---

## 3. Power and ground safety design

### 3.1 What UM2488 says (and does not say) about power

UM2488 6.4 (p. 11) [verified]: five 5 V inputs, "upon appropriate board configuration", selected by **jumper JP8** (a selector, not a stated diode-OR): CN14 without enumeration (CHGR), CN3 VIN 7-12 V (E5V), RJ45 PoE (POE5V), CN13 (USBFS), CN15 (listed as USBPWR), CN14 with enumeration (STLK). All rails derive from the +5 V line (LD4 on). Each USB input "up to 500 mA". The text requires an EN 62368-1 SELV limited-power source.

Explicit statements that matter:
- CN14 with enumeration: the host first gets 100 mA, the ST-LINK alone is powered, the power switch U24 stays OFF; after the host grants 300 mA the ST-LINK closes U24. With JP6 fitted (charger mode) U24 is bypassed unconditionally [verified, p. 11; note Table 4 on p. 13 has **no JP6 row**, so where JP6 is and what it connects is unknown].
- p. 12 caution: if the board needs over 300 mA and the PC is connected before the board is powered from CN3 or CN15, the PC may be damaged (no overcurrent protection), or its port may limit and the board malfunctions. Sequence: JP8 to E5V **or CHGR**, power CN3/CN15, check LD4, then connect CN14 [verified].
- 6.8: CN13 can power the board (JP8 USBFS, up to 500 mA); "a USB power switch is also connected to VBUS and provides power to CN13"; LD1 (PA9) lit when the board is host with the switch on, or when VBUS comes from another host in device mode; LD5 red on overcurrent; **"must be powered by an external power supply when using the OTG function"** [verified, p. 14].
- LD3 red = ST-LINK overcurrent, LD4 = power present [verified, table 7].

**Not in UM2488 (missing, need the schematic or the bench):** (a) which JP8 position CN15 uses (contradiction in the previous section); (b) whether CN13/CN14/CN15 VBUS are also tied to +5 V through anything other than JP8; (c) the OTG power-switch part, its enable polarity for PA5, and whether it blocks reverse current when off; (d) U24 reverse behaviour; (e) the ESD protection on CN13; (f) whether the connector shell is tied to GND.

### 3.2 Scenarios with the shield (J4 -> CN15, shield 5 V from OKI-78SR-5)

Assumed configuration per the shield notes: JP8 set so CN15 feeds the board; the position is unresolved, see 3.1.

| Case | Direct laptop to CN13 (no isolator) | Direct laptop to CN14 | Isolated, VBUS cut (this design) |
|---|---|---|---|
| Car ON | Two 5 V meet at CN13 VBUS only if the board connects CN13 VBUS to +5 V: not stated by UM2488 [unverified]; the board's power switch is a source toward CN13 when enabled | Host 5 V into the ST-LINK; U24 closes after enumeration: whether it then joins +5 V with CN15's source depends on JP8 and the schematic [unverified]; UM2488 itself warns of the PC overcurrent case | Nothing crosses: only D+ and D- (through the isolator) and the cable shield on the car side |
| Ground | USB GND (and often the shield) tie the laptop to the dash GND = car 12 V GND; laptop charger earth, a garage charger, or the laptop on the car's own inverter make a second return path | Same | The only coupling is the isolation barrier capacitance |
| Car OFF (dash unpowered) | VBUS powers whatever JP8 and the rails connect: the dash board only if JP8 is USBFS; the shield 12 V rails, LCD adapter and CAN transceivers stay unpowered, but the Discovery 3V3 feeds the shield's tach pull-up and fan interface (back-power paths noted in the shield design notes 4.6 as "harmless with the Discovery running, untested otherwise") | Same via STLK | Nothing powers the dash: the dash is unpowered, the isolator side is powered by the laptop, and nothing happens. To configure, power the shield's J1 (bench 12 V or ignition) |

Illustration of the ground loop magnitude [derived, assumptions]: a starter or heavy-load ground drop of 0.3-0.8 V between car body and the laptop's earth reference, across a USB cable ground of 0.1-0.5 ohm, would try to push roughly 0.6-8 A through the USB GND/shield, above a micro-B contact rating (about 1.8 A [doc, USB connector rating, not read]). Real values depend on where the laptop is earthed; the usual real cases are (a) the laptop on its mains charger while the car is on a garage battery charger, and (b) the laptop on the car's own 12 V adapter/inverter.

### 3.3 The isolation solution

**Connection scheme (always in this order):**

```
laptop USB-A --(A-to-B cable)--> [ISOLATOR module: laptop side]  ~~barrier~~  [isolator: device side] --(cable, VBUS wire CUT)--> CN13 Micro-AB (Micro-B plug)
laptop side powered by the laptop's VBUS            floating ground = device-side GND          D+ / D- / GND (+ shield on the dash side only) only
Dash powered ONLY by its own J1 12 V -> shield -> JP8 source. JP8 never on USBFS/STLK in the car. No jumper changes with the laptop connected.
```

- **VBUS cut.** The cable from the isolator's device-side connector to CN13 has its VBUS conductor cut (a USB A-to-micro-B cable with the red wire removed; check with a meter that plug pin 1 is open, section 6). The isolator's own device-side half stays powered by its internal isolated converter at its connector, upstream of the cut [unverified: module schematic not read; verify at step 8]. The dash then needs no VBUS: it is externally powered and UM2488 6.8 requires that when using OTG [verified]; VBUS sensing is off in the Zephyr driver [derived]. Result: **no VBUS in either direction**, and the unknown CN13/U24 behaviours (3.1 c, d) become irrelevant.
- **Which side powers what.** Laptop VBUS powers only the isolator's laptop-side half and its isolated converter (Olimex: the module itself draws up to 150 mA [verified, manual p. 3]). The dash and everything on the car side is powered only from the car/bench 12 V.
- **Shield/ground.** The USB cable shield on the dash-side cable connects at the dash end only (CN14/CN13 shell pins) and not through the isolator to the laptop side [derived; module internals unverified].
- **Do not** use the Olimex DC jack (8-15 V in, not isolated from the device-side connector [verified, manual p. 2-3]): cover or leave it unpopulated. It is a 12 V entry on exactly the connector the owner is trying to keep 12 V off.

**Candidate modules (live DigiKey 2026-12-21):**

| Part | DigiKey no. | Price (1) | Stock | What is documented |
|---|---|---|---|---|
| **Olimex USB-ISO** (ADuM4160 + isolated DC-DC) **recommended** | 1188-1019-ND | 20.83 (quoted 21.42 in the keyword listing) | 441 | Manual Rev E [verified]: USB 2.0 full speed 12 Mbit/s (no low-speed devices, no high-speed-only devices), "1000 VDC isolation", short-circuit protection on xD+/xD-, "Class 3A contact ESD per ANSI/ESD STM5.1-2007", CMTI > 25 kV/us, up to 350 mA to the device from a PC (module uses up to 150 mA), 41.5 x 36.5 mm, components regulatory: UL 1577 5000 V rms (pending), CSA 60950-1 380 V rms reinforced, VIORM 846 V peak (pending VDE) |
| Adafruit USB Isolator 2107 (ADuM4160 + ADuM5000) | 1528-1784-ND | 34.95 | 211 | Product page [doc]: low/full speed, 100 mA isolated 5 V, 52 x 30 x 10 mm; no isolation rating, ESD or hot-plug claim and no manual found |
| ADI EVAL-ADUM4160EBZ | 505-EVAL-ADUM4160EBZ-ND | 87.46 | 54 | eval board of the same chip [doc, listing only] |
| ADI chip ADUM4160BRIZ | 505-ADUM4160BRIZ-ND | 16.72 | 1958 | **SOIC-16 SMD: not hand-solderable by the owner; for reference only** |
| Olimex USB-ISO-HS (480 Mbit/s variant) | 1188-USB-ISO-HS-ND | 34.48 | **0** | listing only; would be needed only if a high-speed device (ST-LINK) were isolated: [unverified] |

ADuM4160 chip numbers from the DigiKey listing [doc]: 5000 Vrms, 12 Mbit/s, CMTI 25 kV/us, supply 3.1-5.5 V, -40 to 105 C. **I could not read the ADI datasheet**, so its absolute maximums, working voltage, creepage and hot-plug behaviour are [unverified]. The module-level figure that counts for the car is Olimex's **1000 VDC**, not the chip's 5 kV rms.

Why the Olimex over the Adafruit: it is the one with a manual that states isolation, ESD class, current budget and regulatory data. The Adafruit is acceptable only if its documentation turns up. Both are modules: no soldering. **Hot-plug and surge: neither source I read claims it. [unverified], bench steps 6-7.**

**Isolated USB-serial fallback** (if the full-speed CDC through the isolator misbehaves, or the owner prefers a separate serial): an isolated USB-to-UART adapter on the dash's UART. I did not search or read a specific part; **no part proposed (unverified)**. It would need a free UART header on the shield and a firmware console; ticket C should only pursue it if the isolator route fails.

### 3.4 ESD and surge at the connector, 12 V, current limit
- **ESD.** The isolator's chip claims Class 3A contact ESD on D+/D- [verified: Olimex manual]; the connectors on the dash side are CN13's own (protection unknown, [unverified]). A through-hole USB TVS array does not exist as a common part (USBLC6-2 is SOT-23-6 SMD [unverified, not searched in this task]); because the owner cannot hand-solder SMD, **no extra ESD part is proposed**: the isolator module is the protection. If an audit wants more, add it by JLC assembly on a small board (TCAN-63 follow-up), not hand-soldered.
- **Surge and charger faults.** A laptop charger fault is stopped by the isolation barrier (module 1000 VDC claim) but is not tested here; a 12 V jump-start (24 V) on the dash side never reaches the USB cable, because the cable carries no VBUS and the dash side is the only car-referenced node.
- **12 V reachable from the connector:** none, if the Olimex jack stays unused and the cable is the only wiring: D+, D-, GND, shield. Check by meter (step 2).
- **VBUS current limit:** unnecessary because VBUS is cut; the laptop port's own limit protects the laptop side. If VBUS is ever wired, add a series 1N5819G Schottky (owned, DigiKey 1N5819GOS-ND on the invoices [verified part number]), anode toward the isolator, and re-run the audit.
- **Hot-plug while the engine runs or cranks.** The dash side sees only D+/D- edges and the shell; there is no power coupling. The risk shifts to firmware and ESD: attach/detach events must not block, reset, or glitch the CAN (the CAN controller is on the other core). Test in step 6-7.

### 3.5 Connector, cable, panel
- The Disco's CN13 is a Micro-AB receptacle on the board [verified, UM2488 7.2]; a Micro-B plug cable mates it (device mode) [doc].
- **Phase 1 (bench, no panel):** loose isolator dongle: laptop -> A-B cable -> isolator -> (VBUS-cut) A-to-micro-B cable -> CN13. Cvilux DH-20M50057 (150 mm, A male to micro-B male, DigiKey 2987-DH-20M50057-ND, 1.18 USD) is already on the to-buy list for the shield's J4 feed [verified, `to-buy.csv` line 50]; **buy a second one for this** and mark which one is the data cable (label both ends).
- **Phase 2 (in the car):** the isolator inside the enclosure so every laptop plug passes it: a panel-mount USB extension with screw locks (SparkFun 15463, B-female panel to micro-B male, 150 mm, DigiKey 1568-15463-ND, 3.75 USD, 1142 in stock; Adafruit 937 similar, 1528-1574-ND, 3.95; micro-B-female panel types SparkFun 15464 1568-15464-ND 4.95, Adafruit 3258 1528-1786-ND 4.95) [doc: DigiKey listing]. The mating of the panel connector to the module's own connectors depends on each module's receptacle type (Olimex: B on the laptop side, A on the device side [verified]), so **the connector layout is finalized only after the dongle passes the bench**. Add strain relief, a dust cap and a label "SERVICE USB: use isolator only".
- Mounting point: the Disco's USB sockets are on the board; the shield stands behind it and the LCD adapter over the shield (stack-up OPEN in shield notes section 8): this must be fitted on a mock-up before the panel position is fixed. OPEN.

---

## 4. Hot-plug, brown-out, settings storage, interlocks

### 4.1 The dash must not care about the port
**Mitigation for the back-drive and the render core (revised for plug and play):** the owner wants plug and play with no button, and with VBUS cut the dash cannot sense a plug, so the USB stack cannot be gated by a service-mode button. It is OPEN (ticket TCAN-65) whether the device runs always (then the bench back-drive measurement decides if the D+ pull-up into an unpowered isolator is acceptable) or is gated by something else, for example not enabled while RPM > 0. The isolator's device-side VBUS is already isolated from the laptop; once bench step 0 shows where CN13 VBUS goes, wiring it (with the 1N5819G fallback) could be reconsidered, but it is not needed.

The display and alerts must run regardless of USB: the USB thread is outside the health supervision set; the render loop and the M4 publish loop are unchanged; a hot-plug storm must not extend the render loop (step 9). A port fault (short, noise, host crash) results in the USB device being stopped and, after a hold time, restarted; it never resets the chip. The M7 watchdog (300 ms) keeps supervising the render loop only.

### 4.2 Settings store
- **Where:** the QSPI NOR `storage_partition` (64 MB window, 512 Mbit part) already in the M7 board dts [verified]. Not internal flash: 128 KB sector erase is 2 s typ / 4 s max at x8, 1.8-3.6 s at x16, 1-2 s at x64 (DS12923 table 52) [verified] against 300 ms watchdogs, and a flash erase can stall the fetching core (RM0399 read-while-write behaviour **[unverified]**); endurance only 10 kcycles (table 53) [verified]. Not backup registers or backup SRAM: SB23 ties VBAT to +3V3 [verified, table 4], so they are lost with power [derived].
- **Caveat:** if the UI images are later put in memory-mapped QSPI (TCAN-3 notes consider it), an erase would stall the display. Keep settings in a region and a driver mode that cannot happen while the display is reading, or keep UI assets elsewhere. OPEN.
- **Format and commit (power-fail safe).** Two slots (A/B). Record = magic, format version, sequence number, payload, CRC-32. Write the **inactive** slot fully, read it back and verify the CRC, and only then does it count as current (the higher valid sequence wins). A torn write leaves the old copy valid. Zephyr's `kvss/nvs` and `zms` exist in this tree [verified, directory listing]; the choice is for ticket B; a hand-rolled 2-slot record is small enough to host-test with hand-computed vectors, as the ticket asks. Residual: what a QSPI power cut during erase does to neighbouring sectors is not in any source I read [unverified].
- **Edits are staged in RAM**, validated, then committed explicitly; unconfirmed critical changes revert after 60 s.
- **Factory reset:** returns the compile-time defaults (today's `dash_thresholds.h` values); also the result if both slots are corrupt (fail to defaults, report the fault on the screen's status/the port). Defaults are always in code, so a blank flash is safe.
- **Validation ranges:** in 1.1; the firmware also refuses a commit that would leave an alert unreachable (no "none" limit for oil/coolant/oil temp).
- **Write rate:** commit only on a host command, never periodic; counter of commits stored (endurance).

### 4.3 Brown-out and cranking
The dash's 5 V comes from a regulator behind F1/Q1/TVS; during cranking the 12 V can dip, and the settings store must not corrupt: guaranteed by the two-slot commit, not by timing. The firmware should also refuse a commit while the reset-cause record shows a brown-out in the last 5 s [derived suggestion]. No battery voltage is measured on the dash today (battery/boost/AFR show `--`, README), so a voltage-based gate is not available.

### 4.4 Firmware-update and gateway interlock (fail closed)
Block any update or CAN transmit unless **all** hold: RPM is a real measurement (`DASH_FLAG` rpm-valid bit, `dash_shared.h`) **and** equals 0 for a hold time, **and** speed = 0 (a real measurement), **and** key-on (the system is off with the key off, so key-on is true whenever the dash runs; a distinct ignition-on bit on the bus is still wanted so a stale bench supply is not mistaken for the car), **and** the M4 heartbeat is alive, **and** the software confirmation was given. "RPM or speed unknown/`--`" counts as running. **No physical arming switch (owner decision 2026-12-21).** Design ticket: TCAN-68 (OPEN: speed source, key-on signal, behaviour if conditions drop mid-flash).

### 4.5 Ethanol node read-only
Reading is allowed (the dash already receives 0x300). **No write path to the Ethanol node exists in v1.** A later unlock requires: the Ethanol node's own acceptance filter (TCAN-57), a deliberate multi-step unlock (typed confirm string at the host and on the dash + time limit), engine off, and logging of the event. Reason: a wrong ethanol value to the ECU can damage the engine in both directions (TCAN-2 journal "Why this matters", [verified, read]); the fail-safe design is the Ethanol node's, not the dash's, so the dash must never be a way around it. No new research was done here (settled in the TCAN-2 journal).

---

## 5. Protocol sketch (for the firmware tickets)

- **Transport:** USB CDC ACM, one logical stream. Binary frames, COBS-delimited (0x00 terminator) so resynchronisation after any garbage or a half-sent frame is trivial.
- **Frame:** `ver(1) | type(1) | seq(1) | len(1) | payload(0-60) | crc16(2)` with CRC-16/CCITT-FALSE over everything before it; max 66 bytes. The device ignores frames with bad CRC, bad length or unknown version.
- **Commands:** `HELLO` (fw version, build id, protocol version, active settings slot and sequence, interlock state); `GET_SET(id)`; `SET(id, value)` (staged, validated); `COMMIT`; `REVERT`; `FACTORY_RESET` (needs a two-step token returned by the device); `READ_FAULTS(index)`; `STATUS` (CAN state, link, freshness bits, reset cause); `CAN_MON(on/off)`, `CAN_TX(id, dlc, data)` (rejected unless armed, whitelisted, within the rate); `ARM` (a software confirmation; needs the interlock of 4.4 and a confirm on the dash screen, no physical switch); `UNLOCK_CRITICAL` (token, time limited). Responses echo `seq` with an error code (`OK`, `RANGE`, `LOCKED`, `ENGINE_ON`, `BUSY`, `CRC`).
- **Rate limits:** one request in flight, at most 20 requests/s, payload at most 60 bytes; excess is dropped with a counter, never queued without bound; the device never pushes unsolicited data faster than 10 frames/s except in CAN monitor mode (bounded ring, drop-oldest).
- **Never trusted:** every host field is range-checked; no pointers/lengths from the host are used without a bound; no command blocks the USB thread for more than a few ms.
- **Host tools:** a small Python script is enough for v1 (the repo already has scripts); no driver needed.

---

## 6. Parts and bench test plan

### 6.1 Parts (DigiKey US, live 2026-12-21; the owner has not ordered anything; no order is placed by this task)

| Item | DigiKey no. | Qty | Price | Stock | Note |
|---|---|---|---|---|---|
| Olimex USB-ISO isolator | 1188-1019-ND | 1 | 20.83 | 441 | module, no soldering |
| USB A-to-micro-B 150 mm shielded cable (data cable, VBUS to be cut) | 2987-DH-20M50057-ND | 1 | 1.18 | 27552 (per the to-buy list line 50, live 2026-12-21) | second unit; the first is the shield's J4 feed |
| USB A-to-B cable (laptop side) | owner probably has one; Olimex CABLE-USB-A-B-1.8M (Olimex site, 2.40 EUR) | 1 | | | low resistance, as the manual asks |
| Phase 2 panel extension (optional, after the bench) | 1568-15463-ND | 1 | 3.75 | 1142 | |
| Alternate isolator | 1528-1784-ND | 0-1 | 34.95 | 211 | only if documentation turns up |
| 1N5819G Schottky | 1N5819GOS-ND | owned | | | only if VBUS is ever wired |
| USB inline power meter (VBUS V/A) | **not searched, [unverified]** | 1 | | | any one that reads mA and V |

Owner already has: Rigol DHO804 scope, KA3005DE current-limited bench supply, multimeter [memory: owner bench equipment].

### 6.2 Bench test plan (owner; go/no-go table follows)
Order matters: lowest risk first, the car last. Use the KA3005DE current limit at about 1.5 A on the shield's J1 for every dash power-up (the shield draws about 1.3 A at 12 V with the LCD [estimate, shield notes 2]).

0. **JP8 and CN15, unpowered.** Dash unpowered, nothing plugged. For each JP8 position, meter continuity from CN15 pin 1 (VBUS), CN14 pin 1, CN13 pin 1 to the +5 V net (LD4 side; use the Arduino power connector CN3 pin 5, "5V", a 5 V output [verified, UM2488 table 8], or a +5 V point you identify from the silkscreen). Record which position connects which connector. Resolves the UM2488 contradiction. **Stop if CN13 VBUS reads connected to +5 V at the position used for CN15.**
1. **Cable.** Meter: A plug VBUS to micro-B plug VBUS must be open after cutting; D+/D-/GND continuous; GND to shield per intention; no pin shorted to another.
2. **Isolator alone, laptop connected, device side unconnected.** Also meter the **shield**: from the device-side A-receptacle shell to the laptop-side B-receptacle shell and to the laptop's GND: must be open (go). A shell bonded across the module would bypass the isolation entirely; the module's shell wiring is [unverified]. Meter the device-side connector: VBUS about 5 V, **resistance GND_dev to laptop GND (power off, unplugged)** open (megohms; note value); no continuity from the DC jack to anything you can reach. USB meter on the laptop side: idle current.
3. **PA5 / OTG power switch**, dash on its own 12 V, nothing in CN13: meter CN13 VBUS to GND (with the USB firmware running and with the board idle): must be about 0 V. If it shows 5 V the switch is enabled: stop and fix the firmware.
4. **Dash on 12 V alone** (no USB): baseline: 12 V current, 5 V rail, LD4, 3V3. Record.
5. **Isolated dongle plugged into CN13 (VBUS cut), laptop connected, car ON equivalent** (bench supply 13.8 V): current-limited supply current must not change by more than noise (record both ways), no change of the 5 V rail on the scope (AC coupled, 20 mV/div), CN13 VBUS about 0, no LD1/LD5.
6. **Hot-plug and unplug** the laptop-side and device-side cables 50 times each at 13.8 V and with the dash showing the demo: scope on the 5 V rail and 3V3 (trigger on dips), on CAN H-L if on a bus, and watch the screen: no reset (`boot: last reset cause` must not appear), no flicker, no CAN frame loss.
7. **Cranking profile**: supply 13.8 V -> 6 V for 0.5 s -> 13.8 V while the dongle is attached and enumerating, and while a settings commit is in progress (once firmware exists): no corrupt setting, no reset.
8. **Enumeration without VBUS**: dash firmware (ticket A) enumerates as CDC with CN13 VBUS open; check the 48 MHz clock (scope on the clock output pin, or host-side `usbmon`/analyser for re-enumeration errors) at 20 C and warm (hair dryer to about 60 C air at the board).
9. **Misbehaviour**: short D+ to GND and D- to GND on the device-side cable for 10 s, flood the CDC with garbage and with valid-looking commands, pull the cable mid-write: the display must not freeze, reset or lose alerts; the loop timing counter (render loop period) must not exceed its normal limit.
10. **Ground leakage**: laptop on its mains charger, dash on bench supply with the negative tied to a protective earth point (or not): meter the current in the GND wire of the device-side cable (series 1 ohm sense resistor, scope): expected about zero; and the same with the isolator removed (in a controlled way: only at 5 V supply, current limited at 100 mA and the dash unpowered) to show what the isolator buys. **Do not do the "no isolator" half with the car or a mains-referenced load.**
11. **In the car**, engine off first, then running, then a start: repeat 5-7 with the car's battery; only after steps 0-10 pass.
12. **Interlock** (once firmware exists): attempt a settings write, a CAN transmit and a flash with RPM unknown, at 0 RPM, and at running RPM (signal generator on the shield's RPM input per `dash-todo.md`).

### 6.3 Go/no-go

| Step | Go | No-go |
|---|---|---|
| 0 | CN15's JP8 position found and CN13 VBUS not tied to +5 V there | CN13 VBUS tied to +5 V: redesign (no VBUS wiring at all, already assumed; consider removing the cable's VBUS pin plug) |
| 1-2 | no VBUS through the cable; barrier open (megohms) | any continuity across the barrier or jack to the connector |
| 3, 5 | CN13 VBUS about 0 V; supply current change < 5 mA; rail ripple unchanged | VBUS present; any change in dash current from plugging |
| 6, 7, 9 | no resets, no flicker, no corrupt setting, render period normal | any reset or freeze |
| 8 | CDC enumerates at 20 C and hot, no CRC/clock errors | fails when warm (use PLL1Q or fix CRS) |
| 10 | measured ground current in the cable about 0 with the isolator | any measurable DC current |
| 11 | steps 5-7 repeat in the car | any of them fail |

### 6.4 Short owner checklist
Added in `docs/user-todo/dash-service-port-todo.md` (same steps, tickable).

---

## 7. Risks and what only the bench can retire

| Risk | Why unknown | Bench step |
|---|---|---|
| JP8 position for CN15; CN13/CN14/CN15 interconnect; U24/CN13 switch reverse behaviour | UM2488 contradiction; no schematic [verified absent] | 0, 3 |
| PA5 switch enable polarity and safe level | schematic missing | 3, firmware bring-up |
| Isolator real ratings, hot-plug, surge, ESD | ADuM4160 datasheet not read; module claims only | 6, 7, 10 |
| Isolator device-side powered while VBUS cut | module schematic not read | 2, 8 |
| USB works with HSI48/CRS or PLL1Q 48 MHz | HSI48 +-4.5 %, no CRS in the driver; USB_SEL code and CRS-to-SOF unverified | 8 |
| USB thread starves the render loop | firmware not written; M7 owns display and USB | 9 |
| QSPI power cut during erase; RM0399 flash behaviour | not in any source read | 7 |
| Zephyr `stm32_usb_pwr` loops with no timeout | verified in source | firmware (own thread) |
| Ground loop magnitude in the real car/garage | assumptions in 3.2 | 10, 11 |
| Dash CN13 ESD and shell grounding | schematic missing | 6 |
| ST-LINK high-speed through a full-speed isolator | not read | not needed for v1 (CN14 stays bench-only) |
| Interlock signal (no ignition bit; RPM unknown counts as engine-on) | design gap | 12; ticket A |
| **Back-drive with VBUS cut:** the dash cannot tell whether the isolator is powered; with the isolator fixed in the enclosure and no laptop attached, the dash's D+ pull-up (RPUI 900-1600 ohm, DS12923 table 113 [verified]) would drive roughly 2-3.6 mA (3.3 V / 1.6 k to 3.3 V / 0.9 k) into an unpowered ADuM4160 side [derived, assumes a 3.3 V D+ and a clamped input] | ADuM4160 datasheet not read; module circuit unknown | new: laptop unplugged, measure CN13 D+ voltage and current with the dongle plugged into CN13 |
| No firmware yet | this task is design only | all firmware steps |

Static checks and this document are not hardware tests.

### Follow-up tickets (recommended)
**Created 2026-12-21 (Jira):** TCAN-65 phase 1 (A + B + C below), TCAN-66 phase 2 CAN gateway (D), TCAN-67 phase 3 flashing design, TCAN-68 interlock design, TCAN-69 flash Dash, TCAN-70 flash Datalogger, TCAN-71 flash Ethanol (last, read-only until a safety design); TCAN-64 (JP8) blocks TCAN-65. All linked to TCAN-63 and under TCAN-14.

- **A. Firmware: USB device on the M7** (overlay, `zephyr_udc0`, clock fix, PA5 forced off, CDC ACM, protocol skeleton, thread priority below render). Depends on the bench steps 0, 3, 8.
- **B. Settings store**: validation ranges, two-slot QSPI commit, CRC, factory reset, host tests with hand-computed vectors and mutation checks (the ticket asked), cross-core settings block.
- **C. Isolation hardware**: buy the isolator and cables, make and verify the VBUS-cut cable, bench steps 1-7, 10; panel connector after the bench.
- **D. CAN gateway** (monitor first, whitelist, rate limit, interlock). Needs TCAN-29/57.
- **E. Flashing over the port**: design ticket and per-node tickets, Ethanol last.
- **F. Update the shield notes and to-do**: replace "JP8 = USBPWR [verified]" with the result of step 0.

---

## 8. Independent-audit checklist (can-node-entry-connector gate)

Run by a different agent in fresh context on the committed files; assume this document has errors. No new board is designed here, so board items are N/A, but the power and ground design is audited before the isolator is mounted.

1. **Rule checks (ERC/DRC/parity):** N/A: no PCB or schematic changed in TCAN-63. Verify the diff touches only `docs/`.
2. **Independent netlist / pin check:** CN13 pin table (VBUS, D-, D+, ID, GND), PA11/PA12/PA9/PA10/PA5/PH11 against UM2488 tables 9 and 17 and DS12923 AF tables; the Olimex connector pin assignment (manual) and the cable; **recheck the JP8 contradiction against the schematic once it is obtained**.
3. **Pin 1/polarity:** cable VBUS/GND orientation (micro-B and A plugs), Schottky anode if ever fitted.
4. **Limits (gate item 4 applies directly): "no second ground path through USB".** Confirm that the only conductors crossing laptop to car are D+/D-/GND-of-the-isolated-side and the shield, with the barrier between; worst-case voltages (24 V jump start, reverse battery, 14.8 V charging) across the isolator's car side; the barrier ratings against the module and chip sheets (read the ADuM4160 datasheet); reverse polarity; shorted D+/D-; what the firmware does at reset (PA5 level at boot, USB pull-up before the thread starts).
5. **Connector rule:** the dash's single Deutsch/KK J1 remains the only 12 V/CAN entry; the USB port is a separate non-12 V connector and carries no 12 V (checklist item 1 of the skill). N/A for J1 changes: none.
6. **Fab outputs:** N/A (no PCB).
7. **Hand-solder and buy list:** everything is a module or a cable, no soldering; the to-buy list and invoices checked (1N5819G owned, the second Cvilux cable to buy); owner-made cable: cutting a wire is not soldering.
8. **Mechanical:** the panel position, standoff height (shield notes 8), cable bend, strain relief: unmeasured, list.
9. **Bench-only risks:** section 7 each tied to its step; plain statement that static checks are not hardware tests.
10. **Extra items for this port:** (a) the firmware requirements (PA5 off at boot, USB thread priority, not health-supervised, fail-closed interlock, read-only Ethanol, 48 MHz source chosen and tested warm); (b) every tag in this document re-derived from the cited page, especially the [derived] vbus_sensing and PLL arithmetic; (c) the ticket's acceptance list (runs unchanged plugged/unplugged/failed port, no back-feed measured, settings survive power cuts, Ethanol unchangeable, nothing flashed while running).

Verdict is READY TO ORDER / READY AFTER THESE FIXES / NOT READY, each item PASS/FAIL/CANNOT VERIFY. No order is placed and nothing is merged without the owner.

---

## 9. Owner decisions and open questions (2026-12-21)

Answered by the owner on 2026-12-21 (the design text above was revised to match):
1. **Power:** the whole system is off with the key off, like a car radio: switched 12 V, no constant feed. The port never powers the dash (VBUS wire cut). "Car off" settings work only on a bench supply.
2. **Plug and play, no physical arming switch**, like a Cobb Accessport or Haltech: plug the laptop in and it works. Safety comes from CAN-data interlocks (flashing only with RPM = 0 and speed = 0 and key-on) plus software confirmation (4.4, TCAN-68).
3. **Scope:** settings and logs (phase 1, TCAN-65), CAN gateway (phase 2, TCAN-66, monitor-only first), flashing and updating any node over the port (phase 3, TCAN-67): CAN bootloader per node, messages in the reserved 0x600-0x6FF block, two firmware slots with rollback, image CRC/signature check. Order: Dash (TCAN-69), Datalogger (TCAN-70), Ethanol last (TCAN-71). Ethanol drives an ECU analog input, so it stays read-only until a separate safety design (automotive-safety-research, verified sources, grill before code).
4. **In-car dash update over the port is wanted**, not only bench ST-LINK.
5. **Laptop:** Samsung; the charger prong type is unknown (two or three prong decides the ground-loop scenario, see 3.2). Still to check.
6. **Buy now:** Olimex USB-ISO (1188-1019-ND) and one more Cvilux DH-20M50057 cable (2987-DH-20M50057-ND). Re-checked live 2026-12-21: Olimex $20.83, 440 in stock, manual says USB 2.0 full speed 12 Mbit/s (ADuM4160), which is enough for CDC and a monitor-first CAN gateway (CAN is 500 kbit/s); Cvilux $1.18, 27464 in stock. Both are on `docs/user-todo/to-buy.csv`. Nothing is ordered.
7. **JP8 silkscreen:** the owner does not yet know what JP8 is. Still open (TCAN-64). Do not guess position names; the to-do now explains how to find it.

Still open: how the dash notices a plug with VBUS cut (4.1), the key-on/speed signals (4.4), the settings region versus memory-mapped QSPI (4.2), the Samsung charger type.
