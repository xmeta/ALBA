# SKF abutment dimensions and inward spacer sensitivity (#1/#17)

**ABUTMENT_SENSITIVITY_ONLY_OPEN.** Retention v1 is independently rebuilt
from its locked parent evidence. This study uses its canonical manifest.
The THK RE 3010 clamp architecture is unchanged and excluded from this
comparison. No nominal configuration or integrated mass ledger changes.

## Evidence, accessed 2026-12-01

Exact non-stainless model designations, not W-series substitutes:

| Bearing | d/D/B mm | Shaft da min/max mm | Housing Da max mm | Fillet ra max mm |
|---|---|---|---|---|
| 61903-2RS1 | 17/30/7 | 19/19.3 | 28 | 0.3 |
| 61804-2RS1 | 20/32/7 | 22/23.6 | 30 | 0.3 |

61903: [IKH](https://www.ikh.fi/en/deep-groove-ball-bearing-17x30x7-skf-skf61903-2rs1)
and [Simply Bearings](https://www.simplybearings.co.uk/products/61903-2rs1-skf)
agree with the [SKF-generated sheet 2023-09-17, pp2-3](https://media.monotaro.id/mid02/docs/62a4acd788a6e8356f093f9332af204e.pdf#page=2), mirrored by MonotaRO. Both bearing sheets list Normal dimensional tolerances and radial run-out; these are historical catalogue properties, not a selected fit or current supplier confirmation.
61804: [SKF-generated product sheet 2022-04-26, p1](https://www.tme.eu/Document/f5760a97fb26067772ef3487085b4fb6/61804-2RS1.pdf#page=1),
mirrored by TME. The sheet's C/C0 values agree with the parent. No actual supplier availability, selected fit or seal geometry inferred.

## Hypothetical stock

Replace outward collars/lips by nominal da=19.15/22.8 mm and
Da=27.9/29.9 mm. Add full inward inner/outer ring spacers spanning the
13/17 mm separation between the bearings. Retain the 1.5 mm outward
axial thickness and density assumptions. The nominal fillet is 0.2 mm;
fillets are not modelled in solids. Test a 0.05 mm hypothetical
diameter/fillet debit, not a validated machining tolerance. A diameter debit of 0.05 mm corresponds to 0.025 mm radially; this is separate from an assembly gap budget. Original
outward rings had zero nominal shaft-min/housing-max margin. Housing
minimum diameter and actual seal clearance remain unknown. Eight
envelope face contacts do not establish axial capture, clamping or fits.

## Critical integration finding

The increased inner collar radius exceeds the existing rotating
adapter inner radius. The positive inner collar and adapter share
the axial end face at z=hub_half, with positive annular face area.
Both SKF variants therefore carry a CROSS_OWNER_CONTACT_REDESIGN flag.
The proposed sizes meet the limited listed diameter/fillet sensitivity
but cannot be accepted as integrated geometry. A revised adapter bore,
axial relief and actual retention/fastening design must be evaluated
without booking mass savings or weakening the existing load path.

No external interference, actual tolerance budget, seal compatibility,
fastener strength, preload or fatigue conclusion. No fabrication release.
The canonical report and input/output digest manifest are CI artifacts,
regenerated from both tracked and regenerated parent inputs and compared.
