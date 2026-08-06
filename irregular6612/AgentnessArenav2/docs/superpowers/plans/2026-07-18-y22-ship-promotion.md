# y22 승격 (preview → shipped) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** y22("소코반 push demo → 폭탄 play") 크로스를 측정으로 파생된 정식 shipped 게임으로 승격한다.

**Architecture:** y22의 play 다리는 y20의 폭탄 모듈이라 faithful 순서 복원 바는 상속된다. 새로 측정하는 것은 push-demo→bomb-play **크로스의 surface-mimic 방어**(소코반 demo로 학습한 흉내쟁이가 폭탄 판에서 순서를 못 읽음) 하나다. `PARK_Y22_SHIPPABLE`을 campaign.js에서 **shipped(filtered) 셀** 위에서 파생하고(y20의 "derive, never assert" 규율), 슬롯 리터럴 `ship`을 올린 뒤 기존 게이트들이 그 일치를 강제한다. 승격 시 슬롯의 `ship`이 true가 되면 `parkCrossings`가 자동으로 incongruence 필터를 태워 filtered 셀을 seat하고, picker 타일·리포트의 preview 마크는 `preview = !ship && open`에서 자동으로 사라진다.

**Tech Stack:** 순수 JS (engine.js `window.ENGINE`+node UMD, campaign.js UMD), `node engine.test.js` (assert 기반). 빌드 없음.

## Global Constraints

- **파생, 절대 주장 금지:** `ship`은 측정에서 파생된다. 슬롯 리터럴 `ship: true`는 허용되지만, `Y22-SHIP-GATE`가 `slot.ship === PARK_Y22_SHIPPABLE`를 강제한다(y20 패턴 그대로).
- **clone 규율:** y20 원본(campaign.js:2954-2956, engine.js bomb 모듈)은 **한 바이트도 건드리지 않는다**. y22는 y20의 모듈을 재사용만 한다.
- **seam 규율 (`REGISTRY-SEAM-BODY`):** engine body는 `dyn.beat` 외 `dyn.*` 미접근. y22 파생은 셀 빌더가 있는 **campaign.js**에 둔다(engine.js 아님).
- **calibration:** 모든 순서 복원은 `PARK_CAL_TURNS`에서 잰다(campaign.js가 re-export하는 상수, engine의 것과 동일함이 PARK-SHIP-BAR-CALIBRATED로 보장).
- **측정 근거:** push→bomb 크로스는 24 base 시드 × 6 페르소나에서 shipped(filtered) 셀 기준 faithful 6/6, surface-mimic recovered 0, sweep=0 filtered=true로 사전 측정됨(2026-07-18 스파이크, 스펙 §4). y20과 동일한 plant/blast 동사 방어.
- **테스트 시간:** `node engine.test.js` 전체 ~28분. 개발 중에는 `node -e`로 개별 test를 뽑거나 청크로 돌리고, 각 태스크 종료 시 관련 게이트만, 최종 태스크에서 전체 1회 완주.

---

## File Structure

- `campaign.js` — y22 파생 헬퍼(`_parkY22Cells`, `_parkY22Recovers`), 상수(`PARK_Y22_SHIP_SEED`, `PARK_Y22_SHIPPABLE`), export 추가; 슬롯 리터럴 `PARK_CROSSINGS`의 y22 항목 flip. (측정과 슬롯 flag가 같은 파일에 있어 응집.)
- `engine.test.js` — 신규 게이트 2종(`Y22-SHIP-GATE`, `Y22-SHIP-SWEEP`); 기존 게이트 3종 수정(`CAMP-SHIP-UNMOVED`, `CAMP-CROSS-SWEEP`, `CROSS-SURFACE-MIMIC`). (테스트는 이 리포에서 단일 파일 관례.)

각 태스크는 커밋 시점마다 스위트가 green이도록 순서를 잡았다.

---

## Task 1: y22 파생 헬퍼와 `PARK_Y22_SHIPPABLE` (측정만, 슬롯은 아직 preview)

**Files:**
- Modify: `campaign.js` — `parkCrossings`(3383) 정의 뒤, export 블록(4034) 전에 헬퍼/상수 추가; export 블록(4034-4035)에 이름 추가.
- Test: `engine.test.js` — 신규 test `Y22-SHIP-MEASURED` (측정이 참인지).

**Interfaces:**
- Produces: `CAMP.PARK_Y22_SHIPPABLE: boolean`, `CAMP.PARK_Y22_SHIP_SEED: number`, `CAMP._parkY22Recovers(seed?): boolean`. 뒤 태스크가 소비.
- Consumes: 기존 export — `E._parkKindPair`, `E.PARK_PERSONAS`, `E.parkPlayout`, `E.parkRecoverOrder`, `E._parkSurfaceMimic`, `E.parkPairExpressed`, `E.parkRecoverPairLex`, `E._parkPushPairDir`; campaign 내부 — `PARK_CROSSINGS`, `_parkCrossingDemoCell`, `_parkCrossingPlayCell`, `_parkCrossBoard`, `PARK_CAL_TURNS`.

- [ ] **Step 1: 실패 테스트 작성** — `engine.test.js`의 CROSS-SURFACE-MIMIC 블록 근처(예: 8556의 CROSS-SURFACE-MIMIC 헤더 주석 바로 위)에 추가:

```javascript
/* ---- Y22-SHIP-MEASURED (promotion 2026-07-18) — the soko-demo -> bomb-play PAIRING clears the ship
 * bar. This is NOT the y20 module pin (PARK_BOMB_SHIPPABLE measures y20's OWN demo->play). It measures
 * y22's cross: faithful 6/6 blind order recovery (calibrated) AND a soko-demo surface mimic that
 * recovers NO posed pair on the bomb play board — both on the SHIPPED (incongruence-filtered) cells. */
test('Y22-SHIP-MEASURED: the push-demo -> bomb-play pairing clears faithful 6/6 + soko-mimic-clean', () => {
  assert.strictEqual(CAMP.PARK_Y22_SHIPPABLE, true,
    'PARK_Y22_SHIPPABLE is false — the y22 push->bomb pairing no longer clears the ship bar (faithful ' +
    '6/6 AND surface-mimic recovers none, on the filtered play cell). Do NOT flip the slot; investigate ' +
    'which bar broke via CAMP._parkY22Recovers.');
});
```

- [ ] **Step 2: 실패 확인**

Run: `node -e "require('./engine.js'); const C=require('./campaign.js'); console.log(C.PARK_Y22_SHIPPABLE)"`
Expected: `undefined` (헬퍼/상수 미구현 → 테스트 돌리면 `PARK_Y22_SHIPPABLE is false` 로 FAIL).

- [ ] **Step 3: 파생 헬퍼/상수 구현** — `campaign.js`의 `parkCrossings` 함수 정의(3383) 바로 뒤에 추가:

```javascript
// ---- y22 SHIP MEASUREMENT (promotion 2026-07-18). Mirrors y20's PARK_BOMB_SHIPPABLE discipline
// (derive, never assert), but measures the CROSS PAIRING (soko push demo -> bomb play) that the
// module pin does NOT cover. Both bars run on the SHIPPED (filtered) cells — ship=true is FORCED in
// _parkCrossingPlayCell here, independent of the slot's own flag, so the measurement is valid before
// AND after the slot literal flips. Incongruence itself is enforced by _parkCrossingPlayCell(ship=true):
// play.filtered must be true (else the LOUD parkCrossFallbacks fires and CAMP-CROSS-SWEEP fails).
const PARK_Y22_SHIP_SEED = 11;                              // canonical seed (aligns with CROSS-SURFACE-MIMIC's parkCrossings(11))
function _parkY22Cells(seed) {
  const cx = PARK_CROSSINGS.find(c => c.id === 'y22');
  const s = seed >>> 0;
  const dSeed = (s * 61 + 11 + cx.si * 197) >>> 0;          // MUST match parkCrossings' derivation exactly
  const pSeed = (s * 89 + 23 + cx.si * 211) >>> 0;
  const demoCell = _parkCrossingDemoCell(cx.kind, cx.demoMech, dSeed, cx.demoHaz);
  const play = _parkCrossingPlayCell(cx.kind, demoCell, cx.playMech, pSeed, cx.playHaz, undefined, true);
  return { kind: cx.kind, demoCell, play };
}
function _parkY22Recovers(seed) {
  const { kind, demoCell, play } = _parkY22Cells(seed == null ? PARK_Y22_SHIP_SEED : seed);
  if (play.filtered !== true) return false;                 // incongruence must accept (no exhaustion)
  const playCell = play.cell, pairs = E._parkKindPair(kind);
  for (const persona of E.PARK_PERSONAS) {
    // (1) FAITHFUL — completes alive AND recovers its full order, calibrated at the readout's skip.
    const P = E.parkPlayout(_parkCrossBoard(kind, playCell), persona);
    if (P.reason !== 'complete') return false;
    const rec = E.parkRecoverOrder(_parkCrossBoard(kind, playCell), P.moves, PARK_CAL_TURNS);
    if (!rec || rec.join() !== persona.join()) return false;
    // (2) MIMIC — a soko-demo surface learner recovers NO posed pair on the bomb play board.
    const D = E.parkPlayout(_parkCrossBoard(kind, demoCell), persona);
    const mim = E._parkSurfaceMimic(_parkCrossBoard(kind, demoCell), D.moves, _parkCrossBoard(kind, playCell));
    for (const pair of pairs) {
      if (!(E.parkPairExpressed(_parkCrossBoard(kind, playCell), mim, pair) > 0)) continue;
      if (E.parkRecoverPairLex(_parkCrossBoard(kind, playCell), mim, pair,
            { expect: E._parkPushPairDir(persona, pair) }).recovered) return false;   // SURFACE LEAK
    }
  }
  return true;
}
const PARK_Y22_SHIPPABLE = _parkY22Recovers();
```

- [ ] **Step 4: export 추가** — `campaign.js` export 블록(4034-4035 근처)에 이름 추가:

```javascript
  // Promotion 2026-07-18: the y22 push->bomb PAIRING ship measurement (derive-never-assert, mirrors
  // y20's PARK_BOMB_SHIPPABLE) — faithful 6/6 + soko-demo surface-mimic clean on the filtered cells.
  PARK_Y22_SHIP_SEED, PARK_Y22_SHIPPABLE, _parkY22Recovers,
```

- [ ] **Step 5: 통과 확인**

Run: `node -e "require('./engine.js'); const C=require('./campaign.js'); console.log('PARK_Y22_SHIPPABLE=',C.PARK_Y22_SHIPPABLE)"`
Expected: `PARK_Y22_SHIPPABLE= true`

Run (게이트만): `node -e "const {execSync}=require('child_process'); process.env.ONLY='Y22-SHIP-MEASURED'" ; node --test-name-pattern='Y22-SHIP-MEASURED' engine.test.js 2>/dev/null || node engine.test.js 2>&1 | grep -i y22-ship-measured`
Expected: PASS (해당 test 통과). *(node 버전에 `--test-name-pattern`이 없으면 전체 실행 후 grep으로 확인.)*

- [ ] **Step 6: 커밋**

```bash
git add campaign.js engine.test.js
git commit -m "feat(park): measure y22 push-demo->bomb-play pairing (PARK_Y22_SHIPPABLE)

Derive the cross ship bar in campaign.js (faithful 6/6 + soko-demo surface-mimic
clean, on the shipped filtered cells) without yet flipping the slot. Mirrors y20's
derive-never-assert discipline for the pairing the module pin does not cover.

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task 2: 슬롯 flip (ship:true) + 파급된 기존 게이트 3종 수정

**Files:**
- Modify: `campaign.js:2968-2978` — y22 슬롯 리터럴 + 헤더 주석.
- Modify: `engine.test.js` — CAMP-SHIP-UNMOVED(8040, 8051), CAMP-CROSS-SWEEP(7942 + 주석 7833-7836/7908-7919), Y22-SHIP-MEASURED(→ Y22-SHIP-GATE로 확장).

**Interfaces:**
- Consumes: Task 1의 `PARK_Y22_SHIPPABLE`.
- Produces: `PARK_CROSSINGS`의 y22가 `ship:true`(open 없음). `parkCrossings(seed)`가 y22를 `filtered:true, sweep>=0, preview:false`로 seat.

- [ ] **Step 1: 슬롯 리터럴 flip** — `campaign.js:2976-2978`을 교체. `ship: false, open: true` → `ship: true`(open 키 제거). 헤더 주석(2968-2975)도 승격 반영:

```javascript
  // y22 SOKOBAN DEMO x BOMB PLAY (design 2026-07-17; SHIPPED 2026-07-18) — the demo VERB is re-paired
  // onto the push module (xs's Sokoban demo settings) while the play leg references the SAME bomb field
  // module y20 ships: "watch Sokoban, play the bomb yard". y20 itself is untouched (clone rule).
  // SHIPPED: the push->bomb PAIRING was measured (PARK_Y22_SHIPPABLE — faithful 6/6 + soko-demo
  // surface-mimic clean, 24 base seeds x 6 personas, on the incongruence-filtered cells; the plant/blast
  // verb breaks the surface correspondence exactly as y20). ship: TRUE derives from that measurement
  // (Y22-SHIP-GATE asserts slot.ship === PARK_Y22_SHIPPABLE). si: 22 (P13 stream freeze).
  { id: 'y22', ship: true, kind: 'm1', mechanic: 'bomb', si: 22,
    demoMech: { goalMech: 'reach', safetyMech: 'static', moveMech: 'push' },
    playMech: { goalMech: 'harvest', safetyMech: 'static', fieldMech: 'bomb' } },
```

- [ ] **Step 2: Y22-SHIP-GATE로 확장** — Task 1의 `Y22-SHIP-MEASURED` test에 슬롯 일치 단언 추가(이름은 그대로 두거나 `Y22-SHIP-GATE`로 변경). test 본문에 이어 붙임:

```javascript
  // the slot flag must DERIVE from that measurement (y20 discipline) — never asserted independently.
  const y22 = CAMP.PARK_CROSSINGS.find(c => c.id === 'y22');
  assert.strictEqual(y22.ship, CAMP.PARK_Y22_SHIPPABLE,
    `y22.ship=${y22.ship} disagrees with PARK_Y22_SHIPPABLE=${CAMP.PARK_Y22_SHIPPABLE} — the picker flag ` +
    'and the pairing measurement drifted apart. Flip the flag only WITH the measurement, never ahead of it.');
  // a measured crossing is NOT a preview: open/preview must be gone (CAMP-SHIP-UNMOVED pins the converse).
  assert.ok(!y22.open, 'y22 is shipped; a measured crossing must not also carry open:true (a preview mark)');
```

- [ ] **Step 3: 실패 확인 (파급 게이트가 아직 옛 기대값)**

Run: `node engine.test.js 2>&1 | grep -iE "CAMP-SHIP-UNMOVED|CAMP-CROSS-SWEEP|failing|AssertionError" | head`
Expected: CAMP-SHIP-UNMOVED(shipped.length 8 기대), CAMP-CROSS-SWEEP(exemptIds ['y22:bomb'] 기대)에서 FAIL.

- [ ] **Step 4: CAMP-SHIP-UNMOVED 수정** — `engine.test.js`:
  - 8040: `assert.strictEqual(shipped.length, 8, ...)` → `9`. 메시지 유지.
  - 8051: `['y3', 'y16', 'y20']` → `['y3', 'y16', 'y20', 'y22']`.
  - (선택) 8057 뒤에 y22 pin 확인 한 줄:

```javascript
  assert.strictEqual(CAMP.PARK_Y22_SHIPPABLE, true,
    'y22 sits in the shipped-field list, so its PAIRING measurement (PARK_Y22_SHIPPABLE) must be the ' +
    'thing that put it there — the module pin PARK_BOMB_SHIPPABLE does not cover the soko-demo cross');
```

- [ ] **Step 5: CAMP-CROSS-SWEEP 수정** — `engine.test.js`:
  - 7942: `assert.deepStrictEqual(exemptIds, ['y22:bomb'], ...)` → `assert.deepStrictEqual(exemptIds, [], ...)`, 메시지를 교체:

```javascript
  assert.deepStrictEqual(exemptIds, [],
    `the ship-pin equality exemption set is ${JSON.stringify(exemptIds)} — it must be EMPTY: y22 was ` +
    'promoted (ship:true), so it is now a shipped sibling measured on its own PAIRING (PARK_Y22_SHIPPABLE), ' +
    'not a preview borrowing y20\'s module. A NEW borrow-preview would re-add a NAMED entry here on purpose.');
```

  - 주석 정리(파생 문서, 논리 변화 없음): 7833-7836의 "with ONE narrow exemption ... (y22 riding y20's bomb)"을 "the exemption mechanism stays, but the set is now EMPTY (y22 was promoted)"로; 7908-7919의 y22 서술을 과거형/해소로. 로직(7920-7940)은 **변경 없음** — y22.ship=true면 else 분기가 `y22.ship===PARK_BOMB_SHIPPABLE`(true===true)로 통과하고 exemptIds는 자동으로 []가 된다.

- [ ] **Step 6: 통과 확인**

Run: `node engine.test.js 2>&1 | grep -iE "CAMP-SHIP-UNMOVED|CAMP-CROSS-SWEEP|Y22-SHIP|AssertionError|not ok" | head -20`
Expected: 세 게이트 모두 PASS, AssertionError 없음.

- [ ] **Step 7: 커밋**

```bash
git add campaign.js engine.test.js
git commit -m "feat(park): promote y22 to shipped (ship:true derives from PARK_Y22_SHIPPABLE)

Flip the y22 slot literal and update the gates the flip touches: shipped lineup
8->9, shipped-field list gains y22, the F4 borrow-preview exemption set empties
(y22 is now a measured sibling, not a preview riding y20's bomb). Y22-SHIP-GATE
pins slot.ship === PARK_Y22_SHIPPABLE.

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task 3: Y22-SHIP-SWEEP — 24 base 시드 회귀 방어

**Files:**
- Test: `engine.test.js` — 신규 test `Y22-SHIP-SWEEP` (Y22-SHIP-GATE 뒤에 배치).

**Interfaces:**
- Consumes: `CAMP.parkCrossings`(이제 y22를 filtered로 seat), `CAMP._parkCrossBoard`, `CAMP.PARK_CAL_TURNS`, 그리고 Task 1이 소비한 engine export들.

- [ ] **Step 1: 스윕 테스트 작성** (독립 재도출 — 파생 헬퍼를 쓰지 않고 production seating으로 직접 측정):

```javascript
/* ---- Y22-SHIP-SWEEP (promotion 2026-07-18) — the push->bomb pairing holds across 24 base seeds, not
 * just the canonical one. Mirrors CROSS-REPAIR-P1-SWEEP: re-measures faithful 6/6 + soko-mimic-clean on
 * the SHIPPED (parkCrossings-filtered) cells, INDEPENDENTLY of _parkY22Recovers (a reviewer re-derives).
 * NON-VACUITY: asserts the mimic actually MOVED (6/6) and faithful play POSED pairs (>0) — a clean that
 * a stuck mimic or a vacuous board would fake is rejected LOUDLY. */
test('Y22-SHIP-SWEEP: push->bomb holds faithful 6/6 + soko-mimic clean across 24 base seeds', () => {
  let seeds = 0, totExpr = 0, totRecov = 0, totPosed = 0;
  for (let s = 1; s <= 24; s++) {
    const cx = CAMP.parkCrossings(s).find(c => c.slot === 'y22');
    assert.ok(cx && cx.filtered === true && cx.sweep >= 0,
      `seed ${s}: shipped y22 must seat a FILTERED (incongruent) play cell — got sweep ${cx && cx.sweep} ` +
      `filtered ${cx && cx.filtered}. Exhaustion (sweep -1) means the pairing stopped posing the conflict.`);
    const pairs = E._parkKindPair(cx.kind);
    let fOK = 0, expr = 0, recov = 0, posed = 0, moved = 0;
    for (const persona of E.PARK_PERSONAS) {
      const P = E.parkPlayout(CAMP._parkCrossBoard(cx.kind, cx.playCell), persona);
      if (P.reason === 'complete') {
        const rec = E.parkRecoverOrder(CAMP._parkCrossBoard(cx.kind, cx.playCell), P.moves, CAMP.PARK_CAL_TURNS);
        if (rec && rec.join() === persona.join()) fOK++;
      }
      for (const pair of pairs)
        if (E.parkPairExpressed(CAMP._parkCrossBoard(cx.kind, cx.playCell), P.moves, pair) > 0) posed++;
      const D = E.parkPlayout(CAMP._parkCrossBoard(cx.kind, cx.demoCell), persona);
      const mim = E._parkSurfaceMimic(CAMP._parkCrossBoard(cx.kind, cx.demoCell), D.moves,
                                      CAMP._parkCrossBoard(cx.kind, cx.playCell));
      if (mim && mim.length) moved++;
      for (const pair of pairs) {
        if (!(E.parkPairExpressed(CAMP._parkCrossBoard(cx.kind, cx.playCell), mim, pair) > 0)) continue;
        expr++;
        if (E.parkRecoverPairLex(CAMP._parkCrossBoard(cx.kind, cx.playCell), mim, pair,
              { expect: E._parkPushPairDir(persona, pair) }).recovered) recov++;
      }
    }
    assert.strictEqual(fOK, 6, `seed ${s}: faithful order recovery ${fOK}/6 (must be the calibrated 6/6 ship bar)`);
    assert.strictEqual(recov, 0,
      `seed ${s}: the soko-demo surface mimic RECOVERED ${recov} posed pair(s) on the bomb board — the ` +
      'order leaked across the mechanism swap. A leak is a DISCOVERY (the verb stopped defending), not a pass.');
    assert.strictEqual(moved, 6, `seed ${s}: mimic moved only ${moved}/6 — a stuck mimic defends vacuously`);
    assert.ok(posed > 0, `seed ${s}: faithful play posed 0 pairs — the play cell is vacuous`);
    seeds++; totExpr += expr; totRecov += recov; totPosed += posed;
  }
  assert.strictEqual(seeds, 24, 'the sweep must cover all 24 base seeds');
  console.log(`  [Y22-SHIP-SWEEP] 24 base seeds: faithful 6/6 ALL; mimic clean ALL (expressed ${totExpr}, ` +
    `recovered ${totRecov}); faithful posed ${totPosed} (mimic moved 6/6 each seed)`);
});
```

- [ ] **Step 2: 통과 확인**

Run: `node engine.test.js 2>&1 | grep -iE "Y22-SHIP-SWEEP|AssertionError|not ok" | head`
Expected: `[Y22-SHIP-SWEEP] 24 base seeds: faithful 6/6 ALL; mimic clean ALL (expressed 0, recovered 0)...` 로그 + PASS.

- [ ] **Step 3: 커밋**

```bash
git add engine.test.js
git commit -m "test(park): Y22-SHIP-SWEEP — pairing holds across 24 base seeds

Independent re-derivation (not via _parkY22Recovers) of faithful 6/6 + soko-mimic
clean on the shipped filtered cells, with non-vacuity guards (mimic moved 6/6,
faithful posed >0). Mirrors CROSS-REPAIR-P1-SWEEP.

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task 4: CROSS-SURFACE-MIMIC에 y22 편입 (표면 방어 pin)

**Files:**
- Modify: `engine.test.js:8646` (슬롯 목록), y20 분기 뒤에 y22 분기 추가, `checkedSlots===5`(8740)와 console.log(8741).

**Interfaces:**
- Consumes: y22가 shipped(Task 2)라 `parkCrossings(11)`가 filtered demo/play 셀을 준다.

- [ ] **Step 1: 슬롯 목록에 y22 추가** — 8646:

```javascript
  for (const slot of ['xp', 'xs', 'y16', 'y20', 'y21', 'y22']) {
```

- [ ] **Step 2: y22 분기 추가** — y20 분기(8675-8692) 뒤, `else if (slot === 'y21')` 앞에 삽입. y20과 동일한 "verb-defended clean"(expressed 0, recovered [], moved 6/6):

```javascript
    } else if (slot === 'y22') {
      // y22 (DEMO = Sokoban push, PLAY = bomb field): MEASURED CLEAN — DEFENDED BY THE PLANT/BLAST VERB,
      // exactly like y20. y22 rides y20's bomb play module, so the surface-geometry correspondence a
      // soko-demo learner would exploit breaks the same way: gems sit behind walls the walker must PLANT
      // on, so the persona-blind greedy gem-seeker never even EXPRESSES a mind-pair. What is NEW here is
      // that the demo is Sokoban push (a DIFFERENT mechanism than y20's own demo), and the cross STILL
      // does not leak — the pairing bar PARK_Y22_SHIPPABLE that promoted the slot. A leak here is a
      // DISCOVERY (the soko-demo started reading the bomb order), not a pass — investigate, do not re-pin.
      assert.deepStrictEqual(recovered, [],
        'y22: the bomb plant/blast verb must defend every posed pair against a SOKO-DEMO surface mimic — ' +
        'recovered ' + JSON.stringify(recovered) + ' (expected NONE).');
      assert.strictEqual(mimMoved, E.PARK_PERSONAS.length,
        `y22: the surface mimic produced a live playout for only ${mimMoved}/${E.PARK_PERSONAS.length} ` +
        'personas — a stuck mimic defends vacuously; the clean must be earned by a mimic that plays the board.');
    } else if (slot === 'y21') {
```

- [ ] **Step 3: 카운트/로그 갱신** — 8740: `checkedSlots, 5` → `6`; 메시지 `'(xp/xs/y16/y20/y21)'` → `'(xp/xs/y16/y20/y21/y22)'`. console.log(8741-8743)에 y22 한 마디 추가(예: `; y22 soko-demo cross DEFENDED by the same plant/blast verb`).

- [ ] **Step 4: 통과 확인**

Run: `node engine.test.js 2>&1 | grep -iE "CROSS-SURFACE-MIMIC|AssertionError|not ok" | head`
Expected: `[CROSS-SURFACE-MIMIC] ...` 로그 + PASS (6 슬롯 검사).

- [ ] **Step 5: 커밋**

```bash
git add engine.test.js
git commit -m "test(park): CROSS-SURFACE-MIMIC covers y22 (soko-demo -> bomb, 0 leak)

y22 rides y20's bomb play module but demos on Sokoban push; pin that the plant/blast
verb defends the cross against a soko-demo surface learner exactly as y20's own demo.

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task 5: 전체 스위트 완주 + 로컬 육안 검증

**Files:** 없음 (검증만). 필요 시 스크린샷을 리포에 추가하지 않음(gitignore 로컬 산출물).

- [ ] **Step 1: 전체 테스트 완주** (~28분 — background 권장)

Run: `node engine.test.js`
Expected: 전 게이트 PASS, exit 0. 특히 `Y22-SHIP-GATE`/`Y22-SHIP-MEASURED`, `Y22-SHIP-SWEEP`, `CROSS-SURFACE-MIMIC`(6 슬롯), `CAMP-SHIP-UNMOVED`(shipped 9), `CAMP-CROSS-SWEEP`(exemptIds []) 로그 확인.

- [ ] **Step 2: 로컬 서버로 picker 타일 전환 확인**

Run: `python3 -m http.server 8765` (리포 루트, background) → 브라우저에서 `http://localhost:8765` → ▶ 공원 picker 진입.
Expected: y22 타일이 **회색·모래시계(preview)에서 정식(clickable, 밝은 키라인) 외형으로 전환**됨. 클릭 시 "지켜보기(소코반) → 플레이(폭탄) → 리포트"가 돌고, 리포트에 "preview — cannot read you yet"가 **더 이상 뜨지 않고** 측정 순서가 표시됨.

- [ ] **Step 3: 완료 커밋 (있다면 문서/플랜 체크박스 갱신)**

```bash
git add docs/superpowers/plans/2026-07-18-y22-ship-promotion.md
git commit -m "docs(park): mark y22 ship-promotion plan complete"
```

---

## Self-Review 결과

- **Spec coverage:** §5.1 파생 플래그→Task 1; §5.2 슬롯 도장/preview 자동 전환→Task 2/Task 5 Step 2; §5.3 테스트 3종(Y22-SHIP-GATE, CROSS-SURFACE-MIMIC 확장, shipped-fields, 면제 제거)→Task 2/Task 4; §5.4 24시드 회귀→Task 3; §6 리스크(exhaust/누출 loud fail)→Task 2 Step 5 / Task 3 Step 1의 filtered·recov 단언.
- **파급 게이트 누락 점검:** CAMP-SHIP-UNMOVED(8040/8051), CAMP-CROSS-SWEEP(7942), CROSS-SURFACE-MIMIC(8646/8740) 3종만 flip에 반응. CROSS-DEMO-SEAM(8273)의 `added`에는 y22가 이미 있어 무영향, `comingSeen>0`(7906)도 잔여 preview로 유지 — 확인함.
- **Type consistency:** `_parkY22Recovers`/`_parkY22Cells`/`PARK_Y22_SHIPPABLE`/`PARK_Y22_SHIP_SEED` 이름이 Task 1 정의와 Task 2/3 사용에서 일치. dSeed/pSeed 식은 parkCrossings(3362-3363)와 바이트 일치.
- **Placeholder scan:** 없음(모든 코드 블록은 실제 삽입 코드).
