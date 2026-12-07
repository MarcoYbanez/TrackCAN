# 2026-12-06 TCAN-31: flex-fuel sensor supply current (fuse sizing for F1/F2)

Question: how much current does the Continental flex-fuel sensor (GM 13577429, Continental SE1004S) draw from 12 V?
The answer sizes the ethanol carrier's sensor PTC **F2** (Bourns MF-RHT050, 0.5 A hold, an estimate) and checks
main fuse **F1** (1 A slow-blow 5x20) before the parts list is ordered.

## Result: no verified source found

No Tier 1-2 source gives the sensor's supply current. **[unverified]**: the 0.5 A hold on F2 stays an estimate.

## What each source states, and does not state

- **[verified] Continental "Flexfuel Sensor Electrical Interface Information"** (`assets/FFS01 (3).jpg`, one page):
  open-collector output, pull-up 1.2 to 3 kOhm to 3.3 to 18 V. The diagram labels the supply pin "Vcc".
  **Not stated:** supply current, supply voltage range, output sink current, fuse.
- **[verified] Continental Aftermarket "OE Flex Fuel Sensors" sheet** (Oct 2023,
  https://www.continental-aftermarket.com/media/4406/oe_ffs_conti_oct_2023.pdf, page 1, text extracted with pypdf):
  lists "SE1004S 13577429 Flex Fuel Sensor" and the GM applications. **Not stated:** any electrical value.
- **[doc] Raceworks FSA-022 datasheet** (https://raceworks.com.au/wp-content/uploads/2019/08/LR-RWORKS-DATA-FSA-022.pdf,
  page 1, "Wiring details"): "1 Vcc – Battery 12V". It names the part "Genuine Continental VDO 13577394", a different
  number. **Not stated:** current.
- **[doc] Emtron Resource Centre, Ethanol Content Sensor (Continental)**
  (https://docs.emtronaustralia.com.au/sensors/datasheets/ethanol-content-sensor/index.html, "Wiring" table):
  pin 1 "12V or ECU 8V Out". **Not stated:** current, range.
- **[doc] The owner's sensor is Summit Racing SUM-196305 "OEM GM Flex Fuel Sensor"** (owner, 2026-12-06).
  https://www.summitracing.com/parts/sum-196305, "Overview": GM/Buick/Cadillac/Chevrolet/GMC 2011 and up, "made from
  factory materials and specs". **Not stated:** voltage, current, output type, connector, pin count, which GM part
  number it replaces, or that it is made by Continental. So the Continental sheets above describe it only if it is
  a copy of the same GM part: confirm the pinout on the bench before wiring J2.
- **[doc] MS3X V3.0 Hardware Guide** (2016-11-13), section 3.4.8 "Flex / Switch input", page 35
  (http://www.msextra.com/doc/pdf/html/MS3XV30_Hardware-1.4.pdf/MS3XV30_Hardware-1.4-35.html): sensor wires
  "Ground (GM = white...)", "+12 Volt supply (GM/Ford = pink)", "Output signal, (GM = purple...)", listed "Looking into
  sensor connector from left". **Not stated:** current, fuse, pull-up value, pin numbers. Its left-to-right order
  (GND, +12 V, signal) is not the same as the pin-number order on the Emtron/Raceworks pages (1 = Vcc, 2 = GND,
  3 = out): either the pin numbers do not run left to right, or one page is wrong. Read the pin markings on the
  sensor itself before wiring J2.
- **[doc] GM part numbers** (MR2 Owners Club post quoted on miataturbo.net, "E85 Continental Flex Fuel Sensor Info",
  2016): 13577394 large, 13577379 medium, 13577429 small, 12570260 older all-metal sensor; connector Delphi GT 150
  series 13519047, pigtail harness 13352241. Not cross-checked against GM.
- **[doc] GM Service Bulletin 18-NA-365** (NHTSA MC-10156901-9999, Feb 2019) turned out to be about fuel level
  sensors, not the flex-fuel sensor. Nothing relevant.
- Leads only (forums and reseller pages, not cited as fact): a 9-18 V supply range (DIYEFI forum), and an HP Academy
  forum thread where the poster could not find the current either. An MSExtra thread ("Microsquirt V3 wiring for
  GM/Continental flex fuel sensor: 5v or 12v?", 2022) reports ECU resets when the sensor was powered from the 5 V
  reference, so the sensor may draw more than a few mA; nobody there measured it. A bench-test blog (ifixshit,
  2018) used 12 V and a 2.2 kOhm pull-up and saw 50 Hz with the sensor empty; no current given.

Searched: Continental and Continental Aftermarket pages, GM part numbers 13577429 / 13577394 / SE1004S with
"supply current", "current consumption", "mA"; ECU-maker docs (Emtron, MoTeC forum, Haltech, Link, Zeitronix, Holley).

## What this means for the fuses [estimate]

- **F1 (1 A slow-blow):** sized against the board's own load, about 0.3 A from the design notes. It does not depend on
  the sensor current unless the sensor draws hundreds of mA, which a frequency-output sensor is not expected to.
- **F2 (0.5 A hold PTC):** cannot be checked without the sensor's current. A PTC's hold current must sit above the
  sensor's worst-case draw (including any power-up surge), and its trip current well below F1's rating, so a sensor
  short trips F2 first. Both PTC figures come from the Bourns datasheet, which has not been read for this.

## Next step (owner, bench)

Measure it: bench supply at 12.0 V, current limit 200 mA, multimeter (mA range) in series with sensor pin 1, pin 2 to
ground, a 2.2 kOhm pull-up from pin 3 to 5 V. Read the current at power-on and after 1 minute, then repeat at 14.5 V
(charging voltage). Added to `docs/user-todo/ethanol-carrier-todo.md`.

## 2026-12-07 Fuse review: nuisance trips and what the ECU sees

Owner's requirement: plugging the node in must not blow a fuse, and a fuse event must not cause bad ethanol
reporting to the ECU.

### Bourns MF-RHT050 (F2) [verified]
Bourns MF-RHT datasheet (https://www.bourns.com/docs/Product-Datasheets/mf-rht.pdf), page 1, "Electrical
Characteristics": Vmax 30 V, Imax 40 A, Ihold 0.5 A and Itrip 0.92 A at 23 C, resistance 0.48 ohm min / 1.10 ohm max
(1 h post-trip), trips within 2.5 s at 2.5 A, tripped dissipation 0.9 W, AEC-Q200. Page 2, "Thermal Derating Table":
hold current 0.68 A at -40 C, 0.50 A at 23 C, 0.34 A at 70 C, **0.28 A at 85 C**, 0.12 A at 125 C. Page 8: do not pot
or tightly enclose it (it expands when tripped).

### F1, 1 A time-lag 5x20 [doc]
Schurter FST 5x20 (0034.3117 = 1 A, 250 V, time-lag, IEC 60127-2) per distributor listings; Schurter's own
datasheet did not load. The pre-arcing time table was not read. **[unverified]** from memory of IEC 60127-2 time-lag
sheets: no blow at 1.5 x In for an hour, blows within minutes at 2.1 x In, tens of ms at 10 x In.

### Nuisance trips in normal use [estimate]
- F1: board draw 0.15-0.3 A (audit_pcb.py estimate) is 3-6x below the 1 A rating. Plug-in inrush into C1 (100 uF):
  I2t = C V^2 / (2 R) = 100e-6 x 14.4^2 / (2 x 0.2 ohm) = about 0.05 A2s, against about 3.3 A2s melting I2t quoted
  for this fuse (distributor table, column headers lost: [unverified]). Not expected to blow on plug-in.
- F2: safe at 85 C as long as the sensor draws well under 0.28 A. Sensor current is still unmeasured.

### What the ECU sees when a fuse opens [estimate, from the TCAN-2 decisions]
- **F2 opens:** the sensor loses power, the frequency stops, firmware holds the last qualified value until key-off
  and raises the dash alert (TCAN-2 journal, "Hold time"). The ECU keeps a sane value. Acceptable.
- **F1 opens:** the whole node is off, including the DAC. The DAC output then follows the unpowered module, near
  0 V (not measured), and the ECU cannot recognise that as a fault (TCAN-2: the tune probably cannot treat an
  out-of-range voltage as a fault). On E85 that reads as low ethanol, the lean direction. **F1 must never open in
  normal use, and a sensor fault must be cleared by F2, not F1.**
- **Hard short on the sensor 12 V wire:** fault current is limited only by F2's 0.48-1.1 ohm and the wiring, so
  roughly 10-25 A. At 10-25 x In the 1 A time-lag fuse can melt in tens of ms, likely before the PTC trips.
  The design notes already say "a hard short may still blow F1 first". This is the case that turns a cheap
  sensor-wire fault into the dangerous F1 outcome.

## 2026-12-07 Sensor current found

- **[verified] Link ECU, "Ethanol Content Sensor (ECS)", SKU 101-0034**
  (https://linkecu.com/products/ethanol-content-sensor-ecs, "Highlights" / "Electrical", read in the browser):
  "Genuine Continental Flex Fuel Sensor". "Operating Voltage Range: 9-18V", "Maximum Input Voltage: 18V",
  "Maximum Continuous Current Draw: 20mA". Output 50-150 Hz = 0-100 % ethanol, 1-5 ms pulse width = -40 to 125 C.
  Tier 2 (ECU maker's product documentation). **Not stated:** power-up surge.
- Applies to the owner's Summit SUM-196305 only if it is the same GM/Continental part; Summit does not say.
  A quick bench reading confirms it (to-do kept).

### F2 sizing with 20 mA [estimate from verified numbers]
MF-RHT050 hold current is 0.28 A at 85 C and 0.12 A at 125 C (Bourns, page 2). 20 mA is 14x below the 85 C hold
and 6x below the 125 C hold: F2 will not nuisance-trip from the sensor's own current anywhere in its temperature
range. Keep MF-RHT050; a larger PTC would only make a sensor fault more likely to blow F1 first.

### New finding: sensor maximum input 18 V
Link states 18 V maximum input. D3 (1.5KE24A) only starts conducting around 22.8 V (breakdown min, unverified for
this exact part) and clamps near 33 V, so a load-dump or 24 V jump-start can put more than 18 V on the sensor
through F2. Not a fuse question; listed as an open item.
