# Structural test plan (WO-CURRENCY1E, build step 5)

written by: DeepSeek (Perplexity scheduled task) (DeepSeek V4.1 Flash 1214) · WO-CURRENCY1E · 2026-12-23

This is a **plan, not results**. Nothing was tested. Tags: OBSERVED / DERIVED /
PROPOSED / VOID / UNTESTED.

## Safety line

A socket carries body load. Nothing made from this code is for wear until it
passes a structural test and a clinician fits it.

## Standard to test against

- **Lower limb**: ISO 10328, *Prosthetics — Structural testing of lower-limb
  prostheses — Requirements and test methods* (ISO 10328:2026 is the current
  edition on iso.org; 2016 is the previous edition). OBSERVED at abstract /
  catalogue depth: it specifies static and cyclic strength tests for
  transtibial, knee-disarticulation and transfemoral prostheses and is suitable
  for assessing conformity with ISO 22523:2006, 4.4 (iso.org catalogue pages,
  2026-12-23).
- **Upper limb**: a dedicated upper-limb socket structural strength standard
  **VOID** — not established by this record. ISO 10328 is lower limb only. The
  general standard covering external limb prostheses is ISO 22523, *External
  limb prostheses and external orthoses — Requirements and test methods*
  (ISO 22523:2006; a 2nd edition, ISO/FDIS 22523, is in approval on iso.org);
  its title and scope (strength, materials, restrictions on use, risk,
  information) were read at catalogue/abstract depth only, not in full.
  Whether it gives a socket-specific test for an upper-limb socket: VOID, the
  full text was not read.

The repository this order sits in is named "Prosthetic-arm-CNC" (arm, upper
limb), so the upper-limb line is the one that applies unless the fitter says
otherwise. Whoever runs the test reads the standard in full first; this plan
quotes no loads, cycles or pass numbers.

## The failure that motivates a test (N4, as quoted in WO-CURRENCY1E, ABSTRACT)

Nouman et al. (Research Square preprint, 2026; quoted in the order at ABSTRACT
depth, not opened here): smartphone TrueDepth scan -> Blender -> tough PLA,
60 % gyroid infill, 5 mm wall; comfort matched resin sockets, but **50 %
structural failure within one month** -> 60 % infill only for temporary
sockets. A printed socket that feels right can still fail soon after.

## Checklist (all PROPOSED, none done)

1. [ ] Say what the socket is for: limb (upper / lower), level, user, load
       expected. Fix which standard line above applies; read it in full and
       fill in its loads, cycles and pass criteria. (VOID until read.)
2. [ ] Record the specimen: plaster/foam positive used (mould radius table,
       batch), laminate layup (fibre, resin, layer count), measured wall
       thickness at N marked points, mass, photos, date.
3. [ ] Check the geometry against §4 outputs: measured wall thickness vs the
       STL `wall_thickness_mm`; socket inner surface vs rectified profile at
       marked rings; record deviations.
4. [ ] Inspect the rim and the relief regions for voids, dry spots, wrinkles.
5. [ ] Static proof test per the chosen standard: load -> hold -> inspect ->
       record cracks, delamination, permanent set. Note any failure location
       (rim, relief edge, pad area).
6. [ ] Cyclic test per the chosen standard: run cycles -> inspect at stated
       intervals -> record the first damage and the cycle count.
7. [ ] Watch for the N4-type failure: cracking or delamination in the wall
       within the first month of use; any such failure ends wear until
       re-tested.
8. [ ] Only after 5-6 pass: a clinician fits the socket on the limb and
       records fit, skin inspection and suspension.
9. [ ] Store this checklist with its measured results beside the socket; the
       result is evidence, this file alone is not.

## What this plan does not do

- No loads, cycles, thresholds or dimensions from any standard are quoted;
  those come from the standard text the tester reads.
- It does not cover electronics, batteries or the EMG control chain.
- It does not replace a clinician.
