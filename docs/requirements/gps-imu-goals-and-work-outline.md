# TrackCAN — GPS/GNSS and IMU Goals & Work Outline

**Project:** TrackCAN, 2002 Subaru WRX street/track telemetry system  
**Revision:** D — confirmed Teensy 4.1 host, selected modules, PCB integration and CAN schema  
**Purpose:** Input for Claude Code to develop an actionable engineering backlog, architecture proposal, implementation plan, CAN messaging schema, local component reference library and verified edits to the existing PCB design.  
**Project stage:** Development boards and bench prototyping; selected GNSS and IMU breakout modules; integrate directly into the existing Teensy 4.1 data logger PCB.

## 1. Mission

Add a synchronized GPS/GNSS and six-axis IMU capability to TrackCAN so that the driver can measure vehicle motion on track, independently of the ECU's wheel/vehicle speed, and correlate those measurements with engine telemetry.

Build a reliable, repeatable platform for post-session driver analysis and live dash telemetry. The intention is not to build a navigation system, autonomous vehicle controller or a commercial-grade inertial navigation product.

The primary design priorities are accurate timestamps, reliable data capture, a useful track-analysis workflow, compact packaging and straightforward integration with the existing TrackCAN network. Minimize cost and unnecessary hardware without compromising measurement quality.

## 2. Intended capabilities

### Primary requirements

1. Obtain GNSS position, ground speed, course-over-ground, time and fix quality.
2. Obtain longitudinal and lateral acceleration and three-axis angular velocity, especially vehicle yaw rate, using a six-axis IMU.
3. Synchronize GNSS, IMU and existing TrackCAN engine/vehicle data onto a common time base suitable for reliable overlays and comparisons.
4. Record raw or minimally processed sensor data alongside processed data through the existing telemetry logger.
5. Enable track mapping and lap timing using GNSS coordinates, timestamps and a configurable start/finish line.
6. Support analysis of braking points, acceleration zones, cornering G, yaw rate, speed traces and consistency between laps.
7. Make GNSS speed and selected motion measurements available to the digital dash over the existing CAN network.
8. Support exporting synchronized data for later analysis and video telemetry overlays.

### Secondary / later capabilities

- Sector timing, comparison with a reference lap and eventual live lap delta.
- Estimate vehicle roll/pitch and gravity-compensated acceleration where practical, with clear uncertainty and validity handling.
- Explore longer-term GNSS/IMU fusion, improving short-term motion estimates through GNSS interruptions. Characterize accuracy before relying on the result.
- Provide laptop-assisted diagnostics, calibration, configuration and log retrieval using existing USB/CAN tooling where practical.
- Consider a shared sensor acquisition platform for future TrackCAN nodes, without requiring unnecessary features in the first build.

### Out of scope for the first release

- Autonomous driving, steering/brake/engine actuation or replacement of factory safety systems.
- Suspension/chassis instrumentation, tire temperature and knock audio.
- RTK corrections, dual-antenna heading, absolute heading while stationary, or survey-grade position unless later justified.
- Designing a new bare-chip MCU/GNSS/IMU PCB or ordering fabrication before validation and owner approval. Extending the existing PCB to accept complete development/breakout modules is explicitly in scope.
- A polished video editor, proprietary race analytics clone or full live predictive timing product.

## 3. Existing ecosystem and constraints

| Existing component | Role / integration context |
|---|---|
| STM32H745I-DISCO | Digital dash, LVGL UI on Cortex-M7; planned Cortex-M4 RPM/VSS capture and CAN handling. Preserve these priorities. |
| Teensy 4.1 | **Owner-confirmed host MCU for GNSS and IMU**, existing telemetry logger / sensor acquisition platform; Zephyr used in the project. MCP3208 SPI ADC already bench-tested. Retain CAN reception, SD logging and all existing acquisition functions. |
| RP2040 CAN Feather | Existing planned ethanol-content/temperature node. Its onboard Classical CAN controller must not be assumed to work on a bus transmitting FD frames. |
| TrackCAN network | Planned CAN-FD backbone, external transceivers, Deutsch DTM connectors, end termination and a shared ground reference. Respect the existing network design and confirm actual implementation. |
| Existing sensor channels | RPM, VSS, boost, wideband AFR, oil pressure, oil temperature, coolant temperature and ethanol content/temperature; possible fuel pressure and voltage logging. |
| GPS/IMU hardware | SparkFun NEO-M9N SMA breakout GPS-17285 (previously selected); TDK InvenSense EV_ICM-42688-P evaluation board (owner-confirmed DigiKey 1428-EV_ICM-42688-P-ND). See Section 4 for the exact hardware baseline. |
| Mechanical | Compact, 3D-printed housings and robust mounting are preferred; development boards are the current stage. |

The GPS/IMU work shall fit into the existing architecture instead of unnecessarily replacing the dash or logger.

## 4. Hardware baseline and integration decisions

### Selected hardware — use these, do not reselect

| Function | Manufacturer / exact module | Orderable reference |
|---|---|---|
| Host MCU | PJRC Teensy 4.1 (existing data logger development board) | Owner-confirmed; reuse existing hardware and logger PCB |
| GNSS | SparkFun GPS Breakout — NEO-M9N, SMA (Qwiic), SKU GPS-17285 | DigiKey 1568-17285-ND; [SparkFun board documentation](https://www.sparkfun.com/sparkfun-gps-breakout-neo-m9n-sma-qwiic.html) |
| Six-axis IMU | TDK InvenSense EV_ICM-42688-P evaluation board, based on ICM-42688-P | **DigiKey 1428-EV_ICM-42688-P-ND — explicitly confirmed by the owner**; [DigiKey evaluation board](https://www.digikey.com/en/products/detail/tdk-invensense/EV-ICM-42688-P/18634550) |

These are complete module/evaluation boards, not bare ICs. Do not substitute the DK-42688-P development kit, a different ICM-42688-P breakout, or another GNSS board. Use the exact board revision, pin arrangement, mechanical drawings and connection requirements of the selected parts. The GNSS SMA antenna must be compatible with this particular board; the previously discussed u-blox ANN-MB-00 is a candidate, not a confirmed antenna purchase.

**Fixed host architecture:** The existing Teensy 4.1 data logger shall directly acquire both GNSS and IMU data alongside its existing sensor acquisition, CAN reception and SD logging responsibilities. Do not propose a separate GPS/IMU MCU or replace the Teensy. Inspect the current Zephyr firmware, device tree, board pinout and existing PCB before allocating peripherals.

- Identify available UART, hardware timer/capture resources for GNSS PPS, SPI and interrupt inputs for IMU data-ready, and any DMA resources as appropriate. Verify Teensy pin multiplexing, logic levels and actual Zephyr driver support.
- Preserve the bench-tested MCP3208 ADC interface and other existing circuits; evaluate whether to share SPI or use a separate available bus based on latency, chip-select isolation, supported bus modes and scheduling.
- Benchmark concurrent GNSS/IMU acquisition, existing analog sensors, CAN traffic and SD writes; measure CPU, RAM, queue depth, worst-case acquisition latency, throughput and dropped samples. Use bounded buffers and avoid blocking real-time acquisition during storage stalls.
- Log locally acquired GNSS/IMU samples directly in the logger's synchronized data stream alongside received CAN data; publish selected signals over CAN for the dash and other consumers. Do not require a CAN loopback to store locally acquired data.
- Investigate any resource or electrical conflicts and provide evidence-based integration recommendations within the selected Teensy architecture. Escalate genuine blockers to the owner instead of silently switching MCUs.

The exact GNSS and IMU modules above are already chosen. Confirm their achievable update rates, antenna compatibility, board revisions, interfaces and final mounting location against manufacturer documentation. Do not reopen the sensor selection unless a documented incompatibility requires owner approval.

Use existing protected vehicle power architecture or a properly protected and regulated supply. A development board is not inherently qualified for automotive transients, vibration or heat. Keep bench prototypes off raw vehicle power until integration protection is validated.

### 4.1 Required PCB modification: direct installation of GNSS and IMU modules

**Owner direction:** Claude should use the owner-selected GNSS and IMU modules, make evidence-based integration recommendations, and implement those recommendations in the existing TrackCAN PCB design, not merely suggest wiring or draft a future PCB specification. The preferred solution is to extend the existing board so that complete, preassembled through-hole GNSS and IMU modules can be plugged into or soldered onto the carrier without loose jumper wiring. Retain the existing Teensy 4.1 data logger as the fixed host MCU.

1. Inspect the actual KiCad project, schematics, PCB, BOM, design constraints and firmware to locate the existing Teensy 4.1 logger/sensor acquisition PCB to modify. If the board source is missing or multiple revisions exist, resolve the ambiguity with the owner before editing the wrong board.
2. Use the selected GNSS and IMU modules from Section 4 and verify them using the archived manufacturer documents. Confirm actual header pitch, number of pins, pin numbering and orientation, board outline, installed height, logic/supply requirements, driver support and exact board revision. Do not replace the selected boards. If the actual header geometry or mounting arrangement prevents direct installation, document the issue and propose a compatible mounting solution for owner review.
3. Modify the existing schematic and PCB source to accept both modules directly. Add plated through-hole header/socket footprints or suitable module-specific through-hole footprints matching the selected modules. Provide pin-1 and module orientation markings, IMU vehicle-axis markings, and optional retention/support where vibration requires it. Check whether headers are supplied or must be added. Do not assume identical pin spacing, polarity, voltage or pinout across similarly named breakouts.
4. Extend the board outline as needed for the actual module dimensions, mounting, connector access, and routing, while minimizing footprint and enclosure volume. Reuse the existing layout and mounting scheme as far as practical; preserve established power, CAN, ADC and other sensor circuits. Keep a mechanical record of before/after dimensions and any moved parts. Ensure module insertion/removal, cable strain relief, antenna connector access, USB/service access, standoff and enclosure clearance, and keepouts above/below the modules. Favor a rigid, repeatable IMU attachment; avoid relying on unsupported headers alone if mounting or vibration would compromise measurements.
5. Route the required GNSS signals (typically UART TX/RX and hardware-timer PPS, plus reset/enable if applicable) and IMU signals (prefer SPI SCK/MOSI/MISO/CS and data-ready/interrupt, or justify another interface). Provide documented power and ground, accessible test points for key power and timing signals, and any required pull-ups, level shifting, protection or decoupling. Confirm module-specific voltage limits, power budget, temperature constraints, pin mux, available peripherals, DMA/interrupt resources and absence of conflicts with existing sensors. Preserve existing vehicle-power and CAN protection; never feed raw vehicle battery voltage into a module supply.
6. Respect module-specific RF/antenna requirements, ground/keepout guidance, supply noise constraints and sensitivity to switching regulators and clocks. Keep GNSS antenna placement practical for the car; ensure the selected antenna, bias supply and connector are compatible. Provide suitable decoupling, ground returns and clean signal routing for reliable PPS and IMU data acquisition.

**Deliverables:** Updated editable schematic and PCB files, any required project-local symbols/footprints/3D-model references, updated BOM, verified pin map for firmware, board dimensions/installation drawings, annotated top/bottom renders, design review/change summary, and verification evidence below. Maintain a reviewable diff against the original design. Avoid unnecessary redesign of working circuitry.

### 4.2 Required design verification before fabrication

Claude must verify both the modified circuits and the preservation of existing PCB functions:

- Capture baseline schematic ERC and PCB DRC results before changes; repeat checks after edits using the project's KiCad version and actual rule set. Include reports, command/version and explanations of each unresolved or explicitly approved exception. Do not hide failures with blanket exclusions or claim DRC/ERC pass without running them.
- Independently cross-check every module pin against the exact module datasheet and mechanical drawing, schematic symbol, footprint pad, PCB net and intended MCU pin/firmware mapping. Check TX/RX direction, PPS/interrupt capture, SPI chip select, ground/power, NC pins, pin-1 location, supply/logic compatibility and existing pin conflicts.
- Check schematic-to-PCB parity, connectivity and netlist changes; confirm no unintended loss or modification of existing ADC, CAN, sensor, power or connector functionality. Review electrical limits, current/thermal margins, protection, grounding, layout/routing, clearance and unconnected nets.
- Verify through-hole pad/drill dimensions and pitch, connector mating orientation, accessible test points, mounting-hole clearances, module body and underside protrusions, antenna and USB cable space, and 3D enclosure fit where mechanical models are available. If models are unavailable, document a dimensioned mechanical check and remaining fit uncertainties rather than assuming clearance.
- Review the revised BOM and manufacturing outputs (Gerbers, plated/non-plated drills, stackup/fabrication notes as appropriate) against the source design; inspect rendered outputs and ensure the board is manufacturable. Provide fabrication files for review only when the design checks are complete; do not place fabrication orders without owner approval.
- Provide a hardware bring-up and regression test plan: current-limited power-up, rail measurements, GNSS communication/PPS, IMU identity/data-ready and sample capture, simultaneous existing sensor acquisition, CAN/logging loads, fault recovery, and verification of module fit and retention on the physical prototype. Distinguish simulated/static checks from real bench, thermal/vibration and track tests. Record each test result as PASS, FAIL, BLOCKED or NOT RUN with evidence; physical verification cannot be claimed before the hardware exists.

### 4.3 Required local datasheet and engineering reference library

Before editing the PCB or firmware, retrieve authoritative manufacturer documentation for the exact selected modules and all relevant supporting components. Download the actual available PDF files and other necessary reference files rather than relying on links alone. Store them in the project repository (e.g., `docs/hardware/datasheets/` and `docs/hardware/reference-designs/`, or follow existing repository conventions). Respect manufacturer licensing and repository policies; if files cannot be redistributed, keep them locally if permitted and document the retrieval instructions rather than bypassing restrictions.

Minimum reference checklist:

- SparkFun GPS-17285: board schematic, hookup guide, pinout, mechanical/fabrication drawings and available CAD files, from the [official board page](https://www.sparkfun.com/sparkfun-gps-breakout-neo-m9n-sma-qwiic.html).
- u-blox NEO-M9N: [official product documentation](https://www.u-blox.com/en/product/neo-m9n-module), chip/module datasheet (UBX-19014285), integration manual (UBX-19014286) and M9 interface description matching the actual receiver firmware; confirm UART, time pulse, message configuration, power and antenna guidance.
- TDK EV_ICM-42688-P: exact evaluation-board schematic, pinout, assembly/mechanical drawings and evaluation-board user guide, plus the silicon [ICM-42688-P datasheet and register map](https://www.invensense.tdk.com/en-us/products/consumer/icm-42688-p). Cross-reference the exact [DigiKey SKU](https://www.digikey.com/en/products/detail/tdk-invensense/EV-ICM-42688-P/18634550). A silicon datasheet alone is insufficient to design the evaluation-board footprint.
- PJRC Teensy 4.1: official board pinout, schematic and mechanical drawing, NXP i.MX RT1062 datasheet/reference manual, relevant silicon errata and peripheral/timer/CAN documentation; archive the applicable Zephyr board and driver documentation for the project version.
- Relevant existing PCB parts (ADC, CAN transceiver/controller, power regulators/protection, connectors and any added components), plus the actual GNSS antenna and mating connector. Retrieve component-specific electrical/mechanical specifications as applicable.

Create or update a reference index with exact manufacturer part/board revision, document title, revision/date, source URL, saved relative path, retrieval date and SHA-256 where practical. Verify all downloaded files open and contain the intended documentation; never save an HTML error page with a PDF extension. If references are missing or conflicting, mark the issue and stop any dependent design decision until resolved. Use the archived references throughout the design and firmware work, explicitly citing document filenames, sections/pages and applicable figures in pin mappings, schematic notes, footprint checks, register settings and verification reports. Do not invent pinouts, dimensions or register values.

## 5. Proposed initial measurement targets

These are engineering starting points discussed during planning, not hard specifications or demonstrated results. Revise them based on measured noise, sensor capabilities and bus/storage budgets.

| Measurement / behavior | Initial target |
|---|---|
| GNSS navigation updates | 10–20 Hz preferred; higher if supported and justified by use case |
| GNSS measurement fields | Position, speed, course, timestamps, fix/quality indicators |
| IMU raw acquisition | 500–1,000 samples/s, with configurable ODR and filters |
| Processed IMU outputs | 100–200 Hz for CAN/dashboard; retain raw data for analysis where practical |
| GPS time pulse | Nominal 1 PPS, validity checked against GNSS time solution |
| Time alignment | Establish a measured end-to-end error budget; target sub-millisecond cross-node alignment initially if feasible |
| Telemetry log | Timestamped/versioned raw and processed values; identifiable gaps and quality state |
| Position/lap accuracy | Quantify using representative track tests and reference measurements, rather than promise unverified accuracy |

## 6. Time synchronization and data semantics

This is a core objective, not an optional enhancement.

- Use GNSS PPS and the corresponding time-of-week/UTC data to establish time and anchor a monotonic local clock. Verify which navigation message/time epoch corresponds to each PPS edge.
- Hardware timestamp PPS and IMU data-ready or FIFO sample timing as close to acquisition as practical; reconstruct FIFO timestamps correctly. Keep measurement time distinct from packet reception and SD write time.
- Evaluate distributing PPS through the harness versus a CAN synchronization/clock-correction protocol. A four-pin DTM (power, ground, CAN-H, CAN-L) does not have a spare PPS conductor; choose an additional conductor or a suitable connector if required. Do not assume all nodes need their own physical PPS.
- Model clock drift, rollover, reboot, timer synchronization, GNSS validity/loss and reacquisition. Preserve monotonic sample time and mark timing uncertainty during holdover.
- Keep coordinate frames, sensor axis mapping, signs, units, timestamps, quality flags and message versions explicit. Use an agreed vehicle frame and record mounting orientation and calibration version.
- Publish GNSS speed as a clearly labeled supplemental source; don't silently substitute it for the original VSS or change existing dash behavior without agreement.
- Preserve synchronization metadata in logs so analysis and video overlays can be reproduced offline.

### 6.1 Required TrackCAN CAN messaging schema

Claude shall inspect the existing TrackCAN CAN definitions, firmware, database files and logger/dash decoding, then **design and implement the messaging schema for the GPS/IMU data**. Reuse the existing schema conventions and established network architecture; do not assign identifiers independently of the project's CAN ID registry. This brief deliberately does not prescribe CAN identifiers, frame layouts or bit assignments; Claude must determine these from the actual project and document its recommendations.

The schema must cover:

- GNSS navigation measurements: latitude, longitude, altitude, ground speed, course-over-ground, fix validity/type, accuracy/quality, satellite count, and applicable time information.
- Six-axis IMU measurements: longitudinal/lateral/vertical acceleration, three-axis angular velocity, calibrated/processed signals if needed, and optional roll/pitch estimates with explicit validity. Do not label unsupported absolute yaw as valid.
- Time synchronization: GNSS PPS and time validity, acquisition timestamps, clock synchronization/holdover state, sequence counters and a solution for associating measurements from the same acquisition epoch across multiple frames. Keep measurement time separate from transmit/receive time.
- Node diagnostics: sensor status, stale/invalid states, reset/recovery, dropped samples, FIFO/queue overflow, communication errors and timing quality.
- Define update rates, frame format, priority, payload sizes, signedness, units, scaling, endianness, precision, valid ranges, invalid/stale values, timestamp origin/rollover and version compatibility. Calculate actual bus loading with existing traffic and measure it on the bench.
- Verify Classical CAN versus CAN-FD interoperability, controller/transceiver and driver capability, and how any Classical-only nodes are handled. Do not transmit FD frames on a shared bus with incompatible active nodes. The chosen framing and synchronization method must fit the actual network; compare options rather than impose a new protocol unnecessarily.
- Define logger records and export mapping to preserve raw/processed measurements, calibration metadata, time alignment, health/quality and sample gaps. High-rate raw acquisition need not all be broadcast; design the logging and publication rates independently to preserve reliable acquisition and sufficient analytical resolution.

Deliver an editable, versioned canonical schema (use existing DBC or project-native format; if none exists, propose a suitable format), human-readable message/signal documentation, matching firmware encoders/decoders or generated bindings for producer, logger and dash, and tool-readable test vectors. Verify against the existing message registry for conflicts and regressions. Include round-trip encode/decode tests, boundary/invalid values, timestamp rollover, missing or reordered frames, time synchronization loss, bus load and end-to-end logger/dash decoding. Use captured bus traces and test logs as verification evidence; clearly mark tests that require unavailable hardware.

## 7. Suggested engineering backlog (epics and work packages)

Claude should inspect the existing repository, identify reusable modules and then create actionable tickets in dependency order. The IDs below are planning identifiers, not actual issue tracker tickets.

| ID | Work package | Outcome / acceptance evidence | Depends on |
|---|---|---|---|
| GPSIMU-01 | Requirements and repository inventory | Existing hardware, firmware, interfaces, CAN IDs, log format and constraints recorded; confirmed vs. assumed items separated. | — |
| GPSIMU-02 | Teensy 4.1 integration and resource assessment | Use the selected modules and confirmed Teensy 4.1 logger; document pin mux, UART/SPI/timer/interrupt/DMA availability, existing ADC/CAN/SD resource conflicts, power/RF constraints and a concurrency benchmark plan. | 01, 19 |
| GPSIMU-03 | GNSS bring-up | Acquire valid position, velocity, course, time and quality data from real hardware; configure updates; demonstrate cold start and recovery; document antenna and interface. | 02, 19 |
| GPSIMU-04 | IMU bring-up | Verify identity, configure range/ODR/filtering, acquire timestamped accelerometer/gyro samples via FIFO/data-ready as appropriate; report data gaps and measured sample rate. | 02, 19 |
| GPSIMU-05 | Time synchronization | Capture PPS, associate time epoch, measure jitter/drift and cross-node offset, handle loss/reacquisition and rollover; record timing test results. | 03, 04 |
| GPSIMU-06 | Calibration and vehicle coordinate mapping | Establish axes/signs, stationary bias/noise and gravity checks; document mounting orientation, calibration storage, temperature effects and antenna-to-IMU offset. | 04 |
| GPSIMU-07 | Acquisition scheduling and signal processing | Non-blocking acquisition, bounded buffers, filtering, counters and optional basic attitude estimation; benchmark CPU, RAM and scheduling while other node functions run. | 03, 04, 05 |
| GPSIMU-08 | CAN/telemetry interface | Design and implement the canonical CAN schema per Section 6.1, document rates, timestamps and invalid/stale semantics, integrate encoder/decoder bindings, test compatibility and measure utilization without disrupting existing channels. | 05, 07 |
| GPSIMU-09 | Logger integration and export | Capture GNSS, raw/processed IMU and existing engine channels in one synchronized session; handle queue overflow, SD latency and power-cycle recovery; export documented analysis-friendly data. | 08 |
| GPSIMU-10 | Offline track analysis | Plot driven line, lap speed, longitudinal/lateral G and yaw rate; detect laps using line crossing with direction/debounce; compare against known track/lap data and flag uncertainty. | 09 |
| GPSIMU-11 | Dash and video integration | Display selected live data without disrupting dash priorities; export time-aligned data for video overlays; define a repeatable video time-reference/alignment process. Live lap/sector delta is a later enhancement. | 08, 09, 10 |
| GPSIMU-12 | Mechanical and vehicle integration | Establish rigid IMU mounting and antenna view/offset; package dev board, safe power, connectors, grounding, strain relief and serviceability in a compact enclosure; validate heat/vibration and reception. | 02, 06 |
| GPSIMU-13 | Fault handling and end-to-end verification | Test unplugged/stalled sensors, GNSS/PPS loss, CAN errors, buffer overflow, high-rate logging, startup and recovery; quantify timing, accuracy and throughput in bench and track logs. | 05–12 |
| GPSIMU-14 | Optional GNSS/IMU fusion | Evaluate an estimator only after reliable synchronized raw measurements exist. Compare against baseline GNSS and IMU data; quantify drift and uncertainty during GNSS loss. | 06, 09, 13 |
| GPSIMU-15 | Existing PCB inventory and module integration schematic | Locate the existing Teensy 4.1 logger PCB, use the specified modules and archived references, record baseline electrical checks, and edit schematic/symbols and verified pin map for both modules while preserving existing circuits. | 01, 02, 19 |
| GPSIMU-16 | Through-hole module PCB extension and layout | Edit the actual PCB, add verified module footprints, extend the outline only as needed, route signals and power, and demonstrate module fit, mounting and connector accessibility. Produce updated BOM and reviewable design diff. | 15 |
| GPSIMU-17 | Independent PCB design verification and fabrication review | Verify pin-to-pin connectivity, footprint geometry, schematic/layout consistency, regression against baseline, ERC/DRC, electrical and mechanical checks, and manufacturing outputs; report evidence, exceptions and remaining risks. | 16 |
| GPSIMU-18 | Physical prototype bring-up and regression | After owner-approved fabrication and assembly, verify both installed modules, wiring, power, timing, existing sensors and simultaneous CAN/logger operation; repeat end-to-end tests with the revised board. | 03–09, 17; hardware availability |
| GPSIMU-19 | Retrieve and archive authoritative engineering references | Save and validate official datasheets, exact breakout-board drawings/schematics, interface manuals and relevant MCU/component docs; create indexed citations to support all design and firmware decisions. Start after inventory, before dependent implementation. | 01 |

### Ticket quality requirements

For each ticket, generate:

- Clear title and purpose / user-visible outcome.
- Scope, explicit exclusions and relevant requirements.
- Concrete implementation tasks and impacted repository modules.
- Dependencies and assumptions requiring confirmation.
- Measurable acceptance criteria and a bench/automated test plan.
- Deliverables and evidence of completion.
- Priority and estimated relative complexity (not invented calendar commitments).

Keep tickets independently reviewable, avoid vague tasks such as “implement GPS,” and split large epics into testable work units. Do not mark anything complete without verification evidence.

## 8. Engineering guardrails

- Prefer acquisition timestamps and DMA/FIFO handling instead of timing based solely on thread wakeups.
- Avoid blocking storage, USB or CAN operations in high-priority sensor acquisition paths.
- Include overflow counters, dropped-sample detection, sensor status, calibration state and time-validity flags.
- A six-axis IMU is not a source of absolute heading by itself. Avoid claiming accurate yaw heading at rest or sustained dead reckoning through GNSS loss without a validated aiding mechanism.
- Separate GNSS course-over-ground from vehicle orientation; use course only where motion and fix quality support it.
- Use a rigidly mounted IMU with known vehicle-frame orientation, evaluate real vibration/aliasing, and do not assume compliant rubber mounts improve measurement accuracy.
- Map any antenna-to-IMU or logger placement offsets and preserve mounting metadata for repeatability.
- Maintain existing CAN compatibility, safe vehicle power and required driver indications. Do not make experimental sensor data part of vehicle control.

## 9. Definition of a successful first release

A repeatable test drive or track session produces a time-aligned recording of GNSS position/speed, 6-axis IMU measurements, and existing engine/vehicle signals, with known timing error, no unexplained missing samples, and observable sensor health.

From the resulting log, the user can plot a driven route, identify laps, compare speed and acceleration/braking/cornering traces, and align selected telemetry to recorded video. The hardware is compact, serviceable and does not degrade existing dash/logger operation. The existing PCB has been extended where necessary and its editable schematic/layout, direct-install through-hole module footprints, BOM, mechanical fit checks, pin mapping and design verification results are delivered. The assembled revised PCB passes documented hardware bring-up and regression tests before it is considered validated for vehicle installation.

## 10. Instructions to Claude

Use this document as a goals and requirements brief, not a prescribed implementation. Inspect the actual code, existing CAN/database definitions, hardware inventory and project conventions first. Propose the best integration within the confirmed Teensy 4.1 logger architecture based on evidence, retain working subsystems, list unresolved choices, and turn the work packages into actionable issues/roadmap items with acceptance criteria. Use the already-selected Teensy 4.1 host, GNSS and IMU modules in Section 4. Do not substitute another MCU or invent a finalized sensor-fusion algorithm, wiring pinout, message ID, timing performance or hardware verification status. Prioritize a working end-to-end baseline over advanced features.


In addition to generating the roadmap, use the selected sensor modules and your documented integration recommendations to **carry out the required PCB edits** in the existing Teensy 4.1 data logger KiCad project. Do not stop at a proposal or substitute a new bare-chip design for the requested module carrier. Retrieve and archive the datasheets per Section 4.3 before dependent design decisions, design and implement the CAN messaging schema per Section 6.1, perform the checks in Sections 4.1–4.2, review the changes against the original board, and present the resulting design files, verification reports, test plan and any blockers or unverified assumptions. Keep the implementation reviewable and do not order fabrication. If access to the project, exact module documentation, tools or physical hardware is unavailable, clearly identify what could not be performed and do not mark it complete.
