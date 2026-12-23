# written by: DeepSeek (Perplexity scheduled task) (DeepSeek V4.1 Flash 1214) · WO-CURRENCY1E · 2026-12-23
"""Synthetic limb-like fixture for socket2 tests and demo (PROPOSED).

This is arithmetic, not a limb and not a scan. It exists so the readers,
rectification and tests have a known shape to check against:

    z from 0 to 100 mm: base radius r0(z) = 32.0 + 0.13 * z  (narrow at z=0)
    around the ring:    r(z, theta) = r0(z) * (1 + 0.05 * cos(2*theta))

so the ring is slightly oval (5 %) and widens downward when the z=0 end is
put at the top. Units are mm and degrees.
"""
from __future__ import annotations

import math
from typing import List, Tuple


def synthetic_radius(z: float, theta_deg: float) -> float:
    """Analytic radius of the fixture in mm (PROPOSED test data)."""
    base = 32.0 + 0.13 * z
    return base * (1.0 + 0.05 * math.cos(2.0 * math.radians(theta_deg)))


def synthetic_limb_points(
    n_theta: int = 72,
    n_z: int = 21,
    z_min: float = 0.0,
    z_max: float = 100.0,
) -> List[Tuple[float, float, float]]:
    """Points on the fixture surface: x y z in mm, one ring per z sample."""
    pts: List[Tuple[float, float, float]] = []
    for iz in range(n_z):
        z = z_min + (z_max - z_min) * iz / (n_z - 1)
        for it in range(n_theta):
            th = 360.0 * it / n_theta
            r = synthetic_radius(z, th)
            a = math.radians(th)
            pts.append((r * math.cos(a), r * math.sin(a), z))
    return pts
