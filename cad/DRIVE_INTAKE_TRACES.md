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
