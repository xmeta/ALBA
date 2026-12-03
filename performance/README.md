# Issue #106: performance baseline and profiling

## Status and non-goals

Phase 0 instrumentation PR. No physical model, objective, candidate,
condition, qualification gate, or numerical tolerance changes.
All existing tests and report-generation commands from merged #105
remain present. The full packaging job remains the required path;
no cross-HEAD cache, DAG skipping, Rust kernel or 100k performance
claim in this phase. Do not close #106 from a smoke test.

## Historical observations

`baselines/2026-12-03-packaging-log.json` records all observable
command/action group timestamps from two real Actions job logs:

| HEAD | run | status | log span | groups |
|---|---|---|---:|---:|
| f01ac925 | 47024837577 | cancelled | 1201.284 s | 154 |
| 8b8215e6 | 47028266133 | success | 1104.426 s | 144 |

The former stopped at the 20-minute limit; the latter completed
with 119,841,742 compressed uploaded bytes. The upload action started
at 03:49:23.4316534Z and confirmed success at 03:49:36.5563708Z
(13.125 s including action setup/compression/transfer).
Both used Python 3.11.18; the successful run installed NumPy 2.4.6.
Different runner image revisions/hosts; no controlled repetition,
CPU/RSS, hardware or OS-cache metadata in the old logs.
Step-start intervals include runner overhead; the last successful
interval is intentionally null, and the cancelled final interval is
truncated at the recorded cancellation timestamp. Do not subtract these job spans as a controlled speedup.
The stored intervals use exact integer nanosecond subtraction before conversion
into seconds; the table rounds to milliseconds.

Reproduce the committed snapshot using the original job logs (GitHub CLI
requires authenticated access to the private repository):

```sh
gh api repos/xmeta/ALBA/actions/jobs/143975094830/logs > /tmp/alba-cancelled.log
gh api repos/xmeta/ALBA/actions/jobs/143986484464/logs > /tmp/alba-successful.log
python performance/regenerate_baseline.py /tmp/alba-cancelled.log /tmp/alba-successful.log --check
python performance/test_historical_baseline.py
```

Omit `--check` to regenerate the snapshot. Tests independently verify every
stored interval, terminal/cancellation convention, log span and README totals.
The first cancelled-run interval is 0.7518389 s, from the exact recorded
UTC timestamps (not a rounded timestamp or a truncated date string).

Top successful-run bottlenecks (seconds between step starts):

- supported_spur_allocation 146.118
- verify_evidence --publish-derived 113.676
- evidence_mass_tip 46.649
- shoulder_ownership 42.710
- pocket_section_trade 40.481
- positive_offset_spur 39.816
- distal_stock_lightening 38.108
- test_drive_intake_traces 36.686
- lightweight_subset 35.206

## Step instrumentation

The packaging job's explicit custom shell wraps each run script in
`performance/profile_step.py step {0}`. The wrapper invokes the same
fail-fast Bash semantics (no profile, -e, pipefail), streams the output
and preserves nonzero exit status. GNU time records user/system CPU
seconds and maximum single-process RSS (KiB), not simultaneous
aggregate tree memory. Python perf_counter measures elapsed wall time.
Record changes to artifact-input filenames and sizes observed via
size/mtime metadata; these are NOT content hashes or cache validation.
No secret environment dump. Environment records exact checkout SHA,
PR head where applicable, OS, CPU, CPU affinity, versions, installed
Python dependencies and selected thread settings after install.
Upload timing and compressed size are still obtained from Actions
logs (the upload action is not a shell step). Inventory is uncompressed
input bytes excluding the profiling metadata. Failed steps log their
exit codes but normal successful artifact upload is not guaranteed
on failure or cancellation. No claims of complete CPU/RSS data for
historical runs or action upload.

On Linux or WSL with GNU time, reproduce a command from repository root:

```sh
python performance/profile_step.py environment
printf '%s\n' 'python cad/supported_spur_allocation.py --report results/cad_supported_spur_allocation.json' > /tmp/alba-step.sh
python performance/profile_step.py step /tmp/alba-step.sh
python performance/profile_step.py inventory
```

Prerequisite: all report inputs generated in workflow order. Do not
reuse stale reports as evidence. Logs append to results/performance/
steps.jsonl; use a new --output-dir for each independent local run.
The CI artifact contains environment.json, steps.jsonl, inventory.json,
and a small benchmark smoke report. The smoke is not an acceptance
benchmark.

## Repeatable Pareto benchmark

From repository root after installing simulation/requirements.txt:

```sh
python performance/benchmark_pareto.py --sizes 1728 3456 --dimensions 6 8 11 --repetitions 3 --report results/performance/pareto-random.json
python performance/benchmark_pareto.py --sizes 1728 --dimensions 6 --shape dense --repetitions 3 --report results/performance/pareto-dense.json
python performance/benchmark_pareto.py --sizes 1728 --dimensions 8 --shape front --repetitions 3 --report results/performance/pareto-front.json
python performance/benchmark_pareto.py --suite actual --repetitions 3 --report results/performance/pareto-actual.json
```

Actual suite requires the complete generated supported, monolithic and
hybrid reports. It keeps each actual profile separate, including two
1728-member bearing spin profiles (3456 total), checks each backend
against stored full witness digest, then checks across repetitions.
Synthetic 3456 is only a kernel benchmark. Fresh subprocess per trial,
alternating order; same fixture SHA and exact full witness hash.
Record raw wall/CPU/RSS/output bytes, serialization and hashing time,
min/median/max, CPU/OS/dependency metadata. OS filesystem cache is
uncontrolled, so this is process-cold, not a controlled filesystem-cold
test. For same-host cold/warm evidence, explicitly record the cache
policy and repeat with fixed CPU affinity and thread settings.
The full witness output can grow quadratically; cap fixture size at
3456 until a separately specified front-only/streaming audit path exists.
No 100k full witness claim. Large scalar runs are opt-in, not ordinary PR
work. For all report-kernel repeated timing, repeat the same individual
profiled command with identical generated input bytes, SHA and environment;
hash/JSON isolation beyond Pareto still pending.

## Migration sequence based on observed hotspots

1. Phase 0: obtain repeatable CI/local profiles and fixed-input real
   benchmark results; compare CPU, RSS, output bytes, runner minutes
   and critical-path wall time separately.
2. Phase 1: verify fore-only equivalence keys for #104/#105, preserving
   every ID/witness and exact operation ordering; then supported
   cycle/stop preparation sharing. Measure, do not infer speedup.
   Define content-addressed cache and dependency DAG with complete
   source/input/version/date keys, atomic publish, fail-closed fallback.
3. Phase 2: retain exact Python oracle, add bounded-memory Rust
   front-only mode and independent full-audit mode; benchmark 100k
   fronts including all-front adversarial inputs and dense output.
4. Phase 3: migrate measured expensive numeric kernels in small units,
   compare all results and witness identities with Python; deterministic
   one/multiple thread output and old evidence compatibility.
5. Phase 4: dependency-aware CI and full local/periodic regeneration
   path. No skip based on an incomplete dependency graph.

Targets (PR <=60 s, full <=300 s, kernel >=10x, 100k) remain OPEN.
Historical CI evidence shows the full job still takes 18m24s.
No performance acceptance box is marked complete merely because
instrumentation exists.

## Phase 1: exact in-process stop equivalence

For monolithic_output_reference and hybrid_split_dowel, build immutable
stop plans from the validated canonical boxes. Group only identical
typed physical inputs (payload, both speed and acceleration bounds).
Float keys use IEEE-754 bytes including signed zero; integers are not
converted to float. Restore each original payload, setting, pose and
ray occurrence in original order. No condition is removed. The scalar
oracle keeps an independent ungrouped snapshot of all box inputs.

Reuse distal q2 by algorithm version, exact L1, L2, tool mass, fore
mass/COM/centroidal inertia and the ordered physical stop groups.
Upper coefficients, shoulder moment and motor/rotor terms are computed
per candidate, using the original scalar operation order. No equivalence
is inferred from motor name, candidate category or rounded masses.
There is no disk cache, persistent trust, cross-process sharing or
approximate key. The instance is reset for each report. This version
does not cache normal trajectories or other report stages.

Migration CI explicitly requests --verify-stop-reuse for both reports.
Compare every reconstructed row, in order, by exact JSON encoding with
the unchanged spur_elbow_reference.stop scalar oracle on the original
ungrouped inputs. 864 + 1728 candidates, 165888 + 331776 = 497664
logical rows audited; unchanged report schema, digest inputs, existing
fronts, IDs, stop maxima and all previous tests. The audit itself adds
runtime; it is not a benchmark of optimized production wall time.
Performance sidecars in results/performance record candidate calls,
logical rows, physical evaluations, fore cache hits/misses and fore
kernel evaluations, optimized/scalar kernel wall separately. These
times exclude audit JSON equality comparison, report serialization,
process startup, model construction and other report logic.

Reproduce (after generating all prerequisite evidence in workflow order):

```sh
python cad/monolithic_output_reference.py --report /tmp/mono-scalar.json --no-stop-reuse --stop-profile /tmp/mono-scalar-profile.json
python cad/monolithic_output_reference.py --report /tmp/mono-reuse.json --stop-profile /tmp/mono-reuse-profile.json
cmp /tmp/mono-scalar.json /tmp/mono-reuse.json
python cad/hybrid_split_dowel.py --report /tmp/hybrid-scalar.json --no-stop-reuse --stop-profile /tmp/hybrid-scalar-profile.json
python cad/hybrid_split_dowel.py --report /tmp/hybrid-reuse.json --stop-profile /tmp/hybrid-reuse-profile.json
cmp /tmp/hybrid-scalar.json /tmp/hybrid-reuse.json
```

Both hybrid commands read the same monolithic prerequisite from results/.
To reproduce timing, run each command through profile_step.py, repeat
at least three times alternating order, hold the input files fixed,
record their SHA-256 and environment, compare full output bytes, and
report median/min/max. The scalar fallback is available without
sharing, not a new physical model. Actual observed distinct groups
and speedup are pending full CI; independent review group counts
are hypotheses, not asserted exact-bit cache hit rates. Full repeated
baseline and after wall/CPU/RSS benchmarks remain pending.

Next: extend exact equivalence only after measured audit evidence,
particularly supported_spur_allocation normal cycle and common
mechanical kernels. Then content-addressed validated cache, dependency
DAG and Rust stages. #106 remains OPEN; no performance acceptance
target or physical gate changed.

## Phase 1: shared signed-cycle trajectory kernel

PR #108 passed both CI and full 497664-row stop audit. The optimized
`physical_stop_evaluations` counter excludes the separate audited
scalar rows; do not interpret it as total audit-mode computation.
In #108 successful packaging job 144053276061 (run 47048238299),
the profiled supported_spur_allocation report took 107.897 s wall,
107.52 s user, 0.66 s system, peak single-process RSS 580228 KiB.
The audited monolithic and hybrid reports took 6.571 and 9.176 s
respectively. These are individual observed runs, not controlled
baseline/after speedups; exact stop group counters are in the
performance artifact, not inferred from the job timing.

This PR targets supported_spur_allocation's repeated signed torque
computations. Eight report-local tracks() trajectories have read-only
q/w/a arrays. Precompute the two coupling geometry/acceleration
arrays, cosines and relative velocity once using exactly the same
NumPy operations as signed(). Per candidate, use the full typed
physical model key (L1/L2/tool mass, upper and fore mass/COM/I,
balancer fraction) and payload coefficient lookup. Use identical
arithmetic association, dtype and drag/compensation calculation.
The track key uses object identity only within the live report-owned
immutable prepared arrays; never persist it or reuse it across reports.
No cached data across candidate models.

The normal evaluator requests 72 torque arrays; the common mechanical
evaluator requests 24 matched arrays already computed by normal.
Retain only those 24 arrays for one candidate, pop upon reuse, and
reject unconsumed arrays after common evaluation. All other normal,
transmission-loss, rotor correction, integration, common work,
stop, witnesses, digest and rank operations stay unchanged. Other
callers of normal()/evaluate() retain the original signed() default.
Expected 3456 x 96 = 331776 requests, 248832 computations and 82944
matched reuse hits. These counts are not a measured wall-time speedup.
Migration CI compares every returned array with original signed()
dtype, shape and raw bytes, including reused arrays. Retain previous
full regressions; add exact normal report/signed-array and input
scope/key tests plus actual profile coverage check. No audit of actual
physical capacity or measured actuator behavior is implied.

After prerequisite evidence generation, compare whole reports:
```sh
python cad/supported_spur_allocation.py --report /tmp/supported-scalar.json --no-cycle-reuse
python cad/supported_spur_allocation.py --report /tmp/supported-shared.json --cycle-profile /tmp/supported-shared-profile.json
cmp /tmp/supported-scalar.json /tmp/supported-shared.json
```
For migration CI, --verify-cycle-reuse adds scalar evaluation of all
requests and byte comparisons; profile times separately record
optimized and scalar signed() request time, excluding byte comparison
and other calculations. The audit mode is not an optimized wall
benchmark. Use identical input hashes and fixed environment, alternate
at least three full report trials for controlled production comparison.
The real-data repeated benchmark and all performance targets remain
OPEN. No persistent cache/DAG or Rust migration yet.

## Phase 1: validated local content-addressed storage

PR #109 passed the full torque-array audit in job 144060951411
(run 47050499700): 331776 requests, 248832 computations, 82944
matched hits, 331776 audited requests. Observed optimized signed
request time 13.213388745 s versus scalar oracle 44.059504583 s,
about 3.33x for that measured portion only. Preparation, array byte
comparison, other report operations and complete wall time are
excluded. This is a single audit-mode observation, not controlled
production repeats. PreparedCycles relies on the report-owned
unmodified NumPy arrays; its read-only flag is not a security
boundary against mutable aliases.

This PR adds content_cache.py, a local single-output storage primitive.
The versioned SHA-256 identity includes node, algorithm version,
output schema, source/input byte hashes, upstream dependency keys,
environment hash, typed JSON numerical settings and explicit
UTC as-of date (null only for date-independent computations).
The caller must provide the entire dependency closure and appropriate
environment identity; no automatic completeness proof exists yet.
No mtime or approximate numeric equivalence key.
All key strings (including map names and nested settings) must consist
of Unicode scalar values; literal surrogate code points are rejected.
No Unicode normalization is applied.

One binary blob stores magic, bounded manifest length, version,
key, payload byte length, SHA-256 and exact payload. The read path
checks every field and rejects truncation/trailing bytes, corruption,
wrong key or unsupported version. An independent validator must
explicitly return True on both hit and generated content; a rejected
hit regenerates, a rejected generation propagates. Generation and
validation failure do not publish a new entry. A same-directory staged
file, flush/fsync and os.replace publish complete contents atomically.
Excessive JSON nesting in the bounded manifest is classified as
invalid storage at the parser boundary, triggering regeneration.
Validator ValueError (or a return value other than True) rejects a hit;
other validator exceptions, including I/O and recursion errors,
propagate instead of being mistaken for a storage miss. Generator
exceptions also propagate without publishing a new entry.
Concurrent writers may redundantly generate and replace complete
validated objects; no single-flight guarantee or directory power-loss
durability claim. An absent entry is a normal miss. Single-output
materialization is atomic; multi-output generation transactions are
not implemented. -- or API reuse=False -- bypasses both cache read
and write; the generator and validator still execute.

SHA-256 is integrity, not authentication. Use a trusted local directory;
no reuse of untrusted PR-produced cache in privileged workflows.
A self-consistent forged blob is not proof of correct computation.
Cache acceptance requires actual semantic validation in future nodes.
This primitive does not discover dependencies, establish provenance,
provide storage quotas/eviction, or permit any physical qualification.
Payload size is capped at 256 MiB. Local disk permissions and trusted
callers are assumed; no sandbox or hostile symlink protection.

Run storage regressions:
```sh
python performance/test_content_cache.py
```

After the monolithic report generation, full scalar stop audit and
existing report regression, run:
```sh
python performance/cache_transport_pilot.py --report results/performance/cache-transport-pilot.json
```

This qualification pilot stores and restores the freshly computed
864-candidate material report in a temporary cache. It uses the fresh
report SHA-256 as an independent byte oracle and checks report schema,
population and OPEN gate fields. Exercise cold generation, warm hit,
corrupt-entry regeneration and disabled-cache generation; materialize
the exact original report bytes in isolation. Record key components,
events and transport time. All actual analyses still execute. The
pilot deliberately includes the fresh output SHA in its key and
validator: it cannot accelerate report computation and must NOT be
promoted to a cross-HEAD acceptance mechanism. CI adds this transport
test and failure-injection regressions, no report or test removed.

Next define the explicit dependency DAG and complete source/environment
closure per node, independent validation without regenerating the entire
output, trusted cache origin policy, atomic multi-output manifests and
cold/warm/full-regeneration equivalence. Only after these are verified
enable incremental report execution. Rust and 100k front-only remain
pending; all #106 targets remain open. No fixed mass cutoff or physical
gate change.

## Phase 1: declared report dependency planning (shadow mode)

PR #110 accepted after the three cache review corrections and both
CI successes. In job 144073528115, the fresh monolithic report
transport pilot exercised a 9,425,659-byte payload: generated, hit,
generated (corruption), generated (disabled), three generation calls.
No calculation was skipped.

`report_dag.json` declares 12 report nodes, 18 internal report
edges and 13 distinct external inputs. The graph covers the spur
branch from spur_elbow_reference through hybrid_split_dowel,
integrated procurement and two date-sensitive intake nodes.
Earlier upstream reports remain external boundary inputs; their
generation and all other workflows/tests remain mandatory.
The test compares direct CLI file inputs with the actual Python AST
and each declared report command/output and dependency order with
cad-screen.yml. This detects stale direct CLI declarations, NOT
transitive imports or dynamically resolved artifact references.

`report_dag.py` validates unique IDs/outputs, path safety, explicit
generated-input edges, known dependencies, acyclicity, strict date
flags and deterministic topological order. Known input changes or
changes to a declared output mark its consumers (and owner for
output changes), then propagate through all downstream edges.
Any code change (including declared script paths), unknown path,
missing/incomplete Git history or dirty worktree falls back to all
nodes. No claimed source closure. Git committed delta uses full base
SHA and --no-renames so both paths of renames are represented.
The checkout depth is two for shadow planning; unavailable bases
remain a safe full fallback. All consumers of unresolved external generated reports (any external
results/ input) are always affected, and this reason propagates to
downstream nodes. A known input change is not enough to prove the
boundary's generator unaffected. In particular nominal.toml changes
must affect integrated_procurement through its external evidence_mass_tip
and direct_drive_reference inputs. The current partial graph therefore
marks all twelve nodes affected even with an empty complete change set.
Selective impact in a closed synthetic fixture remains regression-tested;
no claim of complete real dependency closure. Both date-sensitive intake nodes are
always affected until their dynamically referenced artifacts are
enumerated; changed or unknown UTC date also explicitly invalidates
them. Current date in a plan is a planning reference, not proof of
the exact as-of date used in generated reports.

Run from a clean repository:
```sh
python performance/test_report_dag.py
python performance/report_dag.py --base "$(git rev-parse HEAD^)" --report results/performance/dag-plan.json
python performance/report_dag.py --changed bom/spur_support_catalogue.json --complete-change-set --as-of 2026-12-03 --previous-date 2026-12-03 --report /tmp/alba-impact-example.json
```
Manual --complete-change-set is an assertion by the caller, not
proof that all changes were captured. The example records the direct support-catalogue change and downstream
propagation, but all twelve nodes remain affected because the external
boundaries/dynamic intake dependencies are unresolved. Unknown paths
also force full fallback. After full analysis:
```sh
python performance/report_dag.py --base "$(git rev-parse HEAD^)" --inventory --prior-plan results/performance/dag-plan.json --report results/performance/dag-inventory.json
```
The inventory hashes each declared script, external input and
generated report from disk; it is a record of observed bytes, not a
freshness/authentication proof or a complete cache key. Missing
or escaping paths fail inventory. The start plan records the exact graph byte SHA-256, actual checkout HEAD,
requested base SHA (not necessarily available), GitHub run ID/attempt/job
and PR head if present. The ending inventory checks this context against
the saved plan and records its exact SHA-256. Mismatched graph, commit,
base or execution metadata reject the binding. Inventory's UTC timestamp
is observational, not a report as-of date. Standalone --inventory without
--prior-plan is unbound and must not be confused with paired CI evidence.
This provides correlation, not cryptographic provenance or freshness.
CI publishes plan before report generation and bound inventory after full tests. The starting plan is shadow evidence:
execution_authorized=false and full_workflow_required=true.
No test or calculation is skipped based on an unaffected label.

Next: enumerate the remaining workflow and source/import/runtime
dependencies, resolve dynamic artifacts and date inputs, add trusted
provenance and independent semantic validators, atomic generation
manifests, and verify full/cold/warm equivalence before enabling any
incremental execution. Continue Rust/100k and measured CI work.
#106 remains OPEN, as do all physical gates.

## Phase 1: upstream DAG expansion

PR #111 accepted after fixing unresolved generated-boundary invalidation
and plan/inventory binding; both CI passed. The previous 12-node scope
described above is historical. This revision adds 39 nodes covering
stock handoff, forearm and stop studies, shoulder and support structure,
mass allocation, topology, tendon/direct drive, and comparison fronts.

| Measure | Previous | Current |
|---|---:|---:|
| Declared report nodes | 12 | 51 |
| Internal report edges | 18 | 163 |
| Distinct external inputs | 13 | 19 |
| Unresolved generated reports | 7 | 6 |

The six remaining generated-input boundaries are:

- results/cad_cross_roller_handoff.json
- results/cad_domestic_axial_trade.json
- results/cad_elbow_bearing_reactions.json
- results/cad_elbow_distal_loads.json
- results/cad_elbow_web_relocation.json
- results/cad_integrated_elbow.json

These are not immutable raw inputs. Cross-roller loads additional
evidence through a directory argument; domestic axial trade regenerates
bearing evidence and uses a report/manifest pair. Legacy evidence
publication/verification combines multiple generated reports and
tracked inputs. Keep their consumers conservatively affected until
the producer and complete dependencies are represented. The plan and
inventory now explicitly list each remaining generated boundary and
its direct consumers. The other non-declared commands (including
trace gzip/manifest and SCAD producers, and domestic belt screen with
implicit inputs) remain mandatory.

The regression checks every declared direct CLI input (both load(...)
and a.evidence_dir / literal forms, plus ROOT / literal paths), output
and workflow ordering. It also checks the exact simple-report command
coverage and exceptions. The nominal.toml to integrated_procurement
dependency now has explicit evidence_mass_tip and direct_drive_reference
edges rather than an unresolved boundary for these two reports.
All 51 nodes still require evaluation under conservative boundary
propagation, even with an empty committed delta. This is a deliberate
shadow planning expansion, not CI acceleration. All existing audit and
test commands remain intact. The graph is not a proof of source-import,
implicit file, dynamic artifact or environment closure.

The plan has execution_authorized=false/full_workflow_required=true;
the ending inventory has dependency_closure_proven=false and
cache_acceptance_authorized=false. Neither enables reuse or skipping.
Next, model the six unresolved producer boundaries and their manifest/
multi-output lineage, then enforce complete source/runtime closure and
independent cached-output validation. Rust work and controlled
production benchmark targets remain open. All physical gates OPEN.

## Phase 1: multi-output evidence verification gate (DAG v2)

PR #112 accepted after latest independent review and both CI successes.
This revision connects the six formerly unresolved generated-input
boundaries to actual producers or a tracked-evidence verification gate.

| Measure | Previous | Current |
|---|---:|---:|
| Declared execution nodes | 51 | 54 |
| Internal dependency edges | 163 | 201 |
| Generated output paths | 51 | 77 |
| Tracked inputs with an explicit verification gate | 0 | 15 |
| Unresolved external generated-input paths in this declared graph | 6 | 0 |

The `verify_evidence --publish-derived` node owns the 24 published
report/manifest paths from DERIVED_OUTPUTS. It also verifies the 15
tracked files in FILES against fresh regeneration, but does **not**
own those tracked files as generated outputs: it verifies their use
by consumers. In particular cad_integrated_elbow.json remains a
tracked input, not a newly published report. Both the generated path
owner and tracked verification gate are unique, nonoverlapping maps.
Consumers of a multi-output or tracked verification gate must declare
the exact dependency-input paths; a dependency edge alone is
insufficient. All registered generated inputs must have a matching
provider edge. Changes to any verified input or generated output
invalidate the associated gate/producer and downstream nodes.

The other new nodes are domestic_axial_trade (which consumes bearing
report and manifest and regenerates bearing evidence) and
cross_roller_handoff (which loads pinned evidence through its directory
argument). They have explicit known indirect input paths and always-run
reasons. The verification gate also always runs: its complete source,
implicit input and runtime closure is not yet established. The two
date-sensitive intake nodes remain always affected. Thus all 54 nodes
remain affected even with an empty committed delta. Zero unresolved
*declared generated path* boundaries is not a complete dependency
closure proof. The group is a planning unit only; it is not an atomic
multi-output cache publication transaction.

Tests check all 54 node positions and 201 edges against the actual
workflow, the published and tracked-verified file populations against
the actual verify_evidence.py literals, multi-output ownership, exact
consumer paths, tracked-input versus output separation, missing output
inventory and transitive invalidation. Direct CLI AST checks remain
for ordinary nodes, with explicit exceptions for the three special
nodes and their indirect inputs. The existing workflow-coverage check
still has limited syntax support; a full command/output coverage
ledger using a structured workflow parser is a separate remaining task.
All existing commands and validation steps remain mandatory. No
changes to physical models, reports, tolerances or qualification gates.

Next: establish full command coverage, complete implicit source/runtime
closure, semantic cached-output validation and atomic multi-output
publication. Only then qualify actual incremental execution using
full/cold/warm equivalence. Rust and controlled performance targets
remain OPEN. Both plan and inventory continue to deny execution/cache
acceptance authority.

## Phase 1: focused common-envelope shadow reuse experiment

PR #113 accepted and merged ec0b0ae after independent review and both
CI successes. Per the current #106 priority, narrow the experiment to
remote_common_envelope.py, not full-graph incremental execution.

The original verification regenerates the common envelope from tracked
and fresh parent evidence, compares both complete report and manifest,
and publishes the tracked-parent result. Existing test_remote_common_envelope
also independently reconstructs its 48 cases, 2592 scenario rows and
7776 stop projections. All original commands remain mandatory.

The shadow experiment enumerates 24 local source files (20 CAD modules,
simulation/alba2_model.py, optimization/evidence_contract.py, and the
two pilot/CAS files) and eight input paths. The five pinned report inputs
are system_trade, lightweight_elbow, fork_elbow, moment_elbow and
integrated_elbow. The nominal config, belt catalogue config (conservative),
and requirements file are also hashed. The transitive local import AST
check validates the declared module set. In the actual call graph,
distal, bearing and inertia/drag reports are regenerated in memory;
their published JSON is NOT the input to this CLI. The final common
report/manifest are deliberately excluded from the input key.
The tracked-parent scope is fixed; temporary regenerated-parent runs
are not reused. Date-sensitive procurement stays outside the pilot.

The key includes all declared source/input bytes, algorithm/output
version, numerical settings and an environment fingerprint (Python
executable hash/version, NumPy version/build configuration, installed
package versions, OS/libc, CPU characteristics, affinity and selected
thread/loader settings). Checkout SHA is recorded separately, not
included in the key. This is not a complete fingerprint of native
libraries, OS or implicit environment inputs. Dynamic dependencies or
unobserved native reads remain a limitation, not an acceptance proof.

After the unchanged full workflow tests, run:
```sh
python performance/test_common_envelope_shadow.py
python performance/common_envelope_shadow.py --report results/performance/common-envelope-shadow.json
```

A fresh subprocess runs the unchanged original CLI with the same
tracked inputs, with a private pycache prefix and no bytecode writes.
Python audit hooks observe repository open paths and imported module
files. Unknown observations disable the shadow cache candidate.
Source/input/environment identity is checked before and after.
Compare both original CLI output files byte-for-byte against the
already published full verification outputs, including canonical
manifest digest, all populations and OPEN/authorization fields.
The pair is packed into a single CAS payload and stored and restored
within a temporary directory; cache validation uses the independently
published fresh bytes, NOT the input key. This is a same-run transport
trial with an output-independent input key, not yet proof that a prior
revision can be reused without regeneration. No persistent CI cache
or production skip is enabled. The measured generation wall includes
subprocess startup/imports and serialization, and cache-operation wall
includes fresh-output equality and validation; generation takes place
before cold storage. Neither measure is a controlled speedup claim.
The existing verification node's full runtime is separately profiled.

Regression checks transitive local imports and synthetic byte mutations
of upstream reports, source, numerical/environment settings and
irrelevant outputs/docs. Actual second revision, negative observed
dependency tests, independent semantic acceptance without a fresh
oracle, controlled alternating >=3 trials, full-CI wall/runner-minutes,
native runtime closure and actual production skip remain pending.
Do not mark the four common-envelope acceptance boxes complete yet.

## Phase 1: repeated common-envelope shadow trials (v2)

PR #114 was accepted and merged at afcd4ee after both CI successes.
Packaging job 144147301853 (run 47076008043) reported independent
regeneration wall 18.352816933 s, no undeclared observed repository
paths, and a same-run candidate hit. That was a single observational
trial, not a cross-revision cache or production speedup.

V2 repeats the original CLI in three separate subprocesses and
measures three warm CAS restores, paired in R/W, W/R, R/W order.
The mandatory full workflow still executes first. The first fresh
regeneration seeds the temporary cache; cold publication is measured
separately. Each regeneration must match both independently published
report/manifest bytes and the existing population, digest and OPEN
gate checks. Every restore checks those same independent fresh bytes.
No physical numerical calculation or existing test is removed.

Each worker records its own environment fingerprint before computation;
compare it to the controller's, and check controller input/environment
identity after every trial. On Linux, hash file-backed absolute paths
observed in /proc/self/maps after the CLI (including loaded native
libraries). Missing/deleted mapped files, unsupported inventory,
worker environment mismatches, changing native inventories, or
undeclared observed repository dependencies block the reuse candidate.
The native observations are compared across workers and recorded as
evidence; they are NOT a complete transitive native identity in the
input key. Python audit starts after worker environment inspection;
startup and native reads remain incompletely observed. There is no
hostile-process sandbox or proof of environment completeness.

Record each original CLI wall time (with read observation), entire
instrumented subprocess wall including environment/native inventory,
and warm cache-operation wall including full byte/semantic validation.
Report count/min/median/max/range for each class. The R/W pairs share
an execution environment and fixed inputs, but OS caches are not
flushed or randomized. The warm timings depend on the independently
generated oracle already existing; do not extrapolate them to
production reuse speedup. Cold publication and missing/corrupt
recovery timings are distinct events, not warm trial samples.
If any later worker is disqualified, no earlier hit is promoted
to a verified reuse candidate. No cross-run cache or reuse authority.

Unit tests inject unknown repository observations, environment mismatch,
and unavailable native inventory; this is classifier regression, not
proof that every actual filesystem read is intercepted. Actual missing
and corrupt temporary cache blobs are regenerated from the independent
fresh bytes. CI's existing full step profiler separately records wall
time of this entire experiment. GitHub event SHA is recorded from
GITHUB_SHA, not asserted to be a separately verified checkout HEAD;
the existing paired DAG inventory records actual checkout identity.

Remaining: execute and verify latest CI, real different-revision
equivalence/invalidation, complete native/external input identity,
cheap independent semantic validation without a newly generated oracle,
and controlled full-CI/runner-minute comparisons before any production
step skip. The current experiment deliberately keeps all full checks
and does not close the composite common-envelope acceptance criteria.

## Phase 1: identity guards for repeated common-envelope trials (v3)

PR #115 accepted and merged a8c2f30 after both CI successes.
Packaging job 144282278477 (run 47114655328) observed the following
instrumented full regeneration and validated warm transport wall times:

| Trial | Regeneration (s) | Warm restore (s) |
|---|---:|---:|
| 1 | 18.929928021 | 0.811579347 |
| 2 | 16.967108398 | 0.838296467 |
| 3 | 16.800043526 | 0.826491633 |
| Median | 16.967108398 | 0.826491633 |
| Range | 2.129884495 | 0.026717120 |

No observed undeclared dependencies or reuse blockers. The median
ratio is about 20.53x for these measured portions only. Warm
transport still uses an already independently regenerated byte
oracle, and missing/corrupt recovery republishes already available
fresh bytes; neither is evidence of avoiding the original full
computation. The original validation and full CI continue.

Address two nonblocking review findings before further qualification.
Every fresh regeneration and cache operation (including publication
and recovery) is surrounded by declared input/environment and
published reference byte checks. Repeat the checks at final eligibility
and immediately before report publication. Reject changes rather than
present an eligible result. Keep identity checks outside the measured
intervals; these checks have their own real overhead in total job time.

For Linux mapped files, parse the device major/minor (hexadecimal) and
inode (decimal) from /proc/self/maps. Match the actual path stat and
opened descriptor against the mapped identity, require a regular
file, and hash that same descriptor. Compare descriptor metadata
(device, inode, mode, size, modification and change nanoseconds)
before/after hashing and against the path after hashing. Reject
deleted, ambiguous, missing, malformed, replaced or changed mapped
files. Preserve each observed path and record its identity and hash.
Compare the entire inventory across workers as before. Tests use
real temporary file replacement (identical bytes but different inode),
missing/deleted/ambiguous records, replacement between stat and open,
and input/reference/environment drift at trial and publication checks.

This detects the specified observed identity races, not arbitrary
transient mutations that revert before checks, all native filesystem
reads, or the original mapped memory contents. Native observation is
still not a complete input key or cross-host cache identity. No
execution skipping or persistent cross-run acceptance is introduced.
Actual different-revision runtime validation, independent low-cost
semantic validation, full CI performance, and all remaining #106
composite criteria still require evidence.

## Phase 1: two-real-revision common-envelope shadow trial

PR #116 accepted and merged a813c8d after both CI successes.
Packaging job 144297920214 (run 47119077740) reported regeneration
15.303424801/13.940194027/13.933505294 s and validated warm transport
0.711284792/0.738482015/0.725700931 s (medians 13.940194027 s and
0.725700931 s). No observed undeclared dependencies or blockers.
The measured ratio is not a production CI speedup, and the independent
fresh comparison oracle still exists in those same-revision timings.
Different runner conditions preclude a controlled #115/#116 comparison.

The new optional Common envelope revision trial workflow is separate
from the mandatory Numerical verification and Packaging screen.
Both historical revisions are pinned to exact commit SHAs:
5670b330864be6bc1c18a8d59b42694ee1701580 and
3161b69cdd2ceaf964c8c33426889020494041a2. GitHub MCP compare
reported one descendant commit with only performance/README.md
changed. common_revision_fixture.json records the MCP-fetched Git
blob IDs of all 32 declared source/input files and the different
README blob IDs. CI's standard read-only checkout action supplies
both snapshots in distinct sibling directories on the same runner.
Before and after each generation, verify each of the 33 expected
file blobs and the declared context; verify the head before and
after restoration, and both contexts before reporting. This verifies
the declared snapshot bytes and distinguishing documentation, not
an independently authenticated complete tree or runtime closure.

In a single isolated temporary CAS, independently generate the
original CLI report/manifest in the base snapshot, populate the cache,
then request the head input key. Require equal declared contexts and
keys, a real hit without invoking the head generator, and validate
the restored bytes against the base bytes. Only after that request
independently run the head original CLI and require complete byte
equality (including the existing envelope populations, manifest and
OPEN gates). Require matching worker environments and mapped-file
observations. The fresh head generation remains mandatory for this
experiment, so production computation is not skipped. A miss or
unexpected dependency fails the qualification rather than being
accepted. Source/upstream/setting key mutations are negative
synthetic context fixtures only; no changed-physics revision
execution or real computation fallback is claimed.

The trial records exact revision identifiers, observed blobs, contexts,
keys, worker observations, generation/restore wall timings and both
output digests. The output hash is never part of the input key.
The workflow is path-triggered for relevant pilot changes and manually
dispatchable; existing required workflows are untouched. No cross-run
cache, low-cost independent validator, production acceptance, or
full-CI speedup proof. Native/external read closure remains unresolved.
The new snapshot/fixture regressions and actual CI must pass before
accepting this PR. All #106 composite acceptance conditions retain
their existing scope.
