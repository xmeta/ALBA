# Domestic belt alternative intake — geometric hypotheses only (#2/#17)

Accessed 2026-12-02. No supplier confirmation, quote, purchase, actual
capacity, compatibility or design release. Keep the nominal Gates design
unchanged. Do not substitute belts on the existing Gates pulley merely
because the pitch is equal.

Manufacturer web size tables:
- [Mitsuboshi Super Torque G S5M](https://product.mitsuboshi.com/industry/timing-belt/in_ti_08/size_s5m/):
  25 mm width listed; 500 and 700 mm standard lengths listed, 535 absent;
  nearby lengths 530 and 545 mm.
- [Mitsuboshi Mega Torque G MTS5M](https://product.mitsuboshi.com/industry/timing-belt/in_ti_06/size_mts5m/):
  same observed length choices and 25 mm width.
- [Mitsuboshi Mega Torque EX MTS5M](https://product.mitsuboshi.com/industry/timing-belt/in_ti_07/size_mts5m/):
  25 mm width; 500 and 700 listed, 535 absent; nearby 525 and 550 mm.
- [MTS5M G pulley table](https://product.mitsuboshi.com/industry/timing-belt/in_ti_06/p_size_mts5m/):
  all sizes made to order; reference 25 mm belt pulley dimensions
  LA=32 mm, LB=44 mm, tooth face=27 mm; 44T reference PD=70.03 mm,
  OD=69.07 mm, flange OD=74 mm. These are not ALBA integrated hub drawings.
- [Gates Unitta PowerGrip GT](https://www.unitta.co.jp/products/industry/power/gt):
  the standard 5GT product is discontinued; this is a different series
  from Poly Chain GT Carbon 5MGT and does not establish its supply status.

J1 retain 30:90 teeth and 5 mm pitch as a preliminary geometry comparison.
For pitch radii r,R and center C>d=R-r, exact open-belt pitch length is
2 sqrt(C²-d²)+pi(R+r)+2d asin(d/C). Solve by bisection.
The gap is C-(R+r), a pitch-circle necessary condition only.
Computed values in mm (not tooth/flange/assembly clearance):

| Length | Center | Change from 535 | Pitch circle gap |
|---:|---:|---:|---:|
| 530 | 103.8129 | -2.8056 | 8.3199 |
| 535 | 106.6184 | 0.0000 | 11.1255 |
| 545 | 112.1761 | 5.5577 | 16.6832 |
| 525 | 100.9868 | -5.6317 | 5.4938 |
| 550 | 114.9316 | 8.3131 | 19.4386 |

J2 primary 500 and remote 700 preserve nominal pitch length, tooth count
ratios and ideal centers (113.03 and 240 mm respectively) only if the
same counts are available in the selected family. For J1, 530 mm is the
nearest listed G/S5M length; 525 mm is the nearest EX length. Neither is
a drop-in replacement. Revisit shoulder mounting, mesh, complete
clearance, pulley profile, shaft/hub attachment, mass/inertia, stiffness,
and supplier capacity with the exact revised geometry. All proposed
pulley sizes and real pricing, lead time, fatigue, minimum working
tension and stop/shock suitability require supplier confirmation.
Manufacturer selection must use actual synchronized load and stop
evidence; no reuse of Gates ratings or scope manifests. These alternatives
are catalogue geometry leads, not qualified candidates. Do not infer
availability from a listed size or comparative capacity from product
names. Request a separate preliminary consultation for S5M/MTS5M.

## Machine-readable geometry screen

See config/domestic_belt_candidates.json and cad/domestic_belt_screen.py.
The observed size-table subsets are not complete catalogue inventories.
For G pulley reference rows, 30 and 44 teeth are listed; 75 and 90 teeth
are not listed among the 14–60 tooth reference rows, so ask specifically
about custom supply. All G pulleys are made to order. Other family
pulley listings are not checked. The 525 mm candidate has only 0.494 mm
pitch-circle margin over the primary 5 mm target; 530 mm has 3.320 mm,
while 545 mm has 11.683 mm at the cost of larger center distance.
Small-pulley wrap also varies. These are not actual clearances or mesh
capacity. Keep all listed alternatives for comparative inquiry, rather
than rank by unverified price or mass. No nominal replacement.

## Strict catalogue contract and mounting handoff (screen v2)

Reject duplicate JSON keys, nonfinite or wrongly typed dimensions,
unknown fields, unlisted or duplicate candidate lengths, contradictory
pulley tooth observations and non-null unverified physical values.
Unobserved tooth counts are NOT_CHECKED, not confirmed absent. Compare
derived remote center against both nominal remote_center and arm.L1,
and primary tooth ratios against N1/N2; reject mismatches. Preserve the
signed ideal center change and its magnitude, with actual mount range,
tensioning travel and clearance unknown. A zero ideal change does not
establish physical interchangeability. See [MITSUBOSHI_PRELIMINARY_INQUIRY_JA.md](MITSUBOSHI_PRELIMINARY_INQUIRY_JA.md)
for a supplier-ready unsent inquiry, including the official industrial
product contact channel and separate commercial quote requirements.

## Screen v3: source identity and procurement line schedule

Bind each family size-table URL and the G pulley reference URL to its
specific evidence role. Check the 44T pitch diameter against 44p/pi
within the 0.005 mm half-unit of the displayed two-decimal precision;
this is not a manufacturing tolerance. Validate nominal thresholds
before converting units. The report retains page/table locators and
hashes the normalized extracted observations; original HTML bytes were
not archived, so original_bytes_sha256 stays null. These hashes detect
changes to the recorded observations, not authenticity or current
supplier availability.

Each candidate has its own nine-line quote request: three belts and
six separately identified pulleys, including two 30T and two 44T.
One- and ten-arm lot quantities are separate; stage-specific hub
drawings, SKU, unit prices, initial tooling and engineering, tax,
shipping, minimum order, lead time and total remain unknown. Do not
sum alternative candidates or assume equal-tooth pulleys share a SKU.
See the updated Japanese inquiry. All physical gates OPEN.

## Screen v4 and quote intake

The separate baseline preserves the recorded observations reviewed in PR
#46, including family, role, URL, date, page locator and extracted values.
The full evidence-record hash binds those fields. Exact retrieval time
and original HTML bytes are unavailable and null; this is a recorded
observation comparison, not source authenticity. Changing observations
requires a separate reviewed baseline update. New candidate lengths
cannot be made 'observed' merely by editing both length lists.

Each quote request binds candidate/family/config/nominal digests and the
nine mechanical line definitions. The 1- and 10-arm lots have unique
lot and lot-line identifiers. Use config/domestic_belt_quote_responses.json
for declared supplier replies, and run cad/domestic_belt_quote_intake.py
with --as-of YYYY-MM-DD --report PATH. The baseline is empty. For each
response retain original file with SHA-256, supplier, quote number, dates,
exact request/lot identity, separate lot lines with piece quantity, MOQ,
SKU, pulley drawing revision, price and source locator; enter one-time
costs, tax and shipping separately in JPY exclusive of tax at line level.
A documented zero is allowed; unknown is null. A complete response must
reconcile the supplier total with all line extensions and lot costs.
Expired or partial responses have no current complete quote total.
Per-arm cost divides the whole lot including one-time costs by arm count.
Only transmission procurement is covered, not all machining, assembly,
robot BOM or Pareto cost. Hash and arithmetic checks do not authenticate
supplier or review original contents. No quote, contact, procurement,
engineering approval or physical release is performed by the tool.

## Screen v5 and quote lifecycle v2

The canonical reviewed baseline digest is pinned in the screen together
with PR #46 HEAD and the comparison review on PR #47. This prevents a
config+baseline-only modification. It is not an independently enforced
trust anchor: source/pin changes can still be committed by someone with
write access. For a future source refresh preserve the old baseline and
its digest, exact diff, original or retrievable source evidence (unknown
when not available), new reviewed commit and independent review ID;
update the pin only in a reviewed PR. Require protected-branch review
and independent ownership for these paths before relying on the process;
repository rules have not been changed here. Request schema v2 binds the
baseline digest, lot counts and line quantities, so old request IDs do
not silently carry forward.

Quote schema v2 requires revision and explicit predecessor digest in
submission order, one lineage per supplier (normalized case/whitespace),
request and lot. A new quote number for that lineage must still explicitly
replace its predecessor; parallel offers require separate request scopes
or an explicit later schema. Withdrawals retain target digest, date,
reason and original hash-checked notification. No implicit revival of
superseded quotes. Keep the complete append history in independently
reviewed storage; deletion or supplier alias attacks cannot be detected
by this file-only intake. Preserve declared total even when incomplete,
record missing reasons, lead time (days), shipping scope and locators
for commercial basis, costs and supplier total. Current means only
nonexpired, nonwithdrawn, nonsuperseded and structurally/arithmetic
complete; not supplier authentication or content review. No procurement,
complete robot cost or engineering approval. All physical gates OPEN.

## Quote archive hold point (PR #48 review)

Before the first real quote is accepted, keep the original request and
screen snapshot (including exact nominal/config/baseline bytes, code
revision, request IDs and screen digest) with response and withdrawal
originals in an independently retained archive. A changed request ID
requires a new inquiry; the old history must be validated using its
archived code and input scope and labeled ARCHIVED_SCOPE, never copied
into the new current comparison. The existing current-scope intake
rejects old request IDs; do not bypass that check. For a future quote
registry reuse the independent latest-pin/CAS publication protocol in
TRANSMISSION_VALIDATION_PLAN.md with cumulative response and withdrawal
digests and per-lineage heads; keep supplier identity/aliases under
human review. Do not rely on a submitted file alone to prove the latest
revision or non-withdrawal. This archive procedure is a requirement,
not an implemented quote checkpoint or trusted store. Real quote
registration remains blocked until the procedure is operational. No
real quote exists now; prioritize supplier responses and mechanical
work rather than adding another synthetic quote service.

## Alternative packaging sensitivity

Run cad/domestic_packaging.py --report PATH --scad-dir DIRECTORY. It
reuses the reviewed 85-pair motion-group lower-bound proof on the
reduced-chord/offset layout, with J1 motor/input and span endpoints
reconstructed from each catalogue center at the original azimuth.
Three centered remote-end proxy widths (33, 44, 50 mm) explore axial
packaging sensitivity. The 44 mm hypothesis is motivated by the G
reference LB dimension, not asserted to be a centered assembled stack.
The ideal common mounting center span includes the original and all
candidate centers; actual adjustment/tensioning/assembly travel remains
unknown. Report 10 candidates x 3 proxy widths plus nominal comparisons;
export four illustrative OpenSCAD proxy poses for G 530/545 mm at 33/44
mm widths. All omitted parts, actual teeth/flanges, tolerances, dynamic
belt motion, mass, cost and capacity remain OPEN. No scope lock bypass,
nominal replacement or motion authorization.

The older envelope uses an approximate open-belt length equation for
primary centers. Preserve that legacy nominal reference separately;
this study uses exact pitch-circle J1 centers, including an exact
535 mm comparison, and exposes the difference rather than silently
changing the established CAD or claiming exact equality.

## Asymmetric axial-stack and load-lane trade (PR #49 follow-up)

The separate domestic_axial_trade.py study strengthens the four
fore/remote-end bounds: distance to the elbow disk center is invariant
under rotation about that center; distance to the shoulder disk is at
least max(0,L1 minus the farthest fore capsule endpoint radius from the
elbow). Subtract both radii, then combine this planar bound with the
invariant axial gap using the monotone signed clearance function. All
other 81 pair bounds are unchanged. A zero-pose actual proxy gap is an
upper bound on the minimum over angles, not a proof of clearance; a
below-target witness is a failure of the proxy target at that pose.

Test 10 catalogue candidates, three full widths and independent shoulder
and elbow proxy-center shifts of -3/0/+3 mm (270 cases). The shifts are
hypotheses, not catalogue offsets or relocated belt force lanes. Compute
a sufficient positive forearm offset >=30 mm, then round up to a 0.5 mm
exploration grid. A sufficient offset is not a necessary physical
minimum; all 85 represented pairs are rechecked. The existing 1 mm debit
is not a tolerance analysis. Report J2's retained approximate center
separately from exact pitch geometry.

Read the paired-support report and matching manifest produced by the
existing CI step. For its 48 stock/benchmark cases retain the old
mass/force bound, support/root geometry and belt force lane zero. Project
only the effect of fore force lane changes at two independent hypothetical
belt reactions (800 and 2000 N); neither asserts tension feasibility or
actual combined operating loads. Report incremental reactions and root
bending/stress relative to 30 mm. Source digest checks are not a new
physical verification. Actual wider/asymmetric pulley, bearing retention,
web/bridge, shaft and adapter compatibility, altered mass/inertia,
structural stiffness/fatigue, RE-ring alternatives and manufacturing
cost remain OPEN; these sensitivities do not qualify a Pareto candidate.
Do not move the real forearm or substitute the pulley from this screen.

## Stock handoff and parent provenance

Axial support trade now regenerates the bearing parent from the reviewed
chain and checks the provided report/manifest against it, not just each
other. Width summaries retain the minimum margin and zero-pose violation
counts. The separate stock handoff uses the generated axial report and
linked bearing/distal/web/integrated artifacts in the same CI run. It
focuses on G 530/545 and six existing local-pass stock hypotheses (324
combinations). Check necessary containment of existing elbow rim, wrap
and flange stock in the shifted coarse disk. Shoulder stock is unknown.
Preserve fixed belt lane zero; extend only the terminal adapter annulus
to meet the shifted bridge face, with unchanged cross-section and
unchanged bridge stock translated axially. Compute added annular mass,
polar inertia, ideal torsional compliance ratio and annular contact/
overlap flags. Recompute fore planar mass/COM/I and ideal force/torque
bounds and support loads under independent belt reaction hypotheses.
These are partial redesign hypotheses; no actual tooth/profile fit,
shaft/retention, bridge fastening, belt alignment, complete external
clearance, 3D stiffness, cost, fatigue or manufacturing approval. The
stock handoff trusts the same-run independently checked axial artifact;
it is not a standalone untrusted-artifact verifier. No Pareto-qualified
or released candidate. RE ring remains separate and OPEN.

## Low-overhang interface handoff (PR #51 follow-up)

Recompute the full canonical geometry report before consuming axial
cases. Keep 324 rows, but label preliminary exclusion reasons and
separate partial-screen IDs from actual qualified IDs (always empty).
The CI integration regression checks the 324 mass/COM/inertia and 1296
conditional load records against separate scalar formulas.

Focus 12 G 530/545 mm x six parent stock combinations with 44 mm proxy
width, both proxy centers -3 mm and fore z=31 mm. Extend the terminal
adapter to z=31 and translate the 6 mm bridge to [31,37] mm. Record
actual ideal stock dimensions, shifted bridge and named interfaces.
For coaxial annular stock against connected capsule/box footprints use
radial/axial interval distance; for rotating bridge vs other moving
parts use invariant radial interval separation and axial separation as
lower bounds. Fixed primary parts use axial bounds only. Do not treat
failure of a lower bound as a collision witness. Coarse elbow disk is
not double-counted against its own stock. Tube joins and adapter end
face are explicit intended interfaces, not certified attachments.
Other separation findings remain open. Existing stock radial containment
has zero margin; 1 mm debit remains hypothetical. No shoulder stock,
actual tooth engagement or tracking, bearing fit, fastener, material
strength/fatigue, 3D stiffness, actual load path or manufacturing cost
approval. Same-run parent data and regenerated geometry/handoff are
checked, not a general authenticated artifact service. No design release.

## Low-overhang coverage and bridge load path (PR #52 follow-up)

Keep the 85 coarse pairs (4 mm target before hypothetical 1 mm debit),
690 added directional checks and a separate inventory of every elbow
station and belt wrap versus every external proxy and attachment box.
Re-evaluate those pairs at the 31 mm layout; preserve previous web/side
checks as historical context, not current passes. Distinguish 3 mm raw
stock separation from 0.75 mm side-gap hypothesis (0.25 mm debit and
0.50 mm target); engagement, guide, duplicate coarse envelopes and
intended joins remain OPEN. Internal annular contacts and unmodeled
parts are explicitly listed. Not full assembly coverage.

Extend the ideal rim-to-adapter contact graph to the bridge through its
full ideal annular end face (positive area, rectangular footprint
containment). Recompute necessary tangential traction cut demands and
separate hypothetical uniform transverse face traction for benchmark
loads. Neither is an achievable joint capacity or combined stress.
Actual tube attachment is not established: projection overlaps are not
bonded or bolted area; actual wall, insert, engagement, hole pattern,
fastener/preload and fatigue evidence are required. No physical or
procurement gate closes. Integration tests check exact old added-pair
identities, minima and counts, independent extension mass, coverage
population and bridge-face moment formula. No real joint selection.

## Positive-web forearm insert trade (PR #53 follow-up)

Internal contact inventory now distinguishes belt engagement and guide,
bearing envelopes, cross-owner separation and structural joins; all are
OPEN. Independent regression fixes the 4356 external / 4038 separation /
1536 internal pair counts and the three reviewed minimum-cut values.

For eight positive-web low-overhang parents, evaluate 20/30/40 mm plugs
(24 hypotheses). Existing fore tube allocation OD18/ID16, x48..188,
y +/-15, z31 mm is the hypothesis. Make a 6 mm longitudinal pad at each
bridge end, full 18 x 18 mm transverse envelope; book only the material
outside the existing bridge volume. Solid aluminum radius 7.8 mm plugs
and 0.2 mm radial adhesive gap occupy the hypothesized bore. Book both
plug and adhesive mass and update planar COM/I and ideal full distal
benchmark force/torque. The root insert allocation was removed in the
integrated parent, so added stock is not silently included twice.
No actual adhesive grade, tube wall or monolithic machining verified.
Pad-vs-listed external stock is screened with invariant intervals; tube
and plug engagement is intentional, but actual full assembly unknown.
For conditional equal direct force sharing and an axial force couple at
30 mm spacing, transfer the full ideal torque and force to the x48 plane
using T+0.048F. Report required average axial bond shear and plug axial
and transverse section stresses separately; no real capacity or combined
stress, peel, stop/fault or fatigue acceptance. Positive web is a study
priority, not selected hardware. Manufacturer and physical gates OPEN.

## Blind hollow insert comparison (PR #54 follow-up)

Retain the eight positive-web parents and 20/30/40 mm outer engagement.
Compare solid and bore radii 4.5/5.5/6.5 mm (96 cases), with 5 mm
solid root and blind cylindrical bore open at distal end. The 7.8 mm
outer radius and 0.2 mm assumed radial adhesive gap are unchanged.
Calculate exact primitive mass/moment changes, minimum section area,
I/J and serial axial/pure-moment/pure-torsion compliance ratios, not
material or actual joint stiffness. Transition/fillet stress unknown.
Separate illustrative distal point-force bending from average section
traction; neither represents arbitrary distributed bond loads. Enumerate
own tube engagement and opposite tube/bore nominal gaps; actual internal
web/tip/fastener geometry remains unmodeled. Recompute full distal ideal
force/torque, signed sampled full-body wrench shifted to x48 and
conditional equal-force/axial-couple split, not actual cut-local load.
Include 0.1/0.2/0.5 s ideal linear stops from configured absolute-speed
box, independent 800/2000 N reaction support projections and conditional
rim-to-bridge cut demand. Exclude actual drive inertia/loss/fault forces,
stop capability, peel, fatigue, thermal mismatch, actual material and
manufacturing capacity; no physical qualification. Test all 96 identities,
6624 pad records (repeated across bore/length), 192 normal and 576 stop
hypotheses, independent primitive mass/moment and load arithmetic.

## Updated insert remote envelope (PR #55 follow-up)

Reuse the reviewed move-specific remote inertia/drag bound and strict
positive-tension state. For all 96 insert candidates, both benchmark
payloads, 3 inertia fractions, 3 drags, 2 initial speed scopes, 3 stop
times and 6 common-mode tensions, evaluate 62,208 conditional cases.
Support projection at z31 is conditional on both normal and stop boxes
having strictly positive span tensions at the same assumed P; use the
larger independent force bounds for conservative triangle projections.
Track 2P < 2000 N separately from positivity; equality is not positive
reference margin. The older independent 800/2000 N sensitivity in the
insert report remains a separate, not necessarily attainable scenario.
No actual capacity or stop failure inferred from a box screen. The
conditional cut demand is full torque allocation, not downstream local
load. Recheck all move and stop formulas and population; add independent
signed minimum-jerk sample extrema, section and support checks, and
explicit plug primitive references. The fixed order of plug axial
forces is y=-15,+15 mm, positive along local x on distal body.
Real downstream mass distribution, adhesive shear lag/peel, fatigue,
material/temperature, motor/guard, actual cost and supplier remain OPEN.

## Continuous tension interval and normal-cycle electrical model (PR #56 follow-up)

Intersect strict open common-mode intervals across all 864 listed
hypotheses per payload/speed/duration. The lower bound is the maximum
required mean, the upper is half the 2 kN reference. Empty continuous
interval and absence of a fixed grid point are distinct. Report limiting
identities, low-span reserve supremum, and strict reserve sensitivity
(low span 0/10/25/50 N, reference margin 0/50/100/200 N). Midpoint is an
illustration, not recommended installation tension. Report high-span
requirement and reference margin at that point. No actual capacity.

For the 16 L30 bore radius 4.5/5.5 mm leads, reuse existing upper stock,
updated fore stock, minimum-jerk trajectory, inverse dynamics, balance
and electrical loss model. Evaluate 1152 sampled normal cycles with
four motions, both payloads, three balance settings and three relative
drag hypotheses. Rerun losses on return velocities, include both dwells,
report motor torque/speed/current, RMS, copper loss, bus source/regen
power and piecewise-linear energy, and the existing sampled peak guard
at minimum voltage. Rated RMS, phase-current and continuous-power
references are separate numerical indicators. Not actual motor/drive
rating, thermal, voltage-speed, stop/brake or hardware protection
qualification. Upper mass and upstream artifacts are same-run data.
No new manufacturer evidence, joint qualification or cost estimate.

## Focus stop trade (PR #57 follow-up)

Join normal motor cycle records with regenerated remote cases and full-body
insert demand for the same 16 L30 radius4.5/5.5 candidates. Compute
candidate-specific and focus intersections separately from the 96-candidate
intersection. For each payload, speed scope, stop time, drag and setting
retain all 3 remote inertia splits. Illustrate 10 N strict low-span and
50 N strict reference margin, not approved values. Sample 101 nodes
from two initial poses (0,0 and 30,-30 degrees) and four velocity corners;
retain and flag out-of-relative-joint-range examples. These 13,824 finite
traces do not cover arbitrary poses or prove stopping. Report source and
regen peaks/energy and negative shaft mechanical energy separately from
actual brake capacity. No terminal voltage-speed, thermal, material,
adhesive, fatigue, cost or hardware approval. Independent normal-cycle
arithmetic and summary regression added; independent dynamic stop trace
oracle and full configuration clearance remain OPEN. Same-run parents.

## Conservative linear stop speed screen (PR #58 follow-up)

For the 16 focus candidates, equal-magnitude signed initial speed at the
four velocity corners and two poses, compare eight discrete ramp times.
Use all-angle generalized load triangle bounds (H hypot(a,v²)), separate
rotor acceleration, worst directional transmission loss, copper and
inverter loss. Bound source and regeneration separately, with phase and
minimum-bus current references. Exact monotone relative angle endpoints
are used for each ramp. Combine the normal remote torque box with a stop
box including f=1 and drag; illustrative strict 10 N low-span and 50 N
reaction reference reserve. The sufficient inequalities are monotone in
v for fixed pose/direction/duration. Bisect within configured speed cap,
retain passing and failing bracket, no-speed-unproven and cap cases.
Failure does not prove actual inability to stop. Compare discrete
speed/duration nondominance only, not optimal continuous braking or
approved control bounds. Retain normal RMS flags separately, conditional
full-body stop insert and remote cut demands. Check previous 13,824
sampled traces against analytic bounds; add independent stop arithmetic
regression. All physical gates remain OPEN. No arbitrary initial velocity
vector coverage, full collision geometry, jerk/holding transition, actual
voltage-speed/brake/thermal, material/adhesive, fatigue, costs or supplier
approval. Same-run evidence, not an independent trust anchor.

## Uncertain smooth-stop model (PR #59 follow-up)

Retain the reviewed linear boundary and independently check its torque,
current, power, energy, tension, cut/insert arithmetic and reviewed
minima/front count. For the same 16 leads, add an arbitrary two-axis
velocity input and finite ray exploration (16 directions, two poses,
four durations, two payloads, three settings; 12,288 conditions).
Illustrative 20 ms constant-velocity delay, independent +/-0.05 rad/s
and +/-1 deg errors, cubic speed multiplier 1-3u²+2u³, acceleration
continuous at joins, peak acceleration 1.5 V/T and jerk 6 V/T². Exact
tracking assumed, no acceleration or disturbance during delay. Angle
hulls include delay and ramp; relative hull retains common multiplier.
Use axis-specific Cauchy coupling and interval maximum absolute cosine
for gravity, worst relative drag 1 Nm, all downstream inertia splits.
Explicit positive reference reserves: 0.5 Nm torque, 2 A phase, 50 W
source/sink, 0.1 rad/s speed, 2 deg relative range, 10 N span, 50 N
reaction plus numerical 1e-6 in each unit (not a floating-point proof).
Bisect monotone sufficient inequalities, keep failing side. Include
conditional support and joint demands at an illustrative tension midpoint;
no material allowable or actual joint capacity. Finite ray common summary
is not a global command region. Actual uncertainty, latency, jerk and
tracking, brakes/holding, voltage-speed, thermal, full collision geometry,
materials/fatigue, supplier/cost evidence remain OPEN. No release.

## Equal-task procurement handoff (PR #60 follow-up)

Separate normal RMS flags from smooth-stop inequalities. At the same
illustrative ray speeds 3kg/4 rad/s/.2 s and 5kg/3 rad/s/.3 s compare
16 designs, all three settings, two poses and 16 rays (3072 rows),
using one common-mode midpoint per candidate over both tasks. Not a
command setting. Compare mass, nominal root and plug demands, average
bond shear and partial purchase observations only. A partial front is
not an actual qualified or complete-cost front; normal setting mismatch
remains visible. Record exact public CFRP and adhesive listing leads,
existing bearing prices and catalog-reference sources; no checkout,
stock, material allowable, quote, or supplier approval. The CFRP blank
purchase is one full 1 m item, not a prorated cost; coupon stock and all
other components/machining remain unpriced. Draft inquiry only. Retain
all physical gates OPEN; nonzero initial acceleration/actual measured
latency/jerk/holding and real load and material qualification remain open.

## Allocation reconciliation and pocket-volume study (PR #61 follow-up)

Reconstruct all 16 allocation ledgers from retained seed rows, explicit
replacement annuli, terminal extension and pad/insert primitives. Reconcile
upper/fore mass, first moment and polar inertia; rank contributions. This
is not measured mass or a solid union. Separate observed 81.6 g/m tube
mass sensitivity from nominal 1600 kg/m³. Three rounded-rectangle through
pocket hypotheses in bridge stock (two upper x200..224, y±5..17;
fore x24..38, y±10; R2) quantify material only, preserving nominal
post/end zones and pad footprint. No strength, stiffness, load path,
fillet, tooling or cost approval; do not subtract from active model.
Correct exact DP420 Off-White source and JP packaging; source bytes,
exact retrieval timestamps and TDS/SDS revisions still unavailable.
Reject duplicate SKF SKU and invalid price basis/quantity/geometry;
round up whole bearing packages; report normal peak gate and partial
dominators separately. No supplier contact, motion or procurement.

## Lightweight subset concepts (PR #62 follow-up)

Eight partial-front parents, four controlled variants: unchanged, three
previous rounded bridge pockets, shaft bore radius 6 to 7 mm and web
thickness 2.5 to 1.5 mm (positive side low face retained), and combined.
Exact removed primitive mass/first/polar moments; retain external stock
envelopes, recompute shaft I/J and represented rotor positive-area edge
cut, local bridge straight-section area and bending I. No stress
concentration, torsion or structural capacity conclusion. Recompute
72 normal cycles and 192 equal-task smooth-stop cases per variant,
conditional common midpoint, support/insert/cut demands. Nominal model
unchanged. All actual manufacturing, material, fatigue, interface and
hardware gates OPEN. More substantial architecture and cost work needed.

## Independent lightweight design variables (PR #63 follow-up)

Separate pockets, shaft bore enlargement and web thinning into a full
2^3 factorial across eight parents (64 variants). Output active annular
station dimensions, explicit pocket subtraction specifications, revised
mass ledger and active bridge section. Compare unchanged control with
motor cycles and equal-task results, regenerate insert parent, bind
upstream keys and check all cycle/stop identities. Independently verify
reviewed shaft/web/pocket savings, shaft I and cut K, bridge straight
section I and mass moments. No change to the nominal model. Report
arithmetic target-budget sensitivities for remaining annular, unresolved
retained allocations, bridge/post groups: these are not achievable
mass reductions. A group cannot be removed merely to meet the target.
Actual CAD, joint/fit, material, fatigue, FEA, cost and vendor evidence
remain OPEN. No manufacturing or motion authorization.

## Cross-roller architecture handoff (PR #64 follow-up)

Use reviewed RE 2008/2508/3010 moment cases, ring z0/5, common
fore lane z31, two existing domestic J1 candidates. Replace annular
allocations explicitly, retain same upper insert and CFRP allocations,
add side-gap flanges, positive web and 30 mm/r5.5 fore inserts/pads.
Recompute local contact cut, external station checks, mass/COM/I,
72 normal cycles and 192 same-task conditions per candidate. Compare
paired control records without treating incomplete clearance as equivalent.
Record all overlaps/unresolved checks; axial force zero in equivalent
radial reference screen. RE3510/4010 incompatible with old hub/rim
radial geometry, not globally excluded. Prices only illustrative RE3010
suffix and same tube blank, other costs null. Manufacturer DOCTOR TENSION
Type-IV manual p13 lists S5M .034, MTS5M G .035, EX .029 kg per 10 mm
width x 1m length. For 25x700 mm, indicative 59.5/61.25/50.75 g; retain
70 g allocation in all comparable model rows. Exact SKU and measured
mass, capacity, complete geometry, FEA/fit/fatigue and costs OPEN.

## Cross-roller continuous tension sensitivity (PR #65 follow-up)

Keep the twelve stock designs and previous comparison midpoint. For each,
use the maximum same-task remote torque Q and distal force F. With
B=Q/(2r), mean tension P must strictly exceed B+requested low-span
reserve and lie below (proof reference - 50 N)/2. The equivalent radial
screen is affine in P: 2P(1+2|z|/dp)+F(1+2|31-z|/dp)+0.44Fa.
Intersect with optional strict C0/screen > 2, 3, 5; retain empty
intervals, excluded lower endpoint demand infimum and illustrative
midpoint. Four span reserves 10/25/50/100 N and independent axial force
hypotheses 0/50/100 N yield 48 rows per design. Axial sensitivity only;
no actual axial-load estimate, bearing capacity, initial tension or
operation setting. Check reviewed mass, K, peak force reference,
normal and stop identities, overlap/cross-owner sets and affine interval
arithmetic. Full external geometry and independent dynamic oracle OPEN.

Manufacturer manual 25CAr0222 (2025-08), printed p13/p15: standard
initial tension for width 25 mm S5M 164–220 N, MTS5M G/EX 247–330 N.
G-only small pulley speed correction (excluding MTS3M) <=200 rpm 1.5,
<=500 1.3, <=1000 1.15, above 1; do not apply to EX. These are not
running mean values or allowable span loads; actual installation-to-
operation relation must be identified and validated with the supplier.
Original PDF bytes/hash not acquired. No purchase, hardware motion or
nominal change. Physical gates remain OPEN.

## Common operating mean bearing comparison (PR #66 follow-up)

Compare twelve cross-roller hypotheses, eight paired controls and eight
paired pocket/shaft variants. Same tasks, 48 reserve/axial/reference
intervals and five fixed P values (300/350/400/500/600 N), 1344 intervals
and 6720 fixed comparisons. SKF official single-row deep-groove load
formula https://www.skf.com/hr/products/rolling-bearings/ball-bearings/deep-groove-ball-bearings/loads
(accessed 2026-12-02): max(Fr,0.6Fr+0.5Fa), independent full hypothetical
axial load on each bearing, individual C0, not actual load sharing.
Cross-roller formula unchanged. Both branches give strict analytic
upper boundaries for paired supports. Excluded lower endpoint is an
infimum only for nonempty intervals. Preserve failing fixed points and
compare common P, not candidate-specific midpoint alone. No actual
installation tension, fatigue, friction, bearing capacity, combined
stress, complete geometry, price or release. Validate initial tension
metadata and the reviewed 452/576 nonempty count. Actual gates OPEN.

## Equal-P architecture and local shaft elasticity (PR #67 follow-up)

At common hypothetical P=400 N, reserve 100 N, Fa=100 N, reference
ratio >3 compare all 28 designs. Preserve failures. Evaluate local
constant-section steel shaft root segment (E=200 GPa assumption) to
near bearing face, clipped at z<=0. Root fixed; integrate linear
triangle moment M(x)=800|x|+F|31-x| to get segment rotation and end
deflection demands, not entire joint/TCP stiffness. Axial combined
stress, bearing, mount, joint, plate and belt compliance remain open.
Retain conditional cut and insert demands and actual cost null.
MonotaRO exact RE2008UUC0/RE2508UUC0 listing pages checked 2026-12-02:
JPY10998 each tax included, 27/16 day displayed dispatch, no private
home delivery, stock/checkout not verified. Generic ring model does not
approve suffix. Compare bearing packages and one fore tube blank only;
full BOM, machining, shipping and actual qualification remain OPEN.
Recompute common report, verify parent task identities, reviewed counts
and summary point identities. Lower boundary reference is not a
componentwise infimum (ratio is supremum). No nominal change.

## Short-shaft elasticity and annular stock takeoff (PR #68 follow-up)

Retain same 28 candidates and comparison point. For short root segments,
add independent illustrative Poisson ratios .27/.30 and shear factors
.5/.75/1, using V L/(kappa G A) with G=E/(2(1+nu)); combine with
Euler–Bernoulli local bending and project through a virtual rigid
continuation to common z31 plane. Neither local result nor projection
is a physical bound or TCP stiffness. Full Fa=100 N/A axial normal
sensitivity only; actual path, combined stress and torsion unknown.
Take off each dimensioned solid annular station as a separate cylindrical
blank, OD +2 mm and length +2 mm, calculate net and gross volume/mass
and arithmetic removed volume. No selected raw stock, machining time,
price, integrated stock union, tooth/fastener features or complete BOM.
Shoulder carrier/bearings and root block/insert retain 95 g allocation;
separate their budget from the remaining gap, not a removal proposal.
Bind insert digest to motor report; check independent parent section,
cut/insert and exact listing metadata. Original bytes still unavailable.
Actual shoulder geometry, load path, material/FEA/fatigue, fit, cost,
manufacturer capacity and hardware protection remain OPEN.

## Shoulder root attachment and annular preforms (PR #69 follow-up)

Compare dimension-matched hypothetical hollow preforms to separate solid
blanks, lots 1/10, OD+2/ID-2/length+2 mm, 2 mm inter-piece kerf. No
available stock SKU or material price claim. 56 case/lot combinations.
Shoulder upper root attachment: full 58 mm bridge x -15..43, width
44/52, bottom z22/25/28, thickness6; posts x43..51, y +/-17 +/-9,
z -9 to bridge top; OD17.6 plugs L40 into 20/18 tubes at x51,
solid or ID12 with 5mm solid root, 0.2mm radial adhesive. 12 geometry
hypotheses, replace only existing 45g root allocation, retain 50g
carrier/bearing allowance. Recompute mass/COM/I for 28 parents each;
no updated dynamic claim. Coaxial J1/J2 independent drive and coupling,
base bearings, fastening, bond, complete geometry and load path OPEN.
Compare box versus existing proxy capsules with invariant radial/axial
lower bounds, unresolved lower bounds not collisions; tube joins open.
No fabrication or motion. Stock regression checks parent dimensions,
340 stations, totals and explicit direct-match residual classifications;
aggregate partition is still unresolved, no CAD union mass claim.

## Shoulder root subset geometry and load sensitivity (PR #70 follow-up)

Reconcile preform stock against parent stations and check lot arithmetic.
Refine box/capsule bounds using common-rotation planar AABBs and finite
nominal relative joint range; label only matching post/tube joins and
report both nominal 3mm and 1mm-debited separation. Eight focus parents
(paired pocket/shaft r5.5 and RE2008/2508 z0, two J1 alternatives),
W52 z25 bore6 root: control, top trim plate/posts 2mm, side-through
slot x45..49/z10..23 in each post, combined. Preserve outer contact
faces where material remains; exact local mass moments, partial tube
face intersection and post section properties. Recompute 72 cycles
and 192 stop conditions per variant plus conditional gross shoulder
moving-link inertia/gravity force/torque and plug demand. Actual belt,
balancer, brake/support forces, coaxial coupling, bearing/fit, complete
clearance, strength/fatigue, tool radius, costs and actual material OPEN.
No nominal change or hardware operation.

### Corrected shoulder load definitions (PR #71 P1)

In absolute-angle coordinates the first generalized torque is not the
whole-assembly moment about the shoulder. With S=m1*c1+(m2+mt)*L1,
D=m2*c2+mt*L2, A=I1+m1*c1^2+(m2+mt)*L1^2,
B=I2+m2*c2^2+mt*L2^2, H=L1*D and hi=hypot(ai,Vi^2),
Q1=A*a1+H*h2+g*S, Q2=B*a2+H*h1+g*D. A simultaneous virtual rigid
rotation gives tau1+tau2, hence Qwhole=Q1+Q2 is a sufficient triangle
bound for the gross moving-mass moment. At rest horizontal it equals
g*(S+D). Separate report fields for Q1, Q2 and Qwhole replace the
ambiguous gross_shoulder_torque field. The illustrative full-assembly
transfer through the upper plug pair now uses Qwhole+0.051*F and 34 mm
couple spacing, NOT Q1 alone. This is a hypothetical wrench routing,
not an actual root load bound. Actual independent J2, belt, balancer,
brake, support and out-of-plane loads remain unknown. Independent
signed COM Newton–Euler test at static horizontal, simultaneous
acceleration and counterrotation; normal and stop report arithmetic
regressions. No changes to existing motor/stop equations or geometry.

## Independent coaxial shoulder support screen (PR #71 follow-up)

Explicit J1 ID12/OD17 steel shaft z-156.5..25 and independent J2
ID20 sleeve z-96.5..19, OD25/30 with steel/aluminium hypotheses.
J1 fixed supports at -115/-104 or -116/-102; J2 at -90/-36.75.
SKF 61903/61905/61906-2RS1 exact suffix reference dimensions, static
ratings and listing masses recorded (different source scopes). Local
fixed seat rings 3mm radial wall; continuous housing, retention, pulley
bores, fits, fasteners and actual coupling not modeled. Check all
annular pairs, external proxy and root box lower bounds, retain
unresolved joins and separation failures. Independent 1500N primary
proof reference, 800N remote reaction and conditional moving-mass
force/torque demand; simply supported point-load bending/reaction
triangle, pure torsion sensitivities only. Eight architectures x eight
combined root parents; not actual operating loads or bearing safety.
Separate rotating shafts, catalog bearings and stationary local seat
mass; carrier replacement is incomplete shaft-only arithmetic and no
revised dynamics or nominal change. Full strength, fatigue, cost,
clearance, actual housing and hardware gates OPEN.

## J1 bracketed support trade (PR #72 follow-up)

Keep existing primary/remote lanes and OD25 aluminium J2 sleeve. Compare
legacy J1 supports (-115,-104)/(-116,-102) with bracketed supports
(-164,-104)/(-168,-102); shaft lower face -167.5/-171.5 for latter.
ID12/14, OD17. Enumerate internal and proxy separations and open fits;
no housing or assembly approval. Primary reaction 300/600/900/1200/1500
N sensitivities and corrected gross moving-force and first generalized
torque references from eight combined-root parents. 320 conditions.
Invert independent triangle reactions for strict C0/reference ratios
1/2/3; not actual belt tension or load limits. Integrate constant-section
Euler-Bernoulli point load moment with zero displacement at two supports;
point displacements at primary and terminal only, independent unit-load
virtual work regression. Shear/bearing compliance, combined stress and
fatigue OPEN. Separate shaft/sleeve/base seats and catalogue bearing
mass; no revised moving-link allocation or dynamics. Validate source
and geometry inputs, zero load ratio, prior parent regeneration and
legacy demand controls. Full upstream independent oracle OPEN.

## Nested radial support coupling (PR #73 follow-up)

Keep bracket60 J1 length and lower fixed support z-164; move upper
support into J2 sleeve at z8 or 12, using 61903 bearing between rotors.
ID30/OD40 aluminium sleeve, fixed 61808 or 61908 supports at -90 and
-36.75, J1 ID12/14. SKF indexed 61808 C0=3650 N vs Acorn 3750 N;
retain discrepancy and smaller reference. Rounded Acorn masses only,
actual drawings/fit/suffix/current availability and prices OPEN.
Independent J1 upper reaction is transmitted to sleeve, with same
signed unit-load coefficient retained when coupling ideal beam response
and settlement. No third ideal pin; evaluate J1/J2 reaction and point
response at primary/terminal/remote and sampled free overlap. Nested
support relative displacement zero by ideal constraint, not actual
clearance. 8 layouts x 8 parents x 5 primary reaction references =320.
Separate shaft/sleeve/seat/bearing mass; no shortened shaft claim,
no revised dynamics or physical qualification. Whole housing, bearing
compliance, retention, actual 3D loading, fatigue, costs remain OPEN.

## Compact nested shoulder and stepped sleeve (PR #74 follow-up)

Shift J1 primary stage and motor proxy together from z-140 to -125/-115
while retaining J2 and remote lanes, pulley pitch and center distance.
Lower J1 support remains 24mm below its primary lane; upper nested
support z12. ID12/14 shafts, 61808/61908 outer supports, aluminium
OD40 sleeve with ID30 throughout or ID34 on z-96.5..4 and ID30 on
z4..19 (nested bearing retained). 24 geometry combinations and 960
load sensitivities. Recompute drive pair and shaft proxy bounds; no
actual packaging or assembly approval. Model conservative ID30 outer
geometry envelope, exact two-section stock mass, virtual-work piecewise
EI and full-torque GJ. Use cubic Bernstein control hull per load and
interval to bound ideal centerline displacement in exact arithmetic;
floating calculation not interval certified; bearing envelope excluded,
no actual running fit. Compare all unchanged nested controls. Verify
prior 320 signed virtual-work response cases and ratio counts; preserve
SKF indexed .031kg vs Acorn .030kg rounded reference discrepancy.
No actual material, strength, ring tilt, fit, machining, dynamics or
full BOM/cost approval. All gates OPEN.

## J2 radial relocation and rotor inertia (PR #75 follow-up)

Use observed G 500/525/530/545/550 mm belt lengths with unchanged
30/75 teeth, 5mm pitch, motor azimuth -90/-30/30/90. Preserve legacy
500mm approximate center; exact tangent centers for longer leads.
Screen 24 compact stock designs x 20 belt/azimuth pairs x two J1
centers. Recompute all drive and shaft proxy checks and restore
attachment box screens; distinguish fixed negative proxy overlap from
inconclusive lower bounds. Select a comparison min rotating stock
among both-center represented pass cases, if any. No real fit/assembly.
Compare no-addition control and baseline/selected additive polar inertia
sensitivity across eight combined-root parents with existing 72 normal
and 192 stop conditions each. Retain unknown extra inertias and moving
mass; additive assumption may double count, not actual ledger. J2
lumped extra enters existing conservative remote bound, not actual
local transmission load. Longer belt and pulley mass, manufacturer
capacity, price, housing, retention, fit, material and fatigue remain
OPEN. Restore 27 attachment box checks and reviewed 960 ratio counts
and four geometry passes, input validations. Full independent variable
EI/hull and geometry oracle remains OPEN. No nominal change or motion.

## Lower J2 support relocation (PR #76 follow-up)

Retain 15mm compact lane, 545/550mm leads and four motor azimuths.
Compare 61808 control and 61908 lower support -90/-92/-94mm,
upper -36.75 unchanged. Shifted sleeve lower ends -99/-101mm,
1mm beyond bearing face, ID30 nested seat and ID30/34 long bore.
16 stock geometries, 640 demands, 128 layouts and 256 screens.
Compare represented stock+bearing+seat mass, weakest reference ratio,
primary/terminal point deflection, full-torque twists and fixed-proxy
XY bounding area; partial nondominance only among represented passes.
No actual safety, selection, complete housing, retention, fit, fatigue,
full cost or new dynamics. Prior 112 passes, selection and stop inertia
deltas regression. All physical gates OPEN.


## Separate shoulder margin audit (PR #77 follow-up)

Preserve the original seven-objective partial front and its exact
96/128 geometry-pass and eight-front layout regression. Also compute a
nine-objective partial front with separate J1/J2 catalogue C0 reference
ratios and minimum represented external proxy lower bound. Keep the
same eligible population, all ties and all failed layouts. The external
bound covers represented drive, required shaft-proxy and attachment-box
separations only; intended fits and internal running clearance remain
separate OPEN questions. Subtract hypothetical uniform 0, 0.02, 0.1
and 0.5 mm debits before applying the 4 mm screen, without treating
them as measured tolerances or a certified tolerance stack.

For the 15 mm compact lane, evaluate lower J1 bearing offsets from
the primary force plane of 24/26/28/30/32 mm (lower z -149/-151/
-153/-155/-157 mm). Retain all 200 combinations of offset, eight
parent load cases and five primary force references. Compute both J1
reaction triangles and the nested reaction passed toward J2; compare
24 mm with the unchanged report. This is a reaction-only investigation,
not a geometry or elastic qualification. Increasing offset can reduce
the lower reaction while increasing nested transfer. Recompute stock
length, geometry, coupled EI/GJ, J2 reactions, inertia and retention
before any adoption. Compare the wider legacy -140 mm lane in a
subsequent common-task study.

Actual belt loads, tolerances, housing, fits, fatigue, bearing
retention, full BOM, supplier quotes and manufacturing costs remain
OPEN; no nominal change, purchase, fabrication or motion.

## Coupled support and fore-lane sensitivity (PR #78 follow-up)

Compare -140/-125 mm J1 force lanes, 24/26/32 mm lower-support
offsets, 61808 -90 and 61908 -92/-94 J2 supports and four bore
combinations. Retain 72 stock cases, 2880 conditional demands and
216 layouts at fore proxy z31/31.5/32 mm, fixed J2 545mm/-90deg,
two J1 centers (432 screens). Retain failed cases. Expose group
limiting pair identities and local J1/J2 bearing/seat gaps separately.
Compute independent debit-specific partial fronts with separate
ratios, external/local gaps, deflections, twist, represented mass,
fixed proxy area and fore displacement as objectives. Debits are
not manufacturing tolerances. Parent moving loads frozen; translated
fore proxy is not an integrated assembly. No updated moving load,
full dynamics, housing, fit, fatigue, retention, cost or release.
Recomputed shaft/sleeve polar inertia is stock-only. Physical gates OPEN.

## Upper chord clearance sensitivity (PR #79 follow-up)

Retain 32 parent stocks with shifted J1 support (26/32 mm), both
J1 lanes, 61908 -92/-94 supports and four bore combinations.
Evaluate symmetric upper tube centre offsets 17/16.5/16/15.5 mm,
fore proxy z31.5/32/32.5 mm, fixed J2 545 mm/-90 deg and both J1
centres: 384 layouts and 768 screens. Compare unchanged offset
controls to parent. Preserve failed cases and separate J2 local
clearance. Report conditional nondominated fronts restricted to
both reference ratios >2 and per-debit proxy passes (0/.1/.5/1 mm).
The symmetric 20/18 mm tube ideal EI at assumed 100 GPa includes
parallel-axis terms; it is not the assembled stiffness. Parent
stock, moving load and root/distal interfaces are frozen; a changed
chord needs actual interface redesign, geometry/load recalculation,
materials, fatigue, retention, full BOM and cost. No physical release.

## Symmetric trim and matching root interface (PR #80 follow-up)

Retain compact -125 mm lane, 26/32 mm J1 offsets, 61908 -92/-94,
four bore combinations (16 shoulder stocks). Explore upper tube
centre offsets 17/16.5/16 mm and end trims 51/52/53 mm, fore proxy
z32/32.5/33 mm: nine root geometries, 432 layouts, 864 screens.
Recenter root posts/plugs and extend the posts to the new tube start;
40 mm insertion unchanged, bridge remains fixed. Compute root stock
mass/COM/planar inertia, exact slotted section moment, root-only
replacement of each of eight upper mass allocations, and frozen-load
plug couple at revised trim and spacing. Separately evaluate 85 drive,
162 shaft, 27 annulus/root box and 54 root box/proxy pairs; record
intended tube joins separately. Distinguish external and combined
proxy feasibility for debits 0/.5/1 mm and both C0 reference ratios
>2, and conditional fronts. All failures retained. Not collision or
actual strength certification. Distal stock, shear webs, actual fits,
changed loads, full dynamics and manufacturing costs remain OPEN.

## Root post inner edge and bridge abutment (PR #81 follow-up)

Focus on 16 compact shoulder stocks, chord offsets 16/16.5 mm,
trim 52/53 mm, fore z32.5/33 mm and root post starts 43/43.5/44 mm.
Extend the bridge to the post start; shorten each post and translate
its slot to retain the 2 mm inner and at least 2 mm outer nominal
ligament, 18 mm width, 4 mm slot and 40 mm plug insertion.
Recompute mass/COM/inertia and local section moments, and compare
15-objective fronts including slotted area and two section moments.
384 layouts, 768 screens, 12 root geometries. Recompute all 85/162/27/54
represented proxy pairs, retain failed designs, unchanged 43 mm
controls, debits 0/.5/1/1.25 mm and both frozen reference ratios >2.
No actual joint strength, fit, fatigue, complete mass/dynamics or
manufacturing qualification. Distal interface, fore adapter and full
BOM remain OPEN; no physical release.

## Selected integrated link allocation update (PR #82 follow-up)

Compare the unchanged combined-root parent to balanced (c16/t52/start43.5),
light (c16/t52/start44), and section (c16/t53/start43.5), all new
fore z33. Eight parent elbow/J1 identities, 32 model cases; selected
shoulder stock -125/26/61908 -94/shaft ID14/sleeve ID34 for new cases.
Rebuild tube and web allocation moments, shift distal inserts and posts,
add a full-width bridge strip to meet the revised end without changing
old pockets, shift fore bridge/pad/plug axes and extend terminal annulus.
Recalculate mass/COM/planar inertia and the existing equal-task motor,
controlled-stop and root load models; recompute 120 shoulder reference
force cases using updated moving loads. Controls reconcile prior loads
and tasks. Local annular and box checks, intended join remains OPEN.
No full updated interference proof, physical stiffness, actual joint
strength, true rotor ownership, duty/thermal/stop validation, actual
BOM or price; all physical gates OPEN.

## Shoulder stock ownership and inertia reconciliation (PR #83 follow-up)

Separate selected shoulder stock into base seats, J1 shaft and J2
sleeve material sections, and four bearing catalogue mass allocations.
Do not count the conservative full sleeve envelope as material again.
Split bearing mass 0/50/100 percent to the inner ownership coordinate;
the nested bearing outer share belongs to J2, other outer shares to
base. Use envelope-radius polar reference for unknown bearing shares.
For the 24 revised integrated cases, rerun three exclusive accounting
hypotheses at 50 percent split: nominal reserve floor against explicit
nonmotor pulley and shoulder inertia, additive shoulder inertia with
legacy 50 g carrier retained, and same additive case with hypothetical
carrier retirement. Motor rotor inertia remains separately reflected
by the existing absolute-angle model. Report moving-link allocation,
coaxial rotating mass and stationary mass separately, not a complete
installed mass. Recompute 72 cases, 5184 cycles, 13824 stop conditions,
360 shoulder reference demands. No claim of actual bearing split,
carrier substitution, measured inertia, fit, strength or qualification.
Full revised geometry, ownership evidence and BOM/cost remain OPEN.

## Cross-roller dimensioned stock lightening (PR #84 follow-up)

Retain the 50 g carrier and all unresolved allocation rows. For twelve
revised cross-roller elbow/J1 cases, compare five variants: unchanged,
root bridge pockets, distal bridge pockets, distal post slots, and
combined. Remove only explicitly dimensioned disjoint stock volumes.
Root and upper distal bridge pockets are paired and symmetric, fore
bridge pocket central; 2 mm corner radii. Keep nominal post/stub/terminal
and pad zones, and 2 mm nominal perimeter/slot end ligaments. Report
material mass/COM/inertia and straight-section geometry, not strength.
The slot is below the nominal upper tube radius and 3 mm above the
bridge face. Parent outer envelopes unchanged; existing gaps and
unknown contacts are not requalified. Recompute 60 conditional models,
4320 cycles, 11520 stops, 300 shoulder demands under additive retained
inertia at 50% bearing split. Rank largest remaining mass allocations
and quantify gap to 550 g. No actual fatigue, stiffness, fasteners,
manufacturing access, complete BOM or cost. Physical gates OPEN.

## Independent pocket width and section retention trade (PR #85 follow-up)

For each of twelve revised cross-roller parents, vary root bridge paired
pocket widths 0/4/8/12/16 mm, upper distal paired widths 0/4/8/12 mm,
and fore central width 0/4/8/12/16/20 mm independently. The 120 geometry
options per parent preserve nominal mating zones and use 2 mm corner
radii; no added distal post slots. Retain all 1440 options. For each
parent select maximum removed mass under minimum local A/Iy/Iz ratios
0.6/0.7/0.8/0.9, with explicit control. These geometric floors are not
physical acceptance criteria. Recompute 60 task cases, 4320 normal
cycles, 11520 stops and 300 shoulder references under the existing
additive-retained, 50% bearing-share hypothesis. Exact #85 bridge
controls and fixed regression arithmetic. All actual strength, stress
concentrations, fatigue, load-path, manufacturing cost, full revised
interference and BOM remain OPEN. No physical release.

## Evidence-linked mass and fore tip stock (PR #86 follow-up)

Use the 80% local geometric retention selection for each of the twelve
cross-roller parents. Compare unchanged allocations, indicative S5M/G/EX
belt masses at nominal 25 mm × 700 mm together with the approximate
18/16 mm tube listing mass scaled to 280 mm, and two dimensioned fore
tip stock hypotheses with G reference mass. Preserve distribution shape
for reference-only replacements; no belt family qualification. Replace
only the old 35 g tip allocation with disjoint plate, integral pad
remainder, stepped plugs and adhesive. Keep tool mass and x200 reference,
50 g shoulder carrier and all unresolved harness/encoder allocations.
Explicitly report remaining unresolved function rows and largest ten
allocations. 72 conditional cases, 5184 cycles, 13824 stops, 360 shoulder
references, additive-retained inertia and 50% bearing share. The actual
tip attachment, fasteners, bond and strength, interference, actual belt
SKU and measured mass, complete installed BOM/cost and all physical
gates remain OPEN. No fabrication, purchase or motion approval.

## Fore tip cut-local planar load diagnostics (PR #87 follow-up)

For the 24 dimensioned compact/long tip cases, reuse the reviewed normal
motion bounds and 192 stop boxes per case. Calculate mass, first moment
and origin inertia of plate/pads plus point tool/payload at x200, and
separately the entire tip stock including upstream plug/adhesive.
At x188 the symmetric planar body has force triangle M(g+L1*h1)+S*h2
and moment triangle |S-xM|(g+L1*h1)+|J-xS|*alpha2, where
hi=hypot(alphai,Vi^2). Centrifugal moment about this on-axis cut cancels
for zero lateral first moment. The second scope is bookkeeping only,
not a physical cut nor necessarily a conservative replacement. Conditional
equal direct-force sharing plus 30 mm axial couple produces illustrative
plug axial, transverse, mean bond shear and point-force bending stresses.
48 normal and 4608 stop boxes, 9312 scope evaluations. No actual load
split, stress concentration, tool mounting, combined allowable, external
wrench, out-of-plane load, fatigue, fit or physical release. All gates OPEN.

## Alternative topology necessary mass budgets (PR #88 follow-up)

Partition every moving-link allocation of all 72 reference mass/tip
cases into eleven mutually exclusive functional groups. Report group
mass and owner-specific first/origin moments; reject duplicates and
unclassified rows. No row is removed from any implemented candidate.
For seven redesign boundaries and illustrative additional mass reserves
0/25/50 g, calculate the maximum permissible total replacement mass as
550 g minus unchanged allocations and reserve. A negative result proves
that even a massless replacement cannot meet this allocation target
with outside-scope rows frozen. A positive result is only a necessary
budget, not feasibility; all scoped functions, hardware, attachments,
transmission, guarding and services still need replacement. Distinguish
transmission-only, integrated drive/support, integrated elbow module,
shoulder attachment/carrier and service integration scopes. 1512
budget evaluations with deterministic best identities and impossible
counts, no simulated substitute dynamics, complete installed BOM,
actuator selection, physical capacity or cost. All gates OPEN.

## Opposed anchored cable / thin drum concept (PR #89 follow-up)

Compare the twelve G-reference/compact-tip parents to a conceptual equal-radius
antagonistic cable drive: separate axial lanes, opposite winding, 165 degree
neutral wrap on each drum, 15–315 degree wrap sensitivity over ±150 degree
relative travel. Four cable diameters 2/3/4/5 mm and two drum shell walls
2/3 mm. Explicit hollow annular shell, web and four guide rings, 10 g output
anchor allowance, two steel strand mass references, existing support,
attachments and rotor extension retained. Base drum and base inertia are
not identified; report separate 10 g base anchor reference, not installed
mass. Keep the original translating mass distribution approximation for
cables and old additive inertia reserve; no actual motor/stop result.

Recalculate mass, COM and planar inertia and full-gravity distal torque/force
triangles at the same 194 normal/stop motion boxes for each of 96 concepts
(18,624 reference evaluations). Evaluate tension difference, conditional
25 N low-side tension, metal stress and two elastic stiffness references
(straight span and entire strand, assumed 55% metallic area and 60 GPa
effective modulus). 400 MPa and 5000 Nm/rad are comparison references only,
not material allowables or an assembled stiffness guarantee. Preserve all
failures and quantify the residual 550 g target gap, with and without 50 g
reserve. No actual cable SKU, termination/guide design, anchoring,
pretension adjustment, cable fatigue, groove or contact analysis, base
inertia, interference, load path qualification, complete cost or physical
release. The transmission-only scope cannot meet the 550 g allocation
target even with a massless replacement under the frozen allocations.

## Current design decision policy: Pareto, not a 550 g requirement

The 550 g moving-link mass reference is historical comparison information,
not a required final mass, rejection threshold, or release criterion. Earlier
mass-budget impossibility statements mean only failure to attain that
particular illustrative target with frozen allocations. They must not
exclude otherwise useful heavier mechanisms. Similarly, stiffness and
stress comparison references are not verified material allowables.

Use unweighted finite-set Pareto dominance (optimization/pareto.py) with
explicit objective directions and evidence-compatible comparison profiles.
Retain all 72 belt-model mass/tip candidates and 96 tendon concepts.
Compare their common planar mass/torque/force references, belt-only
sampled motor/energy/stop references, and tendon-only elastic, stress and
drum-section references. The latter also has a separately labeled assumed
stress screen. No fixed mass filter or forced number of representative
options. Preserve dominance witnesses, exclusions, ties and axis extremes.
Common-profile dominance is not global system dominance: unmeasured cost,
actual drive dynamics, assembled stiffness and durability may change it.
The full system evidence profile requires complete installed mass, cost,
assembled stiffness/TCP, actual energy/thermal margins and verified
physical qualification; it remains empty until evidence exists. Unknowns
are null, never zero or favourable substitutes. All physical gates OPEN;
safety requirements and release gates are not tradeable objectives.
Future design work should expand competing architectures and obtain
comparable complete BOM/cost and performance evidence, rather than
repeatedly optimizing toward a particular mass threshold.

## Direct elbow drive output-demand reference (PR #91 follow-up)

Compare the twelve G-reference compact-tip controls to relative-angle direct
elbow drive package hypotheses, replacing only the belt, rim, web and two
flange allocations. Retain existing support, rotor extension, attachments,
carrier and services. Effective concentric rotor/stator annuli at outer
radii 35/45 mm, 20 mm axial active length and illustrative 0.5 mm airgap;
active package allocations 150/250/400 g, rotor mass fraction 0.25/0.5,
20 g undimensioned interface allowance. These are demand sensitivities,
not electromagnetic motor sizing or established fit. 12 controls and
144 relative-drive concepts. Link-only model on both sides excludes all
legacy base, drive extras and separate rotor inertia; the proposed rotor
and stator allocation inertia is represented once in the respective links.

Virtual work: q1=phi1, q2=phi2-phi1, so output torques (tau1+tau2,tau2)
and velocities (omega1,omega2-omega1) preserve total instantaneous signed
power. Same 72 normal out/return/dwell cycles and 192 stop boxes each;
11,232 cycles and 29,952 stop reference conditions. Compute output peak/RMS,
speed and sampled positive mechanical work, not electrical energy. Relative
internal drag cancels at shoulder; stop triangles use full gravity and
no balancer credit. No actual stop proof. Required motor torque per kg
of allocated active package is a burden, not an achievable torque rating.
Separate architecture-specific unweighted demand fronts, no mass cutoff.
Full-system Pareto front remains unverified until actual motor, interfaces,
fit/retention, brake, cooling, stiffness, cost, fatigue and other evidence
are available. All physical gates OPEN. No operational authorization.

## Harmonized three-architecture mechanical front (PR #92 follow-up)

Compare all 72 belt-model, 96 cable and 144 direct-drive allocation candidates
under identical link-only rigid-body mechanics. Check the twelve direct
control ledgers against the corresponding belt parents without duplicating
them. Reconstruct canonical stop identities and speed/acceleration boxes.
Use the same signed absolute-angle torque equations, balancer setting and
relative drag for all candidates; relative direct output coordinates preserve
total signed mechanical power by virtual work. Integrate positive and negative
parts of total signed power with exact zero crossings of the piecewise-linear
sampled function. This is coordinate-invariant ideal mechanical work, not
sum of positive output work, electrical energy or feasible regeneration sharing.
Closed ideal cycle signed work equals relative drag work up to quadrature error.

Five common minimization objectives: moving allocation, matched maximum positive
net mechanical work, matched peak net mechanical power, full-gravity stop
moving-force and whole-assembly moment triangles. Evaluate 312 candidates,
22,464 normal cycles and 59,904 stop boxes. Exclude all base/pulley/drive extras
and separate motor rotor inertia on every side; moving conceptual rotor mass
is included only in its link. These are limited common references, not actual
motor/stop capability or global performance dominance. Keep separate cohort
fronts and every candidate, including dominated and missing-objective cases.
The complete evidence profile requires actual installed mass, cost, stiffness,
TCP error, energy and thermal evidence; all unknowns remain null. No mass
cutoff, weighted score, or hardware approval. All physical gates OPEN.

## Integrated procurement evidence (PR #93 follow-up)

Dated Japanese retail observations in bom/integrated_procurement_observations.json:
RE2008UUC0/RE2508UUC0 10,998 JPY each (MonotaRO product pages, private
residence delivery restricted), SKF 61903-2RS1 1,318 JPY (older indexed
MonotaRO listing), 61908-2RS1 6,182 JPY (Bildy indexed variant, direct page
not accessible), CPFT2018RC 3,883 JPY (out of stock listed) and CPFT1816RC
3,366 JPY (RC E-tech product pages). All tax included, shipping unverified,
no checkout or quote. Alternative listings are stored separately, including
unavailable Kaunet and indexed ASKUL; not silently substituted. Generic
bearing suffix/actual fits and tube laminate properties remain unverified.

For each of 312 candidates identify one elbow ring (two mass allocation
halves, one purchase), two inner and two outer shoulder bearings, and one
1 m tube blank per link (two cuts, illustrative 3 mm kerf allowance per cut).
Five purchase roles, 1,560 candidate lines. Fixed partial listing subtotal
33,247 JPY, identical for both RE sizes at these observed prices. Preserve
all unpriced moving rows and missing assembly/drive/base/guard/cost functions.
Separate represented shoulder stock from moving allocations; no double-counting
bearing halves, no claim that the retained carrier allocation is resolved.
The moving-plus-shoulder subtotal is not complete installed mass. Partial
price Pareto profile does not change the mechanical front at equal prices;
full cost front remains empty, no unknown cost imputed to zero. All physical
gates OPEN; no purchase or operation authorization.

## TCP compliance sensitivity (PR #94 follow-up)

Static planar unit point-force strain-energy compliance of the represented
upper and fore tube spans, excluding webs, shear/torsion, bridge and all
attachment/support/drive interface deformation. Use explicit assumed
70/140 GPa effective modulus, independent-tube versus ideal axial-coupling
section hypotheses, and equal relative-joint rotational springs of
1000/5000/10000 Nm/rad. Integrate axial and bending contributions over
the tube spans and add J diag(1/K) J^T. Eleven relative angles from -150
to +150 degrees, absolute first link horizontal. Largest eigenvalue gives
worst in-plane unit-force compliance at each sample, scaled by a 5.15 kg
point-load reference; no self-weight or actual tracking error. Not a
continuous angle bound or proven stiffness range. Twelve shared hypothetical
profiles (312 candidates each, 144 geometry calculations) plus a separate
96-candidate cable-only profile with assumed full-strand stiffness, absolute
coordinates, 5000 Nm/rad J1, 70 GPa and ideal coupled tubes. Do not compare
its spring assumptions against the common profiles. Preserve all candidates
and earlier fronts. No actual assembled stiffness or physical qualification.
The SKF 61903 listing is now marked out of stock (independent PR #94 review:
late May 2027 dispatch reference), previous indexed observation retained.
All gates OPEN; no procurement or operation approval.

## Manufacturer motor reference and actual kit mass sensitivity (PR #95 follow-up)

Nine manufacturer observations (CubeMars and TQ-RoboDrive, 2026-12-02) are
recorded in bom/motor_catalogue_observations.json with source URLs, variant,
48 V reference, mass, dimensions, rated/peak torque, distinct rated/no-load
speed fields, known rotor inertia/mass split and USD listing where available.
No USD-to-JPY or landed cost inference. For TQ 85 mm page speed is not
identified as a loaded rated speed; leave both rated and no-load null.
The ILM115x50 datasheet (p1 and p3) distinguishes theoretical no-load 620 rpm,
9.51 Nm rated and 31.4 Nm peak at 20% torque-current deviation; p3 curve is
at 22 C. Drawing sheet 1 has 115 mm stator OD, 74 mm rotor ID and variant-
dependent axial dimensions. Do not infer 40 V torque-speed performance.

Compare each of 144 prior direct drive package hypotheses against all nine
motor observations (1296 comparisons), keeping their output demand fixed.
Report differences in kit mass vs proxy active mass, outer diameter, and
axial reference vs proxy active length, not mount compatibility. Only the
2.18 kg ILM115x50 has published peak torque above all previous sampled elbow
peaks and stop torque triangle references, without implying an installed
capacity or suitability. Smaller products remain available for investigation
as geared or different kinematic architectures. Scalar reduction references
max(1,Qpeak/(eta*Tpeak),Qrms/(eta*Trated)), plus stop-triangle term, at assumed
eta=.85/.95. Separately report rated-speed ratio and no-load-speed ratio when
known. They are not a feasible interval or a chosen reduction; no gear mass,
reflected inertia, thermal, gearbox capacity, efficiency map or control model.

For the three RO variants with listed component masses and rotor inertia,
replace the same five belt/output rows as PR #92. Use catalogue rotor inertia
once in the fore link, stator and interfaces as disk inertia hypotheses and
20g undimensioned mount allowance. RO100 Standard total 710g differs from
324+356g listed components by 30g: preserve both residual ownership endpoints.
12 parents x (RO80 Lite, RO100 Lite, RO100 Standard upper/fore residual) =48
recomputed cases, 3456 sampled cycles, 9216 stop reference boxes. Use actual
kit mass only as represented component reference; retain all other unknown
parts. Separate RO scalar demand utilization/mass front, not a feasibility
front. No direct-drive clearance, capacity, complete cost, actual thermal or
stop evidence. Retain all original 312 candidates and previous fronts. No
550g cutoff or hardware authority. All physical gates OPEN.

#95 independent TCP extrema added as numerical regression; procurement
observation history now appears in generated report as well as source.

## External spur gear elbow reference (PR #96 follow-up)

Explore a fourth architecture: upper-mounted RO80 Lite/RO100 Lite motors
with offset motor axes and a single external spur mesh at the elbow. Pinion
20 teeth, driven gear 40/60/100 teeth, module 1.5 mm, face width 6/10 mm;
centre distances 45/60/90 mm, steel full tip-circle annular stock at
7850 kg/m³, 6 mm pinion bore radius and parent hub radius on the output.
This is stock allocation, not actual manufactured involute gear mass or
strength. The motor centre is shifted toward the shoulder, and old belt,
rim, web and both flange allocations are replaced; all other rows retained.
Two undimensioned 10 g mount allowances. Axial plane, fit, gear tooth
geometry, interference, shaft support, brakes and lubrication OPEN.

For signed external mesh ratio -N, absolute rotor/pinion angular velocity
is w1-N(w2-w1); motor velocity relative to stator is -N(w2-w1). Starting
with upper ledger mass/COM/I containing the rotor and pinion as rigid
upper allocations, add the kinetic energy correction
J/2 * [(w1-N(w2-w1))^2-w1^2]. In relative joint coordinates the additional
shoulder torque is -N J (a2-a1), and shaft spin torque is
J[a1-N(a2-a1)]. Apply illustrative directional efficiency .95 to the
transmitted load alone (motoring 1/eta, regeneration eta, stationary ideal).
Check signed virtual work and nonnegative gear-loss reference; mechanical
input work is not electrical energy. Full-gravity stop triangles reuse
canonical motion boxes with no balancer credit; not stopping certificates.

12 parents x 2 motors x 3 ratios x 2 widths = 144 concepts, 10,368 cycles,
27,648 stop conditions. Conditional Pareto axes include mass, peak/RMS/stop
scalar torque utilization, shoulder stop demand, mechanical input work and
face-width reference (not gear strength). All candidates remain, including
scalar-rating misses; previous architecture fronts unchanged. No actual
motor torque-speed or gear feasibility, thermal, cost, accuracy, fatigue,
installed mass or release. No fixed mass cutoff. All physical gates OPEN.

The #96 independent review identified TQ ILM85x26 and ILM-E85x23 theoretical
no-load speeds (1560/1606 rpm) and rotor inertia (1.06/1.08 kg cm²), with
datasheet p1 source links. These replace null references with previous
observations preserved; rated loaded speed remains unknown.

## Webbed spur wheel and nominal mesh reference (PR #97 follow-up)

Retain 144 full-width wheel-stock controls; add 288 continuous centered
web sensitivities (2/4 mm web thickness at 6/10 mm tooth face width).
Three disjoint radial annuli: full-width hub (2 mm radial width), web,
full-width tip-circle rim extending 3 mm below the nominal root circle.
No tooth volume subtraction, spokes, fillets or manufactured gear mass.
Conserve material mass and polar inertia, replace only wheel ledger row,
recompute 20,736 normal cycles and 55,296 stop conditions; controls reuse
parent results. Pin independent #97 extrema and scalar coverage regression.

Assume unshifted 20-degree full-depth involute geometry, module 1.5 mm.
From the maximum transmitted output torque triangle compute Ft=T/r,
Fr=Ft tan(alpha), Fn=Ft/cos(alpha), standard transverse contact ratio,
base-circle interference reference, nominal Lewis bending stress using
Y=pi(0.154-0.912/z), and single-pair pitch-point Hertz line-contact pressure
with hypothetical steel E=210 GPa, nu=.30. Formula reference URLs in report.
These are diagnostic nominal loads/stresses, not ISO/AGMA allowable checks,
actual tooth-root/rim/contact stress bounds, fatigue, dynamic load, or safety
certificates. Illustrative solid 12 mm shaft at 10/20 mm overhang: nominal
bending/torsion and deflection only, not actual bearing reactions.

Wheel torsion reference assumes axisymmetric circumferential traction:
series compliance sum [(ri^-2-ro^-2)/(4*pi*G*t)] in SI. This is not mesh
or assembled stiffness; local web/rim bending and attachments omitted.
Motor versus wheel planar projection overlaps by 30.8/40.65 mm; hypothetical
negative-z motor interval separated from the gear interval by 2 mm.
This establishes only disjoint axial envelopes for those two objects
under that placement, not full assembly clearance or feasible shaft length.
All retained support/tube/bridge/other interference checks remain OPEN.

Separate nine-objective conditional Pareto profile: moving allocation,
peak/RMS/stop utilization, shoulder stop demand, mechanical input work,
nominal pinion bending and Hertz pressure minimized; ideal wheel-only
stiffness maximized. No mass cutoff, allowable stress selection, actual fit,
full cost, actual capacity or hardware release. Keep all older candidates.

## Four-architecture modeled mechanical front (PR #98 follow-up)

Unify the existing 312 common moving-body allocation cases, 48 catalogue
RO mass-split allocations and 432 spur/webbed stock cases (including the
144 full-width controls once). 792 distinct represented candidate IDs:
72 belt, 96 cable, 192 direct (144 proxy plus 48 catalogue allocation),
432 spur. Do not count the 1296 fixed-demand catalogue comparisons as
separate designs. Join by canonical source identities and evidence digests.

Use the prior five common min objectives unchanged: allocation mass,
maximum matched positive net mechanical work, peak matched net mechanical
power, maximum full-gravity stop force and whole-assembly moment triangle.
Reuse the 312 prior validated common metrics; evaluate 480 new cases on 24
matched cycles and 192 stop boxes each (11,520 cycles, 92,160 boxes).
For spur, include the derivative of the moving-carrier rotor/pinion kinetic
energy correction, J[( (1+N)w1-Nw2 )((1+N)a1-Na2)-w1*a1], in ideal total
signed power. Add NJ(a1_bound+a2_bound) to the whole moment triangle;
translated masses remain in the existing link ledger. Do not include
spur efficiency in the common ideal work because other drive losses
are not represented. No electrical, actual actuator or full-system claim.

Store worst-case witnesses and deterministic per-condition hashes, with
source digests and original candidate IDs. Compare common front and four
architecture subsets; complete-system profile requires complete actual
evidence and remains empty. All earlier mechanism-specific fronts remain
separate and usable. No imputation or filtering by 550 g, nominal stress,
scalar capacity or proxy dominance. Keep all candidates.

Add independently reviewed #98 mass/demand/coverage regression, per-case
cycle/stop hashes and radial web span/thickness diagnostics. The 0.125 mm
web span is not a verified manufacturable feature; tool/fillet feasibility
remains null. Common power tests independently differentiate kinetic and
potential energy for all 480 new cases and all matched task identities,
and independently check stop maxima and pairwise witnesses. No actual
assembly/cost/stiffness/thermal/durability qualification or hardware release.
All physical gates OPEN.

## Local supported spur packaging (PR #99 follow-up)

Retain all 792 common modeled candidates. For the 432 spur stock cases,
share the same 144 outer gear/motor geometries across three web thickness
hypotheses. Explore gear-plane centers -36/-24/-12/0/12/24/36/48 mm from
elbow origin, motor either axial side, gear-face-to-motor gap 22/30 mm:
4608 local placements. A hypothetical 12 mm solid shaft and two 12/28/8
mm annular support envelopes lie between pinion and motor. Support centers
are 6 mm and gap-6 mm from the near gear face; shaft extends from opposite
gear face to motor near face. No bearing SKU, shaft-to-rotor coupling or
housing design. The 10/18 mm support spans and 9/11 mm gear overhangs are
derived from the placement, not independently chosen.

Compare full annular/cylindrical envelopes to retained elbow stations,
upper fixed boxes (including bounding tubes/web), and fore boxes/tubes/web
bounded by their outer swept cylinders for all poses. Ignore pocket voids.
Remove old belt rim/web/flanges only. Signed envelope gap is max(axial
separation, radial separation); negative denotes envelope overlap, not a
certified solid collision. Zero is a contact reference, not a verified
clearance. Report intended tooth/shaft interface scope separately, and
nominal wheel bore-to-rotor-extension axial overlap/contact area. A clear
local screen does not establish mounting, fits, tolerance or full assembly
clearance. Base drives, harness/guards, real housing, fasteners, brake,
tool, encoder, and actual shaft/seat/rotor connection remain unresolved.

Use maximum normal mesh force across the three web thicknesses with its
source witness. Under an ideal overhung single transverse force F at
distance a from the nearest pin support and support span L, signed
reactions are F(1+a/L), -Fa/L. Ideal elastic tip deflection
F*a^2*(a+L)/(3EI); nominal bending and transmitted pinion torsion on a
solid 12 mm shaft only. No bearing capacity, actual combined rotor load,
fatigue, shaft steps, preload, alignment, support stiffness or material
allowables. No support mass or cost substituted into existing dynamics.

Store placement-specific overlap pairs, contact references, load witness,
source digests and null qualification fields. Independently verify
annulus/box geometry, complete placement population, force/moment
equilibrium and reaction/stress/deflection arithmetic. Pin #99 reviewed
common cohort extrema. No mass cutoff, no elimination of candidates, no
actual clearance, procurement or operational authorization. Physical gates
OPEN.

## Positive-offset spur with fore-bridge face extension (PR #100 follow-up)

The independent #100 review identified 576/4608 nonnegative local
envelope layouts, but zero with positive overlap at the unchanged rotor
extension. Pin the reviewed counts and support extrema. Preserve the
negative-z and positive-z layouts in the original report. Explore only
the positive clean z48 family here, with both 22/30 mm motor gaps.
Instead of passing an overlapping cylinder through the existing bridge
or relocating the forearm, use the bridge as an unqualified nominal
face connection: original rotor extension ends at z33, existing bridge
occupies z33..39, new annular extension occupies z39..51/53 for
6/10 mm gear width. Bore and OD match the existing terminal annulus;
wheel bore matches extension OD with full-width nominal engagement.
The plate's gross face covers the annulus; the prior bridge pocket is
outside its radial extent. This is a geometric contact path only,
not proof that the bridge transmits torque to the extension.
Joint fastening/locating, actual contact/fit, bolt holes, fatigue,
local bending and out-of-plane loads remain OPEN.

Refine each fore box's unrestricted swept envelope to the exact
radial interval of its gross rectangular footprint, rather than a
solid disk from radius zero. Tubes/webs still use bounding boxes,
pockets ignored; check new extension against every retained and
new represented envelope. Preserve intentional tooth and shaft
interfaces from #100. Nonnegative envelope gap and nominal engagement
are not actual fit or connected load path.

288 placement geometries (144 x two gaps) and 864 represented allocation
sensitivities (432 webbed candidates x two gaps). Add aluminum
extension at 2810 kg/m³ and solid steel 12 mm shaft stock at 7850 kg/m³,
length b+gap. Keep existing mount allowances; actual support and housing
mass/cost unknown, not zero. Shaft inertia is included in upper-link
ledger and in the spin correction once. Recompute 62,208 normal cycles,
165,888 stop boxes, plus 20,736 matched cycles under the common ideal
power convention; do not combine unlike energy objectives.
Compute updated scalar motor demand, support reactions and deflection,
extension-only torsional stiffness (assumed G=26 GPa). No assembled
stiffness, actual bearing capacity, qualified fit, cost or performance.
Keep all upstream candidates and separate conditional front; no fixed
mass cutoff or physical authorization. All physical gates OPEN.

## Catalogue-linked spur support cartridge and face load (PR #101 follow-up)

NSK 6001DDU (12/28/8 mm, 22 g reference per bearing, C=5600 N,
C0=2370 N, grease limiting speed 18000 rpm, CN) matches the prior
hypothetical bearing envelope. Manufacturer product page dated
observation 2026-12-03 in bom/spur_support_catalogue.json: shaft
abutment diameter 14..15.5 mm, housing abutment opening <=26 mm,
fillet radius <=0.3 mm, technical catalogue price not verified. Kaunet reports manufacturer suggested price 900 JPY ex tax.
Kaunet A0N3-0586 displays 419 JPY incl tax, minimum 3, conflicting
5100/2390 N ratings and unavailable/discontinued text alongside
conditional dispatch/cart controls. Preserve conflicting observation,
use manufacturer ratings, do not claim stock or actual quotation.
Lot 1/10 bearing-only cost references: retailer-reported manufacturer suggested price 1800/18000 JPY
ex tax; unavailable retailer hypothetical minimum quantity 3/20,
1257/8380 JPY incl tax. Neither is actual installed cost.

For each 288 positive-offset placement geometry, add two cartridge
stock variants OD32/36 mm: continuous aluminum sleeve ID28,
central aluminum outer spacer ID26/OD28, steel inner spacer ID12/
OD14.5. Axial bounds derive from actual prior bearing envelopes.
Disjoint stock annuli, nominal abutment interfaces only; check added
pieces against retained and prior added envelopes and each other.
576 geometry variants, 1728 case references to the 864 upstream
allocations. Catalogue pair mass 44 g; calculate represented support
subtotal including sleeve/spacers. Actual bearing ring mass ownership,
mount/retention/preload, fits, tolerances, fillets, rotor coupling and
housing anchorage remain OPEN. No new dynamics with incomplete mass;
arithmetic partial mass is not installed mass, and prior demands are
not recomputed with this stock. No new physical ranking.

Using the parent stop reaction and canonical speed-box witness,
report C0/P under hypothetical purely radial load and (C/P)^3 million
revolutions under hypothetical constant load and standard rotating
life assumptions (NSK life formula source). These are not actual
static safety or oscillatory fatigue life, nor duty cycle life hours.
No bearing selection or capacity conclusion.

Both nominal bridge/extension and terminal/bridge annular faces
carry the same transmitted torque in series under an ideal pure
torsion assumption. With A=pi(ro²-ri²), uniform pressure effective
radius r=2/3*(ro³-ri³)/(ro²-ri²), necessary peak tangential traction
lower bound T/(A*r), and illustrative friction coefficients .1/.2/.3,
required uniform-pressure clamp reference T/(mu*r) per face.
Not actual bolt preload, friction coefficient, joint strength or
stiffness; bending, separation, fatigue and axial retention unknown.

Pin independent #101 counts and extrema; check each web geometry
against support parent even when a shared layout is reused. Preserve
all 792 common, 864 offset and other upstream candidates. No fixed
mass cutoff, actual procurement or operation authorization. All
physical gates OPEN.

## Supported spur stock allocation and bearing spin sensitivity (PR #102 follow-up)

Correct price provenance: NSK product page supplies technical ratings and
dimensions, not a verified price. Kaunet reports the manufacturer suggested
price of 900 JPY ex tax, separately from its unavailable 419 JPY listing.
Pin #102 576 local geometry count, four cartridge subtotal references, and
check each source-to-layout identity instead of only matching sets.

For each 1728 cartridge/candidate reference, add all three stock annuli and
two catalogue bearing masses once to the upper moving link at the pinion
axis. Preserve all original undimensioned mounting allowances; no actual
overlap resolution, complete BOM or installed mass. Effective rotating
bearing mass fractions 0.25 and 0.75 are two hypothetical sensitivities,
not measured inner ring/rolling element mass fractions or bounds. For both
fractions use full catalogue annulus polar inertia per unit mass, so
the upper planar mass/COM/I does not change when spin fraction changes.
Inner spacer and effective rotating bearing fractions contribute their
polar inertia to the moving-carrier spin correction, in addition to the
prior rotor/pinion/shaft contribution. No duplicate mass or rigid-spin
inertia. Actual internal bearing motion and inertia remain unresolved.

3456 conditional allocation cases, 248832 normal cycles, 663552 stop
conditions, and 82944 matched common-reference cycles. Recompute scalar
motor demand and common mechanical work, power, force and moment.
The planar distal gear load remains unchanged by upper-only added mass;
ideal support reactions and face reference use the recomputed transmitted
output load, not a prediction of actual combined bearing loads.
Independent mass and first/second moment arithmetic, complete stop
maxima and per-fraction dominance checks. Two separate eight-objective
conditional profiles: do not optimize over the assumed spin fraction.
No complete-system ranking, actual capacity, retention, mount, fastening,
life, thermal, cost or fit conclusion. All upstream designs retained;
no fixed mass exclusion or physical release. All physical gates OPEN.

Next resolve the positive load path and housing anchorage, including
monolithic/keyed alternatives to the friction-only face hypothesis,
and actual ring/seal seat geometry, preload/thermal expansion, coupling,
verified mass ownership, assembled stiffness/TCP and full cost.

## Continuous-material output stock alternative (PR #103 follow-up)

Pin the independent supported allocation extrema and scalar counts for
both effective bearing spin hypotheses. Retain all upstream fronts.

Investigate elimination of the two nominal annular face connections and
the wheel/extension bore interface by treating the existing output
stock volumes as one continuous material. Five disjoint allocation
rows: rotor_extension, additional_fore_adapter_extension, fore_bridge
(with existing pocket subtraction), positive_fore_extension, and
spur_wheel_blank. Preserve their geometry and centroids; substitute
density and centroidal inertia consistently. Terminal, bridge and
positive extension nominal face areas remain pi(ro²-ri²); wheel and
extension share nominal cylindrical surface 2*pi*ro*b. No material
overlap addition, no assumed friction preload. Existing bearing seat,
retention, pad/tube and other joints remain unresolved. This is not a
CAD solid union or a manufacturable one-piece gear specification.

Two assumed homogeneous material scenarios: steel (7850 kg/m³,
E210 GPa, nu=.30) and aluminum (2810 kg/m³, E70 GPa, nu=.33).
432 output geometries x 2 materials = 864 cases. Recompute 165888
canonical stop boxes with changed fore mass/COM/I, record transmitted
torque maximum and witness. Use the gap22 offset allocation as a
reference; distal planar load independent of upper-only support stock.
Link all eight supported allocation sensitivities per output/material
(6912 references) with arithmetic mass substitution; no supported
full dynamics or common-system rerank from these partial results.

Nominal full transverse mesh force at wheel center and transmitted
torsion are applied to tube sections at terminal start and bridge far
face for illustrative bending/torsion/von Mises diagnostics, not actual
stress bounds (no bearing or bridge load sharing, concentration,
out-of-plane dynamics, actual material grade or fatigue). Series pure
torsion of terminal and extension tube lengths only gives GJ/L;
bridge and wheel compliance omitted. Mixed elastic Hertz line-contact
reference uses the steel pinion and assumed output material constants,
not real tooth wear or strength. Aluminum gear feasibility is OPEN.
Separate six-objective fronts for each material; lower Hertz pressure
alone is not a material-selection criterion.

Independent mass moments, section arithmetic, canonical stop maxima,
all links and dominance regression. No actual machining, heat treatment,
fillets, tool access, bearing seat or mount validation, assembled stiffness,
complete cost or physical qualification. Preserve all candidates; no
fixed mass cutoff or hardware release. All physical gates OPEN.

## Hybrid aluminum carrier and steel wheel with split axial dowels (PR #104 follow-up)

Pin independent #104 per-material stock/load/section/stiffness/Hertz
extrema. Retain both homogeneous material alternatives. Explore a
continuous aluminum terminal/bridge/extension hypothesis and separate
steel toothed wheel; the carrier itself still requires a manufacturable
solid and assembly route. At their shared cylindrical radius R (20.5/23
mm), drill nominal axial split holes centered on the interface, with
flush solid steel dowels spanning the 6/10 mm full wheel width. Diameter
2/3 mm, count 4/6, equally spaced. All holes lie within the 2.5 mm carrier
wall and 2 mm full-width wheel hub radial band; no outer envelope change.
The remaining radial ligaments are only 1.5/1.0 mm on the carrier and
1.0/0.5 mm on the wheel hub. Positive nominal ligament is not adequate
edge distance or breakout capacity. No claim that split drilling,
hole location tolerance, fit, assembly, retention, thermal cycling or
backlash requirements can be achieved.

Compute the intersection area and origin polar area moment of the
pin disk with the carrier disk by radial quadrature with endpoint
transformation, and the complementary steel wheel hole by exact
disk area/moment subtraction. Subtract both hole volumes and moments,
then add symmetric full steel dowels. Center remains the elbow axis.
Independent Cartesian quadrature and analytic circle overlap area tests.
No mass double count. Recompute fore mass/COM/I and distal stop torque;
432 web cases x four pin configurations = 1728 candidates, 331776 stop
boxes, 13824 linked support arithmetic mass references. Full supported
motion and drive demand have not been recomputed.

Under full transmitted torque T and zero friction credit, ideal
tangential force per engaged pin is 1000*T/(R*k) N for k=n or k=1.
Nominal longitudinal shear reference F/(d*b) and projected half-pin
bearing reference F/(d*b/2) are sensitivities, NOT conventional pin
double-shear formulas or contact/strength bounds. No actual load
sharing, fatigue, edge failure, joint stiffness, preload, axial load
or combined wrench capacity. Steel-steel Hertz diagnostic retained.
Six objective local profile compares fore stock, distal torque, Hertz,
equal/single-pin nominal bearing references and minimum ligament;
no inferred hardware eligibility. Retain all original candidates.
All actual capacity, fit, full cost, BOM and physical gates OPEN.
