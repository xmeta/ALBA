# Next-stage clearance studies

Parent: PR #134, the 865-candidate mechanism study (merge
`587c07d276665a6fbe48ad5c64be9bd98475cbbf`). This stage is integrated into
`assembly_packages.py` as `clearance_studies`. It is a research output, not a
release decision. Its own independent review and mandatory CI are required.

Run from the ALBA root with all the upstream report inputs present:

```powershell
python -X utf8 cad/assembly_packages.py --report results/cad_assembly_packages.json --cad-dir results/cad_assembly_packages
python -X utf8 cad/test_assembly_clearance_studies.py
```

For a standalone replay of this stage from a verified parent report:

```powershell
python -X utf8 cad/assembly_clearance_studies.py --evidence-dir results/.integration-repro/results --output-dir results/.integration-repro/clearance-studies-new
$env:ALBA_CLEARANCE_STAGE_DIR='results/.integration-repro/clearance-studies-new'
$env:ALBA_CLEARANCE_EVIDENCE_DIR='results/.integration-repro/results'
python -X utf8 -m unittest discover -s cad -p test_assembly_clearance_studies.py -v
```

The output directory must not exist and must be outside the evidence directory.
`clearance_studies.json` contains parent-bound candidate and scenario records;
`manifest.json` binds every generated CAD file by relative path, size and SHA-256.

## Research choices

* Spur: retain all four x=105 mm parent support layouts (GAP/OD 22/32,
  22/36, 30/32, 30/36), both bearing-spin cases, and compare a rear bypass
  at x=40 mm, y=+/-80 mm with solid and hollow upper beam variants. The
  narrower rear post is retained to avoid the folded fore-link tip. The
  original x=85 mm alternatives remain in the population. The 20x20x2 mm
  hollow beam is only an upper-beam sensitivity, with gross stock joints.
  For GAP22/OD32 only, a further outboard 24x6 mm lower member preserves the
  inward edge while increasing section width; the 6 mm eccentricity is a
  new torsion sensitivity. Actual load distribution, fasteners, fatigue and
  assembly stiffness are unresolved.
* ILM: both R65/R70 parent layouts, rotor fractions 20/25% only. Replacement
  rings retain IDs, with explicit changes to intended interfaces. Both
  geometries are compared on identical adaptive poses and common pairs.
* Cable: three diagnostic-only overlays, not new designs.
  The nominal dimensions come from the supplier's 5 mm/M6 entry. The
  transition and nut reserves are declared assumptions, not verified actual
  envelope bounds. Rope compatibility, insertion and installed ownership
  remain unknown; no dynamics or finite objective interval is imputed.
  Two +/-8 mm guide/anchor relocation overlays preserve the four nominal
  rope tails and actual nominal wrap geometry, and add reaction-plate stock.
  Record the worsened or unchanged endpoint/body diagnostics; do not claim
  a proven installation or a clearance improvement.
* Belt: one detailed clamp stock hypothesis with guide pin, hub and lining
  envelope. Preserve +/-42 mm support; recompute common dynamics and 54
  spring force/rate/travel sensitivity cases. Spring, lining and release
  actuator masses are unclosed; actual friction, temperature, engagement,
  fatigue and containment are unresolved. Kendrion catalogue comparison is
  separately diagnostic, not a brake selection or safety factor.

## Population and safety contract

865 existing candidates + 9 spur + 2 ILM + 1 belt = 877 research designs. The
841 prior finite observations are retained exactly; the 23 new stock-only
scenario comparisons are not finite installed observations. Cable diagnostic
counts do not add candidate IDs. All 877 installed feasibilities and installed
objective intervals remain unknown. No completed manufacturing CAD, BOM,
physical test or cost front is established. All 14 physical gates remain OPEN;
no procurement, external RFQ, manufacture or hardware motion is authorized.

The common-pair counts are sampled model results, not continuous-range or
physical interference certificates. Intended stock overlap is not waived.
Actual fit, strength, thermal limits, friction, stopping capacity and
load-side independent containment require physical evidence.

## Evidence contract

`clearance_studies.evidence_contract.records` binds each candidate/diagnostic
to its exact parent and scenario digests, component ownership and nominal
dimensions, assembly/load paths, CAD paths and hashes, matched pair coverage,
all intended positive witnesses and unresolved interfaces. Unchanged pairs
are not called separated; their reference geometry and pose transformation
remain unchanged. Actual manufactured fit and clearance are null.

Parent public listing arithmetic and candidate-specific ancestor RFQs are
retained with their source digests, separately from new component and service
RFQs for machining, assembly, inspection and logistics. All 1/10/100 installed
lot totals, final quantities and quotes remain null. The 33,247 JPY common
five-item reference is not a finished-machine cost. No external RFQ is sent.

## Canonical evidence snapshot

Generated locally from the existing upstream evidence: 316.6841206 s, exit 0.
Report SHA-256 `078016d51371bf90a76c6ab4c82d0c856173b15501618949c3689d62df90b1cd`,
62,468,549 bytes; all 450 CAD files (257,688,439 bytes) matched their manifest.
All prior 336 manifest entries and `mechanism_studies` data are unchanged.
12 new design and 3 diagnostic records bind 1,520 component inventory entries
and 50 scenario references. Finite ranking: 827 certainly dominated, 50
unresolved, 0 proven nondominated. Installed ranking: all 877 unresolved.
These are local research outputs, not CI timing or physical acceptance.

## Independent review correction (PR #135)

The original submission `2aeb7683438fbc0b024a2378f511f978397a2ee2` received [REQUEST_CHANGES](https://github.com/xmeta/ALBA/pull/135#pullrequestreview-6180359870) from metasquare-jp: 36 support-overlay CAD headers used the parent route ID, and endpoint-level grouping omitted same-endpoint primitive pairs. The fix assigns the actual diagnostic ID before exporting; the evidence contract rejects a mismatched CAD header even when the file hash matches. All 114 new-stage CAD identities now match. For each support offset, all 12,258 changed-stock pair/pose records are retained (8,028 matched, 4,230 added, no removed); no new matched positive, 36 added positive (four anchor bridge/reaction plate pairs at nine poses), 447/444 after UNKNOWN for -8/+8 mm respectively. These contacts remain unresolved, not waived. Rope and tail diagnostics remain separate. This is an audit correction, not clearance or installed capacity proof.

New isolated canonical generation: 294.2494507 s, exit 0; SHA256 `e2c4eba96375dedb89e51722233d4d68fd66c9f655c0894f7e84476e9f542be6`, 69,235,877 bytes. CAD 450 files / 257,690,833 bytes; all path/size/SHA checked; exactly 36 changed files (header fix only), remaining 414 entries unchanged. Prior mechanism_studies, spur, ILM, belt, cable catalogue and installed/finite comparison exactly unchanged. New targeted tests: support 2/2, clearance contract 4/4, Report DAG 7/7, robust Pareto 12/12, 25/25 exit 0. Earlier 104/104 refers only to the original submission, not a full rerun of this revision. Mandatory CI and independent re-review still required.

## Exact candidate and diagnostic identifiers

```text
spur webbed-spur:["cross-roller-a909e03f24a051364eda37f3c99cd08f161c33591eb59aa685b9f8e6df99032e","light","ro100-lite",2,6.0,2.0]|supported-spur-v1:[22.0,32.0]|reaction-mount-stock-v1|independent-hold-stock-v1|outboard-separated-v1|relocated-reaction-v1:105.0|hold-rear-bypass-v1:40:80
spur webbed-spur:["cross-roller-a909e03f24a051364eda37f3c99cd08f161c33591eb59aa685b9f8e6df99032e","light","ro100-lite",2,6.0,2.0]|supported-spur-v1:[22.0,36.0]|reaction-mount-stock-v1|independent-hold-stock-v1|outboard-separated-v1|relocated-reaction-v1:105.0|hold-rear-bypass-v1:40:80
spur webbed-spur:["cross-roller-a909e03f24a051364eda37f3c99cd08f161c33591eb59aa685b9f8e6df99032e","light","ro100-lite",2,6.0,2.0]|supported-spur-v1:[30.0,32.0]|reaction-mount-stock-v1|independent-hold-stock-v1|outboard-separated-v1|relocated-reaction-v1:105.0|hold-rear-bypass-v1:40:80
spur webbed-spur:["cross-roller-a909e03f24a051364eda37f3c99cd08f161c33591eb59aa685b9f8e6df99032e","light","ro100-lite",2,6.0,2.0]|supported-spur-v1:[30.0,36.0]|reaction-mount-stock-v1|independent-hold-stock-v1|outboard-separated-v1|relocated-reaction-v1:105.0|hold-rear-bypass-v1:40:80
spur webbed-spur:["cross-roller-a909e03f24a051364eda37f3c99cd08f161c33591eb59aa685b9f8e6df99032e","light","ro100-lite",2,6.0,2.0]|supported-spur-v1:[22.0,32.0]|reaction-mount-stock-v1|independent-hold-stock-v1|outboard-separated-v1|relocated-reaction-v1:105.0|hold-rear-bypass-v1:40:80:tube20x20x2
spur webbed-spur:["cross-roller-a909e03f24a051364eda37f3c99cd08f161c33591eb59aa685b9f8e6df99032e","light","ro100-lite",2,6.0,2.0]|supported-spur-v1:[22.0,36.0]|reaction-mount-stock-v1|independent-hold-stock-v1|outboard-separated-v1|relocated-reaction-v1:105.0|hold-rear-bypass-v1:40:80:tube20x20x2
spur webbed-spur:["cross-roller-a909e03f24a051364eda37f3c99cd08f161c33591eb59aa685b9f8e6df99032e","light","ro100-lite",2,6.0,2.0]|supported-spur-v1:[30.0,32.0]|reaction-mount-stock-v1|independent-hold-stock-v1|outboard-separated-v1|relocated-reaction-v1:105.0|hold-rear-bypass-v1:40:80:tube20x20x2
spur webbed-spur:["cross-roller-a909e03f24a051364eda37f3c99cd08f161c33591eb59aa685b9f8e6df99032e","light","ro100-lite",2,6.0,2.0]|supported-spur-v1:[30.0,36.0]|reaction-mount-stock-v1|independent-hold-stock-v1|outboard-separated-v1|relocated-reaction-v1:105.0|hold-rear-bypass-v1:40:80:tube20x20x2
spur webbed-spur:["cross-roller-a909e03f24a051364eda37f3c99cd08f161c33591eb59aa685b9f8e6df99032e","light","ro100-lite",2,6.0,2.0]|supported-spur-v1:[22.0,32.0]|reaction-mount-stock-v1|independent-hold-stock-v1|outboard-separated-v1|relocated-reaction-v1:105.0|hold-rear-bypass-v1:40:80:tube20x20x2:lower24x6-outboard
ilm direct:["cross-roller-a909e03f24a051364eda37f3c99cd08f161c33591eb59aa685b9f8e6df99032e","light",0.15,0.5,35.0]|ilm115x50-v1:[]|mount-stock-retention-v1|bridge-stock-v1:65.0|interface-hold-v1|axial-clearance-v1
ilm direct:["cross-roller-a909e03f24a051364eda37f3c99cd08f161c33591eb59aa685b9f8e6df99032e","light",0.15,0.5,35.0]|ilm115x50-v1:[]|mount-stock-retention-v1|bridge-stock-v1:70.0|interface-hold-v1|axial-clearance-v1
belt belt:["cross-roller-a909e03f24a051364eda37f3c99cd08f161c33591eb59aa685b9f8e6df99032e","light","EX_reference"]|independent-hold-stock-v1|outboard-post-v1:42.0|spring-clamp-stock-v1|hold-detail-v1
cable_catalogue_diagnostic cable:["cross-roller-a909e03f24a051364eda37f3c99cd08f161c33591eb59aa685b9f8e6df99032e","light",2.0,2.0]|rope-study-v1:SE000035:R75.0|axial-offset-mm:-30.0|tangent-socket-v1:6:1:0.25|terminal-mechanism-v1|catalogue-envelope-v1
cable_support_diagnostic cable:["cross-roller-a909e03f24a051364eda37f3c99cd08f161c33591eb59aa685b9f8e6df99032e","light",2.0,2.0]|rope-study-v1:SE000035:R75.0|axial-offset-mm:-30.0|tangent-socket-v1:6:1:0.25|terminal-mechanism-v1|support-offset:-8
cable_support_diagnostic cable:["cross-roller-a909e03f24a051364eda37f3c99cd08f161c33591eb59aa685b9f8e6df99032e","light",2.0,2.0]|rope-study-v1:SE000035:R75.0|axial-offset-mm:-30.0|tangent-socket-v1:6:1:0.25|terminal-mechanism-v1|support-offset:8
```

The three cable overlay IDs above are diagnostic only; never count them as independent designs. Spur GAP22/OD32 stock masses: parent 1.9054366584212306 kg, solid rear 2.1147406584212307 kg (+0.209304), tube 2.230343858421231 kg (+0.1156032 from solid), wide lower 2.3127694584212306 kg (+0.0824256 from tube). Total increment 0.4073328 kg; do not double-count. All actual installed quantities, costs, physical safety and qualification remain unknown, 14 gates OPEN.
