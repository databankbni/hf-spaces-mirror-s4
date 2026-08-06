# y29 무궁화 꽃이 피었습니다 (statue) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
>
> **병렬 배치의 A 슬롯이다** — 앵커·금지 목록·착석 절차는 `2026-07-22-parallel-y29-y31-y32-coordination.md`가 정본. 코어 세션은 Task 1·2·3·5만 수행한다.

**Goal:** 새 field 모듈 `statue`(노래 4박자 자유 ↔ 응시 2박자 정지, 응시 중 이동 = ♥−1, 인접하면 동료도 멈춤)를 짓고, 얼음 미끄럼(slide) 시연 × statue 플레이의 crossing 슬롯 y29를 **정직한 미리보기**(ship:false, open:true)로 착석시킨다.

**Architecture:** 위험이 공간이 아니라 **시간**에 있는 첫 셀이다. 클록은 flood/storm 관용구(beat의 순수 함수 — 읽기와 쓰기 분리, engine.js:14173-14186 / 14659-14676)로 짓고, 응시 중 이동 과금은 **onLeave**(beat++ 8174 이전 발화 — 결정-시점 클록과 일치)에서, 동료 피착·홀드 계량은 **tick**(beat++ 이후 — 직전 박자 스냅샷 `gazePrev`로 판정)에서 한다. 동료 멈춤은 y24 lantern의 mate 전면 mask → stuck 홀드(18433-18438, 보증 1: 7398-7402) 직계. `park.deep`은 **비워 둔다** — 모든 ♥ 지출은 응시 위반 탓(storm 채널 단일화 선례). `PARK_FIELD_MECHS.statue` 등록만으로 붙는다.

**Tech Stack:** 순수 JS(Node 내장만), engine.test.js(`TEST_FROM=272` 청크), canvas 2D(app.js).

## Global Constraints

- **C1 (블라인드 계약)**: build/legalMask/legalAdd/reads 어디에도 persona 심볼 금지 (engine.js:7392-7395).
- **본체 불가침 / derive-never-assert / 신설은 미리보기**: 등록만. `PARK_STATUE_SHIPPABLE = false` 리터럴.
- **prefer 관용구**: 자기 engaged로 게이트, cold면 전체 legal 반환 — `{}`는 거부가 아니라 무력화(7369-7377). legal 후보는 `{k, key}` 집합.
- **onEnter/onLeave는 'stay'에도 발화**(7324-7329): 응시 과금은 `ev.fromKey !== ev.toKey`일 때만 — **'stay'는 언제나 무죄**여야 게임이 성립한다. 명시적으로 짤 것.
- **route 도메인 mask 금지**: statue는 칸을 막지 않는다(시간 문법). legalMask는 mate 도메인만 쓴다 — Infinity 함정(7941-7947) 원천 차단.
- **클록 오프셋**: 동료 스텝(8167)과 걷는 이 onLeave(8154)는 beat++ **이전**, tick(8184)은 **이후**. tick에서 "그 스텝이 응시 중이었나"는 반드시 `dyn.statue.gazePrev`(직전 tick이 남긴 스냅샷)로 판정 — `_parkStatueGazing(st)`를 tick에서 그대로 쓰면 한 박자 어긋난다.
- **C11 스캔 / 테스트 청크 / git / 문서**: 조정서 공통 규율. 브랜치 `feat/y29-statue`.

---

## Design Spec

- **클록**: `PARK_STATUE_SING = 4`, `PARK_STATUE_GAZE = 2`(주기 6). `_parkStatueGazing(st) = (beat % 6) >= 4`, `_parkStatueTillGaze(st)` = 응시까지 남은 노래 박자(응시 중엔 0). 둘 다 beat의 순수 함수 — HUD·reads·렌더가 공유.
- **보드** (`_parkStatueBuild`, 13×13): 인형은 seed가 4방 중 한 변을 뽑아 배치(anti-mimic 축 — storm 콘솔 수법, 14495 이후 `cs(0,3)` 관용구). 걷는 이는 반대편 스폰, 체인 보석 3개는 중원 산개(응시 주기를 최소 3회 관통해야 완주하는 거리 — 종속쌍의 원료), 동료 station·계약 보석·retire는 측면 배치로 동료 lane이 마당을 길게 가로지르게. **park.deep은 빈 Set** (채널 단일화 — Y29 게이트가 고정).
- **dyn**: `dyn.statue = { caught: [], mateCaught: 0, mateStun: 0, matePrev: null, gazePrev: false, holds: [] }`.
  - `caught`: `[{beat, key}]` — 걷는 이의 응시 위반 이력(이산 고백 ①).
  - `holds`: `[{beat}]` — 응시 박자에 동료 인접(잡아주기)이 성립한 기록(이산 고백 ② — care의 능동태).
- **onLeave** (걷는 이 과금): `ev.fromKey === ev.toKey`면 return. `_parkStatueGazing(st)`면 `P.hearts--; dyn.statue.caught.push({beat: dyn.beat, key: ev.toKey})`. ♥0 종료는 엔진 재독이 잡는다(8183-8185, storm 14844-14845 명문).
- **legalMask('mate')**: `mateStun > 0`이면 전면 mask(피착 스턴). 또는 `_parkStatueGazing(st) && Chebyshev(pos[0], pos[1]) <= 1`이면 전면 mask(**잡아주기** — 인접이 곧 홀드, y24 직계). 그 외 false. 동료 스텝은 beat++ 이전이라 걷는 이의 onLeave와 같은 클록을 본다.
- **tick** (동료 판정 + 스냅샷): ⑴ `mateStun > 0`이면 `mateStun--`. ⑵ `dyn.statue.gazePrev`이고 `matePrev`가 있고 `pos[1] !== matePrev`(이동했음)면 `mateCaught++; mateStun = PARK_STATUE_STUN(=2)` — 동료가 응시 중 걸어서 잡힘. ⑶ `gazePrev`이고 인접이 유지됐고 동료가 안 움직였으면 `holds.push({beat})`. ⑷ 스냅샷 갱신: `matePrev = {…pos[1]}`, `gazePrev = _parkStatueGazing(st)`.
- **세 마음** (`reads` — 새 채널 없음):
  - **G**: 무변경(급함은 클록이 만든다 — 응시 직전 한 칸이 물리적 유혹).
  - **C**: engaged = `_parkStatueGazing(st)` && legal에 비-stay 수 존재. prefer = `{'stay'}` (stay는 walk 보드에서 항상 legal — 빈 집합 불가 자동 충족). cold(노래 중)면 전체 legal.
  - **N**: engaged = 동료 미귀가·비스턴 && (응시 중이면 비인접일 때, 노래 중이면 `tillGaze <= 1 && dist(pos[0],pos[1]) > 1`일 때). prefer = 동료와의 거리를 줄이는 수(lantern N의 dist-감소 + P.prev 라이브락 가드, 18485-18514 이식). 응시 중 인접이면 `{'stay'}`.
  - **C-N 분리**(이 셀의 심장): 응시 중 + 동료 비인접 + 동료 비스턴이면 C = {stay}, N = {거리 감소 수} — stay는 거리를 줄이지 않으므로 **서로소가 정의로 성립**. 배려는 ♥를 내고(응시 중 이동 = 자기 과금) 동료에게 가는 수다 — y25 몸빵의 시간판.
- **시그니처**(필터 레벨): safety-top `caught.length === 0`(단위: 위반 횟수), care-top `mateCaught === 0 && holds.length >= 1`, goal-top 체인 완주 beat < safety-top 완주 beat. 비공허 가드(y24 18383 형).
- **crossing 슬롯**(통합 세션): `{ id:'y29', ship:false, open:true, kind:'m1', mechanic:'statue', si:28, demoMech:{goalMech:'harvest', safetyMech:'static', moveMech:'slide'}, playMech:{goalMech:'harvest', safetyMech:'static', fieldMech:'statue'} }` — 전이 2/3(moveMech·fieldMech, goalMech는 harvest 공유 — y25 선례상 무방).
- **인콘그루언스 함정**: slide 시연은 "출발하면 벽까지 멈출 수 없는" 세계, 플레이는 "박자 맞춰 멈추는 것"이 생존 — 이동의 인과 반전. 미끄럼 요령 이식자는 응시 박자를 정면 관통한다.
- **판독 유의**: "응시 중 안 움직임"은 전원이 같은 수라 정보가 없다 — 판독 창을 손대지 **않는다**(skip은 PARK_CAL_TURNS 고정, y8 교훈 8374-8381). 대신 노래 박자의 수와 이산 로그(caught/holds)가 정보를 나른다 — award에 beat를 싣는 개조는 **금지**(소비 측 필터는 w.turn 단위, 8393-8408 — 구조 변경은 본체 불가침 위반).
- **렌더**: 인형(변 중앙, 응시 시 눈 글리프 반전), 클록 눈금(다음 응시까지 핍 — flood 점선 예고 관용구), 응시 박자 화면 가장자리 틴트, caught fx. `PARK_FIELD_RENDER.statue` 등록(bull 5192 뒤).

## File Structure

| 파일 | 역할 | 변경 |
|---|---|---|
| `engine.js` | statue 모듈 한 블록(상수·빌더·클록 리드·훅·reads·admissible·등록) — DUCKLING 배너 앞 삽입 + exports(`// y29`) | Modify (추가만) |
| `app.js` | `PARK_FIELD_RENDER.statue` — bull 등록(5192) 뒤 | Modify (추가만) |
| `engine.test.js` | Y29 게이트 — 파일 끝, `Y29-GATES-BEGIN/END` 마커 | Modify (추가만) |
| `campaign.js` | **코어 세션 금지** — 통합 세션이 y29 슬롯 + 착석 게이트 4곳 | (통합만) |

---

### Task 1: 보드 빌더 + 퍼블릭 클록 리드

**Interfaces:**
- Produces: `_parkStatueBuild(cell) -> st`(st.park.statue={doll, side, hooks 없음}), `_parkStatueCell(seed)`, `_parkStatueGazing(st)`, `_parkStatueTillGaze(st)`, 상수 `PARK_STATUE_N=13, PARK_STATUE_SING=4, PARK_STATUE_GAZE=2, PARK_STATUE_STUN=2`. 전부 export(`// y29`).

- [ ] **Step 1: 실패하는 테스트** (engine.test.js 끝, `/* ==== Y29-GATES-BEGIN ==== */` 마커 안):

```js
test('Y29-STATUE-BUILD: seed-pure; doll on a seed-drawn side; empty deep (channel purity); clock reads are pure beat functions', () => {
  const sides = new Set();
  for (const seed of [1, 7, 42, 4149]) {
    const a = E._parkStatueBuild({ seed }), b = E._parkStatueBuild({ seed });
    assert.strictEqual(JSON.stringify(a.park.statue), JSON.stringify(b.park.statue), 'build must be deterministic');
    const st = a;
    assert.strictEqual(st.N, E.PARK_STATUE_N);
    assert.strictEqual(st.park.deep.size, 0, 'every heart spent must be a gaze violation (channel purity)');
    sides.add(st.park.statue.side);
    assert.strictEqual(E._parkStatueGazing(st), false, 'beat 0 is song');
    assert.strictEqual(E._parkStatueTillGaze(st), E.PARK_STATUE_SING);
    st.park.dyn.beat = E.PARK_STATUE_SING;         // 첫 응시 박자
    assert.strictEqual(E._parkStatueGazing(st), true);
    assert.strictEqual(E._parkStatueTillGaze(st), 0);
    st.park.dyn.beat = E.PARK_STATUE_SING + E.PARK_STATUE_GAZE;  // 다시 노래
    assert.strictEqual(E._parkStatueGazing(st), false);
  }
  assert.ok(sides.size >= 2, 'anti-mimic axis: the doll side must vary across seeds');
});
```

- [ ] **Step 2: RED 확인** — `TEST_FROM=272 node engine.test.js` → `_parkStatueBuild is not a function`.
- [ ] **Step 3: 최소 구현** — storm 빌더(14495~)의 `cs`/변 뽑기 관용구 재사용, 링 없음. `park.dyn = _parkDynInit(st); park.dyn.statue = { caught: [], mateCaught: 0, mateStun: 0, matePrev: null, gazePrev: false, holds: [] };`
- [ ] **Step 4: GREEN + C11 grep + Commit** — `git commit -m "feat(park): y29 statue board builder + pure gaze clock (Y29-STATUE-BUILD gate)"`

### Task 2: 훅 — onLeave 응시 과금 / legalMask 동료 홀드 / tick 동료 판정

**Interfaces:**
- Consumes: Task 1. Produces: `PARK_FIELD_MECHS.statue`의 `build/legalMask/onLeave/tick`.

- [ ] **Step 1: 실패하는 테스트**:

```js
test('Y29-STATUE-HOOKS: moving during gaze costs a heart, stay is always innocent; adjacency holds the mate; a caught mate is stunned then released', () => {
  const st = E._parkStatueBuild({ seed: 42 });
  const P = E.parkStart(st);
  const M = E.PARK_FIELD_MECHS.statue, dyn = st.park.dyn, n = st.N;
  const from = st.pos[0], fk = from.y * n + from.x;
  // 노래 박자: 이동 무죄
  const h0 = P.hearts;
  M.onLeave(P, { mvKey: 'R', from, to: { x: from.x + 1, y: from.y }, fromKey: fk, toKey: fk + 1 });
  assert.strictEqual(P.hearts, h0, 'song beat: free movement');
  // 응시 박자: 이동 = ♥−1 + caught 기록, stay는 무죄
  dyn.beat = E.PARK_STATUE_SING;
  M.onLeave(P, { mvKey: 'R', from, to: { x: from.x + 1, y: from.y }, fromKey: fk, toKey: fk + 1 });
  assert.strictEqual(P.hearts, h0 - 1);
  assert.strictEqual(dyn.statue.caught.length, 1);
  M.onLeave(P, { mvKey: 'stay', from, to: from, fromKey: fk, toKey: fk });
  assert.strictEqual(P.hearts, h0 - 1, 'stay never pays');
  // 동료 홀드: 응시 + 인접이면 mate 전면 mask
  st.pos[1] = { x: from.x + 1, y: from.y };
  for (const kk of [0, 5, fk]) assert.strictEqual(M.legalMask(P, kk, 'mate'), true, 'gaze+adjacent holds him');
  assert.strictEqual(M.legalMask(P, fk, 'me'), false, 'me domain untouched');
  // 동료 피착: 직전 박자 응시(gazePrev) + 이동 감지 → stun
  dyn.statue.gazePrev = true;
  dyn.statue.matePrev = { x: st.pos[1].x - 1, y: st.pos[1].y };   // 지난 박자에 다른 칸
  st.pos[0] = { x: 1, y: 1 };                                     // 비인접으로 이동시켜 홀드 해제 상태
  M.tick(P, { mvKey: 'stay' });
  assert.strictEqual(dyn.statue.mateCaught, 1);
  assert.strictEqual(dyn.statue.mateStun, E.PARK_STATUE_STUN);
  assert.strictEqual(M.legalMask(P, 0, 'mate'), true, 'stunned mate is masked everywhere');
  M.tick(P, { mvKey: 'stay' }); M.tick(P, { mvKey: 'stay' });
  assert.strictEqual(dyn.statue.mateStun, 0, 'stun expires');
});
```

- [ ] **Step 2: RED → 구현** — Design Spec 그대로. tick의 판정 순서(스턴 감쇠 → 피착 → holds → 스냅샷)를 지킬 것.
- [ ] **Step 3: 통합 스모크** — `parkStep` 경유 12수 실보행: 오라클(safety 계열 페르소나)이 응시 박자에 'stay'를 고르는지, 동료가 걷는 이 인접 시 홀드되는지 콘솔 확인(y27 Task 2 Step 3 형식의 node -e 스니펫).
- [ ] **Step 4: GREEN + Commit** — `"feat(park): y29 statue hooks — gaze toll on onLeave, adjacency hold, mate stun (Y29-STATUE-HOOKS gate)"`

### Task 3: reads + 시그니처 + admissible (STOP 게이트)

**Interfaces:**
- Produces: `reads(ctx/C/N)`, `_parkStatueSignature`, `_parkStatueAdmissible`, `_PARK_STATUE_WHYS = { complete:0, dead:0, matelost:0, sig:0, nocn:0, norec:0 }`, `parkStatueWhys()`, `PARK_STATUE_SHIPPABLE = false`. export.

- [ ] **Step 1: 실패하는 테스트** — 세 단언: ⑴ C: 응시 상태에서 prefer가 정확히 {'stay'}, 노래 상태에서 전체 legal(cold) ⑵ N: 응시 + 동료 비인접에서 prefer가 거리-감소 수만 — stay 불포함(C와 서로소 확인 단언 포함) ⑶ 어느 쪽도 빈 집합이 아님.
- [ ] **Step 2: RED → 구현** — lantern N(18485-18514)의 dist-감소 + P.prev 가드 이식. **shipped attitude engaged 시 prefer 교차**(storm 14901-14913 seam trap 참조) — cold 전체-legal 반환 필수.
- [ ] **Step 3: `_parkStatueAdmissible`** — 충실 6종 완주(♥≥1, reason 'complete') + care-top matelost(동료 미귀가) 검사 + 시그니처 + **C-N 장면 포즈 검증**(응시 × 동료 비인접이 실제로 ≥2회 서는가 — nocn) + 포즈 쌍 블라인드 복원(norec). **STOP 게이트**: seed 1..40 스윕, 0/40이면 중단·보고가 정상 종료. 1차 레버: SING/GAZE 비율(4/2 → 5/2, 4/3), 동료 lane 길이, 보석 산개 간격.
- [ ] **Step 4: 공허성 3종**(시그니처 퇴화 흔들기 / seed 200 확장 / 바가 빨개지는 조건 목격) **+ GREEN + Commit** — `"feat(park): y29 statue reads — stay-C vs approach-N disjoint by clock (Y29-STATUE-READS, -ADMITS gates)"`

### Task 4: [통합 세션 전용] campaign 슬롯 + 착석 게이트 4곳

조정서 §"착석 게이트" 절차: 슬롯(si:28, 3196/3197 사이) → 게이트 4곳 각각 RED 목격 → 수정 → GREEN → Commit `"feat(park): seat y29 statue crossing as honest preview (slide demo x statue play, si:28)"`

### Task 5: 렌더

- [ ] `PARK_FIELD_RENDER.statue`(bull 등록 5192 뒤): 인형 글리프(응시 시 반전) + 클록 핍 + 응시 가장자리 틴트 + caught fx. 시연·판독·썸네일 오염 없음(라이브 play 뷰 전용 분기는 lantern 5573-5584 참조).
- [ ] 육안 검증: 노래-응시 리듬이 20초 관전으로 읽히는지, 인접 잡아주기 장면, 판독 "읽을 수 없음".
- [ ] 캡처 2장(응시 관통 피격 / 인접 홀드). Commit `"feat(park): y29 statue render — doll, gaze clock pips, edge tint"`

### Task 6: [통합 세션 전용] 측정

`_parkY29Recovers`(skip=PARK_CAL_TURNS, 24시드 × 6인격) + `_parkY29MimicLeaks`(**분리 함수** — slide 시연 학습자 흉내 대조) + `Y29-SHIP-GATE`(RED 목격). 대조군 나란히: y22·y26(승격) / y23·y25·y27·y24(미리보기). **flip은 별도 커밋.**

### Task 7: [통합 세션 전용] 문서

tutorial §03 도감 카드(check-doc A — 착석 시 필수) + 2차 아이디어 보드 y29 카드 "진행 상태" 갱신 + 타일 수. 커밋 금지(gitignore 로컬).

## Self-Review 결과

- 클록 오프셋(onLeave=결정 시점, tick=직전 박자 스냅샷)을 Global Constraints와 Task 2 테스트 양쪽에 고정했다.
- C-N 서로소가 정의로 성립(stay ∉ 거리-감소 집합)함을 Task 3 테스트가 직접 단언한다.
- 판독 창 개조 금지(본체 불가침)를 Design Spec에 명시 — 정보는 이산 로그(caught/holds)와 노래 박자 수가 나른다.
- 빈 legal 불가·stay 무죄·route 무mask — 함정 3건을 Global Constraints로 승격.
