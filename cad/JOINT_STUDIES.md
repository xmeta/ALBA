# Joint geometry and retention-seat research

This next stage follows the independently approved PR #135 revision
`7a177bf86acd2de7523b9bc233e07fec85abaa35`. It preserves all 877 research
design IDs and 841 finite observations from `clearance_studies`. Four new
independent stock hypotheses (one spur, two ILM, one belt) and three cable
diagnostics are represented by `joint_studies`; the latter are not design
IDs. No stock-only mechanical result becomes an installed objective interval.

## Reproduction

With the upstream input reports present, from the repository root:

```powershell
python -X utf8 cad/assembly_packages.py --report results/cad_assembly_packages.json --cad-dir results/cad_assembly_packages
python -X utf8 cad/test_assembly_joint_studies.py
python -X utf8 cad/test_assembly_cable_joint_refinement.py
python -X utf8 cad/test_assembly_clearance_studies.py
python -X utf8 optimization/test_robust_pareto.py
python -X utf8 performance/test_report_dag.py
```

The canonical generator stages publication and produces all predecessor and
new CAD. `joint_studies` is an additional report stage; predecessor rows and
their manifest entries must remain identical. The complete assembly package
regression in mandatory Packaging CI also regenerates and compares the report.
The report DAG is still conservative, with assembly always-run. No cache/skip
or Rust migration is introduced. Do not treat generation duration as full CI.

## Spur rear reaction frame

Select the GAP22/OD32 `lower24x6-outboard` parent from #135. Retain the 31
prior matched poses as well as adaptive poses for the new geometry. Both spin
fractions remain explicit scenarios. Trim the riser, lower crosspiece, rear
post and stator wing on both sides to meet at nominal butt faces rather than
interpenetrate adjacent boxes. This changes the load path through the hollow
tube inner web and lower flange, not a qualified weld or bolt connection.
Explicit analytical common-owner box intersection and face-area values are
provided for eight target joints. Actual joint stresses, welds, fasteners,
fit, tolerances and force distribution remain unknown. Keep the old beam
section sensitivity explicitly identified as inherited; new uniform average
face traction is only a one-path sensitivity, not joint stress analysis.

## ILM115x50 support

Keep R65/R70 support pitch and 20/25% rotor fractions; do not reinstate 15%.
Enlarge standoff and flange seat stock from OD7 to OD9 mm while retaining
the 4.4 mm bore, and extend the reaction flange/ring outer radius by 2 mm
to preserve a nominal outer edge margin. R65 nominal housing radial gap is
1 mm and R70 is 6 mm (not a guaranteed actual clearance). Recompute the
common 24-cycle/192-stop stock-only dynamics, electrical and contact
sensitivity. Compare ideal pinned Euler and simple one-path cantilever
assumptions for E=60/70 GPa; neither is a real assembled support rating.

## Belt brake seating

Relieve the rotor bore to the nominal hub outer radius of 21 mm (OD42 mm), and relieve the fixed
and pressure face by 0.5 mm to reserve the lining space. Do not overlap the
gross hub/rotor or aluminum/lining material. Add explicit spring seats,
guide bushings/flanges and extended pin stock, preserving ±42 mm support
and actuator envelope height. The 10 mm compressed spring space and 0.1 mm
radial guide and bushing gaps are nominal hypotheses. The 54 combinations
of load, friction, rate and travel retain preload, release force, implied
free length, available compressed space and pin traction sensitivity. Actual
spring solid height, force, sliding fit, release actuator mass and force,
engagement time, thermal/life, and dynamic clearance are unknown. The model
does not simulate a qualified brake's release stroke or fault response.

## Cable terminal joint

The old support overlays have 36 positive-volume bridge/plate pairs each
(four endpoint pairs at nine poses). Both one-piece bracket partitions retain
the exact prior modeled union: the 11 mm plate width becomes 4.5 mm, removing
91 mm³ of duplicated stock per endpoint, leaving 343 mm³ union per bracket.
The shared face remains boundary UNKNOWN, not physically separated. This is
a stock representation correction, not improvement of the exterior clearance.

In addition, the +8 mm support has a separate 4.6×4.6 mm square aperture seat
hypothesis around the nominal 4 mm screw: four mutually interior-disjoint
boxes attached nominally to the retained foot. The old plate ID is removed
and new seat IDs are added; absent pairs are not called separated. The seat
is explicitly unqualified, not selected. It has a nominal stock volume,
centroid and density-normalized planar inertia, but actual material, mass,
thread/washer bearing, nut travel and drum fastening are not known. All three
diagnostics preserve nominal wrap, four tails, signed load/pretension/length
references, 72 free-route pairs and zero sampled centerline intrusion. New
primitive comparisons include the explicit tails, and do not waive contacts.

## Evidence and safety

Every new row binds an exact parent digest, scenario references, component
inventory, CAD/mesh, changed-pair comparisons, 1/10/100 lot obligations and
parent procurement evidence. Cable primitive partitions are grouped into
four hypothesized one-piece blanks, not counted as separate machined parts.
Actual material, mass, fit, cost, quotations, fatigue and holding capacity
remain missing. Common five-item 33,247 JPY reference is not finished cost.
Actual installed feasibility is UNKNOWN for all designs; all 14 physical
gates OPEN. No procurement, external RFQ, manufacturing, hardware motion
or release authority. No universal 550 g cutoff. Sampled primitive outcomes
do not certify continuous range or physical clearance. A later evidence
change must re-rank the complete comparable population, not just these rows.

## Canonical generation evidence

Local isolated generation exited 0 in 371.4410009 s. Report SHA-256
`f03a04890687d8b5b86818f19d8ad2b6b2be118ca6d1ae5042370bb7998c2021`
(93,524,072 bytes); 528 CAD files / 325,689,407 bytes, all path/size/SHA
matched. All prior 450 manifest entries and every previous report section
are byte-equivalent at the manifest level and data-equal at the report level.
New stage: 78 CAD files, seven evidence records, 530 component records,
34 scenario refs. Finite comparison 881 IDs / 841 observations, 827
certainly dominated, 54 unresolved, 0 proven nondominated; all 881 installed
unresolved. Seven stock-only scenarios do not add finite observations.

Spur: 31 poses, all changed-pair positive-volume 372→0, UNKNOWN496 after;
stock mass 2.3127694584→2.2966990584 kg, peak net power 56.637474→56.514774 W.
The eight nominal butt faces are 96/72/144/72 mm² per side. Actual joint
strength and bolt/weld mass remain unknown.
ILM R65/R70: 25 poses each, zero changed-pair positives before/after,
UNKNOWN353 each; stock masses 3.468291→3.504012 and 3.530636→3.568053 kg.
E70GPa one-path deflection 3.634637→1.190469 and 3.382232→1.107797 mm.
Belt: 25 poses, changed-pair positive 75→0, UNKNOWN987; stock mass
1.022676→1.002381 kg, peak net power 48.381599→48.172125 W.
Cable partition per offset: 8604 matched changed-stock pose-pairs,
8232 separated/336 unknown/36 positive → 8238 separated/366 unknown/0 positive.
Square aperture: removed4374 (36 positive), added18360 (0 positive, 714
unknown), no matched changed pair; 1370.72 mm³ new four-blank volume versus
1372 prior union. The same 72 free-route pairs retain 36 separated/36 UNKNOWN,
zero centerline intrusion. Do not treat removed pairs as clearance.

## Final regression and replay evidence

The final isolated snapshot passed 37 targeted tests: joint studies 4,
cable joint refinement 1, clearance studies 4, mechanism studies 5,
narrow phase 4, report DAG 7 and robust Pareto 12. Observed suite times
were respectively 4.948, 38.315, 4.765, 1.583, 1.938, 3.569 and 0.002 s.
`python -X utf8 cad/test_assembly_packages.py` completed 4/4 (503.284 s,
exit 0), including full regeneration and exact report equality. Total
41/41 on this snapshot; earlier PR #135 test counts are separate.
Independent local pre-review found no blocking source issue; it is not
formal approval of the subsequent GitHub HEAD.
PR #135 merged at `7de489363ca8a9cf1cf0defa342b5c2c86656ddb` after
Numerical 47226572692 and Packaging 47226572538 both succeeded and
metasquare-jp approved exact HEAD 7a177bf86acd2de7523b9bc233e07fec85abaa35.

## Exact new identifiers

```text
spur webbed-spur:["cross-roller-a909e03f24a051364eda37f3c99cd08f161c33591eb59aa685b9f8e6df99032e","light","ro100-lite",2,6.0,2.0]|supported-spur-v1:[22.0,32.0]|reaction-mount-stock-v1|independent-hold-stock-v1|outboard-separated-v1|relocated-reaction-v1:105.0|hold-rear-bypass-v1:40:80:tube20x20x2:lower24x6-outboard|butt-joint-stock-v1
ilm direct:["cross-roller-a909e03f24a051364eda37f3c99cd08f161c33591eb59aa685b9f8e6df99032e","light",0.15,0.5,35.0]|ilm115x50-v1:[]|mount-stock-retention-v1|bridge-stock-v1:65.0|interface-hold-v1|axial-clearance-v1|standoff-od9-v1
ilm direct:["cross-roller-a909e03f24a051364eda37f3c99cd08f161c33591eb59aa685b9f8e6df99032e","light",0.15,0.5,35.0]|ilm115x50-v1:[]|mount-stock-retention-v1|bridge-stock-v1:70.0|interface-hold-v1|axial-clearance-v1|standoff-od9-v1
belt belt:["cross-roller-a909e03f24a051364eda37f3c99cd08f161c33591eb59aa685b9f8e6df99032e","light","EX_reference"]|independent-hold-stock-v1|outboard-post-v1:42.0|spring-clamp-stock-v1|hold-detail-v1|release-seat-v1
cable_joint_diagnostic cable:["cross-roller-a909e03f24a051364eda37f3c99cd08f161c33591eb59aa685b9f8e6df99032e","light",2.0,2.0]|rope-study-v1:SE000035:R75.0|axial-offset-mm:-30.0|tangent-socket-v1:6:1:0.25|terminal-mechanism-v1|support-offset:-8|joint-union-partition-v1
cable_joint_diagnostic cable:["cross-roller-a909e03f24a051364eda37f3c99cd08f161c33591eb59aa685b9f8e6df99032e","light",2.0,2.0]|rope-study-v1:SE000035:R75.0|axial-offset-mm:-30.0|tangent-socket-v1:6:1:0.25|terminal-mechanism-v1|support-offset:8|joint-union-partition-v1
cable_joint_diagnostic cable:["cross-roller-a909e03f24a051364eda37f3c99cd08f161c33591eb59aa685b9f8e6df99032e","light",2.0,2.0]|rope-study-v1:SE000035:R75.0|axial-offset-mm:-30.0|tangent-socket-v1:6:1:0.25|terminal-mechanism-v1|support-offset:8|joint-square-seat-v1
```
