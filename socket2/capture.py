# written by: DeepSeek (Perplexity scheduled task) (DeepSeek V4.1 Flash 1214) · WO-CURRENCY1E · 2026-12-23
"""Limb-shape capture input for socket2 (WO-CURRENCY1E, build step 2).

Two readers, Python standard library only:

  * read_points         - a point list from any scanner export: x y z in mm,
                          one point per line (comma or space separated).
  * read_circumferences - hand circumference measurements: z circumference_mm
                          in mm, one measurement per line.

Both give a LimbProfile: rings at fixed heights, radius sampled around each
ring in n_theta angular bins. Bin centres sit at j*360/n_theta degrees from
+X, counter-clockwise; a point goes to the nearest bin centre.

Tags used across socket2: OBSERVED (read from an input or measured here),
DERIVED (computed by this code), PROPOSED (a choice made for a test or a
setting, not a clinical value), VOID (not established by this record).

No fitter value lives in this file, and nothing here is a claim about any
one limb.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Sequence, Tuple


@dataclass
class LimbProfile:
    """Radii of a limb-like surface on a (z, theta) grid.

    zs          ring heights in mm, ascending
    thetas_deg  bin centres in degrees, uniform spacing, 0 <= theta < 360
    radii       radii[i][j] in mm at zs[i], thetas_deg[j]
    """

    zs: List[float]
    thetas_deg: List[float]
    radii: List[List[float]]

    def n_z(self) -> int:
        return len(self.zs)

    def n_theta(self) -> int:
        return len(self.thetas_deg)

    def angular_step_deg(self) -> float:
        th = self.thetas_deg
        if len(th) < 2:
            raise ValueError("need at least two angular bins")
        step = th[1] - th[0]
        for a, b in zip(th, th[1:]):
            if abs((b - a) - step) > 1e-9:
                raise ValueError("angular bins must be uniformly spaced")
        if abs(step * len(th) - 360.0) > 1e-6:
            raise ValueError("angular bins must cover 360 degrees")
        return step

    def radius_at(self, z: float, theta_deg: float) -> float:
        """Bilinear interpolation in (z, theta). theta wraps; z clamps."""
        step = self.angular_step_deg()
        zs = self.zs
        if z <= zs[0]:
            i0 = i1 = 0
            fz = 0.0
        elif z >= zs[-1]:
            i0 = i1 = len(zs) - 1
            fz = 0.0
        else:
            i0 = i1 = 0
            for i in range(len(zs) - 1):
                if zs[i] <= z <= zs[i + 1]:
                    i0, i1 = i, i + 1
                    fz = (z - zs[i]) / (zs[i + 1] - zs[i])
                    break
        n = len(self.thetas_deg)
        pos = ((theta_deg - self.thetas_deg[0]) % 360.0) / step
        j0 = int(math.floor(pos)) % n
        j1 = (j0 + 1) % n
        ft = pos - math.floor(pos)
        ra = (1.0 - ft) * self.radii[i0][j0] + ft * self.radii[i0][j1]
        rb = (1.0 - ft) * self.radii[i1][j0] + ft * self.radii[i1][j1]
        return (1.0 - fz) * ra + fz * rb


def _strip_comment(line: str) -> str:
    return line.split("#", 1)[0].strip()


def read_points(path: str) -> List[Tuple[float, float, float]]:
    """Read x y z points in mm from a text file.

    A first non-numeric header line (for example 'x,y,z') is skipped.
    """
    pts: List[Tuple[float, float, float]] = []
    with open(path, "r", encoding="utf-8") as fh:
        for ln, raw in enumerate(fh, 1):
            s = _strip_comment(raw)
            if not s:
                continue
            parts = s.replace(",", " ").split()
            if len(parts) < 3:
                raise ValueError(f"{path}:{ln}: expected three numbers, got {s!r}")
            try:
                x, y, z = float(parts[0]), float(parts[1]), float(parts[2])
            except ValueError:
                if not pts and any(c.isalpha() for c in parts[0]):
                    continue
                raise ValueError(f"{path}:{ln}: expected three numbers, got {s!r}")
            pts.append((x, y, z))
    if not pts:
        raise ValueError(f"{path}: no points read")
    return pts


def rings_from_points(
    points: Sequence[Tuple[float, float, float]],
    slice_height_mm: float = 10.0,
    n_theta: int = 24,
) -> LimbProfile:
    """Slice a point cloud into rings and average each angular bin.

    Each z slice is bounded below by zmin + k*slice_height; the last slice
    takes everything up to zmax. Each slice is centred on its own centroid
    (mean x, mean y), so a scan exported off-axis still gives rings around
    the limb axis. Empty angular bins are filled by circular interpolation
    between the nearest filled bins (DERIVED).
    """
    if slice_height_mm <= 0:
        raise ValueError("slice_height_mm must be positive")
    if n_theta < 3:
        raise ValueError("n_theta must be 3 or more")
    pts = sorted(points, key=lambda p: p[2])
    zmin, zmax = pts[0][2], pts[-1][2]
    if zmax - zmin <= 1e-9:
        raise ValueError("all points are at one height; cannot form rings")
    n_slices = max(1, int(math.ceil((zmax - zmin) / slice_height_mm)))
    slices: List[List[Tuple[float, float, float]]] = [[] for _ in range(n_slices)]
    for p in pts:
        k = int(math.floor((p[2] - zmin) / slice_height_mm))
        k = min(max(k, 0), n_slices - 1)
        slices[k].append(p)

    thetas = [j * 360.0 / n_theta for j in range(n_theta)]
    zs: List[float] = []
    radii: List[List[float]] = []
    for sl in slices:
        if not sl:
            continue
        cx = sum(p[0] for p in sl) / len(sl)
        cy = sum(p[1] for p in sl) / len(sl)
        zc = sum(p[2] for p in sl) / len(sl)
        bins: List[List[float]] = [[] for _ in range(n_theta)]
        for x, y, _z in sl:
            dx, dy = x - cx, y - cy
            th = math.degrees(math.atan2(dy, dx)) % 360.0
            j = int(math.floor(th / 360.0 * n_theta + 0.5)) % n_theta
            bins[j].append(math.hypot(dx, dy))
        r: List[float | None] = [
            (sum(b) / len(b)) if b else None for b in bins
        ]
        filled = [j for j in range(n_theta) if r[j] is not None]
        if not filled:
            raise ValueError(f"slice near z={zc:.2f} mm has no usable points")
        for j in range(n_theta):
            if r[j] is None:
                before = max((f for f in filled if f < j), default=filled[-1] - n_theta)
                after = min((f for f in filled if f > j), default=filled[0] + n_theta)
                rb = r[before % n_theta]
                ra = r[after % n_theta]
                t = (j - before) / (after - before)
                r[j] = rb + (ra - rb) * t
        zs.append(zc)
        radii.append([float(v) for v in r])  # type: ignore[arg-type]
    return LimbProfile(zs=zs, thetas_deg=thetas, radii=radii)


def read_circumferences(path: str, n_theta: int = 24) -> LimbProfile:
    """Read z (mm) and circumference (mm) rows; radius = circumference / 2pi.

    Rows are sorted by z. The result is round at each height: every angular
    bin gets the same radius. This reader carries no shape between the
    measured heights beyond linear interpolation done later by radius_at.
    """
    rows: List[Tuple[float, float]] = []
    with open(path, "r", encoding="utf-8") as fh:
        for ln, raw in enumerate(fh, 1):
            s = _strip_comment(raw)
            if not s:
                continue
            parts = s.replace(",", " ").split()
            if len(parts) < 2:
                raise ValueError(f"{path}:{ln}: expected z and circumference")
            try:
                z, c = float(parts[0]), float(parts[1])
            except ValueError:
                raise ValueError(f"{path}:{ln}: expected z and circumference")
            if c <= 0:
                raise ValueError(f"{path}:{ln}: circumference must be positive")
            rows.append((z, c))
    if len(rows) < 2:
        raise ValueError(f"{path}: need at least two (z, circumference) rows")
    rows.sort(key=lambda t: t[0])
    for (z0, _), (z1, _) in zip(rows, rows[1:]):
        if z1 - z0 <= 1e-9:
            raise ValueError(f"{path}: duplicate z={z0}")
    thetas = [j * 360.0 / n_theta for j in range(n_theta)]
    zs = [z for z, _ in rows]
    radii = [[c / (2.0 * math.pi)] * n_theta for _, c in rows]
    return LimbProfile(zs=zs, thetas_deg=thetas, radii=radii)


def write_profile(profile: LimbProfile, path: str) -> None:
    """Write a LimbProfile as plain text, one RING row per height."""
    n = profile.n_theta()
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("# written by: DeepSeek (Perplexity scheduled task) (DeepSeek V4.1 Flash 1214) · WO-CURRENCY1E · 2026-12-23\n")
        fh.write(f"# PROFILE n_theta={n} theta_step_deg={360.0 / n:.9g} theta0_deg=0 (bin j centre at j*step)\n")
        for z, row in zip(profile.zs, profile.radii):
            fh.write("RING " + " ".join([f"{z:.6f}"] + [f"{v:.6f}" for v in row]) + "\n")


def read_profile(path: str) -> LimbProfile:
    zs: List[float] = []
    radii: List[List[float]] = []
    n_theta = None
    with open(path, "r", encoding="utf-8") as fh:
        for ln, raw in enumerate(fh, 1):
            s = raw.strip()
            if not s:
                continue
            if s.startswith("#"):
                if "n_theta=" in s:
                    n_theta = int(s.split("n_theta=", 1)[1].split()[0])
                continue
            parts = s.split()
            if parts[0] != "RING":
                raise ValueError(f"{path}:{ln}: expected RING row")
            vals = [float(v) for v in parts[1:]]
            row = vals[1:]
            if n_theta is None:
                n_theta = len(row)
            if len(row) != n_theta:
                raise ValueError(f"{path}:{ln}: expected {n_theta} radii, got {len(row)}")
            zs.append(vals[0])
            radii.append(row)
    if not zs:
        raise ValueError(f"{path}: no RING rows")
    thetas = [j * 360.0 / n_theta for j in range(n_theta)]
    return LimbProfile(zs=zs, thetas_deg=thetas, radii=radii)
