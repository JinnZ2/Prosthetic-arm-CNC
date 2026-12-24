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

import heapq
import math
import re
from dataclasses import dataclass, field
from typing import Dict, List, Sequence, Tuple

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


# ---------------------------------------------------------------------------
# Stock-aware regression checker (repair 1, after GPT review F2, 2026-12-23)
# ---------------------------------------------------------------------------
#
# simulate() above checks text, arcs and bounds only; it has no notion of
# material. This second checker adds a coarse stock model so that two failure
# modes the review found are caught by the code itself:
#
#   * a cutting move that enters material axially deeper than a stated limit
#     (a direct plunge), and
#   * a rapid move that passes below the cleared floor (through material);
#   * material left outside the design surface at the end (an uncleared stock
#     band).
#
# Model: the stock is a round billet of radius `stock_radius_mm`, top at
# Z = 0, bottom at Z = -stock_height_mm. It is held as a height map on a
# polar grid (radial bins of `radial_bin_mm`, `angular_bins` angular bins):
# H[ir][ith] is the greatest depth (mm below the top) to which material has
# been removed in that bin. A tool of radius a with bottom at depth d removes
# material down to depth d in every bin its disc covers.
#
# This is still a coarse geometric model, NOT a machine or CAM simulation:
# it does not model cutter deflection, flute length, chip evacuation, tool
# holder clearance, spindle load, or surface finish, and its bins quantise
# the geometry (0.5 mm radially, 5 deg angularly by default).
@dataclass
class StockResult:
    ok: bool = True
    violations: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    samples: int = 0
    max_engagement_mm: float = 0.0
    max_engagement_detail: str = ""
    max_coverage_shortfall_mm: float = 0.0
    max_shortfall_detail: str = ""
    max_form_skin_mm: float = 0.0
    radial_bins: int = 0
    angular_bins: int = 0
    cleared_volume_mm3: float = 0.0
    stock_volume_mm3: float = 0.0


_MOVE_VIOLATION_CAP = 40
_COVERAGE_VIOLATION_CAP = 40

# Every tool position is credited this much beyond its true edge, in and out.
# Generated programs carry three decimals, so a pass meant to end on the form or
# on the billet edge can land up to about 0.0007 mm to one side of it.
EDGE_SLACK_MM = 0.001


def _clear_depths(spans: List[Tuple[float, float, float]], outer: float) -> List[Tuple[float, float]]:
    """Depth that is clear all the way in from the billet edge, without a grid.

    spans are (inner radius, outer radius, depth) of single tool positions along
    one angular bin. Returns [(r, depth), ...], r falling: everything from r out
    to `outer` is cleared to at least depth. Depth falls along the list too.
    """
    # deepest first, extend the union that is connected to the billet edge
    out: List[Tuple[float, float]] = []
    reach = outer
    waiting: List[Tuple[float, float]] = []  # heap on -outer radius
    for lo, hi, depth in sorted(spans, key=lambda t: -t[2]):
        heapq.heappush(waiting, (-hi, lo))
        moved = False
        while waiting and -waiting[0][0] >= reach:
            inner = heapq.heappop(waiting)[1]
            if inner < reach:
                reach = inner
                moved = True
        if moved:
            if out and out[-1][1] == depth:
                out[-1] = (reach, depth)
            else:
                out.append((reach, depth))
    return out


def simulate_stock(
    gcode_text: str,
    *,
    stock_radius_mm: float,
    stock_height_mm: float,
    tool_diameter_mm: float,
    max_engagement_mm: float,
    surface_radius_at,
    coverage_tol_mm: float = 2.0,
    radial_bin_mm: float = 0.5,
    angular_bins: int = 72,
    sample_step_mm: float = 1.0,
    arc_sample_deg: float = 2.0,
    depth_scan_step_mm: float = 0.5,
    form_skin_tol_mm: float = 0.1,
    form_theta_step_deg: float = 0.5,
    form_angles_deg: Sequence[float] = (),
) -> StockResult:
    """Check axial engagement, rapid height and final coverage against a stock model.

    surface_radius_at(depth_mm, theta_deg) -> float gives the design surface
    radius (the mould form, no allowance) at a depth below the stock top and
    an angle. Coverage requires everything outside that surface, out to the
    billet edge, to be cleared to its depth within coverage_tol_mm.

    Two models run side by side:

    * Engagement and rapid height use the radial grid. A cell belongs to the
      billet when its inner edge is inside the billet radius. Cells are sampled
      at their centres, the outermost one just inside the billet edge.
    * Final coverage uses no radial grid. The radii each tool position clears
      are kept per angular bin, and their union must run without a gap from the
      form to the billet edge, at every scanned depth. A ring at the billet
      edge, a skin against the form or a fin between two passes is therefore
      seen whatever its width and whatever radial_bin_mm is.

    form_skin_tol_mm is the skin that may stay on the form: 0.1 mm. gcode.py
    finishes in straight 5 degree moves, and where a coarse scan leaves an
    inside corner between two of them, metal really stays there. Strong ovals
    scanned at 5 to 11 angles can leave more than 0.1 mm and are refused. The
    allowance never covers more than half of what lies between form and
    billet edge, so an untouched ring is refused however narrow it is.
    max_form_skin_mm reports what was found.

    The form is read across each angular bin, both edges included, at steps of
    form_theta_step_deg or less, and at every angle in form_angles_deg; the
    lowest reading in the bin counts. Pass the angles where the form has corners
    (gcode.py passes the scan angles): a form that runs straight between them is
    then read exactly. Without them, a valley narrower than the step (0.5
    degrees, 0.35 mm of arc at radius 40) can lie between two readings unseen.

    Still coarse: an angular bin counts as cleared at a radius when a tool
    position reaches any part of it.
    """
    if tool_diameter_mm <= 0 or stock_radius_mm <= 0 or stock_height_mm <= 0:
        raise ValueError("stock dimensions and tool diameter must be positive")
    if form_theta_step_deg <= 0:
        raise ValueError("form_theta_step_deg must be positive")
    a = tool_diameter_mm / 2.0
    dr = radial_bin_mm
    nr = int(math.ceil((stock_radius_mm + a + 1.0) / dr))
    nt = angular_bins
    dth = 360.0 / nt
    H = [[0.0] * nt for _ in range(nr)]
    res = StockResult(radial_bins=nr, angular_bins=nt)
    move_violations = 0

    spans: List[List[Tuple[float, float, float]]] = [[] for _ in range(nt)]

    def record_span(x: float, y: float, d: float):
        """Keep the radii this tool position clears to depth d, per angular bin."""
        rp = math.hypot(x, y)
        if rp - a > stock_radius_mm + EDGE_SLACK_MM:
            return
        phi = math.degrees(math.atan2(y, x)) % 360.0
        reach = 180.0 if rp <= a else math.degrees(math.asin(a / rp))
        j0 = int(math.floor((phi - reach) / dth))
        j1 = int(math.floor((phi + reach) / dth))
        for jj in range(j0, min(j1, j0 + nt - 1) + 1):
            # nearest angle inside the bin, the same rule covered() applies
            off = math.radians(max(0.0, jj * dth - phi, phi - (jj + 1) * dth))
            side = rp * math.sin(off)
            if side > a:
                continue
            half = math.sqrt(a * a - side * side)
            mid = rp * math.cos(off)
            if mid + half > 0.0:
                spans[jj % nt].append((mid - half - EDGE_SLACK_MM, mid + half + EDGE_SLACK_MM, d))

    def in_billet(ir: int) -> bool:
        """True when radial cell ir has positive area inside the billet."""
        return ir * dr < stock_radius_mm

    def cell_sample_radius(ir: int) -> float:
        """Cell centre; in the outermost billet cell, just inside the billet edge."""
        if (ir + 1) * dr >= stock_radius_mm:
            return max(ir * dr, stock_radius_mm - EDGE_SLACK_MM)
        return (ir + 0.5) * dr

    def covered(x: float, y: float):
        rp = math.hypot(x, y)
        phi = math.degrees(math.atan2(y, x)) % 360.0
        ir0 = max(0, int((rp - a) / dr))
        ir1 = min(nr - 1, int((rp + a) / dr) + 1)
        out = []
        for ir in range(ir0, ir1 + 1):
            if not in_billet(ir):
                continue  # no cell area inside the billet: air
            rc = cell_sample_radius(ir)
            if rc <= a - rp + 1e-12:
                j0, j1 = 0, nt - 1
            elif abs(rc - rp) <= a + 1e-12:
                if rp < 1e-12 or rc < 1e-12:
                    j0, j1 = 0, nt - 1
                else:
                    c = (rp * rp + rc * rc - a * a) / (2.0 * rp * rc)
                    c = max(-1.0, min(1.0, c))
                    beta = math.degrees(math.acos(c))
                    j0 = int(math.floor((phi - beta) / dth))
                    j1 = int(math.floor((phi + beta) / dth))
                    if j1 < j0:
                        j1 = j0
            else:
                continue
            for jj in range(j0, j1 + 1):
                out.append((ir, jj % nt))
        return out

    def apply_sample(x: float, y: float, z: float, cutting: bool, lineno: int):
        nonlocal move_violations
        res.samples += 1
        d = -z
        if d <= 1e-12:
            return
        if cutting:
            record_span(x, y, d)
        for ir, jj in covered(x, y):
            h = H[ir][jj]
            rc = cell_sample_radius(ir)
            if cutting:
                eng = d - h
                if eng > res.max_engagement_mm:
                    res.max_engagement_mm = eng
                    res.max_engagement_detail = (
                        f"line {lineno}: tool bottom {d:.3f} mm deep over a floor at "
                        f"{h:.3f} mm, radius {rc:.2f} mm, theta {((jj + 0.5) * dth):.1f} deg"
                    )
                if eng > max_engagement_mm + 1e-6 and move_violations < _MOVE_VIOLATION_CAP:
                    move_violations += 1
                    res.violations.append(
                        f"line {lineno}: axial engagement {eng:.3f} mm exceeds limit "
                        f"{max_engagement_mm:.3f} mm (tool bottom {d:.3f} mm, floor {h:.3f} mm, "
                        f"radius {rc:.2f} mm, theta {((jj + 0.5) * dth):.1f} deg)"
                    )
                if d > h:
                    H[ir][jj] = d
            else:
                if d > h + 1e-6 and move_violations < _MOVE_VIOLATION_CAP:
                    move_violations += 1
                    res.violations.append(
                        f"line {lineno}: rapid passes below the cleared floor "
                        f"(depth {d:.3f} mm, floor {h:.3f} mm, radius {rc:.2f} mm, "
                        f"theta {((jj + 0.5) * dth):.1f} deg)"
                    )

    pos = [0.0, 0.0, 0.0]
    mode = None
    absolute = True
    arc_center = [0.0, 0.0]
    for lineno, raw in enumerate(gcode_text.splitlines(), 1):
        s = _strip_comments(raw).strip()
        if not s or s == "%":
            continue
        words = [(m.group(1).upper(), float(m.group(2))) for m in _WORD.finditer(s)]
        if not words:
            continue
        motion = None
        req = {}
        for letter, val in words:
            if letter == "G":
                g = int(round(val))
                if g in (0, 1, 2, 3):
                    motion = g
                elif g == 90:
                    absolute = True
                elif g == 91:
                    absolute = False
                elif g == 20:
                    res.warnings.append(f"line {lineno}: G20 inches not modelled")
            elif letter in ("X", "Y", "Z"):
                req[letter] = val
            elif letter in ("I", "J"):
                arc_center[0 if letter == "I" else 1] = val
        if motion is not None:
            mode = motion
        if not req:
            continue
        if mode is None:
            res.warnings.append(f"line {lineno}: coordinates with no motion mode")
            continue
        target = [pos[0], pos[1], pos[2]]
        for k, axis in enumerate("XYZ"):
            if axis in req:
                target[k] = req[axis] if absolute else pos[k] + req[axis]
        if mode in (0, 1):
            lin = math.dist(pos, target)
            n = max(1, int(math.ceil(lin / sample_step_mm)))
            for k in range(1, n + 1):
                t = k / n
                apply_sample(
                    pos[0] + (target[0] - pos[0]) * t,
                    pos[1] + (target[1] - pos[1]) * t,
                    pos[2] + (target[2] - pos[2]) * t,
                    mode == 1,
                    lineno,
                )
        else:
            cx = pos[0] + arc_center[0]
            cy = pos[1] + arc_center[1]
            r1 = math.hypot(pos[0] - cx, pos[1] - cy)
            r2 = math.hypot(target[0] - cx, target[1] - cy)
            a0 = math.degrees(math.atan2(pos[1] - cy, pos[0] - cx))
            a1 = math.degrees(math.atan2(target[1] - cy, target[0] - cx))
            same = abs(target[0] - pos[0]) < 1e-9 and abs(target[1] - pos[1]) < 1e-9
            sweep = ((a0 - a1) % 360.0) if mode == 2 else ((a1 - a0) % 360.0)
            if same or sweep < 1e-9:
                sweep = 360.0
            n = max(2, int(math.ceil(sweep / arc_sample_deg)))
            for k in range(1, n + 1):
                t = k / n
                if k == n:
                    apply_sample(target[0], target[1], target[2], True, lineno)
                else:
                    ang = math.radians(a0 + (-sweep if mode == 2 else sweep) * t)
                    rr = r1 + (r2 - r1) * t
                    apply_sample(
                        cx + rr * math.cos(ang),
                        cy + rr * math.sin(ang),
                        pos[2] + (target[2] - pos[2]) * t,
                        True,
                        lineno,
                    )
        pos = target

    # ---- coverage: everything outside the design surface must be cleared ----
    # Judged on the recorded tool positions, not on the radial grid.
    coverage_violations = 0
    nd = max(2, int(math.ceil(stock_height_mm / depth_scan_step_mm)) + 1)
    zgrid = [stock_height_mm * k / (nd - 1) for k in range(nd)]
    n_read = int(math.ceil(dth / form_theta_step_deg - 1e-9))
    # the bin centre comes first, so it is the one reported when readings tie
    readings = [
        [(j + 0.5) * dth] + [(j + i / n_read) * dth % 360.0 for i in range(n_read + 1)]
        for j in range(nt)
    ]
    for angle in form_angles_deg:
        readings[int(angle % 360.0 / dth) % nt].append(angle % 360.0)
    for j in range(nt):
        theta = (j + 0.5) * dth
        clear = _clear_depths(spans[j], stock_radius_mm)
        for k in range(1, nd):
            mid = (zgrid[k - 1] + zgrid[k]) / 2.0
            r = min([stock_radius_mm] + [r_in for r_in, depth in clear if depth >= mid])
            r = min(stock_radius_mm, max(r, surface_radius_at(mid, theta)))
            res.cleared_volume_mm3 += (
                math.pi * (stock_radius_mm ** 2 - r * r) / nt * (zgrid[k] - zgrid[k - 1])
            )
        worst = None
        for d in zgrid:
            form, at = min(
                ((surface_radius_at(d, a), a) for a in readings[j]), key=lambda t: t[0]
            )
            ring = stock_radius_mm - form
            if ring <= 1e-9:
                continue
            need = d - coverage_tol_mm - 1e-6
            if need > 0.0:
                r = stock_radius_mm
                for r_in, depth in clear:
                    if depth < need:
                        break
                    r = r_in
                res.max_form_skin_mm = max(res.max_form_skin_mm, min(r - form, ring))
            limit = form + min(form_skin_tol_mm, ring / 2.0)
            got = 0.0
            for r_in, depth in clear:
                if r_in <= limit:
                    got = depth
                    break
            if worst is None or d - got > worst[0]:
                worst = (d - got, d, got, form, at)
        if worst is None:
            continue
        short, d, got, form, at = worst
        if short > res.max_coverage_shortfall_mm:
            res.max_coverage_shortfall_mm = short
            res.max_shortfall_detail = (
                f"form radius {form:.3f} mm, theta {at:.1f} deg: clear out to the billet "
                f"edge down to {got:.3f} mm, material outside the form reaches {d:.3f} mm deep"
            )
        if short > coverage_tol_mm + 1e-6 and coverage_violations < _COVERAGE_VIOLATION_CAP:
            coverage_violations += 1
            res.violations.append(
                f"material left outside the form between radius {form:.3f} mm and the billet edge "
                f"{stock_radius_mm:.3f} mm, theta {at:.1f} deg: cleared to {got:.3f} mm, needs "
                f"{d:.3f} mm (short by {short:.3f} mm, tolerance {coverage_tol_mm:.3f} mm)"
            )
    res.stock_volume_mm3 = math.pi * stock_radius_mm ** 2 * stock_height_mm
    res.ok = not res.violations
    return res


def format_stock_report(res: StockResult) -> str:
    lines = [
        f"stock-aware check ok: {res.ok}",
        f"violations: {len(res.violations)}",
    ]
    for v in res.violations[:12]:
        lines.append(f"  VIOLATION {v}")
    if len(res.violations) > 12:
        lines.append(
            f"  ... and {len(res.violations) - 12} more (capped at {_MOVE_VIOLATION_CAP} move + "
            f"{_COVERAGE_VIOLATION_CAP} coverage violations)"
        )
    lines.append(
        f"max axial engagement mm: {res.max_engagement_mm:.3f}"
        + (f" ({res.max_engagement_detail})" if res.max_engagement_detail else "")
    )
    lines.append(
        f"max coverage shortfall mm: {res.max_coverage_shortfall_mm:.3f}"
        + (f" ({res.max_shortfall_detail})" if res.max_shortfall_detail else "")
    )
    lines.append(f"max skin left on the form mm: {res.max_form_skin_mm:.3f}")
    lines.append(
        f"grid: {res.radial_bins} radial x {res.angular_bins} angular bins, {res.samples} tool samples; "
        f"cleared volume {res.cleared_volume_mm3 / 1000.0:.1f} cm3 of stock {res.stock_volume_mm3 / 1000.0:.1f} cm3"
    )
    return "\n".join(lines)
