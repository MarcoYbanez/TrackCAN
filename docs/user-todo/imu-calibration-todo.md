# IMU mounting and calibration to-do (TCAN-48)

Things only you can do. Nothing here needs the car to move until step 4. Engineering record:
`docs/journal/2026-12-17-tcan48-imu-calibration.md`. The math is written and tested on the host; no hardware exists yet, so do these
once the IMU board is built and its driver (TCAN-41) logs raw samples.

## 0. Decide first (no hardware)

- [ ] **Confirm the vehicle frame:** X forward, Y left, Z up; left turn = +Z rotation; roll + = right side down; pitch + = nose up; a
      level car reads +1 g on Z. Say "yes" or tell me the frame you want (for example SAE: X forward, Y right, Z down).
      Why: every sign in the CAN schema and the logs depends on it.
- [ ] **Six-position method, yes or no?** It removes the +-1.2 degree tilt uncertainty and the scale error, but needs the sensor on a
      flat table and a square block or box to rest each face on.
- [ ] **Where will the IMU sit?** A rigid place (not on a rubber mount), flat on a stiff bracket, away from the engine's strongest
      vibration. Pick a MountId number (1, 2, ...) for the spot and tell me which is which.

## 1. Mount

- [ ] Fix the board rigidly (screws, no foam or rubber). Record: a photo of the board in place, and which way the pin-1 end and the
      header point. Good: nothing flexes when you push on the board.
- [ ] Measure the **antenna offset**: from the middle of the IMU package to the antenna's reference point, three numbers in
      metres: forward (+) / backward (-), left (+) / right (-), up (+) / down (-). +-1 cm is enough.

## 2. Bench tilt check (sensor still out of the car or on the table, 5 minutes)

- [ ] With the raw log running, lay the board flat, top up: Z should read about +1 g (+1.0 plus or minus 0.05). Write down what you
      see; if it reads -1 g, tell me (it still works, but I need to know).
- [ ] Tilt the +X end of the chip up by hand, then the +Y end: tell me which accel axis went positive. This confirms the sensor's own
      axes against the datasheet drawing.

## 3. Level calibration (car parked)

- [ ] Park with the engine **off**, doors closed, nobody moving in the car, tyres at normal pressure, normal fuel. Wait 1 minute.
- [ ] Record **10 seconds** of raw IMU data. Good: the tool says OK. If it says moving or drift, wait and repeat.
- [ ] **Turn the car 180 degrees on the same spot** (drive out and back in facing the other way) and record another 10 seconds.
      Why: a sloping floor (1 % is half a degree) is the biggest error; the two runs cancel it.
- [ ] Note the floor: level, or visibly sloped? A phone level app on the floor is fine for a note.

## 4. Forward event (straight road)

- [ ] On a flat, straight, empty road, with the logger running: **accelerate hard from standstill** in a straight line for 2 to 3 s
      (about 0.3 g, gentle but firm), then **brake to a stop** in a straight line. Do it 3 times, then 3 times in the opposite
      direction on the same road. Keep the wheel straight. Why: the direction of the push gives the yaw of the mount; opposite
      directions cancel road crown.
- [ ] Note the time of each run (or just keep the GNSS running: it will mark the events).

## 5. Optional: six positions (only if you said yes in step 0)

- [ ] Sensor out of the car on a flat table. Rest it on each of its 6 faces, held square against a block, 10 seconds each, engine
      and everything else still. Name each file with the face that pointed up (+X, -X, +Y, -Y, +Z, -Z).

## 6. Verify

- [ ] After a calibration exists: park level; the vehicle-frame readings should be X = 0, Y = 0, Z = +1.00 g within about 0.02 g. Tilt
      the car's nose up on a ramp: pitch should go positive. Drive a gentle left turn: Y accel positive, Z gyro positive.
- [ ] Re-run the level check on a hot day and a cold day; tell me both temperatures (a phone weather app is fine). Expect a bias
      change of about 0.005 dps per degree.

## What to send me

The raw logs for each step with a one-line note (date, engine on or off, floor level or sloped, which direction the car faced), the
photo of the mount, the antenna offset numbers, the MountId, and your answers to step 0.
