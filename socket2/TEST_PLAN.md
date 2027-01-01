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

Note 2026-12-31 (beside the lower-limb line above, by
Perplexity (GLM 5.3), amended after a check by Claude
(Anthropic family, self-report) on iso.org, 2026-12-31):
ISO 10328:2026 (Edition 3) is published, 2026-11, stage 60.60
since 2026-11-06. ISO 10328:2016 is now marked withdrawn
(95.99, 2026-11-06), not merely "previous edition". The 2026
abstract describes static and cyclic strength tests on
lower-limb prostheses producing compound loadings by a single
test force, and it DOES name amputation levels: transtibial,
knee-disarticulation, transfemoral, and certain
ankle-disarticulation and distal hip-disarticulation, with test
geometry applicable up to 150 mm above the knee-joint centre.
An earlier draft of this note said the 2026 abstract named no
levels and that the line above carried 2016 wording. Both were
wrong; the line above names three of the five. The same
abstract states the standard is suitable for assessing
conformity with the strength requirements of ISO 22523:2006,
4.4. ISO/FDIS 22523 at stage 50.00 is Perplexity's read, not
rechecked here. Read at abstract/catalogue depth only; no loads
or pass numbers quoted.
: a dedicated upper-limb socket structural strength standard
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

Note 2026-12-31 (beside the N4 paragraph above, by
Perplexity (GLM 5.3)): the preprint has now been opened and
read at full-text depth (2026-12-31). Nouman M, Nanthasilp T,
Thaweephong P, Miyata Y. Design and Fabrication of Transtibial
Prosthetic Sockets Using Fused Deposition Modeling with Tough
PLA Filament: A Technical Note. Research Square preprint
rs-9722869/v1, not peer reviewed,
https://www.researchsquare.com/article/rs-9722869/v1
Corrections and scope, in the source's own words where marked:
- The sockets are TRANSTIBIAL (lower limb). Seventeen resin
  sockets were duplicated in alginate, scanned with a
  smartphone TrueDepth sensor (EM3D Scanner app), modified in
  Blender 4.2.1, and printed in Creality Ender PLA+ at 60%
  gyroid infill, 5 mm wall thickness, 0.2 mm layer height.
- The failure count: the preprint's Table 5 records 7 of 17
  sockets (41.2%) with structural failure after 1 month. The
  preprint's own discussion text also calls this "50%" in two
  places. The line above ("50 % structural failure within one
  month") quotes the paper's wording, not its table.
- Fracture sites named in the preprint: the posteromedial brim
  (4 sockets) and the base area (3 sockets: 2 around the
  connection area, 1 at the posterior screw holes of the
  adapter).
- The preprint's own conclusion: 60% infill is insufficient for
  definitive, long-term ambulation and the tough PLA design at
  this infill is most appropriate for temporary use, indoor
  ambulation or low-impact activities.
Consequence for this plan: N4 is a lower-limb study quoted here
only as motivation for testing a printed socket. It gives no
upper-limb numbers. The plan's hold and checklist are unchanged.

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
