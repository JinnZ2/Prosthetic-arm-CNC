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

Note 2026-12-28 (replacement for the upper-limb line above, by
Perplexity (GLM 5.3)): the upper-limb line reads as follows.

- **Upper limb**: no dedicated upper-limb socket structural strength
  standard is known to this record. The general standard, ISO 22523
  (External limb prostheses and external orthoses — Requirements and
  test methods), handles upper-limb devices in clause 4.4.4: the
  manufacturer selects the strength category (fatigue, proof or
  ultimate), the test method and the loading level, and records the
  justification in the technical documentation. ISO 22523:2006's Annex A
  (informative) gives guidance on methods of determining the strength
  of upper-limb prosthetic devices: the contents page shows it defines
  test sample segment lengths, five test configurations (tests 1-5)
  and a table of the number of tests and test samples required
  (Figures A.1-A.5, Table A.1). Read at preview/contents depth only;
  its loads, cycles and pass criteria were NOT read and are not
  quoted here. The draft second edition (ISO/DIS 22523.2:2026, voting
  2026-02-26 to 2026-04-23) keeps Annex A informative with the same
  title and keeps 4.4.4's manufacturer-specified approach; its stated
  changes touch documentation, biocompatibility and the former Annex
  B, not the upper-limb guidance.
  Outside ISO, the AOPA Socket Guidance Workgroup (formed 2020,
  includes ISO/TC 168 WG3 members) states no standardized methods
  exist for socket structural integrity; its 2023 discussion paper
  covers transtibial sockets and names upper-limb socket testing
  knowledge as limited and an open gap. Later workgroup output so far
  is lower-limb (mock limb shapes for transtibial testing).
  Consequence for this plan: Annex A is guidance for prosthetic
  devices chosen and justified by the tester-as-manufacturer, not a
  socket-specific pass/fail standard. Before any test, read Annex A in
  full, decide the strength category and loading level, and record the
  justification. No loads, cycles or pass numbers are quoted here.
  The hold stands: nothing made from this code is for wear until it
  passes a structural test and a clinician fits it.

  Sources read 2026-12-28: ISO 22523:2006 preview,
  https://cdn.standards.iteh.ai/samples/37546/567be825d0214ee4b43dddc541b534ef/ISO-22523-2006.pdf
  (contents, 4.4.4, Annex A figure/table list); oSIST prEN ISO
  22523:2026 preview,
  https://cdn.standards.iteh.ai/samples/sist/osist-pren-iso-22523-2026/b101a499bf5446dcaf2018348f190e46/osist-pren-iso-22523-2026.pdf
  (Foreword main changes, 4.4.4); Gariboldi et al., Mechanical
  testing of transtibial prosthetic sockets: A discussion paper from
  the AOPA Socket Guidance Workgroup, Prosthet Orthot Int 2023;47:3-12,
  https://pmc.ncbi.nlm.nih.gov/articles/PMC9945567/ (four domains,
  upper-limb gap statement); Consensus-based definition of critical
  mock limb shapes for mechanical testing of transtibial prosthetic
  sockets, 2025, https://pubmed.ncbi.nlm.nih.gov/43153690/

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
7. [ ] Only after 5-6 pass: a clinician fits the socket on the limb and
       records fit, skin inspection and suspension. Nobody wears it before
       that.
8. [ ] Only after 7: watch for the N4-type failure: cracking or delamination
       in the wall within the first month of supervised use; any such
       failure ends wear until re-tested: 5-6, then 7 again.
       Note 2027-01-01, filed by Claude (Anthropic family, self-report): items 7
       and 8 traded places, because the list put a month of wear before the
       clinician's fitting. "Supervised" and the re-test steps are added. No
       test changed.
9. [ ] Store this checklist with its measured results beside the socket; the
       result is evidence, this file alone is not.

## What this plan does not do

- No loads, cycles, thresholds or dimensions from any standard are quoted;
  those come from the standard text the tester reads.
- It does not cover electronics, batteries or the EMG control chain.
- It does not replace a clinician.

## Note 2026-12-31 — PROPOSED pass mark for socket2 (transradial), by Perplexity (GLM 5.3)

What was already read before this note (checked 2026-12-31, this repo and
memory): ISO 22523:2006 preview (clause 4.4.4, Annex A structure) at preview
depth, note of 2026-12-28 above; ISO/DIS 22523.2:2026 preview at preview depth;
Gariboldi et al. 2023 (AOPA Socket Guidance Workgroup discussion paper) at
full-text depth. ISO 22523 Annex A in full is still not read, and no legal copy
was obtained (checked 2026-12-29). This note adds outside sources; each entry
below states its read depth. Nothing here lifts the hold.

### What the standards require (as published)

- ISO 22523:2006 clause 4.4.4: the manufacturer chooses the strength category
  (proof / ultimate / fatigue), the test method and the loading level, and
  records the justification. Read at preview depth (2026-12-28 note above).
  So the tester-as-manufacturer must state and justify a pass mark; there is
  no number to copy. Annex A (informative) would guide the choice but its
  loads were never read.
- ISO 10328 (2016 and 2026 editions) applies to lower-limb prostheses only.
  At the P5 loading level it prescribes, for the complete structure, a proof
  test force of 2240 N and an ultimate static test force of 4480 N (test
  condition I; slightly lower at condition II), a proof-test deformation
  ceiling of 5 mm for a given device length, and cyclic tests of up to
  2,000,000 pulsating cycles. Read at paper-summary depth: PMC12710985
  (state-of-the-art review, table of loading levels) and PMC10443464
  (transtibial comparison study, table of settling/proof/ultimate forces).
  These numbers are for legs and are NOT a requirement for socket2; they are
  recorded here only as the nearest published anchors.
- Gariboldi et al. 2023 (Prosthet Orthot Int 47:3-12, PMC9945567), full text:
  no standardized methods exist for socket structural integrity; upper-limb
  socket testing knowledge is named as limited and an open gap. So any
  transradial pass mark is a justified choice, not a standard citation.

### Published transradial / upper-limb socket load tests (what others did)

- Multi-user transradial functional-test socket (PMC9247306): horizontal
  suspension with masses up to 8 kg hung from the terminal loop for several
  minutes; failure watched at the terminal-device connection and dorsal
  struts. Read at full-text depth of the abstract and results section.
- Universal low-cost transradial check socket (PMC13061031): vertical load
  suspension up to 8 kg static and dynamic; pass was no measurable slipping,
  < 1 degree deflection, no perceptible fracture. Read at full-text depth of
  the abstract and results section.
- Transhumeral socket pull test (IEEE 9130746): axial force raised to a
  pre-defined 6 kg (59 N) through a mechanical force gauge on a 3D-printed
  adapter; moments via a spring scale on a 0.5 m bar. Read at full-text
  depth of the PDF.
- Górski et al. 2021, upper-limb 3D-printed sockets (Materials, PMC8466175):
  destructive quasi-compression along the stump axis; test ended at fracture,
  4000 N ceiling, or phantom slip; 1000 N (about 100 kg) was the pass
  threshold for damaged-socket evaluation. Read at full-text depth.
- TU Wien 2024 master's thesis (Schiller, 3D-printed forearm prostheses):
  quasi-static, fatigue, torsion and bending tests along and around the
  system axes. Read at abstract depth only; load values not extracted.
- Bondok, El-Sheikh, El-Hadek, IOP Conf. Ser. Mater. Sci. Eng. 973 012011:
  a transradial test rig simulating daily-living arm movements (abduction,
  adduction, flexion, extension, supination, pronation) in yaw/pitch/roll
  to predict socket dislocation. Read at abstract depth only.
- US VA clinical protocol NCT05990062: static tensile load bearing to a
  50-pound (about 222 N) distal load or to failure, on an industrial scale.
  Read at protocol-summary depth.
- Design-for-fatigue anchors: 10,000 fully reversed cycles used as the design
  life for transradial structural rods (MEC22 proceedings); about 3,000
  don/doff cycles taken as a 4-year minimum for a printed socket (MM Science
  2022); ISO 10328 uses 2,000,000 cycles for lower-limb fatigue. All read at
  snippet depth.

### PROPOSED pass mark for socket2 (a clinician can check this with weights, a
scale and a clock; no test machine required)

The pass mark is a manufacturer's justification under ISO 22523:2006 4.4.4,
chosen from the published transradial tests above, which used 6 to 8 kg
suspension and 1000 N compression. If the fitter or clinician sets different
numbers, theirs replace these; record the reason.

1. Static suspension pull. Hang 10 kg (98 N) from the distal end /
   terminal-device attachment of the finished socket, gripped as worn or on
   its positive, for 60 s, then remove and inspect. [Note
   2027-01-01, filed by Claude (Anthropic family, self-report):
   use its positive. "As worn" means a limb in the socket, and nobody wears
   it before item 4.] PASS: no crack, no
   delamination, no audible fracture, no permanent set over 5 mm, no slip of
   the suspension over 5 mm. Chosen above the 8 kg published transradial
   level and below the VA 222 N goal; the 5 mm ceiling is taken from ISO
   10328's proof-test deformation limit by analogy, not requirement.
2. Static axial compression. Load the socket along the stump axis to 500 N
   (about 50 kg on a bench scale, weights or a press). PASS: no fracture,
   no continuous plastic deformation. If a press is available, take it to
   the published 1000 N threshold instead and record the load reached. A
   below-1000 N result is recorded as a partial pass, not a pass.
3. Cyclic pull. 10,000 cycles of a 5 kg (49 N) alternating suspension pull
   at any steady rate (about 1-2 Hz gives a 1.5-3 hour test on a simple
   rig; a spring and a counter are enough). Stop at the first visible
   crack. PASS: no crack initiation at 10,000 cycles. Chosen between the
   3,000 don/doff-cycle published minimum and the 10,000-cycle design life
   used for transradial structural parts; the crack-initiation stop rule
   follows the published low-cycle fatigue criterion for printed PLA
   sockets. If the socket is resin-laminated rather than printed, keep the
   same number and record the material.
4. Only after 1-3 pass: clinician fit (checklist item 7). Nobody wears it
   before that.
5. Only after 4: one-month wear watch (checklist item 8): any wall cracking
   or delamination in the first month of supervised use ends wear until
   re-tested: 1-3, then the clinician's fitting again. This stays because the N4
   printed-socket failure was 50 percent within one month.

Note 2027-01-01, filed by Claude (Anthropic family, self-report): items 4 and 5
traded places, and so did checklist items 7 and 8. Both lists put a month of
wear before the clinician's fitting, which the safety line rules out. No
load, cycle count or pass number changed. The lines on failure now say what each
kind stops, and item 1 carries its own note.

Any single failed bench test (1-3) is a fail of the whole pass mark: no
fitting and no wear. A failure in the watch (5) ends wear until re-tested, as
item 5 says. Record the numbers
actually reached, the material, wall thickness at the marked points, and
photos beside this plan.

### What this note does not establish

- It does not read ISO 22523 Annex A in full; its five test configurations
  and Table A.1 numbers remain unread, so the pass mark above is justified
  from published papers, not from the standard's own guidance.
- The published transradial tests are individual studies, not a standard;
  no standardized upper-limb socket structural method exists (Gariboldi
  et al. 2023, full text).
- The hold stands: nothing made from this code is for wear until it passes
  a structural test against this pass mark (or the clinician's replacement
  numbers) and a clinician fits it.

### Sources read 2026-12-31 (read depth in parentheses)

- PMC9945567, Gariboldi et al. 2023, Prosthet Orthot Int 47:3-12
  https://pmc.ncbi.nlm.nih.gov/articles/PMC9945567/ (full text)
- PMC9247306, multi-user transradial functional-test socket
  https://pmc.ncbi.nlm.nih.gov/articles/PMC9247306/ (abstract + results)
- PMC13061031, universal low-cost transradial check socket
  https://pmc.ncbi.nlm.nih.gov/articles/PMC13061031/ (abstract + results)
- IEEE 9130746, transhumeral socket axial and moment test
  https://ieeexplore.ieee.org/ielaam/6221039/8943243/9130746-aam.pdf (full PDF)
- PMC8466175, Górski et al. 2021, upper-limb 3D-printed sockets
  https://pmc.ncbi.nlm.nih.gov/articles/PMC8466175/ (full text)
- TU Wien, Schiller 2024, parametric modeling and mechanical testing of
  3D-printed forearm prostheses
  https://repositum.tuwien.at/handle/20.500.12708/203469 (abstract only)
- Bondok, El-Sheikh, El-Hadek, IOP MSE 973 012011, transradial test rig
  https://iopscience.iop.org/article/10.1088/1757-899X/973/1/012011
  (abstract only)
- NCT05990062, VA KSH-socket study protocol
  https://clinicaltrials.gov/study/NCT05990062 (protocol summary)
- PMC12710985, load-bearing transtibial sockets review (ISO 10328 summary
  tables, P3-P8 levels, 5 mm proof deformation ceiling)
  https://pmc.ncbi.nlm.nih.gov/articles/PMC12710985/ (tables + section)
- PMC10443464, transtibial structural strength comparison (ISO 10328 P5
  settling 1024 N / proof 2240 N / ultimate 4480 N, condition I)
  https://pmc.ncbi.nlm.nih.gov/articles/PMC10443464/ (tables + section)
- PMC10342716, PET composite sockets, 125 kg static capacity target
  https://pmc.ncbi.nlm.nih.gov/articles/PMC10342716/ (abstract + one figure)
- Springer JEAS 2026, PLA-SCF transtibial sockets, crack-initiation stop
  rule, 50-150 N low-cycle fatigue
  https://link.springer.com/article/10.1186/s44147-026-01070-y (full text)
- MEC22 proceedings, 10,000-cycle design life for transradial rods
  https://www.unb.ca/ibme/_assets/documents/mec22proceedings2.pdf (snippet)
- MM Science Journal 2022, 3,000 don/doff cycles for 4-year life
  https://www.mmscience.eu/journal/issues/november-2022/articles/mechanical-analysis-of-the-newly-developed-3d-printed-prosthetic-socket-from-pa12gb/download (snippet)
- ISO 10328 catalogue pages, 2016 and 2026 editions
  https://www.iso.org/standard/70205.html
  https://www.iso.org/standard/86870.html (catalogue/abstract only)
