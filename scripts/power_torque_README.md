# Power and torque estimate (TCAN-42)

**An ESTIMATE from a road pull, not a dyno.** Offline on the Mac; reads a decoded log, never touches the car. Method, sources, sensitivity and error budget:
`docs/journal/2026-12-17-tcan42-power-torque.md`. What you must supply: `docs/user-todo/power-torque-todo.md`.

    python3 -I scripts/estimate_power_torque.py --car scripts/power_torque_car.toml LOG.csv [--out DIR] [--assume-full-throttle]

Python 3.11+ (uses `tomllib`) and the standard library only. numpy and matplotlib are not installed here and are not used; the plot is written as SVG.

## Input: provisional CSV v1 (to be replaced by the real columns, TCAN-51)

    # trackcan-power-torque-csv v1
    t_s,speed_kmh,rpm,accel_long_ms2,gear,throttle_pct,valid
    100.000,52.31,2512,,3,100,1

Required: `t_s`, `speed_kmh`, `rpm`. Optional (a blank cell = not available): `accel_long_ms2` (slope check), `gear` (1-based), `throttle_pct` (full throttle is >= 95), `valid` (0 = bad sample).
Without `throttle_pct` the tool refuses unless you pass `--assume-full-throttle`. The adapter is the one function `read_log()`; nothing else knows the file layout.

## Car file

`scripts/power_torque_car.toml`: mass (with driver and fuel), Cd*A, Crr, drivetrain loss, tyre circumference, final drive, wheel and engine inertia, air density, gear ratios, optional `[limits]`.
As shipped every number is a placeholder marked UNCONFIRMED and the gear ratios are empty, so **it refuses to run**. Set `confirmed = true` only when every value is measured or read from a source.
While `confirmed = false` the output carries a loud warning (terminal, `results.csv`, plot).

## Output (folder given by `--out`, default `<log name>_power_torque`)

- `results.csv`: per smoothed sample: speed, rpm, acceleration, wheel power, crank power (kW, hp), crank torque (N*m, lb-ft).
- `inputs.json`: every constant and limit used, the log's SHA-256, each pull's decision and reasons, the warnings. Keep it with the plot.
- `plot.svg`: power (hp) and torque (N*m) against rpm. Power and torque are at the crank, after the assumed drivetrain loss.

Exit 0 = at least one pull accepted. Exit 2 = nothing accepted or bad input (message on stderr, nothing written). A rejected pull in a log with a good one is named in the terminal output.

## Tests

    python3 -I scripts/test_estimate_power_torque.py        # 134 checks on synthetic pulls with known answers
    python3 -I scripts/mutation_check_power_torque.py       # 39 deliberate bugs, each must fail the tests
    python3 -I scripts/power_torque_sensitivity.py          # the sensitivity table in the journal
