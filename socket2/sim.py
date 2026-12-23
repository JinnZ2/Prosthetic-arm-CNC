# written by: DeepSeek (Perplexity scheduled task) (DeepSeek V4.1 Flash 1214) · WO-CURRENCY1E · 2026-12-23
"""Minimal G-code dry-run checker for socket2 (WO-CURRENCY1E, build step 4).

This is NOT a machine controller and not a third-party G-code simulator.
It reads the subset of G-code that gcode.py writes (G0/G1/G2/G3, G17,
G20/G21, G90/G91, G94, F, S, I, J, X, Y, Z, M codes ignored), follows the
tool tip, and reports:

  * whether every move stays inside a stated box (out-of-bounds check)
  * whether each arc's start and end radii agree with its centre
  * whether every cutting move has a feed
  * extents, cutting length, rapid length, and a first-order cut time

It does not model cutter geometry, machine dynamics, tool changes,
work offsets or soft limits beyond the box the caller states. A clean
result here means the text is well formed and inside the stated box; it
does not mean the cut is safe on any machine.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

_WORD = re.compile(r"([A-Za-z])\s*([-+]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+))")


@dataclass
class Bounds:
    xmin: float
    xmax: float
    ymin: float
    ymax: float
    zmin: float
    zmax: float


@dataclass
class SimResult:
    ok: bool
    violations: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    extents: Dict[str, Tuple[float, float]] = field(default_factory=dict)
    moves: int = 0
    arcs: int = 0
    arc_radius_max_error_mm: float = 0.0
    cut_length_mm: float = 0.0
    rapid_length_mm: float = 0.0
    cut_time_min: float = 0.0
    feed_set: bool = False


def _strip_comments(line: str) -> str:
    line = line.split(";", 1)[0]
    out = []
    depth = 0
    for ch in line:
        if ch == "(":
            depth += 1
        elif ch == ")":
            if depth > 0:
                depth -= 1
        elif depth == 0:
            out.append(ch)
    return "".join(out)


def simulate(
    gcode_text: str,
    bounds: Bounds,
    start: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    arc_tol_mm: float = 0.05,
    arc_sample_deg: float = 2.0,
) -> SimResult:
    res = SimResult(ok=True)
    pos = [float(start[0]), float(start[1]), float(start[2])]
    ext = {
        "x": [pos[0], pos[0]],
        "y": [pos[1], pos[1]],
        "z": [pos[2], pos[2]],
    }
    mode = None  # None (no motion yet), 0, 1, 2, 3
    absolute = True
    units_mm = True
    feed = None
    arc_center = [0.0, 0.0]

    def note_move(newpos, lin_len, is_cut, this_feed, lineno):
        res.moves += 1
        for k, axis in enumerate("xyz"):
            lo, hi = ext[axis]
            if newpos[k] < lo:
                ext[axis][0] = newpos[k]
            if newpos[k] > hi:
                ext[axis][1] = newpos[k]
        lim = (
            ("x", bounds.xmin, bounds.xmax),
            ("y", bounds.ymin, bounds.ymax),
            ("z", bounds.zmin, bounds.zmax),
        )
        for k, (axis, lo, hi) in enumerate(lim):
            v = newpos[k]
            if v < lo - 1e-9 or v > hi + 1e-9:
                res.violations.append(
                    f"line {lineno}: out of bounds on {axis.upper()}: {v:.3f} "
                    f"not in [{lo}, {hi}]"
                )
        if is_cut:
            res.cut_length_mm += lin_len
            if this_feed is None or this_feed <= 0:
                res.violations.append(f"line {lineno}: cutting move with no feed set")
            else:
                res.cut_time_min += lin_len / this_feed
        else:
            res.rapid_length_mm += lin_len

    for lineno, raw in enumerate(gcode_text.splitlines(), 1):
        s = _strip_comments(raw).strip()
        if not s or s == "%":
            continue
        words = [(m.group(1).upper(), float(m.group(2))) for m in _WORD.finditer(s)]
        if not words:
            res.warnings.append(f"line {lineno}: no words recognised: {raw.strip()!r}")
            continue
        # first pass: modal words
        motion = None
        new_xy = None
        new_xyz_request = {}
        for letter, val in words:
            if letter == "G":
                g = int(round(val))
                if g == 0:
                    motion = 0
                elif g == 1:
                    motion = 1
                elif g == 2:
                    motion = 2
                elif g == 3:
                    motion = 3
                elif g == 17:
                    pass
                elif g == 20:
                    res.violations.append(f"line {lineno}: G20 inches not supported")
                elif g == 21:
                    units_mm = True
                elif g == 90:
                    absolute = True
                elif g == 91:
                    absolute = False
                elif g == 94:
                    pass
                elif g == 4:
                    res.warnings.append(f"line {lineno}: G4 dwell ignored")
                else:
                    res.warnings.append(f"line {lineno}: G{g} not modelled")
            elif letter == "M":
                pass
            elif letter == "F":
                feed = val
                res.feed_set = True
            elif letter == "S":
                pass
            elif letter in ("X", "Y", "Z"):
                new_xyz_request[letter] = val
            elif letter in ("I", "J"):
                arc_center[0 if letter == "I" else 1] = val
            else:
                res.warnings.append(f"line {lineno}: word {letter}{val} ignored")
        if motion is not None:
            mode = motion
        if not new_xyz_request:
            continue
        if mode is None:
            res.violations.append(f"line {lineno}: coordinates with no motion mode")
            continue
        target = [pos[0], pos[1], pos[2]]
        for k, axis in enumerate("XYZ"):
            if axis in new_xyz_request:
                v = new_xyz_request[axis]
                if absolute:
                    target[k] = v
                else:
                    target[k] = pos[k] + v
        if mode == 0:
            lin = math.dist(pos, target)
            note_move(target, lin, False, feed, lineno)
            pos = target
        elif mode == 1:
            lin = math.dist(pos, target)
            note_move(target, lin, True, feed, lineno)
            pos = target
        elif mode in (2, 3):
            cx = pos[0] + arc_center[0]
            cy = pos[1] + arc_center[1]
            r1 = math.hypot(pos[0] - cx, pos[1] - cy)
            r2 = math.hypot(target[0] - cx, target[1] - cy)
            err = abs(r1 - r2)
            res.arcs += 1
            if err > res.arc_radius_max_error_mm:
                res.arc_radius_max_error_mm = err
            if err > arc_tol_mm:
                res.violations.append(
                    f"line {lineno}: arc radius mismatch start {r1:.4f} end {r2:.4f} (err {err:.4f})"
                )
            if r1 <= 1e-12:
                res.violations.append(f"line {lineno}: arc with zero radius")
            a0 = math.degrees(math.atan2(pos[1] - cy, pos[0] - cx))
            a1 = math.degrees(math.atan2(target[1] - cy, target[0] - cx))
            same = (
                abs(target[0] - pos[0]) < 1e-9
                and abs(target[1] - pos[1]) < 1e-9
            )
            if mode == 2:  # clockwise
                sweep = (a0 - a1) % 360.0
            else:
                sweep = (a1 - a0) % 360.0
            if same or sweep < 1e-9:
                sweep = 360.0
            n_seg = max(2, int(math.ceil(sweep / arc_sample_deg)))
            prev = list(pos)
            arc_len = 0.0
            for k in range(1, n_seg + 1):
                t = k / n_seg
                ang = math.radians(a0 + (-sweep if mode == 2 else sweep) * t)
                if k == n_seg:
                    p = list(target)
                else:
                    rr = r1 + (r2 - r1) * t
                    p = [cx + rr * math.cos(ang), cy + rr * math.sin(ang), pos[2] + (target[2] - pos[2]) * t]
                seg = math.dist(prev, p)
                arc_len += seg
                for axis_idx, axis in enumerate("xyz"):
                    lo, hi = ext[axis]
                    if p[axis_idx] < lo:
                        ext[axis][0] = p[axis_idx]
                    if p[axis_idx] > hi:
                        ext[axis][1] = p[axis_idx]
                    lo_b, hi_b = (
                        (bounds.xmin, bounds.xmax),
                        (bounds.ymin, bounds.ymax),
                        (bounds.zmin, bounds.zmax),
                    )[axis_idx]
                    if p[axis_idx] < lo_b - 1e-9 or p[axis_idx] > hi_b + 1e-9:
                        res.violations.append(
                            f"line {lineno}: arc out of bounds on {axis.upper()}: "
                            f"{p[axis_idx]:.3f} not in [{lo_b}, {hi_b}]"
                        )
                prev = p
            res.moves += 1
            res.cut_length_mm += arc_len
            if feed is None or feed <= 0:
                res.violations.append(f"line {lineno}: cutting arc with no feed set")
            else:
                res.cut_time_min += arc_len / feed
            pos = target
    res.extents = {
        "x": (ext["x"][0], ext["x"][1]),
        "y": (ext["y"][0], ext["y"][1]),
        "z": (ext["z"][0], ext["z"][1]),
    }
    res.ok = not res.violations
    if not units_mm:
        res.warnings.append("units were never set to mm (G21)")
    return res


def format_report(res: SimResult) -> str:
    lines = [
        f"ok: {res.ok}",
        f"violations: {len(res.violations)}",
    ]
    for v in res.violations[:20]:
        lines.append(f"  VIOLATION {v}")
    if len(res.violations) > 20:
        lines.append(f"  ... and {len(res.violations) - 20} more")
    for w in res.warnings[:20]:
        lines.append(f"  WARNING {w}")
    ex = res.extents
    if ex:
        lines.append(
            "extents mm: X[{:.3f}, {:.3f}] Y[{:.3f}, {:.3f}] Z[{:.3f}, {:.3f}]".format(
                ex["x"][0], ex["x"][1], ex["y"][0], ex["y"][1], ex["z"][0], ex["z"][1]
            )
        )
    lines.append(
        f"moves: {res.moves}, arcs: {res.arcs}, arc radius max error mm: {res.arc_radius_max_error_mm:.6f}"
    )
    lines.append(
        f"cut length mm: {res.cut_length_mm:.1f}, rapid length mm: {res.rapid_length_mm:.1f}, "
        f"cut time at programmed feed min: {res.cut_time_min:.1f} (DERIVED: length/feed, ignores accel, rapids, tool changes)"
    )
    return "\n".join(lines)
