# Axial web relocation and belt side-gap stock study (#1/#17)

24 hypotheses: four SKF relief parents, three web stations (centre,
positive and negative), two nominal side gaps (0 and 0.75 mm).
Relocate the 2.5 mm web to z=16..18.5 or -18.5..-16 mm. Keep radial
dimensions. Move flange stock outward by the chosen gap; extend rim
stock by the same amount at both ends, preserving nominal axial face
contact with flanges. This is not actual tooth/flange design.

The relocated web-to-span and wrap ideal distance is hypot(0.414087,
3.5) ≈3.524 mm; the centred web has 0.414087 mm. The 0.75 mm side gap
has 0.50 mm remaining after a separate hypothetical 0.25 mm debit.
No bearing, belt width, runout or thermal tolerance is validated.
All annular solid pairs, wrap vs solid pairs, and 4×22 changed
drive/external comparisons per hypothesis are retained, with possible
drive contact and coarse elbow envelope identified explicitly.

Build a graph of positive-area axial or radial surface contact among
the rotor structural stock (hub, web, adapter segments, rim, flanges).
Do not use bearing or belt contact to bridge a disconnected path.
Positive relocation can connect through adapter and positive flange;
negative relocation on 61903 has no contact with its hub (ends at
-15 mm), whereas 61804 has an ideal radial hub overlap. The graph
does not establish joints, stiffness or a torque path in real hardware.
The local filter also rejects solid overlaps/cross-owner contacts.
No claim of external clearance: all outside checks and original
unresolved records stay open. No physical gate, cost or mass ledger
change. Additional rim/flange stock is reported separately.

CI generates versioned report/manifest from tracked and regenerated
parent inputs. Reproduce with python cad/test_elbow_web_relocation.py
and python cad/elbow_web_relocation.py --report results/cad_elbow_web_relocation.json
--manifest results/cad_elbow_web_relocation_manifest.json (one command).

## Review follow-up v2

All four flange-to-span entry interfaces remain OPEN per candidate; their
ideal 0.75 mm gap is 2.25 mm below the separate external 3 mm target.
The side target margin is zero at 0.75 mm for both wrap and entry under
the hypothetical debit. The local pass explicitly excludes external
clearance. Full station/edge/pair sets and connection areas are tested.
See [ELBOW_TORQUE_INTERFACES.md](ELBOW_TORQUE_INTERFACES.md) for conditional
traction demand, not an allowable or fastening approval.
