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
