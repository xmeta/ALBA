# ALBA 3D packaging screen (Issue #1)

**Conceptual envelope model only. Manufacturing CAD, supplier geometry, FEA and hardware release remain OPEN.**

## Reproduce

From repository root (Python 3.11+, dependencies in `simulation/requirements.txt`):

```sh
python cad/test_envelope.py
python cad/envelope.py --q1 30 --q2 -75 --scad cad/nominal_pose.scad --report results/cad_envelope_screen.json
python cad/envelope.py --q1 30 --q2 -150 --forearm-z 35 --scad cad/offset_folded_pose.scad
python cad/mass_budget.py
python cad/verify_evidence.py
```

Open the `.scad` files in OpenSCAD. For another pose, pass `--q1`, `--q2` (degrees) and `--forearm-z` (mm). The exported shapes are extruded planar capsules, not real solids. The base motor azimuths (-150°, -30°), pulley axial centers (-140, -65, 0 mm), full-disk wrap/flange envelope (pitch radius + max(3 mm, thickness proxy), half-width = belt half-width + 4 mm), trimmed spar ends (48 mm from joint) and belt thickness proxy (3.6 mm) are screening hypotheses. The 3 mm threshold comes from `geometry.link_belt_separation_min` and is provisional. `scope.py` locks the shared geometry and drivetrain dimensions to the supported nominal configuration: incompatible inputs are rejected by the envelope and mass ledger rather than silently producing mixed evidence. Revise the proxy stack and ledger before widening this scope. The same thickness proxy is applied to primary and remote belts, including the wrap (full conservative disks; not actual tooth/flange shapes). Same-drive contacts are intentionally excluded; see `PAIRS` for the exact checked interfaces.

## Results and decisions

Each variant evaluates 2,989 sampled poses: q1=-120..120° (provisional; no released q1 range), q2=-150..150°, grid 5°. Same-plane arrangement: 1,176 overlap poses, all 2,989 poses below 3 mm (minimum -19 mm overlap proxy). Forearm offset +35 mm: no overlap, but all 2,989 poses below 3 mm for represented pairs (minimum 2.6499 mm, upper spar vs remote wrap/flange disk). Neither variant meets the clearance criterion; the larger wrap envelope explains the reduction. Increasing the forearm offset alone cannot resolve the upper-spar/remote-wrap clearance. Next, examine trimmed spar/end-block geometry and actual wrap/flange envelopes without weakening the load path. The report contains minima for all 85 screened part pairs per variant. CI regenerates both SCAD and both JSON files into a temporary directory and compares them against the tracked evidence, including regression counts and gap values. That variant is a **candidate only**: offset requires new elbow hub, bearings and out-of-plane load analysis (5.15 kg TCP load at 35 mm offset alone produces ~1.77 Nm additional static bending about an in-plane axis, excluding other loads). Axial lane spacing also produces a deep base package; no base-size or stiffness approval.

The mass ledger is not derived from a solid CAD assembly. Density, belt linear mass, blocks, bearings, guards and hub masses are assumptions. It computes COM and planar inertia via the parallel-axis theorem; preserves a nonzero extra inertia reserve and does not change `config/nominal.toml`. Uniform mass multipliers are sensitivity cases, not confidence intervals. Baseline 0.506 kg, +25% 0.633 kg, +50% 0.760 kg. Peak motor torque for 3 kg/0.5 s is approximately 3.59/3.25, 3.70/3.28, 3.82/3.31 Nm respectively (rigid-body co-rotation only). The 0.55 kg mass budget has only ~44 g headroom even before omitted parts are resolved. No performance release follows.

## Gate closure requirements

- Replace proxy geometry with vendor drawings and actual toothed pulleys, flanges, hub/bearing stacks, fasteners, end blocks, shear webs, belt guards, cables, base, brakes, balancer, tool and payload envelope.
- Establish q1 travel, mechanical stops and continuous swept collision bounds, including tolerances, dynamic belt motion and assembly/service clearances. Grid sampling cannot rule out collisions between samples.
- Resolve offset design and bending/torsional stiffness, bearing loads, fatigue and extra adapter mass. Check actual full 3D load paths.
- Use as-built or detailed CAD mass properties to replace allocations; account for relative belt motion and omitted rotating components without double counting. Recompute dynamics and power constraints.

Issue #1 stays OPEN. The software tests validate the screening geometry implementation, not the hardware.
