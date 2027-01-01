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

import bisect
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

# Depth step in which coverage follows a sloping feed move.
SLOPE_STEP_MM = 0.1


def _clear_depths(spans: List[Tuple[float, float, float]], outer: float) -> List[Tuple[float, float]]:
    """Depth that is clear all the way in from the billet edge, without a grid.

    spans are (inner radius, outer radius, depth) of single cutting moves along
    one ray from the mould axis. Returns [(r, depth), ...], r falling: everything from r out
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


def _disc_on_ray(x: float, y: float, a: float, c: float, s: float):
    """Radii that a disc of radius a at (x, y) covers on the ray (c, s), or None."""
    side = c * y - s * x
    if abs(side) > a:
        return None
    mid = c * x + s * y
    half = math.sqrt(a * a - side * side)
    return mid - half, mid + half


def _sweep_on_ray(x0: float, y0: float, x1: float, y1: float, a: float, c: float, s: float):
    """Radii that a disc of radius a covers on the ray (c, s) while its centre
    moves straight from (x0, y0) to (x1, y1), or None. The swept area is convex,
    so the answer is one interval."""
    hits = [h for h in (_disc_on_ray(x0, y0, a, c, s), _disc_on_ray(x1, y1, a, c, s)) if h]
    length = math.hypot(x1 - x0, y1 - y0)
    if length > 1e-12:
        ex, ey = (x1 - x0) / length, (y1 - y0) / length
        lo, hi = -math.inf, math.inf
        # along the move: 0 .. length; across it: -a .. a
        for k, b, low, high in (
            (c * ex + s * ey, x0 * ex + y0 * ey, 0.0, length),
            (s * ex - c * ey, y0 * ex - x0 * ey, -a, a),
        ):
            if abs(k) < 1e-12:
                if not low <= -b <= high:
                    lo, hi = 1.0, 0.0
                    break
                continue
            t0, t1 = (low + b) / k, (high + b) / k
            lo, hi = max(lo, min(t0, t1)), min(hi, max(t0, t1))
        if lo <= hi:
            hits.append((lo, hi))
    if not hits:
        return None
    return min(h[0] for h in hits), max(h[1] for h in hits)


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
    billet edge, to be cleared to less than coverage_tol_mm short of its depth:
    the step that finishing passes at separate depths leave on a tapered form.

    Two models run side by side:

    * Engagement and rapid height use the radial grid. A cell belongs to the
      billet when its inner edge is inside the billet radius. Cells are sampled
      at their centres, the outermost one just inside the billet edge.
    * Final coverage uses no grid. It is judged along single rays from the mould
      axis. On each ray the form is read at that angle, and the radii that every
      feed move clears are worked out at that same angle, from the full path of
      the tool and not from samples of it. Their union must run without a gap
      from the form to the billet edge, at every scanned depth. A ring at the
      billet edge, a skin against the form or a fin between two passes is
      therefore seen on that ray whatever its width, and a cut at a
      neighbouring angle never stands in for it. A sloping move is taken in
      pieces of SLOPE_STEP_MM depth or less, each at its shallower end.

    form_skin_tol_mm is the skin that may stay on the form: 0.1 mm. gcode.py
    finishes in straight 5 degree moves, and where a coarse scan leaves an
    inside corner between two of them, metal really stays there. Strong ovals
    scanned at 5 to 11 angles can leave more than 0.1 mm and are refused. The
    allowance never covers more than half of what lies between form and
    billet edge, so an untouched ring is refused however narrow it is.
    max_form_skin_mm reports what was found, measured along the ray.

    The rays run through the centre and both edges of every angular bin, at
    steps of form_theta_step_deg or less between them, and at every angle in
    form_angles_deg. Pass the angles where the form has corners (gcode.py passes
    the scan angles). One violation per angular bin is reported, on its worst ray.

    Still coarse: nothing is read between two rays. A valley or a fin that fits
    between them (0.5 degrees, 0.35 mm of arc at radius 40) can stay unseen.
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

    # coverage rays: angle in degrees, and what the feed moves clear along each
    n_read = int(math.ceil(dth / form_theta_step_deg - 1e-9))
    # the bin centre comes first, so it is the one reported when rays tie
    bin_angles = [
        [(j + 0.5) * dth] + [(j + i / n_read) * dth % 360.0 for i in range(n_read + 1)]
        for j in range(nt)
    ]
    for angle in form_angles_deg:
        bin_angles[int(angle % 360.0 / dth) % nt].append(angle % 360.0)
    ray_angles = sorted({round(angle, 9) for angles in bin_angles for angle in angles})
    ray_index = {angle: i for i, angle in enumerate(ray_angles)}
    ray_dirs = [(math.cos(math.radians(t)), math.sin(math.radians(t))) for t in ray_angles]
    spans: List[List[Tuple[float, float, float]]] = [[] for _ in ray_angles]

    def rays_between(t0: float, t1: float):
        """Indices of the rays from angle t0 round to t1 >= t0, in degrees."""
        if t1 - t0 >= 360.0:
            return range(len(ray_angles))
        t1 -= math.floor(t0 / 360.0) * 360.0
        t0 %= 360.0
        i0 = bisect.bisect_left(ray_angles, t0 - 1e-9)
        if t1 < 360.0 - 1e-9:
            return range(i0, bisect.bisect_right(ray_angles, t1 + 1e-9))
        return [*range(i0, len(ray_angles)),
                *range(min(i0, bisect.bisect_right(ray_angles, t1 - 360.0 + 1e-9)))]

    def record_line(p0, p1, d: float):
        """Keep what a straight move from p0 to p1 clears to depth d, on every ray."""
        ex, ey = p1[0] - p0[0], p1[1] - p0[1]
        length2 = ex * ex + ey * ey
        t = min(1.0, max(0.0, -(p0[0] * ex + p0[1] * ey) / length2)) if length2 > 0.0 else 0.0
        if math.hypot(p0[0] + t * ex, p0[1] + t * ey) <= a + 1e-9:
            rays = range(len(ray_angles))  # the tool covers the axis on the way
        else:
            phi0 = math.degrees(math.atan2(p0[1], p0[0]))
            turn = (math.degrees(math.atan2(p1[1], p1[0])) - phi0 + 180.0) % 360.0 - 180.0
            w0 = math.degrees(math.asin(a / math.hypot(p0[0], p0[1])))
            w1 = math.degrees(math.asin(a / math.hypot(p1[0], p1[1])))
            rays = rays_between(phi0 + min(-w0, turn - w1), phi0 + max(w0, turn + w1))
        for i in rays:
            hit = _sweep_on_ray(p0[0], p0[1], p1[0], p1[1], a, *ray_dirs[i])
            if hit and hit[1] > 0.0:
                spans[i].append((hit[0] - EDGE_SLACK_MM, hit[1] + EDGE_SLACK_MM, d))

    def record_piece(p0, p1):
        """One piece of a feed move: all of it to its shallower end, plus the deeper end."""
        d0, d1 = -p0[2], -p1[2]
        if min(d0, d1) > 1e-12 and (d0 == d1 or math.dist(p0[:2], p1[:2]) > 1e-12):
            record_line(p0, p1, min(d0, d1))
        if abs(d0 - d1) > 1e-12 and max(d0, d1) > 1e-12:
            deep = p0 if d0 > d1 else p1
            record_line(deep, deep, max(d0, d1))

    def record_arc(p0, p1, cx, cy, r0, r1, a0, sweep):
        """A feed arc; sweep in degrees, positive counter-clockwise."""
        if abs(p0[2] - p1[2]) <= 1e-12 and max(math.hypot(cx, cy), abs(r0 - r1)) <= 1e-9 and r0 > a:
            # level and round the mould axis: the same radii on every ray it passes
            if -p0[2] > 1e-12:
                for i in rays_between(min(a0, a0 + sweep), max(a0, a0 + sweep)):
                    spans[i].append((r0 - a - EDGE_SLACK_MM, r0 + a + EDGE_SLACK_MM, -p0[2]))
                record_line(p0, p0, -p0[2])
                record_line(p1, p1, -p1[2])
            return
        # chords that stay within half of EDGE_SLACK_MM of the arc
        big = max(r0, r1, 1e-9)
        step = 2.0 * math.degrees(math.acos(max(0.0, 1.0 - 0.5 * EDGE_SLACK_MM / big)))
        n = max(1, int(math.ceil(max(
            abs(sweep) / min(step, arc_sample_deg), abs(p0[2] - p1[2]) / SLOPE_STEP_MM))))
        last = p0
        for k in range(1, n + 1):
            t = k / n
            ang, rr = math.radians(a0 + sweep * t), r0 + (r1 - r0) * t
            here = p1 if k == n else (
                cx + rr * math.cos(ang), cy + rr * math.sin(ang), p0[2] + (p1[2] - p0[2]) * t
            )
            record_piece(last, here)
            last = here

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
            if mode == 1:
                m = max(1, int(math.ceil(abs(target[2] - pos[2]) / SLOPE_STEP_MM - 1e-9)))
                at = [
                    tuple(pos[q] + (target[q] - pos[q]) * k / m for q in range(3))
                    for k in range(m + 1)
                ]
                for k in range(m):
                    record_piece(at[k], at[k + 1])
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
            record_arc(pos, target, cx, cy, r1, r2, a0, -sweep if mode == 2 else sweep)
        pos = target

    # ---- coverage: everything outside the design surface must be cleared ----
    # Judged ray by ray on the recorded feed moves, not on the radial grid.
    coverage_violations = 0
    nd = max(2, int(math.ceil(stock_height_mm / depth_scan_step_mm)) + 1)
    zgrid = [stock_height_mm * k / (nd - 1) for k in range(nd)]
    ray_clear = [_clear_depths(moves, stock_radius_mm) for moves in spans]
    for j in range(nt):
        theta = (j + 0.5) * dth
        clear = ray_clear[ray_index[round(theta, 9)]]
        for k in range(1, nd):
            mid = (zgrid[k - 1] + zgrid[k]) / 2.0
            r = min([stock_radius_mm] + [r_in for r_in, depth in clear if depth >= mid])
            r = min(stock_radius_mm, max(r, surface_radius_at(mid, theta)))
            res.cleared_volume_mm3 += (
                math.pi * (stock_radius_mm ** 2 - r * r) / nt * (zgrid[k] - zgrid[k - 1])
            )
        worst = None
        for at in bin_angles[j]:
            clear = ray_clear[ray_index[round(at, 9)]]
            # also right where the step below each cleared level is used up: there
            # the next pass has to reach the form at its own depth
            steps = {depth + coverage_tol_mm for _, depth in clear} | {coverage_tol_mm}
            for d in sorted(steps.union(zgrid)):
                if d > stock_height_mm:
                    break
                form = surface_radius_at(d, at)
                ring = stock_radius_mm - form
                if ring <= 1e-9:
                    continue
                need = d - coverage_tol_mm + 1e-6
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
        if short > coverage_tol_mm - 1e-6 and coverage_violations < _COVERAGE_VIOLATION_CAP:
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
