# P0 load-side retention catalogue and packaging gap screen

Date: 2026-12-04 JST. Issues #125, #126, #128 and original #4.
Base main: d72cb8aa0e3c24605f408a2338814ab75e45d7d8.
This is a research diagnostic, not a qualified brake selection or a test
procedure. No procurement, external RFQ, manufacture, motion or release.

## Evidence

The inherited #136 joint study has four independent designs, seven stock-only
scenarios and three cable diagnostics. The canonical isolated local report
SHA-256 is `f03a04890687d8b5b86818f19d8ad2b6b2be118ca6d1ae5042370bb7998c2021`.
The accepted main CI separately generated its own report; the two are not
claimed byte-identical. No CAD or source design changes in this slice.

Three new manufacturer product-finder observations are captured in
`bom/load_side_retention_leads.json` (date above, no quote requested).
Values are the listed M4 static torque, not a qualified installed rating.

| Product | M4 static Nm | OD x length mm | Listed mass kg | Coil W | Per-emergency-stop catalogue switching work J | Listed stop count |
|---|---:|---|---:|---:|---:|---:|
| [86 61110P00-0004](https://www.kendrion.com/en/productfinder/group/product/brakes/86-61110p00-0004) | 32 | 102 x 52 | unknown | 22.5 | 1400 | 500 |
| [86 62111H00-0045](https://www.kendrion.com/en/productfinder/group/product/brakes/86-62111h00-0045) | 40 | 132 x 45 | 1.4 | 20.2 | 850 | 500 |
| [BFK557-12 H](https://www.kendrion.com/en/productfinder/group/product/brakes/bfk557-12-h) | 32 | 147 x 50.3 | 3.77 | 40 | 24000 | 100 |

The product-finder observations also record bore/hub information, pitch circle,
voltage options, temperature and emergency speed. They do not supply a
candidate-specific fitted assembly, qualified torque under all conditions,
actual engagement time, repeated-duty thermal margin, price, or availability.
The switching work and stop counts are not compared with the arm's modeled
whole-body energy as interchangeable capacities. Actual dissipation, speed,
thermal state and fault path require separate evidence.

## Computed gaps

Conditional 1:1 load-side static arithmetic for both joints, two payloads and
all seven inherited stock scenarios: 84 product-axis rows. All three leads
are numerically above the seven 5 kg shoulder references. In the ILM R70
case the largest shoulder reference is 30.354286 Nm; 32 Nm exceeds it by
1.645714 Nm (ratio 1.054217), 40 Nm by 9.645714 Nm. Neither ratio is a safety
factor. No motor, balancer or upstream transmission credit is added.

The selected coaxial stock core rings have the following nominal bounding
cylinders. This is not available installation space or a collision test.

| Design | Shoulder OD x axial span mm | Elbow OD x axial span mm |
|---|---|---|
| Spur | 80 x 11.5 | 52 x 13 |
| ILM R65 | missing explicit core | 146 x 12 |
| ILM R70 | missing explicit core | 156 x 12 |
| Belt | 80 x 11.5 | 100 x 15 |

All 18 known product/core comparisons exceed the selected axial span; 13
exceed the selected outer diameter. The two ILM shoulder comparisons have
no explicit reference core (six product-axis comparisons withheld). This
does not imply that a different mounting cannot work; dimensions alone
cannot certify a fit. Adapters, supports, actuator, mounting and continuous
clearance are not part of the selected core bound. Do not substitute an
ancestor shoulder proxy for the missing ILM core.

Actual installed mass delta, strength, holding/stop rating, attachment,
complete cost and life stay unknown. For the two known masses, the listed
component alone is heavier than many prior research stock estimates;
do not add the catalogue mass to the model without replacing the correct
stock and recomputing mass/COM/inertia. No finite objective or new design ID
is admitted. Cable diagnostics have no new qualified load observation; they
retain their exact IDs and missing termination/EA/fatigue/independent-path
obligations, not a surrogate brake result.

## Fault obligations and next evidence

All seven records retain five source fault paths (35 obligations). In
particular, a motor-side brake is not evidence for a disconnected load-side
joint. An actual candidate-specific independent load-side reaction path,
mounting drawings, rated capacity and common-cause/containment review are
required; a static rating does not close dynamic stopping or structural
failure. Seek manufacturer drawings and configuration-specific constraints,
prepare unsent information requests, update candidate-specific BOM and
qualified fixture requirements before any separate owner authorization.
No force/energy threshold or approved procedure is created here.

## Reproduction and scope

From a clean repository with the generated assembly report:

```text
python cad/assembly_load_side_catalogue.py results/cad_assembly_packages.json results/load_side_catalogue_screen.json
python cad/test_assembly_retention.py
```

The CLI records the input file's actual digest and binds the frozen seven IDs,
catalogue digest, row/parent identities and scenario ownership. It rejects
altered catalogue revisions, nonfinite data, scope changes and mismatched
geometry; it never overwrites a different existing output. It is a diagnostic
consumer, not independent authentication of the source report or a safety
validator. The existing mandatory retention test command includes the new
regressions; no workflow step is removed or added and no cache/skip enabled.
Local final report 136,203 bytes SHA-256
`467cef90004705250907e4e90153e3d815a27d54e3babce631d1c6116682b601`.
Eight retention tests (three inherited, five new) passed in 5.338 s on
the final isolated local source. This is not hosted CI evidence.

Existing 881 designs, 841 finite observations, 827 certainly dominated,
54 unresolved, all 881 installed feasibility UNKNOWN, zero guaranteed
installed nondominated, all 14 physical gates OPEN. Existing 528 CAD and
41/41 research regression evidence unchanged. Complete BOM and finished
cost remain unknown; JPY 33,247 remains a partial common-items reference.
550 g is not a universal rejection limit. #122-#128 remain open.
