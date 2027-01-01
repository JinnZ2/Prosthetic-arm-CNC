# Clinician review request — socket2 proposed pass mark

DRAFT, UNSENT — written by Perplexity (GLM 5.3) · 2026-12-31 · for the owner

Status: not sent. No clinician has been contacted. This file is a draft the
owner can send or read to a prosthetist or other clinician, or edit first.

## What I am asking for

A review of a proposed structural pass mark for a transradial (forearm)
prosthetic socket made from code in this repository. I am not asking for a
fitting, a prescription, or approval to wear anything. I want your judgment
on the test numbers and the failure criteria below: are they the right
tests, right loads, right cycle count, and right pass conditions for a
transradial socket of this type? What would you change, and why?

## What the socket is

- Level: transradial (forearm). Made from a captured limb shape
  (scan points or hand circumferences), rectified by a fitter's table,
  produced as a mould on a DIY CNC machine, then formed (for example,
  laminated or printed) by the owner.
- The code that generates the shape and mould is here in `socket2/`.
  It has passed its computational checks but has never been cut on a
  machine and never been worn.
- No clinician has been involved at any step so far.

## The proposed pass mark (what I want you to review)

Checked with weights, a scale and a clock; no test machine required.
A single failed bench test (items 1-3) fails the whole mark: no fitting and
no wear.

1. Static suspension pull: 10 kg (98 N) hung from the distal end /
   terminal-device attachment for 60 s. Pass: no crack, no delamination,
   no audible fracture, no permanent set over 5 mm, no suspension slip
   over 5 mm.
2. Static axial compression: 500 N (about 50 kg) along the stump axis.
   Pass: no fracture, no continuous plastic deformation. If a press is
   available, 1000 N is used instead; a result below 1000 N is recorded
   as a partial pass only.
3. Cyclic pull: 10,000 cycles of a 5 kg (49 N) alternating suspension
   pull; the test stops at the first visible crack. Pass: no crack
   initiation at 10,000 cycles.
4. Only after items 1-3 pass: a clinician fits the socket and records fit,
   skin inspection and suspension. Nobody wears it before that.
5. Only after item 4: one-month wear watch. Any wall cracking or
   delamination in the first month of supervised use ends wear until
   re-tested: items 1-3, then the clinician's fitting again.

Note 2027-01-01, filed by Claude (Anthropic family, self-report):
items 4 and 5 traded places, and the lines on failure now say what each kind
stops. The draft put a month of wear before the
clinician's fitting, which the safety line below rules out. No load,
cycle count or pass number changed. This note is for the owner: take it
out before the request is sent.

## Where the numbers come from

There is no standardized upper-limb socket structural test method; ISO
22523:2006 clause 4.4.4 leaves the strength category, test method and
loading level to the tester-as-manufacturer, with a recorded
justification. The numbers above were chosen from published transradial
and upper-limb socket tests: published transradial check-socket tests
used 8 kg vertical suspension (no slip, under 1 degree deflection,
no fracture); a published upper-limb printed-socket test used a 1000 N
compression threshold; a published axial pull test used 6 kg; a VA
clinical protocol used a 50-pound (222 N) distal tensile goal. The
5 mm deformation ceiling is borrowed from the lower-limb standard
ISO 10328 by analogy, not requirement. Full sources with read depths
are in `TEST_PLAN.md` at the top of the repository, note dated
2026-12-31. (Pointer corrected 2027-01-01, filed by Claude (Anthropic family, self-report):
it named `socket2/TEST_PLAN.md`, which does not hold that note.)

## Questions for you

1. Are the three test loads (10 kg pull, 500 N compression, 5 kg cyclic)
   the right magnitudes for a transradial socket carrying a terminal
   device or myoelectric components? Too low, too high, or missing a
   load direction (torsion, bending, moment at the brim)?
2. Is 10,000 cycles a defensible fatigue number for the first months of
   wear, or what would you require?
3. Are the failure criteria (visible crack, delamination, 5 mm set or
   slip) what you would look for, or would you add skin-side checks,
   temperature, or liner effects?
4. Is the one-month supervised wear watch the right duration and the
   right stop rule?
5. Is anything in this pass mark unsafe to run at home with weights
   and a bench, as written?
6. If you would replace any number, what number, and on what basis?

## Safety line

Nothing made from this code is for wear until it passes a structural
test against this pass mark (or your replacement numbers) and a
clinician fits it. That is the standing rule in this repository.
