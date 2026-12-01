# Adapter relief sensitivity (#1/#17)

**ADAPTER_RELIEF_SENSITIVITY_ONLY_OPEN.** Both SKF variants inherit the
versioned abutment evidence, including dated SKF product sheets. RE is
not compared. Four modes per seed: original (contact), full bore,
local counterbore, and axial setback. A 0.75 mm radial relief above the
fixed collar radius gives a 0.75 mm nominal gap; a local counterbore
extends 0.75 mm axially from the original adapter face. Axial setback
shortens the adapter from the hub side, retaining the fore-side endpoint.
It intentionally loses the hub face interface and is rejected even if
clearance improves.

For every upper/fore annular solid pair, independent nonnegative
radial and axial interval separations give the exact ideal coaxial
distance. Subtract a hypothetical 0.25 mm from each separation,
truncate at zero, and take their Euclidean norm. Require 0.50 mm
residual, no cross-owner contact, no positive-volume overlaps and
continuous positive-area hub/segment face contacts. The latter is an
envelope connectivity screen only. The pairwise debit is not an
identified tolerance, eccentricity, tilt, thermal or deflection bound.
Bearing envelopes are excluded from cross-owner checks.

Report remaining section area, polar area moment J, stock mass delta,
and normalized pure-torsion compliance sum(L/J) for connected adapters.
For a stepped relief, the weakest section has the same J as the full
bore but its ideal contribution to twist is shorter. Step root stress,
fillet, joint stiffness, attachment, fatigue and real load transfer
are unknown. No actual minimum wall or strength acceptance criterion
is asserted. All physical gates remain OPEN; no changes to integrated
mass, proof loads, design selection or Pareto ranking. Both apparently
passing local modes require subsequent external interference, practical
machining and connection studies.

Reproduce with python cad/test_elbow_adapter_relief.py and
python cad/elbow_adapter_relief.py --report results/cad_adapter_relief.json
--manifest results/cad_adapter_relief_manifest.json (one command).
CI regenerates report and manifest from both locked input paths.

## Review follow-up v2

Record all stations, exact cross-owner pair sets, limiting pair names and
residual minus target. The four passing modes have zero extra margin.
Boundary tests change relief/debits by 0.001 mm to detect threshold drift;
these are numerical sensitivity tests, not a machining specification.
