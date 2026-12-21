# 2026-12-06 TCAN-31: Ethanol node carrier board

Owner has the Adafruit RP2040 CAN Bus Feather and wanted a board it drops into, using the DFR0971 DAC from
`assets/CAN_diagram.drawio.svg`, with a connector for the Continental flex-fuel sensor powered from the board.
Choices: through-hole hand build, KK254 headers, CAN routed through the carrier with protection.

Built with the LCD-adapter toolchain (Python generators, KiCad 10, Freerouting). Result in `PCB/Ethanol_Carrier/`:
ERC/DRC clean (silk warnings only), Feather geometry checked against Adafruit's board file, trace widths audited.

Dead ends: Murata and Nexperia sites blocked automated fetch (used DigiKey/JLC-hosted copies); DFR PDFs had no text layer
(rendered and read visually); a KiCad warning from unnumbered designators JA/JB (renamed J7/J8).

Not resolved, needs owner/bench: GP8403 power-on output, CAN bus position, sensor supply current, ECU input and ground tie.
Checklist: `docs/user-todo/ethanol-carrier-todo.md`.
