# Offline track analysis (TCAN-52)

`scripts/track_analysis.py` reads a GPS/IMU log on the Mac, finds laps, times them and compares them. Python 3 standard library only (numpy and
matplotlib are NOT installed on this Mac, so plots are written as SVG; nothing was pip-installed).

    python3 -I scripts/track_analysis.py LOG.csv --line LAT1,LON1,LAT2,LON2 --outdir out [--reverse] [--min-lap 20] [--max-gap 0.5]
    python3 -I scripts/test_track_analysis.py [--mutations]

Outputs in `--outdir`: `summary.csv` (one row per lap) and `track.svg` (driven line, speed, longitudinal and lateral G, yaw rate, speed vs
lap distance with one line per valid lap). Exit 0 = computed, 2 = refused or bad command line (stderr says which).

## Input format: `gpsimu-log-v0-PROVISIONAL`

**Provisional.** The real GPS/IMU log columns are ticket TCAN-51. Only the function `read_log()` knows this format; change it there and the
analysis does not change. Nothing here was captured from hardware.

Line 1 is exactly `#spec=gpsimu-log-v0-PROVISIONAL`, line 2 the header, then one row per sample. Required columns:
`t_s` (measurement time, s, must strictly increase), `lat_deg`, `lon_deg`, `speed_mps`, `course_deg`, `fix_quality` (integer, 0 = none,
>= 1 usable, `--min-fix`), `ax_g` (forward positive), `ay_g` (left positive), `az_g`, `gx_dps`, `gy_dps`, `gz_dps` (yaw rate, counter-clockwise seen from above
positive, so a left turn is positive), `rpm` (may be blank), `gnss_valid`, `imu_valid` (1/0). Optional: `seq` (sample counter, +1 per sample,
wraps at 65536; enables the dropped-sample check) and any extra columns (engine channels), which are carried but not used.

## What it does

- **Projection:** local equirectangular about the first good fix: x = R*dlon*cos(lat0) east, y = R*dlat north, R = 6371008.8 m (sphere).
  Error against haversine distance, measured in the tests (a property of the projection, not of GNSS): grows with distance d from the origin,
  about 0.015/0.055/0.22/0.5 m at d = 0.7/1.4/2.8/4.2 km at 45 deg latitude, and about 0.02/0.1/0.39/0.87 m at 60 deg; 0 on the equator. The
  tool refuses a track wider than 20 km. Fine for a circuit (a few hundred metres to ~2 km); the WGS-84 ellipsoid (up to ~0.3 % in distance) is not modelled.
- **Laps:** a lap is the time between two accepted crossings of the start/finish segment. A crossing counts when the car goes from the right of
  point 1 -> point 2 to its left (`--reverse` flips it), the crossing point lies on the segment, and it is at least `--min-lap` s (default 20) after the
  previous accepted one. Wrong-direction and debounced crossings are counted and printed. The crossing time is linearly interpolated between the
  two samples (assumes constant velocity over one sample interval). The part of the drive before the first crossing is not a lap.
- **Comparison:** best, mean, sample standard deviation (n-1), delta to best, RMS speed difference to the best lap on a 1 m distance grid, braking
  zone starts (first sample where `ax_g` <= -`--brake-g`, default 0.3 g, held for at least `--brake-min-s`, default 0.2 s; distance from the line).
- **Refuses rather than invents:** time not strictly increasing, no valid fix, over half the samples without a fix, track over 20 km, fewer than 2
  valid crossings, unreadable file: whole run refused. A **lap** touched by a time gap (> `--max-gap`, default 0.5 s), a sequence jump, a bad-fix run
  (counts the interval to the neighbouring good samples), or stale position (frozen position at > 1 m/s for >= `--stale-s`) is marked invalid: no time, no
  distance, no comparison; the reason is in `summary.csv`. IMU-invalid samples keep the lap time but no braking zones are reported. A gap that swallows a
  crossing never merges two laps into one.

## Honest limits

- Tested on **synthetic** logs only. Nothing here says anything about real GNSS accuracy; that must be measured on a real track against a reference.
- The only accuracy number is from the synthetic noise model: with independent Gaussian position noise of 0.5 m per axis at 20 m/s and 10 Hz, the
  predicted lap-time error is sqrt(2)*sqrt(2/3)*0.5/20 = 0.029 s RMS and 180 simulated laps gave 0.0289 s. Real GNSS error is not independent
  white noise (it is correlated, and speed/course/latency matter), so do not read this as the real figure.
- Lap time resolution is limited by the sample rate and the constant-velocity interpolation; the oval test sees ~1 ms where the synthetic speed steps
  from 20 to 30 m/s inside one 0.1 s sample.
- G values are used as logged: no mounting-orientation, gravity or bias correction (calibration is outside this ticket). Roll/pitch is not modelled.
- Not done (later per the ticket): sectors, reference-lap comparison, video alignment, a distance-resampled overlay across laps with different lines.
