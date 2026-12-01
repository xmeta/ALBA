# Distal rigid-body load update for rotor stock hypotheses (#1/#2/#17)

Rebuild all 24 planar mass allocations by replacing shaft, hub, adapter,
rim and web rows with the explicit solid annuli, including new retaining
rings, spacers, rim extension and flanges. Retain the previous bearing
mass split and belt/bridge/other allocations. No double count of bearing
envelopes. The old integrated report remains unchanged. These are
provisional allocations, not actual manufacturing mass or 3D inertia.

Use the existing distal rigid-body torque equation in absolute-angle
coordinates, with updated mass/COM/polar inertia. For both matched
payload benchmarks, evaluate the four 60-degree minimum-jerk moves
(1001 samples each), signed torque extrema, absolute sampled peak,
distal force resultant, and arbitrary-angle kinematic-box bound.
Torque divided by pitch radius is effective tension difference only;
individual tensions/shaft loads need installed tension and load history.
The ideal bound does not cover transmission losses/inertia, mismatch,
faults, shock, or actual guard/rating.

The rotor min-cut traction value is conditional on the entire stated
torque crossing the ideal rim-to-terminal-adapter graph. Actual rotor
inertia and other distributed body loads can change the internal torque;
do not call this the actual interface stress or its guaranteed bound.
A disconnected graph has no finite conditional value. All 24 hypotheses
are retained; no design selection, cost/rating, guard or physical gate
change. Issue #2 is OPEN; vendor sizing, tension, proof loads and complete
transmission guard remain required.

CI reproduces the report and manifest from validated input paths.
Independent closed-form mass deltas, mass properties and ideal box
bounds are tested along with signed sampled peak and tension identities.

## Review follow-up v2

Resolve seed identity via validated relief ID and concept ID, not bearing
name. Record relief manifest and per-case cut digest. Scalar force and
torque oracles verify all signed sampled extrema and resultant peaks.
See [ELBOW_TENSION_SENSITIVITY.md](ELBOW_TENSION_SENSITIVITY.md) for the
conditional common-mode tension study.
