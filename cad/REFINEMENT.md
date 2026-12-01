# Issue #1 — continuous proxy clearance and elbow support trade study

Status: **CONCEPT_SCREEN_ONLY_OPEN**. This is not a released layout, tolerance stack, CAD assembly, or bearing selection. Nominal configuration and existing evidence are unchanged.

## Clearance proof within the represented geometry

The 85 interfaces from `envelope.PAIRS` are partitioned into three classes. Fixed base parts have constant clearance. Upper-arm spars and remote drive envelopes rotate together about the shoulder, so their pairwise distance is invariant. For every other represented pair the axial intervals are invariant; the signed axial interval separation is a lower bound on `envelope.clearance`, regardless of the planar motion. These facts give a lower bound for every real q1/q2, not merely a grid of poses. This conclusion holds only for the fixed proxy shapes and the enumerated interfaces. Off-grid checks are regression tests, not the basis of the bound. Any new motion group or changed pair count requires re-auditing the partition.

| Candidate | Upper chord centers | End trim (proxy centerline) | Forearm axial offset | Continuous proxy gap lower bound | Gap after assumed 1 mm debit |
|---|---:|---:|---:|---:|---:|
| Offset baseline | ±18 mm | 48 mm | 35 mm | 2.6499 mm | 1.6499 mm |
| Trim only | ±18 mm | 51 mm | 35 mm | 3.4141 mm | 2.4141 mm |
| Reduced chord and offset | ±17 mm | 51 mm | 30 mm | 4.4141 mm | 3.4141 mm |

The 1 mm debit is an assumed **total pairwise gap reduction** for a sensitivity screen, not measured manufacturing tolerance, thermal growth, or belt vibration. Actual parts and all omitted interfaces need their own justified error budgets. The 3 mm criterion is inherited from the supported nominal configuration. The third candidate clears that proxy screen, not the hardware gate. Do not cut the actual tubes to the proxy dimensions: root/tip blocks, joint inserts, 40 mm nominal bond overlap, webs, belt flanges, fasteners and guards must be designed together.

## Structural trade-off

Two OD20/ID18 mm tubes, longitudinal modulus assumed 100 GPa, perfect common bending strain and no slip: EI = 2 E (I_tube + A_tube d²). Moving chord centers inward from ±18 to ±17 mm changes this ideal term from 4,408 to 3,990 N·m² (90.52%). This is not an effective arm stiffness prediction: webs, bonds, end blocks, torsion and shear lag are absent. The centerline span proxy decreases from 144 to 138 mm; no mass saving is booked. Re-evaluate the actual section, overlap and load transfer before selecting a layout.

## Elbow bearing load screen

Assume transverse forces and two simple radial supports at axial positions a,b. The force F at axial position z gives reactions R_a = −(b−z)F/(b−a), R_b = −(z−a)F/(b−a). Superpose vector reactions of individual forces. Belt proof force at z=0 is 2 kN (existing structural case); forearm plus TCP load at z=offset is derived from gravity and the co-rotation acceleration trajectory using nominal forearm mass and COM. For support spacing 20/30/40 mm, report independent triangle-inequality sums of the belt proof reactions and the peak sampled forearm-resultant reactions. This is a deliberately combined screening case, not a measured simultaneous operating load or a bound for arbitrary trajectories. The static and sampled dynamic offset moments are separate. No drive torque through the bearing pair is assumed.

For 5 kg + tool, 0.65 s benchmark, nominal forearm 0.24 kg, 30 mm offset and 30 mm bearing center spacing: static offset moment 1.586 Nm, sampled dynamic offset moment 2.590 Nm, support reaction screening magnitudes 1.043/1.130 kN. This does not specify actual bearing outer diameters or axial fit (supports may need to nest inside the hub), preload, shaft bending, shock, contact stress, bearing life, fatigue or additional axial loads. Actual pulley force and hub geometry are unresolved. The base balancer forces, guide reactions and their load paths are omitted; the result is not a comprehensive upper bound on assembled bearing loads. The distal transmission carries the full forearm torque, including the part supplied by the upstream balancer; motor residual torque is not the remote-belt torque. See `ELBOW_STACK.md` for the separate section study. Repeat once full 3D load path is known.

## Reproduce

From root: `python cad/test_refine_layout.py`, `python cad/refine_layout.py`, `python cad/verify_evidence.py`. The new JSON and SCAD are checked by CI in addition to existing baseline evidence. `refined_folded_pose.scad` is an envelope visualization. No existing nominal parameter, load rating, mass budget or release gate is changed. Issue #1 remains open; actual end block and bearing stack are next.
