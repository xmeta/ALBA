# Conditional rotor-interface traction demand (#1/#2/#17)

For every web relocation parent, use only the ideal rotor contact graph
(hub, web, rim, flanges, adapter sections). Source is rim; sink is terminal
adapter, not the fixed shaft or hub. The actual fore bridge joint is not
designed. No belt, bearing or fixed structure may carry torque in this graph.

For an axial annular face, A=π(ro²−ri²) and K=2π(ro³−ri³)/3.
For a cylindrical contact, A=2πrL and K=2πr²L. K is the radial first
moment of contact area, in mm³. Uniform tangential traction carrying
all an illustrative torque T would require T/K (N mm/mm³ = MPa).
This is not the actual load sharing.

For any edge cut induced by a vertex partition between rim and terminal adapter, equilibrium under
pure axial torque requires T ≤ τ ΣK if all contact tractions have
magnitude ≤ τ. Enumerate every cut; the minimum ΣK gives the strongest
necessary lower bound on peak traction. It is not sufficient for
equilibrium, compatibility, adhesion, friction, fatigue or strength.
Disconnected graphs have zero cut moment and no finite bound reported.
Four arbitrary scenarios 10/30/40/60 Nm are sensitivity points, not
a verified load envelope or service/proof limits.

At g=.75, the relocated web/flange cylindrical interface has
K=2π×31²×1.25 ≈7548 mm³ and alone requires ~5.30 MPa for 40 Nm;
other cuts may be more restrictive. Real attachments and bending
loads remain unmodeled. No candidate released, no material allowable
or safety factor asserted, no changes to existing mass/limits/gates.
Both the report and its manifest are generated twice from locked
input paths in CI. Independent contact integral and cut graph oracles
include a parallel path and a disconnected negative example.

## Review follow-up v2

Reject duplicate undirected edges, malformed endpoint lists and invalid nodes.
Independent closed-form minimum cut and limiting edge sets are checked for
all 24 cases. See [ELBOW_DISTAL_LOADS.md](ELBOW_DISTAL_LOADS.md) for the
updated ideal rigid-body load sensitivity, not a complete transmitted envelope.
