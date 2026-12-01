# Issue #1 — lightweight cantilever elbow trade study

**TRADE_SCREEN_ONLY_OPEN.** The 30 mm forearm offset and same ideal cantilever load path as ELBOW_STACK are retained. Compare three sealed SKF bearings with 20/24/30 mm support spacing and shaft bores 12/14/16 mm; reject wall thickness below 1.5 mm. A smaller bore is not a strength or lifetime qualification. The old section is not modified.

## Catalogue evidence

Source for W 61904: [SKF product page](https://www.skf.com/in/products/rolling-bearings/ball-bearings/deep-groove-ball-bearings/productid-W%2061904), retrieved 2026-12-01, no stated revision. Source for sealed candidates: [SKF Japanese bearing catalogue, printed p.354 / PDF p.61](https://cdn.skfmediahub.skf.com/api/public/0901d1968063464b/pdf_preview_medium/0901d1968063464b_pdf_preview_medium.pdf#page=61), retrieved 2026-12-01, edition not established; confirm current exact product and supplier drawing before procurement. C is basic dynamic load rating, C0 basic static load rating. Neither is an allowable operating load.

| Bearing | d/D/B mm | C/C0 kN | Catalogue mass g | Allocation g |
|---|---|---|---:|---:|
| W 61904 (baseline) | 20/37/9 | 5.53/3.65 | 36.4 | 40 |
| 61804-2RS1 | 20/32/7 | 4.03/2.32 | 18 | 20 |
| 61903-2RS1 | 17/30/7 | 4.62/2.55 | 17 | 20 |
| 61803-2RS1 | 17/26/5 | 2.03/1.27 | 8.2 | 9 |

## Screening method and result

Annular proxy volumes include both bearings, uniform hollow steel spindle, 3 mm radial hub wall, unchanged rim/web and inserts, and offset adapter. For each spacing, the hub half-length is spacing/2 + bearing width/2 + 1.5 mm; root is 7 mm behind that face and at least 3 mm behind the wrap envelope. Shaft ends extend 2 mm beyond the outer seat. These are station hypotheses, not retention or assembly design. Spindle bending uses 2 kN radial proof at z=0 plus independently summed peak sampled distal resultant at z=30 mm; the support reaction equation and unnotched section stress follow ELBOW_STACK. EI is a uniform-section steel proxy with E=200 GPa, not assembled stiffness. No life computation based on C/P or assertion of fatigue adequacy is made: load spectrum, oscillation, fit, preload, thrust and lubrication are unknown.

Use three **exploratory filters**, not normative allowables: combined budget 208.55 g with a hypothetical 20 g reserve for omitted hardware, C0 / maximum ideal radial reaction >= 2, and unnotched bending stress <= 150 MPa. No validation basis for 20 g, 2 or 150 MPa is claimed. Report all 21 feasible parameter combinations, not merely favorable results. No combination meets all three filters.

| Lightest subtotal per bearing | Spacing / shaft ID mm | Subtotal g | C0/radial | Stress MPa |
|---|---|---:|---:|---:|
| 61804-2RS1 | 20/16 | 226.0 | 1.98 | 104.6 |
| 61903-2RS1 | 20/14 | 212.6 | 2.17 | 186.2 |
| 61803-2RS1 | 20/14 | 178.7 | 1.08 | 178.1 |

The lightest case satisfying both load-related exploratory filters is 61903-2RS1, 20 mm spacing / 12 mm ID: 224.615 g, ratio 2.1745, stress 133.735 MPa. Relative to the 188.554 g subtotal target (reserve deducted), the required reduction is 36.061 g. It is a comparison datum, not an adopted design. The public `evaluate` computes the baseline from the supplied model internally; only the private report helper reuses it within one call.

The 61803 is not selected just because it fits the assumed mass reserve. The 17 mm spindle loses section stiffness sharply with hollowing. The 20 mm shaft retains a useful comparative stiffness advantage but the annular stack remains overweight. This discrete trade study is not proof that all cantilever architectures are impossible. Next, compare a two-sided fixed fork or a shorter load path, an integrated rim/hub and actual lightweight bridge geometry with bearing fits, clearances, joint stiffness, torsion, and bond load transfer. The complete mass budget must include fasteners, retention, wiring, encoder and guards, plus any revised belt sizing. Do not change the nominal geometry, operating limits, material allowables, BOM or release gates.

## Reproduce

`python cad/test_lightweight_elbow.py`; `python cad/lightweight_elbow.py`; `python cad/verify_evidence.py`. JSON lists catalogue provenance, allocations, all parameter points and individual filter failures. The balance-setting and upstream torque implications are tracked in Issue #2 and the belt specification; no operating torque limit is inferred from this study.
