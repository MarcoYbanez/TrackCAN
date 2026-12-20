# TCAN-48: IMU calibration and vehicle coordinate mapping (GPSIMU-06)

Status: design plus host-tested math. No hardware exists, nothing was measured. Code: `can/common/trackcan_imucal.{h,c}`, tests `can/tests/test_imucal.c`, owner checklist `docs/user-todo/imu-calibration-todo.md`.

**Rework 2026-12-19.** The owner approved replacing the EV_ICM-42688-P (no stock) with the SparkFun ISM330DHCX breakout (SEN-19764, ST ISM330DHCX). This document and the code now use the ST chip. The first version (2026-12-17) was written for the ICM-42688-P; section 10 lists what changed. The owner also set a requirement: **no manual calibration on every drive**. Section 4 is the automatic stationary gyro re-zero at key-on that meets it; the only owner steps left are one-time (mount, level, one straight run).

Claim tags: **[verified]** read in ST DS13012 Rev 7 (November 2020; fetched from st.com into the local scratchpad, vendor PDFs are never committed) or the research report `imu_selection.md`, or run in a test; **[doc]** stated by a document but not checked on hardware; **[derived]** my arithmetic from tagged inputs; **[unverified]** a guess, a value the datasheet does not give, or something that needs the bench or the owner. **Every datasheet min/max in table 2 is "based on characterization results at 3 sigma on a limited number of samples, not tested in production and not guaranteed"** [verified, DS13012 table 2 note 1], so a real unit can be outside them; the checks below say what happens then.

## 0. Summary

1. Vehicle frame: the TCAN-50 proposal, unchanged and **still unconfirmed by the owner**: X forward, Y left, Z up, right-handed; +Z rotation = left turn; roll + = right side down; pitch + = nose up; a level car reads +1 g on Z (section 1).
2. The mount is one fixed rotation R (sensor to vehicle). A level stationary window gives roll and pitch of the mount; a straight acceleration or braking event gives the yaw (section 3). One-time, by the owner.
3. The ST chip's initial offsets are loose: zero-g +-65 mg and zero-rate +-3 dps (max). One level window therefore cannot give tilt better than about **3.7 degrees per axis** (5.3 combined worst case); the six-position method (optional) removes that. The old limits (gyro mean 1 dps, gravity 1 g +-0.05 g) would have rejected good units; new limits are derived in section 4.
4. **Gyro bias is not a calibration step any more.** At every key-on the firmware averages about 10 s of stationary data, applies it, and falls back to the stored bias with a lower-quality flag if the car is moving at power-up. Bad data never changes the bias (section 4).
5. A six-axis IMU gives no absolute heading and this work claims none (section 9).
6. The calibration record is 120 bytes with version, flags and CRC-32; where it lives is an open choice (section 7).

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

Right-handed axes: X x Y = Z (forward x left = up). The table fixes every sign.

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

Roll and pitch from a stationary accel mean (vehicle frame, g): `roll = atan2(ay, az)`, `pitch = atan2(ax, hypot(ay, az))` [derived]. Valid only while the car is stationary: under acceleration the accelerometer cannot tell gravity from motion. Code: `ic_roll_pitch_deg`, tests with 30 degree, 90 degree and 3-4-5 tilts.

The accelerometer reads **specific force**: at rest it reads +1 g **up**, which is what the schema says (gravity not removed) [doc: can-gpsimu-schema.md section 4].

**Sensor frame (ISM330DHCX).** DS13012 section 4.6.2: "a sensor in a steady state on a horizontal surface will measure 0 g on both the X-axis and Y-axis, whereas the Z-axis will measure 1 g" [verified text]. So a chip with its +Z up reads +1 g, which settles the question the ICM datasheet left open. Figure 4 draws +X, +Y, +Z of detectable acceleration on the package (pin-1 dot marker) and the angular-rate directions, which ST names pitch (about X), roll (about Y) and yaw (about Z) [verified: figure]. Those names are the chip's, not the vehicle's: this document uses vehicle names only for vehicle-frame quantities. The rotation arrows are drawn, not described in text: the right-hand sense about each axis is **[unverified]** until the tilt test in the owner checklist. How the chip sits relative to the SparkFun board's edges and header is **[unverified]** (the board's own silkscreen was not read for this ticket); this is why R is measured instead of assumed.

**Open for the owner: confirm this frame (X forward, Y left, Z up, roll + right side down, pitch + nose up).** SAE (X forward, Y right, Z down) is equally valid but changes every sign in the CAN schema.

## 2. Mounting-orientation model

```
vehicle_acc  = R * ((raw_acc_g - accel_bias) / accel_scale)       R: 3x3, rotation, det +1, sensor -> vehicle
vehicle_gyro = R * (raw_gyro_dps - gyro_bias)
```

R is one fixed rotation if the IMU is **rigidly** mounted (the brief says do not assume rubber mounts help; the SparkFun board has 4 mounting holes of 3.048 mm [verified, research report]). Anything else (a flexing bracket) is outside the model. `ic_rot_ok` checks R R^T = I and det = +1 to 1e-4; the record is not "applied" otherwise. Bias is subtracted in sensor axes before rotating, because it belongs to the sensor.

Not modelled: cross-axis sensitivity (accel +-0.5 %, gyro +-1 % typ at 25 degC [verified, DS13012 table 2]), non-orthogonality of the mounting, nonlinearity (not given for this chip in table 2 [unverified: not found]), gyro g-sensitivity (not in the datasheet [unverified]).

**Sensitivity and ranges** [verified, DS13012 table 2]. Accel +-2/4/8/16 g = 0.061/0.122/0.244/0.488 mg/LSB, +-2 % initial tolerance. Gyro +-125/250/500/1000/2000/4000 dps = 4.375/8.75/17.5/35/70/140 mdps/LSB, +-2 %. The calibration works on already-scaled g and dps. The CAN schema's gyro range is +-3276.7 dps, so the +-4000 dps range must not be selected without a schema change; +-2000 dps is enough [derived].

## 3. Determining R (one time, by the owner)

### Step A: level stationary window gives roll and pitch of the mount

With the car stationary and the engine off, the accelerometer mean `a_s` (sensor axes) is gravity: `u = a_s / |a_s|` is the vehicle up direction in sensor axes. Any rotation with `R_tilt u = (0,0,1)` fixes roll and pitch. The code uses the shortest such rotation (Rodrigues), which leaves the yaw arbitrary but defined; for a sensor mounted nearly flat and nearly forward R_tilt is nearly the identity. Upside-down mount: 180 degrees about X. Hand check, tested: `u = (0.6, 0, 0.8)` gives `R = [0.8 0 -0.6; 0 1 0; 0.6 0 0.8]`.

**Uncertainty budget [derived from DS13012 table 2 maxima]:**

| Source | Size | Tilt effect |
|---|---|---|
| Accel zero-g offset | +-65 mg per axis (max; typ +-10 mg) | per axis **asin(0.065) = 3.73 degrees**; X and Y together up to sqrt(2) x 65 = 91.9 mg = 5.27 degrees. Typical unit: asin(0.010) = 0.57 degrees. Tested: a worst-case unit reads (0.065, -0.065, 1.065) g and the estimate is off by exactly 3.48 degrees (rot[2] = -0.06077) |
| Zero-g temperature drift | +-0.5 mg/degC max (typ 0.1) | 30 degC change = 15 mg = 0.86 degrees |
| Cross-axis 0.5 % | | up to 0.29 degrees |
| Scale +-2 % | direction effect is second order | about theta x 0.02: under 0.1 degrees for a mount within 5 degrees of level |
| Noise | 60 ug/rtHz typ, 100 max [verified]; 100 ug x sqrt(833 Hz) = 2.9 mg rms worst case per sample; mean of 1000 samples 0.09 mg | 0.005 degrees, negligible |
| **Floor not level** | 1 % slope = 0.57 degrees; a real garage is often 1 to 2 % | cancel by measuring twice with the car turned 180 degrees and averaging (`ic_level_combine`): the slope flips sign in vehicle axes and cancels; the sensor offset does not |
| Car rake/ride height | by definition part of the frame: Z is gravity-up with the car at normal ride height on level ground | state fuel and tyre pressures |

Result: **one level window gives tilt good to +-3.7 degrees per axis worst case (about +-0.6 for a typical unit; the owner cannot know which he has).** With the six-position method the offsets are measured and removed; the remainder (temperature 0.86 + cross-axis 0.29, linear worst-case sum) is about 1.2 degrees [derived, unverified on hardware]. Whether 3.7 degrees matters depends on the use: it is a fixed error mixed into longitudinal and lateral g by up to sin(3.7 deg) = 6.4 % of 1 g on the horizontal axes while stationary; under driving, the same tilt leaks only 6.4 % of the vertical reading (about 1 g) into X/Y as a constant offset. That makes **six-position worth doing** for this chip; owner's choice.

### Step B: forward event gives the yaw of the mount

Yaw of the mount cannot come from gravity. It needs a known direction of motion. Two ways to get the event:

1. **Owner-driven straight acceleration or hard braking** on a straight road: 0.2 to 0.4 g, at least 1 s.
2. **GNSS-derived forward acceleration**: speed difference over time from GNSS speed while GNSS course stays constant marks the same event window automatically. The GNSS only decides *when* the event is; the direction still comes from the accelerometer. GNSS does not give vehicle yaw (section 9).

Math (`ic_fwd_estimate`): `d = a_event_mean - a_level_mean` (gravity and the accel offset cancel), `d_t = R_tilt d`, `h = (d_t.x, d_t.y)`, `phi = atan2(h.y, h.x)` (braking: sign -1), `R = Rz(-phi) R_tilt` (`ic_cal_add_yaw`). Hand check, tested: `d = (0.3, 0.4, 0)` gives phi = 53.13 degrees and a rotated x of exactly 0.5 g. An end-to-end test builds a mount from hand-chosen rows and recovers it to 2e-3.

Rejected with a reason code: too few samples (50), horizontal acceleration under 0.15 g, mean yaw rate over 3 dps, vertical part above half the horizontal. Defaults, **[unverified]: tune on the real car**. The event's mean-yaw-rate limit of 3 dps is applied after subtracting the level window's gyro mean, so the chip's +-3 dps offset does not trip it.

**Uncertainty [derived]:** the yaw error is about `atan(lateral leak / |h|)`. Body roll and pitch during the event leak gravity (squat/dive 1 to 2 degrees = 0.02 to 0.03 g, mostly along X); steering corrections or road crown of 0.02 g against 0.3 g is about 4 degrees; **expect +-2 to +-5 degrees yaw from one event; average several runs in opposite directions on the same road (crown cancels)**. The accel offset does not enter (it cancels in the difference); the +-2 % scale does not change a direction. The code's `yaw_sigma_deg` only counts the event's own variation and is a noise-only lower bound.

## 4. Gyro bias, accel offset, and the automatic key-on re-zero

### 4.1 The limits, derived for the ISM330DHCX

All inputs are DS13012 table 2 maxima [verified] unless noted; "typ" values are not guaranteed.

**Gyro mean limit (`max_gyro_mean_dps`, was 1.0, now 4.0).** A stationary unit reads its zero-rate level: up to +-3 dps. Temperature moves it by up to 0.015 dps/degC (max; typ 0.005); over a cabin range of -10 to +60 degC, 35 degC from 25 degC: 0.015 x 35 = 0.525 dps. Total 3.0 + 0.525 = 3.525 dps, plus noise of the mean (5 sigma of 8 mdps/rtHz x sqrt(274 Hz) / sqrt(1000) = 0.007 dps). Limit **4.0 dps**. The old 1 dps would have rejected any unit with a zero-rate offset between 1 and 3 dps, which the datasheet allows. A turning car above 4 dps still fails; slower constant rotation is told from bias only by the std, drift and speed tests, not by the mean.

**Gravity-magnitude limit (`g_tol`, was 0.05 g, now 0.18 g).** Worst-case stack of everything that changes |a| of a stationary unit:

| Term | Arithmetic | mg |
|---|---|---|
| zero-g offset, 3 axes, vector sum | sqrt(3) x 65 | 112.6 |
| scale error | 2 % of 1 g | 20.0 |
| cross-axis | 0.5 % of 1 g | 5.0 |
| zero-g drift, 35 degC, 3 axes | 0.5 mg x 35 x sqrt(3) | 30.3 |
| sensitivity drift, 35 degC | 0.01 %/degC x 35 = 0.35 % | 3.5 |
| total | | 171.4 |

Rounded up: **0.18 g**. The terms are 3-sigma maxima that will not all line up in one unit, so a good unit passes with a wide margin; the price is that the check is now a coarse gate. It still catches a wrong full-scale setting or unit conversion (a factor of 2 is 1.0 g off), a moving car (std and drift tests), and a gross fault, but it cannot see a 5 % scale error. A unit that fails it at the first calibration should be checked, not forced. Tested: a worst-case unit (|a| = 1.0696 g) passes; 1.25 g and 0.75 g fail.

**Motion/vibration limits (std) using the ST noise.** Noise is independent of ODR and range in high-performance mode [verified note 6/8]. Worst case at the schema's likely settings: accel 100 ug/rtHz with BW = ODR/2 = 833 Hz at the 1667 Hz ODR (DS13012 table 2 prints 1666; the register description says coefficient 4 of 6667 Hz): 2.9 mg rms; gyro 8 mdps/rtHz with LPF1 274 Hz (DS13012 table 58, FTYPE 000, ODR 1.67 kHz [verified]): 0.131 dps rms. The std limits stay **0.02 g (6.9x the worst noise)** and **0.5 dps (3.8x)**. Typical noise (60 ug, 5 mdps) is 1.7 mg and 0.083 dps. Engine vibration limits remain **[unverified]**: run with the engine off first. The Allan-style half-window test uses 5 sigma of the white-noise difference plus floors 1 mg and 0.02 dps; with ST's bias instability of 3 deg/h = 0.0008 dps typ and angular random walk 0.21 deg/sqrt(h) typ, 0.34 max [verified, table 2, T = 25 degC] the gyro is far more stable than the 10 s window needs, so the test is limited by noise and warm-up, not by the sensor's drift.

**Six-position limits.** Scale tolerance +-2 % plus cross-axis 0.5 %: **0.025** (was 0.02). Bias limit: 65 mg + 0.5 mg x 30 degC = 80 mg: **0.08 g** (was 0.05). Off-axis placement 0.1 g unchanged.

**Temperature bounds.** `ic_gyro_bias_tempco_bound_dps` = 0.015 dps/degC x |dT| (was 0.005), `ic_accel_bias_tempco_bound_g` = 0.5 mg/degC x |dT| (was 0.15) [verified maxima; typ 0.005 and 0.1]. Sensitivity change +-0.01 %/degC accel and +-0.015 %/degC gyro max [verified]. The die temperature sensor: 256 LSB/degC, 0 LSB at 25 degC typ, **absolute offset +-15 degC**, 52 Hz refresh [verified, table 4]; so `temp_c = 25 + raw / 256` is good for **differences** only. The bounds use differences.

### 4.2 Accel offset (one level window cannot give it)

Offset and tilt look the same in one orientation; the accel offset is stored as zero with `IC_F_ACCEL_BIAS` cleared until a six-position run sets it. Chip offset registers: X/Y/Z_OFS_USR (73h to 75h) hold an 8-bit accelerometer offset with a weight of 2^-10 g/LSB or 2^-6 g/LSB selected by USR_OFF_W (the extraction of the datasheet text lost the superscript: "2-10 g/LSB"; read as 2^-10 [derived], 0.977 mg/LSB, range +-124 mg, which would cover +-65 mg). **No gyro user-offset register exists in DS13012** [verified: only accel offset registers found]. Recommendation unchanged: keep raw data raw and apply the versioned offsets in software.

**Not in DS13012 (not guessed):** turn-on-to-turn-on repeatability of the zero-rate level, gyro g-sensitivity, a group-delay figure for the main (user-interface) filter chain (only the OIS chain has phase tables, 147 and 150 [verified]); table 58 gives the gyro LPF1 bandwidths (for example 67 Hz at 208 Hz ODR, 274 Hz at 1.67 kHz ODR with FTYPE 000), the delay itself is in an application note that was not read [unverified: AN5398].

### 4.3 Automatic gyro re-zero at key-on (owner requirement)

Why: the zero-rate level is +-3 dps unit to unit and moves 0.015 dps/degC; an uncorrected 1 dps integrates to 60 degrees in a minute. A stationary average removes it. Doing it at every power-up replaces any per-drive step by the owner.

```
power-up  ->  ic_rz_start(stored cal)           quality = STORED if a stored bias exists, else NONE
              for every sample:                 ic_rz_add(acc, gyro, temp, gyro_settling, speed?)
                gate: settling, |gyro| > 10 dps, | |a|-1 | > 0.35 g, speed > 1 km/h   -> drop the window, start again
                collect n_target samples (about 10 s)
                same tests as a calibration: std, two-half drift, gravity, gyro mean    -> else restart
                if a stored bias exists: |new - stored| <= 0.3 dps + 0.015 x |dT|       -> else reject (step_rejects++)
                accept: bias = mean, quality = REZERO_SPEED (speed known and ~0 the whole window) or REZERO_IMU
              ic_rz_commit(work copy)           writes bias + temperature into a RAM copy, reseals the CRC
```

Rules (all tested, `test_rezero`):
- **Never update from bad data.** A rejected window changes nothing; the bias stays the stored one (quality STORED) or zero (NONE). A finished re-zero ignores later samples.
- **Moving at power-up** (30 km/h for 1000 samples in the test): the window never completes; the output is the stored bias with quality STORED. The caller can start a new re-zero whenever the car later stops (traffic light, pit stop); the same code runs.
- **Speed is optional evidence.** GNSS speed or wheel speed above 1.0 km/h restarts the window; a window whose every sample had a valid speed at or below 1.0 km/h gets the higher quality. The limit is [unverified]: GNSS speed noise at standstill and VSS resolution were not re-read for this ticket. A negative or NaN speed counts as unknown.
- **Turn-on and settling.** The chip's turn-on time is 35 ms [verified]; the status register has a GYRO_SETTLING bit and the DRDY_MASK option masks data-ready until filter settling ends [verified]. The settling duration is not given as a number [unverified]. The driver passes the settling flag; `ic_rz_add` drops those samples and restarts.
- **Step limit.** A fresh bias that differs from the stored one by more than 0.3 dps plus the temperature bound is rejected even from a perfectly still car (the 0.3 dps allowance is [unverified]: the datasheet's in-run stability is far smaller, bias instability 0.0008 dps typ, but gives no turn-on repeatability). Repeated rejects (`step_rejects`) mean the stored bias is stale or the unit changed: that is a flag for a one-time recalibration, not for a per-drive step.
- **Not a new calibration.** The mount, scale and `cal_version` are untouched. The bias per key-on, its temperature and its quality belong in the log as metadata (TCAN-51 owns the slot; proposal: a 2-bit gyro-bias-quality field next to `CalApplied`, not in the schema yet).
- **Honest limit.** If the car is never still for 10 s after power-up and nothing was stored, quality stays NONE and the raw offset (up to 3 dps) stays in the data: it must be flagged invalid for integration. Engine-idle vibration may or may not pass the std limits [unverified]; the first bench result decides whether the window must finish before cranking.

**Agreement with the TCAN-47 time model (same chip, same datasheet).** (1) ODR: the chip has **no exact 1 kHz**; the selectable rates are 12.5, 26, 52, 104, 208, 416, 833, 1667, 3333 and 6667 Hz, nominally 6667 / coefficient [verified, DS13012 and `docs/journal/2026-12-17-tcan47-time-sync.md`]. The calibration code is independent of the rate: windows are counted in samples. The caller sets `n_target` = about 10 s x the **measured** sample rate (TCAN-47 provides the period, corrected with INTERNAL_FREQ_FINE): 8334 samples at 833 Hz, 16670 at 1667 Hz, 2080 if decimated to 208 Hz; the 200-sample minimum is 0.24 s at 833 Hz [derived]. (2) Group delay: both documents find no group delay for the main (SPI/FIFO) filter chain in DS13012 and treat it as **[unverified], measured on the bench (TCAN-47 B9)**. It shifts sample time by milliseconds only; it does not enter R, the biases or any limit here, so a later measured value changes nothing in this code. (3) The noise worst case above uses the same 1667 Hz setting TCAN-47 sizes its FIFO for. (4) Calibration windows must not span an ODR, full-scale or filter change (TCAN-47 reports `GI_ST_CFG_CHANGE`): the caller restarts the window (`ic_rz_start`); a calibration belongs to one sensor configuration, and `CalVersion` in the log identifies the mount calibration only, so the sensor configuration must be logged separately (TCAN-51).

Residual error after a successful re-zero: mean noise about 0.001 dps, plus temperature drift since the window: up to 0.015 dps/degC. A 10 degC warm-up of the die during a session is 0.15 dps worst case, about 9 degrees of integrated yaw per minute [derived]; hence the temperature is logged with the bias and a later stop can re-zero again.

## 5. Scale-factor checks

1. **1 g magnitude check (every level window, free).** `|a|` must be 1 g within 0.18 g (section 4.1). It detects gross scale errors and a moving car, not a few percent.
2. **Six-position method (optional, `ic_six_position`).** Each face up for 10 s. `bias_i = (p_up + p_down)/2`, `scale_i = (p_up - p_down)/2`. Tilt of the placement cancels in the sum and costs cos(theta) in the scale. Hand check, tested: 1.013 / -0.993 gives bias 0.010 and scale 1.003. Accepted for scale within 2.5 % of 1, bias under 0.08 g, off-axis under 0.1 g. It needs the sensor on a flat table and a square fixture (the SparkFun board is 25.4 mm square with 4 holes [verified]; a cube or block is needed, not designed). For this chip it removes the +-3.7 degree tilt uncertainty and the +-2 % scale error, so it is recommended.
3. **Gyro scale** has no cheap field check; factory +-2 % [verified] is assumed; a GNSS or turntable check is not designed [unverified].

## 6. Antenna-to-IMU lever arm

The record keeps `lever_m[3]` = (antenna phase centre) minus (IMU), in the vehicle frame (x forward, y left, z up), metres, flag `IC_F_LEVER` set only when the owner entered it. It is recorded, not used by any math here. Later use: GNSS speed and position refer to the antenna; yaw rate times the lever arm changes the antenna velocity (v = omega x r). How to measure: tape measure from the middle of the IMU package to the antenna's marked reference point, +-1 cm is plenty (1 cm at 100 dps is 0.017 m/s [derived]). The antenna's phase-centre offset is not used [unverified: not read].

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
  gyro_bias[3]  f32   dps, sensor axes (the stored fallback; the key-on re-zero overrides it in RAM)
  lever_m[3]    f32   vehicle frame
  tilt_sigma_deg, yaw_sigma_deg  f32  noise-only, see section 3
  crc           u32   CRC-32/IEEE (poly 0xEDB88320; check value 0xCBF43926 for "123456789", tested)
```

**Rules.** (1) Every new calibration increments `cal_version` (wrap 255 to 1, never 0). (2) `CalApplied` is true only if the CRC is good, the layout is known, the version is 1..255, **both TILT and YAW flags are set** and R is a rotation (`ic_applied`). It says nothing about the gyro bias; bias quality is a separate field (section 4.3). (3) A rejected estimate leaves the record untouched (tested). (4) A flag is set only by the step that measured the value. (5) The log slot is TCAN-51's. (6) Single-precision float; rounding error about 1e-7, irrelevant against degrees of uncertainty [derived]. (7) The key-on re-zero works on a RAM copy, so the stored record is not written every drive (no flash wear, no half-written record).

**Where it can live on the Teensy (options, nothing implemented).**

| Option | For | Against |
|---|---|---|
| A. Header of every log file (copy of the record) | Travels with the data; reproducible offline | The device needs the record from somewhere |
| B. A calibration file on the SD card (`imucal.bin`), read at boot | Easy for the owner to replace or inspect | SD must be present; a corrupt file must fall back to "not calibrated" (the CRC detects it) |
| C. Teensy 4.1 emulated EEPROM or Zephyr NVS | Survives SD removal | Wear and size [unverified: not read]; the repo uses Zephyr |
| D. Compile it into firmware | Trivial | A re-flash per calibration |

Suggestion: B as the working copy plus A as evidence, CRC checked at boot, "no calibration" as the safe state. Whether the last good re-zero bias is written back to B at shutdown (so the fallback stays fresh) is a TCAN-51 decision: once per key-on at most.

## 8. Tests and code

Code (no hardware, no storage): `ic_apply`, `ic_applied`, `ic_rot_ok`, `ic_crc32`, `ic_seal`, `ic_crc_ok`, `ic_stats_add`, `ic_win_*`, `ic_level_estimate`, `ic_level_combine`, `ic_fwd_estimate`, `ic_cal_from_level`, `ic_cal_add_yaw`, `ic_six_position`, `ic_roll_pitch_deg`, the temperature bounds, and the re-zero `ic_rz_start`, `ic_rz_add`, `ic_rz_commit`. Not called by any firmware.

`test_imucal` (hand-computed expectations): CRC check value, apply with a 90 degree yaw, 3-4-5 tilt, upside-down and on-side mounts, the worst-case ST unit accepted (3.48 degree tilt error by hand), noise within 5 sigma, rejections (moving, vibration, drift, short, magnitude, turning, 4.5 dps), 180-degree pair on a sloping floor, forward/braking events, end-to-end mount recovery, six-position, roll/pitch, temperature bounds, and the re-zero cases listed in section 4.3 plus the step-limit boundary (0.4 dps away rejected at the same temperature, accepted at +10 degC where the limit is 0.45). Mutation check: `scripts/mutation_check_gpsimu.py` runs 67 mutations, 67 killed (2 DBC mutations need cantools and were skipped here, as before).

## 9. What a six-axis IMU cannot give

- **No absolute yaw or heading.** Gravity does not constrain rotation about the vertical. Integrating the gyro Z drifts: at +-3 dps uncorrected 60 s accumulates up to 180 degrees; after the re-zero the residual is the section 4.3 figure. Nothing in code or schema labels yaw as a heading; `ImuAttitude` stays roll and pitch only.
- The yaw of the **mount** (section 3B) is a fixed offset between sensor and car, found from a motion direction. It is not a compass heading.
- **GNSS course over ground is not vehicle orientation**: direction of motion, undefined at standstill, different from heading in a slide. Use it only to decide when an event is straight.
- No reliable roll/pitch while accelerating from the accelerometer alone (a 0.5 g corner reads as 30 degrees of roll). The roll/pitch helper is for stationary checks.
- No position or velocity from double integration.
- Vibration and aliasing can corrupt the accelerometer mean: filter and sample-rate choices are TCAN-41; verify with the engine running.

## 10. What changed from the ICM-42688-P version

| Item | ICM-42688-P (2026-12-17) | ISM330DHCX (now) |
|---|---|---|
| Accel zero-g | +-20 mg | **+-65 mg** (max, 3 sigma); tilt 1.15 to **3.73 degrees** per axis |
| Gyro zero-rate | +-0.5 dps | **+-3 dps** |
| Accel/gyro temp coefficient | 0.15 mg/degC, 0.005 dps/degC | **0.5 mg/degC, 0.015 dps/degC** (3x) |
| Scale tolerance | 0.5 % | **2 %**; cross-axis 0.5 % / 1 % |
| Noise | 65-70 ug/rtHz, 2.8 mdps/rtHz | 60 (100 max) ug/rtHz, 5 (8 max) mdps/rtHz |
| Gyro mean limit | 1 dps | **4 dps** |
| Gravity limit | 1 g +-0.05 | **1 g +-0.18** |
| Six-position limits | 2 %, 0.05 g | 2.5 %, 0.08 g |
| Per-drive bias step | manual level window | **automatic key-on re-zero** |
| Sensor sign question | +1 g up not stated | stated in 4.6.2 [verified] |
| Group delay | tabulated | not in DS13012 [unverified] |
| Temperature | 132.48 LSB/degC, +-5 degC | 256 LSB/degC, **+-15 degC** absolute |
| Chip offset registers | accel and gyro | accel only |
| Dropped from the doc | ICM-specific filter and AAF text | |

**Questions for the owner:** (1) Confirm the frame (section 1). (2) Six-position method: yes (recommended now) or no? (3) IMU location and MountId. (4) Where the calibration and the last good bias live (section 7, with TCAN-51). (5) Is it acceptable that with no stop of about 10 s after power-up and no stored bias the gyro is flagged unusable for integration?

**Unverified items:** the right-hand sense of the gyro arrows; the chip's orientation on the SparkFun board; engine-idle vibration against the std limits; GNSS/wheel speed noise at standstill (1 km/h limit); the 0.3 dps step allowance and turn-on repeatability; gyro settling time; the 10 dps and 0.35 g gates; main-chain filter group delay; gyro g-sensitivity; accel offset register weight (2^-10 reading); Teensy storage sizes; antenna phase centre. All DS13012 min/max are 3-sigma characterization, not guaranteed.
