# 2026-12-17 TCAN-52: offline track analysis tool

Mac command-line tool `scripts/track_analysis.py` (README: `docs/track-analysis.md`). Brief sections 5-7 and 9: plot the driven route, find laps,
compare speed and braking, flag bad data. No hardware exists, so everything is tested on synthetic logs with hand-computed answers.

## Decisions

- **Standard library only.** `numpy` and `matplotlib` are not installed here (checked with `python3 -c`), nothing was installed. Plots are hand-written SVG.
- **Input is PROVISIONAL** (`gpsimu-log-v0-PROVISIONAL`, header line `#spec=...`). One function, `read_log()`, is the whole adapter, so TCAN-51 can change the
  columns without touching the analysis. No real log was used; the sample `LOG0002.CSV` in the main checkout is a CAN-frame log, not a GPS/IMU log, and was not copied.
- **Refuse, do not invent.** Whole-log problems stop the run (exit 2). A defect inside a lap makes that lap invalid with a reason; no value is interpolated across a gap or a bad fix.
- **Direction:** the car must cross the line from the right of point 1 -> 2 to its left. Debounce is a minimum lap time (default 20 s).

## Tests (synthetic, answers worked out by hand)

- 18 tests, 18 mutations of the tool each caught by at least one test (`--mutations`).
- Circle R=100 m at 20 m/s: lap = 10*pi s = 31.4159 s, length 200*pi m. Oval (200 m straights, 50 m radius): perimeter 400+100*pi m; with a braking profile
  (30 m/s to 150 m, -8 m/s2 to 20 m/s) lap time 6.25 + (perimeter - 181.25)/20 = 32.8955 s and braking start 150 m, found at the first sample after onset.
- Noise: 60 seeds x 3 laps, 0.5 m per axis: lap-time RMS error 0.0289 s against 0.0289 s predicted by the noise model. This is a statement about the model only.
- Gap inside a lap, gap over the line (laps are not merged), dropped sample (sequence), low fix and invalid flag, frozen position, time going backwards or repeating,
  IMU-invalid lap (time kept, braking dropped), wrong direction (0 laps, refused; works with `--reverse`), jitter at the line (hand counts: 1 accepted, 4 debounced), crossing beyond the line's end.
- Projection against an independent haversine: table in the README.
- One finding while testing: the oval lap time was 1.1 ms off because the synthetic speed steps from 20 to 30 m/s at the line inside one sample; tolerance for that case is 5 ms, with the reason in the test.

## Open items for the owner

- TCAN-51 must replace `read_log()`/the column spec; units (g vs m/s2, deg/s, sign of yaw and lateral G) are my assumptions, and the vehicle-frame mapping is not applied.
- Real accuracy is unknown until logged on a track against a reference (the ticket says so). The default thresholds (0.5 s gap, 20 s min lap, 0.3 g brake) are guesses to tune on real data.
- Sectors and reference-lap comparison are not built.
