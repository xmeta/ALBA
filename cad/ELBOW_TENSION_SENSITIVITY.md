# Conditional remote tension and belt-only reaction (#2/#17)

For each of 24 updated ideal rigid-body stock hypotheses and two payload
benchmarks, assume an independent additive torque magnitude E = 0, 10,
or 20 Nm. These are hypothetical sensitivities, NOT actual bounds on
loss, upstream compensation, inertia or faults. Conditional torque
magnitude bound B = ideal box + E. Signed tension difference D = T/r.

For equal-radius open parallel spans, assume fixed mean loaded tension
P and equal linear stiffness, so T_a=P+D/2, T_b=P-D/2. This model is
conditional, not a general installation-tension law. Test P=150,250,
400,600,1000,1100 N as exploratory values, not recommended settings.
Both spans must be strictly positive at both signed endpoints;
P > B/(2r) is necessary in this limited model. At zero or negative
span tension the hypothesis is rejected, not clipped or treated as
a valid slack-belt load prediction. No working slack margin is known.

The belt-only resultant at either equal-radius pulley is T_a+T_b=2P
for taut parallel spans. Compare arithmetically with the existing
2000 N structural proof reference, NOT proof acceptance; actual shaft
and bearing forces include distal loads, axial lever arms, dynamic
effects, installation variation and other loads. No safety factor or
installed tension is inferred. No change to nominal config, proof,
rated limits, mass, ranking or physical gates.

48 parent benchmark rows ×18 scenarios =864 sensitivity records.
Versioned report/manifest generated from both locked paths. Independent
sign reversal, zero-tension boundary, above-proof and full-population
oracles. Next: manufacturer sizing and measured tension, identify actual
torque contributions/fault envelope, bearing load distribution and guard.

## Review follow-up v2

Finite arithmetic and numeric type checks reject boolean and overflow inputs.
Group summaries retain the worst strict lower boundary, limiting parent IDs,
span extrema, taut reference margins and four mutually exclusive counts.
Working slack and maximum span ratings remain null. The worst 5 kg/E=0/P=250
low span is about 0.52 N: positivity is not a practical working margin.
See [ELBOW_BEARING_REACTIONS.md](ELBOW_BEARING_REACTIONS.md).
