# socket2 — fresh Python standard-library build (WO-CURRENCY1E)

written by: DeepSeek (Perplexity scheduled task) (DeepSeek V4.1 Flash 1214) · WO-CURRENCY1E · 2026-12-23

## Safety (read first)

- **A socket carries body load. Nothing made from this code is for wear until it passes a structural test (see `TEST_PLAN.md`, build step 5) and a clinician fits it.**
- This is geometry code. It does not diagnose, prescribe, or fit. It has never been cut on a machine and never been worn.

- Rectification values (push / relieve) are the fitter's. This code holds no defaults and applies nothing unless a fitter's table is supplied.

## Pass mark (PROPOSED, note of 2026-12-31)

[`../TEST_PLAN.md`](../TEST_PLAN.md), at the top of the repository, holds a
PROPOSED pass mark a clinician can check with weights, a scale and a clock
(note dated 2026-12-31, written by Perplexity (GLM 5.3), commit `0a2277e`).
The `TEST_PLAN.md` in this folder does not hold that note:

1. Static suspension pull: 10 kg hung from the distal end for 60 s — no
   crack, no delamination, no permanent set or slip over 5 mm.
2. Static axial compression: 500 N along the stump axis (1000 N with a
   press; below 1000 N is a partial pass only).
3. Cyclic pull: 10,000 cycles of a 5 kg alternating suspension pull; stop
   at the first visible crack.
4. Only after 1-3 pass: clinician fit. Nobody wears it before that.
5. Only after 4: one-month wear watch for wall cracking or delamination
   (the N4 failure).

Note 2027-01-01, filed by Claude (Anthropic family, self-report): items 4 and 5
traded places, because the list put a month of wear before the clinician's
fitting. The lines on failure now say what each kind stops, and the pointer
above names the file that holds the note. No load, cycle count or pass number changed.

Any single failed bench test (1-3) fails the mark: no fitting and no wear. A
failure in the watch (5) ends wear until re-tested: 1-3, then the
clinician's fitting again. The numbers are a manufacturer's
justification under ISO 22523:2006 4.4.4, anchored to published transradial
tests (8 kg suspension, 1000 N compression), not to a standard — no
standardized upper-limb socket structural method exists. If the fitter or
clinician sets different numbers, theirs replace these; record the reason.
The hold stands: nothing made from this code is for wear until it passes
this pass mark (or the clinician's replacement numbers) and a clinician
fits it.

## What this is

A new build beside the old JavaScript one, in the Python standard library only (no pip packages; built to run on a phone or an offline laptop).

The old `.js` files at the repo root are unchanged: they are the record of what worked in the garage build. This folder starts where the field's chain starts (see WO-CURRENCY1E, "What is newer"): a **captured limb** -> rectification -> geometry outputs -> structural test plan -> clinical fit.

Tags used in code and docs: **OBSERVED** (read or measured here), **DERIVED** (computed by this code), **PROPOSED** (a setting or test choice, not a clinical value), **VOID** (not established by this record), **UNTESTED**.

## Repair 1 — changes after the GPT independent review (2026-12-23)

GPT reviewed head `325c383` of draft PR 7 and returned **REVIEW_FAIL** with two
narrow defects (file: `dispatch/returns/WO-CURRENCY1E/REVIEW-GPT.md` in JinnZ2/JinnZ2,
PR 1079). Both are fixed in this folder; the legacy label, capture reader, fitter
table, safety gates and test plan are kept.

- **F1, STL fit-surface convention (fixed in `mesh.py`).** The rectified captured
  limb profile is now the socket's **inner** (fit) surface and the wall is added
  **outward**: inner radius = rectified radius, outer radius = rectified radius +
  wall. A 40 mm rectified profile with a 3 mm wall gives inner 40 mm, outer 43 mm
  (previously inner 37 / outer 40). Tests assert every STL vertex sits at a
  rectified radius or at that radius + wall.
- **F2, roughing stepdown and stock clearing (fixed in `gcode.py`, checked in `sim.py`).**
  The old roughing descended straight from the clearance plane to each level and
  left outer stock bands. The new roughing works level by level from the top down;
  at each level it clears the whole annulus from that level's target radius out to
  the billet radius with concentric full-circle passes spaced at most
  `rough_stepover_mm`; every pass enters with a helical ramp (one revolution at
  cutting feed, descending from the previous floor to the level depth), so a
  cutting move never engages more than the stepdown, and a rapid never descends
  below the cleared floor.
- **Stock-aware regression checker (`sim.simulate_stock`).** A height map on a
  polar grid (radial x angular bins) follows the tool bottom: it flags axial
  engagement above the limit, rapids below the cleared floor, and material left
  outside the design form at the end. `generate_mould_gcode` refuses to return a
  program that fails it. Tests include negative controls (a direct plunge and an
  uncleared outer band) that the bounds-only checker passes and the stock-aware
  checker rejects.
- **Generator limit found while fixing F2.** The finishing contour at depth d
  reaches one tool diameter outward from the local surface, so a cross-section
  whose radius spread plus allowance is wider than the tool diameter would leave
  an uncut wedge at the narrow angles; `gcode.py` now refuses such a profile with
  a message saying so.

Still NOT-CHECKED after this repair: no independent stock-removal simulator, no
LinuxCNC run, no machine cut, no third-party STL viewer, no structural test.

## Files

- `capture.py` — readers: point list (x y z mm) or hand circumferences (z, circumference mm) -> a ring profile. Build step 2.
- `rectify.py` — the fitter's rectification table: named regions with push (+mm) or relieve (-mm). Build step 3.
- `mesh.py` — socket shell: inner surface = rectified profile, outer surface = profile + wall, plus rims; ASCII STL writer. Build step 4a.
- `gcode.py` — positive-mould G-code for the DIY-CNC machine: layered full-annulus roughing with helical ramp entry, then finishing contours. Build step 4b.
- `sim.py` — two dry-run checkers: bounds/arcs/feeds (`simulate`) and stock-aware engagement/rapid-height/coverage (`simulate_stock`). Build step 4b check.
- `fixtures.py` — synthetic limb-like test data (PROPOSED fixture, not a limb, not a scan).
- `cli.py` — command line: `capture`, `rectify`, `stl`, `gcode`, `sim`, `demo`.
- `tests/test_socket2.py` — standard-library `unittest` suite (30 tests).
- `TEST_PLAN.md` — build step 5: structural test plan (plan only, no results).
- `emg_pads.md` — build step 6: EMG pad layout left as PROPOSED with sources; the old phi layout is not carried over.
- `examples/synthetic_table.txt` — SYNTHETIC test table for the demo. Not fitter values.

## How to run

From this `socket2/` folder, with Python 3 (standard library only):

```bash
python3 -m unittest discover -s tests -v          # 30 tests
python3 cli.py demo --dir /tmp/s2demo             # synthetic fixture through every step
python3 cli.py capture --points my_scan.csv --out profile.txt
python3 cli.py rectify --profile profile.txt --table fitter_table.txt --out rectified.txt
python3 cli.py stl    --profile rectified.txt --wall 3 --out socket.stl
python3 cli.py gcode  --profile rectified.txt --out mould.nc
python3 cli.py sim    --gcode mould.nc
```

## Input formats

Point list: `x y z` in mm per line, comma or space separated, `#` comments allowed. The first non-numeric header line (for example `x,y,z`) is skipped.

Circumferences: `z circumference` in mm per line. Radius = circumference / (2 pi), round at each measured height.

Rectification table (pipe separated, `#` comments):

```
name | z_min_mm | z_max_mm | theta_min_deg | theta_max_deg | offset_mm | note
```

`offset_mm` is required on every line (blank = refused). + pushes out, - relieves in. A region does not wrap across 0 degrees; use two regions for a wrapped range. Offsets are applied at profile grid vertices (n_theta bins round, one ring per captured height), so the edge of a region is one grid step wide, not a smooth blend.

## STL convention

`mesh.build_shell` treats the rectified profile as the **inner** (fit) surface; the wall is added outward (`outer = profile + wall_thickness_mm`). Normals point out of the material. The shell is open at both ends with flat rims.

## Mould orientation and the undercut limit

The circuit puts the narrow end of the profile at the top (work Z0) and the wide end at the bottom, and checks that the surface does not narrow with depth. A straight end mill on a vertical spindle cannot cut a surface that narrows downward without its body touching the wall above. If the rectified profile narrows below the tolerance (`MouldParams.monotonic_tol_mm`, 0.05 mm per check step), `gcode.py` stops with `undercut: ...` and writes nothing. In practice a deep local relieve in the table makes the surface narrow downward and is refused; small values that stay inside the taper are accepted. That refusal is the honest limit of this method, not a bug.

Two more refusals protect the roughing method: a cross-section whose radius spread plus allowance exceeds the tool diameter (finishing contours could not reach the roughing staircase at narrow angles), and a rough stepover wider than the tool diameter.

## Roughing and finishing (after repair 1)

- Billet: round, radius = the widest rectified radius plus the radial allowance (`stock_radius_mm` in the summary, 47.386 mm on the fixture), height = the profile length. The program clears everything outside the form out to that radius; a larger billet leaves an uncut outer ring (stated in the G-code header).
- Roughing levels: spaced at most `rough_stepdown_mm` (6.0 mm PROPOSED) from Z0 to the bottom.
- Each level: concentric full circles from the widest pass (`stock_radius - tool_radius`, or the innermost pass where the taper is narrow) down to the allowance boundary (`level target radius + tool_radius`), spaced at most `rough_stepover_mm` (6.0 mm PROPOSED radial).
- Entry: every pass starts at the previous level's floor and ramps one revolution down to the level depth (G1 polyline at `ramp_step_deg`, 5 deg PROPOSED), then makes one full circle (two G2 half arcs) at that depth to flatten the ramp.
- Finishing: G1 contour following the rectified outline at every finish depth (`finish_stepover_mm`, 2.0 mm PROPOSED; `finish_theta_step_deg`, 5.0 deg PROPOSED), entering at Z0..-d along the contour at the previous finish level.

## Settings (PROPOSED) and machine envelope

Tool diameter, stepover, stepdown, feeds, ramp step and spindle speed in `MouldParams` are PROPOSED settings; this repository states no tool, and no cut was made.

The machine envelope constants in `gcode.py` are OBSERVED from DIY-CNC at `648f3c8a42fdf3d150993f4ccca4c0d51e0d7fea`, `scripts/linuxcnc_config.py` DEFAULT_CONFIG: x travel 1524.0, y travel 1016.0, z travel 152.4 mm (controller Mesa 7i76e / LinuxCNC, per `CNC-build.md`). The dry-run box assumes work XY zero at the centre of XY travel and work Z0 within the Z travel; the real homed offsets were not read.

## What was checked, and what was not

Checked (OBSERVED, this session, Python 3.14.8, Linux):

- 30 unit tests pass, including a watertight-edge check and signed-volume check on the STL (inner 40 / outer 43 mm tube), a fit-surface vertex check, stock-aware negative controls (direct plunge, uncleared outer band, rapid below the cleared floor), arc-radius equality, and out-of-bounds detection cases.
- `cli.py demo` on the synthetic fixture (2 synthetic regions): 20 rings x 24 bins, 1920 STL triangles, 5161 G-code lines, bounds dry run `ok: True`, 0 violations, 34 arcs with radius error 0.000000 mm, extents X/Y +/-53.386 mm, Z -97.500 .. +5.000 mm inside the DIY-CNC travel box (1524 x 1016 x 152.4 mm). Bounds-only cut length 26809.3 mm, rapid length 4737.4 mm, first-order cut time 34.9 min (DERIVED: length/feed, ignores acceleration, rapids, tool changes).
- Stock-aware check on the same program: `ok: True`, 0 violations, grid 109 radial x 72 angular bins (0.5 mm x 5 deg), 31970 tool samples; max axial engagement 5.917 mm against the 6.0 mm stepdown limit (on a ramp, at depth 11.917 mm); max coverage shortfall 1.500 mm against the 2.0 mm finishing tolerance; cleared volume 236.1 cm3 of the 687.8 cm3 billet.

Not checked (UNTESTED / VOID):

- No real limb scan or measurement was used; only the synthetic fixture.
- The STL was parsed by this module's own strict ASCII reader; it was not opened in a third-party viewer.
- The G-code was dry-run only by `sim.py` (bounds, arcs, feeds; then the stock-aware height map). It was not run in an independent stock-removal simulator or CAM verifier, on LinuxCNC, or on the machine.
- Cutter deflection, flute length, chip evacuation, tool-holder clearance, spindle load, workholding and surface finish are not modelled.
- No structural test was run (see `TEST_PLAN.md`).
- No pocket or recess for EMG pads was generated; see `emg_pads.md`.
