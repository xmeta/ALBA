// Elbow local section proxies, mm. Not fabrication CAD.
$fn=96;
module ring(ro,ri,z0,z1){ difference(){translate([0,0,z0]) cylinder(r=ro,h=z1-z0); translate([0,0,z0-0.01]) cylinder(r=ri,h=z1-z0+0.02);}}
module cutaway(){ intersection(){children();translate([-100,0,-100]) cube([200,100,200]);}}
color("DimGray") cutaway() ring(10.000000,6.000000,-28.000000,24.000000);
color("Silver") cutaway() ring(18.500000,10.000000,-19.500000,-10.500000);
color("Silver") cutaway() ring(18.500000,10.000000,10.500000,19.500000);
color("RoyalBlue") cutaway() ring(21.500000,18.500000,-21.000000,21.000000);
color("Orange") cutaway() ring(34.500000,31.000000,-12.500000,12.500000);
color("RoyalBlue") cutaway() ring(31.000000,21.500000,-1.250000,1.250000);
color("SteelBlue") cutaway() ring(21.500000,13.000000,21.000000,30.000000);
