# written by: DeepSeek (Perplexity scheduled task) (DeepSeek V4.1 Flash 1214) · WO-CURRENCY1E · 2026-12-23
"""Rectification table for socket2 (WO-CURRENCY1E, build step 3).

A rectification table names regions on the limb surface, each with a push
(+mm) or relieve (-mm) value. The values are the fitter's. This code holds
no defaults and applies nothing unless a table is supplied.

Table file format, one region per line, pipe separated, '#' starts a comment:

    name | z_min_mm | z_max_mm | theta_min_deg | theta_max_deg | offset_mm | note

  * z runs over the limb height in mm (same z as the capture profile).
  * theta runs 0 <= theta < 360 degrees, measured as in capture.py.
  * theta_min_deg must be less than theta_max_deg; a region does not wrap
    across 0 degrees. Use two regions to cover a wrapped range.
  * offset_mm is required on every line. + pushes out, - relieves in.

The table is applied exactly at the profile grid vertices: a vertex is in a
region when z_min <= z <= z_max and theta_min <= theta <= theta_max. The
step between one bin and the next is therefore the grid resolution, not a
smooth blend; the grid is n_theta bins round and one ring per captured
height.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Sequence

from capture import LimbProfile


class RectifyError(ValueError):
    """Raised when a table is missing, empty or malformed."""


@dataclass(frozen=True)
class Region:
    name: str
    z_min: float
    z_max: float
    theta_min_deg: float
    theta_max_deg: float
    offset_mm: float
    note: str = ""


def load_table(path: str) -> List[Region]:
    """Read the fitter's rectification table. No defaults are filled in."""
    regions: List[Region] = []
    seen = set()
    with open(path, "r", encoding="utf-8") as fh:
        for ln, raw in enumerate(fh, 1):
            s = raw.split("#", 1)[0].strip()
            if not s:
                continue
            parts = [p.strip() for p in s.split("|")]
            if len(parts) < 6:
                raise RectifyError(
                    f"{path}:{ln}: need at least 6 pipe-separated fields "
                    "(name | z_min | z_max | theta_min_deg | theta_max_deg | offset_mm | note)"
                )
            name = parts[0]
            if not name:
                raise RectifyError(f"{path}:{ln}: region needs a name")
            if name in seen:
                raise RectifyError(f"{path}:{ln}: duplicate region name {name!r}")
            if parts[5] == "":
                raise RectifyError(
                    f"{path}:{ln}: offset_mm is blank; values are the fitter's, "
                    "this code has no defaults"
                )
            try:
                z_min, z_max = float(parts[1]), float(parts[2])
                th_min, th_max = float(parts[3]), float(parts[4])
                off = float(parts[5])
            except ValueError:
                raise RectifyError(f"{path}:{ln}: numbers expected in fields 2-6")
            if z_max <= z_min:
                raise RectifyError(f"{path}:{ln}: z_max must be greater than z_min")
            if not (0.0 <= th_min < th_max <= 360.0):
                raise RectifyError(
                    f"{path}:{ln}: need 0 <= theta_min < theta_max <= 360 (no wrap)"
                )
            if off == 0.0:
                raise RectifyError(f"{path}:{ln}: offset_mm is 0")
            note = parts[6] if len(parts) > 6 else ""
            seen.add(name)
            regions.append(
                Region(name, z_min, z_max, th_min, th_max, off, note)
            )
    if not regions:
        raise RectifyError(f"{path}: no regions in table")
    return regions


def apply_table(profile: LimbProfile, regions: Sequence[Region]) -> LimbProfile:
    """Return a new LimbProfile with each region's offset added at its vertices.

    A vertex outside every region is unchanged. A vertex inside two regions
    gets the sum of their offsets (regions are expected not to overlap; the
    sum is what is done here, and the caller can check for overlap).
    """
    if not regions:
        raise RectifyError("no rectification values supplied; this code has no defaults")
    zs = profile.zs
    thetas = profile.thetas_deg
    new_radii: List[List[float]] = []
    for z, row in zip(zs, profile.radii):
        new_row: List[float] = []
        for th, r in zip(thetas, row):
            delta = 0.0
            for reg in regions:
                if reg.z_min <= z <= reg.z_max and reg.theta_min_deg <= th <= reg.theta_max_deg:
                    delta += reg.offset_mm
            new_row.append(r + delta)
        new_radii.append(new_row)
    # a relief may not take a radius to zero or below
    for z, row in zip(zs, new_radii):
        for th, r in zip(thetas, row):
            if r <= 0.0:
                raise RectifyError(
                    f"rectified radius <= 0 at z={z} theta={th}; check the relief value"
                )
    return LimbProfile(zs=list(zs), thetas_deg=list(thetas), radii=new_radii)


def regions_touching(regions: Sequence[Region]) -> List[tuple]:
    """Return pairs of region names whose z and theta ranges overlap."""
    out = []
    for i, a in enumerate(regions):
        for b in regions[i + 1:]:
            z_over = a.z_min <= b.z_max and b.z_min <= a.z_max
            t_over = a.theta_min_deg <= b.theta_max_deg and b.theta_min_deg <= a.theta_max_deg
            if z_over and t_over:
                out.append((a.name, b.name))
    return out
