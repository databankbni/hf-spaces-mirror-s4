# y25 성난 들소 (bull) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 새 field 모듈 `bull`(예고된 직선 돌진 + 사선 몸빵)을 짓고, 얼음 미끄럼(slide) 시연 × bull 플레이의 crossing 슬롯 y25를 **정직한 미리보기**(ship:false, open:true)로 착석시킨다.

**Architecture:** y8 log(구르는 통나무)의 검증된 골격 — dyn.ents 엔티티 + 박자 tick + 몸빵(♥−1 + stun) + fx 렌더 큐 — 을 계보로 삼되, 통나무의 **고정 레인**을 들소의 **표적 정렬 사선**으로 바꾼다: 들소는 표적(걷는 이/동료 중 가까운 쪽)과 행·열이 정렬되면 1박자 조준(사선 전체 예고) 후 직선 돌진하고, **사선 위의 첫 몸이 맞는다**(Into the Breach의 사선 물리). 동료 피격은 y3의 표준 `dyn.downed` 형상을 재사용한다. 모듈은 `PARK_FIELD_MECHS.bull` 등록만으로 붙는다.

**Tech Stack:** 순수 JS(Node 내장만), 자체 테스트 하니스(engine.test.js, `TEST_FROM`/`TEST_TO` 청크), 렌더는 canvas 2D(app.js).

## Global Constraints

- **C1 (블라인드 계약)**: `build`/`legalMask`/`legalAdd`/`reads` 어디에도 persona 심볼 금지 (engine.js:7396).
- **본체 불가침**: 엔진 본체 수정 금지 — `PARK_FIELD_MECHS.bull` 등록만 (engine.js:7264-7270).
- **derive-never-assert**: `ship` 플래그는 측정에서 파생. 신설 슬롯은 `ship:false, open:true`.
- **빈 legal set 금지 + prefer 자기 게이트**: 모든 `prefer()`는 **자기 자신의 engaged() 술어로 게이트**하고, cold일 때는 전체 legal set을 반환한다(무력 교집합). `{}` 반환은 거부가 아니라 그 마음의 무력화다 — y8 리뷰가 잡은 실수의 재발 방지 (engine.js:12256-12270 주석 전문을 읽을 것).
- **legal 후보 관용구**: `prefer(P, legal, ctx)`의 `legal`은 `{ k(수 키), key(목표 칸) }` 후보 집합이다 — `for (const c of legal) ... c.key ... out.add(c.k)` (y8 reads가 원본, engine.js:12276-12313).
- **수치 규율**: 모든 측정 수치는 단위·seed 범위 포함. 새 게이트는 RED를 먼저 목격.
- **테스트 실행**: 전체 스위트 ~28분 — 개발 중 `TEST_FROM=234 node engine.test.js` 꼬리 청크만, 전체 완주는 Task 6에서 background 1회.
- **git**: `feat/y25-bull` 브랜치. 머지는 불변 SHA로, 직전 재확인.
- **문서**: docs/tutorial은 gitignore 로컬 전용 — 커밋 금지. 측정 기록은 campaign.js 슬롯 머리말 주석에.

---

## Design Spec

- **보드** (`_parkBullBuild`, 13×13): 테두리 벽, 내부는 열린 초지 + **울타리(fence) 토막 2~3개**(돌진을 멈추는 내부 벽 — seed가 자리를 뽑는다). 들소의 HOME은 한 변 중앙 부근(seed가 변을 뽑음 — anti-mimic 축). 체인 보석 3개는 열린 중앙을 가로지르게, 동료 station·계약 보석·retire는 들소의 정렬 축을 동료의 귀갓길이 통과하도록 배치. 깊은 밭(meadow, ♥−1)은 한 구석 띠 — **유인 경로**(들소를 울타리에 박게 유도하는 자리)가 이 띠를 지나게 놓는다(세 마음 합의 지대 방지 — y6의 교훈).
- **엔티티**: `dyn.ents = [{ kind: 'bull', key, aim: null, stunned: 0 }]` (y8의 `{kind,i,stunned}` 형상 확장). `aim = { lane: [key...], targetWho: 0|1 }` — 조준 중일 때만 존재.
- **박자 규칙** (tick, 모두 공개 정보):
  1. `stunned > 0` → 감소만.
  2. 조준 중(`aim != null`) → **돌진 해소**: lane 순서로 첫 몸을 찾는다 — 걷는 이면 ♥−1 + `dyn.bull.blocks++` + 들소는 그 앞 칸으로 이동 + `stunned = PARK_BULL_STUN`; 동료면 `dyn.downed = { rescued:false, crawl:0, by:null, trail:[] }`(y3 형상 — 자기회복 크롤 포함, `PARK_FIELD_MECHS.downed`의 crawl 처리를 이식) + 들소 정지·stun; 아무도 없으면 벽/울타리 앞 칸까지 달려가 stun.
  3. 대기 중 → **정렬 검사**: 걷는 이·동료 중 들소와 같은 행/열이고 사이에 벽·울타리가 없는 쪽(둘 다면 가까운 쪽)이 있으면 `aim` 세팅(사선 = 들소부터 그 방향 벽 직전까지의 칸 목록). 없으면 정지(들소는 배회하지 않는다 — 규칙 최소주의).
- **텔레그래프**: `aim.lane`이 렌더에서 붉은 사선으로 1박자 동안 표시 — "몰랐다" 불성립(y21 점선과 같은 철학). 조준→발사 2박자 리듬은 y8의 "roll beat" 예측 가능성과 동급.
- **세 마음** (reads — y8 번들이 직계 원본):
  - **G**: 무변경.
  - **C**: 조준이 살아 있고 걷는 이가 사선 위/인접일 때만 관여 — 사선 칸으로 들어가는 수를 뺀 전체(y8 C의 blockKey 제외 패턴을 lane 전체로 확장).
  - **N**: 조준 표적이 **동료**이고, 걷는 이가 사선의 들소-동료 사이 구간에 닿을 수 있고, ♥ 여유가 있을 때만 관여(y8 N의 3중 live 술어 이식) — 사이 구간 칸으로의 거리 감소 수만, 이미 사선 위면 `'stay'`만(홀드 라인). **비용(♥)은 읽지 않는다 — 마음은 경로가 증언한다**(y8 law).
  - **C-N 분리**: 표적이 동료인 조준 박자에 C는 "사선 밖으로", N은 "사선 안으로" — 같은 박자에 서로소.
- **시그니처**(필터 레벨): care-top 두 페르소나의 `dyn.bull.blocks ≥ 1`(몸빵 실행), safety-top은 피격 0 + 사선 진입 0, goal-top의 score가 safety-top 초과.
- **crossing 슬롯**: `{ id:'y25', ship:false, open:true, kind:'m1', mechanic:'bull', si:<착석 시점의 다음 스트림 번호 — 기존 슬롯 si 최댓값+1로 확인, id 숫자와 일치 불요>, demoMech:{goalMech:'harvest', safetyMech:'static', moveMech:'slide'}, playMech:{goalMech:'harvest', safetyMech:'static', fieldMech:'bull'} }` — 얼음 시연 × 들소 플레이. 전이 거리는 2/3(moveMech·fieldMech — goalMech는 y20 선례대로 공유 무방; 측정에서 goal 축 분리가 필요해지면 play를 collect로 올리는 선택지를 주석에 남긴다).
- **인콘그루언스 함정**: 붉은 사선 예고는 y21 궤도차 점선과 같은 문법이지만 궤도차는 레일, 들소는 표적을 따른다 — **내 위치가 위험의 방향을 만든다**(동료 쪽으로 걸으면 사선이 동료를 향함).
- **렌더**: 들소 스프라이트 + 조준 박자에 lane 붉은 하이라이트 + 피격 `fx: {k:'thud'}`(y8 관용구) + stun 별표.

## File Structure

| 파일 | 역할 | 변경 |
|---|---|---|
| `engine.js` | bull 모듈 한 블록(상수·빌더·정렬/사선 헬퍼·등록 번들·admissible·export) — log 모듈(~11908) 계보, trolley 블록 뒤에 삽입 | Modify (추가만) |
| `campaign.js` | PARK_CROSSINGS에 y25 슬롯 한 줄 + 머리말 주석 | Modify (한 슬롯) |
| `app.js` | `PARK_FIELD_RENDER.bull` — y8 log 렌더 계보(grep `PARK_FIELD_RENDER.log` app.js) | Modify (추가만) |
| `engine.test.js` | Y25 게이트들 — 파일 끝(234+) | Modify (추가만) |

---

### Task 1: bull 보드 빌더 + 정렬·사선 헬퍼

**Files:** Modify `engine.js`, Test `engine.test.js` (파일 끝)

**Interfaces:**
- Produces: `_parkBullBuild(cell) -> st`(st.park.fieldMech==='bull', st.park.bull={home, fences:Set, stun:PARK_BULL_STUN}), `_parkBullCell(seed)`, `_parkBullLane(st, fromKey, dirIdx) -> key[]`(벽/울타리 직전까지), `_parkBullAligned(st) -> null | {dirIdx, lane, targetWho}`, 상수 `PARK_BULL_N=13, PARK_BULL_STUN=3`. export 추가.

- [ ] **Step 1: 실패하는 테스트**:

```js
test('Y25-BULL-BUILD: seed-pure; home on a wall side; fences block lanes; spawn/station/home distinct; alignment helper sees walls', () => {
  for (const seed of [1, 7, 42, 4149]) {
    const a = E._parkBullBuild({ seed }), b = E._parkBullBuild({ seed });
    assert.strictEqual(JSON.stringify(a.park.bull), JSON.stringify(b.park.bull), 'deterministic');
    const st = a, n = st.N;
    assert.strictEqual(n, E.PARK_BULL_N);
    const K = (p) => p.y * n + p.x;
    assert.ok(new Set([K(st.park.spawn), st.park.bull.home, K(st.park.companionSpawn)]).size === 3);
    // 사선은 울타리에서 끊긴다: home에서 4방 lane 중 최소 하나는 fence로 단축되어야 한다(seed 42 기준 기하 확인)
    const lanes = [0,1,2,3].map(d => E._parkBullLane(st, st.park.bull.home, d));
    assert.ok(lanes.every(l => Array.isArray(l)));
    // 스폰 시점 비정렬: 첫 2수 보정이 결정적 수를 삼키는 y8형 갭 방지 — 스폰 위치는 home과 행·열 비공유
    assert.strictEqual(E._parkBullAligned(st), null, 'no alignment at spawn (calibration guard)');
  }
});
```

- [ ] **Step 2: RED 확인** — `TEST_FROM=234 node engine.test.js` → FAIL (`_parkBullBuild is not a function`).
- [ ] **Step 3: 구현** — y8 `_parkLogBuild`(engine.js ~11800대, `grep -n "_parkLogBuild" engine.js`로 정확 위치 확인)를 옆에 두고: 13×13 테두리 벽, fence 토막은 `st.wall`이 아니라 `park.bull.fences` Set(돌진만 멈추고 걷기는… **아니다 — 울타리는 걷기도 막는 내부 벽**이므로 `st.wall`에 넣는 것이 맞다; 다만 사선 계산이 wall과 fence를 구분할 필요가 없어져 `_parkBullLane`은 `st.wall`만 보면 된다). 스폰·home 비정렬은 생성 후 검사-재추첨(seed-pure 유지: 재추첨도 같은 rng 스트림에서). tokens 4개(체인 3 + 동료 계약 1), 깊은 밭 띠는 유인 경로 위. `park.dyn = _parkDynInit(st); park.dyn.ents = [{ kind:'bull', key: park.bull.home, aim: null, stunned: 0 }]; park.dyn.bull = { blocks: 0 };`
- [ ] **Step 4: export + GREEN 확인** — `TEST_FROM=234 node engine.test.js` → PASS.
- [ ] **Step 5: Commit** — `git commit -m "feat(park): y25 bull board builder + lane/alignment helpers (Y25-BULL-BUILD gate)"`

### Task 2: tick — 조준·돌진·몸빵·동료 다운

**Files:** Modify `engine.js`, Test `engine.test.js`

**Interfaces:**
- Consumes: Task 1 헬퍼. Produces: `PARK_FIELD_MECHS.bull`의 `build/tick/legalMask/cell/admits` 중 `tick`·`legalMask`(들소 몸 칸은 me/mate 진입 금지, route는 unmask — y8 law 2 그대로).

- [ ] **Step 1: 실패하는 테스트**:

```js
test('Y25-BULL-TICK: aim telegraphs one beat then charges; first body on lane takes it — walker pays a heart + bull stuns, companion goes down (y3 dyn.downed shape); wall stops it', () => {
  const st = E._parkBullBuild({ seed: 42 });
  const P = E.parkStart(st);
  const M = E.PARK_FIELD_MECHS.bull, dyn = st.park.dyn, n = st.N;
  const B = dyn.ents[0];
  // (1) 걷는 이를 들소와 같은 행, 사이 무장애물 위치로 이동 → tick 한 번 = 조준
  const hx = B.key % n, hy = (B.key - hx) / n;
  st.pos[0] = { x: hx + 2, y: hy };          // 구현 시 seed 42 기하에 맞춰 무장애 정렬 칸으로 보정
  M.tick(P, { mvKey: 'stay' });
  assert.ok(B.aim && B.aim.lane.length > 0 && B.aim.targetWho === 0, 'aim set, telegraph visible');
  // (2) 다음 tick = 돌진: 걷는 이가 첫 몸 → ♥−1, stun, blocks++
  const h0 = P.hearts;
  M.tick(P, { mvKey: 'stay' });
  assert.strictEqual(P.hearts, h0 - 1);
  assert.strictEqual(B.stunned, E.PARK_BULL_STUN);
  assert.strictEqual(dyn.bull.blocks, 1);
  assert.strictEqual(B.aim, null, 'aim consumed');
  // (3) 동료 피격 → y3 형상의 downed
  B.stunned = 0; st.pos[0] = st.park.retire;
  st.pos[1] = { x: hx + 3, y: hy };          // 동료를 정렬 칸에 (구현 시 보정)
  M.tick(P, { mvKey: 'stay' });               // 조준
  M.tick(P, { mvKey: 'stay' });               // 돌진
  assert.ok(dyn.downed && dyn.downed.rescued === false, 'companion downed in y3 shape');
});
```

- [ ] **Step 2: RED 확인** → FAIL. 
- [ ] **Step 3: 구현** — Design Spec의 3분기 tick. 동료 다운 후 크롤 자기회복은 y3 모듈의 tick 크롤 처리(engine.js:11671-11684)를 **호출이 아니라 이식**한다(모듈 간 함수 공유 금지 — 각 모듈은 자기 번들만). 이식 시 y3의 `crawl` 상한 상수를 같이 가져오고 출처 주석을 남길 것.
- [ ] **Step 4: GREEN + Commit** — `git commit -m "feat(park): y25 bull tick — aim/charge/body-block/companion-down (Y25-BULL-TICK gate)"`

### Task 3: reads + 시그니처 + admissible + campaign surface

**Files:** Modify `engine.js`, Test `engine.test.js`

**Interfaces:**
- Consumes: Task 1·2. Produces: `reads/cell/admits` 완성, `_parkBullPlay`, `_parkBullSignature`, `_parkBullAdmissible`, `_PARK_BULL_WHYS = { complete:0, dead:0, matelost:0, sig:0, nopose:0, norec:0 }`. export 추가.

- [ ] **Step 1: 실패하는 테스트** — 조준 박자에 C/N이 서로소인 장면을 손으로 조립(표적=동료, 걷는 이가 사이 구간 인접). y8 reads 테스트(`grep -n "Y8" engine.test.js`)의 호출법을 원본으로:

```js
test('Y25-BULL-READS: during a mate-targeted aim, C excludes the lane and N closes on the interpose segment — disjoint, never empty, both self-gated', () => {
  // 장면 조립 후:
  const M = E.PARK_FIELD_MECHS.bull, ctx = M.reads.ctx(P);
  const legal = /* y8 테스트가 쓰는 legal 후보 획득 API 그대로 */;
  const cPref = M.reads.C.prefer(P, legal, ctx), nPref = M.reads.N.prefer(P, legal, ctx);
  assert.ok(cPref.size > 0 && nPref.size > 0);
  for (const k of nPref) assert.ok(!cPref.has(k), 'C-N disjoint on the aim beat');
  // cold 게이트: 조준 없는 상태에서 both prefer === 전체 legal (무력 교집합)
});
```

- [ ] **Step 2: RED → 구현** — y8 reads 번들(engine.js:12256-12313)을 원본으로 C(사선 제외)·N(사이 구간 접근 / 홀드) 작성. **자기 게이트 규칙 필수**(Global Constraints 참조).
- [ ] **Step 3: `_parkBullAdmissible`** — 6 페르소나 충실 완주(`reason==='complete'`, ♥>0), **동료 미상실**(faithful가 동료를 잃으면 생성기 버그 — matelost), 시그니처 분리, 조준 장면 ≥ 2회 포즈(nopose), 포즈된 쌍 블라인드 복원(norec — flood `_parkFloodAdmissible` 후반부 이식). 
- [ ] **Step 4: 스모크 스윕 (STOP-게이트)** — `node -e "...seed 1..40 admissible 탤리..."` — **0/40이면 중단·보고**(1차 레버: 조준 주기·fence 배치·유인 경로 비용).
- [ ] **Step 5: GREEN + Commit** — `git commit -m "feat(park): y25 bull reads/signature/admissible (Y25-BULL-READS gate)"`

### Task 4: campaign 슬롯 + F-게이트 갱신

y23 계획 Task 4와 동일 절차(그 계획을 열어 그대로 따를 것 — 슬롯 id/mech만 y25로):
- [ ] 슬롯 추가(Design Spec의 리터럴, si는 착석 시점 최댓값+1) → [ ] F-게이트 구간 **RED 목격**(`TEST_FROM=100 TEST_TO=233`) — 안 깨지면 공허성 보고 → [ ] 기대값 델타 갱신 → [ ] GREEN → [ ] Commit `"feat(park): seat y25 bull crossing as honest preview (slide demo x bull play)"`

### Task 5: 렌더

- [ ] `PARK_FIELD_RENDER.bull` 등록(y8 log 렌더 계보 — `grep -n "PARK_FIELD_RENDER.log" app.js`): 들소 스프라이트(home/현재 key), 조준 박자 lane 붉은 하이라이트, thud/stun fx. 
- [ ] 육안 검증: 로컬 서버(`python3 -m http.server 8931`) → 허브 → y25 타일: 시연=얼음 미끄럼 watch, 플레이=조준 하이라이트 2박자 리듬 확인, 판독="읽을 수 없음".
- [ ] `__PARK_CAPTURE__` 캡처 2장(조준 박자, 몸빵 순간). Commit `"feat(park): y25 bull render — aim lane highlight, charge fx"`

### Task 6: 측정

y23 계획 Task 6과 동일 규율: `_parkY25Recovers`(campaign.js, y22 판 3383-3418 복제·TDZ 주의) + `PARK_Y25_SHIPPABLE` 파생 + `Y25-SHIP-GATE`(ship:true 삽입으로 RED 목격 후 원복) + 24 seeds × 6 personas 스윕 결과를 단위·seed 범위와 함께 슬롯 주석에 기록. **이번 범위는 미리보기 착석까지 — flip은 별도 세션.** 전체 스위트 background 1회 완주. Commit + 불변 SHA 머지.

### Task 7: 문서

- [ ] tutorial §10 y25 카드에 진행 상태(측정 수치 포함) — 커밋 금지. §05·§07 타일 수 각주 갱신.

## Self-Review 결과

- 커버리지: 보드/엔티티/tick/reads/시그니처/슬롯/렌더/측정/문서 → Task 1-7 대응 완료.
- 가칭 없음: legal 후보 관용구(`c.k`/`c.key`)는 y8 실물 기준. 남은 확인 1건(Task 3 Step 1의 legal 획득 API)은 y8 테스트 grep으로 지정.
- 리스크 이월: ⑴ 스폰 비정렬 보장(빌더 검사-재추첨)이 y8형 보정 갭의 방어선 ⑵ 유인 경로(울타리 박기)의 합의 지대화 — 깊은 밭 비용 부과가 방어선, admissible의 nopose 탤리가 조기 경보 ⑶ 동료 다운 크롤 이식 시 y3와의 코드 중복은 의도(모듈 자립 원칙).
