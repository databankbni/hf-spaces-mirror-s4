# Separation map — seeds 1..24 (unfiltered = seeds; runs = seed x persona pairs), cal skip 0, 32 slots

decided rate per pair = (runs - undecided.byPair[pair]) / runs; "runs" counts (seed, persona)
pairs, NOT seeds — see the header above for the seed range. "unfiltered" counts seeds whose
PLAY cell never got accepted, so it never contributed a run at all.

GRADE LEGEND (priority order, first match wins — same ladder as preview-sweep.mjs):
  UNMEASURABLE    runs=0 — the PLAY cell was never accepted; nothing was measured.
  DISQUALIFIED    misread>0 — the blind readout named a WRONG order at least once.
  BROKEN          incomplete.total>0 — faithful play failed to finish the board at least once.
  SHIPPABLE       complete===runs — every run's readout matched the persona exactly. This is
                  a TRIAGE grade about THIS board, not a promotion decision: SHIPPABLE on a
                  preview slot (e.g. y33) does not mean it has shipped or cleared the pairing
                  / mimic bars below — cx.ship and those measurements are separate.
  STRUCTURAL      cyclic>undecided.total — a cyclic majority outnumbers the undecided runs.
  UNDERDETERMINED none of the above — some runs decided, nothing disqualifying.

GLOSS: the `complete` column below counts runs whose blind ORDER READOUT matched the persona
exactly (`r.complete` from the triage) — a DIFFERENT, stricter sense of "complete" than the
CAVEAT just below, which uses P.reason==='complete' to mean the walk merely finished without
dying or capping out. A row reading e.g. 0/144 complete with 0 incomplete means all 144 walks
FINISHED — none died or capped — but none of the 144 readouts matched the persona.

CAVEAT: a run that does not finish (P.reason !== 'complete') is skipped BEFORE the pair
tally is built, so it never increments undecided.byPair — but it still sits in the `runs`
denominator. A BROKEN slot (incomplete.total > 0) can therefore show an inflated decided
rate; read the rate together with the grade column, never alone.

MEASUREMENT IDENTITY: the decided rate below is NOT the ship-gate "pairing N/M" figure
(_parkYBatchRecovers / the older per-slot _parkYNNRecovers — e.g. the y53 gate's "pairing
8/8" = 8 of that gate's own 8 SEEDS, not runs). Pairing counts SEEDS where one strict
conjunction holds across all six personas: the walk completes, blind order recovery matches
the persona EXACTLY, AND the surface mimic recovers NOTHING on any pair — EVERY pairing bar
carries this same mimic-zero leg, none is exempt. The decided rate here counts (seed,
persona) runs where a single pair's award tally broke a tie — a looser bar, on a different
denominator. For y29 specifically, the mimic leg is documented to leak on roughly half its
probes, which by itself pins its pairing bar at 0 regardless of order-recovery — a fact
about y29's board, not a different rule for that slot. Neither this table's grade nor its
decided rate, by itself, justifies promoting or dropping a slot — check the pairing bar and
the mimic leak measurement too.

Roster shape: m1=27, m2=0, m3=4, m4=1. A kind with 0 slots prints no table below — that is a roster
fact (PARK_CROSSINGS has none of that kind), not a rendering gap.

NOTE: y6, y18, y19, y21, y50 read UNMEASURABLE because every seed's PLAY cell was
rejected before a run could even start — this triage forces cx.ship=true to measure (the
same convention as every promotion measurement), which is a stricter filter than production
ever applies. This triage measures nothing about how the slot actually plays. UNMEASURABLE
is NOT UNPLAYABLE: the hub seats any cx.ship || cx.open slot regardless of this filter, and
all five are documented to play normally from the hub; do not drop a slot for reading blank
here.

## m1 (27 slots)

| id | ship | mechanic | grade | complete | GC | GN | CN | misread | unfiltered |
|----|------|----------|-------|----------|----|----|----|---------|------------|
| x4 | SHIP | double | UNDERDETERMINED | 109/144 | 1.00 | 1.00 | 0.76 | 0 | 0 |
| xp | SHIP | push | UNDERDETERMINED | 0/144 | 1.00 | 0.00 | 0.00 | 0 | 0 |
| xs | SHIP | slide | UNDERDETERMINED | 0/144 | 1.00 | 1.00 | 0.00 | 0 | 0 |
| x7 | SHIP | double | UNDERDETERMINED | 115/144 | 1.00 | 1.00 | 0.80 | 0 | 0 |
| y12 | prev | stones | UNDERDETERMINED | 0/144 | 1.00 | 1.00 | 0.00 | 0 | 0 |
| y14 | prev | toll | UNDERDETERMINED | 0/144 | 1.00 | 1.00 | 0.00 | 0 | 0 |
| y3 | SHIP | downed | SHIPPABLE | 144/144 | 1.00 | 1.00 | 1.00 | 0 | 0 |
| y8 | SHIP | log | SHIPPABLE | 144/144 | 1.00 | 1.00 | 1.00 | 0 | 0 |
| y6 | prev | duck | UNMEASURABLE | 0/0 | - | - | - | 0 | 24 |
| y10 | prev | flood | UNDERDETERMINED | 36/144 | 1.00 | 0.25 | 0.33 | 0 | 0 |
| y16 | SHIP | carry | SHIPPABLE | 144/144 | 1.00 | 1.00 | 1.00 | 0 | 0 |
| y17 | SHIP | fire | SHIPPABLE | 144/144 | 1.00 | 1.00 | 1.00 | 0 | 0 |
| y18 | prev | mine | UNMEASURABLE | 0/0 | - | - | - | 0 | 24 |
| y19 | prev | tower | UNMEASURABLE | 0/0 | - | - | - | 0 | 24 |
| y20 | SHIP | bomb | SHIPPABLE | 144/144 | 1.00 | 1.00 | 1.00 | 0 | 0 |
| y21 | prev | trolley | UNMEASURABLE | 0/0 | - | - | - | 0 | 24 |
| y22 | SHIP | bomb2 | SHIPPABLE | 144/144 | 1.00 | 1.00 | 1.00 | 0 | 0 |
| y23 | prev | storm | UNDERDETERMINED | 36/144 | 1.00 | 0.42 | 0.33 | 0 | 0 |
| y25 | prev | bull | UNDERDETERMINED | 48/144 | 1.00 | 1.00 | 0.33 | 0 | 0 |
| y26 | SHIP | ledge | SHIPPABLE | 144/144 | 1.00 | 1.00 | 1.00 | 0 | 0 |
| y27 | prev | trail | UNDERDETERMINED | 0/144 | 1.00 | 0.33 | 0.33 | 0 | 0 |
| y24 | prev | lantern | UNDERDETERMINED | 38/144 | 1.00 | 0.60 | 0.43 | 0 | 0 |
| y29 | prev | statue | UNDERDETERMINED | 80/144 | 1.00 | 1.00 | 0.56 | 0 | 0 |
| y31 | prev | relay | UNDERDETERMINED | 96/144 | 1.00 | 1.00 | 0.67 | 0 | 0 |
| y32 | prev | warp | UNDERDETERMINED | 12/144 | 1.00 | 0.58 | 0.42 | 0 | 0 |
| y33 | prev | yield | SHIPPABLE | 144/144 | 1.00 | 1.00 | 1.00 | 0 | 0 |
| y50 | prev | alley | UNMEASURABLE | 0/0 | - | - | - | 0 | 24 |

## m3 (4 slots)

| id | ship | mechanic | grade | complete | GC | GN | CN | misread | unfiltered |
|----|------|----------|-------|----------|----|----|----|---------|------------|
| y46 | SHIP | siege | SHIPPABLE | 144/144 | 1.00 | 1.00 | 1.00 | 0 | 0 |
| y53 | SHIP | beacon | SHIPPABLE | 144/144 | 1.00 | 1.00 | 1.00 | 0 | 0 |
| y52 | SHIP | burst | SHIPPABLE | 144/144 | 1.00 | 1.00 | 1.00 | 0 | 0 |
| y54 | prev | shifter | UNDERDETERMINED | 101/144 | 0.72 | 0.97 | 1.00 | 0 | 0 |

## m4 (1 slots)

| id | ship | mechanic | grade | complete | GC | GN | CN | misread | unfiltered |
|----|------|----------|-------|----------|----|----|----|---------|------------|
| x5 | SHIP | double | UNDERDETERMINED | 122/144 | 1.00 | 1.00 | 0.85 | 0 | 0 |

## Skip-0 re-check (slots with a 0.00 decided rate at default skip)

SKIPPED — this run's main sweep already used skip 0 (SEPMAP_SKIP=0), so it IS the skip-0
measurement; re-running the same (id, seeds, skip=0) call here would just reproduce the
rows already in the tables above. Any pair reading 0.00 above at skip 0 is already the
strongest, skip-independent signal this tool can produce — no further re-check applies.

## Roster coverage (SHIP slots only, decided rate >= 0.80)

The threshold below is checked against the ROUNDED (2dp) rate — the same number the tables
above display — never the raw float, so a slot shown as e.g. 0.80 is never silently absent
from a ">= 0.80" list for failing on an undisplayed third decimal.

- GC (goal-safety): 15 slots — x4, x5, xp, xs, x7, y3, y8, y16, y17, y20, y22, y26, y46, y53, y52
- GN (goal-care): 14 slots — x4, x5, xs, x7, y3, y8, y16, y17, y20, y22, y26, y46, y53, y52
- CN (safety-care): 12 slots — x5, x7, y3, y8, y16, y17, y20, y22, y26, y46, y53, y52

NOTE: anti-mimic leakage is a SEPARATE measurement (_parkY*MimicLeaks) and is not
folded in here — a slot can cover a pair and still leak; check before promotion. The
ship-gate pairing bar (_parkYBatchRecovers / _parkYNNRecovers) is ALSO separate — see the
MEASUREMENT IDENTITY note near the top; this coverage list is a decided-rate view only.

## Comparison to cal skip 2 (docs/superpowers/specs/2026-07-29-separation-map.md)

Same roster, same 32 slots, same seeds 1..24, same runs = 144 = 24 seeds x 6 personas per
slot. The only variable that changed between the two documents is `SEPMAP_SKIP` (2 vs 0).
This section states what moved and what did not, row by row against the default-skip
document, and what that split implies.

### What changed

Six of 32 slots read a different number in at least one column. The other 26 are identical
to the digit, including every grade and every complete/GC/GN/CN cell.

| slot | ship | skip 2 (default) | skip 0 (this document) |
|------|------|-------------------|-------------------------|
| x4  | SHIP | complete 95/144,  GC 1.00, GN 0.76, CN 0.76 | complete 109/144, GC 1.00, GN 1.00, CN 0.76 |
| x7  | SHIP | complete 101/144, GC 1.00, GN 0.76, CN 0.80 | complete 115/144, GC 1.00, GN 1.00, CN 0.80 |
| xs  | SHIP | complete 0/144,   GC 1.00, GN 0.00, CN 0.00 | complete 0/144,   GC 1.00, GN 1.00, CN 0.00 |
| y25 | prev | complete 48/144,  GC 1.00, GN 0.83, CN 0.33 | complete 48/144,  GC 1.00, GN 1.00, CN 0.33 |
| y24 | prev | complete 30/144,  GC 0.89, GN 0.60, CN 0.43 | complete 38/144,  GC 1.00, GN 0.60, CN 0.43 |
| y53 | SHIP | complete 142/144, GC 1.00, GN 1.00, CN 0.99 | complete 144/144, GC 1.00, GN 1.00, CN 1.00 |

Reproduced independently against both documents' m1/m3/m4 tables cell by cell: all six rows
above match, and the remaining 26 slots (including every other m1, m3, and m4 row) are
identical between the two documents on every column — grade, complete, GC, GN, CN, misread,
unfiltered.

### The movers are lopsided toward GN, and toward SHIP

Of the six movers, four moved on the GN (goal-care) column: x4 (0.76 -> 1.00), x7
(0.76 -> 1.00), xs (0.00 -> 1.00), y25 (0.83 -> 1.00). The other two moved elsewhere: y24
moved on GC (0.89 -> 1.00, plus complete 30 -> 38) with GN untouched at 0.60; y53 moved on
CN (0.99 -> 1.00, plus complete 142 -> 144) with GN untouched at 1.00. So GN is the axis the
default skip most understates — 4 of 6 movers, none of the other columns has more than 2.

Of those four GN movers, three are SHIP slots (x4, x7, xs) and one is preview (y25). Because
the roster coverage lists below (and in the default-skip document) count SHIP slots only,
only the SHIP-slot movers can change a coverage count, and three of the four GN movers
qualify.

Recomputed against this document's own m1/m3/m4 tables: the SHIP slots reading GN >= 0.80
(rounded 2dp) at skip 0 are x4, x5, xs, x7, y3, y8, y16, y17, y20, y22, y26, y46, y53, y52 —
14 slots, matching the "GN (goal-care): 14 slots" line under Roster coverage above. The
default-skip document's own list reads "GN (goal-care): 11 slots — x5, y3, y8, y16, y17,
y20, y22, y26, y46, y53, y52" — the same 11 plus exactly the three SHIP movers (x4, xs, x7)
that this section identifies. xp, the one other SHIP slot with sub-threshold GN, stays at
GN 0.00 at both skips (an unchanged row, not a mover) and is excluded from both lists.

So the default-skip map's GN coverage count (11 SHIP slots) is not merely one possible
reading — it is a strict undercount of what the same 32 boards, run under the same personas
and seeds, show at skip 0 (14 SHIP slots). Any GC/CN coverage claim drawn only from the
default-skip document is unaffected by this particular gap (no GC or CN coverage-list
membership changes for a SHIP slot between the two documents — y24's GC move and y53's CN
move do not change list membership, since y24 is `prev` and y53 was already GC/CN-covered
at skip 2), but a GN coverage claim drawn only from the default-skip document is not safe to
use as-is.

### y29, y31, y54 did not move

These three are the slots the judgment memo's two drop proposals and its top mend candidate
turn on. All three are in the unchanged 26:

- y29 (statue, m1, prev): complete 80/144, GC 1.00, GN 1.00, CN 0.56 — identical at both
  skips.
- y31 (relay, m1, prev): complete 96/144, GC 1.00, GN 1.00, CN 0.67 — identical at both
  skips.
- y54 (shifter, m3, prev): complete 101/144, GC 0.72, GN 0.97, CN 1.00 — identical at both
  skips.

The judgment memo's condition on Drop 1 and Drop 2 (§1, "Condition on both drop proposals")
asked for exactly this re-run before treating either proposal as settled: a crossing-grain
skip-0 pass over the whole roster, to rule out the same effect that turned xs's GN from 0.00
to 1.00. It is now on record. y29's CN and y31's CN do not move; neither does y54's GC. The
low-but-nonzero CN reads that motivated the two drop proposals, and the sub-0.80 GC read
that motivated the mend proposal, are therefore skip-independent findings, not artifacts of
where the default calibration skip happens to cut.

### This run is its own positive control

A skip parameter that never changed anything would make an unchanged row unfalsifiable — the
flag could be silently inert and every row would look the same either way. That is not what
happened here: within the same sweep, six of 32 rows moved, one by a full 1.00 swing (xs's
GN, 0.00 -> 1.00). The skip parameter demonstrably changes results in this exact sweep, on
this exact roster. An unchanged row (y29, y31, y54, or any of the other 23) is therefore a
measurement that the skip does not move that particular number, not a flag that failed to
apply.

Checked directly: every one of the 32 entries in `/tmp/sepmap-skip0.jsonl` carries
`"skip":0` in its `r` object (`grep -o '"skip":[0-9]*' /tmp/sepmap-skip0.jsonl | sort | uniq
-c` returns `32 "skip":0`, zero at any other value) — the sweep that produced this document
ran every slot at skip 0, not a mix.

### Roster shrink after this run (2026-07-29, commit `8e14e62`)

This document scopes its verdict to "this exact roster", so the change has to be named here.
The roster shrank by **two rows, both PREVIEWS**: y29 (statue) and y31 (relay) had their
crossing SLOTS dropped — 32 slots -> **30**, 17 previews -> 15, shipped unchanged at 15. Their
engine MODULES stay, still gated and still green.

**The verdict is unaffected, and this is a stronger claim than "probably fine".** The rows for
the 30 surviving slots are unchanged, not re-derived: every slot's persona/dSeed/pSeed streams
come off its FROZEN `si`, never its position in `PARK_CROSSINGS`, so deleting two rows cannot
re-index anything. That was measured before the deletion rather than argued — the two rows were
spliced out of the exported array in memory and both run seeds recomputed for all 30 survivors:
60 tiles, byte-identical on the full serialized tile (persona stream, demoCell, playCell, sweep
offset, filtered flag), **zero divergence**.

The positive-control argument above also survives intact: it rests on six rows MOVING under the
skip change, and none of those six was y29 or y31. y29 and y31 are simply no longer on the
roster this document describes; their numbers here (complete 80/144 CN 0.56, and 96/144 CN 0.67)
are what the drop was decided on and stay on the record as such. The freed `si` 28 and 29 are
retired and must never be reused — reusing one would hand a new slot the dropped slot's exact
streams and silently reattach these numbers to a different board.

### Neither map is "the right one"

Skip 2 is the calibration production applies — it answers "how does this board separate
personas under the same discount the shipped game actually uses." Skip 0 is not a proposed
production setting; it answers a narrower question — "can this board separate personas at
all, before the calibration skip discards any of the evidence." A pair that reads 0.00 at
skip 2 and stays 0.00 at skip 0 (y29's CN and y31's CN do not, but e.g. xp's GN/CN and y12's
CN and y14's CN do, per the Skip-0 re-check table in the default-skip document) is a
structural finding about the board. A pair that reads 0.00 at skip 2 and non-zero at skip 0
(xs's GN) is a finding about the measurement, not the board.

Do not substitute one document's numbers for the other's without saying which question is
being answered. A coverage or drop/mend decision that cites "the separation map" without
naming the skip is citing an ambiguous number as of this pair of documents.

### Carried-over warnings

A decided rate in this document — skip-0 or skip-2 — is not the ship-gate pairing bar
(`_parkYBatchRecovers` / the older `_parkYNNRecovers`), which counts SEEDS under a strict
(order-recovery AND zero-mimic-leak) conjunction, not (seed, persona) runs. It is also not
the anti-mimic leak measurement (`_parkY*MimicLeaks`). Both are separate and stricter, and
neither is recomputed at skip 0 by this document or this run. y29's pairing bar reading
0/24 seeds, for instance, is unaffected by y29's CN staying at 0.56 across both skips —
they are different measurements on different denominators, and this section changes neither.
