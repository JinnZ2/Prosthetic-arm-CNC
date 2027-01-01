# written by: Perplexity (Perplexity Computer session, GLM 5.3) · 2026-12-29 · PROPOSAL, not merged
"""Tool-assembly clearance check for socket2 (answers Sakana F5 of WO-CNCVERIFY1).

A program can pass sim.py and sim.simulate_stock and still be impossible on
the DIY-CNC machine, because those checks model the tool tip and a bounding
box only. This module models the tool ASSEMBLY above the tip -- flute length,
shank, collet nut, router body -- against the stock, the mould form and the
billet wall, for every cutting position the G-code generator would use.

Machine facts this is built on (OBSERVED 2026-12-29):

  * The first spindle named in DIY-CNC CNC-build.md is a palm router,
    DeWalt DWP611. DeWalt's manual says "always use cutters with a shank
    diameter of 1/4 in (6.4 mm)"; the extended 8-slot 1/4 in collet is the
    only one DeWalt lists. Aftermarket DWP-series collets (Elaire) add
    1/8, 5/32, 3/16, 1/4, 5/16 in and 4, 6, 8 mm. No 12 mm collet exists
    for this router, so the MouldParams default tool_diameter_mm=12.0 has
    no holdable cutter.
  * CNC mounts for the DWP611 are labelled 69 or 71 mm body diameter (the
    motor barrel itself is about 57 mm). The body cannot enter the mould
    pocket, so it must ride above the stock top on the protruding cutter.
  * Long-reach straight end mills exist that satisfy the reach: e.g. an
    8 mm diameter x 50 mm flute x 150 mm OAL carbide end mill (8 mm
    shank, Elaire 8 mm collet), or 1/4 in shank long end mills up to
    about 1-1/2 in flute x 6 in OAL.

What this check does NOT decide (kept as warnings or user measurements):
workholding above the stock top, gantry and Z-carriage geometry, tool
offsets, cutter balance and chatter at 110+ mm stickout, chip packing in a
deep narrow pocket. Nothing here was cut on a machine.

Scope: PROPOSED. This module is not called by gcode.py on main; wiring it
into generate_mould_gcode is a later, separately reviewed change.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Tuple

from capture import LimbProfile
import gcode as gcode_mod

# DeWalt manual N336740 (1/4 in shank only, max cutter dia 1-3/8 in) and
# Elaire DWP-series collet list (4, 6, 8 mm), read 2026-12-29.
DWP611_COLLET_SHANKS_MM: Tuple[float, ...] = (6.35, 4.0, 6.0, 8.0)
# CNC mount labels for the DWP611 read 69 and 71 mm; 71 is used (wider).
DWP611_BODY_DIAMETER_MM = 71.0


class ClearanceError(ValueError):
    """Raised when the inputs to the clearance check are inconsistent."""


@dataclass
class ToolAssembly:
    # PROPOSED settings; every dimension is a catalogue or manual number,
    # never measured on the user's machine unless the caller says so.
    cutting_diameter_mm: float
    shank_diameter_mm: float
    flute_length_mm: float          # length of cut, tip to top of flutes
    stickout_mm: float              # tool tip to bottom face of the collet nut
    collet_nut_diameter_mm: float   # largest diameter of the collet nut
    collet_nut_height_mm: float = 20.0   # nut axial length above its bottom face
    body_diameter_mm: float = DWP611_BODY_DIAMETER_MM
    source_note: str = "catalogue numbers, not measured"


@dataclass
class ClearanceParams:
    stock_top_gap_mm: float = 10.0   # min height of the collet nut above the stock top
    radial_eps_mm: float = 0.5        # safety margin against form and billet wall
    check_step_mm: float = 2.0        # depth sampling step inside element ranges


def _form_radius_at(profile: LimbProfile, z_top: float, sign: float,
                    d: float, theta_samples: List[float],
                    allowance_mm: float) -> float:
    """Widest surface radius at depth d, plus the roughing allowance."""
    return max(
        profile.radius_at(z_top + sign * d, th) for th in theta_samples
    ) + allowance_mm


def check_clearance(
    profile: LimbProfile,
    mould_params: gcode_mod.MouldParams,
    tool: ToolAssembly,
    collet_shanks_mm: Tuple[float, ...] = DWP611_COLLET_SHANKS_MM,
    body_diameter_mm: float = DWP611_BODY_DIAMETER_MM,
    cp: ClearanceParams | None = None,
) -> Dict[str, object]:
    """Return {'ok': bool, 'violations': [...], 'warnings': [...], 'summary': {...}}.

    Conservative rules, checked at every roughing and finishing cutting
    position the generator uses:

      C1 the shank diameter is holdable in a collet that exists for the
         spindle, and a straight cutter is never wider than its own shank;
      C2 the flutes are at least as long as the maximum axial engagement;
      C3 the collet nut stays a safe gap above the stock top at the deepest
         cut, which sets the minimum stickout;
      C4 any assembly element fatter than the cutter (oversize shank, nut)
         that reaches below the stock top must fit between the mould form
         and the billet wall at its own depth.
    The router body itself is never allowed below the stock top (the pocket
    is far narrower than the body); rule C3 keeps it above.
    """
    cp = cp or ClearanceParams()
    p = mould_params
    t = tool
    violations: List[str] = []
    warnings: List[str] = []

    tool_r = t.cutting_diameter_mm / 2.0
    if t.cutting_diameter_mm <= 0 or t.flute_length_mm <= 0 or t.stickout_mm <= 0:
        raise ClearanceError("tool diameters, flute length and stickout must be positive")
    if abs(p.tool_diameter_mm - t.cutting_diameter_mm) > 1e-9:
        violations.append(
            f"G-code was generated for a {p.tool_diameter_mm:.2f} mm cutter but the "
            f"tool assembly carries a {t.cutting_diameter_mm:.2f} mm cutter"
        )

    # ---- C1: holdability -------------------------------------------------
    holdable = any(abs(t.shank_diameter_mm - s) < 0.01 for s in collet_shanks_mm)
    if not holdable:
        violations.append(
            f"shank {t.shank_diameter_mm:.2f} mm is not holdable: this spindle's "
            f"collets are {', '.join(f'{s:g}' for s in collet_shanks_mm)} mm "
            "(DeWalt DWP611 ships 1/4 in only; 4/6/8 mm are aftermarket)"
        )
    if t.cutting_diameter_mm > t.shank_diameter_mm + 1e-9:
        violations.append(
            f"cutting diameter {t.cutting_diameter_mm:.2f} mm exceeds shank "
            f"{t.shank_diameter_mm:.2f} mm: a straight cutter wider than its "
            "shank cannot pass through the collet"
        )

    # ---- C2: flute vs axial engagement -----------------------------------
    if t.flute_length_mm < p.rough_stepdown_mm - 1e-9:
        violations.append(
            f"flute length {t.flute_length_mm:.1f} mm is shorter than the "
            f"maximum axial engagement {p.rough_stepdown_mm:.1f} mm"
        )

    # ---- geometry of the mould --------------------------------------------
    z_top, sign = gcode_mod.orient_profile(profile)
    length = abs(profile.zs[-1] - profile.zs[0])
    if length + p.clearance_mm > gcode_mod.DIYCNC_Z_TRAVEL_MM + 1e-9:
        violations.append(
            f"mould length {length:.1f} mm does not fit Z travel "
            f"{gcode_mod.DIYCNC_Z_TRAVEL_MM} mm (existing gcode.py check, repeated here)"
        )

    theta = gcode_mod._theta_samples(p.finish_theta_step_deg)

    def form_r(d: float) -> float:
        return _form_radius_at(profile, z_top, sign, d, theta, p.radial_allowance_mm)

    rough_depths = gcode_mod._levels(p.rough_stepdown_mm, length)
    finish_depths = [0.0] + gcode_mod._levels(p.finish_stepover_mm, length)
    stock_radius = max(form_r(d) for d in set(rough_depths) | set(finish_depths) | {0.0, length})

    # ---- C3: stickout keeps the nut and body above the stock --------------
    required_stickout = length + cp.stock_top_gap_mm
    if t.stickout_mm < required_stickout - 1e-9:
        violations.append(
            f"stickout {t.stickout_mm:.1f} mm is below the required "
            f"{required_stickout:.1f} mm: at the deepest cut the collet nut "
            f"enters the stock ({cp.stock_top_gap_mm:.0f} mm gap not held)"
        )
    body_r = t.body_diameter_mm / 2.0
    if t.stickout_mm < length - 1e-9:
        violations.append(
            f"the router body ({t.body_diameter_mm:.0f} mm) would be inside the "
            "stock: the mould pocket is far narrower than the body, so the tool "
            "assembly must reach the full mould depth below the nut"
        )

    # ---- C4: fat elements inside the pocket --------------------------------
    # elements above the tip: (name, radius, bottom height above tip)
    elements: List[Tuple[str, float, float, float]] = []
    if t.shank_diameter_mm > t.cutting_diameter_mm + 1e-9:
        elements.append(("shank", t.shank_diameter_mm / 2.0,
                         t.flute_length_mm, t.stickout_mm))
    elements.append(("collet nut", t.collet_nut_diameter_mm / 2.0,
                     t.stickout_mm, t.stickout_mm + t.collet_nut_height_mm))

    def check_element(name: str, r_el: float, hb: float, ht: float,
                      d: float, rho: float) -> None:
        # element occupies depths d-ht .. d-hb below the stock top
        z_lo = max(0.0, d - ht)
        z_hi = d - hb
        if z_hi <= 0.0:
            return  # element fully above the stock top
        # worst form radius over the element's in-stock depth range
        # (the form widens downward; sample to be safe)
        z = z_lo
        worst = 0.0
        while z < z_hi + 1e-9:
            worst = max(worst, form_r(z))
            z += cp.check_step_mm
        worst = max(worst, form_r(z_hi))
        inner = rho - r_el
        if inner <= worst + cp.radial_eps_mm:
            violations.append(
                f"{name} hits the mould form: at tip depth {d:.1f} mm, "
                f"tool-centre radius {rho:.2f} mm, the {name} reaches inward "
                f"to {inner:.2f} mm against the form at {worst:.2f} mm "
                f"(depth {z_hi:.1f} mm below the stock top)"
            )
        outer = rho + r_el
        if outer >= stock_radius - cp.radial_eps_mm:
            violations.append(
                f"{name} hits the billet wall: at tip depth {d:.1f} mm, "
                f"tool-centre radius {rho:.2f} mm, the {name} reaches outward "
                f"to {outer:.2f} mm against the billet at {stock_radius:.2f} mm"
            )

    positions = 0
    # finishing positions: tool centre follows the surface
    for d in finish_depths:
        for th in theta:
            r = profile.radius_at(z_top + sign * d, th)
            rho = r + tool_r
            for name, r_el, hb, ht in elements:
                check_element(name, r_el, hb, ht, d, rho)
            positions += 1
    # roughing positions: tool centre sweeps the annulus; the extremes are
    # the innermost and outermost pass radii at each level
    for d in rough_depths:
        rho_in = form_r(d) + tool_r
        rho_hi = max(stock_radius - tool_r, rho_in)
        for rho in (rho_in, rho_hi):
            for name, r_el, hb, ht in elements:
                check_element(name, r_el, hb, ht, d, rho)
            positions += 1

    # ---- advisories ---------------------------------------------------------
    outermost_centre = stock_radius - tool_r
    warnings.append(
        "workholding: no clamp, bolt or bar may rise above the stock top "
        f"within {outermost_centre + body_r + 5.0:.0f} mm of the mould axis "
        f"(outermost tool-centre radius {outermost_centre:.1f} mm plus the "
        f"router body radius {body_r:.0f} mm plus 5 mm); hold the billet from "
        "below (T-nuts in the spoilboard, tabs or adhesive)"
    )
    warnings.append(
        "the router body never enters the pocket only if the stickout rule "
        "holds; if the mould is cut in sections, re-run this check per section"
    )
    warnings.append(
        f"slenderness: stickout {t.stickout_mm:.0f} mm on a "
        f"{t.cutting_diameter_mm:.2f} mm cutter is "
        f"{t.stickout_mm / t.cutting_diameter_mm:.0f} diameters; deep-pocket "
        "chip packing and chatter are not modelled"
    )

    summary = {
        "mould_length_mm": length,
        "stock_radius_mm": stock_radius,
        "required_stickout_mm": required_stickout,
        "tool_assembly_mm": {
            "cutting_diameter": t.cutting_diameter_mm,
            "shank_diameter": t.shank_diameter_mm,
            "flute_length": t.flute_length_mm,
            "stickout": t.stickout_mm,
            "collet_nut_diameter": t.collet_nut_diameter_mm,
            "body_diameter": t.body_diameter_mm,
        },
        "collet_shanks_mm": list(collet_shanks_mm),
        "checked_positions": positions,
        "tool_source": t.source_note,
    }
    return {
        "ok": not violations,
        "violations": violations,
        "warnings": warnings,
        "summary": summary,
    }
