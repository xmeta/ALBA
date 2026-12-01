# Issue #1 — single moment-support bearing trade and tighter local gap certificates

**MOMENT_TRADE_ONLY_OPEN.** No nominal design, operating range, BOM or physical release gate changes. The single-ring section is a candidate comparison, not a complete CAD model or bearing selection.

## Supplier evidence and load equation

THK [515-1E, A18-27 (PDF p.2)](https://tech.thk.com/en/products/pdfs/en_a18_026.pdf#page=2), retrieved 2026-12-01, specifies RE two-piece inner ring for outer-ring rotation. The exact model options, availability, drawing revision, seals and preload are not frozen. Values below are catalogue entries, not as-built masses. Do not substitute RB roller pitch diameters. THK [515-1E, B18-8 (PDF p.1)](https://tech.thk.com/en/products/pdf/en_b18_008.pdf#page=1) gives the equivalent radial load `P0 = Fr + 2M/dp + 0.44 Fa` (M in N mm; dp in mm). For service selection THK gives minimum static safety factor guidance 2 without vibration/impact, 5 with vibration/impact, and recommends at least 7 considering dynamic performance. Here `C0/P0 >= 2` is **only a comparison filter for the independent proof-plus-sampled load screen**, not the service requirement or qualification. Do not infer fatigue life or use the radial rating as a moment rating.

| Model | d/D/B (mm) | dp (mm) | C/C0 (kN) | Catalogue mass (g) |
|---|---|---:|---:|---:|
| RE 2008 | 20/36/8 | 29 | 3.23/3.10 | 40 |
| RE 2508 | 25/41/8 | 34 | 3.63/3.83 | 50 |
| RE 3010 | 30/55/10 | 43.5 | 7.35/8.36 | 120 |
| RE 3510 | 35/60/10 | 48.5 | 7.64/9.12 | 130 |
| RE 4010 | 40/65/10 | 53.5 | 8.33/10.60 | 160 |

## Dimensioned section proxy and load path

Remote 44T rim remains the prior radii 31–34.5 mm, width 25 mm. Ring centers z=0 or +5 mm; forearm z=30 or +35 mm. Fixed inner ring on a hollow steel stub (3 mm wall), inner clamp shoulders at both faces (2 mm axial thickness; catalogue ds maximum used as outer radius diameter), rotating outer seat (2.5 mm radial wall), outer clamp shoulders at both faces (Dh minimum as inside diameter), and rotating annular adapter to the forearm. Radial web 2.5 mm thick connects seat to rim. Upper inserts retain prior 40 mm overlap proxy. Rings that do not fit the nominal rim inner radius plus the assumed seat wall, belt width, or axial extension are rejected at the station check. Clamping both sides of the split inner ring is necessary; the proxy does not determine bolt pattern, screw strength, shoulder pressure, deformation, preload or retention. The root support face is no closer than z=-19.5 mm. Actual stationary bridge, forearm attachment, guards, encoder, fasteners, teeth/flanges and housing tolerances are not represented; the 20 g reserve is only the same hypothetical comparison reserve as before. The mass is neither a certified lower bound nor complete mass properties. No mass reduction is booked.

2 kN proof reaction at z=0 plus the maximum of the two sampled distal force resultants at the forearm lane are independently combined as magnitudes: `Fr=proof+f`, `M=proof*abs(z)+f*abs(offset-z)`, `Fa=0` assumed for this planar screen. The base balancer reaction paths, dynamic belt loads, thrust, faults and actual simultaneous forces are unresolved. The stub-root bending proxy includes both force lever arms, uniform unnotched steel section; it omits clamp/contact stresses and housing deformation. The rotating outer ring transmits support forces and tilting moments to the stationary inner ring; elbow drive torque travels via rim/web/seat/adapter to forearm, not through the rolling elements as drive torque.

Local clearance compares new axis-centered disk envelopes against the represented upper and fore spar capsules. Their distances are invariant under rotation about the elbow or common shoulder rotation. Also retain all existing 85 pair bounds with corresponding forearm lane. Belt/rim contact and inner/outer mounting interfaces are deliberate exclusions; the annular section stations do not certify actual mounting. The 4 mm screening threshold includes a hypothetical 1 mm gap debit; this is not a tolerance stack. All actual clamp/bridge interfaces, vibration and swept assembly must be checked later.

## Results and decision

20 parameter points: 12 station-compatible, 8 rejected (RE 3510 and RE 4010 seat exceeds prior rim inner radius). Minimum subtotal by compatible ring:

| Ring | Subtotal (g) | C0/P0 | Stub root stress (MPa) | Combined represented gap lower (mm) |
|---|---:|---:|---:|---:|
| RE 2008 | 201.51 | 1.369 | 72.51 | 4.4141 |
| RE 2508 | 223.94 | 1.711 | 42.33 | 4.4141 |
| RE 3010 | 319.52 | 3.791 | 27.65 | 4.4141 |

All miss the 188.554 g subtotal target with reserve. Zero pass all comparison filters. This rejects only the sampled ring/seat/rim/offset family under these assumptions, not all single-bearing mechanisms. The RE 2008 mass advantage does not compensate for its low load ratio. RE 3010 has improved load ratio but a heavier section, and its narrow web/interface needs a structural redesign. The ratio does not meet the vibration/impact service guidance; this is not a service assessment. No ring is selected. Next compare a shorter offset enabled by axial lane relocation and/or reduced actual proof-load envelope based on independent belt sizing evidence (#2); never reduce proof loads merely to pass the comparison. If necessary revisit the 0.55 kg mass goal and quantify performance/value trade-offs instead of indefinitely shrinking unqualified components.

## Adaptive clearance follow-up (PR #14 review)

Retain the existing fork report unchanged. Extract its local part/pair generators. For the fork variant with greatest prior continuous lower bound, apply `adaptive_gap.certify` separately to each moving pair. Radius = maximum distance of the moving capsule centerline endpoints to elbow center; radius of the capsule stays invariant in the segment-distance formula. Midpoint displacement bound is radius × angular half-width (radians). For each interval take max of signed axial separation and midpoint gap minus displacement bound. Subdivide only when not established and no violating sample; retain a valid interval lower bound even when stopped at a violation or depth limit. Distinguish `PROVEN_PROXY`, `VIOLATION_SAMPLE` and `UNPROVEN`, not treating failure to prove as collision. This is analytic Lipschitz reasoning evaluated in ordinary floating point, not directed-rounding interval arithmetic. Endpoint/off-grid and common-rotation tests cover the full 40 local pairs of the selected fork candidate. The earlier 2.226 mm lower bound is improved to 3.000 mm (threshold equality, no tolerance or deflection margin), `PROVEN_PROXY` for the represented local pairs. Mass remains overweight, so the fork decision does not change. Other 23 fork variants retain their original bounds; no inference about omitted geometry.

## Reproduction

`python cad/test_moment_elbow.py`; `python cad/moment_elbow.py`; `python cad/verify_evidence.py`. Evidence contains catalogue provenance, all cases and pair certificates. Issue #1/#2 and all physical gates remain OPEN.
