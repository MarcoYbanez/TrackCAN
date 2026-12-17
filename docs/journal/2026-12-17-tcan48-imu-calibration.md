# TCAN-48: IMU calibration and vehicle coordinate mapping (GPSIMU-06)

Status: design plus host-tested math. No hardware exists, nothing was measured. Code: `can/common/trackcan_imucal.{h,c}`, tests `can/tests/test_imucal.c`, owner checklist `docs/user-todo/imu-calibration-todo.md`.

Claim tags: **[verified]** read in the local datasheet DS-000347 v1.7 or AN-000488 v1.2 (or run in a test); **[doc]** stated by a document but not checked on hardware; **[derived]** my arithmetic from tagged inputs; **[unverified]** a guess or needs the bench or the owner.

## 0. Summary

1. The vehicle frame is the TCAN-50 proposal, unchanged and **still unconfirmed by the owner**: X forward, Y left, Z up, right-handed; +Z rotation = left turn; roll + = right side down; pitch + = nose up; a level car reads +1 g on Z (section 1).
2. The mount is one fixed rotation matrix R (sensor to vehicle). A level stationary window gives roll and pitch of the mount; a straight acceleration or braking event gives the yaw (section 3).
3. One level window cannot give the accelerometer offset: offset and tilt look the same. The datasheet zero-g tolerance (+-20 mg) alone limits the tilt to about 1.2 degrees per axis. Removing that needs the six-position method (section 5). A sloping floor is a larger error than that and is cancelled by measuring twice with the car turned 180 degrees.
4. A six-axis IMU gives no absolute heading and this work claims none (section 8).
5. The calibration record is 120 bytes with a version, flags and CRC-32; where it lives on the Teensy is an open choice (section 7).

## 1. Vehicle frame and sign conventions

```
 TOP VIEW (looking down)                 SIDE VIEW (from the left, car faces right)

            X forward                                 Z up
               ^                                       ^
               |                                       |
   Y left <----+                                       +----> X forward
        (Z points out of the page, toward you)        (Y points out of the page, to the left)

 Rotations, right-hand rule about each axis (thumb along the axis):
   +X (GyroX > 0): left side goes up, RIGHT side DOWN   = the direction of positive Roll
   +Y (GyroY > 0): nose goes DOWN                       = the OPPOSITE of positive Pitch (nose up)
   +Z (GyroZ > 0): counter-clockwise from above         = a LEFT turn
```

Right-handed axes: X x Y = Z (forward x left = up). The table fixes every sign; the gyro axes follow the right-hand rule about the accelerometer axes **[derived from DS-000347 fig. 16, which draws the rotation arrows but has no text for them; to be confirmed by the tilt test in the owner checklist]**.

| Quantity | Positive means | Sign test the owner can do |
|---|---|---|
| AccelX | pushed forward (acceleration), reads +g when the nose points up | accelerate: X > 0 |
| AccelY | pushed left, reads +g when the left side is up | left turn: the car accelerates to the left: Y > 0 (right turn: Y < 0) [derived] |
| AccelZ | pushed up; a level stationary car reads **+1 g** | still car: Z = +1 g |
| GyroX | right-hand rotation about X = right side down (same sense as positive Roll) | roll rate; not a published attitude |
| GyroY | right-hand rotation about Y = nose down (opposite sense to positive Pitch) | nose dips under braking: Y > 0 |
| GyroZ | left turn (counter-clockwise from above) | left turn: Z > 0 |
| Roll | **right side down** (same sense as right-hand about X) | right wheels in a ditch: roll > 0 |
| Pitch | **nose up** (opposite of right-hand about Y) | nose up on a ramp: pitch > 0 |

Roll and pitch from a stationary accel mean (vehicle frame, g): `roll = atan2(ay, az)`, `pitch = atan2(ax, hypot(ay, az))` [derived: with the nose raised by p the up vector has component sin p on X; with the right side down the left side is up and the up vector has +sin on Y]. These are valid only while the car is stationary: under acceleration the accelerometer cannot tell gravity from motion. Code: `ic_roll_pitch_deg`, tests with 30 degree, 90 degree and 3-4-5 tilts.

The accelerometer reads **specific force**, not gravity: at rest it reads +1 g **up**, which is what the schema says (gravity not removed) [doc: can-gpsimu-schema.md section 4]. That the ICM-42688-P's own +Z reads +1 g when its top faces up is the usual MEMS behaviour but **the datasheet text does not state it [unverified]**; the level measurement reveals it (a sensor that reads -1 g would be handled as an upside-down mount, so the maths still holds, but the owner should know which it is).

Sensor frame: +Z out of the package top, +X and +Y as in DS-000347 fig. 16 (pin 1 marker) **[verified: figure]**. How that package frame sits relative to the EV board's edges and the header is **not in AN-000488 as text [unverified]** (fig. 2 repeats the chip's arrows only); this is exactly why R is measured instead of assumed.

**Open for the owner: confirm this frame (X forward, Y left, Z up, roll + right side down, pitch + nose up).** Alternatives (SAE: X forward, Y right, Z down) are equally valid but change every sign in the CAN schema.

## 2. Mounting-orientation model

```
vehicle_acc  = R * ((raw_acc_g - accel_bias) / accel_scale)       R: 3x3, rotation, det +1, sensor -> vehicle
vehicle_gyro = R * (raw_gyro_dps - gyro_bias)
```

R is one fixed rotation if the IMU is **rigidly** mounted (the brief says do not assume rubber mounts help). Anything else (a flexing bracket) is outside the model. `ic_rot_ok` checks R R^T = I and det = +1 to 1e-4 and the record is not "applied" otherwise. Bias is subtracted in sensor axes before rotating, because the bias belongs to the sensor.

Not modelled, stated honestly: cross-axis sensitivity (accel +-1 %, gyro +-1.25 % [verified, DS tables 1 and 2, board-level, not tested in production]), non-orthogonality of the mounting, nonlinearity (+-0.1 %), gyro g-sensitivity (not in the datasheet extracted here [unverified: not found]).

## 3. Determining R

### Step A: level stationary window gives roll and pitch of the mount

With the car stationary and the engine off, the accelerometer mean `a_s` (sensor axes) is gravity: `u = a_s / |a_s|` is the vehicle up direction in sensor axes. Any rotation R_tilt with `R_tilt u = (0,0,1)` fixes roll and pitch. The code uses the shortest such rotation (Rodrigues, `[k]x + [k]x^2 / (1 + c)`), which leaves the yaw arbitrary but defined; for a sensor mounted nearly flat and nearly forward R_tilt is nearly the identity. Upside-down mount (u close to -Z): the formula is undefined, the code uses 180 degrees about X. Hand check, tested: `u = (0.6, 0, 0.8)` gives `R = [0.8 0 -0.6; 0 1 0; 0.6 0 0.8]`.

**Uncertainty [derived]:**

| Source | Size | Note |
|---|---|---|
| Accel zero-g offset | +-20 mg per axis, board-level (characterised, not production tested) [verified] = asin(0.02) = **1.15 deg** per axis, up to 1.6 deg combined | not removable by one window; removed by Step 5 |
| Zero-g temperature drift | +-0.15 mg/degC [verified]: 30 degC change = 4.5 mg = 0.26 deg | |
| Cross-axis 1 % | up to 0.57 deg | not corrected |
| Noise | 0.65 / 0.70 mg rms at 100 Hz bandwidth [verified]; averaged over N = 1000 about 0.02 mg: 0.001 deg | negligible |
| **Floor not level** | 1 % slope = 0.57 deg; a real garage is often 1 to 2 % | the biggest practical error. Cancel by measuring twice, car turned 180 degrees on the same spot, and averaging (`ic_level_combine`): the slope flips sign in vehicle axes and cancels; the sensor offset does not |
| Car rake/ride height | by definition part of the frame: Z is gravity-up with the car at normal ride height on level ground | state fuel/tyre pressures in the journal |

Result: with one window, **tilt is good to about +-1.2 to +-1.6 degrees** (offset-limited); 180-degree pair plus six-position: dominated by cross-axis and table level, about +-0.6 degrees [derived, unverified on hardware].

### Step B: forward event gives the yaw of the mount

Yaw of the mount cannot come from gravity. It needs a known direction of motion. Two ways to get the event:

1. **Owner-driven straight acceleration or hard braking** on a straight road: accel from rest (or brake to rest) in a straight line, 0.2 to 0.4 g, at least 1 s. The IMU alone sees it.
2. **GNSS-derived forward acceleration**: speed difference over time from GNSS speed while GNSS course stays constant (straight) marks the same event window automatically. The GNSS only decides *when* the event is; the direction still comes from the accelerometer. GNSS does not give vehicle yaw (section 8). Its latency and accuracy are not needed to better than the event window length [derived]; GNSS speed accuracy [unverified] sets how weak an event can be detected.

Math (`ic_fwd_estimate`): `d = a_event_mean - a_level_mean` (gravity and the accel offset cancel), `d_t = R_tilt d`, horizontal vector `h = (d_t.x, d_t.y)`, forward direction `phi = atan2(h.y, h.x)` (braking: sign -1 flips it), and `R = Rz(-phi) R_tilt` (`ic_cal_add_yaw`). Hand check, tested: `d = (0.3, 0.4, 0)` gives phi = 53.13 degrees and a rotated x of exactly 0.5 g. An end-to-end test builds a mount from hand-chosen rows (forward, left, up) and recovers it to 2e-3.

Rejected with a reason code: too few samples (50, `IC_ERR_TOO_SHORT`), horizontal acceleration under 0.15 g (`IC_ERR_EVENT_WEAK`), mean yaw rate over 3 dps (`IC_ERR_EVENT_TURNING`), vertical part above half the horizontal (`IC_ERR_EVENT_VERTICAL`). These limits are defaults, **[unverified]: tune on the real car**.

**Uncertainty [derived]:** the yaw error is roughly `atan(lateral leak / |h|)`. Sources: body roll and pitch during the event leak gravity (squat/dive of 1 to 2 degrees is 0.02 to 0.03 g, mostly along X so it changes the magnitude, not the direction); a lateral component from steering corrections or road crown of 0.02 g against 0.3 g is about 4 degrees; so **expect +-2 to +-5 degrees yaw from one event, and average several runs (opposite directions on the same road cancel crown)**. The code's `yaw_sigma_deg` only counts the event's own variation and is a noise-only lower bound. A calibration with a yaw is flagged valid, but its accuracy is this, not the printed sigma.

### What each step needs from the owner

| Step | Needs |
|---|---|
| A | Car parked, engine off, doors shut, nobody inside moving, 10 s of data; ideally on a measured-level floor or the 180-degree pair |
| B | A straight, flat road, several runs: accelerate from standstill and brake to standstill, both directions; GNSS fix if method 2 |
| Both | The mounting photo and a note of the physical position (MountId) |

## 4. Stationary gyro bias and accel offset estimate

**Window.** 10 s at 100 to 200 samples/s (1000 to 2000 samples) is the recommended window; the hard minimum in code is 200 samples (`min_samples`) and the window must be full. Noise averages down as 1/sqrt(N): gyro noise density 0.0028 dps/sqrt(Hz) [verified], 0.028 dps rms at 100 Hz bandwidth [verified, calculated from the density]; over 1000 samples the mean's noise is about 0.001 dps, far below the initial zero-rate tolerance of +-0.5 dps [verified, board-level, characterised]. So the estimate is not noise-limited; it is limited by how long the bias stays put.

**Motion rejection (code, `ic_level_estimate`)**, in this order:

1. window not full or shorter than min: `IC_ERR_TOO_SHORT`
2. per-axis standard deviation: accel over 0.02 g or gyro over 0.5 dps: `IC_ERR_MOVING` (car moving, engine vibration, wind, someone in the car) [limits unverified: tune; an idling engine may need a higher accel limit, run with the engine off first]
3. **Allan-style two-sample test** at tau = T/2: under white noise the difference of the two half means has sigma = std x sqrt(1/n0 + 1/n1); reject when above 5 sigma plus a floor (1 mg, 0.02 dps): `IC_ERR_DRIFT`. This catches slow motion and warm-up that stay under the std limit (tested with a 0.03 g ramp that passes the std test and fails this one). It is a one-point Allan deviation, not a full Allan curve; the full curve (to find where noise stops averaging) needs hours of stationary data and is a bench item, not code **[unverified: the bias instability of this part is not in the datasheet extract I read]**.
4. gravity magnitude outside 1 g +-0.05 g: `IC_ERR_GRAVITY`. The limit comes from +-20 mg zero-g on three axes (about 35 mg combined) plus 0.5 % scale and 1 % cross-axis [derived]; 1.04 g passes and 1.1 g fails in tests.
5. gyro mean over 1 dps on any axis: `IC_ERR_GYRO_OFFSET`. A turning car has low variance and a big mean; the limit is zero-rate +-0.5 dps plus temperature [derived]. Constant slow rotation under 1 dps cannot be told from bias (Earth rate is 0.004 dps and is ignored [derived: 15 deg/h]).

**Gyro bias** = the window mean (sensor axes). **Accel offset:** not estimated from a level window: it is confounded with tilt (see Step A). The accel offset is stored as zero with the flag `IC_F_ACCEL_BIAS` **cleared** until a six-position run sets it.

**Temperature.** Gyro zero-rate varies +-0.005 dps/degC over 0 to 70 degC [verified, characterised]; the overview table says the same, +-5 mdps/degC. Accel zero-g +-0.15 mg/degC over -40 to 85 degC [verified]; sensitivity +-0.005 %/degC for both [verified]. The die temperature sensor reads raw / 132.48 LSB/degC + 25 (register data), or raw / 2.07 in FIFO data [doc: DS-000347 temperature table]; its room-temperature offset is +-5 degC [verified], so use it for **differences**, not absolute temperature. The record stores the window's mean temperature (`temp_c`); `ic_gyro_bias_tempco_bound_dps` and `ic_accel_bias_tempco_bound_g` return the datasheet bound on how far a bias can have moved since. Example: 10 degC warmer = 0.05 dps and 1.5 mg. A re-estimate while parked (the same checks) is the practical way to track it; whether to do that automatically is a firmware decision (TCAN-41/51).

**User offset registers** (OFFSET_USER0..8, bank 4 0x77..0x7F): gyro range +-64 dps in 1/32 dps steps [verified]. For the accelerometer the datasheet text says max +-1 g but resolution "0.5 g", which contradicts itself **[unverified: probably 0.5 mg, not decided]**. Recommendation: **do not use the chip's offset registers**; keep the raw data raw and apply the offsets in software from the versioned record, so the bias is logged, reversible and not tied to chip state after a reset. Changes of ODR, full scale or mode can shift offsets (DS-000347 12.2 mentions offset variation between low-power and low-noise accel modes), so a calibration belongs to one sensor configuration; the record does not store that configuration yet (see open questions).

**Group delay / filters.** The UI filter group delay (DS-000347 5.5 tables) is, for the 1st-order filter, 0.6 to 8.1 ms at 1 kHz ODR and 2.7 to 20.3 ms at 200 Hz ODR depending on the bandwidth index [verified: table values]; the delay differs between settings and the AAF is separately programmable. It does not change R or the biases, but it shifts the IMU against GNSS by milliseconds when aligning events, so the chosen setting belongs in the driver ticket (TCAN-41) and the log metadata. Full-scale options: accel +-2/4/8/16 g at 16384/8192/4096/2048 LSB/g; gyro +-15.625 to +-2000 dps (16.4 LSB/dps at +-2000) [verified]. The schema's int16 at 0.001 g covers +-16 g.

## 5. Scale-factor checks

1. **1 g magnitude check (every level window, free).** `|a|` must be 1 g within 0.05 g. It detects a wrong scale, a gross offset or a moving car, **not** which one. It cannot see an error that is the same on all axes in a direction that preserves the magnitude.
2. **Six-position method (optional, owner's choice, `ic_six_position`).** Hold each of the six faces up for 10 s, one window each. For axis i: `bias_i = (p_up + p_down)/2`, `scale_i = (p_up - p_down)/2` with readings in g. Tilt of the placement cancels in the sum and costs only cos(theta) in the scale (5.7 degrees = 0.5 %). Hand check, tested: readings 1.013 / -0.993 give bias 0.010 and scale 1.003. Accepted only for scale within 2 % of 1, bias under 0.05 g and off-axis components under 0.1 g. It needs the **sensor out of the car on a flat table and a way to hold it square** (a box or a machined block); the EV board has components only on top and a header on one edge (AN-000488 [verified]), so a cube fixture is needed [unverified: not designed]. It removes the +-1.2 degree offset-limited tilt error and the scale error (0.5 % initial, [verified]).
3. **Gyro scale** has no cheap field check. A rate table is not available; 360 degrees by hand is only good to a few percent. Factory 0.5 % [verified] is assumed; a **GNSS-free yaw-rate check** is a full turn of a car on a turntable or a measured loop with GNSS heading change, **[unverified]** and not designed.

## 6. Antenna-to-IMU lever arm

The record keeps `lever_m[3]` = (antenna phase centre) minus (IMU), in the **vehicle frame** (x forward, y left, z up), metres, with the flag `IC_F_LEVER` set only when the owner entered it. It is a recorded measurement, not used by any math in this ticket. Use: GNSS speed and position refer to the antenna; a yaw rate times the lever arm changes the antenna velocity (v = omega x r), so a later fusion or the lap-timing code can reduce them to the IMU point. The IMU's own position in the car is the origin of the frame. How to measure: tape measure from the IMU's package centre (marked on the board) to the antenna's marked reference point, three components, +-1 cm is plenty because 1 cm at 100 dps yaw rate is 0.017 m/s [derived]. The ANN-MB antenna's phase centre offset is not used here [unverified: not read].

## 7. Calibration record, versioning, storage

```
imucal_t (120 bytes, 30 x 4-byte words, no padding, host byte order = little endian)
  layout        u32   1: how to read this struct
  cal_version   u32   1..255, 0 = none  (CalVersion in 0x5E0, uint8 on the wire)
  mount_id      u32   0..255, 0 = unknown (MountId in 0x5E0)
  unix_sec      u32   0 = unknown (no RTC on the Teensy node)
  flags         u32   TILT YAW GYRO_BIAS ACCEL_BIAS ACCEL_SCALE LEVER TEMP
  temp_c        f32
  rot[9]        f32   row-major sensor -> vehicle
  accel_bias[3] f32   g, sensor axes
  accel_scale[3]f32   sensor axes
  gyro_bias[3]  f32   dps, sensor axes
  lever_m[3]    f32   vehicle frame
  tilt_sigma_deg, yaw_sigma_deg  f32  noise-only, see section 3
  crc           u32   CRC-32/IEEE (poly 0xEDB88320, init and xorout 0xFFFFFFFF; check value 0xCBF43926 for "123456789", tested)
```

**Rules.** (1) Every new calibration increments `cal_version` (wrap 255 to 1, never 0) so a log tells which one produced a sample. (2) `CalApplied` is true only if the CRC is good, the layout is known, the version is 1..255, **both TILT and YAW flags are set** and R is a rotation (`ic_applied`): a tilt-only record sets nothing in the vehicle X/Y and must not be called calibrated. (3) A rejected estimate leaves the record untouched (tested). (4) Any validity flag is set only by the step that measured it. (5) The logger-side calibration slot (TCAN-51) stores `cal_version` and `mount_id` per the schema; this ticket defines the contents, TCAN-51 the position in log records. (6) Float is single precision (the Teensy 4.1's FPU); rotation error from float rounding is about 1e-7, irrelevant against the 1 degree uncertainty [derived].

**Where it can live on the Teensy (options, nothing implemented).**

| Option | For | Against |
|---|---|---|
| A. Header of every log file on the SD card (copy of the record) | Always travels with the data; no extra storage; reproducible offline | The device needs a copy to write it: it must come from somewhere |
| B. A calibration file on the SD card (`imucal.bin`), read at boot | Easy for the owner to replace or inspect; SD is already in the design | SD must be present and readable; a corrupt file must fall back to "not calibrated" (the CRC makes that detectable) |
| C. Teensy 4.1 EEPROM emulation (FlashRAM, a flash-backed emulation, small) | Survives SD removal | Wear limit; size of the emulated EEPROM [unverified: check the PJRC documentation, not read here]; the repo uses Zephyr, so the Zephyr NVS/settings equivalent [unverified] |
| D. Compile it into firmware | Trivial | A re-flash per calibration, versioning by hand |

Recommendation (a suggestion, not decided): B as the working copy plus A as the evidence, with the CRC checked at boot and "no calibration" as the safe state. Decide with TCAN-51.

## 8. What a six-axis IMU cannot give

- **No absolute yaw or heading.** Gravity does not constrain rotation about the vertical. Integrating the gyro Z gives a relative yaw that drifts: at the datasheet's initial zero-rate tolerance of +-0.5 dps a 60 s lap accumulates up to 30 degrees if the bias is not removed [derived], and the residual after the stationary estimate (temperature, instability) is not known from the datasheet extract [unverified]. Nothing in the code or the schema labels yaw as a heading, and `ImuAttitude` stays roll and pitch only.
- The yaw of the **mount** (section 3B) is a fixed offset between the sensor and the car, found from a motion direction. It is not the compass heading of the car.
- **GNSS course over ground is not vehicle orientation.** It is the direction of motion, undefined at standstill and different from the heading in a slide. Use it only where speed and fix quality support it, and only to decide when an event is straight; never to set a heading.
- No reliable roll/pitch **while accelerating** from the accelerometer alone: lateral and longitudinal acceleration look like tilt (a 0.5 g corner reads as 30 degrees of roll). The roll/pitch helper is for stationary checks. A moving estimate needs a gyro-aided filter, which is outside this ticket.
- No position or velocity from double integration (drift grows with t squared).
- Vibration and aliasing can corrupt the accelerometer mean: the filter and sample-rate choices are TCAN-41; verify with the engine running on the real car.

## 9. Code, tests, open items

Code (no hardware, no storage): `ic_apply`, `ic_applied`, `ic_rot_ok`, `ic_crc32`, `ic_seal`, `ic_crc_ok`, `ic_stats_add`, `ic_win_*`, `ic_level_estimate`, `ic_level_combine`, `ic_fwd_estimate`, `ic_cal_from_level`, `ic_cal_add_yaw`, `ic_six_position`, `ic_roll_pitch_deg`, the two temperature bounds. Not called by any firmware.

Tests (`test_imucal`, expected values by hand): CRC check value, apply with a 90 degree yaw, bias and scale, the 3-4-5 tilt, upside-down and on-side mounts, bias and noise within 5 sigma, the rejections (moving, gyro vibration, slow drift, too short and not full, 1.1 g and 0.9 g, turning), the 180-degree pair on a sloping floor, forward and braking events with the wrong-sign and rejection cases, an end-to-end mount recovery, six-position values and rejections, roll/pitch tilts, temperature bounds. Mutation check: `scripts/mutation_check_gpsimu.py` now also mutates `trackcan_imucal.c` : 50 of 50 killed (26 new; the 2 DBC mutations need cantools and were skipped here, as before).

**Questions for the owner:** (1) Confirm the frame (section 1), or choose SAE. (2) Do you want the six-position method (needs a fixture and a flat table)? (3) Where is the IMU going and how will you note MountId? (4) Where should the calibration live (section 7)? (5) Is the car's engine-on idle a state you want to calibrate in (changes the vibration limits)?

**Not in the datasheet I read (do not guess):** gyro g-sensitivity, bias instability or Allan curve, the EV board's chip-to-board axis mapping, the Teensy EEPROM size, the ANN-MB phase centre offset.
