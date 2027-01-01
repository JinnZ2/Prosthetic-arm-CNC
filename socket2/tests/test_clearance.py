# written by: Perplexity (Perplexity Computer session, GLM 5.3) · 2026-12-29 · PROPOSAL, not merged
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import fixtures  # noqa: E402
import capture  # noqa: E402
import rectify  # noqa: E402
import gcode  # noqa: E402
import clearance  # noqa: E402


def _fixture_rectified():
    pts = fixtures.synthetic_limb_points()
    prof = capture.rings_from_points(pts, slice_height_mm=5.0, n_theta=24)
    regions = rectify.load_table(
        str(Path(__file__).resolve().parents[1] / "examples" / "synthetic_table.txt")
    )
    return rectify.apply_table(prof, regions)


def _tool_8mm(stickout=120.0, nut=25.0):
    # 8 mm dia x 50 mm flute x 150 mm OAL long-reach carbide end mill,
    # held in an Elaire 8 mm collet in a DeWalt DWP611. Catalogue numbers.
    return clearance.ToolAssembly(
        cutting_diameter_mm=8.0,
        shank_diameter_mm=8.0,
        flute_length_mm=50.0,
        stickout_mm=stickout,
        collet_nut_diameter_mm=nut,
    )


class ClearanceTests(unittest.TestCase):
    def test_dwp611_8mm_cutter_passes_on_the_fixture(self):
        rect = _fixture_rectified()
        params = gcode.MouldParams(tool_diameter_mm=8.0)
        res = clearance.check_clearance(rect, params, _tool_8mm())
        self.assertTrue(res["ok"], res["violations"])
        self.assertAlmostEqual(
            res["summary"]["required_stickout_mm"],
            res["summary"]["mould_length_mm"] + 10.0,
        )

    def test_short_stickout_refused_nut_enters_stock(self):
        rect = _fixture_rectified()
        params = gcode.MouldParams(tool_diameter_mm=8.0)
        res = clearance.check_clearance(rect, params, _tool_8mm(stickout=50.0))
        self.assertFalse(res["ok"])
        joined = " | ".join(res["violations"])
        self.assertIn("stickout", joined)
        self.assertIn("collet nut", joined)

    def test_short_stickout_body_inside_stock(self):
        rect = _fixture_rectified()
        params = gcode.MouldParams(tool_diameter_mm=8.0)
        res = clearance.check_clearance(rect, params, _tool_8mm(stickout=80.0))
        self.assertFalse(res["ok"])
        self.assertTrue(
            any("router body" in v for v in res["violations"]), res["violations"]
        )

    def test_default_12_mm_tool_has_no_collet(self):
        rect = _fixture_rectified()
        params = gcode.MouldParams()  # default tool_diameter_mm = 12.0
        tool = clearance.ToolAssembly(
            cutting_diameter_mm=12.0,
            shank_diameter_mm=12.0,
            flute_length_mm=50.0,
            stickout_mm=120.0,
            collet_nut_diameter_mm=25.0,
        )
        res = clearance.check_clearance(rect, params, tool)
        self.assertFalse(res["ok"])
        self.assertTrue(
            any("not holdable" in v for v in res["violations"]), res["violations"]
        )

    def test_cutter_wider_than_shank_refused(self):
        rect = _fixture_rectified()
        params = gcode.MouldParams(tool_diameter_mm=12.0)
        tool = clearance.ToolAssembly(
            cutting_diameter_mm=12.0,
            shank_diameter_mm=8.0,
            flute_length_mm=50.0,
            stickout_mm=120.0,
            collet_nut_diameter_mm=25.0,
        )
        res = clearance.check_clearance(rect, params, tool)
        self.assertFalse(res["ok"])
        self.assertTrue(
            any("cannot pass through the collet" in v for v in res["violations"]),
            res["violations"],
        )

    def test_flute_shorter_than_stepdown_refused(self):
        rect = _fixture_rectified()
        params = gcode.MouldParams(tool_diameter_mm=8.0)
        tool = clearance.ToolAssembly(
            cutting_diameter_mm=8.0,
            shank_diameter_mm=8.0,
            flute_length_mm=4.0,  # < rough_stepdown 6.0
            stickout_mm=120.0,
            collet_nut_diameter_mm=25.0,
        )
        res = clearance.check_clearance(rect, params, tool)
        self.assertFalse(res["ok"])
        self.assertTrue(
            any("flute length" in v for v in res["violations"]), res["violations"]
        )

    def test_fat_nut_hits_the_form_gpt_style(self):
        # GPT's WO-CNCVERIFY1 arithmetic: a 25 mm holder at a finishing
        # tool-centre radius near 52.9 mm reaches inward to about 40.4 mm,
        # past a 46.9 mm surface. Here the same nut pushed below the stock
        # top must be named in the violations.
        rect = _fixture_rectified()
        params = gcode.MouldParams(tool_diameter_mm=8.0)
        res = clearance.check_clearance(rect, params, _tool_8mm(stickout=60.0, nut=25.0))
        self.assertFalse(res["ok"])
        self.assertTrue(
            any("hits the mould form" in v for v in res["violations"]),
            res["violations"],
        )

    def test_tool_diameter_mismatch_is_flagged(self):
        rect = _fixture_rectified()
        params = gcode.MouldParams(tool_diameter_mm=12.0)
        res = clearance.check_clearance(rect, params, _tool_8mm())
        self.assertFalse(res["ok"])
        self.assertTrue(
            any("generated for a" in v for v in res["violations"]), res["violations"]
        )

    def test_workholding_and_slenderness_advisories_present(self):
        rect = _fixture_rectified()
        params = gcode.MouldParams(tool_diameter_mm=8.0)
        res = clearance.check_clearance(rect, params, _tool_8mm())
        joined = " | ".join(res["warnings"])
        self.assertIn("workholding", joined)
        self.assertIn("slenderness", joined)
        self.assertGreater(res["summary"]["checked_positions"], 0)


if __name__ == "__main__":
    unittest.main()
