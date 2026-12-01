# Synchronized model port traces for manufacturer intake (#2)

Generate 24 stock hypotheses × 2 benchmark payloads × 4 outbound
moves × 3 compensation settings (0/3/5 kg) = 576 traces, 1001 samples
each. Every row retains the actual same-sample angles, velocities,
accelerations, primary motor-side torque proxy (excluding motor rotor
acceleration), primary generalized load-side torque proxy (including
lumped extras, after upstream compensation), ideal distal remote torque,
and relative angular speed w2−w1. Primary input speed uses the existing
absolute-link ratio model. Remote speed is relative to upper carrier;
co-rotation has zero relative belt speed, but nonzero holding torque.
Relative-frame power is not total absolute power.

These are model ports, not identified individual belt loads. The
existing direction-dependent efficiency proxy is used only for primary
motor-side calculations; do not infer physical loss allocation across
three belts. Remote torque on a prescribed trajectory is unaffected
by the upstream compensation setting; primary residual changes.
Separate the lumped extras and compensation in the CSV. Preserve
simultaneous torque/speed extrema and powers with sample index/time.
Never combine independent extrema into a fictitious operating point.

Run:
```sh
python cad/drive_intake_traces.py --report results/cad_drive_intake_traces.json --manifest results/cad_drive_intake_traces_manifest.json --trace-gzip results/cad_drive_intake_traces.csv.gz
```

CSV trace index maps to report identity; uncompressed CSV bytes and
each block of rows are hashed (12 significant digits, ASCII, LF).
CI regenerates summary and hashes from both validated parent paths
and publishes compressed CSV. This is outbound benchmark data only,
not actual duty cycle, continuous power rating, return/dwell thermal
history or verified reachable command envelope. Actual stage inertia,
loss distribution, fault and external loads, real pulleys and vendor
sizing/measurement remain OPEN. No guard, proof, rating or selection.

## Cycle sensitivity and review follow-up v2

The outbound CSV remains unchanged in scope. Every trace now has a
separate nominal cycle summary: outbound T, static far dwell D,
time-reversed return T, static home dwell D. T/D = .50/1.00 or
.65/2.35 s (3 or 6 s cycles). The gross ideal rigid-body terms are
velocity-even, so reverse q, a, gross and distal arrays, negate and
reverse w, and recompute motor-port direction-dependent losses. Keep
both dwell boundaries with zero velocity and acceleration, 2003 unique
nonuniform time nodes per cycle. Integrate squared torque, positive
and negative mechanical power separately by trapezoids. Report RMS
torque, positive/negative mechanical energy and average absolute power.
These are sampled estimates, not electrical recovery, temperature or
actual duty. The return/dwell nodes are reconstructed in CI; the
published CSV still contains only the outbound 576,576 rows.

All 576 outbound and cycle summaries check first exact tie indices
and simultaneous values at each extremum. Compare outbound CSV
values at those indices with rounding tolerance (12 significant digits,
relative 2e-11 / absolute 1e-12), do not reselect rounded ties.
Before publication, stream-decompress gzip and verify header, row
ordering, row counts, each block digest, full digest and manifest.
Negative fixtures cover missing, modified, reordered, extra and
truncated data. No actual capacity, guard or physical gate change.

## Review follow-up v3

Cycle node grids, static dwell values and closed-path work identities are
regressed for all traces. Work now integrates the piecewise-linear signed
power interpolant, splitting at each zero crossing. Keep the earlier
clipped-sample trapezoids and their differences as separate fields. This
is a change of quadrature definition, not a convergence/error bound on
continuous physics; RMS still integrates sampled torque squared.
See [REMOTE_INERTIA_DRAG.md](REMOTE_INERTIA_DRAG.md) for the conditional
inertia partition and relative drag model, not a measured transmission.
