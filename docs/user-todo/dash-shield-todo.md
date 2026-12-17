# Dash shield to-do (TCAN-35)

Files: `PCB/Dash_Shield/fab/` (and a copy in `~/Documents/TrackCAN-JLCPCB-Orders/2_Dash_Shield/`).
Design record: `PCB/Dash_Shield/docs/design-notes.md`. Nothing has been ordered.

## Before ordering (do this first)
- [ ] Print `Dash_Shield_1to1_print.pdf` at 100 % (no "fit to page"). Turn the Discovery LCD-side down and lay the print on its
      Arduino sockets (CN2, CN3, CN6, CN7): every header pad must sit over a socket hole. Check nothing tall on the
      Discovery's underside (Ethernet jack, USB, jumpers) sits where the shield's parts would be.
- [ ] Upload `Dash_Shield_gerbers.zip` to JLCPCB: 2 layers, 1.6 mm, qty 5, HASL or ENIG, **no assembly**. Check the viewer.
- [ ] Buy `fab/to_buy.csv` (+ a short USB-A to Micro-B cable, male headers for the Arduino rows).

## Build and bring-up
- [ ] Solder the male Arduino headers on the shield so they plug into the Discovery's sockets with the shield's parts facing
      away from the Discovery.
- [ ] **Unpowered continuity, shield plugged in:** shield 3V3 pad (power header pin 4) beeps to the Discovery's 3V3, shield
      GND beeps to the Discovery's GND. If not, stop.
- [ ] Shield alone on the bench supply (limit 300 mA): 12 V on J1 -> LED1 on, J4 USB-A reads 4.9-5.1 V, J3 reads 12 V.
      Reverse the leads briefly: no current into the Discovery branch.
- [ ] Discovery: set **JP8 to USBPWR**, plug the USB cable J4 -> CN15. LD4 on. Then connect the ST-LINK USB for flashing only
      after the board is powered (UM2488 6.4 order).
- [ ] CAN: find the Discovery CAN connector's H/GND/L pins and wire J5 to it. Fit JP1 only if the dash is at an end of the
      bus and the Discovery does not terminate it already (measure ~60 ohm between H and L with everything off).
- [ ] RPM/speed (TCAN-7): measure the car's tach and speed wires first (volts, frequency). With the shield connected, check
      the car's own tach still reads correctly.
