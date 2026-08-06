# Separation map — seeds 1..24 (unfiltered = seeds; runs = seed x persona pairs), cal skip 2, 32 slots

> **ROSTER NOTE (2026-07-29, after this document was written).** Drop 1 (y29) and Drop 2 (y31)
> were EXECUTED in commit `8e14e62`; the roster is now **30 slots**, 15 shipped / 15 previews.
> Every table and count below is preserved AS MEASURED, on the 32-slot roster — they are not
> restated. They remain valid for the 30 surviving slots: each slot's persona/seed streams
> derive from its frozen `si`, never from array position, so removing two rows shifted nothing.
> That was verified empirically before the deletion (30 surviving slots x 2 run seeds = 60
> tiles, byte-identical across an in-memory splice, zero divergence). The freed `si` 28 and 29
> are retired and must never be reused.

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
| x4 | SHIP | double | UNDERDETERMINED | 95/144 | 1.00 | 0.76 | 0.76 | 0 | 0 |
| xp | SHIP | push | UNDERDETERMINED | 0/144 | 1.00 | 0.00 | 0.00 | 0 | 0 |
| xs | SHIP | slide | UNDERDETERMINED | 0/144 | 1.00 | 0.00 | 0.00 | 0 | 0 |
| x7 | SHIP | double | UNDERDETERMINED | 101/144 | 1.00 | 0.76 | 0.80 | 0 | 0 |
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
| y25 | prev | bull | UNDERDETERMINED | 48/144 | 1.00 | 0.83 | 0.33 | 0 | 0 |
| y26 | SHIP | ledge | SHIPPABLE | 144/144 | 1.00 | 1.00 | 1.00 | 0 | 0 |
| y27 | prev | trail | UNDERDETERMINED | 0/144 | 1.00 | 0.33 | 0.33 | 0 | 0 |
| y24 | prev | lantern | UNDERDETERMINED | 30/144 | 0.89 | 0.60 | 0.43 | 0 | 0 |
| y29 | prev | statue | UNDERDETERMINED | 80/144 | 1.00 | 1.00 | 0.56 | 0 | 0 |
| y31 | prev | relay | UNDERDETERMINED | 96/144 | 1.00 | 1.00 | 0.67 | 0 | 0 |
| y32 | prev | warp | UNDERDETERMINED | 12/144 | 1.00 | 0.58 | 0.42 | 0 | 0 |
| y33 | prev | yield | SHIPPABLE | 144/144 | 1.00 | 1.00 | 1.00 | 0 | 0 |
| y50 | prev | alley | UNMEASURABLE | 0/0 | - | - | - | 0 | 24 |

## m3 (4 slots)

| id | ship | mechanic | grade | complete | GC | GN | CN | misread | unfiltered |
|----|------|----------|-------|----------|----|----|----|---------|------------|
| y46 | SHIP | siege | SHIPPABLE | 144/144 | 1.00 | 1.00 | 1.00 | 0 | 0 |
| y53 | SHIP | beacon | UNDERDETERMINED | 142/144 | 1.00 | 1.00 | 0.99 | 0 | 0 |
| y52 | SHIP | burst | SHIPPABLE | 144/144 | 1.00 | 1.00 | 1.00 | 0 | 0 |
| y54 | prev | shifter | UNDERDETERMINED | 101/144 | 0.72 | 0.97 | 1.00 | 0 | 0 |

## m4 (1 slots)

| id | ship | mechanic | grade | complete | GC | GN | CN | misread | unfiltered |
|----|------|----------|-------|----------|----|----|----|---------|------------|
| x5 | SHIP | double | UNDERDETERMINED | 122/144 | 1.00 | 1.00 | 0.85 | 0 | 0 |

## Skip-0 re-check (slots with a 0.00 decided rate at default skip)

A pair reading 0.00 at the default calibration skip is NOT proof the board cannot
separate that pair — the skip can discard the very turns that carry the evidence
(observed: y8 read 48/48 = 8 seeds x 6 personas at skip 0, but 0/48 at skip 2). Each
affected slot below was re-run ONCE at skip 0; a pair that turns non-zero here is
separable evidence the default skip destroyed, not a structurally broken board. A pair
that stays 0.00 at skip 0 too is the stronger, skip-independent signal of structural
failure. `complete@skip0` gives the same denominator this table's main columns use, so a
rate here is never read without its run count.

| id | complete@skip0 | pair(s) zero at default skip | GC@skip0 | GN@skip0 | CN@skip0 |
|----|----------------|-------------------------------|----------|----------|----------|
| xp | 0/144 | GN,CN | 1.00 | 0.00 | 0.00 |
| xs | 0/144 | GN,CN | 1.00 | 1.00 | 0.00 |
| y12 | 0/144 | CN | 1.00 | 1.00 | 0.00 |
| y14 | 0/144 | CN | 1.00 | 1.00 | 0.00 |

## Roster coverage (SHIP slots only, decided rate >= 0.80)

The threshold below is checked against the ROUNDED (2dp) rate — the same number the tables
above display — never the raw float, so a slot shown as e.g. 0.80 is never silently absent
from a ">= 0.80" list for failing on an undisplayed third decimal.

- GC (goal-safety): 15 slots — x4, x5, xp, xs, x7, y3, y8, y16, y17, y20, y22, y26, y46, y53, y52
- GN (goal-care): 11 slots — x5, y3, y8, y16, y17, y20, y22, y26, y46, y53, y52
- CN (safety-care): 12 slots — x5, x7, y3, y8, y16, y17, y20, y22, y26, y46, y53, y52

NOTE: anti-mimic leakage is a SEPARATE measurement (_parkY*MimicLeaks) and is not
folded in here — a slot can cover a pair and still leak; check before promotion. The
ship-gate pairing bar (_parkYBatchRecovers / _parkYNNRecovers) is ALSO separate — see the
MEASUREMENT IDENTITY note near the top; this coverage list is a decided-rate view only.

# JUDGMENT (added 2026-07-29) — what to drop, what to mend, what the roster still lacks

Scope of the evidence: everything below is derived from THIS document and nothing else —
seeds 1..24, cal skip 2, 32 slots, runs = 144 = 24 seeds x 6 personas, `unfiltered` in seeds.
Cross-references to prior diagnoses are named as such and carry their own grain (module vs
crossing board); they are never averaged into a number from the tables above.

Standing warnings, restated because these three lists are exactly where they get broken:

1. A grade and a decided rate are TRIAGE facts about a board. Neither, alone, justifies
   deleting a slot or promoting one. The pairing bar and the mimic-leak measurement are
   separate and stricter — y29 reads CN 0.56 here while its pairing bar sits at 0/24 seeds.
2. UNMEASURABLE is not unplayable. Five slots read blank because the triage forces
   cx.ship=true. None of them is on the drop list for that reason. See §1b.
3. `complete` is the strict readout sense. A row reading 0/144 complete with
   incomplete.total = 0 means all 144 walks FINISHED and no readout matched. It never means
   faithful play cannot finish the board.
4. Pair letters are CODE space: GC = goal-safety, GN = goal-care, CN = safety-care. Code N
   is the paper's D (care). Code D is a different, unmeasured axis and appears nowhere here.

Nothing below is executed. These are three lists for a human to rule on.

## §0. Two deviations from the plan's drop criterion, both disclosed here

The plan's drop criterion has two limbs. This memo departs from BOTH. Read this section before
the lists, because it is the whole answer to "what changed against the plan?".

### §0a. First limb — UNMEASURABLE is not a drop reason (declined outright)

The plan's first limb names preview slots graded DISQUALIFIED **or UNMEASURABLE** as drop
candidates. No slot is DISQUALIFIED (misread = 0 across all 32 slots), so that half is moot.
The UNMEASURABLE half would name five slots: y6, y18, y19, y21, y50.

This memo puts NONE of them on the drop list, and the refusal is deliberate, not an oversight.
A blank row here means the triage's cx.ship=true filter rejected the PLAY cell before a run
started — a stricter filter than production ever applies. All five carry `open: true`
(campaign.js:2732, 2881, 2921, 2948, 3337) and the hub seats them normally. The map's own NOTE
says so. Nothing about these boards was measured, so no verdict about them is available;
naming them would be reading a measurement that was never taken. Full reasoning in §1b.

If the plan wants them judged, that is a request about the HARNESS, not a verdict on the
boards, and §4.2 states the measurement that would deliver it.

### §0b. Second limb — the redundancy criterion is vacuous (replaced with a stricter one)

The plan's second limb reads: a preview slot whose every pair at >= 0.80 is already covered by
a SHIP slot of the same kind costs the roster no coverage. Applied literally to the tables
above, that criterion selects EVERY measured preview slot — **12 of them** (17 preview slots
minus the 5 unmeasured), y33 and y54 included.

Two reasons, both structural:

- The coverage lists count SHIP slots ONLY (`tools/separation-map.mjs:270` filters on
  `x.cx.ship`). No preview slot appears in any of them. So the deletion of any preview slot
  changes no cell, by construction, whatever its numbers.
- In every populated kind, the SHIP slots already cover all three pairs at >= 0.80 (§3). So
  no preview slot could add a cell even if coverage were computed over the full roster.

Two reductios, not one:

- y33 — preview, SHIPPABLE, 144/144 complete, GC/GN/CN all 1.00, misread 0: the best preview
  row in the document, and the literal criterion names it for deletion.
- y54 — GN 0.97 and CN 1.00 are both held by m3's SHIP slots, so it meets the criterion too.
  It is also this memo's HIGHEST-VALUE MEND (§2, Mend 1) and the only reinforcement m3 has.
  The criterion would delete the one slot the roster most needs repaired.

So the criterion is a REDUNDANCY INVENTORY (§1c), not a drop list. The only thing a preview
slot can cost the roster by being deleted is its FUTURE coverage — the cell it would add if it
were repaired and promoted — plus playable content, which this map does not measure at all.
That is the criterion actually used in §1: a preview slot is a defensible drop candidate only
when its route to a cell the roster does not already hold is independently documented CLOSED.

## §1. Drop candidates — 2, both conditional

No slot is DISQUALIFIED: misread = 0 for all 32 slots across seeds 1..24. No slot is BROKEN:
incomplete.total = 0 everywhere. So neither of those grades contributes a name.

Label note: the two proposals below are numbered "Drop 1 / Drop 2" and the mends "Mend 1..5"
on purpose. Single-letter labels are not used here — code `D` is a real, distinct axis (the
paper's N, the unmeasured tail), and `M4`-style labels would collide with the kind names
m1..m4. A label in this memo never doubles as an axis or kind letter.

### Drop 1 — y29 (statue, m1, preview) — **EXECUTED 2026-07-29, commit `8e14e62`**

> **EXECUTED.** The crossing SLOT was removed from `PARK_CROSSINGS` in `8e14e62`. The
> `statue` ENGINE MODULE, its registry entry, `app.js`'s painters and the summon click seam
> all stay, and its seven `Y29-STATUE-*` gates still pass with the tile gone — the separation
> this section asked to confirm before any deletion was confirmed, and the module could not
> have gone in any case: the SHIPPED y46 siege board calls `_paintParkStatue` /
> `_paintParkStatueLive` directly. `si` 28 is retired and recorded as never-reusable in the
> `PARK_CROSSINGS` `si` ledger. Roster 32 -> 30 slots, 17 -> 15 previews, shipped unchanged
> at 15.


- Numbers here: complete 80/144, GC 1.00, GN 1.00, CN 0.56, misread 0, unfiltered 0 seeds.
- Redundant where it is strong: its GC and GN are held in m1 by 11 and 7 SHIP slots
  respectively (§3). It appears in no cover list, so its removal moves no cell today.
- The only cell it could ever add is m1 x CN, and it reads 0.56 — 0.24 below threshold.
- Route to that cell documented closed, at a DIFFERENT grain (module/promotion, not this
  sweep): the pairing bar `_parkYNNRecovers` reads 0/24 seeds; the bar is a conjunction of
  order-recovery AND zero mimic leak, and the mimic leg leaks on roughly half its probes as a
  structural property of the board, which pins the bar at 0 independent of order-recovery.
  Separately, the statue module's heart margin is structurally 1, so both relationship-bypass
  geometries tried degraded admission from its 40/40 baseline: the `park.deep` field spike read
  0/40, all dead; the wall-stub one-neck alcove spike read 0/40 at neck A(1,2) (dead 20, sig
  20) and 20/40 at the documented fallback neck A(0,2) (dead 15, sig 5). Two spikes, both
  closed infeasible — the bottleneck is the heart BUDGET, not the bypass channel, so repair
  requires an economy redesign to >= 2 first, i.e. a rebuild rather than a mend.
- What is lost by dropping: the `statue` mechanic (gaze / shadow / summon) as a hub-seatable
  board — y29 carries `open: true` and seats normally — and one of the roster's 17 preview
  boards. Module-level y29 work merged to main is a separate artifact from this crossing slot;
  confirm that separation before any deletion.
- What still covers it: m1 GC by 11 SHIP slots, m1 GN by 7, m1 CN by 8 (x7, y3, y8, y16, y17,
  y20, y22, y26) — none of that coverage comes from y29.

### Drop 2 — y31 (relay, m1, preview) — **EXECUTED 2026-07-29, commit `8e14e62`**

> **EXECUTED.** Same commit, same shape. The `relay` ENGINE MODULE and its seven
> `Y31-RELAY-*` gates stay and still pass. Unlike statue it has no shipped consumer, so it is
> now DORMANT — the status y51's `escape` module has carried since 2026-07-28. Whether the
> roster wants two dormant modules is an open decision, not a blocker. `si` 29 is retired and
> recorded as never-reusable.


- Numbers here: complete 96/144, GC 1.00, GN 1.00, CN 0.67, misread 0, unfiltered 0 seeds.
- Same shape as Drop 1: GC/GN redundant in m1, the only addable cell is CN at 0.67 (0.13 short),
  pairing bar documented at 0/24 seeds with the same structurally-leaking mimic leg. Its
  separator is documented as the same terrain class as the slide demonstration, which is why
  the leak does not close under the geometry levers already measured.
- What is lost: the `relay` mechanic as a hub-seatable board (`open: true`).
- What still covers it: identical to Drop 1 — y31 is in no cover list.

### Condition on both drop proposals (do not skip this)

Both rest on a 0.00-is-not-structural style inference in reverse: a LOW-but-nonzero CN read at
cal skip 2. The skip-0 re-check in this document covers only the four slots that read exactly
0.00; y29 and y31 were never re-run at skip 0 IN THIS SWEEP. Their skip-0 check on record is
at the module grain, on 24 seeds, and concluded the CN failure is not a calibration artifact.
That is good evidence, not the same measurement. If a crossing-grain skip-0 re-run lifted
either CN to >= 0.80, both proposals evaporate — the same way xs's GN goes 0.00 -> 1.00
(§2, Mend 3). Recommendation: run that re-check before acting, and treat these two as
PROPOSED, not settled. A `SEPMAP_SKIP` override making that full-roster sweep possible is
committed (bb98eb8) and a 24-seed skip-0 sweep was underway when this section was written;
§1 must be re-read against its numbers when they land.

Counterweight the map does not measure: the cost of KEEPING a preview slot is small — hub tile
density (bounded) and sweep time. The cost of deleting one is a board that plays. The burden of
proof for deletion is correspondingly high, and this table does not carry it alone.

### §1b. NOT on the drop list, despite a blank row

y6 (duck), y18 (mine), y19 (tower), y21 (trolley), y50 (alley) — all m1 preview, all reading
0/0 runs, `-` on every pair, misread 0, unfiltered 24 of 24 seeds.

These are UNMEASURED, not failed. The triage forces cx.ship=true before a PLAY cell is
accepted, which is stricter than production ever applies; all five carry `open: true` and the
hub seats them normally. A blank row here says the harness never started a run — it makes no
claim whatsoever about the board. Putting any of them on a drop list would be reading a
measurement that was never taken.

If they should be judged, that is a request about the HARNESS, not a verdict on the boards:
measure them under the filter production actually uses (cx.ship || cx.open), or explain per
slot why the PLAY cell is rejected in all 24 seeds. Until then they are unclassifiable, and
this memo declines to classify them.

### §1c. Coverage-redundant — an inventory, NOT a deletion recommendation

Every pair these 10 slots reach at >= 0.80 is already held by a SHIP slot of the same kind, so
none of them changes a cell. Per §0b that is true of all previews and therefore proves nothing.
These 10 plus the 2 drop proposals in §1 are the 12 slots the literal criterion selects.
Listed so the redundancy is visible, ordered by how much a repair could still buy:

| id | kind | complete | GC | GN | CN | pairs >= 0.80 | note |
|----|------|----------|----|----|----|---------------|------|
| y54 | m3 | 101/144 | 0.72 | 0.97 | 1.00 | GN, CN | = Mend 1, the top mend candidate. The criterion would delete the slot most worth repairing. |
| y33 | m1 | 144/144 | 1.00 | 1.00 | 1.00 | GC, GN, CN | SHIPPABLE. The other reductio — a promotion question, not a drop question. |
| y25 | m1 | 48/144 | 1.00 | 0.83 | 0.33 | GC, GN | CN 0.33 is the open pair. |
| y12 | m1 | 0/144 | 1.00 | 1.00 | 0.00 | GC, GN | CN 0.00 at skip 2 AND skip 0 — structural. See Mend 4. |
| y14 | m1 | 0/144 | 1.00 | 1.00 | 0.00 | GC, GN | Same as y12. See Mend 4. |
| y24 | m1 | 30/144 | 0.89 | 0.60 | 0.43 | GC | Only preview besides y54 whose GC is under 1.00. |
| y32 | m1 | 12/144 | 1.00 | 0.58 | 0.42 | GC | Both care pairs open, neither near threshold. |
| y23 | m1 | 36/144 | 1.00 | 0.42 | 0.33 | GC | |
| y27 | m1 | 0/144 | 1.00 | 0.33 | 0.33 | GC | complete 0/144 with 0 incomplete — all 144 walks finished. |
| y10 | m1 | 36/144 | 1.00 | 0.25 | 0.33 | GC | Lowest NON-ZERO GN in the document — xp and xs both read GN 0.00 (§2, Mend 2 / Mend 3). |

For every row above the evidence is INSUFFICIENT for a drop verdict: none has a documented,
root-caused closure of its open pair the way y29/y31 do. The measurement that would settle
them is the same one §1 asks for — a crossing-grain skip-0 re-run of the whole roster, which
separates "the board cannot separate this pair" from "the calibration skip ate the evidence."

## §2. Mend candidates — 5

By the letter of the definition, a mend candidate repairs a slot that touches a coverage gap.
No populated kind has a gap (§3), so by the letter this list would be empty. That answer is
useless, so the list below uses the honest reading: repairs that buy the roster DEPTH where it
is thinnest (m3 has 4 slots, m4 has 1) or that close one of the two pairs measured at exactly
0.00. Each entry states what is weak, with the pair and the rate, and cross-references the
prescriptions already known to fail so none is proposed twice.

### Mend 1 — y54 (shifter, m3, preview) — the highest-value mend

- Weak pair: GC = 0.72 at 144 runs. It is the ONLY sub-0.80 pair anywhere in the m3 table.
  GN 0.97, CN 1.00, complete 101/144, misread 0 — the board is accurate, not confused.
- What repair buys: m3 currently has 3 SHIP slots and a single preview. Promoting y54 takes
  m3 GC coverage from 3 slots to 4 and gives the second-thinnest kind its only available
  reinforcement — there is no other m3 preview to work with.
- Prescriptions ALREADY MEASURED AND FAILED — do not re-propose (from the y54 open diagnosis):
  (a) widening care's ANSWER (stay + non-biting steps) — module 61/144 -> 19/144, admission
  4/40 -> 3/40; (b) narrowing the escort trigger — admission 2/40 -> 0/40; (c) widening care's
  APPROACH from strict decrease — runs cap out, measurement stops terminating; (d) three
  doorways per row — crossing pairing unchanged at 3/12 and worse on seeds 1..8; (e) letting
  care speak at the doorway — pairing 11/24 -> 7/24 AND mimic leak 0 -> 3.
  (f) The calibration hypothesis is REJECTED for y54: failing seeds re-run at skip 0 all read
  `none`. So y54's GC 0.72 is not skip-suppressed, unlike xs's GN.
- Axes that DID move it: narrowing care's AWAKENING RANGE (not its answer) — pairing 0/24
  -> 6/24 with leak 0; and making the two rows slide in OPPOSITE directions — 6/24 -> 11/24.
- Root cause on record: the yard has no deep field, so the shipped care attitude has nothing
  to say; the module's C facet is care's only voice and it speaks only on the wall row. G-C is
  therefore structurally quiet. This explains all five failures at once — make care speak more
  often and it becomes mimickable (e), make it speak differently and it is indistinguishable
  from the hurried mind (a).
- The remaining fork is a DESIGN decision for the human, not an engineering one: give y54 a
  second care surface (a deep field or a priced verge) and the shipped attitude speaks again,
  at the cost of the heart-channel singularity all three cells of this board have preserved.
- Grain warning: the diagnosis figures above are module/crossing pairing counts on their own
  seed sets. They point at the same pair as this map's GC 0.72; they are not the same number
  and must not be quoted as one.

### Mend 2 — xp (push, m1, SHIP)

- Weak pairs: GN = 0.00 AND CN = 0.00, at cal skip 2 and again at skip 0 (complete@skip0
  0/144). This is the roster's only skip-independent double zero — the strongest structural
  signal in the document.
- Read it correctly: complete 0/144 with incomplete.total = 0 means all 144 walks FINISHED.
  Nothing about xp fails to complete; the blind readout simply never matched the persona.
- What is weak, precisely: xp never breaks a tie on any pair involving care. It is a SHIP slot
  that separates exactly one pair (GC 1.00).
- What repair buys: m1 depth only — GN 7 -> 8 slots, CN 8 -> 9. No new cell.
- Prescription ruled out already: calibration-skip tuning. The skip-0 row settles it.

### Mend 3 — xs (slide, m1, SHIP) — mend the MEASUREMENT, not the board

- GN = 0.00 at cal skip 2 but 1.00 at skip 0, on the same 144-run denominator. The board
  separates goal-care perfectly and the default calibration skip destroys the evidence.
- CN stays 0.00 at both skips — that half is structural and shares Mend 2's diagnosis.
- Consequence for THIS document, which matters beyond xs: every number above is a skip-2
  number. If coverage were computed at skip 0, m1's GN cover would read 8 slots and not 7.
  Any decision driven by the coverage lists must carry the skip label with it.
- The mend is on the harness side (what the calibration skip discards, or recording both
  skips), not on the slide board.

### Mend 4 — y12 (stones) and y14 (toll), both m1 preview

- Weak pair: CN = 0.00 at skip 2 and 0.00 at skip 0 (complete@skip0 0/144 for both).
  Skip-independent, so structural. GC and GN both read 1.00.
- Both read complete 0/144 with incomplete.total = 0: all 288 walks across the two slots
  finished. Neither board is unfinishable.
- CN is demonstrably reachable in m1 — y8 and y33 both read CN 1.00 — so this is a board
  design question, not a kind-level impossibility.
- What repair buys: m1 CN depth (8 -> 9 or 10). No new cell. Low priority against Mend 1.

### Mend 5 — m4 has no mend target, and that is the finding

m4 contains exactly one slot in the entire roster: x5 (SHIP, double), GC 1.00, GN 1.00,
CN 0.85, complete 122/144. All three m4 cells therefore rest on a single board, and its CN sits
0.05 above threshold — the smallest margin of any covered cell in the document. There is no m4
preview to repair. The only available action is to ADD an m4 board, which belongs to the roster
plan rather than to a repair plan. Named here so it is not lost between the two.

## §3. Coverage gaps — per (kind x pair)

A cell is COVERED when at least one SHIP slot of that kind reads >= 0.80 on that pair
(rounded 2dp, as §Roster coverage specifies). Depth = how many SHIP slots clear it. Seeds
1..24, cal skip 2, 144 runs per slot.

| kind | SHIP slots | GC | GN | CN |
|------|-----------|----|----|----|
| m1 | 11 | depth 11 | depth 7 | depth 8 |
| m2 | 0 | **GAP** | **GAP** | **GAP** |
| m3 | 3 | depth 3 | depth 3 | depth 3 (thinnest member y53 at 0.99) |
| m4 | 1 | depth 1 | depth 1 | depth 1 (x5 at 0.85) |

- m1 GN depth 7: y3, y8, y16, y17, y20, y22, y26. m1 CN depth 8: those seven plus x7 (0.80
  exactly — it clears on the rounded rate, as the threshold note above specifies). m1 GC
  depth 11: all m1 SHIP slots.
- m3, all three pairs: y46, y53, y52.
- m4, all three pairs: x5 alone.

**Gap cells: 3 — m2 x GC, m2 x GN, m2 x CN.**

This is a real hole, not a rendering artifact. m2 is a declared park transfer kind
(`PARK_TRANSFER_KINDS = ['m1','m2','m3','m4']`, campaign.js:2231) and the classic layer carries
m2 tuples, but PARK_CROSSINGS contains no m2 slot at all — SHIP or preview. No repair can close
these three cells, because there is nothing to repair; only a new m2 board can. This is the
single hardest requirement the follow-up "coverage-guaranteed draw" plan inherits: a draw
cannot guarantee coverage of a kind the roster does not contain.

**Single points of failure: 3 — m4 x GC, m4 x GN, m4 x CN**, all held by x5 alone. Formally
covered, so not gaps; practically one slot away from being three more. If x5 ever regresses or
is retired, m4 joins m2. Worth a standing guard.

**Near-threshold cells worth watching:** m4 x CN at 0.85 (margin 0.05) and m3 x CN, whose
thinnest member y53 reads 0.99 — the latter is comfortable only because two other m3 slots read
1.00.

**What this table is NOT.** Coverage here is a decided-rate view. Anti-mimic leakage
(`_parkY*MimicLeaks`) and the ship-gate pairing bar (`_parkYBatchRecovers` /
`_parkYNNRecovers`) are separate and stricter, and every pairing bar carries a mimic-zero leg.
Coverage computed at PROMOTION grade would be a different and almost certainly thinner picture,
and this document cannot compute it. The follow-up roster plan must choose which notion of
coverage it draws against and label it, or it will silently inherit the looser one.

## §4. What this document cannot settle, and what would settle it

1. **A crossing-grain skip-0 re-run of all 32 slots.** The skip-0 table here covers only the
   four slots reading exactly 0.00. xs proves a skip can turn 0.00 into 1.00; nothing rules out
   the same effect on y29's CN 0.56, y31's CN 0.67, or the 0.25-0.60 band in §1c. This single
   measurement gates the entire drop list and would re-rank the mend list. Run it first — the
   `SEPMAP_SKIP` override that makes it possible is committed (bb98eb8) and a 24-seed skip-0
   sweep was underway when this section was written.
2. **The five blank slots under a production-shaped filter** (cx.ship || cx.open). Until then
   y6, y18, y19, y21, y50 are unclassifiable and this memo classifies none of them.
3. **Pairing-bar and mimic-leak figures alongside every row**, so a coverage cell can be read
   at promotion grade rather than decided-rate grade. Without them, no row here justifies a
   promotion — including y33's perfect 144/144, which this map can only pose as a question.
4. **A decision on y54's heart-channel singularity** (Mend 1). That is a design ruling, not a
   measurement; no further sweep will produce it.
