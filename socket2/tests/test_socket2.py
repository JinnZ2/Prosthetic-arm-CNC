# written by: DeepSeek (Perplexity scheduled task) (DeepSeek V4.1 Flash 1214) · WO-CURRENCY1E · 2026-12-23
"""Standard-library tests for socket2 (WO-CURRENCY1E).

Run from the socket2 folder:

    python3 -m unittest discover -s tests -v

All limb data here is the synthetic fixture (fixtures.py), PROPOSED test
data, not a limb. All rectification values here are test values, not
fitter values.
"""
from __future__ import annotations

import math
import os
import sys
import tempfile
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import capture  # noqa: E402
import fixtures  # noqa: E402
import gcode as gcode_mod  # noqa: E402
import mesh  # noqa: E402
import rectify as rectify_mod  # noqa: E402
import sim as sim_mod  # noqa: E402


def uniform_profile(n_z=11, n_theta=24, radius=40.0, z0=0.0, z1=100.0):
    zs = [z0 + (z1 - z0) * i / (n_z - 1) for i in range(n_z)]
    thetas = [(j + 0.5) * 360.0 / n_theta for j in range(n_theta)]
    return capture.LimbProfile(zs=zs, thetas_deg=thetas, radii=[[radius] * n_theta for _ in zs])


class TestCapture(unittest.TestCase):
    def test_points_to_rings(self):
        pts = fixtures.synthetic_limb_points()
        prof = capture.rings_from_points(pts, slice_height_mm=5.0, n_theta=24)
        self.assertEqual(prof.n_z(), 20)
        self.assertEqual(prof.n_theta(), 24)
        for a, b in zip(prof.zs, prof.zs[1:]):
            self.assertLess(a, b)
        self.assertAlmostEqual(prof.zs[0], 0.0, places=6)
        self.assertAlmostEqual(prof.zs[-1], 97.5, places=6)
        for i, z in enumerate(prof.zs):
            for j, th in enumerate(prof.thetas_deg):
                want = fixtures.synthetic_radius(z, th)
                self.assertAlmostEqual(prof.radii[i][j], want, delta=0.15,
                                       msg=f"z={z} theta={th}")

    def test_points_reader_accepts_header_and_comments(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "pts.csv")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("# comment\nx,y,z\n0,0,0\n10,0,5\n0,10,10\n")
            pts = capture.read_points(p)
            self.assertEqual(pts, [(0.0, 0.0, 0.0), (10.0, 0.0, 5.0), (0.0, 10.0, 10.0)])

    def test_circumference_reader(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "circ.txt")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("# z circumference_mm\n100 282.743\n0 201.062\n")
            prof = capture.read_circumferences(p, n_theta=12)
            self.assertEqual(prof.zs, [0.0, 100.0])
            self.assertAlmostEqual(prof.radii[0][0], 32.0, delta=0.01)
            self.assertAlmostEqual(prof.radii[1][0], 45.0, delta=0.01)
            for row in prof.radii:
                self.assertEqual(len(row), 12)
                self.assertEqual(len(set(row)), 1)

    def test_circumference_reader_rejects_bad_rows(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "circ.txt")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("0 200\n")
            with self.assertRaises(ValueError):
                capture.read_circumferences(p)
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("0 200\n10 -5\n")
            with self.assertRaises(ValueError):
                capture.read_circumferences(p)

    def test_profile_round_trip(self):
        prof = capture.rings_from_points(
            fixtures.synthetic_limb_points(), slice_height_mm=5.0, n_theta=24
        )
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "prof.txt")
            capture.write_profile(prof, p)
            back = capture.read_profile(p)
        self.assertEqual(back.n_z(), prof.n_z())
        for a, b in zip(prof.zs, back.zs):
            self.assertAlmostEqual(a, b, places=6)
        for ra, rb in zip(prof.radii, back.radii):
            for a, b in zip(ra, rb):
                self.assertAlmostEqual(a, b, places=6)
        self.assertEqual(back.thetas_deg, prof.thetas_deg)

    def test_radius_at_interpolates(self):
        prof = uniform_profile(n_z=2, n_theta=4, radius=10.0, z0=0.0, z1=10.0)
        prof.radii[0] = [10.0] * 4
        prof.radii[1] = [20.0] * 4
        self.assertAlmostEqual(prof.radius_at(0.0, 0.0), 10.0)
        self.assertAlmostEqual(prof.radius_at(5.0, 45.0), 15.0)
        self.assertAlmostEqual(prof.radius_at(10.0, 123.0), 20.0)
        # theta wraps: -90 and 270 are the same
        self.assertAlmostEqual(prof.radius_at(5.0, -90.0), prof.radius_at(5.0, 270.0))


class TestRectify(unittest.TestCase):
    def _table(self, d, text):
        p = os.path.join(d, "table.txt")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(text)
        return p

    def test_moves_only_named_regions(self):
        prof = uniform_profile(n_z=11, n_theta=24, radius=40.0)
        with tempfile.TemporaryDirectory() as d:
            p = self._table(
                d,
                "relief_1 | 20 | 40 | 90 | 180 | -2.0 | test only\n"
                "push_1   | 60 | 80 | 0  | 90  | +1.5 | test only\n",
            )
            regions = rectify_mod.load_table(p)
            self.assertEqual(len(regions), 2)
            self.assertEqual(rectify_mod.regions_touching(regions), [])
            out = rectify_mod.apply_table(prof, regions)
        moved_in = 0
        for i, z in enumerate(prof.zs):
            for j, th in enumerate(prof.thetas_deg):
                want = 40.0
                if 20 <= z <= 40 and 90 <= th <= 180:
                    want -= 2.0
                if 60 <= z <= 80 and 0 <= th <= 90:
                    want += 1.5
                self.assertAlmostEqual(out.radii[i][j], want, places=9,
                                       msg=f"z={z} theta={th}")
                if out.radii[i][j] != prof.radii[i][j]:
                    moved_in += 1
        # 6 bins x 3 rings for relief, 6 bins x 3 rings for push
        self.assertEqual(moved_in, 18 + 18)
        # the input profile is not mutated
        self.assertEqual(prof.radii[2][8], 40.0)

    def test_blank_offset_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = self._table(d, "relief_1 | 20 | 40 | 90 | 180 |  | note\n")
            with self.assertRaises(rectify_mod.RectifyError):
                rectify_mod.load_table(p)

    def test_empty_table_and_empty_regions_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = self._table(d, "# nothing here\n")
            with self.assertRaises(rectify_mod.RectifyError):
                rectify_mod.load_table(p)
        prof = uniform_profile()
        with self.assertRaises(rectify_mod.RectifyError):
            rectify_mod.apply_table(prof, [])

    def test_wrapped_or_zero_width_region_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = self._table(d, "r | 0 | 10 | 350 | 10 | +1.0 | wraps\n")
            with self.assertRaises(rectify_mod.RectifyError):
                rectify_mod.load_table(p)
            p2 = self._table(d, "r | 10 | 10 | 0 | 90 | +1.0 | empty\n")
            with self.assertRaises(rectify_mod.RectifyError):
                rectify_mod.load_table(p2)

    def test_relief_through_the_axis_refused(self):
        prof = uniform_profile(n_z=2, n_theta=4, radius=2.0, z0=0.0, z1=10.0)
        reg = rectify_mod.Region("deep", 0, 10, 0, 360, -3.0)
        with self.assertRaises(rectify_mod.RectifyError):
            rectify_mod.apply_table(prof, [reg])


class TestMesh(unittest.TestCase):
    def test_shell_counts_watertight_and_volume(self):
        prof = uniform_profile(n_z=11, n_theta=12, radius=40.0)
        wall = 3.0
        tris = mesh.build_shell(prof, wall)
        nz, n = prof.n_z(), prof.n_theta()
        self.assertEqual(len(tris), 2 * (2 * (nz - 1) * n) + 2 * (2 * n))
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "shell.stl")
            mesh.write_ascii_stl(tris, p)
            parsed = mesh.read_ascii_stl(p)
            with open(p, "r", encoding="utf-8") as fh:
                text = fh.read()
        self.assertEqual(len(parsed), len(tris))
        self.assertTrue(text.startswith("solid socket_shell\n"))
        self.assertTrue(text.rstrip().endswith("endsolid socket_shell"))
        self.assertNotIn(";", text)
        # every directed edge appears once and its reverse once
        edges = {}
        for a, b, c in parsed:
            for u, v in ((a, b), (b, c), (c, a)):
                edges.setdefault((u, v), 0)
                edges[(u, v)] += 1
        for (u, v), cnt in edges.items():
            self.assertEqual(cnt, 1, f"directed edge {u}->{v} appears {cnt} times")
            self.assertEqual(edges.get((v, u)), 1, f"edge {u}->{v} has no reverse twin")
        # signed volume matches a 12-sided tube: inner = rectified 40, outer = 40 + 3
        vol = mesh.signed_volume(parsed)
        poly = 0.5 * n * math.sin(2.0 * math.pi / n)
        want = poly * (43.0 ** 2 - 40.0 ** 2) * 100.0
        self.assertAlmostEqual(vol, want, delta=abs(want) * 0.005)
        self.assertGreater(vol, 0.0)

    def test_inner_surface_is_the_rectified_profile(self):
        # repair 1, GPT review F1: the rectified captured profile is the socket's
        # inner (fit) surface; the wall is added outward from it.
        prof = capture.rings_from_points(
            fixtures.synthetic_limb_points(), slice_height_mm=5.0, n_theta=24
        )
        rect = rectify_mod.apply_table(
            prof, [rectify_mod.Region("push", 60, 80, 0, 90, 0.3, "test")]
        )
        wall = 3.0
        tris = mesh.build_shell(rect, wall)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "shell.stl")
            mesh.write_ascii_stl(tris, p)
            parsed = mesh.read_ascii_stl(p)
        verts_by_z = {}
        for tri in parsed:
            for (x, y, z) in tri:
                verts_by_z.setdefault(round(z, 3), []).append((x, y))
        nz, n = rect.n_z(), rect.n_theta()
        for i in range(nz):
            for j in range(n):
                r = rect.radii[i][j]
                a = math.radians(rect.thetas_deg[j % n])
                pts = verts_by_z.get(round(rect.zs[i], 3), [])
                for rr, what in ((r, "inner"), (r + wall, "outer")):
                    ex, ey = rr * math.cos(a), rr * math.sin(a)
                    found = any(math.hypot(ex - px, ey - py) < 1e-3 for px, py in pts)
                    self.assertTrue(found, f"{what} vertex missing at ring {i} bin {j}: ({ex:.3f}, {ey:.3f})")
        # the inner radius at the pushed region must be 0.3 mm larger than the captured ring
        i, j = 12, 0  # z = 60 ring, theta = 7.5 deg inside the push region
        self.assertAlmostEqual(rect.radii[i][j], prof.radii[i][j] + 0.3, places=9)
        # every shell vertex sits at a rectified radius or at that radius + wall
        radii = {rect.radii[i][j] for i in range(nz) for j in range(n)}
        allowed = radii | {r + wall for r in radii}
        for tri in parsed:
            for (x, y, z) in tri:
                rad = math.hypot(x, y)
                self.assertTrue(
                    any(abs(rad - r) < 2e-3 for r in allowed),
                    f"vertex radius {rad:.4f} is neither a rectified radius nor +wall",
                )

    def test_nonpositive_wall_or_profile_radius_refused(self):
        prof = uniform_profile(n_z=2, n_theta=6, radius=5.0, z0=0.0, z1=10.0)
        # a wall larger than the radius is allowed now: it grows outward
        tris = mesh.build_shell(prof, 5.0)
        self.assertEqual(len(tris), 2 * (2 * 1 * 6) + 2 * (2 * 6))
        with self.assertRaises(mesh.MeshError):
            mesh.build_shell(prof, 0.0)
        with self.assertRaises(mesh.MeshError):
            mesh.build_shell(prof, -1.0)
        bad = uniform_profile(n_z=2, n_theta=6, radius=5.0, z0=0.0, z1=10.0)
        bad.radii[0][0] = 0.0
        with self.assertRaises(mesh.MeshError):
            mesh.build_shell(bad, 1.0)


class TestGcode(unittest.TestCase):
    def _profile(self):
        prof = capture.rings_from_points(
            fixtures.synthetic_limb_points(), slice_height_mm=5.0, n_theta=24
        )
        regions = [rectify_mod.Region("demo_relief", 20, 40, 90, 180, -0.3)]
        return rectify_mod.apply_table(prof, regions)

    def test_gcode_generates_and_dry_runs_clean(self):
        prof = self._profile()
        res = gcode_mod.generate_mould_gcode(prof)
        text = res["gcode"]
        s = res["summary"]
        sim = res["sim"]
        self.assertTrue(sim.ok, sim.violations)
        self.assertEqual(sim.violations, [])
        self.assertLessEqual(sim.arc_radius_max_error_mm, 1e-6)
        # Z runs from the clearance plane down to the mould bottom
        self.assertAlmostEqual(sim.extents["z"][1], 5.0, places=3)
        self.assertAlmostEqual(sim.extents["z"][0], -s["length_mm"], places=3)
        # XY stays inside the stock radius plus the tool radius (tool centre
        # passes sit on the allowance boundary, outer edge past the billet)
        lim = s["stock_radius_mm"] + s["tool_diameter_mm"] / 2.0 + 1e-6
        self.assertLessEqual(sim.extents["x"][1], lim)
        self.assertGreaterEqual(sim.extents["x"][0], -lim)
        self.assertLessEqual(sim.extents["y"][1], lim)
        self.assertGreaterEqual(sim.extents["y"][0], -lim)
        # arcs: two G2 half circles per rough pass (the ramp entry is a G1 helix)
        arcs_expected = s["rough_passes"] * 2
        self.assertEqual(text.count("\nG2 "), arcs_expected)
        self.assertEqual(sim.arcs, arcs_expected)
        self.assertGreaterEqual(s["rough_passes"], s["rough_levels"])
        self.assertIn("ramp one revolution", text)
        # stock-aware check (repair 1, GPT review F2): axial engagement never
        # exceeds the declared stepdown; nothing is left outside the form
        stock = res["stock"]
        self.assertTrue(stock.ok, stock.violations)
        self.assertLessEqual(stock.max_engagement_mm, s["rough_stepdown_mm"] + 1e-6)
        self.assertLessEqual(stock.max_coverage_shortfall_mm, s["finish_stepover_mm"] + 1e-6)
        self.assertGreater(stock.samples, 1000)
        self.assertIn("G21", text)
        self.assertTrue(text.rstrip().endswith("M30"))
        self.assertGreater(sim.cut_length_mm, 0.0)
        self.assertGreater(sim.cut_time_min, 0.0)
        self.assertIn("safety", text.lower())

    def test_gcode_is_deterministic(self):
        prof = self._profile()
        a = gcode_mod.generate_mould_gcode(prof)["gcode"]
        b = gcode_mod.generate_mould_gcode(prof)["gcode"]
        self.assertEqual(a, b)

    def test_undercut_is_refused(self):
        # hourglass: wide at both ends, narrow in the middle -> narrows with depth
        prof = uniform_profile(n_z=3, n_theta=8, radius=45.0, z0=0.0, z1=100.0)
        prof.radii[1] = [30.0] * 8
        with self.assertRaises(gcode_mod.GcodeError) as cm:
            gcode_mod.generate_mould_gcode(prof)
        self.assertIn("undercut", str(cm.exception))

    def test_deep_relief_is_refused_as_undercut(self):
        prof = capture.rings_from_points(
            fixtures.synthetic_limb_points(), slice_height_mm=5.0, n_theta=24
        )
        regions = [rectify_mod.Region("deep_relief", 20, 40, 90, 180, -1.5)]
        rect = rectify_mod.apply_table(prof, regions)
        with self.assertRaises(gcode_mod.GcodeError) as cm:
            gcode_mod.generate_mould_gcode(rect)
        self.assertIn("undercut", str(cm.exception))

    def test_too_long_for_z_travel_is_refused(self):
        prof = uniform_profile(n_z=2, n_theta=8, radius=40.0, z0=0.0, z1=160.0)
        with self.assertRaises(gcode_mod.GcodeError) as cm:
            gcode_mod.generate_mould_gcode(prof)
        self.assertIn("Z travel", str(cm.exception))

    def test_orientation_puts_narrow_end_up(self):
        prof = self._profile()
        z_top, sign = gcode_mod.orient_profile(prof)
        first = sum(prof.radii[0]) / prof.n_theta()
        last = sum(prof.radii[-1]) / prof.n_theta()
        self.assertLessEqual(first, last)
        self.assertEqual((z_top, sign), (prof.zs[0], 1.0))


class TestSim(unittest.TestCase):
    def _bounds(self):
        return sim_mod.Bounds(
            xmin=-762.0, xmax=762.0, ymin=-508.0, ymax=508.0, zmin=-152.4, zmax=50.0
        )

    def test_linear_out_of_bounds_detected(self):
        text = "G21\nG0 X0 Y0 Z0\nG1 X900 Y0 Z0 F100\n"
        res = sim_mod.simulate(text, self._bounds())
        self.assertFalse(res.ok)
        self.assertTrue(any("out of bounds on X" in v for v in res.violations))

    def test_arc_radius_mismatch_detected(self):
        text = "G21\nG0 X10 Y0 Z0\nG1 Z-1 F100\nG2 X-10 Y0 I-8 J0 F100\n"
        res = sim_mod.simulate(text, self._bounds())
        self.assertFalse(res.ok)
        self.assertTrue(any("arc radius mismatch" in v for v in res.violations))

    def test_missing_feed_detected(self):
        text = "G21\nG0 X0 Y0 Z0\nG1 X5 Y0 Z0\n"
        res = sim_mod.simulate(text, self._bounds())
        self.assertFalse(res.ok)
        self.assertTrue(any("no feed" in v for v in res.violations))

    def test_good_arc_passes(self):
        text = "G21\nG0 X10 Y0 Z0\nG1 Z-1 F100\nG2 X-10 Y0 I-10 J0 F200\nG2 X10 Y0 I10 J0\n"
        res = sim_mod.simulate(text, self._bounds())
        self.assertTrue(res.ok, res.violations)
        self.assertEqual(res.arcs, 2)
        self.assertAlmostEqual(res.extents["y"][0], -10.0, delta=0.01)
        self.assertAlmostEqual(res.extents["y"][1], 10.0, delta=0.01)


class TestStock(unittest.TestCase):
    """Negative and positive controls for the stock-aware checker (GPT review F2)."""

    def _bounds(self):
        return sim_mod.Bounds(
            xmin=-762.0, xmax=762.0, ymin=-508.0, ymax=508.0, zmin=-152.4, zmax=50.0
        )

    def _res(self, text, **kw):
        opts = dict(
            stock_radius_mm=60.0,
            stock_height_mm=12.0,
            tool_diameter_mm=12.0,
            max_engagement_mm=6.0,
            surface_radius_at=lambda depth, theta: 40.0,
            coverage_tol_mm=2.0,
        )
        opts.update(kw)
        return sim_mod.simulate_stock(text, **opts)

    @staticmethod
    def _plunge_circle(rho, depth):
        return (
            f"G0 Z5.000\nG0 X{rho:.3f} Y0.000\nG1 Z-{depth:.3f} F300.000\n"
            f"G2 X{-rho:.3f} Y0.000 I{-rho:.3f} J0.000 F1200.000\n"
            f"G2 X{rho:.3f} Y0.000 I{rho:.3f} J0.000\n"
        )

    def test_direct_plunge_fails_stock_check_but_passes_bounds_check(self):
        # the old roughing pattern: clearance straight down to full depth, with
        # passes that do cover the whole annulus [36, 60] mm
        text = "G21\nG90\n" + "".join(
            self._plunge_circle(r, 12.0) for r in (54.0, 48.0, 42.0)
        ) + "G0 Z5.000\nM5\nM30\n"
        base = sim_mod.simulate(text, self._bounds())
        self.assertTrue(base.ok, base.violations)  # bounds-only checker is blind to it
        res = self._res(text)
        self.assertFalse(res.ok)
        self.assertTrue(any("axial engagement" in v for v in res.violations), res.violations)
        self.assertAlmostEqual(res.max_engagement_mm, 12.0, delta=1e-6)
        # the annulus itself was cleared, so no coverage violation is reported
        self.assertLessEqual(res.max_coverage_shortfall_mm, 2.0 + 1e-6)

    def test_uncleared_outer_band_fails_stock_check_but_passes_bounds_check(self):
        # inner passes only: radii above 48 mm are never touched
        text = "G21\nG90\n" + "".join(
            self._plunge_circle(r, 12.0) for r in (42.0, 36.0)
        ) + "G0 Z5.000\nM5\nM30\n"
        base = sim_mod.simulate(text, self._bounds())
        self.assertTrue(base.ok, base.violations)
        res = self._res(text)
        self.assertFalse(res.ok)
        self.assertTrue(any("material left outside the form" in v for v in res.violations))
        self.assertGreater(res.max_coverage_shortfall_mm, 10.0)

    def test_rapid_below_cleared_floor_is_reported(self):
        text = (
            "G21\nG90\nG0 Z5.000\nG0 X48.000 Y0.000\nG0 Z-12.000\n"
            "G0 Z5.000\nM30\n"
        )
        res = self._res(text)
        self.assertFalse(res.ok)
        self.assertTrue(any("rapid passes below the cleared floor" in v for v in res.violations))

    def test_generated_program_passes_stock_check(self):
        prof = uniform_profile(n_z=2, n_theta=8, radius=40.0, z0=0.0, z1=12.0)
        res = gcode_mod.generate_mould_gcode(prof)
        stock = res["stock"]
        self.assertTrue(stock.ok, stock.violations)
        self.assertLessEqual(stock.max_engagement_mm, 6.0 + 1e-6)
        self.assertLessEqual(stock.max_coverage_shortfall_mm, 2.0 + 1e-6)
        # the generated program really clears the full annulus out to the billet
        self.assertAlmostEqual(res["summary"]["stock_radius_mm"], 40.5, places=6)

    def test_billet_boundary_bin_center_and_adjacent_profiles(self):
        # 47.250 + 0.50 mm allowance puts the billet boundary exactly on a
        # default 0.5 mm bin centre. Both adjacent values straddle that cell.
        for radius in (47.249, 47.250, 47.251):
            with self.subTest(radius=radius):
                prof = uniform_profile(n_z=2, n_theta=8, radius=radius, z0=0.0, z1=12.0)
                res = gcode_mod.generate_mould_gcode(prof)
                self.assertTrue(res["stock"].ok, res["stock"].violations)
                self.assertAlmostEqual(
                    res["summary"]["stock_radius_mm"], radius + 0.5, places=6
                )

    def test_boundary_straddling_cell_with_outer_centre_is_not_dropped(self):
        # Cell [47.5, 48.0] has its centre at 47.75, just outside this billet,
        # but positive area inside it. An empty program must still fail closed.
        res = self._res(
            "G21\nG90\nG0 Z5.0\nM30\n",
            stock_radius_mm=47.749,
            surface_radius_at=lambda depth, theta: 47.249,
        )
        self.assertFalse(res.ok)
        self.assertTrue(any("material left outside the form" in v for v in res.violations))
        self.assertGreater(res.max_coverage_shortfall_mm, 10.0)

    EMPTY = "G21\nG90\nG0 Z5.0\nM30\n"

    def _ring(self, text, billet, form, **kw):
        return self._res(
            text, stock_radius_mm=billet, surface_radius_at=lambda depth, theta: form, **kw
        )

    def _ring_cut(self, rho):
        """Ramp and full circle to 6 mm, then to 12 mm, tool centre at radius rho."""
        out = ["G21", "G90", "G0 Z5.0"]
        floor = 0.0
        for depth in (6.0, 12.0):
            out += [f"G0 X{rho:.3f} Y0.000", f"G0 Z{-floor:.3f}"]
            for k in range(1, 73):
                th = math.radians(5 * k)
                z = -(floor + (depth - floor) * k / 72)
                out.append(f"G1 X{rho * math.cos(th):.4f} Y{rho * math.sin(th):.4f} Z{z:.4f}")
            out += [
                f"G2 X{-rho:.3f} Y0.000 I{-rho:.3f} J0.000",
                f"G2 X{rho:.3f} Y0.000 I{rho:.3f} J0.000",
                "G0 Z5.0",
            ]
            floor = depth
        return "\n".join(out) + "\nM30\n"

    def _assert_ring_left(self, res, short=12.0):
        self.assertFalse(res.ok)
        self.assertTrue(any("material left outside the form" in v for v in res.violations))
        self.assertGreaterEqual(res.max_coverage_shortfall_mm, short - 1e-6)

    def test_only_the_straddling_cell_lies_outside_the_form(self):
        # GPT review C3: here no ordinary cell can give the refusal instead.
        self._assert_ring_left(self._ring(self.EMPTY, 47.749, 47.600))

    def test_thin_ring_generated_passes_and_empty_is_refused(self):
        # GPT review C4: form 47.80 and billet 47.95 share one 0.5 mm cell.
        prof = uniform_profile(n_z=2, n_theta=8, radius=47.80, z0=0.0, z1=12.0)
        out = gcode_mod.generate_mould_gcode(
            prof, gcode_mod.MouldParams(radial_allowance_mm=0.15)
        )
        ring = math.pi * 12.0 * (47.95 ** 2 - 47.80 ** 2)
        for dr in (0.5, 0.25, 0.1, 0.05):
            with self.subTest(radial_bin_mm=dr):
                done = self._ring(out["gcode"], 47.95, 47.80, radial_bin_mm=dr)
                self.assertTrue(done.ok, done.violations[:2])
                self.assertAlmostEqual(done.cleared_volume_mm3, ring, delta=1.0)
                self._assert_ring_left(self._ring(self.EMPTY, 47.95, 47.80, radial_bin_mm=dr))

    def test_much_narrower_rings(self):
        for width in (0.05, 0.01, 0.003, 0.0025, 0.001, 0.00001):
            with self.subTest(width=width):
                self._assert_ring_left(self._ring(self.EMPTY, 47.95, 47.95 - width))
                prof = uniform_profile(n_z=2, n_theta=8, radius=47.95 - width, z0=0.0, z1=12.0)
                out = gcode_mod.generate_mould_gcode(
                    prof, gcode_mod.MouldParams(radial_allowance_mm=width)
                )
                self.assertTrue(out["stock"].ok)

    def test_no_ring_needs_no_cut(self):
        for dr in (0.5, 0.25, 0.1, 0.05):
            with self.subTest(radial_bin_mm=dr):
                res = self._ring(self.EMPTY, 47.95, 47.95, radial_bin_mm=dr)
                self.assertTrue(res.ok, res.violations[:2])
                self.assertEqual(res.max_coverage_shortfall_mm, 0.0)

    def test_partly_cleared_outer_ring_is_refused(self):
        # (billet, form, inner edge of the tool): part of the ring stays in.
        for billet, form, inner in ((47.95, 47.80, 47.90), (47.60, 47.30, 47.45)):
            with self.subTest(billet=billet, form=form, inner=inner):
                # the 5 degree ramp chords sag 0.05 mm and clear the first
                # 6 mm on their way, so only the second 6 mm is certain
                left = self._ring(self._ring_cut(inner + 6.0), billet, form)
                self._assert_ring_left(left, short=5.9)
                whole = self._ring(self._ring_cut(form + 6.0), billet, form)
                self.assertTrue(whole.ok, whole.violations[:2])

    def test_skin_on_the_form_is_refused_on_every_grid(self):
        # Billet 45, form 40.30. The tool stops short of the form by `skin`.
        for dr in (0.5, 0.25, 0.1, 0.05):
            for skin, ok in ((0.2, False), (0.11, False), (0.09, True), (0.0, True)):
                with self.subTest(radial_bin_mm=dr, skin=skin):
                    res = self._ring(self._ring_cut(46.30 + skin), 45.0, 40.30, radial_bin_mm=dr)
                    self.assertEqual(res.ok, ok, res.violations[:1])

    def test_skin_is_found_wherever_the_form_sits_in_a_cell(self):
        for k in range(10):
            form = 40.0 + 0.05 * k
            with self.subTest(form=form):
                self.assertFalse(self._ring(self._ring_cut(form + 6.2), 45.0, form).ok)
                self.assertTrue(self._ring(self._ring_cut(form + 6.0), 45.0, form).ok)

    def test_fin_between_two_passes_is_refused(self):
        inner = self._ring_cut(46.0).replace("M30\n", "")
        fin = self._ring(inner + self._ring_cut(58.1), 60.0, 40.0)
        self.assertFalse(fin.ok)
        self.assertTrue(any("material left outside the form" in v for v in fin.violations))
        joined = self._ring(inner + self._ring_cut(57.9), 60.0, 40.0)
        self.assertTrue(joined.ok, joined.violations[:2])

    def test_missing_finish_passes_are_refused_at_the_depth_they_miss(self):
        # Tapered form, 0.2 mm allowance: without its finish passes the roughing
        # allowance stays on, at the bottom only or everywhere.
        prof = uniform_profile(n_z=2, n_theta=8, radius=42.0, z0=0.0, z1=24.0)
        prof.radii[0] = [41.9] * 8
        text = gcode_mod.generate_mould_gcode(
            prof, gcode_mod.MouldParams(radial_allowance_mm=0.2)
        )["gcode"]
        kw = dict(
            stock_radius_mm=42.2,
            stock_height_mm=24.0,
            surface_radius_at=lambda depth, theta: 41.9 + 0.1 * depth / 24.0,
        )
        self.assertTrue(self._res(text, **kw).ok)
        for marker in ("(finish depth 0.000", "(finish depth 18.000"):
            with self.subTest(cut_off_at=marker):
                res = self._res(text[: text.index(marker)], **kw)
                self.assertFalse(res.ok)
                self.assertGreater(res.max_form_skin_mm, 0.1)

    def test_inside_corner_between_finishing_moves_is_allowed_and_reported(self):
        # Eight scan angles put an inside corner at 112.5 degrees, between the
        # finishing moves at 110 and 115. The generator really leaves metal there.
        prof = uniform_profile(n_z=2, n_theta=8, radius=34.41, z0=0.0, z1=12.0)
        for row in prof.radii:
            row[:] = [34.41 - 1.95 * (1 - math.cos(math.pi * j / 2)) for j in range(8)]
        out = gcode_mod.generate_mould_gcode(prof, gcode_mod.MouldParams())
        self.assertTrue(out["stock"].ok)
        self.assertGreater(out["stock"].max_form_skin_mm, 0.05)
        self.assertLess(out["stock"].max_form_skin_mm, 0.1)

    @staticmethod
    def _valley(center, width, bottom, pointed=False):
        """Form of radius 40 with one valley, `width` degrees wide, at `center`."""

        def surface(depth, theta):
            off = abs((theta - center + 180.0) % 360.0 - 180.0) / (width / 2.0)
            if off >= 1.0:
                return 40.0
            return 40.0 - bottom * (1.0 - off if pointed else 1.0)

        return surface

    def test_valley_in_the_form_between_bin_centres_is_refused(self):
        # Grok review B-EDGE: the program for a plain 40 mm form, checked against
        # a form with a valley that no 5 degree bin centre reads.
        prof = uniform_profile(n_z=2, n_theta=8, radius=40.0, z0=0.0, z1=12.0)
        text = gcode_mod.generate_mould_gcode(prof)["gcode"]
        kw = dict(stock_radius_mm=40.5)
        self.assertTrue(self._res(text, **kw).ok)
        for center, width, bottom, pointed in (
            (0.0, 4.0, 1.0, False),
            (0.0, 4.0, 1.0, True),
            (0.0, 4.0, 5.0, False),
            (0.0, 4.0, 0.2, False),
            (45.0, 3.0, 0.5, False),
            (355.0, 1.0, 0.5, True),
            (201.3, 0.6, 0.5, False),
        ):
            with self.subTest(center=center, width=width, bottom=bottom, pointed=pointed):
                form = self._valley(center, width, bottom, pointed)
                res = self._res(text, surface_radius_at=form, **kw)
                self.assertFalse(res.ok)
                self.assertGreater(res.max_form_skin_mm, 0.1)

    def test_valley_narrower_than_the_reading_step_needs_its_angle(self):
        # The limit that is left: 0.4 degrees wide, between readings 0.5 apart.
        prof = uniform_profile(n_z=2, n_theta=8, radius=40.0, z0=0.0, z1=12.0)
        text = gcode_mod.generate_mould_gcode(prof)["gcode"]
        kw = dict(stock_radius_mm=40.5, surface_radius_at=self._valley(0.25, 0.4, 1.0))
        self.assertTrue(self._res(text, **kw).ok)
        self.assertFalse(self._res(text, form_theta_step_deg=0.25, **kw).ok)
        self.assertFalse(self._res(text, form_angles_deg=(0.25,), **kw).ok)

    def test_generator_refuses_its_own_unreachable_valley(self):
        # One scan angle 1 mm low. The finishing moves are 5 degrees apart: they
        # pass by the valley at 4 or 1 degrees, and reach it at 15.
        for n_theta, j, ok in ((90, 1, False), (360, 1, False), (24, 1, True)):
            prof = capture.LimbProfile(
                zs=[0.0, 12.0],
                thetas_deg=[k * 360.0 / n_theta for k in range(n_theta)],
                radii=[[39.0 if k == j else 40.0 for k in range(n_theta)] for _ in range(2)],
            )
            with self.subTest(n_theta=n_theta):
                if ok:
                    self.assertTrue(gcode_mod.generate_mould_gcode(prof)["stock"].ok)
                else:
                    with self.assertRaises(gcode_mod.GcodeError) as cm:
                        gcode_mod.generate_mould_gcode(prof)
                    self.assertIn("material left outside the form", str(cm.exception))

    @staticmethod
    def _oval(n_theta, amplitude, top=0.0):
        """An oval read at n_theta scan angles; its narrow end is `top` smaller."""
        th = [k * 360.0 / n_theta for k in range(n_theta)]
        row = [40.0 + amplitude * math.cos(2 * math.radians(t)) for t in th]
        return capture.LimbProfile(
            zs=[0.0, 12.0], thetas_deg=th, radii=[[r - top for r in row], row]
        )

    def test_cut_at_another_angle_does_not_stand_in_for_a_corner(self):
        # GPT review NOTE-2: at 282.857 and 278.182 degrees the first two leave
        # a point 0.101 mm outside the form uncut. The tool passes 6.0087 and
        # 6.0097 mm from it and has a radius of 6; the same 5 degree bin is cut
        # deeper at another angle. A little less oval, and the form is reached.
        for n_theta, amplitude, ok in (
            (7, 2.9, False), (11, 3.8, False), (7, 3.0, False), (5, 3.0, False),
            (7, 2.7, True), (11, 3.5, True), (24, 3.8, True),
        ):
            with self.subTest(n_theta=n_theta, amplitude=amplitude):
                prof = uniform_profile(n_z=2, n_theta=n_theta, radius=40.0, z0=0.0, z1=12.0)
                for row in prof.radii:
                    row[:] = [40.0 + amplitude * math.cos(2 * math.radians(t))
                              for t in prof.thetas_deg]
                if ok:
                    self.assertTrue(gcode_mod.generate_mould_gcode(prof)["stock"].ok)
                else:
                    with self.assertRaises(gcode_mod.GcodeError) as cm:
                        gcode_mod.generate_mould_gcode(prof)
                    self.assertIn("material left outside the form", str(cm.exception))

    def test_taper_does_not_hide_skin_behind_the_finishing_step(self):
        # Every pass leaves the same skin in the corners. On a tapered form the
        # pass one step higher must not stand in for the one that misses.
        for top in (0.0, 0.5, 2.0):
            for amplitude, ok in ((2.75, True), (3.2, False)):
                with self.subTest(top=top, amplitude=amplitude):
                    prof = self._oval(5, amplitude, top)
                    if ok:
                        self.assertTrue(gcode_mod.generate_mould_gcode(prof)["stock"].ok)
                    else:
                        with self.assertRaises(gcode_mod.GcodeError):
                            gcode_mod.generate_mould_gcode(prof)

    def test_wall_between_two_ends_of_a_cut_is_refused(self):
        # A ring cut from 8 degrees round to 352: the tool, 7.5 degrees wide to
        # each side, leaves a thin wall at 0. Both bins beside it are cut.
        x, y = 46.0 * math.cos(math.radians(8.0)), 46.0 * math.sin(math.radians(8.0))
        text = (
            f"G0 Z5.000\nG0 X{x:.4f} Y{y:.4f}\nG1 Z-4.000 F300.000\n"
            f"G3 X{x:.4f} Y{-y if gap else y:.4f} I{-x:.4f} J{-y:.4f} F1200.000\n"
            for gap in (True, False)
        )
        for program, ok in zip(text, (False, True)):
            with self.subTest(ok=ok):
                res = self._res(
                    program, stock_radius_mm=51.0, stock_height_mm=4.0,
                    surface_radius_at=lambda depth, theta: 41.0,
                )
                self.assertEqual(res.ok, ok)

    def test_clearance_follows_the_tool_path_at_the_exact_angle(self):
        # Straight moves against points inside and outside what the tool passes
        # over; the last one crosses the axis.
        a, slack = 6.0, 0.002
        for p0, p1 in (((50.0, -20.0), (45.0, 25.0)), ((46.0, 0.0), (46.0, 0.0)),
                       ((-20.0, -5.0), (30.0, 4.0))):
            for deg in range(0, 360, 5):
                c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
                got = sim_mod._sweep_on_ray(*p0, *p1, a, c, s)
                for k in range(0, 121):
                    r = 0.5 * k
                    ex, ey = p1[0] - p0[0], p1[1] - p0[1]
                    length2 = ex * ex + ey * ey
                    t = ((r * c - p0[0]) * ex + (r * s - p0[1]) * ey) / length2 if length2 else 0.0
                    t = min(1.0, max(0.0, t))
                    gap = math.hypot(r * c - p0[0] - t * ex, r * s - p0[1] - t * ey)
                    inside = got is not None and got[0] <= r <= got[1]
                    if gap < a - slack:
                        self.assertTrue(inside, (p0, p1, deg, r))
                    if gap > a + slack:
                        self.assertFalse(inside, (p0, p1, deg, r))

    def test_move_across_the_axis_counts_on_every_ray(self):
        # Both ends lie outside the tool radius, the middle covers the axis.
        text = "G0 Z5.000\nG0 X-20.000 Y-5.000\nG1 Z-2.000 F300.000\nG1 X20.000 Y-5.000\n"
        res = self._res(
            text, stock_radius_mm=0.9, stock_height_mm=2.0,
            surface_radius_at=lambda depth, theta: 0.5,
        )
        self.assertTrue(res.ok)
        self.assertEqual(res.max_form_skin_mm, 0.0)

    def test_pass_ending_on_the_billet_edge_survives_rounding(self):
        # The outermost roughing pass ends on the billet edge, and its rounded
        # coordinates can stop up to 0.0007 mm short of it. Billets are 0.5 mm
        # wider. A sweep of 40 wide ends, radius 46.5 + 0.0131 * k for k = 0 to
        # 39, was refused at these 8 when the boundary cell was read exactly on
        # the billet edge, and at none of the 40 now.
        for k in (1, 2, 3, 4, 11, 12, 13, 14):
            radius = 46.5 + 0.0131 * k
            with self.subTest(radius=radius):
                prof = uniform_profile(n_z=2, n_theta=8, radius=radius, z0=0.0, z1=18.0)
                prof.radii[0] = [radius - 30.0] * 8
                self.assertTrue(gcode_mod.generate_mould_gcode(prof)["stock"].ok)

    def test_program_for_a_smaller_billet_is_refused_on_a_wider_one(self):
        prof = uniform_profile(n_z=2, n_theta=8, radius=47.0, z0=0.0, z1=12.0)
        text = gcode_mod.generate_mould_gcode(prof)["gcode"]
        self.assertTrue(self._ring(text, 47.5, 47.0).ok)
        self._assert_ring_left(self._ring(text, 60.0, 47.0))

    def test_wide_oval_is_refused(self):
        # cross-section spread wider than the tool: finishing cannot reach the
        # roughing staircase at narrow angles, so the generator refuses
        prof = uniform_profile(n_z=2, n_theta=12, radius=40.0, z0=0.0, z1=12.0)
        prof.radii[0] = [30.0 if j % 2 == 0 else 45.0 for j in range(12)]
        prof.radii[1] = [30.0 if j % 2 == 0 else 45.0 for j in range(12)]
        with self.assertRaises(gcode_mod.GcodeError) as cm:
            gcode_mod.generate_mould_gcode(prof)
        self.assertIn("cross-section spread", str(cm.exception))


class TestPipeline(unittest.TestCase):
    def test_end_to_end_reproducible(self):
        def run(d):
            pts_path = os.path.join(d, "points.csv")
            with open(pts_path, "w", encoding="utf-8") as fh:
                fh.write("x,y,z\n")
                for x, y, z in fixtures.synthetic_limb_points():
                    fh.write(f"{x:.3f},{y:.3f},{z:.3f}\n")
            prof = capture.rings_from_points(capture.read_points(pts_path), 5.0, 24)
            regions = [rectify_mod.Region("t1", 20, 40, 90, 180, -0.3, "test"),
                       rectify_mod.Region("t2", 60, 80, 0, 90, 0.3, "test")]
            rect = rectify_mod.apply_table(prof, regions)
            tris = mesh.build_shell(rect, 3.0)
            stl = os.path.join(d, "s.stl")
            mesh.write_ascii_stl(tris, stl)
            res = gcode_mod.generate_mould_gcode(rect)
            with open(stl, "r", encoding="utf-8") as fh:
                stl_text = fh.read()
            return stl_text, res["gcode"], res["sim"]

        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
            s1, g1, sim1 = run(d1)
            s2, g2, sim2 = run(d2)
        self.assertEqual(s1, s2)
        self.assertEqual(g1, g2)
        self.assertTrue(sim1.ok)
        self.assertTrue(sim2.ok)


if __name__ == "__main__":
    unittest.main()
