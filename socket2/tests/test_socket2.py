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
        # signed volume matches a 12-sided tube of outer 40, inner 37, height 100
        vol = mesh.signed_volume(parsed)
        poly = 0.5 * n * math.sin(2.0 * math.pi / n)
        want = poly * (40.0 ** 2 - 37.0 ** 2) * 100.0
        self.assertAlmostEqual(vol, want, delta=abs(want) * 0.005)
        self.assertGreater(vol, 0.0)

    def test_wall_must_leave_an_inner_radius(self):
        prof = uniform_profile(n_z=2, n_theta=6, radius=5.0, z0=0.0, z1=10.0)
        with self.assertRaises(mesh.MeshError):
            mesh.build_shell(prof, 5.0)
        with self.assertRaises(mesh.MeshError):
            mesh.build_shell(prof, 6.0)
        with self.assertRaises(mesh.MeshError):
            mesh.build_shell(prof, 0.0)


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
        # XY stays inside the stock radius plus the tool radius
        lim = s["stock_radius_mm"] + 1e-6
        self.assertLessEqual(sim.extents["x"][1], lim)
        self.assertGreaterEqual(sim.extents["x"][0], -lim)
        self.assertLessEqual(sim.extents["y"][1], lim)
        self.assertGreaterEqual(sim.extents["y"][0], -lim)
        # arcs: two half circles per clearing pass
        arcs_expected = s["rough_levels"] * (4 + 1) * 2
        self.assertEqual(text.count("\nG2 "), arcs_expected)
        self.assertEqual(sim.arcs, arcs_expected)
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
