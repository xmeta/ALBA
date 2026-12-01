# External envelope audit of the adapter reliefs (#1/#17)

The two through-bore and two local-counterbore variants are retained.
Each annular station is enclosed by a solid outer disk; compare with
every existing 18 old capsule/disk parts and four attachment boxes
(286 or 308 pairs per variant). No pair is silently excluded, including
the coarse remote elbow flange and possible intended attachment faces.

For fixed primary/motor proxies, use invariant axial separation only.
For shoulder-carried or forearm-carried proxies the distance to the
circular elbow-centred disk is invariant under the respective
rotations. Record the signed proxy gap for these pairs; a result below
3 mm means the clearance is not established, not a measured collision.
The full flange proxy includes the interior where the bearing and
spindle belong; it is explicitly tagged COARSE_ELBOW_DRIVE_ENVELOPE
and cannot verify actual internal interfaces. No contact acceptance.

The 3 mm external proxy threshold is separate from the 0.50 mm local
coaxial residual sensitivity. No new tolerance debit is asserted.
The actual annular hole geometry, tooth profiles, fasteners, physical
joints, cable routing and deformation need a detailed assembly model.
All physical gates remain OPEN. No mass ledger, cost or operating
limit changes. A report and manifest are independently regenerated
from tracked and regenerated inputs in CI.

Reproduce with python cad/test_elbow_external.py and
python cad/elbow_external.py --report results/cad_elbow_external.json
--manifest results/cad_elbow_external_manifest.json (one command).

## Review follow-up v2

Unknown motion groups fail closed. `lower_semantics` distinguishes the
nonnegative axial distance bound from the signed enclosing proxy gap.
The exact 19/20 unresolved pair sets and invariant equalities are regression
checked. A subsequent refinement retains all original unresolved pairs as
an audit trail; see [ELBOW_DRIVE_INTERFACES.md](ELBOW_DRIVE_INTERFACES.md).
