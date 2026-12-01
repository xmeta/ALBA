# Transmission evidence acquisition and acceptance plan (#2/#17)

**Status: PLAN_ONLY_OPEN. No energized motion or proof test authorized by
this document.** The responsible qualified engineer must approve the
test risk assessment, guarded fixture, instrumentation, load limits,
abort conditions and isolation before each physical step. A failed or
missing prerequisite blocks progression; no provisional model limit
becomes a hardware rating.

## 1. Manufacturer preliminary inquiry (draft, not sent)

Ask Gates engineering or its authorized regional representative to
resolve catalogue observations for 5 mm pitch / 25 mm width:
J1 30:90, 535 mm; J2 primary 30:75, 500 mm; J2 remote 44:44, 700 mm.
Include both catalogue identifiers and the unresolved UK page conflict
from BELT_VENDOR_EVIDENCE.md. Request Japan orderability, exact belt and
sprocket part numbers/revisions, compatible tooth profiles, drawings
and dimensional tolerances, material and flange requirements, and
whether the proposed tooth counts need custom sprockets. Ask what
input format, duty/shock factors, temperature, life and tension
measurement methods the engineer requires. Do not request approval
based on hypothetical model values. Ask for a preliminary consultation,
then a documented selection after measured inputs are available.

## 2. Measurement records and hold points

Every measurement record needs assembly serial/revision, exact part
IDs, fixture/drawing revision, calibration certificates and uncertainty,
time base, units, raw data hash, processing method/version, operator,
test date, environmental conditions, and reviewer disposition. Record
out-of-range, saturation, missing samples and rejected runs; do not
silently discard them. Establish measurement bandwidth and sampling
from the expected transients and resonance, not an arbitrary fixed rate.

| Hold point | Evidence to collect | Required disposition before next step |
|---|---|---|
| H0 component identity | manufacturer reply, actual CAD/drawings, incoming part inspection, actual mass/COM/inertia including ownership of rotating/translating stock | documented compatibility, no unresolved geometry or identity relevant to the fixture |
| H1 unpowered fixture | guarded fixture risk assessment, isolation, independently verified fixture strength, sensor calibration, span lengths, manufacturer install procedure and sonic tension readings | qualified engineer authorizes bounded fixture-only testing |
| H2 identified loads | instrument both primary motor/load ports and remote input/output where feasible; independent torque/reaction, absolute link angles and relative speed, span tension, balance setting, temperature, synchronized current/voltage; characterize inertia and friction in both directions and distinguish primary proxy losses | identify uncertainties, residuals, validity range and conservative bounded model; no inferred remote load from motor current alone |
| H3 sizing and controlled duty | manufacturer-approved selection record with measured synchronized torque/speed, duty, reversing, temperature, life, tension limits, permitted transient loads and actual sprockets | manufacturer capacity and working tension limits established; qualified engineer approves bounded duty test |
| H4 stops and disturbances | approved risk assessment and independent containment; characterize brake/stop capability, latency, tracking, external load and credible fault cases using staged fixture tests, including loss of power and belt-path failure via safe surrogate where required | validated actual stop/fault envelope and safe state; no extrapolation from ideal ramp or software limits |
| H5 structural qualification | combined shaft/attachment loads, material/joint allowables and fatigue, bearing life, proof procedure, 1.5/2.0 kN reference reconciliation, recorded permanent set/tooth jump and thermal response | qualified approval of actual proof loads and criteria; no destructive test on unapproved fixture |
| H6 command guard | independently reviewed admissible state/command envelope including uncertainty, signed transmitted torque and stop reserve, runtime evidence integrity, sensor faults, stale data, invalid configuration, safe response and independent hardware protections | verify fail-closed behavior in simulation and approved fixture before release |

Hold points may need iteration: manufacturer guidance precedes any
loaded tests; H2 is limited fixture characterization, not full arm
operation. H4 fault tests must be specifically authorized and need
not physically reproduce hazardous failures if validated safer
surrogates establish the necessary evidence.

## 3. Final selection package

Provide measured same-time torque/speed/duty for each stage, including
loaded and return directions, compensation mismatch, approved normal
and stopping envelope, uncertainty and measured tensions. Keep
preliminary model CSV and conditional screens labelled as such.
Obtain manufacturer-issued versioned sizing inputs and outputs,
working span limits, tension method, capacity, duty/shock and life
approval. Record unresolved deviations as OPEN. Do not infer load
ratings from a catalogue tooth count or a static C0 bearing value.
Proof reference values are not operating allowables. Neither
strictly positive span tension nor cut connectivity nor a local CAD
screen is sufficient to qualify a candidate.

All H0–H6 evidence and acceptance dispositions are currently OPEN;
no contact, purchase, physical test or actual command authorization
has been performed. Issue #2 and #17 remain open.

## Machine-readable evidence intake

`config/transmission_evidence_ledger.json` is the OPEN baseline. Run
`python cad/transmission_evidence_ledger.py --as-of YYYY-MM-DD` to
check its structure. H1 requires preliminary vendor fixture limits and
independent fixture authorization before H2; H3 final selection follows H2.
Non-OPEN records require a single configuration/fixture scope, named
responsible and independent reviewer, approved scope, criteria and abort
criteria, dated calibration/test/review, disposition, approval reference,
and hash-verified local evidence files. PASS requires every defined role
and prerequisite PASS; FAIL retains evidence. The validator checks file
integrity and declared metadata only, not contents, identities, real
calibration, authenticated signatures or engineering approval. Even a
complete synthetic PASS ledger never authorizes hardware motion. No
actual evidence, manufacturer reply or signed approval has been obtained.

## Ledger v2: chronology and traceability

Use timezone-aware timestamps; all comparisons normalize to UTC. The
as-of date is an inclusive UTC calendar day, not a real-time approval
clock. Declared preapproval must precede the test; calibration validity
must contain the entire test. PASS prerequisite revisions and canonical
record hashes are pinned, with prerequisite review before dependent
scope approval/test (scope approval may coincide with prerequisite
review, but test must be strictly later). Changed configuration, fixture
or predecessor records invalidate dependent PASS records until re-reviewed.
FAIL may retain evidence without a passed prerequisite; if prerequisites
are claimed they must match. Never interpret retained failed or draft data
as authorization. Preserve previous ledgers, raw artifacts and failed
records in immutable versioned archives before replacing the active
ledger; reset affected downstream records to OPEN and retain an archive
reference in the change history. This validator does not implement archive
storage, authenticated signatures or semantic verification. A shared file
may serve multiple roles with distinct locators; identical digest/locator
within a gate is rejected, digest reuse across the ledger is reported.
Report includes scope, canonical ledger hash, record hashes/revisions,
prerequisite references and verified artifact metadata. See
[GATES_PRELIMINARY_INQUIRY_JA.md](GATES_PRELIMINARY_INQUIRY_JA.md) for
an unsent inquiry draft and response capture template.

## Ledger v3: scope manifests and rejected runs

The OPEN baseline has null configuration/fixture manifests and an empty
incidents array. A non-null configuration manifest requires id, revision,
BOM, assembly drawing and software/configuration artifacts; a fixture
manifest requires id, revision, drawing, instrument inventory and
calibration certificates. Each artifact is hash checked. Non-OPEN gate
records bind both canonical manifest digests and the hash-checked scope
preapproval original. A label alone is insufficient. Changing a manifest
invalidates records referring to the former digest. The content of those
files still requires qualified review; this is not hardware identity or
signature authentication.

Locators are structured kind/value pairs (whole, section, page,
measurement_id, row_range). NFKC, whitespace collapse and casefold are
used for duplicate detection, not for proving semantic equivalence.
Incidents/rejected runs have separate ID, gate, reported scope (may be
unknown), discovery timestamp, deviation, response and retained original
artifacts. They need not satisfy successful-test chronology/calibration.
The report marks them ineligible for PASS and rejects their exact artifact
digests in PASS evidence, scope manifests or preapproval. This is exact
byte quarantine, not detection of altered/derived copies. Archive storage
and actual engineering approval remain external. All physical gates OPEN.

## Ledger v4: cumulative incident checkpoint and full evidence index

Only the empty OPEN baseline can be inspected without a predecessor.
Before registering real evidence, independently retain its candidate
checkpoint and canonical digest. For subsequent intake use
`--previous-checkpoint PATH --expected-previous-sha256 HEX` with the
latest digest retrieved from an independent trusted record, not from the
submitted ledger. The candidate checkpoint contains sequence, predecessor
digest, current ledger digest, UTC as-of date and cumulative incident
IDs with record and artifact digests. Every old incident must be present
unchanged. Append corrections as new incident records, never rewrite old
ones. After qualified review, archive the input ledger, evidence bytes,
report and checkpoint, and update the independently managed latest pin.
Do not accept a candidate checkpoint automatically. A stale checkpoint
with a stale pin, or a reset to the empty baseline, cannot be detected
without an external latest-pin policy. No trusted storage, signature or
rollback-resistant service is implemented. The report makes that explicit.
Full digest index covers configuration/fixture, approval originals, gate
evidence (including FAIL), and incidents, with role, locator and context.
Exact byte quarantine remains; altered or derived content still requires
human review. No physical gates or actual authorization change.

## External checkpoint publication protocol (not an implemented service)

Use a single independently administered registry namespace for this
project, with a one-time create-if-absent genesis. Do not use the
submitted ledger or an arbitrary local file as the trusted latest pin.
Before accepting a candidate, obtain the current pin from that registry,
validate the predecessor and input, and preserve immutable copies of
the input ledger, original artifact bytes, intake report and candidate
checkpoint. Re-open the archived bytes, recompute all recorded hashes
and rerun the validator against the archived ledger/artifacts and
predecessor; compare the complete report, not only the checkpoint.
Record the archive manifest hash, reviewer disposition and access
controls independently. Publish the candidate digest and archive
reference only via atomic compare-and-swap against the exact predecessor
pin and sequence. If the comparison fails, retain the losing proposal as
a non-current archive, retrieve the new latest pin, reconcile cumulative
incidents and revalidate; never overwrite the winning pin. An archive
failure blocks publication. Genesis initialization also requires atomic
create-if-absent and independent review. Backup/restore must reconcile
against the independently retained latest sequence/digest and never
reset to genesis. This is an operational requirement, not an implemented
CAS, trusted store, authentication, or rollback-resistance claim.
Neither a valid checkpoint nor registry publication authorizes motion.
