# Elbow axial stack and retention concept (Issue #1/#17)

**AXIAL_STACK_CONCEPT_ONLY_OPEN.** This study preserves PR #20/#21
candidate IDs, source mass properties and nominal limits. It decomposes
the previous annular mass allocations into explicit coaxial occupied
intervals. Every unordered pair is evaluated for positive-volume overlap,
axial face contact, radial surface contact, edge contact or separation.
This is an exact ideal coaxial annulus calculation, not a full CAD
interference proof; the bearing envelope is not actual rolling-element
or ring geometry.

## Paired SKF bearing variants

The 61903 (20 mm centres, 17 mm bore) and 61804 (24 mm centres, 20 mm
bore) share the same architecture. Reconstruct the shaft, hub, adapter,
rim, web and two bearing envelopes from the parent geometry. Explore
four separate retaining stock rings: inner steel collars and outer
aluminium lips, each 1 mm radial width and 1.5 mm axial thickness,
against the outward axial face of each bearing. Their attachment to
shaft/hub is **not designed**; these widths do not establish seal
clearance or manufacturer-approved shoulder dimensions. Four inward
stops (inner and outer at each bearing) are still missing. Do not
interpret outward face contact as axial capture of the actual rings.
The added stock is a sensitivity only, not booked in the integrated
mass ledger. No new candidate ID or Pareto rank is asserted.

## THK RE 3010

Reconstruct the existing split-inner-ring clamp concept: fixed stub,
two inner clamp shoulders, rotating seat, two outer shoulders, extension,
rim and web. Four axial envelope face contacts are represented, with no
new retaining stock relative to the parent mass allocation. This does
not establish closure of the actual split ring, bolt pattern,
clamp stiffness, preload, flange rigidity or ring-specific fits.
The previous 3 mm external proxy lower bound remains without tolerance margin.

## Connections and remaining proof obligations

Trace the load path from upper tubes via inserts/posts/bridge to the
stationary shaft or stub, through the bearing interfaces to the rotating
hub/seat, adapter/extension, fore bridge and fore tubes. End-face
contact, radial surface contact and positive face area do not prove
joint attachment or load capacity. The next step is to define actual
shoulder diameters, retaining attachment and fastener geometry,
insert extensions and forearm tube attachments, check all external
annular-stack interfaces, then model local strength/stiffness and
tolerance budgets. No physical gate closed. No fabrication or procurement.

Run `python cad/test_elbow_retention.py` and
`python cad/elbow_retention.py --report results/cad_elbow_retention.json --manifest results/cad_elbow_retention_manifest.json`.
The nominal comparison contract validates all four sources. The full integrated
parent is independently rebuilt and checked against the tracked reviewed
parent and incoming evidence (strict schema/IDs, existing numerical tolerance).
Only reviewed canonical data drive retention geometry. Output records study and
contract versions, parent design keys/IDs and source digests. The manifest binds
the canonical integrated parent, pinned sources and canonical report digest;
it is not a signature or hardware certificate. CI compares the report and
manifest regenerated from tracked vs freshly regenerated parent inputs and
publishes both. No new tracked numerical snapshot is required. Negative tests
reject forged ID, changed same-bearing design key, parent digest, population,
duplicate JSON property and changed source data.
