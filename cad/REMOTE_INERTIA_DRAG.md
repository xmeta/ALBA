# Conditional remote inertia partition and relative drag (#2/#17)

The nominal J2 extra inertia J=0.004 kg m² is a lumped hypothesis.
Partition it into downstream fJ and upstream (1−f)J, f=0,.5,1.
Both hypothetical components rotate at absolute phi2; this is not an
identified physical stage allocation. Do not add these to existing J
or repartition motor rotor inertia or already booked annular stock.

Hypothesize a friction pair between upper and forearm: required relative
torque g=D sign(w2−w1) outside the 1e−8 rad/s deadband, otherwise zero,
D=0,.25,1 Nm. Generalized required torques are (−g,+g), dissipated power
g(w2−w1)≥0. This is a joint-drag sensitivity, not a distribution of the
existing primary efficiency proxy, static friction, measured loss or
fault envelope. Remote required torque is ideal distal + fJ a2 + g;
upstream residual is remote + (1−f)J a2 − balance2. The J1 generalized
load changes by −g, J2 by +g. This conditional identity avoids double
counting inertia and does not claim actual stage topology or belt loads.

Evaluate all 192 parent outbound motions, both velocity signs for
return and three balance settings. The 1728 remote scenario records
contain signed outbound/return extrema, cycle abs peak, conditional
box bound B_ideal+fJ a2_max+D, effective tension difference bound and
peak hypothetical drag dissipation; primary residual peak sensitivity
for each setting. Dwells are static endpoint states already represented.
All bounds are conditional on arbitrary f and D, not bounds on real
omitted loads. Existing mass, nominal settings, proof and limits unchanged.
No actual capacity, life, tension, fault envelope or approved guard.
Independent scalar state/force/torque oracle, allocation closure and
regeneration from both locked parent evidence paths.

## Review follow-up v2: move-specific bounds, work and tension

Keep the arbitrary-angle box unchanged. For the fixed 60-degree moves,
co-rotation has zero relative drag and zero angle difference, so coupling
is bounded by H*a1 rather than H*hypot(a1,v1²); shoulder-only has a2=0;
forearm-only has a1=v1=0. Counterrotation uses the original broad box.
These bounds cover only the stated conditional model and move family,
not arbitrary trajectory tracking errors or emergency stops.

For outbound and time-reversed return, integrate the signed generalized
drag work (-g*w1,+g*w2), check sum against dissipated g*(w2-w1), and
compare with 2D*|delta2-delta1| (deadband-free monotonic relative move).
Report the combined deadband/quadrature difference, not an error bound.
Both extra inertia shares have zero closed-path net work. Recompute
primary motor port via the existing directional efficiency proxy after
adding the drag pair, removing rotor acceleration, and record load work,
primary proxy loss work and motor port work; do not add old loss again.
These are not actual motor heat or real stage dissipation.

For each of 1728 scenarios, project the move-specific bound into six
fixed-mean loaded tension hypotheses (10368 records). Reuse signed
endpoint tension_state and strict positivity; reject nonpositive span
without predicting belt-only reaction. No previous hypothetical E=0/10/20
Nm is added; the new bound already includes its own assumed inertia and
drag. Arithmetic comparison to 2 kN is belt-only, not actual combined
shaft load or proof sufficiency. Manufacturer slack and span limits,
actual installed tension, physical loss and fault envelope remain OPEN.

## Review follow-up v3

Inertia work uses separate outward and return minimum-jerk acceleration/velocity
arrays; report each half-cycle signed work, kinetic-energy endpoint change,
net work and total partition closure. See [REMOTE_COMMON_ENVELOPE.md](REMOTE_COMMON_ENVELOPE.md)
for common tension across the four moves, conditional support/cut projection,
and separate hypothetical controlled-stop box.
