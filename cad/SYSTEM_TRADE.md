# Issue #1 / #2 — whole-arm mass and distal transmission sensitivity

**SYSTEM_SENSITIVITY_ONLY_OPEN.** No change to nominal configuration, BOM, the 550 g reference, permitted motion, proof cases or safety gates. This is not a joint design or an operating envelope.

## Mass/performance trade

Keep the previously assumed moving-component ledger except for the three elbow allocations (upper tip block, fore root block, rotating elbow set). They sum to 165 g; retained mass is 341.446 g. Replace them with a lumped mass at the elbow, split between upper carrier and forearm (0/50/100% assigned to upper). Both lumps have an assumed 35 mm gyration radius about the elbow center; inertia is transformed to each owning link COM by the parallel-axis theorem. This is a mass-distribution hypothesis, not a full mass-property bound or proof that any architecture fits. Retain nominal extra inertia proxies; actual spin and relative belt inertia remain unmodeled. The model does not count a component twice in the replacement.

Evaluate 550/600/650/700/750 g moving mass (tool and payload excluded), 3 ownership splits and both duty-move benchmarks (3 kg/0.50 s, 5 kg/0.65 s), using synchronous minimum-jerk moves of absolute angles from (0,0) to (60,60), (60,-60), (60,0), (0,60) degrees. Sample each of the 120 combinations at 1,001 instants. Use matching payload compensation; this does not release the motions. Provisional relative angles stay within ±150°; actual clearance is not implied. Motor, voltage and power are evaluated using the existing simplified loss model and instantaneous guard at minimum bus voltage (40 V); no thermal duty, actual voltage/torque curve, continuous source limit, real remote transmission loss, structural deflection or controller performance is established.

| Moving mass g | Elbow replacement budget g | 3 kg payload ratio | Worst sampled J1/J2 motor peak Nm (3 kg) | Worst sampled J1/J2 motor peak Nm (5 kg) |
|---:|---:|---:|---|---|
| 550 | 208.554 | 5.45 | 3.651 / 3.252 | 3.535 / 3.190 |
| 600 | 258.554 | 5.00 | 3.717 / 3.253 | 3.591 / 3.191 |
| 650 | 308.554 | 4.62 | 3.783 / 3.253 | 3.647 / 3.191 |
| 700 | 358.554 | 4.29 | 3.849 / 3.254 | 3.703 / 3.191 |
| 750 | 408.554 | 4.00 | 3.916 / 3.254 | 3.759 / 3.192 |

The peak values are separate maxima over 3 splits and 4 moves, not simultaneous values. All sampled points meet the existing instantaneous software screen. This is not continuous compliance or a thermal/strength rating. Increasing the target from 550 to 650 g makes 100 g available to the elbow package; with the same hypothetical 20 g reserve, 288.554 g vs 188.554 g. At 650 g, 3 kg/5 kg payload ratios become 4.615/7.692. Existing candidate loads and clearance are not automatically valid for the new mass distribution. No candidate is accepted, no nominal parameter is revised. Actual mass ownership, bridge, clamp/fastener geometry, joint offset, tolerance, cost and stiffness must be established together. The increase in allowed mass is not a measured cost saving.

## Remote belt: full distal torque at independent absolute angles

For payload+tool mass mt, define B=I2+m2*c2²+mt*L2², H=L1*(m2*c2+mt*L2), G2=g*(m2*c2+mt*L2), d=phi1−phi2. The ideal distal rigid-body demand is

`tau2 = B*alpha2 + H*(cos(d)*alpha1 − sin(d)*omega1²) + G2*cos(phi2)`.

This excludes motor inertia, upstream transfer-hub inertia proxies, spring compensation, and belt loss/inertia. For |omega1|≤v1, |alpha1|≤a1, |alpha2|≤a2, Cauchy–Schwarz and the triangle inequality give the analytic bound `|tau2| ≤ B*a2 + H*hypot(a1,v1²)+G2` at any angles in that *assumed* box. Coefficients are nonnegative for the valid positive-mass model. For a 60° minimum-jerk move over T the individual peak rate is 1.875*pi/3/T and peak acceleration (10/sqrt(3))*pi/3/T². These define a study box, **not an enforced controller acceleration cap**. At 650 g the largest bound over ownership splits is 13.842 Nm (3 kg) / 17.464 Nm (5 kg). Worst sampled demands are 13.132 / 16.774 Nm. Actual transmission load is not bounded by this expression when omitted dynamics or external forces act. Effective tension difference is |tau2| / pitch radius; shaft reaction also requires installed tension, direction, geometry and dynamics. Do not infer that the 2 kN proof case is excessive or reduce it based on these values.

Separate nominal-model compensation mismatch test: 9 combinations of actual and set payload (0/3/5 kg), counterrotation 60°/-60° in 0.65 s. With 0 kg actual and 5 kg setting, sample motor peaks 3.320/3.715 Nm instead of 0.530/0.218 Nm with the correct 0 kg setting, while the ideal distal demand remains 0.590 Nm. With 5 kg actual and zero setting the peaks are 5.046/4.136 Nm. Setting mismatch changes upstream torque requirement, not ideal prescribed distal demand; this does not simulate unexpected payload loss, brake engagement, collision or spring force transients. Real fault loads remain unquantified.

## Next design decision

The 550 g baseline remains a historical performance reference. The approved project-wide Pareto policy treats moving mass as a search objective rather than a universal feasibility limit; no released geometry or safety limits change. See `optimization/POLICY.md`. Use these mass scenarios to evaluate integrated elbow/axial-lane designs. Before selecting a belt or relaxing proof loads, establish the transmitted torque envelope including carrier-relative motion/loss, actual inertia, full load paths, tension, shock and setting faults; design and validate a command guard against supplier ratings (#2). Complete full assembly clearances and evidence-backed mass properties (#1). No performance, hardware or fabrication gate is closed.

## Reproduction

`python cad/test_system_trade.py`; `python cad/system_trade.py`; `python cad/verify_evidence.py`. The tracked JSON enumerates all cases, and CI checks regenerated evidence. The independent moment-elbow regression now verifies that the initial three samples pass but refinement finds a violation, plus independent eccentric-load and section formulas and station rejection.
