# TCAN-65: how the dash detects a laptop on the service port

Date: 2026-12-22. Research only: no firmware, no PCB edit, no order. Follows `2026-12-21-tcan63-dash-service-port.md`.

**[verified]** = read in the named document this session. **[derived]** = my arithmetic or inference from verified facts. **[unverified]** = not read or not obtainable.

## Answer

Keep VBUS away from CN13 as a power wire, but let the dash **see** it: join the cut VBUS wire through **10 k**, and add **22 k** from the dash side of that joint to GND. CN13 pin 1 is wired straight to **PA9** [verified], so firmware reads PA9 as a plain GPIO input and calls `usbd_enable()` when it is high and `usbd_disable()` when it is low. Plug and play, no button, two resistors.

## The premise

- **The laptop does not need the VBUS cut for protection.** Without the DC jack, the Olimex makes its device-side 5 V with an isolated DC-DC fed by the laptop (manual Rev E p.2) [verified]. The dash cannot push current back into the laptop through it [derived].
- **The cut (or a resistor) still protects the dash**, for the reasons under option C.
- **VBUS is not needed to enumerate**, so TCAN-63's cut cable could already be plug and play with USB always enabled. The catch is new: with the laptop unplugged the isolator's device side is unpowered, and the dash's D+ pull-up then drives into it. The ADuM4160 limit on that side is VDD2 + 0.5 V (datasheet Rev D p.7, Table 7) [verified]. Current is small (about 2 to 3 mA, TCAN-63 section 7) but it is outside the rating.

## Facts

| Fact | Source |
|---|---|
| CN13 pin 1 = PA9 = U23 output = JP8 pin 5 = anode of D13; 4.7 uF (C173) to GND; R221 47 k / R220 22 k drive LD1 | MB1381 schematic B-04, PDF pages 7 and 18 [verified] |
| ID goes to PA10; D+/D- to PA12/PA11; connector shield tied straight to GND; ESD array U25 USBLC6-4SC6 | same, page 7 [verified] |
| D13 (BAT60J) feeds the ST-LINK 3V3 regulator from CN13 VBUS | same, page 18 [verified] |
| U23 STMPS2151STR: EN = PA5 with 10 k pull-down (R213) | same, page 7 [verified] |
| STR version is active high (so off by default); Hi-Z against reverse current when off; reverse current if on and OUT > IN | ST STMPS2141/51/61/71 datasheet DocID013793 Rev 7, p.1 and section 3.4 p.10 [verified] |
| **JP8:** 1-2 ST-LINK, 3-4 CN15 (`5V_USB_PWR`), 5-6 CN13 (`VBUS_FS2`), 7-8 PoE, 9-10 E5V, 11-12 charger | MB1381 page 18 [verified] |
| PA9 is FT_u; FT pin maximum is min(VDD...) + 4.0 V, so **4.0 V with the dash unpowered** | DS12923 Rev 3 p.76 and p.100 Table 10 [verified] |
| VBUS sensing can be overridden in software (BVALOEN/BVALOVAL; VBDEN off) | RM0399 Rev 5 p.2777 and p.2799 [verified] |
| With `vbus_sensing_enable` = 0 the HAL sets that override and soft-disconnect | `stm32h7xx_ll_usb.c`, `USB_DevInit` [verified] |
| Zephyr `udc_stm32.c` has no VBUS detection setting; enable calls `HAL_PCD_Start`, disable calls `HAL_PCD_Stop`; the device stack publishes reset, configuration, suspend and resume messages | Zephyr tree (v4.4.99): `udc_stm32.c`, `usbd_core.c`, `usbd_ch9.c` [verified] |
| ADuM4160 attaches the laptop-side pull-up under control of its PIN input, which may be tied to VDD2 or to the peripheral's pull-up | datasheet p.8 and p.10 [verified] |
| How Olimex wires PIN, and which chip it uses (the approval figures match the ADuM4160) | [unverified]: Olimex publishes no design files (manual p.8) |

Limits on these sources:
- The schematic is marked variant H750XB, revision **B-04**. The owner's board reads MB1381-H745XI-**B03** (TCAN-33 journal). Same PCB family, but confirm with the meter [unverified for B03].
- The ADuM4160 sheet is ADI Rev D from a distributor mirror (`cdn.components.ru/media/PDF/2510751.pdf`); analog.com timed out.

## Options, ranked

**A. Resistor sense in the cable (recommended).**
- PA9 = 2.94 V at 4.75 V VBUS and 3.24 V at 5.25 V, including the board's LD1 network; 2.8 to 3.4 V with 5 % resistors [derived]. That is above the 2.31 V (0.7 x VDD) input-high level and below the 4.0 V unpowered limit.
- At most about 0.5 mA can reach the board, so it cannot power it, even with JP8 on 5-6 or PA5 driven on [derived].
- With the dash unpowered D13 pulls the node lower still. With the dash on, the board's own 5 V source reverse-biases D13 [derived].
- LD1 may glow faintly. That is expected.
- No change to the dash, its headers or JP8.

**B. Cut wire, USB always enabled.** No parts and probably works. But: over the isolator's rating while unplugged, pull-up without VBUS (against the USB 2.0 rule [unverified, spec not read]), and unplug may show up as a bus reset rather than suspend [derived], so "laptop present" would need a protocol timeout. Fallback only.

**C. Uncut cable.** Simplest sensing, rejected: about 5 V on PA9 when the dash is off (over 4.0 V), the laptop powers the ST-LINK section through D13, a JP8 jumper on 5-6 would power the whole dash from the isolator, and PA5 on would fight it.

**D. Divider to a spare header GPIO.** Same result as A with an extra wire out of the cable. No benefit.

## Parts (nothing ordered)

| Item | DigiKey no. | Price | Stock (2026-12-22) |
|---|---|---|---|
| 10 k, 1/4 W, axial (CF14JT10K0) | CF14JT10K0CT-ND | 0.10 | 378832 |
| 22 k, 1/4 W, axial (CF14JT22K0) | CF14JT22K0CT-ND | 0.10 | 8230 |

Check what is already owned first. Also heat-shrink, plus the isolator and the second Cvilux cable already approved.

## Firmware requirements (for the TCAN-65 firmware work)

- PA9: GPIO input, internal pulls off. Debounce about 100 ms. High: `usbd_enable()`. Low: `usbd_disable()`.
- Keep the Zephyr default (sensing off, B-valid override). Do not turn on VBDEN.
- PA5 stays low.
- Do all of it outside the render loop (TCAN-63 4.1). The 48 MHz clock gap (TCAN-63 2.3) is unchanged.

## Bench test (proves it)

Dash on its own supply, multimeter and scope. Steps 1 to 3 need no firmware.

1. Cable, unpowered: A-plug VBUS to micro-B pin 1 reads 10 k; micro-B pin 1 to GND reads 22 k; D+, D-, GND continuous.
2. Dash **off**, isolator and laptop connected: micro-B pin 1 (CN13 VBUS) below **4.0 V** (expect well under 3.4 V); no dash LED other than possibly ST-LINK ones; dash +5 V rail about 0 V.
3. Dash **on**, JP8 on its normal position: CN13 VBUS **2.8 to 3.4 V** plugged, below 0.8 V unplugged; dash supply current change under 5 mA.
4. With firmware, three orders, 10 times each: dash on then plug; plug then dash on; unplug and replug while running. The serial port must appear every time without touching anything else, and USB must be disabled within 1 s of unplugging. **"Plug then dash on" is the one that can fail**: if Olimex ties PIN to VDD2, the laptop sees a device before the dash is ready and may give up [derived]. If it fails, the rule becomes "key on, then plug", or the isolator has to change.
5. Unplugged, USB disabled: scope D+ at CN13: flat at 0 V, no 3.3 V pull-up.

Go: all five pass. Then continue with TCAN-63 section 6.

## What this changes in TCAN-63

- The data cable is no longer "VBUS open": it is VBUS through 10 k with 22 k to GND. Its go/no-go "CN13 VBUS about 0 V" becomes the values above. **This revises the owner decision "VBUS never wired" (section 9) and needs the owner's OK.**
- JP8 positions are now known from the schematic (TCAN-64): CN15 is **3-4**. TCAN-63 step 0 becomes a confirmation on the B03 board. CN13 VBUS reaches +5 V only through JP8 5-6 or U23.
- PA5 polarity, CN13 ESD part and shield grounding are no longer unknown.
