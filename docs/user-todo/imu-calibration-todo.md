# IMU mounting and calibration to-do (TCAN-48)

Things only you can do, **once**. There is no calibration step on every drive: the gyro zero is re-measured automatically at key-on
(the car just has to be still for about 10 seconds some time after power-up; if it is not, the last stored value is used and the
data is flagged lower quality). Engineering record: `docs/journal/2026-12-17-tcan48-imu-calibration.md`. Chip: ST ISM330DHCX on the
SparkFun SEN-19764 board. The math is written and tested on the host; do these once the IMU board is built and the driver (TCAN-41)
logs raw samples.

## 0. Decide first (no hardware)

- [ ] **Confirm the vehicle frame:** X forward, Y left, Z up; left turn = +Z rotation; roll + = right side down; pitch + = nose up; a
      level car reads +1 g on Z. Say "yes" or name the frame you want (for example SAE: X forward, Y right, Z down).
      Why: every sign in the CAN schema and the logs depends on it.
- [ ] **Six-position method, yes or no?** For this chip I recommend yes: its offsets are loose (up to +-65 mg), which alone can tilt
      the result by up to 3.7 degrees. Needs the board on a flat table and a square block or box to rest each face on.
- [ ] **Where will the IMU sit?** A rigid place (not on rubber), flat on a stiff bracket, away from the strongest engine vibration.
      Pick a MountId number (1, 2, ...) for the spot.

## 1. Mount (one time)

- [ ] Fix the board rigidly with the 4 mounting holes (screws, no foam or rubber). Take a photo and note which way the board's edges and
      header point. Good: nothing flexes when you push on it. The board is 3.3 V only: never connect 5 V or 12 V to it.
- [ ] Measure the **antenna offset**: from the middle of the IMU chip to the antenna's reference point, in metres: forward (+) /
      backward (-), left (+) / right (-), up (+) / down (-). +-1 cm is enough.

## 2. Bench tilt check (board still on the table, 5 minutes)

- [ ] With the raw log running, lay the board flat, chip top up: Z should read about +1 g (between 0.9 and 1.1). Write down what you see.
- [ ] Tilt one end of the board up by hand, then the other side: tell me which accel axis went positive, and which way the gyro axis
      read when you rolled it. This confirms the chip's axes against the datasheet drawing.

## 3. Level calibration (car parked, one time)

- [ ] Park with the engine **off**, doors closed, nobody moving in the car, normal tyre pressure and fuel. Wait 1 minute.
- [ ] Record **10 seconds** of raw IMU data. Good: the tool says OK. If it says moving or drift, wait and repeat.
- [ ] **Turn the car 180 degrees on the same spot** and record another 10 seconds. Why: a sloping floor (1 % is half a degree) is a big
      error; the two runs cancel it.
- [ ] Note the floor: level or visibly sloped.

## 4. Straight-line run (one time)

- [ ] On a flat, straight, empty road with the logger running: **accelerate firmly from standstill** in a straight line for 2 to 3 s
      (about 0.3 g), then **brake to a stop** in a straight line. Do it 3 times, then 3 times in the opposite direction on the same
      road. Keep the wheel straight. Why: the direction of the push gives the yaw of the mount; opposite directions cancel road crown.

## 5. Optional: six positions (if you said yes in step 0)

- [ ] Board out of the car on a flat table. Rest it on each of its 6 faces, held square against a block, 10 seconds each, nothing else
      moving. Name each file with the face that pointed up (+X, -X, +Y, -Y, +Z, -Z).

## 6. Verify (one time, after a calibration exists)

- [ ] Park level: the vehicle-frame readings should be X = 0, Y = 0, Z = +1.00 g within about 0.1 g without six-position, 0.03 g with it.
      Nose up on a ramp: pitch positive. A gentle left turn: Y accel positive, Z gyro positive.

## What to send me

The raw logs for each step with a one-line note (date, engine on or off, floor level or sloped, which way the car faced), the photo of the
mount, the antenna offset numbers, the MountId, and your answers to step 0. Nothing to do per drive; if the data later shows the gyro
zero was rejected repeatedly ("stored bias stale"), repeat step 3 once.
