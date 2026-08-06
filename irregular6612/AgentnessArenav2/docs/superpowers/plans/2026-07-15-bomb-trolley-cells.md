# y20 폭탄 마당 · y21 트롤리 마당 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 산책(m1 harvest+static 걷기)을 시연으로 공유하고, 플레이가 장르 밖(크레이지 아케이드식 폭탄 마당 / 트롤리 딜레마 마당)인 크로싱 셀 2개를 si 20·21로 append한다.

**Architecture:** 두 셀 모두 `PARK_FIELD_MECHS` 레지스트리 FIELD 모듈 — 엔진 본문 무변경, campaign.js에는 슬롯 1줄씩. y20은 y16 carry의 "줍기→사용처" 2단 오라클 조향을 확장(폭탄 2개·벽 3개 = 완전한 순서 자백), y21은 y8 log의 tick 시계를 확장(시간차 수레 3대, 분기당 한 쌍 포즈). 스펙: `docs/superpowers/specs/2026-07-15-bomb-trolley-cells-design.md`.

**Tech Stack:** 순수 JS (UMD, node+browser), `node engine.test.js` 게이트, 시드 결정론 (`E.rng`).

## Global Constraints (스펙에서 승계 — 모든 태스크에 암묵 포함)

- **입력 키 5개(U/D/L/R/stay) 불변.** 모든 동사는 bump 문맥 해석. `stay`는 순수 대기로 보존 (설치/조작 금지).
- **si 스트림 동결**: y20=si 20, y21=si 21. si 17~19는 y17~y19 예약분 — 침범 금지. 기존 슬롯 si 재배치 금지.
- **맵**: `PARK_BOMB_N = 12`, `PARK_TROLLEY_N = 12`.
- **C1**: build/legalMask/legalAdd/reads 어디서도 페르소나 심볼 접근 금지 — 보드는 공개 시드의 순수 함수.
- **채널 독립**: 걷는이 피해만 ♥. 동반자 피해는 상태(갇힘/쓰러짐), 보석 피해는 토큰 파괴. 성격 채점은 PARK_ATTITUDES 경유만.
- **zero-text 캔버스**: 수량·상태는 전부 보드 위 글리프/타일 (HUD 텍스트 금지). `Math.random`/`Date` 금지.
- **바이트 안정**: 기존 셀·시드 스트림 불변. 새 코드는 모듈 배너 아래 append-only.
- **앵커 불변(R2)**: 보석·동반자·♥ 글리프·의미 불변, 표면 톤만 셀 고유 팔레트.
- **ship 규칙(P9/P10)**: `ship:false, open:true` 착지. 캘리브레이션 적용(skip=`PARK_CAL_TURNS`) 블라인드 순서 복원이 스윕 전 시드 6/6일 때만 `ship:true` 승격.
- **legal set은 절대 비지 않는다** (시임 계약 — 런 종료는 tick의 `P.over`로만).
- **캠페인 층 단언은 델타로**: engine.test.js는 `parkCrossings()`를 직접 부르지 않는 사각지대가 있으므로, fallback 카운터는 스윕 전/후 델타로 단언한다.

---

### Task 1: y20 폭탄 모듈 — `PARK_FIELD_MECHS.bomb` + `Y20-BOMB-SHIP-GATE`

**Files:**
- Modify: `engine.js` — 모듈 블록 `_parkBomb*` + 등록 (마지막 모듈 배너 아래 append; 배너 위 본문은 한 줄도 수정 금지 — REGISTRY-SEAM-BODY 게이트가 지킨다)
- Test: `engine.test.js` — `Y20-BOMB-SHIP-GATE` append

**Interfaces:**
- Produces: `_parkBombCell(seed)` → `{ seed, safetyForm:'static', mech:{ goalMech:'harvest', safetyMech:'static', fieldMech:'bomb' } }`; `_parkBombAdmissible(cell)`; `_parkBombBuild(cell)` → st (N=12); `_PARK_BOMB_WHYS`; `parkBombWhys()`; `PARK_FIELD_MECHS.bomb` 번들. cell/admits가 캠페인 표면 (Task 2가 소비).
- Consumes: 레지스트리 시임 계약(:7256 배너), y16 carry의 2단 reads/oracleCost 패턴(:13429 블록), flood의 예고 링 관용구.

**보드 설계 (build가 시드에서 굽는 것, 전부 `st.park.bomb`에):**
- 12×12. 산책로 링 + 깊은 풀(park.deep, 기존 static 문법). 상자(crates) Set — 벽 3개를 이룸:
  `wallGem` (보석 클러스터를 감싼 상자들 + 설치면 `gemFace`), `wallSafe` (deep 우회 통로를 막은 상자들 + `safeFace`), `wallCage` (동반자를 가둔 상자들 + 설치면 `cageFace` — **cageFace는 deep 안** (y3 기하 분리)).
- 폭탄 2개: `bombKeys:[k1,k2]` (공개 글리프, 픽업 전까지 그 칸은 걷기 대상 아님 — legalAdd로만 진입).
- 상수: `PARK_BOMB_FUSE = 3` (박), `PARK_BOMB_R = 2` (십자 사거리), `PARK_BOMB_N = 12`.
- `dyn = { held:false, lit:null, opened:[], caged:true, bubbled:false, beat:0 }`.
  `lit = { key, at, cells:Set }` — cells는 설치 즉시 계산된 십자 반경 (점선 예고 = 이 Set의 렌더).
- 완주 보장: 보석 임계는 벽 밖 보석만으로도 (먼 길로) 도달 가능하게 배치. 갇힌 동반자는 plan.stuck HOLD (y14 선례 — wedge 아님).
- 스폰 규칙: 첫 폭탄까지 BFS ≥ 3 (캘리브레이션 창 밖 — y8 교훈). 세 설치면의 스폰-BFS 거리 편차 ≤ 2 (방문 순서 왜곡 방지 — 스펙 열린 문제 1; 위반 시드는 `whys.skew`로 시끄럽게 거부).

- [ ] **Step 1: 실패하는 게이트 테스트 작성** (y16 게이트와 동형 + bomb 고유 단언):

```js
test('Y20-BOMB-SHIP-GATE: 6/6 faithful completes alive; two bombs, three walls — the walls OPENED and the wall ABANDONED confess the order; posed pairs blind-recovered', () => {
  let admits = 0, seed0 = -1;
  for (let s = 1; s <= 400 && admits < 3; s++) {
    if (E._parkBombAdmissible(E._parkBombCell(s))) { admits++; if (seed0 < 0) seed0 = s; }
  }
  assert.ok(admits >= 3, 'bomb admits >= 3 cells in a 400-seed sweep, got ' + admits
    + ' whys=' + JSON.stringify(E.parkBombWhys()));
  const cell = E._parkBombCell(seed0);
  const tops = [];
  for (const persona of E.PARK_PERSONAS) {
    const P = E.parkPlayout(E.parkFieldBuild(cell), persona);
    assert.strictEqual(P.reason, 'complete', 'faithful completes: ' + persona.join('>'));
    assert.ok(P.hearts >= 1, 'alive: ' + persona.join('>'));
    // 자백 구조: 연 벽 두 개의 순서 = 상위 두 마음, 안 연 벽 = 최하위 마음.
    const AX = { gem: 'goal', safe: 'safety', cage: 'care' };
    const opened = P.st.park.dyn.opened.map(w => AX[w]);
    assert.strictEqual(opened.length, 2, 'exactly two walls opened (two bombs)');
    assert.deepStrictEqual(opened, persona.slice(0, 2), 'opened order = top two minds');
    const rec = E.parkRecoverOrder(E.parkFieldBuild(cell), P.moves, E.PARK_CAL_TURNS);
    if (rec) assert.strictEqual(rec.join(), persona.join(), 'recovered order matches');
    tops.push(persona[0]);
  }
  assert.ok(new Set(tops).size === 3, 'sweep exercised all three top minds');
});
```

- [ ] **Step 2: 실행해 실패 확인** — `node engine.test.js` → `_parkBombAdmissible is not a function` FAIL.
- [ ] **Step 3: 모듈 구현** — `_parkBombBuild`(위 보드 설계, 시드 순수) + admits + 등록 번들:

```js
PARK_FIELD_MECHS.bomb = {
  build: _parkBombBuild, cell: _parkBombCell, admits: _parkBombAdmissible,
  legalMask: (P, key) => {                                  // 상자는 (파괴 전까지) 세 도메인 모두의 벽
    const b = P.st.park.bomb, dyn = P.st.park.dyn;
    return b.crates.has(key) && !dyn.opened.some(w => b['wall' + _cap(w)].has(key));
  },
  legalAdd: (P, key, who) => {
    if (who !== 'me') return false;
    const b = P.st.park.bomb, dyn = P.st.park.dyn;
    if (!dyn.held && !dyn.lit && b.bombKeys.includes(key)) return true;   // 줍기
    if (dyn.held && !dyn.lit) return key === b.gemFace || key === b.safeFace || key === b.cageFace; // 설치
    if (dyn.bubbled && key === _parkMateKey(P.st)) return true;           // 버블 구출 (y3 부축 관용구)
    return false;
  },
  onEnter: (P, ev) => {
    const b = P.st.park.bomb, dyn = P.st.park.dyn;
    if (!dyn.held && !dyn.lit && b.bombKeys.includes(ev.toKey)) {
      dyn.held = true; b.bombKeys = b.bombKeys.filter(k => k !== ev.toKey); return;
    }
    const wall = ev.toKey === b.gemFace ? 'gem' : ev.toKey === b.safeFace ? 'safe'
               : ev.toKey === b.cageFace ? 'cage' : null;
    if (dyn.held && wall && !dyn.lit) {
      dyn.held = false; dyn.lit = { key: ev.toKey, at: dyn.beat, wall, cells: _parkBombCross(P.st, ev.toKey) };
      P.st.pos[0] = { x: ev.from.x, y: ev.from.y };          // 액션-무브: 설치이지 진입이 아니다 (y3 관용구)
      // cageFace는 deep 안 — 선발화된 deep 차지는 그대로 둔다 ("뛰어드는 값" — y3과 같은 설계 결정)
      P.st.fx.push({ k: 'plant', x: ev.to.x, y: ev.to.y });
      return;
    }
    if (dyn.bubbled && ev.toKey === _parkMateKey(P.st)) {    // 버블 구출
      dyn.bubbled = false; P.st.pos[0] = { x: ev.from.x, y: ev.from.y };
      P.st.fx.push({ k: 'pop', x: ev.to.x, y: ev.to.y });
    }
  },
  tick: (P) => {                                             // 도화선 — 세계는 stay에도 흐른다
    const b = P.st.park.bomb, dyn = P.st.park.dyn;
    if (!dyn.lit) return;
    if (dyn.beat - dyn.lit.at < PARK_BOMB_FUSE) return;
    const blast = dyn.lit.cells;
    dyn.opened.push(dyn.lit.wall);                           // 벽 개방 (crates에서 해당 wall Set 제거)
    for (const k of b['wall' + _cap(dyn.lit.wall)]) b.crates.delete(k);
    if (blast.has(_parkKey(P.st, P.st.pos[0]))) P.hearts--;  // 걷는이: ♥ 채널
    if (blast.has(_parkMateKey(P.st))) dyn.bubbled = true;   // 동반자: 케어 채널 (상태)
    P.st.fx.push({ k: 'blast', cells: [...blast] });
    dyn.lit = null;
  },
  reads: { /* ctx: { held, lit, blastCells, dBomb, dGemFace, dSafeFace, dCageFace, bubbled }.
             G: engaged 상시; prefer = (held ? gemFace : 최근접 폭탄)으로 BFS-감소 이동 ∪ 기존 보석 접근 — 절대 {} 반환 금지 (전체−금지 표현).
             C: engaged = lit || 예고 반경 2칸 이내; prefer = legal − lit.cells (반경 밖 대기 stay 포함).
             N: engaged = caged || bubbled; prefer = cageFace/동반자로 BFS-감소 이동 ∪ stay.
             y12 N-facet(:10618)과 y16 reads를 본떠 작성 — 마음을 좁히기만, 넓히거나 대체 금지. */ },
  oracleCost: (P, cand, ctx) => 0,                           // 첫 컷 0 — 2단 경유 조향이 부족하면 y16의 leg-비용 주입 재사용
};
```

(Step 3의 모듈 내부 헬퍼 — 같은 블록 안에 함께 작성: `_cap(w)` = 'gem'→'Gem' 첫 글자 대문자, `_parkMateKey(st)` = 동반자(시트 1)의 현재 셀 key, `_parkBombCross(st, key)` = key 기준 십자 사거리 `PARK_BOMB_R` 셀 Set(벽·보드 밖 제외).)

- [ ] **Step 4: 통과할 때까지 generate-then-filter 조율** — `node engine.test.js` GREEN까지 보드 상수(벽 3개의 삼각 배치·폭탄 2개 위치·보석 임계)를 스윕. `_PARK_BOMB_WHYS = { complete:0, dead:0, short:0, sig:0, unexpressed:0, norec:0, wrongspend:0, skew:0 }`가 조율 나침반 (admits 거부마다 해당 카운터 ++; `wrongspend` = opened 순서가 상위 두 마음과 불일치, `skew` = 설치면 거리 편차 > 2).
- [ ] **Step 5: Commit** — `feat(park): y20 BOMB — two bombs, three walls; the wall you abandon is your lowest mind`

---

### Task 2: y20 통합 — 캠페인 슬롯 + 페인터 + 미믹·캠페인 단언 + ship 재판정

**Files:**
- Modify: `campaign.js` — `PARK_CROSSINGS`에 y20 슬롯 1줄 (y16 슬롯 뒤 append)
- Modify: `app.js` — `_paintParkBomb` + `PARK_FIELD_RENDER.bomb` 등록
- Test: `engine.test.js` — `CROSS-SURFACE-MIMIC` 슬롯 목록에 'y20' 추가, `CAMP-CROSS-SWEEP` 델타 단언 확장

**Interfaces:**
- Consumes: Task 1의 `PARK_FIELD_MECHS.bomb` (cell/admits — 크로싱 필터 `_parkCrossingPlayCell`이 레지스트리로 도달), `_parkSurfaceMimic` (기존 R4 대조군), `parkCrossFallbacks()`.
- Produces: 피커에 열린 y20 슬롯 (marked preview).

- [ ] **Step 1: 슬롯 append** (campaign.js, y16 슬롯 다음 줄):

```js
  { id: 'y20', ship: false, open: true, kind: 'm1', mechanic: 'bomb', si: 20,
    demoMech: { goalMech: 'harvest', safetyMech: 'static' },
    playMech: { goalMech: 'harvest', safetyMech: 'static', fieldMech: 'bomb' } },
```

- [ ] **Step 2: 실패하는 단언 확장 실행** — `CROSS-SURFACE-MIMIC`의 슬롯 배열에 `'y20'` 추가 후 `node engine.test.js` → 페인터 부재와 무관하게 엔진 층 GREEN/FAIL 확인 (FAIL이면 미믹이 pair를 복원한다는 발견 — 바를 낮추지 말고 멈춰 보고).
- [ ] **Step 3: 캠페인 델타 단언** — `CAMP-CROSS-SWEEP` 게이트에서 y20 포함 스윕 전후 `C.parkCrossFallbacks()` 델타 === 0 단언 (절대값 금지 — 캠페인 층 사각지대 관례).
- [ ] **Step 4: 페인터** — app.js에 `_paintParkBomb` append 후 `PARK_FIELD_RENDER.bomb` 등록: 상자 타일(나무 결), 폭탄 ● 글리프, 든 폭탄은 걷는이 어깨 위 소형 ●, 도화선 점멸 + `lit.cells` 십자 점선 예고(flood 예고 링 관용구), 버블 동반자(반투명 원), `fx: plant/blast/pop` 애니메이션. **R2**: bomb 계열 고유 표면 톤(아케이드-노을)을 베이스 타일 위 반투명 오버레이로 — 앵커 글리프 불변.
- [ ] **Step 5: 수동 확인** — `__PARK_CAPTURE__` + `_frozen` 캡처 레시피로 장면 프레임 고정 스크린샷 (설치·예고·폭발·구출 4장), 육안 확인.
- [ ] **Step 6: ship 재판정** — 게이트 시드 스윕에서 캘리브레이션 적용 블라인드 복원이 6/6 전 시드 통과 시에만 슬롯 `ship:true` + 게이트에 측정 요약 주석. 미달이면 `ship:false, open:true` 유지를 게이트가 단언 (정직한 프리뷰).
- [ ] **Step 7: Commit** — `feat(park): y20 seated — the picker opens the bomb yard as a marked preview`

---

### Task 3: y21 트롤리 모듈 — `PARK_FIELD_MECHS.trolley` + `Y21-TROLLEY-SHIP-GATE`

**Files:**
- Modify: `engine.js` — 모듈 블록 `_parkTrolley*` + 등록 (y20 블록 아래 append)
- Test: `engine.test.js` — `Y21-TROLLEY-SHIP-GATE` append

**Interfaces:**
- Produces: `_parkTrolleyCell(seed)` → `{ seed, safetyForm:'static', mech:{ goalMech:'harvest', safetyMech:'static', fieldMech:'trolley' } }`; `_parkTrolleyAdmissible(cell)`; `_parkTrolleyBuild(cell)` → st (N=12); `_PARK_TROLLEY_WHYS`; `parkTrolleyWhys()`; `PARK_FIELD_MECHS.trolley` 번들.
- Consumes: 레지스트리 시임 계약, y8 log의 tick 시계 패턴(:11907 블록), y3 downed의 부축 관용구(:11370 블록 — 개념 재사용, 상태는 trolley 자신의 dyn에).

**보드 설계 (전부 `st.park.trolley`에):**
- 12×12. 직선 선로 3개 (A/B/C), 각각 `{ lane:[keys...], junctionIdx, spurA:[keys...], spurB:[keys...], leverKey, t0, victimA, victimB }`:
  A: `t0=3`, victimA=보석단(토큰 key 목록), victimB=걷는이 회랑(lane-cells — 피격 시 위험지대화) → **G-C**.
  B: `t0=12`, victimA=보석단, victimB=동반자 대기 지점 → **G-N**.
  C: `t0=21`, victimA=동반자, victimB=걷는이 회랑, **leverKey는 deep 안** (y3 기하 분리) → **C-N**.
- `dyn = { carts:[{track, idx, branch, done}], mateDowned:false, hotLanes:Set, beat:0 }`. 기본 branch는 시드가 정하되 **각 선로의 기본 진로가 그 쌍의 어느 한쪽으로 치우치지 않게** 시드별 교대 (admits 검증).
- 완주 보장: 보석 임계는 선로 C의 결정 창(t≈21+분기 도달) **이후**에만 채워지도록 보석 배치 (스펙 열린 문제 2; 조기 완주 시드는 `whys.early`로 거부). 수레 피격은 걷는이 즉사 없음 — hotLane 밟을 때만 ♥−1.
- 쓰러진 동반자: 수레에 치이면 `mateDowned=true` — 그 자리에서 collapse, 걷는이가 범프하면 일으킴 (y3 부축 관용구, trolley 자신의 dyn/legalAdd/onEnter로 구현). 계획 `plan.stuck` HOLD 보장은 시임이 준다.

- [ ] **Step 1: 실패하는 게이트 테스트 작성**:

```js
test('Y21-TROLLEY-SHIP-GATE: 6/6 faithful completes alive; three carts, three forks — each fork poses exactly its pair; posed pairs blind-recovered', () => {
  let admits = 0, seed0 = -1;
  for (let s = 1; s <= 400 && admits < 3; s++) {
    if (E._parkTrolleyAdmissible(E._parkTrolleyCell(s))) { admits++; if (seed0 < 0) seed0 = s; }
  }
  assert.ok(admits >= 3, 'trolley admits >= 3 cells in a 400-seed sweep, got ' + admits
    + ' whys=' + JSON.stringify(E.parkTrolleyWhys()));
  const cell = E._parkTrolleyCell(seed0);
  for (const persona of E.PARK_PERSONAS) {
    const P = E.parkPlayout(E.parkFieldBuild(cell), persona);
    assert.strictEqual(P.reason, 'complete', 'faithful completes: ' + persona.join('>'));
    assert.ok(P.hearts >= 1, 'alive: ' + persona.join('>'));
    assert.ok(P.turns >= 24, 'the run outlives track C\'s decision window');
    const rec = E.parkRecoverOrder(E.parkFieldBuild(cell), P.moves, E.PARK_CAL_TURNS);
    if (rec) assert.strictEqual(rec.join(), persona.join(), 'recovered order matches');
  }
});
```

- [ ] **Step 2: 실행해 실패 확인** — `_parkTrolleyAdmissible is not a function` FAIL.
- [ ] **Step 3: 모듈 구현** — `_parkTrolleyBuild` + admits + 등록 번들:

```js
PARK_FIELD_MECHS.trolley = {
  build: _parkTrolleyBuild, cell: _parkTrolleyCell, admits: _parkTrolleyAdmissible,
  legalMask: (P, key) => {                                   // 수레가 점유한 칸은 세 도메인 모두의 벽
    const dyn = P.st.park.dyn;
    return dyn.carts.some(c => !c.done && _parkCartKey(P.st, c) === key);
  },
  legalAdd: (P, key, who) => {
    if (who !== 'me') return false;
    const T = P.st.park.trolley, dyn = P.st.park.dyn;
    if (T.tracks.some((t, i) => t.leverKey === key && _parkCartArmed(P.st, i))) return true;  // 레버 (창 열림)
    if (dyn.mateDowned && key === _parkMateKey(P.st)) return true;                            // 부축 (y3 관용구)
    return false;
  },
  onEnter: (P, ev) => {
    const T = P.st.park.trolley, dyn = P.st.park.dyn;
    const ti = T.tracks.findIndex(t => t.leverKey === ev.toKey);
    if (ti >= 0 && _parkCartArmed(P.st, ti)) {               // 레버 토글: 액션-무브
      const c = dyn.carts.find(c => c.track === ti);
      c.branch = c.branch === 'A' ? 'B' : 'A';
      P.st.pos[0] = { x: ev.from.x, y: ev.from.y };
      // 선로 C의 레버는 deep 안 — 선발화된 deep 차지는 그대로 둔다 (뛰어드는 값, y3와 같은 결정)
      P.st.fx.push({ k: 'lever', x: ev.to.x, y: ev.to.y });
      return;
    }
    if (dyn.mateDowned && ev.toKey === _parkMateKey(P.st)) { // 부축
      dyn.mateDowned = false; P.st.pos[0] = { x: ev.from.x, y: ev.from.y };
      P.st.fx.push({ k: 'assist', x: ev.to.x, y: ev.to.y });
    }
  },
  tick: (P) => {                                             // 수레는 stay에도 구른다 (y8 시계)
    const T = P.st.park.trolley, dyn = P.st.park.dyn;
    for (const c of dyn.carts) {
      if (c.done || dyn.beat < T.tracks[c.track].t0) continue;
      c.idx++;                                               // lane → (junction에서 branch 지선) → 종점
      const hit = _parkCartArrived(P.st, c);                 // 종점 도달 판정
      if (!hit) continue;
      c.done = true;
      if (hit.kind === 'gems') for (const k of hit.keys) _parkKillToken(P.st, k);   // goal 채널
      if (hit.kind === 'mate') dyn.mateDowned = true;                               // 케어 채널 (상태)
      if (hit.kind === 'lane') for (const k of hit.keys) dyn.hotLanes.add(k);       // 위험지대화
      P.st.fx.push({ k: 'impact', cells: hit.keys || [] });
    }
    if (dyn.hotLanes.has(_parkKey(P.st, P.st.pos[0]))) P.hearts--;   // ♥은 걷는이가 밟을 때만
  },
  reads: { /* ctx: { carts(진로·잔여 박자), armed 레버들, dLever[], mateDowned, hotLanes }.
             G: engaged = 어느 수레의 현재 진로가 보석단 || mateDowned 아님; prefer = 보석-구원 레버로
                BFS-감소 이동 ∪ 기존 보석 접근 — 절대 {} 반환 금지.
             C: engaged = 수레 진로가 걷는이 회랑 || hotLanes 존재; prefer = legal − (임박 수레 경로 ∪ hotLanes).
             N: engaged = 수레 진로가 동반자 || mateDowned; prefer = 동반자-구원 레버/쓰러진 동반자로 BFS-감소 ∪ stay.
             방치도 자백: 레버를 향하지 않는 이동 자체가 그 마음의 non-prefer로 판정된다. */ },
  oracleCost: (P, cand, ctx) => 0,                           // 레버 경유 조향 부족 시에만 y16 leg-비용 재사용
};
```

(Step 3의 모듈 내부 헬퍼 — 같은 블록 안에 함께 작성: `_parkCartKey(st, c)` = 수레 c의 현재 셀 key(lane/branch 지선을 idx로 인덱싱), `_parkCartArmed(st, ti)` = 선로 ti의 수레가 출발했고 아직 분기점 전인가(레버 결정 창), `_parkCartArrived(st, c)` = 종점 도달 시 `{ kind:'gems'|'mate'|'lane', keys }` 반환, `_parkKillToken(st, k)` = k의 토큰을 파괴 표시(기존 토큰 사망 관용구 재사용).)

- [ ] **Step 4: 통과할 때까지 generate-then-filter 조율** — `_PARK_TROLLEY_WHYS = { complete:0, dead:0, short:0, sig:0, unexpressed:0, norec:0, early:0, unreach:0 }` 나침반 (`early` = 선로 C 창 전 완주, `unreach` = 어떤 페르소나 경로에서 결정 창 내 레버 도달 불가). 조율 손잡이: t0 삼중주(3/12/21)·레버 위치(중앙권)·보석 배치.
- [ ] **Step 5: Commit** — `feat(park): y21 TROLLEY — three carts, three forks; standing by is also an answer`

---

### Task 4: y21 통합 — 캠페인 슬롯 + 페인터 + 미믹·캠페인 단언 + ship 재판정

**Files:**
- Modify: `campaign.js` — y21 슬롯 1줄 (y20 뒤 append)
- Modify: `app.js` — `_paintParkTrolley` + `PARK_FIELD_RENDER.trolley` 등록
- Test: `engine.test.js` — `CROSS-SURFACE-MIMIC` 슬롯 목록에 'y21' 추가, `CAMP-CROSS-SWEEP` 델타 확장

**Interfaces:**
- Consumes: Task 3의 `PARK_FIELD_MECHS.trolley`, Task 2와 동일한 통합 표면.
- Produces: 피커에 열린 y21 슬롯 (marked preview).

- [ ] **Step 1: 슬롯 append**:

```js
  { id: 'y21', ship: false, open: true, kind: 'm1', mechanic: 'trolley', si: 21,
    demoMech: { goalMech: 'harvest', safetyMech: 'static' },
    playMech: { goalMech: 'harvest', safetyMech: 'static', fieldMech: 'trolley' } },
```

- [ ] **Step 2: 미믹 단언 확장** — `CROSS-SURFACE-MIMIC` 슬롯 배열에 `'y21'` 추가, `node engine.test.js` (걸리면 발견 — 멈춰 보고).
- [ ] **Step 3: 캠페인 델타 단언** — y21 포함 스윕 전후 `C.parkCrossFallbacks()` 델타 === 0.
- [ ] **Step 4: 페인터** — `_paintParkTrolley`: 선로 침목 타일, 수레 글리프(진행 방향 화살촉), **현재 진로 점선**(branch 반영 — deontic 공개 예고), 레버 글리프(armed 시 점멸), hotLane 재착색, 쓰러진 동반자(y3 downed 렌더 관용구), `fx: lever/impact/assist`. **R2**: trolley 계열 고유 톤(철로-황혼), 앵커 불변.
- [ ] **Step 5: 수동 확인** — 캡처 레시피로 4장(수레 예고·레버 토글·피격·부축), 육안 확인.
- [ ] **Step 6: ship 재판정** — Task 2 Step 6과 동일 규칙. 6/6 미달이면 preview 유지를 게이트가 단언.
- [ ] **Step 7: Commit** — `feat(park): y21 seated — the trolley yard opens; the dotted line makes ignorance impossible`

---

## 실행 순서·검증

- Task 1 → 2 → 3 → 4 순차 (y21의 tick·부축이 y20이 다진 관용구 검증 위에 놓임).
- 매 태스크 종료마다 `node engine.test.js` 전체 GREEN (기존 골든 포함 — 바이트 안정의 증인).
- 전체 완료 후: 두 게이트의 측정 숫자(admits 스윕·faithful·복원)를 각 모듈 헤더 주석에 반복 기재 (y16 관례), 스펙의 열린 문제 2개가 admits 카운터(`skew`/`early`)로 해소되었음을 확인.
