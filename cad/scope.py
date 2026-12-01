"""Scope lock for the provisional nominal envelope and allocation ledger.

Unsupported geometry changes require re-sizing the proxy stack/ledger. Fail
closed instead of reporting evidence for a different machine.
"""
import math

# Fixed model assumptions shared by the geometry and the mass ledger. Dimensions SI.
NOMINAL = {
    'arm.L1': .24, 'arm.L2': .20,
    'belts.pitch': .005, 'belts.primary_small_teeth': 30,
    'belts.j1_large_teeth': 90, 'belts.j2_large_teeth': 75,
    'belts.remote_teeth': 44, 'belts.j1_length': .535,
    'belts.j2_length': .500, 'belts.remote_length': .700,
    'belts.remote_center': .240, 'belts.primary_width': .025,
    'belts.remote_width': .025,
    'geometry.upper_spar_center_offset': .018,
    'geometry.upper_spar_radius': .010,
    'geometry.remote_belt_radial_thickness': .0036,
    'geometry.link_belt_separation_min': .003,
    'joint.q2_min_deg': -150, 'joint.q2_max_deg': 150,
    'drive.N1': 3., 'drive.N2': 2.5,
}


def validate_scope(m):
    for key, expected in NOMINAL.items():
        section, field = key.split('.')
        actual = getattr(getattr(m, section), field)
        if not math.isclose(actual, expected, rel_tol=0, abs_tol=1e-12):
            raise ValueError(f'Unsupported CAD/ledger configuration: {key}={actual!r}; expected {expected!r}. Re-size and revalidate proxies.')
