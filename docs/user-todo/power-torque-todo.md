# Power and torque estimate to-do (TCAN-42)

Things only you can do. The tool is built and tested on synthetic logs only; **no number from it means anything about the WRX until the items below are done.** Do not quote an output as horsepower.

## 1. Constants (fill in `scripts/power_torque_car.toml`, then set `confirmed = true`)

Every value there is a placeholder. Tell Claude each number and where it came from so it goes into `docs/journal/`.

- [ ] **Gear ratios (1st to 5th) and final drive** from the Subaru service manual or a spec sheet for YOUR gearbox and differential code. Claude found no primary source for the 2002 WRX (seller listings disagree: 4.44 vs 3.90 final drive).
- [ ] **Mass on the day**: weigh the car on a public scale (a weighbridge) with driver and the fuel you will have; add anything loose. Mass is the largest sensitivity: 10 % mass error = 7 to 9 % power error.
- [ ] **Tyre circumference**: mark the tyre and road, roll the car one full turn with you in it, measure (metres). Or read it from the tyre size, then check it by rolling.
- [ ] **Drivetrain loss**: your decision. Quoted figures (10 to 25 %, more for AWD) are forum rules of thumb, not verified. A 5-point error is a 6 % power error. Best settled by the validation pull below.
- [ ] **Cd*A** and **Crr**: unknown for the car; start from the placeholders and see the sensitivity (Cd*A matters above about 130 km/h, Crr little). Coast-down tests can measure both, ask Claude if you want that tool.
- [ ] Wheel and engine rotating inertia: placeholders; each +50 % moves the result about 1 to 2 %. Leave unless you find real figures.

## 2. Validation pull against a known figure (do this before trusting any number)

- [ ] Pick the reference: a dyno sheet from the same car, or a dyno day (best); or the manufacturer's figure only as a loose sanity check (it is flywheel power at standard conditions, not what the road gives).
- [ ] Do 3 or more full-throttle pulls on the **same flat, straight, empty road, in one gear (3rd or 4th is usual), from low rpm to the limiter, in BOTH directions**, calm day, tyres at normal pressure, same fuel and load as the mass you entered.
- [ ] Compare peak power, peak torque and where they happen. If the tool is off by a steady percentage, the likely culprits in order are mass, drivetrain loss, wind/slope. Tell Claude the two sets of numbers and it will help separate them.
- [ ] Until a real log exists with throttle, accelerometer and GPS speed (TCAN-40, 41, 51 and the time-sync tickets), nothing can be fed to the tool.

## 3. Limits to remember

Flat road, no wind and constant air density are assumed. Rejected pulls are rejected for a reason printed on screen: do not edit the limits to make a pull pass without telling Claude why.
