# Common conditional load screen and controlled-stop sensitivity (#2/#17)

Keep a single common mean loaded tension P for all four nominal moves,
per parent/payload/inertia partition/drag hypothesis. Take maximum
move bound, list every limiting move, minimum hypothetical slack and
maximum span tension, and AND strict positive tension over the moves.
48 benchmarks x 9 inertia/drag x 6 P = 2592 common groups.

Where all moves are taut, reuse the already validated same-parent
E=0 ideal support load row (its ideal generic torque bound is no
larger than the counterrotation conditional bound). No old extra E
is added. The force model remains belt-only reaction 2P plus ideal
distal force at the established lanes; not actual combined loads from
new rotating/translating masses. For disconnected cuts retain null;
for connected cuts report only conditional necessary peak traction
if the full stated bound torque crosses that cut, not strength.
No assembly or physical gate is passed by these comparisons.

Separate controlled-stop sensitivity: assume each absolute angular
speed starts in [-vmax,+vmax], then simultaneously ramps linearly to
zero in S=0.1,0.2,0.5 s. Thus |a_i|<=vmax/S and |w_i|<=vmax. The
arbitrary-angle distal box with hypothesized downstream inertia and
drag bounds the conditional torque:
(B+fJ)*vmax/S + H*hypot(vmax/S,vmax²) + G + D.
Project that bound into the same P hypothesis (7776 records).
Do not assume the controller or brake can implement this ramp;
acceleration jumps, jerk, impact, actual speed at fault, external
torque, brake actuation and drive faults are not covered. No
actual emergency-stop, fault or safety claim. These are sizing
sensitivities; actual manufacturer working tension limits, inertia,
losses, measured tension, guard and proof criteria remain missing.
All physical gates OPEN.

## Review follow-up v2

For each stop duration retain the independent normal and stop results,
and compute AND on the same P, max of the two torque boxes, limiting
conditions, strict mean lower boundary, and extreme spans. Count both,
normal-only, stop-only, and neither across all 2592 groups per duration.
Stop support bounds use the separate stop-specific ideal distal force
box with the same validated shaft/support geometry. Return no stop
support load for nonpositive stop tension. Where both are positive,
report componentwise maxima of normal and stop support bounds (not
simultaneously realized peaks). Cut traction lower bounds remain
conditional on the full stated torque crossing a connected cut;
positive tension does not resolve disconnected geometry.

The static release-readiness record explicitly blocks hardware motion
authorization while physical evidence is missing. It is not a safety
controller or runtime command guard. No fault/jerk/external load,
manufacturer capacity or actual brake/stop capability is established.

## Review follow-up v3

Cross-tab the both-taut scenarios by ideal cut connectivity and parent
local geometry screen; preserve candidate IDs, per-scenario exclusion
reasons, and per-scalar controlling phase (including ties). A candidate
may be included for one assumption and excluded for another. Counts
are scenarios, not distinct qualified designs; hardware-qualified IDs
remain empty. These three predicates are necessary screens only.

The initial benchmark absolute-speed box is explicitly recorded for
both axes and compared with the configured link speed limit. A separate
configured-speed linear-stop sensitivity uses the same arbitrary-angle
formula and tension projection; it is not combined with benchmark
normal/stop conclusions and establishes neither feasibility nor a fault
bound. No nominal configuration or operating permission is changed.
See [TRANSMISSION_VALIDATION_PLAN.md](TRANSMISSION_VALIDATION_PLAN.md)
for the measurement and manufacturer evidence required before release.
