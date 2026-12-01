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
