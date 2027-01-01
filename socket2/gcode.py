# written by: DeepSeek (Perplexity scheduled task) (DeepSeek V4.1 Flash 1214) · WO-CURRENCY1E · 2026-12-23
"""Positive-mould G-code for socket2 (WO-CURRENCY1E, build step 4b).

Mills a positive mould (the rectified limb form) from foam or wood on the
DIY-CNC machine, for laminating a socket over. Axis vertical along Z:

  work XY origin = mould axis (centre of the stock billet)
  work Z0        = stock top = the narrow end of the form
  Z goes negative with depth into the stock

Orientation: the circuit puts the narrow end of the profile at the top and
the wide end at the bottom, so the surface widens downward. That is what a
straight end mill on a vertical spindle can cut from above without the
tool body touching the wall above. A profile that narrows downward is an
undercut for this method; the generator stops with an error instead of
cutting it.

Roughing (rewritten after GPT review F2 of 2026-12-23) works level by level
from the top down:

  * levels are spaced at most `rough_stepdown_mm` apart;
  * at every level the WHOLE annulus from the level's target radius (widest
    rectified radius at that depth minus nothing, plus the radial allowance)
    out to the stock radius is cleared, by concentric full-circle passes
    spaced at most `rough_stepover_mm` apart;
  * every pass enters with a helical ramp: one revolution at cutting feed
    while Z descends from the previous level's floor to this level's depth,
    so the axial engagement of any cutting move never exceeds the stepdown
    and no pass plunges straight from clearance into fresh material. The
    tool then makes one full circle at the level depth to flatten the ramp.

Finishing traces the true rectified outline at every finish level with
short G1 moves at constant Z. The finishing contour at depth d reaches
tool_diameter outward from the surface at its own angle; the generator
therefore refuses a cross-section whose radius spread plus allowance is
wider than the tool diameter, because material between the contour disc and
the roughing staircase would be left uncut at the narrow angles.

Every generated program is checked twice before it is returned:

  1. sim.simulate        - text, arcs, feeds, and the machine envelope box;
  2. sim.simulate_stock  - stock-aware height map: axial engagement limit,
                           rapid height over the cleared floor, and final
                           coverage (nothing left outside the design form).

Neither is a machine simulation; see sim.py for what they do not model.

Machine envelope constants are read from DIY-CNC at
648f3c8a42fdf3d150993f4ccca4c0d51e0d7fea, scripts/linuxcnc_config.py
DEFAULT_CONFIG (OBSERVED 2026-12-23): x_travel 1524.0, y_travel 1016.0,
z_travel 152.4 mm. Tool diameter, stepover, feeds and spindle speed are
PROPOSED settings: this repository states no tool, and nothing here was
cut on a machine.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Tuple

from capture import LimbProfile
import sim as simmod

DIYCNC_X_TRAVEL_MM = 1524.0
DIYCNC_Y_TRAVEL_MM = 1016.0
DIYCNC_Z_TRAVEL_MM = 152.4

SIGN_LINE = (
    "written by: DeepSeek (Perplexity scheduled task) (DeepSeek V4.1 Flash 1214) "
    "· WO-CURRENCY1E · 2026-12-23"
)


class GcodeError(ValueError):
    """Raised when the profile cannot be milled by this method."""


@dataclass
class MouldParams:
    # PROPOSED settings, not machine readings and not cutting recommendations
    tool_diameter_mm: float = 12.0
    rough_stepover_mm: float = 6.0      # radial step between clearing passes
    rough_stepdown_mm: float = 6.0      # max axial depth of cut (level spacing and ramp descent)
    radial_allowance_mm: float = 0.5    # left outside the surface by roughing
    finish_stepover_mm: float = 2.0     # vertical depth step between finish contours
    finish_theta_step_deg: float = 5.0  # angular spacing of the finish polyline
    ramp_step_deg: float = 5.0          # angular spacing of the ramp helix polyline
    rough_feed_mm_min: float = 1200.0
    finish_feed_mm_min: float = 800.0
    plunge_feed_mm_min: float = 300.0
    spindle_rpm: int = 12000
    clearance_mm: float = 5.0           # safe Z above the stock top (Z0)
    monotonic_tol_mm: float = 0.05      # allowed narrowing before it is an undercut


def _levels(step: float, total: float) -> List[float]:
    out: List[float] = []
    d = step
    while d < total - 1e-9:
        out.append(d)
        d += step
    out.append(total)
    return out


def orient_profile(profile: LimbProfile) -> Tuple[float, float]:
    """Return (z_top, sign) so that z(d) = z_top + sign*d puts the narrow end up."""
    first = sum(profile.radii[0]) / profile.n_theta()
    last = sum(profile.radii[-1]) / profile.n_theta()
    if first <= last:
        return profile.zs[0], 1.0
    return profile.zs[-1], -1.0


def _theta_samples(step_deg: float) -> List[float]:
    n = int(round(360.0 / step_deg))
    if abs(n * step_deg - 360.0) > 1e-6:
        raise GcodeError("angular step must divide 360")
    return [k * step_deg for k in range(n)]


def generate_mould_gcode(
    profile: LimbProfile,
    params: MouldParams | None = None,
    program_name: str = "socket2_mould",
) -> Dict[str, object]:
    """Return {'gcode': text, 'summary': dict, 'sim': SimResult, 'stock': StockResult}."""
    p = params or MouldParams()
    if p.tool_diameter_mm <= 0:
        raise GcodeError("tool_diameter_mm must be positive")
    if p.rough_stepdown_mm <= 0 or p.rough_stepover_mm <= 0:
        raise GcodeError("roughing stepover and stepdown must be positive")
    if p.finish_stepover_mm <= 0 or p.finish_theta_step_deg <= 0:
        raise GcodeError("finish stepover and angular step must be positive")
    if p.ramp_step_deg <= 0 or abs(round(360.0 / p.ramp_step_deg) * p.ramp_step_deg - 360.0) > 1e-6:
        raise GcodeError("ramp_step_deg must divide 360")
    if p.radial_allowance_mm < 0:
        raise GcodeError("radial_allowance_mm cannot be negative")
    if p.rough_stepover_mm > p.tool_diameter_mm:
        raise GcodeError("rough_stepover_mm larger than the tool diameter leaves ridges")

    tool_r = p.tool_diameter_mm / 2.0
    z_top, sign = orient_profile(profile)
    z_lo, z_hi = profile.zs[0], profile.zs[-1]
    length = z_hi - z_lo
    if length <= 0:
        raise GcodeError("profile has no height")
    if length + p.clearance_mm > DIYCNC_Z_TRAVEL_MM + 1e-9:
        raise GcodeError(
            f"mould length {length:.1f} mm plus clearance {p.clearance_mm:.1f} mm "
            f"exceeds DIY-CNC Z travel {DIYCNC_Z_TRAVEL_MM} mm"
        )

    # cross-section spread: the finishing contour at depth d covers radii from
    # the local surface out to surface + tool_diameter; the roughing staircase
    # riser for an oval cross-section sits (max radius - min radius) plus the
    # allowance outside the local surface. If that exceeds the tool diameter,
    # the allowance wedge at narrow angles is never cut.
    worst_spread = 0.0
    for row in profile.radii:
        spread = max(row) - min(row)
        if spread > worst_spread:
            worst_spread = spread
    if worst_spread + p.radial_allowance_mm > p.tool_diameter_mm + 1e-9:
        raise GcodeError(
            f"cross-section spread {worst_spread:.2f} mm plus allowance "
            f"{p.radial_allowance_mm:.2f} mm exceeds tool diameter "
            f"{p.tool_diameter_mm:.1f} mm: the finishing contours cannot reach the "
            "roughing staircase at the narrow angles; use a smaller tool or a "
            "different roughing strategy"
        )

    theta_rough = _theta_samples(p.finish_theta_step_deg)

    def r_at_depth(d: float, theta_deg: float) -> float:
        return profile.radius_at(z_top + sign * d, theta_deg)

    # widening check: radius must not decrease with depth beyond tolerance
    worst = (0.0, 0.0, 0.0)
    depth_step_check = min(1.0, p.finish_stepover_mm)
    d = 0.0
    prev = {th: r_at_depth(0.0, th) for th in theta_rough}
    while d + depth_step_check <= length + 1e-9:
        d = min(d + depth_step_check, length)
        cur = {}
        for th in theta_rough:
            r = r_at_depth(d, th)
            cur[th] = r
            drop = prev[th] - r
            if drop > worst[0]:
                worst = (drop, d, th)
        prev = cur
        if d >= length:
            break
    if worst[0] > p.monotonic_tol_mm:
        raise GcodeError(
            "undercut: the surface narrows with depth by up to "
            f"{worst[0]:.3f} mm at depth {worst[1]:.1f} mm, theta {worst[2]:.1f} deg; "
            "a straight end mill on a vertical spindle would touch the wall above. "
            "This code does not generate that cut."
        )

    rough_depths = _levels(p.rough_stepdown_mm, length)
    finish_depths = [0.0] + _levels(p.finish_stepover_mm, length)

    def rt_at(d: float) -> float:
        """Roughing boundary at depth d: widest rectified radius plus allowance."""
        return max(r_at_depth(d, th) for th in theta_rough) + p.radial_allowance_mm

    # billet: the form at its widest (sampled over every rough and finish depth)
    stock_radius = max(rt_at(d) for d in set(rough_depths) | set(finish_depths) | {0.0, length})
    half_x = DIYCNC_X_TRAVEL_MM / 2.0
    half_y = DIYCNC_Y_TRAVEL_MM / 2.0
    if stock_radius > min(half_x, half_y):
        raise GcodeError(
            f"stock radius {stock_radius:.1f} mm does not fit the DIY-CNC XY travel"
        )

    def rough_pass_radii(d: float) -> List[float]:
        """Tool-centre radii for one level, outermost first, spacing <= stepover.

        The tool centre of the innermost pass sits at rt(d) + tool_r (inner
        edge on the allowance boundary); the outermost pass sits at
        stock_radius - tool_r (outer edge on the billet surface) unless that
        would lie inside the innermost pass, in which case a single pass at
        the innermost radius covers the whole annulus (its outer edge reaches
        past the billet surface).
        """
        rho_in = rt_at(d) + tool_r
        rho_hi = max(stock_radius - tool_r, rho_in)
        span = rho_hi - rho_in
        if span <= p.rough_stepover_mm + 1e-9:
            return [rho_hi]
        n = int(math.ceil(span / p.rough_stepover_mm))
        return [rho_hi - span * k / n for k in range(n + 1)]

    safe_z = p.clearance_mm
    fmt = "{:.3f}"
    L: List[str] = []
    add = L.append

    add(f"({program_name})")
    add(f"({SIGN_LINE})")
    add("(positive mould for laminating; axis vertical; work XY origin at mould axis; work Z0 = stock top = narrow end)")
    add(f"(stock: round billet radius {stock_radius:.3f} mm, height {length:.3f} mm, top at Z0; the program clears everything outside the form out to that radius, so a larger billet leaves an uncut outer ring)")
    add(f"(PROPOSED settings: tool diameter {p.tool_diameter_mm:.1f} mm flat end mill; rough stepover {p.rough_stepover_mm:.1f} mm radial, stepdown {p.rough_stepdown_mm:.1f} mm max axial cut; radial allowance {p.radial_allowance_mm:.2f} mm; finish stepover {p.finish_stepover_mm:.1f} mm vertical, angular step {p.finish_theta_step_deg:.1f} deg; ramp entry one revolution per rough pass; rough feed {p.rough_feed_mm_min:.0f}, finish feed {p.finish_feed_mm_min:.0f}, plunge {p.plunge_feed_mm_min:.0f} mm/min; spindle {p.spindle_rpm} rpm)")
    add("(safety: a socket carries body load. Nothing made from this code is for wear until it passes a structural test and a clinician fits it.)")
    add("G21")
    add("G90")
    add("G94")
    add("G17")
    add("G54")
    add(f"G0 Z{fmt.format(safe_z)}")
    add(f"S{int(p.spindle_rpm)} M3")

    # ---- roughing: level by level from the top down ---------------------
    n_ramp = int(round(360.0 / p.ramp_step_deg))
    rough_pass_count = 0
    prev_floor = 0.0
    for d in rough_depths:
        rt = rt_at(d)
        radii = rough_pass_radii(d)
        add(f"(rough level depth {d:.3f} mm: clear from radius {rt:.3f} mm out to stock radius {stock_radius:.3f} mm in {len(radii)} pass(es))")
        for rho in radii:
            rough_pass_count += 1
            add(f"(rough pass radius {rho:.3f} mm: ramp one revolution from Z{fmt.format(-prev_floor)} to Z{fmt.format(-d)}, then a full circle at depth)")
            add(f"G0 Z{fmt.format(safe_z)}")
            add(f"G0 X{fmt.format(rho)} Y0.000")
            add(f"G0 Z{fmt.format(-prev_floor)}")
            for k in range(1, n_ramp + 1):
                th = math.radians(k * p.ramp_step_deg)
                x = rho * math.cos(th)
                y = 0.0 if k == n_ramp else rho * math.sin(th)
                z = -(prev_floor + (d - prev_floor) * k / n_ramp)
                feed = f" F{fmt.format(p.rough_feed_mm_min)}" if k == 1 else ""
                add(f"G1 X{fmt.format(x)} Y{fmt.format(y)} Z{fmt.format(z)}{feed}")
            add(f"G2 X{fmt.format(-rho)} Y0.000 I{fmt.format(-rho)} J0.000")
            add(f"G2 X{fmt.format(rho)} Y0.000 I{fmt.format(rho)} J0.000")
        prev_floor = d
    add(f"G0 Z{fmt.format(safe_z)}")

    # ---- finishing ------------------------------------------------------
    finish_thetas = [k * p.finish_theta_step_deg for k in range(int(round(360.0 / p.finish_theta_step_deg)) + 1)]
    for d in finish_depths:
        add(f"(finish depth {d:.3f} mm)")
        r0 = r_at_depth(d, 0.0) + tool_r
        add(f"G0 Z{fmt.format(safe_z)}")
        add(f"G0 X{fmt.format(r0)} Y0.000")
        add(f"G1 Z{fmt.format(-d)} F{fmt.format(p.plunge_feed_mm_min)}")
        first = True
        for th in finish_thetas[1:]:
            r = r_at_depth(d, th) + tool_r
            a = math.radians(th)
            x = r * math.cos(a)
            y = 0.0 if th >= 360.0 - 1e-9 else r * math.sin(a)
            feed = f" F{fmt.format(p.finish_feed_mm_min)}" if first else ""
            add(f"G1 X{fmt.format(x)} Y{fmt.format(y)} Z{fmt.format(-d)}{feed}")
            first = False
    add(f"G0 Z{fmt.format(safe_z)}")
    add("G0 X0.000 Y0.000")
    add("M5")
    add("M30")
    text = "\n".join(L) + "\n"

    bounds = simmod.Bounds(
        xmin=-half_x,
        xmax=half_x,
        ymin=-half_y,
        ymax=half_y,
        zmin=-DIYCNC_Z_TRAVEL_MM,
        zmax=safe_z + 1e-6,
    )
    res = simmod.simulate(text, bounds, start=(0.0, 0.0, 0.0))
    if not res.ok:
        raise GcodeError(
            "generated G-code failed its own bounds dry run: "
            + "; ".join(res.violations[:5])
        )

    def surface_at(depth_mm: float, theta_deg: float) -> float:
        return r_at_depth(depth_mm, theta_deg)

    stock_res = simmod.simulate_stock(
        text,
        stock_radius_mm=stock_radius,
        stock_height_mm=length,
        tool_diameter_mm=p.tool_diameter_mm,
        max_engagement_mm=p.rough_stepdown_mm,
        surface_radius_at=surface_at,
        coverage_tol_mm=p.finish_stepover_mm,
        form_angles_deg=profile.thetas_deg,
    )
    if not stock_res.ok:
        raise GcodeError(
            "generated G-code failed its own stock-aware check: "
            + "; ".join(stock_res.violations[:5])
        )

    summary = {
        "length_mm": length,
        "narrow_end_z": z_top,
        "stock_radius_mm": stock_radius,
        "stock_height_mm": length,
        "rough_levels": len(rough_depths),
        "rough_passes": rough_pass_count,
        "finish_levels": len(finish_depths),
        "lines": len(L),
        "cut_length_mm": res.cut_length_mm,
        "cut_time_min_first_order": res.cut_time_min,
        "extents_mm": res.extents,
        "tool_diameter_mm": p.tool_diameter_mm,
        "rough_stepover_mm": p.rough_stepover_mm,
        "rough_stepdown_mm": p.rough_stepdown_mm,
        "radial_allowance_mm": p.radial_allowance_mm,
        "finish_stepover_mm": p.finish_stepover_mm,
        "finish_theta_step_deg": p.finish_theta_step_deg,
        "ramp_step_deg": p.ramp_step_deg,
        "cross_section_spread_mm": worst_spread,
        "max_axial_engagement_mm": stock_res.max_engagement_mm,
        "max_coverage_shortfall_mm": stock_res.max_coverage_shortfall_mm,
        "stock_check_ok": stock_res.ok,
        "feeds_mm_min": {
            "rough": p.rough_feed_mm_min,
            "finish": p.finish_feed_mm_min,
            "plunge": p.plunge_feed_mm_min,
        },
        "spindle_rpm": p.spindle_rpm,
        "envelope_mm": {
            "x_travel": DIYCNC_X_TRAVEL_MM,
            "y_travel": DIYCNC_Y_TRAVEL_MM,
            "z_travel": DIYCNC_Z_TRAVEL_MM,
        },
    }
    return {"gcode": text, "summary": summary, "sim": res, "stock": stock_res}
