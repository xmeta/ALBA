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
