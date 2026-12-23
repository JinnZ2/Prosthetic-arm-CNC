# written by: DeepSeek (Perplexity scheduled task) (DeepSeek V4.1 Flash 1214) · WO-CURRENCY1E · 2026-12-23
"""Command line for the socket2 build (WO-CURRENCY1E).

Subcommands:
  capture  points or circumferences -> a profile text file
  rectify  profile + fitter's table -> rectified profile text file
  stl      rectified profile + wall  -> ASCII STL shell
  gcode    rectified profile         -> positive-mould G-code
  sim      G-code text               -> bounds and arc dry run
  demo     synthetic fixture through the whole chain into a folder

Every command is standard library only. Nothing here is a fitter value,
and nothing here is for wear: see README.md.
"""
from __future__ import annotations

import argparse
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import capture  # noqa: E402
import fixtures  # noqa: E402
import gcode as gcode_mod  # noqa: E402
import mesh  # noqa: E402
import rectify as rectify_mod  # noqa: E402
import sim as sim_mod  # noqa: E402


def _cmd_capture(args: argparse.Namespace) -> int:
    if args.points:
        pts = capture.read_points(args.points)
        prof = capture.rings_from_points(
            pts, slice_height_mm=args.slice_height, n_theta=args.n_theta
        )
    else:
        prof = capture.read_circumferences(args.circ, n_theta=args.n_theta)
    capture.write_profile(prof, args.out)
    print(f"wrote {args.out}: {prof.n_z()} rings x {prof.n_theta()} bins")
    return 0


def _cmd_rectify(args: argparse.Namespace) -> int:
    prof = capture.read_profile(args.profile)
    regions = rectify_mod.load_table(args.table)
    touching = rectify_mod.regions_touching(regions)
    if touching:
        print(f"note: overlapping regions sum their offsets: {touching}", file=sys.stderr)
    out = rectify_mod.apply_table(prof, regions)
    capture.write_profile(out, args.out)
    print(f"wrote {args.out}: {len(regions)} regions applied at grid vertices")
    return 0


def _cmd_stl(args: argparse.Namespace) -> int:
    prof = capture.read_profile(args.profile)
    tris = mesh.build_shell(prof, args.wall)
    mesh.write_ascii_stl(tris, args.out, name="socket_shell")
    print(f"wrote {args.out}: {len(tris)} triangles, wall {args.wall} mm")
    return 0


def _cmd_gcode(args: argparse.Namespace) -> int:
    prof = capture.read_profile(args.profile)
    params = gcode_mod.MouldParams()
    if args.tool_diameter is not None:
        params.tool_diameter_mm = args.tool_diameter
    if args.rough_stepover is not None:
        params.rough_stepover_mm = args.rough_stepover
    if args.rough_stepdown is not None:
        params.rough_stepdown_mm = args.rough_stepdown
    if args.finish_stepover is not None:
        params.finish_stepover_mm = args.finish_stepover
    if args.rough_feed is not None:
        params.rough_feed_mm_min = args.rough_feed
    if args.finish_feed is not None:
        params.finish_feed_mm_min = args.finish_feed
    if args.spindle is not None:
        params.spindle_rpm = args.spindle
    res = gcode_mod.generate_mould_gcode(prof, params)
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(str(res["gcode"]))
    s = res["summary"]
    print(f"wrote {args.out}: {s['lines']} lines, stock radius {s['stock_radius_mm']:.2f} mm, "
          f"height {s['stock_height_mm']:.1f} mm")
    print(sim_mod.format_report(res["sim"]))
    print(sim_mod.format_stock_report(res["stock"]))
    return 0


def _cmd_sim(args: argparse.Namespace) -> int:
    with open(args.gcode, "r", encoding="utf-8") as fh:
        text = fh.read()
    hx = gcode_mod.DIYCNC_X_TRAVEL_MM / 2.0
    hy = gcode_mod.DIYCNC_Y_TRAVEL_MM / 2.0
    bounds = sim_mod.Bounds(
        xmin=-hx, xmax=hx, ymin=-hy, ymax=hy,
        zmin=-gcode_mod.DIYCNC_Z_TRAVEL_MM, zmax=args.max_z_above_zero,
    )
    res = sim_mod.simulate(text, bounds)
    print(sim_mod.format_report(res))
    return 0 if res.ok else 1


def _cmd_demo(args: argparse.Namespace) -> int:
    d = args.dir
    os.makedirs(d, exist_ok=True)
    pts_path = os.path.join(d, "synthetic_points.csv")
    with open(pts_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("# written by: DeepSeek (Perplexity scheduled task) (DeepSeek V4.1 Flash 1214) · WO-CURRENCY1E · 2026-12-23\n")
        fh.write("# SYNTHETIC TEST FIXTURE - not a limb, not a scan\n")
        fh.write("x,y,z\n")
        for x, y, z in fixtures.synthetic_limb_points():
            fh.write(f"{x:.3f},{y:.3f},{z:.3f}\n")
    pts = capture.read_points(pts_path)
    prof = capture.rings_from_points(pts, slice_height_mm=5.0, n_theta=24)
    prof_path = os.path.join(d, "profile.txt")
    capture.write_profile(prof, prof_path)
    table_path = args.table or os.path.join(_HERE, "examples", "synthetic_table.txt")
    regions = rectify_mod.load_table(table_path)
    rect = rectify_mod.apply_table(prof, regions)
    rect_path = os.path.join(d, "profile_rectified.txt")
    capture.write_profile(rect, rect_path)
    tris = mesh.build_shell(rect, args.wall)
    stl_path = os.path.join(d, "socket_shell.stl")
    mesh.write_ascii_stl(tris, stl_path)
    res = gcode_mod.generate_mould_gcode(rect)
    nc_path = os.path.join(d, "mould.nc")
    with open(nc_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(str(res["gcode"]))
    print(f"demo files in {d}:")
    print(f"  {os.path.basename(pts_path)}: {len(pts)} synthetic points (PROPOSED fixture)")
    print(f"  {os.path.basename(prof_path)}: {prof.n_z()} rings x {prof.n_theta()} bins")
    print(f"  {os.path.basename(rect_path)}: {len(regions)} synthetic regions applied")
    print(f"  {os.path.basename(stl_path)}: {len(tris)} triangles, wall {args.wall} mm")
    print(f"  {os.path.basename(nc_path)}: {res['summary']['lines']} lines")
    print(sim_mod.format_report(res["sim"]))
    print(sim_mod.format_stock_report(res["stock"]))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="socket2", description="socket2 build (WO-CURRENCY1E)")
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("capture", help="points or circumferences -> profile")
    g = c.add_mutually_exclusive_group(required=True)
    g.add_argument("--points", help="x,y,z point list in mm")
    g.add_argument("--circ", help="z and circumference rows in mm")
    c.add_argument("--slice-height", type=float, default=10.0)
    c.add_argument("--n-theta", type=int, default=24)
    c.add_argument("--out", required=True)
    c.set_defaults(func=_cmd_capture)

    r = sub.add_parser("rectify", help="apply the fitter's table")
    r.add_argument("--profile", required=True)
    r.add_argument("--table", required=True)
    r.add_argument("--out", required=True)
    r.set_defaults(func=_cmd_rectify)

    s = sub.add_parser("stl", help="rectified profile + wall -> ASCII STL")
    s.add_argument("--profile", required=True)
    s.add_argument("--wall", type=float, default=3.0)
    s.add_argument("--out", required=True)
    s.set_defaults(func=_cmd_stl)

    gc = sub.add_parser("gcode", help="rectified profile -> positive mould G-code")
    gc.add_argument("--profile", required=True)
    gc.add_argument("--out", required=True)
    gc.add_argument("--tool-diameter", type=float)
    gc.add_argument("--rough-stepover", type=float)
    gc.add_argument("--rough-stepdown", type=float)
    gc.add_argument("--finish-stepover", type=float)
    gc.add_argument("--rough-feed", type=float)
    gc.add_argument("--finish-feed", type=float)
    gc.add_argument("--spindle", type=int)
    gc.set_defaults(func=_cmd_gcode)

    sm = sub.add_parser("sim", help="dry-run a G-code file against the DIY-CNC box")
    sm.add_argument("--gcode", required=True)
    sm.add_argument("--max-z-above-zero", type=float, default=50.0)
    sm.set_defaults(func=_cmd_sim)

    dm = sub.add_parser("demo", help="synthetic fixture through the whole chain")
    dm.add_argument("--dir", required=True)
    dm.add_argument("--table", help="rectification table (default: examples/synthetic_table.txt)")
    dm.add_argument("--wall", type=float, default=3.0)
    dm.set_defaults(func=_cmd_demo)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
