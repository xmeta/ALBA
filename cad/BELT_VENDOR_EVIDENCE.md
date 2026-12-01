# Manufacturer belt identity and sizing request (#2)

The nominal designations match Gates Poly Chain GT Carbon 5M (series
9270, 25 mm width) catalogue observations. These are not orderable
part selections. Preserve the source-specific identifiers; do not
assume a cross-region or cross-edition SKU equivalence.

## Source-specific observations

- [Earlier manufacturer catalogue](https://www.gates.com/content/dam/documents-library/catalogs/power-transmission-catalog.pdf#page=63), PDF p63, region/revision not established, accessed 2026-12-01.
- [2025 European manufacturer catalogue](https://gates-aem-prod.adobecqms.net/content/dam/documents-library/catalogs/industrial-power-transmission-catalogue-en.pdf#page=163), PDF p163 / printed p161, accessed 2026-12-02, extracted table independently checked.

| Drive | Earlier part / product no. / mass lb | Europe 2025 part / product no. / mass kg | Teeth |
|---|---|---|---:|
| J1 primary | 5MGT-535-25 / 9270-6044 / 0.090 | 5MGTC-535-25 / 9270-06017 / 0.041 | 107 |
| J2 primary | 5MGT-500-25 / 9270-6034 / 0.080 | 5MGTC-500-25 / 9270-06014 / 0.036 | 100 |
| J2 remote | 5MGT-700-25 / 9270-6074 / 0.110 | 5MGTC-700-25 / 9270-06026 / 0.050 | 140 |

PDF screenshot retrieval failed (size/access errors); the new values
are based on extracted official table text. Neither source establishes
present Japanese supply. Manufacturer confirmation of exact part
mapping, current revision, and regional orderability is required.

The PR #32 reviewer reported an inconsistent [UK product page for
9270-06014](https://www.gates.com/gb/en/power-transmission/synchronous-belts/poly-chain-synchronous-belts.p.9270-000000-000001.v.9270-06014.html):
500 mm / 25 mm heading but 375 mm / 75 teeth detail. Follow-up
retrieval did not independently reconfirm the detailed fields (find
returned 404). Preserve as an unresolved reviewer-reported discrepancy,
not a corrected specification. Do not use either product number to
order or submit a final selection until the manufacturer resolves it.

Remote mass 0.110 lb (49.89516 g) and 0.050 kg agree within catalogue
rounding; the old 70 g allocation stays unchanged. Verify delivered
belt and scope of the allocation before booking savings. PowerGrip
GT3 is a different belt family; do not mix its ratings or mass.

## Section geometry

[2024 European manufacturer catalogue](https://www.gates.com/content/dam/gates/home/knowledge-center/resource-library/catalogs/industrial-power-transmission-catalogue-en.pdf#page=29),
PDF p29 / printed p27, accessed 2026-12-02, extracted text: nominal
pitch 5 mm, tooth height 1.93 mm, overall belt height 3.81 mm.
The catalogue states compatibility with PowerGrip GT 5MR sprockets;
this is a family-level statement, not confirmation of the proposed
30/90, 30/75 or 44/44 tooth-count parts or custom drawings.
Screenshot retrieval failed with 404.

The existing remote pitch-line radial proxy is ±3.6 mm, NOT the
overall belt height. Neither nominal tooth height nor overall height
establishes pitch-line location or a tolerance-inclusive envelope.
Retain the old proxy without asserting actual containment.
Obtain tooth-tip and back offsets from the pitch line, their tolerances,
tooth profile, pulley tip/root diameters, flange clear width and axial
tracking tolerances, actual sprocket materials and drawings. Confirm
availability/compatibility of all proposed tooth counts and any custom
sprocket designs directly with Gates.

## Sizing request — three drives, not yet submitted

Resolve the identifiers and obtain manufacturer-approved exact parts
first. Supply pulley tooth counts, width, centre distance and drawings.
Provide bidirectional time-resolved torque/speed, actual duty cycle,
temperature, reversing and shock/fault cases, peak dwell and life
requirement. Remote stage must include upstream balance contribution
and actual loss/inertia/fault envelope; the ideal 17.471 Nm box is not
the full input. For primary stages supply actual torque-speed trajectories
and motor/drive limits; do not pair independent maxima as simultaneous.

Require a manufacturer-generated selection record (software version,
input/output, date and engineer confirmation), rated capacity, working
span tension limits, minimum tension for engagement, install tension
and sonic measurement settings, shaft loads, fatigue and service factor.
All remain OPEN. No purchase recommendation or nominal model, mass,
operating limit or proof gate change.

## Preliminary model-port data

See [DRIVE_INTAKE_TRACES.md](DRIVE_INTAKE_TRACES.md) for synchronized
primary input/load port proxies and ideal remote torque/relative-speed
traces, including compensation mismatch. Not a complete manufacturer
selection input or actual transmitted-load envelope.

## Evidence acquisition and handoff

[TRANSMISSION_VALIDATION_PLAN.md](TRANSMISSION_VALIDATION_PLAN.md) separates
preliminary manufacturer inquiry from final selection and specifies the
measurements, evidence IDs, and hold points required for all three drives.
The inquiry is not sent. No proxy or hypothetical stop is submitted as
actual duty or an approved fault envelope.
