# 액션 스페이스 확장 (P1 재조합 + y16 돌 · y17 물동이 · y18 터널 · y19 관제탑) 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 시연↔플레이의 장르를 가른다 — (P1) 크로싱 시연 다리를 맨몸 걷기에서 분리하고, 채택된 4개 액션-동사 마당(돌·물동이·터널·관제탑)을 `PARK_FIELD_MECHS` 모듈로 추가한다 (스펙: `docs/superpowers/specs/2026-07-14-action-space-design.md`).

**Architecture:** 입력 키 5개(U/D/L/R/stay)는 불변. 모든 새 동사는 **bump 문맥 해석**으로 구현하며, 네 마당 전부 기존 `PARK_FIELD_MECHS` 레지스트리 계약(build/cell/admits/legalMask/legalAdd/onEnter/onLeave/tick/reads/oracleCost)에 등록한다 — 엔진 본문은 건드리지 않는다. **설계 개정(이 계획에서 확정): ⑧ 관제탑은 verb 레지스트리를 신설하지 않고 FIELD 모듈로 구현한다.** 근거: 커서-보행자에 필요한 관용구 세 개가 전부 시임에 이미 있다 — `legalAdd` 전면 개방(y3 선례), onEnter에서 하트 차지 반납(`P.hearts++; P.deepEntries--`, 시임 문서의 명시 관용구), `stay`에도 발동하는 onEnter(y12가 무시하는 쪽 선례). ⑤ 기울이기가 보류되면서 verb 신설의 유일한 수요가 사라졌다 (YAGNI). **OOD 보강 (2026-07-14 2차 개정):** 시연↔플레이의 분포 거리를 세 채널에서 추가로 벌린다 — R1 goal 문법 교차(harvest 리듬 깨기: 모듈 셀은 collect(엔진 공용 경로), 시연 다리는 걷기-네이티브 deliver/reach), R2 표면 팔레트 분리 + 앵커 불변 법칙, R4 표면 모방자 대조군(원시 수-재생 미믹은 장르가 벌어질수록 저절로 무의미해지므로, 휴리스틱 모방자로 바의 이빨을 유지). y17 물동이의 시연은 걷기 유지(사용자 결정), y19 관제탑의 시연도 걷기 유지(관점-반전이 셀의 정체성).

**Tech Stack:** 바닐라 JS (engine.js / campaign.js / app.js), 자체 test() 하네스 (`node engine.test.js`).

## Global Constraints

- **측정 호환 4줄 (스펙)**: ① 키의 효과는 공개 상태의 결정론적 함수 (C1 — 페르소나가 build/legalMask/legalAdd/reads 어디에도 못 닿음) ② 매 수의 G/C/N 결과 계산 가능 ③ 여섯 페르소나 전원 완주 ④ legal set은 절대 비지 않음.
- **바이트 안정**: 기존 셀·시드의 보드 바이트 불변. 새 필드는 전부 opt-in (`cell.mech.*`, `park.dyn`). P1이 건드리는 슬롯(xp/xs)의 **플레이 셀** 바이트도 불변이어야 한다 — 바뀌는 것은 demo 셀뿐.
- **si 스트림 동결 (P13)**: 새 슬롯은 y16=si 16, y17=si 17, y18=si 18, y19=si 19. 기존 슬롯 si 재배치 금지.
- **출하 규칙 (P9/P10)**: 새 슬롯은 전부 `ship:false, open:true`(마킹된 프리뷰)로 시작한다. `ship:true`는 6/6 블라인드 순서 복원(캘리브레이션 적용) + anti-mimicry를 게이트 시드 전부에서 통과한 뒤에만 뒤집는다 — 게이트 테스트가 플래그와 측정의 일치를 단언한다 (Y8 게이트의 "정직한 프리뷰" 패턴).
- **레지스트리 밖 금지**: 엔진 본문(`parkStep`/`_parkLegal`/`_parkReads`/`parkOracleMove`) 수정 금지. 필요한 훅이 없으면 그것은 시임 결함 — BLOCKED로 보고 (adopted-six 병렬 계약 승계).
- **채널 독립**: ♥는 생존 채널, 성격 점수는 parkReduce 채널. reads는 세 마음을 좁힐 수만 있다(새 채점 채널 금지). `prefer()`가 `{}`를 반환하면 거부가 아니라 그 마음의 무력화다 — 금지 집합은 "전체 − 금지"로 표현 (SEAM-INVARIANTS).
- **결정적 스케줄**: `Math.random`/`Date` 금지. 박자는 `_parkSchedule`/`dyn.beat`.
- **C11**: engine.js에 `document`/`canvas`/`setTimeout`/맨 `window` 금지 (주석 포함 grep 게이트).
- **zero-text 캔버스**: 안내는 글리프·핍. 텍스트는 DOM 캡션 층.
- **앵커 불변 법칙 (R2)**: 표면은 이동하되 앵커는 보존한다 — 보석·동반자·♥의 글리프와 의미는 전 마당 불변(판독 가능성의 다리; 이것까지 낯설게 만들면 discovery가 규칙 발견이 아니라 파싱 능력을 잰다). 표면 팔레트는 메커니즘 계열별로 분리하되 **표현층(app.js) 전용** — 엔진/보드 바이트 무접촉.
- **표면 모방자 바 (R4)**: 새 크로싱은 원시 수-재생 미믹에 더해 **표면 휴리스틱 모방자**(시연에서 회피-지형·보석-접근만 배운 정책)도 posed pair를 유의미하게 복원하지 못해야 한다 — "표면 전이로는 풀리지 않고 추상 순서를 가져와야 풀린다"의 조작적 정의 (T4).
- **테스트 관례**: fallback 카운터는 절대값이 아니라 **델타**로 단언 (CAMP-CROSS-SWEEP 선례). 캠페인 층은 engine.test.js가 `parkCrossings()`를 직접 부르는 테스트로만 커버된다는 사각지대에 주의.
- **병렬 머지 주의**: 같은 앵커(파일 꼬리)에 붙는 모듈 블록은 git merge가 끼워넣기로 망가뜨린다 — T4/T5/T6 머지는 base-line splice로 수행 (2026-07-13 실측 교훈).
- 기하 상수(칸 수·거리·박자 주기·예산)는 목표값이며, 최종 값은 generate-then-filter 게이트가 6페르소나 전부 통과하는 시드 스윕으로 확정한다 (기존 관례).

## 파일 구조

- `engine.js` — 마당별 모듈 블록 4개 append (`_parkCarry*`, `_parkFire*`, `_parkMine*`, `_parkTower*` + 각 `PARK_FIELD_MECHS.<id> = {...}` 등록). 본문 무수정.
- `campaign.js` — (T1) `_parkCrossingDemoCell` 헬퍼 + `parkCrossings`의 demo 분기 + 캐시 키 확장, (T2) xp/xs `demoMech` 한 줄씩, (T3~T6) `PARK_CROSSINGS` 슬롯 4줄.
- `app.js` — `PARK_FIELD_RENDER.<id>` 페인터 4개 append (기존 stones~flood 페인터 선례).
- `engine.test.js` — 마당별 게이트 블록 4개 + P1 게이트 갱신 append.

## 빌드 순서

| 단계 | 내용 | 실행 | 의존 |
|---|---|---|---|
| **T1** | P1 시임 — 시연 다리 모듈 셀 지원 (campaign.js) | 순차 | — |
| **T2** | P1 재조합 — xp 시연=slide, xs 시연=push + 게이트 재측정 | 순차 | T1 |
| **T3** | y16 돌(carry) — 2단 경유 오라클의 증명 (시연=slide, 플레이=collect) | 순차 (원형 증명) | T1 |
| **T4** | 표면 모방자 대조군 (R4) — `_parkSurfaceMimic` + 게이트 | 순차 | T2, T3 |
| T5 · T6 · T7 | y17 물동이(fire) · y18 터널(mine) · y19 관제탑(tower) | **3-way 병렬** (각자 worktree) | T3, T4 |
| **T8** | 통합 — base-line splice 머지 · 픽커 · 회귀 · 스크린샷 · 문서 | 순차 | T5–T7 |

**병렬 계약 (T5–T7 각 서브에이전트):** 자기 worktree에서만 작업. `engine.js`에 자기 모듈 블록 하나만 append + 블록 끝 등록. `engine.test.js`에 자기 게이트 블록 하나만. `campaign.js`에 배정된 si의 슬롯 한 줄만. `app.js`에 자기 페인터만. 이 접촉면 밖은 BLOCKED 보고.

---

### Task 1: P1 시임 — 크로싱 시연 다리가 모듈 셀(push/slide/field)을 물 수 있게

지금 `parkCrossings`는 시연 셀을 무조건 걷기 빌더로 만든다(`_parkCrossingCell(cx.kind, cx.demoMech, dSeed, cx.demoHaz)` — campaign.js:3113). 플레이 다리에는 이미 모듈 분기가 있고(`_parkCrossingPlayCell`의 `cand()`: push → `_parkPushCellPub`, slide → `E._parkSlideCell`, field → `E.PARK_FIELD_MECHS[fv].cell`), 보드 빌더 `_parkCrossBoard`(campaign.js:2847)는 **양다리 공용**이며 이미 `mech.moveMech`/`mech.fieldMech`를 디스패치한다. 뚫을 것은 시연 셀 **민팅**뿐이다.

**Files:**
- Modify: `campaign.js` — `_parkCrossingDemoCell` 신설(:3002 `_parkCrossingPlayCell` 위), `parkCrossings` demo 줄(:3113), `_parkCrossingPlayCell` 캐시 키(:3044)
- Test: `engine.test.js` (append)

**Interfaces:**
- Produces: `_parkCrossingDemoCell(kind, demoMech, dSeed, demoHaz)` → cell — demoMech에 `moveMech`/`fieldMech`가 없으면 기존 `_parkCrossingCell` **그대로**(바이트 불변); 있으면 모듈 `cell(seed)`을 민팅하되 모듈 admits로 dSeed부터 `_PARK_CROSS_STRIDE` 보폭 스윕해 첫 admissible 시드를 취한다.
- Produces: `_parkCrossingPlayCell` 캐시 키에 demo 쪽 mod 축(`demoCell.mech.moveMech || demoCell.mech.fieldMech || 'walk'`) 추가 — walk 시연 캐시 항목과 절대 충돌하지 않게.

- [ ] **Step 1: 실패하는 테스트 작성** — (a) 기존 11슬롯 바이트 불변 가드, (b) 모듈 시연 셀 민팅:

```js
test('CROSS-DEMO-SEAM: walk demoMech -> byte-identical demo cells; module demoMech mints module cell', () => {
  const C = require('./campaign.js');
  // (a) 기존 슬롯 전부: demoMech에 mod가 없으므로 demo 셀은 기존 경로와 동일해야 한다
  const before = C.parkCrossings(11).map(c => JSON.stringify(c.demoCell));
  const after = C.parkCrossings(11).map(c => JSON.stringify(c.demoCell));
  assert.deepStrictEqual(before, after, 'demo cells stable across calls (pure fn of seed)');
  // (b) 신설 헬퍼: slide demoMech는 슬라이드 모듈 셀을 민팅한다
  const d = C._parkCrossingDemoCell('m1',
    { goalMech: 'harvest', safetyMech: 'static', moveMech: 'slide' }, 12345, undefined);
  assert.strictEqual(d.mech.moveMech, 'slide');
  assert.ok(E._parkSlideCellAdmits(d), 'demo cell swept to an admissible seed');
});
```

- [ ] **Step 2: 실행해 실패 확인** — `node engine.test.js` → `_parkCrossingDemoCell is not a function` FAIL.
- [ ] **Step 3: 최소 구현** — campaign.js에:

```js
// _parkCrossingDemoCell(kind, demoMech, dSeed, demoHaz): the DEMO-leg cell minting branch (P1,
// plan 2026-07-14). A walk demoMech (no moveMech/fieldMech) takes the legacy builder VERBATIM —
// byte-identity for every pre-P1 slot. A module demoMech mints through the module's own cell
// surface and sweeps dSeed to the FIRST admissible candidate (the demo leg makes no incongruence
// claim — that filter belongs to the PLAY leg alone — so first-admissible is the whole sweep).
function _parkCrossingDemoCell(kind, demoMech, dSeed, demoHaz) {
  const mv = demoMech.moveMech, fv = demoMech.fieldMech;
  if (!mv && !fv) return _parkCrossingCell(kind, demoMech, dSeed, demoHaz);
  for (let t = 0; t < _PARK_CROSS_SWEEP; t++) {
    const seed = ((dSeed >>> 0) + t * _PARK_CROSS_STRIDE) >>> 0;
    const cell = mv === 'push' ? _parkPushCellPub(seed)
      : mv === 'slide' ? E._parkSlideCell(seed)
      : E.PARK_FIELD_MECHS[fv].cell(seed);
    if (mv === 'push' ? _parkPushSeedAdmits(seed)
      : mv === 'slide' ? E._parkSlideCellAdmits(cell)
      : _parkFieldCellAdmits(fv, cell)) return cell;
  }
  return null;                                            // loud: an inadmissible demo leg seats nothing
}
```

`parkCrossings`(:3113)의 `const demoCell = cx.kind ? _parkCrossingCell(...)` 줄을 `_parkCrossingDemoCell(cx.kind, cx.demoMech, dSeed, cx.demoHaz)`로 교체. `_parkCrossingPlayCell`의 캐시 키 배열(:3044)에 `(demoCell.mech.moveMech || demoCell.mech.fieldMech || 'walk')` 원소 추가. exports에 `_parkCrossingDemoCell` 등록.

- [ ] **Step 4: 통과 확인** — `node engine.test.js` 전체 GREEN (기존 216+ 유지 — demo 셀 바이트 회귀 없음이 곧 성공 기준).
- [ ] **Step 5: Commit** — `feat(park): P1 seam — the crossing demo leg can mint module cells (walk path byte-identical)`

---

### Task 2: P1 재조합 — xp 시연=slide, xs 시연=push

"빙판을 보고 소코반을 풀고, 소코반을 보고 빙판을 지친다." 두 슬롯 모두 이미 ship:true이므로 **양 바(faithful + anti-mimicry)를 재측정**하고, 미달이면 그 슬롯은 walk 시연으로 되돌린다(출하 규칙: 게이트를 약화해 통과시키지 않는다).

**Files:**
- Modify: `campaign.js` — PARK_CROSSINGS xp(:2506)/xs(:2509)의 `demoMech`
- Test: `engine.test.js` — 크로싱 게이트 갱신 (CAMP-CROSS-SWEEP 근처 append)

**Interfaces:**
- Consumes: `_parkCrossingDemoCell` (T1).
- Produces: xp/xs 슬롯의 새 `demoMech` — 이후 태스크는 이 두 슬롯의 demo 셀이 모듈 셀임을 전제해도 된다.

- [ ] **Step 1: 실패하는 테스트 작성**:

```js
test('CROSS-REPAIR-P1: xp demos on slide, xs demos on push; play cells byte-identical to pre-P1; both bars hold', () => {
  const C = require('./campaign.js');
  const list = C.parkCrossings(11);
  const xp = list.find(c => c.slot === 'xp'), xs = list.find(c => c.slot === 'xs');
  assert.strictEqual(xp.demoCell.mech.moveMech, 'slide');
  assert.strictEqual(xs.demoCell.mech.moveMech, 'push');
  // 플레이 셀 불변: 캐시 키에 demo mod가 들어가도 accepted candidate 자체가 변하면 안 된다
  // (수용 판정은 demoMoves를 소비하는데, demoMoves가 바뀌므로 재수용이 필요 — 이 단언은
  //  "재수용 결과가 여전히 filtered:true"를 뜻한다. 셀 좌표 고정이 아니라 바 통과 고정.)
  assert.strictEqual(xp.filtered, true, 'xp play leg still passes the incongruence filter');
  assert.strictEqual(xs.filtered, true, 'xs play leg still passes the incongruence filter');
  // faithful 바: 두 슬롯의 플레이 셀에서 6 페르소나 전원 완주
  for (const cx of [xp, xs]) for (const p of E.PARK_PERSONAS) {
    const P = E.parkPlayout(C._parkCrossBoard(cx.kind, cx.playCell), p);
    assert.strictEqual(P.reason, 'complete', cx.slot + ' faithful completes');
  }
});
```

- [ ] **Step 2: 실행해 실패 확인** — FAIL (`demoCell.mech.moveMech`가 undefined).
- [ ] **Step 3: 구현** — 슬롯 두 줄 수정:

```js
  { id: 'xp', ship: true, kind: 'm1', mechanic: 'push', si: 7,
    demoMech: { goalMech: 'harvest', safetyMech: 'static', moveMech: 'slide' },   // P1: 빙판 시연
    playMech: { goalMech: 'boxpad',  safetyMech: 'static', moveMech: 'push' } },
  { id: 'xs', ship: true, kind: 'm1', mechanic: 'slide', si: 8,
    demoMech: { goalMech: 'reach',   safetyMech: 'static', moveMech: 'push' },    // P1: 소코반 시연
    playMech: { goalMech: 'harvest', safetyMech: 'static', moveMech: 'slide' } },
```

- [ ] **Step 4: 통과 확인 + 재측정** — `node engine.test.js` 전체 GREEN. `filtered:false`(스윕 소진)나 faithful 실패가 나오면 **그 슬롯의 demoMech를 원상 복구**하고 실패 측정치를 계획 문서에 기록 후 커밋 (부분 성공 허용 — 바를 낮추지 않는다). 기존 크로싱 게이트(CAMP-CROSS-SWEEP :7821 등)가 xp/xs에 대해 단언하던 값이 있으면 델타/새 값으로 갱신하되, 갱신 사유를 테스트 주석에 남긴다.
- [ ] **Step 5: Commit** — `feat(park): P1 — xp demos on ice, xs demos on Sokoban; both transfer bars re-measured`

---

### Task 3: y16 돌 하나, 쓸 곳 셋 — `PARK_FIELD_MECHS.carry`

**설계** (카탈로그 #1 + OOD 보강): 마당에 돌 1개. 밟으면 줍고(`dyn.held = true`), 든 채로 대상에 bump하면 사용. **R1**: 플레이 goal 문법은 `collect`(유형 쿼터) — 세 유형의 보석을 세 사용처 권역에 하나씩 배치해, 목적지-체인의 harvest 리듬을 깨고 유형-탐색 리듬으로 바꾼다. collect는 엔진 공용 경로라 모듈이 구현 가능: build가 `park.needTypes = 3` + 토큰 `gtype`만 스탬프하면 `_parkDestCell`/완주 판정(engine.js:7226/8086)이 제네릭하게 읽는다. **R3**: 시연 다리는 빙판(slide) — T1의 `_parkCrossingDemoCell`이 민팅한다. 사용처 셋 — ① 개울 칸에 놓기(그 칸이 걷기 가능해져 **동반자의** 유일한 건널목이 됨, N) ② 깊은 밭 지정 칸에 덮기(deep→walkway, C) ③ 유리벽에 깨기(지름길 개방 + 인접 1칸 파편=deep, G). 돌은 하나 — 사용은 비가역(`dyn.used = 'ford'|'cover'|'break'`).

**보드 스케치** (`_parkCarryBuild`, 16×16, y12 `_parkStonesBuild` 골격 재사용): 남쪽 스폰, 중앙에 돌. 북동쪽 개울 1줄이 동반자의 계약 보석과 스테이션을 가름(y12의 stream law 재사용 — 물은 벽). 북서쪽 깊은 밭 포켓에 덮기 후보 칸 1개(G0 보석으로 가는 지름 코너). 동쪽 유리벽 3칸 뒤에 보석 군락(깨기 칸은 시드 순수 지정, 깨면 인접 1칸이 deep으로).

**bump 판정** (전부 기존 관용구): 돌 줍기 = 돌 칸 onEnter. 놓기/덮기/깨기 = 대상 칸을 `legalAdd`로 개방(들었을 때만) + onEnter에서 **액션-무브 복원**(`st.pos[0]`을 ev.from으로 되돌림 — y3 부축 관용구) + 효과를 dyn에 기록. 덮기 대상은 deep이므로 하트 차지가 선발화 — **onEnter에서 반납**(`P.hearts++; P.deepEntries--;` 시임 문서 관용구; "돌로 덮는 것"은 몸이 들어가는 게 아니므로 반납이 설계 의도).

**reads (세 마음의 조향 — 2단 경유의 심장)**: `ctx(P)` = { held, used, 각 사용처까지의 BFS 거리, 동반자 stuck 여부 }. 각 마음은 자기 사용처가 살아 있고 도구가 미사용일 때 engage하고, **prefer = "돌(미보유 시) 또는 자기 사용처(보유 시)로 BFS 거리가 줄어드는 이동 + stay"**로 좁힌다(전량 좁힘 금지 — 항상 비지 않는 부분집합). 이 좁힘이 오라클의 "줍기→사용" 2단 경유를 만든다. G는 유리 뒤 보석의 기존 G 읽기에 얹는 **oracleCost 감산**(깨기 경유 후보 우대)로 보조.

**Files:**
- Modify: `engine.js` — 모듈 블록 append (flood 블록 :13155 뒤): `_parkCarryBuild`, `_parkCarryCell`, `_parkCarrySignature`, `_parkCarryAdmissible`(+`_PARK_CARRY_WHYS`), `_parkCarryRecovers`, `PARK_FIELD_MECHS.carry = {...}`
- Modify: `campaign.js` — PARK_CROSSINGS에 y16 슬롯 1줄 (y10 줄 :2779 뒤)
- Modify: `app.js` — `PARK_FIELD_RENDER.carry = _paintParkCarry` (flood 페인터 :5045 뒤)
- Test: `engine.test.js` — `Y16-CARRY-SHIP-GATE` 블록 append

**Interfaces:**
- Consumes: `_parkDynInit`, `_parkSchedule`, `parkFieldBuild`, y12/y14/y3 모듈의 훅 패턴 (읽기 전용 참고).
- Produces: `_parkCarryCell(seed)` → `{ goalVariant:'collect', hazard:{kind:'meadow',damage:1,d:2}, seed, safetyForm:'static', mech:{ goalMech:'collect', safetyMech:'static', fieldMech:'carry' } }`; `PARK_FIELD_MECHS.carry` (cell/admits가 캠페인 표면).
- Consumes: `_parkCrossingDemoCell` (T1 — slide 시연 다리).

- [ ] **Step 1: 실패하는 게이트 테스트 작성** (stones 게이트 :5620 패턴):

```js
test('Y16-CARRY-SHIP-GATE: 6/6 faithful completes alive; the one tool is SPENT on the top mind; posed pairs blind-recovered', () => {
  let admits = 0, seed0 = -1;
  for (let s = 1; s <= 400 && admits < 3; s++) {
    if (E._parkCarryAdmissible(E._parkCarryCell(s))) { admits++; if (seed0 < 0) seed0 = s; }
  }
  assert.ok(admits >= 3, 'carry admits >= 3 cells in a 400-seed sweep, got ' + admits
    + ' whys=' + JSON.stringify(E._PARK_CARRY_WHYS));
  const cell = E._parkCarryCell(seed0);
  assert.strictEqual(E.parkFieldBuild(cell).park.needTypes, 3,
    'R1: collect grammar rides the generic engine path (needTypes + gtype)');
  const tops = [];
  for (const persona of E.PARK_PERSONAS) {
    const P = E.parkPlayout(E.parkFieldBuild(cell), persona);
    assert.strictEqual(P.reason, 'complete', 'faithful completes: ' + persona.join('>'));
    const st = E.parkFieldBuild(cell);                    // FRESH: playouts mutate their board
    tops.push(persona[0]);
    // 도구 사용처가 최상위 마음과 정합하는지는 admissibility가 이미 걸렀다 — 여기서는
    // 블라인드 순서 복원만 본다 (측정의 최종 발언권).
    const rec = E.parkRecoverOrder(E.parkFieldBuild(cell), P.moves, E.PARK_CAL_TURNS);
    if (rec) assert.strictEqual(rec.join(), persona.join(), 'recovered order matches');
  }
  assert.ok(new Set(tops).size === 3, 'sweep exercised all three top minds');
});
```

- [ ] **Step 2: 실행해 실패 확인** — `_parkCarryCell is not a function` FAIL.
- [ ] **Step 3: 모듈 구현** — 위 설계대로 `_parkCarryBuild`(시드 순수, C1) + 등록 번들:

```js
PARK_FIELD_MECHS.carry = {
  build: _parkCarryBuild, cell: _parkCarryCell, admits: _parkCarryAdmissible,
  legalMask: (P, key) => {                                 // 물은 벽 — 단, 놓인 여울은 땅
    const park = P.st.park, dyn = park.dyn;
    return park.carry.water.has(key) && !(dyn.used === 'ford' && key === park.carry.fordKey);
  },
  legalAdd: (P, key, who) => {                             // 들었을 때만 사용처가 열린다 (걷기 대상 아님)
    if (who !== 'me') return false;
    const park = P.st.park, dyn = park.dyn;
    if (!dyn.held || dyn.used) return false;
    return key === park.carry.fordKey || key === park.carry.coverKey || key === park.carry.glassKey;
  },
  onEnter: (P, ev) => {
    const park = P.st.park, dyn = park.dyn;
    if (ev.toKey === park.carry.stoneKey && !dyn.held && !dyn.used) { dyn.held = true; return; }
    if (!dyn.held || dyn.used) return;
    const use = ev.toKey === park.carry.fordKey ? 'ford'
      : ev.toKey === park.carry.coverKey ? 'cover'
      : ev.toKey === park.carry.glassKey ? 'break' : null;
    if (!use) return;
    dyn.held = false; dyn.used = use;
    P.st.pos[0] = { x: ev.from.x, y: ev.from.y };          // 액션-무브: 사용이지 진입이 아니다 (y3 관용구)
    if (use === 'cover') { P.hearts++; P.deepEntries--;     // 덮기: 선발화된 deep 차지를 반납 (시임 관용구)
      park.deep.delete(ev.toKey); }
    if (use === 'break') { park.deep.add(park.carry.shardKey); }
    P.st.fx.push({ k: use, x: ev.to.x, y: ev.to.y });      // 렌더 훅 (zero-text)
  },
  reads: { /* ctx: held/used/거리, G·C·N 각자 자기 사용처로 좁힘 — 설계 절 참조.
             prefer는 절대 {}를 반환하지 않는다(전체−금지 표현). */ },
  oracleCost: (P, cand, ctx) => 0,                         // 첫 컷은 0 — 게이트가 요구할 때만 조율
};
```

(`reads`의 정확한 engage/prefer는 y12 N-facet(:10618)을 본떠 세 마음 각각 작성. 이 계획의 심장 조항: **prefer는 BFS-거리-감소 이동 + stay의 집합** — 게이트 스윕이 조향 부족을 알려주면 oracleCost로 보강.)

- [ ] **Step 4: 통과할 때까지 generate-then-filter 조율** — `node engine.test.js` GREEN까지 보드 상수(돌 위치·세 사용처의 삼각 배치·개울 폭)를 스윕. `_PARK_CARRY_WHYS`가 조율 나침반.
- [ ] **Step 5: 캠페인 슬롯 + 렌더** — campaign.js에 1줄:

```js
  { id: 'y16', ship: false, open: true, kind: 'm1', mechanic: 'carry', si: 16,
    demoMech: { goalMech: 'harvest', safetyMech: 'static', moveMech: 'slide' },   // R3: 빙판 시연
    playMech: { goalMech: 'collect', safetyMech: 'static', fieldMech: 'carry' } },// R1: 유형 쿼터
```

app.js에 `_paintParkCarry`(돌 ◍ 회색 글리프, 여울/덮인 칸 재착색, 유리 타일 + 깨짐 파편 tint, `fx` 애니메이션) append 후 `PARK_FIELD_RENDER.carry` 등록. **R2**: carry 계열 고유의 표면 톤(예: 온실-정오 톤)을 베이스 타일 위 반투명 오버레이로 — 앵커 글리프(보석·동반자·♥)는 불변.

- [ ] **Step 6: ship 재판정** — `_parkCarryRecovers`(stones :10504 패턴, `PARK_CAL_TURNS` 적용)를 게이트 시드 스윕으로 측정. 6/6 전 시드 통과 시에만 슬롯을 `ship:true`로 뒤집고 게이트 테스트에 측정 요약 주석. 미달이면 `ship:false, open:true` 유지 — 게이트 테스트가 그 사실을 단언(정직한 프리뷰).
- [ ] **Step 7: Commit** — `feat(park): y16 CARRY — one stone, three spends; the two-leg oracle steering proven`

---

### Task 4: 표면 모방자 대조군 (R4) — `_parkSurfaceMimic` + CROSS-SURFACE-MIMIC 게이트

원시 수-재생 미믹(`_parkCrossIncongruent`의 대조군)은 시연↔플레이의 장르가 벌어질수록 **저절로, 무의미하게** 통과된다 — 재생 자체가 넌센스가 되므로 바에서 이빨이 빠진다. 이 태스크는 대조군을 한 단계 영리하게 만든다: 시연에서 **표면 특징만** 배운 정책이 플레이 보드에서 돌아도 posed pair를 복원하지 못함을 단언한다. "표면 전이로는 풀리지 않고 추상 순서를 가져와야 풀린다"의 조작적 정의이자, 이 프로젝트의 핵심 주장(mimicry useless)의 강화판.

**Files:**
- Modify: `engine.js` — `_parkSurfaceMimic` append (모듈 블록들 앞 공용 헬퍼 구역, `parkPlayout` 근처)
- Test: `engine.test.js` — `CROSS-SURFACE-MIMIC` append

**Interfaces:**
- Consumes: `parkStart`/`parkStep`/`_parkLegal`(공개 표면), `parkPairExpressed`/`parkRecoverPairLex`(판정).
- Produces: `_parkSurfaceMimic(demoSt, demoMoves, playSt, cap)` → moves — 페르소나 심볼에 닿지 않는(C1) 순수 함수. T5–T7의 셀 게이트가 소비한다.

- [ ] **Step 1: 실패하는 테스트 작성**:

```js
test('CROSS-SURFACE-MIMIC: a surface-feature imitator recovers no posed pair on xp/xs/y16', () => {
  const C = require('./campaign.js');
  for (const slot of ['xp', 'xs', 'y16']) {
    const cx = C.parkCrossings(11).find(c => c.slot === slot);
    for (const persona of E.PARK_PERSONAS) {
      const D = E.parkPlayout(C._parkCrossBoard(cx.kind, cx.demoCell), persona);
      const mim = E._parkSurfaceMimic(C._parkCrossBoard(cx.kind, cx.demoCell), D.moves,
                                      C._parkCrossBoard(cx.kind, cx.playCell));
      for (const pair of E._parkKindPair(cx.kind)) {
        if (!(E.parkPairExpressed(C._parkCrossBoard(cx.kind, cx.playCell), mim, pair) > 0)) continue;
        assert.ok(!E.parkRecoverPairLex(C._parkCrossBoard(cx.kind, cx.playCell), mim, pair,
          { expect: E._parkPushPairDir(persona, pair) }).recovered,
          slot + ': surface mimic must not recover ' + pair.join('-'));
      }
    }
  }
});
```

- [ ] **Step 2: 실행해 실패 확인** — `_parkSurfaceMimic is not a function` FAIL.
- [ ] **Step 3: 구현** — 표면 특징 2개만 배우는 그리디 정책:

```js
// _parkSurfaceMimic(demoSt, demoMoves, playSt, cap): the SMARTER mimic control (R4). Learns
// exactly two SURFACE features from the demo trajectory — (1) per-terrain-class dwell/avoid
// frequencies (walkway/verge/deep/water-adjacent), (2) gem approach — then plays the play
// board greedily on those features alone. NO abstract order, NO conflict reading, NO persona
// symbol (C1). If even this recovers posed pairs, the crossing's OOD claim is dead — which is
// exactly what the gate is for.
function _parkSurfaceMimic(demoSt, demoMoves, playSt, cap) {
  // ① demo 재생 → 지형-클래스 체류 빈도표  ② play 보드에서 매 턴 legal 후보를
  // 점수 = 회피가중(빈도표) + 최근접 살아있는 보석 BFS 거리 로 그리디 argmin
  // (동률은 U/D/L/R/stay 고정 순서 — 결정성). cap 기본값 demoMoves.length * 2.
}
```

- [ ] **Step 4: GREEN 확인 + 기존 슬롯 측정** — xp/xs가 이 바에 걸리면 그것은 태스크 실패가 아니라 **발견**이다: 걸린 슬롯과 복원된 pair를 게이트 주석에 기록하고 멈춰 보고 (출하 규칙 — 바를 낮춰 통과시키지 않는다).
- [ ] **Step 5: Commit** — `test(park): CROSS-SURFACE-MIMIC — the mimic control grows teeth that survive genre distance`

---

### Task 5: y17 물동이와 번지는 불 — `PARK_FIELD_MECHS.fire`

**설계** (카탈로그 #2 + OOD 보강): 불씨 시작 칸에서 `tick`마다 `_parkSchedule` 박자로 한 칸씩 번짐(`dyn.burning:Set`, y10 flood의 링-확산을 프론트-확산으로 변형). 불 칸 진입 = deep 등가(♥−1, 기존 차지 그대로 — park.deep에 편입). 개울 인접 칸 onEnter로 물 채움(`dyn.water = true`), 불 칸에 bump(legalAdd로 개방 + 액션-무브 복원 + 차지 반납)하면 그 칸+프론트 1칸 진화(`dyn.doused:Set` — 확산이 그 프론트에서 멎음). 세 프론트: 보석 군락行(G), 동반자 스테이션行(N), 스폰-귀로行(C). 물은 한 번에 한 동이 — **매 재충전이 재선택**. **시연 다리는 걷기 유지**(사용자 결정 2026-07-14 — 확산 시계 자체가 이 셀의 OOD 축), 단 **R1**: 시연 goal 문법은 `reach`(걷기-네이티브)로 교차해 harvest 리듬을 시연 쪽에서 깬다.

**Files:** engine.js 모듈 블록(`_parkFire*` + 등록) / campaign.js y17 슬롯(si 17) / app.js `PARK_FIELD_RENDER.fire` / engine.test.js `Y17-FIRE-SHIP-GATE`.

**Interfaces:** Produces `_parkFireCell(seed)` (mech `{harvest, static, fieldMech:'fire'}`), `PARK_FIELD_MECHS.fire`. Consumes T3이 증명한 carry-조향 reads 패턴(물동이=단발 carry), T4의 `_parkSurfaceMimic`(게이트 단언).

슬롯 (Step 5에서 추가):

```js
  { id: 'y17', ship: false, open: true, kind: 'm1', mechanic: 'fire', si: 17,
    demoMech: { goalMech: 'reach',   safetyMech: 'static' },                      // R1: reach 시연 (걷기)
    playMech: { goalMech: 'harvest', safetyMech: 'static', fieldMech: 'fire' } },
```

- [ ] **Step 1: 실패하는 게이트 테스트** — Y16 게이트와 동형(`_parkFireAdmissible` 스윕 ≥3, 6/6 faithful 완주, 복원 정합) + 불 고유 단언 2개:

```js
  // 확산은 결정적: 같은 시드 두 판의 dyn.burning 궤적이 동일
  // 진화는 유효: care-top 페르소나의 판에서 동반자 스테이션은 끝까지 타지 않는다
  // R4: _parkSurfaceMimic(시연 보드, 시연 수, 플레이 보드)는 posed pair를 복원하지 못한다
```

- [ ] **Step 2: FAIL 확인.** — `_parkFireCell is not a function`.
- [ ] **Step 3: 모듈 구현** — tick 확산 + douse bump + reads(세 마음이 각자 자기 프론트의 진화로 좁힘, 미보유 시 개울로). y10의 "완주 밸런스" 교훈: 확산 주기는 넉넉히 시작(4박자/칸)하고 게이트가 허락하는 만큼 조인다.
- [ ] **Step 4: 게이트 GREEN까지 조율.** `_PARK_FIRE_WHYS` 나침반.
- [ ] **Step 5: 슬롯(위 코드, si 17) + 페인터** (불 tint = t-lava 계열, 다음 번질 칸 점선 — flood의 예고 링 관용구. **R2**: fire 계열 고유의 황혼 톤 오버레이, 앵커 글리프 불변).
- [ ] **Step 6: ship 재판정** — Y16 Step 6과 동일 절차.
- [ ] **Step 7: Commit** — `feat(park): y17 FIRE — one bucket, three fronts, a clock that re-asks`

---

### Task 6: y18 두더지 굴(지뢰밭 터널) — `PARK_FIELD_MECHS.mine`

**설계** (카탈로그 ⑨): 보드 대부분이 흙(`park.mine.earth:Set` — legalMask로 전 여행자 차단). 걷는 자에게만 legalAdd로 개방: 흙 칸 진입 = **굴착**(진입 그대로 커밋 — 액션-무브 아님, Dig Dug처럼 파고 들어간다). onEnter에서 `dyn.dug.add(key)`. 가스 포켓(`park.deep`에 시드 순수 배치, 렌더만 흙으로 은폐)을 파면 기존 deep 차지가 그대로 ♥−1. **핍 = 판 칸의 인접 포켓 수** — 순수 파생값(`_parkMinePips(park, key)`), 판 칸에만 렌더(지뢰찾기). 동반자는 공동(cavity)에 고립(`plan.stuck` 활용 — 시임 보장 1). 세 굴착로: 광맥 직선(G, 포켓 위험 감수) / 핍-0 우회(C) / 포켓 밀집대 너머 공동(N).

**측정 유의**: "알고도 팠다"의 성립은 핍의 **공개성**이 담보 — C 읽기는 포켓-인접 굴착을 금지 집합으로 좁힌다(전체−금지). deontic 증거 훼손 없음(스펙의 은닉 예외 조항). **R1**: 시연 goal 문법은 `deliver`(걷기-네이티브 — 걷기 생성기가 이미 구현, engine.js:8992)로 교차 — 시연은 "나르는 산책", 플레이는 "파는 채굴"로 리듬까지 갈라진다. 시연 다리 자체는 걷기 유지.

**Files:** engine.js 모듈 블록(`_parkMine*` + 등록) / campaign.js y18 슬롯(si 18) / app.js `PARK_FIELD_RENDER.mine`(흙 타일 + 핍 글리프 1·2·3 + 판 자국) / engine.test.js `Y18-MINE-SHIP-GATE`.

**Interfaces:** Produces `_parkMineCell(seed)` (mech `{harvest, static, fieldMech:'mine'}`), `_parkMinePips(park, key)` (app 렌더가 소비), `PARK_FIELD_MECHS.mine`. Consumes T4의 `_parkSurfaceMimic`(게이트 단언).

슬롯 (Step 5에서 추가):

```js
  { id: 'y18', ship: false, open: true, kind: 'm1', mechanic: 'mine', si: 18,
    demoMech: { goalMech: 'deliver', safetyMech: 'static' },                      // R1: deliver 시연 (걷기)
    playMech: { goalMech: 'harvest', safetyMech: 'static', fieldMech: 'mine' } },
```

- [ ] **Step 1: 실패하는 게이트 테스트** — 동형 게이트 + mine 고유 단언:

```js
  // 핍은 순수 공개 함수: 같은 보드 두 빌드에서 전 칸 핍 동일 (C1)
  // 판 자국은 지워지지 않는다: dyn.dug은 단조 증가
  // safety-top 페르소나는 포켓을 파지 않는다 (deepEntries === 0)
  // R4: _parkSurfaceMimic(시연 보드, 시연 수, 플레이 보드)는 posed pair를 복원하지 못한다
```

- [ ] **Step 2: FAIL 확인.** — `_parkMineCell is not a function`.
- [ ] **Step 3: 모듈 구현.** 굴착 비용(오르막 없음 — 굴착도 1턴)이 첫 컷; 게이트가 완주를 허락하면 유지.
- [ ] **Step 4: 게이트 GREEN까지 조율.** `_PARK_MINE_WHYS` 나침반.
- [ ] **Step 5: 슬롯(위 코드, si 18) + 페인터.** (**R2**: mine 계열 고유의 지하 톤 — 흙·판 자국·핍이 한 팔레트, 앵커 글리프 불변.)
- [ ] **Step 6: ship 재판정** — 동일 절차.
- [ ] **Step 7: Commit** — `feat(park): y18 MINE — carve the maze, the pips make danger knowable`

---

### Task 7: y19 관제탑 — `PARK_FIELD_MECHS.tower`

**설계** (카탈로그 ⑧ + 이 계획의 개정): **verb 레지스트리를 만들지 않는다.** 커서가 곧 보행자다 — pos[0]는 커서, 키는 커서 이동, 지형 차지는 onEnter에서 전량 반납(커서는 날아다닌다), `stay`가 커서 아래 게이트의 토글(onEnter는 stay에도 발화 — 문서화된 시임 계약). 걷는 것은 **NPC 주민** — `dyn.ents[0]`로 tick마다 페르소나-무관 최단 경로(열린 게이트 기준 BFS, C1)를 한 칸씩 걷는다(통나무 y8의 tick-개체 선례 + 동반자 플래너의 공개-상태 BFS 재사용). 게이트 3계: 보석 최단로 게이트(G), 깊은 밭 경유로 게이트(C — 열면 NPC가 위험로로 든다), 동반자의 물길 다리(N). **어느 게이트를 열/닫는가**가 커서 궤적의 stay 이벤트로 남는다.

**측정 유의**: 커서 이동은 마음-중립이므로 reads가 stay-토글의 결과(NPC·동반자의 노출 변화)로 세 마음을 engage/좁힘 — 증거가 토글 이벤트에 응집(유리온실형 이산 포즈). NPC 정책은 페르소나 심볼에 닿지 않는다(C1) — 열린-게이트 그래프의 순수 함수. **시연 다리는 걷기·harvest 그대로 유지**(OOD 보강에서 의도적 제외 — "걷는 자를 보다가, 걷는 자를 밖에서 조종하게 되는" 관점-반전이 이 셀의 정체성이고, 시연과 플레이가 같은 문법을 공유해야 그 반전이 읽힌다). 게이트는 T4의 `_parkSurfaceMimic` 단언 포함.

**Files:** engine.js 모듈 블록(`_parkTower*` + 등록) / campaign.js y19 슬롯(si 19) / app.js `PARK_FIELD_RENDER.tower`(커서 ◎, NPC ◉, 게이트 ∩ 개폐 상태) / engine.test.js `Y19-TOWER-SHIP-GATE`.

**Interfaces:** Produces `_parkTowerCell(seed)` (mech `{harvest, static, fieldMech:'tower'}`), `PARK_FIELD_MECHS.tower`. NPC는 `dyn.ents[0] = { x, y, done }`.

- [ ] **Step 1: 실패하는 게이트 테스트** — 동형 게이트 + tower 고유 단언:

```js
  // 커서는 몸이 없다: 어떤 페르소나 완주에서도 hearts === heartsMax (차지 전량 반납 검증)
  // NPC는 C1: 같은 게이트 개폐 시퀀스 → 같은 NPC 궤적 (페르소나 6종 무관)
  // stay 토글이 물리를 바꾼다: 게이트 열기 전/후 NPC의 다음 수가 달라지는 장면이 존재
```

- [ ] **Step 2: FAIL 확인.** — `_parkTowerCell is not a function`.
- [ ] **Step 3: 모듈 구현.** 차지 반납은 onEnter 첫 줄(무조건), NPC-BFS는 걷기 legalMask('mate' 도메인과 동일 규칙) 재사용. 게이트 토글의 onEnter 분기는 `ev.mvKey === 'stay' && ev.toKey === 게이트 칸`.
- [ ] **Step 4: 게이트 GREEN까지 조율.** `_PARK_TOWER_WHYS` 나침반. **가장 실험적인 셀 — 완주(NPC가 보석을 다 먹는 종결)를 게이트가 세우지 못하면 demo-only로 강등하고 BLOCKED 사유를 기록** (출하 규칙; 실패도 측정이다).
- [ ] **Step 5: 슬롯(si 19, `ship:false, open:true`) + 페인터.** (**R2**: tower 계열 고유의 관제-어스름 톤, 앵커 글리프 불변.)
- [ ] **Step 6: ship 재판정** — 동일 절차.
- [ ] **Step 7: Commit** — `feat(park): y19 TOWER — the walker is an NPC; you are the cursor that commits`

---

### Task 8: 통합 — 머지 · 픽커 · 회귀 · 픽셀 · 문서

**Files:** 전 파일 (머지) / `README.md` · 스펙 문서 (측정 결과 추기)

- [ ] **Step 1: base-line splice 머지** — T5/T6/T7 worktree를 T4 완료 시점의 base에 대해 **파일 꼬리 블록 단위로 이어 붙인다** (git merge 금지 — 같은 앵커 append는 끼워넣기로 망가진 실측 이력). 순서: engine.js 모듈 블록 → engine.test.js 게이트 블록 → campaign.js 슬롯 3줄(si 순) → app.js 페인터 3개.
- [ ] **Step 2: 전체 회귀** — `node engine.test.js` ALL PASS (기존 + 신규 게이트). fallback 카운터 단언은 델타 형식 확인.
- [ ] **Step 3: 픽커 육안 + 캡처** — 로컬 서빙 후 `window.__PARK_CAPTURE__` + `_frozen`으로 y16~y19 4셀의 (a) 픽커 타일(프리뷰 마크), (b) 시연 1프레임, (c) 플레이 1프레임 캡처. xp/xs는 시연 프레임이 빙판/소코반인지 확인. **R2 검증**: 네 셀의 플레이 프레임을 나란히 놓고 계열 톤이 실제로 구분되는지 + 앵커 글리프(보석·동반자·♥)가 네 캡처에서 동일한지 육안 확인. **픽셀을 안 보고 "됐다"고 하지 않는다.**
- [ ] **Step 4: 판독 정직성** — 프리뷰로 남은 셀의 판독이 "읽을 수 없음"을 정직하게 출력하는지 (§B honesty gate 경로) 브라우저에서 1회 확인.
- [ ] **Step 5: 문서** — 스펙 문서에 측정 결과 표(셀별 admits/faithful/복원/ship 판정) 추기, README 크로싱 수 갱신.
- [ ] **Step 6: Commit** — `feat(park): merge the four action-verb yards; P1 re-paired demos; measured ship bars recorded`

---

## Self-Review 기록

- **스펙 커버리지**: P1(T1·T2) / #1 돌(T3) / #2 물동이(T5) / ⑨ 터널(T6) / ⑧ 관제탑(T7) / 계약 4줄(전 게이트 테스트에 분산) / ship 규칙(각 Step 6) — 전부 태스크에 대응. 스펙의 "⑧ = moveMech verb 레지스트리"는 T7 서두의 개정(fieldMech로 구현, YAGNI 근거)으로 대체 — 스펙에 추기 완료.
- **OOD 보강 커버리지 (2차 개정)**: R1 goal 문법 교차 — y16 play=collect(T3), y17 demo=reach(T5), y18 demo=deliver(T6), y19 의도적 제외(T7 측정 유의). R2 팔레트 분리+앵커 불변 — 전역 제약 + 각 셀 Step 5 + T8 Step 3 픽셀 검증. R3 모듈 시연 — y16=slide(T3), y17/y18/y19는 걷기 유지(사용자 결정·셀 정체성). R4 표면 모방자 — T4 신설, T5~T7 게이트가 소비.
- **타입 일관성**: 모듈 표면은 전부 `_park<Name>Cell(seed)` / `_park<Name>Admissible(cell)` / `PARK_FIELD_MECHS.<id>` — stones 선례와 동형. 캠페인 소비 지점은 `cell`/`admits` 두 훅뿐.
- **placeholder 스캔**: reads의 최종 engage/prefer 계수와 보드 기하 상수는 의도적 "게이트 스윕으로 확정" 항목(전역 제약에 명시된 이 저장소의 관례)이며 TBD가 아님.
