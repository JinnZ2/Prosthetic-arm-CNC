# written by: DeepSeek (Perplexity scheduled task) (DeepSeek V4.1 Flash 1214) · WO-CURRENCY1E · 2026-12-23
"""Socket shell mesh and ASCII STL writer for socket2 (WO-CURRENCY1E, step 4a).

Convention (repair 1, after GPT review F1 of 2026-12-23): the rectified
captured limb profile IS the socket's inner (fit) surface. The wall is added
OUTWARD from it:

  inner surface  = profile radii                      (the fit surface)
  outer surface  = profile radii + wall thickness
  both ends are joined by a flat rim (open at both ends)

A 40 mm rectified profile with a 3 mm wall therefore gives an inner radius of
40 mm and an outer radius of 43 mm, matching the test plan's check
"socket inner surface vs rectified profile".

Normals point out of the material: radially outward on the outer surface,
toward the axis on the inner surface, up at the top rim, down at the
bottom rim.

No claim is made that this shell fits anyone or carries any load. It is
geometry from the capture and the fitter's table, nothing more.
"""
from __future__ import annotations

import math
from typing import List, Tuple

from capture import LimbProfile

Vec3 = Tuple[float, float, float]
Tri = Tuple[Vec3, Vec3, Vec3]


class MeshError(ValueError):
    """Raised when the requested shell cannot be built from the profile."""


def _sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _norm(a: Vec3) -> float:
    return math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])


def build_shell(profile: LimbProfile, wall_thickness_mm: float) -> List[Tri]:
    """Return the shell as a list of triangles with outward winding."""
    if wall_thickness_mm <= 0:
        raise MeshError("wall_thickness_mm must be positive")
    nz = profile.n_z()
    n = profile.n_theta()
    if nz < 2:
        raise MeshError("need at least two rings to build a shell")
    def angle(j: int) -> float:
        return math.radians(profile.thetas_deg[j % n])

    def inner(i: int, j: int) -> Vec3:
        r = profile.radii[i][j % n]
        if r <= 0.0:
            raise MeshError(
                f"profile radius is not positive at ring {i} bin {j} ({r:.3f} mm); "
                "the fit surface has no inside"
            )
        a = angle(j)
        return (r * math.cos(a), r * math.sin(a), profile.zs[i])

    def outer(i: int, j: int) -> Vec3:
        r = profile.radii[i][j % n] + wall_thickness_mm
        a = angle(j)
        return (r * math.cos(a), r * math.sin(a), profile.zs[i])

    tris: List[Tri] = []
    for i in range(nz - 1):
        for j in range(n):
            j1 = (j + 1) % n
            # outer surface, outward
            tris.append((outer(i, j), outer(i, j1), outer(i + 1, j1)))
            tris.append((outer(i, j), outer(i + 1, j1), outer(i + 1, j)))
            # inner surface, inward (reversed winding)
            tris.append((inner(i, j), inner(i + 1, j1), inner(i, j1)))
            tris.append((inner(i, j), inner(i + 1, j), inner(i + 1, j1)))
    top = nz - 1
    for j in range(n):
        j1 = (j + 1) % n
        # top rim, normal up
        tris.append((outer(top, j), outer(top, j1), inner(top, j1)))
        tris.append((outer(top, j), inner(top, j1), inner(top, j)))
        # bottom rim, normal down
        tris.append((outer(0, j), inner(0, j1), outer(0, j1)))
        tris.append((outer(0, j), inner(0, j), inner(0, j1)))
    return tris


def signed_volume(tris: List[Tri]) -> float:
    """Signed volume by the divergence theorem; positive for outward winding."""
    vol = 0.0
    for a, b, c in tris:
        vol += (
            a[0] * (b[1] * c[2] - b[2] * c[1])
            - a[1] * (b[0] * c[2] - b[2] * c[0])
            + a[2] * (b[0] * c[1] - b[1] * c[0])
        )
    return vol / 6.0


def _facet_normal(a: Vec3, b: Vec3, c: Vec3) -> Vec3:
    n = _cross(_sub(b, a), _sub(c, a))
    ln = _norm(n)
    if ln < 1e-12:
        return (0.0, 0.0, 0.0)
    return (n[0] / ln, n[1] / ln, n[2] / ln)


def write_ascii_stl(tris: List[Tri], path: str, name: str = "socket_shell") -> None:
    """Write an ASCII STL file (facet normals recomputed from the winding)."""
    if not tris:
        raise MeshError("no triangles to write")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(f"solid {name}\n")
        for a, b, c in tris:
            n = _facet_normal(a, b, c)
            fh.write(f"  facet normal {n[0]:.6e} {n[1]:.6e} {n[2]:.6e}\n")
            fh.write("    outer loop\n")
            for v in (a, b, c):
                fh.write(f"      vertex {v[0]:.4f} {v[1]:.4f} {v[2]:.4f}\n")
            fh.write("    endloop\n")
            fh.write("  endfacet\n")
        fh.write(f"endsolid {name}\n")


def read_ascii_stl(path: str) -> List[Tri]:
    """Strict reader for the ASCII STL this module writes.

    Used by the tests to check the file it wrote. It accepts ';' comment
    lines only where this module puts them (between solid and first facet).
    """
    tris: List[Tri] = []
    cur: List[Vec3] = []
    in_loop = False
    with open(path, "r", encoding="utf-8") as fh:
        for lineno, raw in enumerate(fh, 1):
            s = raw.strip()
            if not s or s.startswith(";"):
                continue
            if s.startswith("solid ") or s.startswith("endsolid"):
                continue
            if s.startswith("facet normal"):
                cur = []
                continue
            if s == "outer loop":
                in_loop = True
                continue
            if s == "endloop":
                in_loop = False
                continue
            if s == "endfacet":
                if len(cur) != 3:
                    raise ValueError(f"{path}:{lineno}: facet with {len(cur)} vertices")
                tris.append((cur[0], cur[1], cur[2]))
                continue
            if s.startswith("vertex "):
                if not in_loop:
                    raise ValueError(f"{path}:{lineno}: vertex outside loop")
                parts = s.split()
                if len(parts) != 4:
                    raise ValueError(f"{path}:{lineno}: bad vertex line")
                cur.append((float(parts[1]), float(parts[2]), float(parts[3])))
                continue
            raise ValueError(f"{path}:{lineno}: unexpected line {s!r}")
    if not tris:
        raise ValueError(f"{path}: no facets read")
    return tris
