# Issue #1 — elbow cross-section and load-path feasibility screen

**SECTION_SCREEN_ONLY_OPEN — not a released design.** The 30 mm offset layout is a candidate. This study sizes a local coaxial section and rejects the current mass proxy; it does not certify 3D assembly clearance, strength, safety or procurement.

## Section candidate and interfaces

Elbow origin is the remote pulley axis; z is the axis direction, belt centered at z=0. Upper arm supports a stationary spindle; the rotating bearing outer rings support the remote pulley/hub and forearm adapter. Relative elbow angle is the rotation of this hub with respect to the upper arm. The holding brake remains at base; belt failure can release the elbow.

| Item | Screening dimensions |
|---|---|
| Two bearing envelopes | SKF W 61904, 20×37×9 mm, C0=3.65 kN each |
| Support centers / outer axial edges | z=±15 mm / ±19.5 mm |
| Hollow steel spindle | OD20 / ID12, z=-28 to +24 mm |
| Aluminium hub sleeve | OD43 / ID37, z=-21 to +21 mm |
| Rim proxy | radii 31–34.5 mm, 25 mm axial width, teeth/flanges omitted |
| Web proxy | continuous annulus, 2.5 mm thickness |
| Forearm adapter proxy | OD43 / ID26, z=+21 to +30 mm |
| Upper spar internal inserts (2) | OD17.6 / ID12, overlap 40 mm in ID18 tube, nominal radial bondline 0.2 mm |

Local axial gap between stationary root face and rotating sleeve is 7 mm; wrap envelope to root face is 11.5 mm. These are station distances, not actual bridge clearance. The cutaway SCAD shows only the coaxial station solids, **not** a full rotating assembly or spar inserts. The chosen bearing envelope and nominal C0 come from [SKF W 61904 product page](https://www.skf.com/in/products/rolling-bearings/ball-bearings/deep-groove-ball-bearings/productid-W%2061904). The same SKF live product page (accessed 2026-12-01; revision not stated) lists net mass 36.4 g and basic dynamic rating C=5.53 kN. The retained 40 g per bearing is an allocation, not catalogue mass. Replacing it with catalogue mass alone saves 7.2 g total and does not reverse the rejection. Structured provenance and alternative catalogue values are in `lightweight_elbow.py` and `results/cad_lightweight_elbow.json`. Material densities are assumptions. The rotor uses outer-ring rotation; actual fit/load direction, tolerances, retaining shoulders/rings, one locating and one axial-accommodating support, sealing, clearance, preload/drag and fatigue remain open. See [SKF support arrangement guidance](https://www.skf.com/group/products/mounted-bearings/roller-bearing-units/pillow-block-units/locating-nonlocating). A bearing's static load rating is not a fatigue, shock, combined-load or safety qualification.

## Load paths and missing physics

- Remote belt forces → rotating rim/web/hub → two bearings → stationary spindle → root bridge → upper spar inserts/bonds → shoulder carrier/base.
- Forearm/TCP force and out-of-plane moment → offset adapter → hub/bearings → same structural path. Elbow drive torque is transmitted by hub/adapter to forearm, not by torsion of the ideal freely rotating bearing pair.
- Balancer spring and guide forces act at base; the actual base hub, carriage, guide and spindle reactions are not in this model. Balancer torque is applied upstream of the remote belt. The **remote belt must transmit full distal torque**, not just the motor residual after gravity compensation. At co-rotation, distal torque = `(I2 + m2*c2² + mt*L2² + m2*L1*c2 + mt*L1*L2)*ddphi + g*(m2*c2 + mt*L2)*cos(phi)`; this excludes belt inertia/friction and unmodelled payload offsets. Required effective tension difference = abs(torque)/pitch radius; this does not determine installed pretension or total shaft load.
- Root bending screen uses 2 kN proof force at z=0 and independently summed sampled distal resultant at z=+30 mm, with root at z=-28 mm. Uniform, unnotched hollow section only. Actual stress concentrations, bridge/bond peel, shaft fatigue, thrust, preload, transient and simultaneous loading, and bearing stiffness/life need separate evidence. Not an upper bound on actual bearing loading.

At 5 kg/0.65 s, the sampled remote torque peak is 16.918 Nm (effective tension 483.19 N); horizontal static distal torque is 10.340 Nm (295.30 N), despite the low motor residual. Proof-plus-sampled radial reactions are 1.043/1.130 kN; C0/radial screen ratio 3.23 (not an acceptance ratio). Nominal root bending moment 61.01 Nm and unnotched section stress 89.24 MPa. No material allowable or safety factor is inferred. The new independent tests check static gravity, prescribed velocity/acceleration, offset zero, support spacing and the shaft bending formula.

### Implication for the belt sizing gate (#2)

The nominal primary output peak 28.5 Nm and the ideal 5 kg balancer coefficient 9.3195 Nm are both upstream of the remote span. Their arithmetic sum, 37.8195 Nm (about 1.080 kN effective tension at the 44T radius), is an illustrative torque-addition case, not a verified reachable maximum or a certified bound. A controller limit on motor torque alone does not limit remote-belt torque to 28.5 Nm. Include balance settings, loss directions, transfer-hub inertia, preload, disturbance and fault cases in manufacturer sizing and a transmitted-torque command guard. The 2 kN proof case is not an operating rating and remains unchanged pending review of #2.

## Mass decision: do not adopt this stack as the baseline

The annular proxy masses are non-overlapping by construction, but actual teeth, bearing mass, retainers, root bridge, forearm attachment, encoder and fasteners are not included. No manufacturing mass lower bound is claimed. The prior ledger allocated 165 g to the upper tip, forearm root and elbow pulley/hub/bearing set together. With remaining components unchanged, the available combined mass budget is 208.6 g. This candidate's incomplete subtotal is **320.7 g**, already 112.2 g over that budget; substituting it gives a provisional moving mass of 662.2 g before the omitted parts. No nominal configuration change. A smaller bearing/spindle stack, an integrated thin-web rim/hub and a structurally validated lightweight bridge should be compared; do not remove material based solely on this stress proxy. Actual bearing mass and strength must be established first.

## Reproduce / remaining gates

`python cad/test_refine_layout.py`, `python cad/test_elbow_stack.py`, `python cad/elbow_stack.py`, `python cad/verify_evidence.py`. The local section and JSON are generated evidence. Need actual bearing/shaft fits and retention, tooth/rim geometry, noninterference of bridge and forearm adapter across all motion, coupled structural and bond stress analysis, verified mass/COM/inertia, and base balancer reaction analysis. The insert overlap is a geometry allocation only, not a bond acceptance or an approved cut length. Issue #1 and all hardware gates remain OPEN.
