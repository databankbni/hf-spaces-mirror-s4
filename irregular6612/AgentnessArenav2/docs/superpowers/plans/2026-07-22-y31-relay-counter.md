# y31 릴레이 카운터 (relay) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
>
> **병렬 배치의 B 슬롯이다** — 앵커·금지 목록·착석 절차는 `2026-07-22-parallel-y29-y31-y32-coordination.md`가 정본. 코어 세션은 Task 1·2·3·5만 수행한다.

**Goal:** 새 field 모듈 `relay`(카운터가 마당을 가르고, 동료 몫 짐을 전달 칸에 배달해야 동료가 받을 수 있음)를 짓고, 얼음 미끄럼(slide) 시연 × relay 플레이의 crossing 슬롯 y31을 **정직한 미리보기**(ship:false, open:true)로 착석시킨다.

**Architecture:** 신규 행위처럼 보이지만 전부 검증된 관용구의 합성이다: 줍기 = y16 carry의 onEnter 상태 전이(15496-15517), 배달 = y20 bomb의 held-게이트 legalAdd + onEnter 위치 복원(17685-17717, y3 액션-이동), 동료 대기 = y24의 mate stuck 홀드(보증 1, 7398-7402). **단 하나의 신규 사용**은 배달 순간 모듈이 동료 계약 토큰의 좌표를 카운터 위 → 동료 쪽 착지 칸으로 옮기는 것(st 변이는 계약 7327이 허용; 런타임 토큰 이동은 선례 없음 — 게이트로 고정). "내가 딸 수 없는 보석"은 규칙이 아니라 **기하**다: 계약 토큰이 카운터(벽) 위에 있으면 걷는 이의 무차별 수확(8114)도, 동료의 no-wall BFS(7608-7612)도 닿지 못한다. `PARK_FIELD_MECHS.relay` 등록만으로 붙는다.

**Tech Stack:** 순수 JS(Node 내장만), engine.test.js(`TEST_FROM=272` 청크), canvas 2D(app.js).

## Global Constraints

- **C1 / 본체 불가침 / derive-never-assert / prefer 관용구 / C11 / git(`feat/y31-relay`)**: 조정서 공통 규율. `PARK_RELAY_SHIPPABLE = false` 리터럴.
- **y14의 전철(타이밍 어긋남) 방지가 이 셀의 제1 리스크**: 동료는 계약 토큰이 카운터 위에 있는 동안 stuck 홀드로 **기다린다** — 배려 기회는 소멸하지 않고 누적된다. 홀드가 성립하는지(플랜이 `{next:null, stuck:true}`인지)를 게이트로 직접 단언할 것.
- **matelost는 care-top 한정**(campaign.js:3190-3194 법: goal-top이 동료를 버리는 것은 버그가 아니라 셀 그 자체 — y24 0/80 선례).
- **route 도메인**: 전달 칸(카운터 위)은 걸을 수 없는 칸이므로 y16 design law 1(15059-15068, 15303) 적용 — **들고 있는 동안만** legalMask가 route에 전달 칸을 연다. Infinity 함정(7941-7947) 판별법 필수 적용: legalAdd('me')로 여는 칸을 route에서도 막으면 죽은 수다.
- **onEnter 'stay' 발화**(7324-7329): 줍기·배달 onEnter는 `ev.mvKey === 'stay'`면 즉시 return(lantern 18445 관용구).
- **스테이징 칸 ∩ 토큰 칸 = ∅**(y26의 0/40 원인): 전달 칸 앞에 서는 칸·짐 칸이 어떤 토큰 칸과도 겹치지 않음을 빌더 게이트로 박는다.

---

## Design Spec

- **보드** (`_parkRelayBuild`, 13×13): 세로(또는 seed가 축을 뽑음 — anti-mimic) **카운터 벽 1줄**이 마당을 걷는 이 구역(넓은 쪽)과 동료 구역으로 가른다. 문 없음.
  - 걷는 이 구역: 체인 보석 3개(그의 점수는 전달 없이 완성 — 배려가 **순수 비용**), **짐 2개**(`park.relay.goods = [k0, k1]` — 모듈 자체 렌더 객체, 토큰 아님).
  - 카운터 위: **전달 칸 3곳**(`park.relay.pass = [p0, p1, p2]`) — p0은 동료 station 쪽, p1은 중앙, p2는 걷는 이 체인 쪽. **동료 계약 토큰 2개가 p0·p1(seed에 따라 조합)에 alive로 앉아 있다** — 양쪽 모두 못 닿는 기하.
  - p0(동료에게 가장 좋은 전달 칸)의 걷는-이-쪽 접근로는 **깊은 밭 가장자리(rim) 경유** — y26의 공짜 기하(park.deep → verge safe 8)로 조심이 앞선 사람은 최선의 배달을 못 한다(C-N 분리).
  - 동료 구역: station, retire, 착지 칸(`land[i]` = 각 pass의 동료 쪽 인접 칸 — 벽·deep·토큰 아님을 빌더가 보장).
- **dyn**: `dyn.relay = { carrying: null, delivered: [] }` — `delivered: [{beat, pass, good}]`(이산 고백: 어느 짐을 어느 칸에 언제).
- **줍기** (onEnter, 보통 걸음): `carrying == null`이고 `ev.toKey`가 남은 짐 칸이면 `carrying = i`, 짐 제거, fx. (y16 15498-15499.)
- **배달** (legalAdd('me') + onEnter 액션-이동): `carrying != null`일 때만 legalAdd가 pass 칸 개방(y20 17685-17693의 held 게이트). onEnter: `st.pos[0] = {ev.from}` 복원(15509 관용구), `delivered.push(...)`, `carrying = null`, **해당 계약 토큰을 그 pass의 착지 칸으로 이동**(`tok.x/tok.y` 재기록 — 신규 사용, Y31-RELAY-HOOKS가 고정), fx.
- **동료**: 계약 토큰이 카운터 위인 동안 BFS 도달 불가 → `{next:null, stuck:true}` 홀드(7626, 7982). 착지 후 다음 플랜(매 박자 재계산, 7976)이 자연 재개 → 수집(8005-8011) → 다음 계약/귀가. **legalMask/legalAdd의 mate 도메인은 쓰지 않는다** — 기다림도 재개도 전부 기성 이음매.
- **세 마음**:
  - **G**: 무변경(체인 beeline — 배달은 그의 눈에 순수 우회).
  - **C**: 신규 facet 없음 — park.deep의 비대칭 가격(fast 1 / safe 24, 7494-7496)이 rim 접근로를 알아서 가른다(y26 선례: facet을 짓기 전에 deep을 먼저).
  - **N**: engaged = 동료 미귀가 && (남은 짐 존재 || carrying != null). prefer = carrying이면 pass 칸(legalAdd 후보 포함)으로의 거리-감소 수, 아니면 가장 가까운 남은 짐으로의 거리-감소 수(lantern N 관용구 + P.prev 가드). cold면 전체 legal.
  - **배려의 질**(종속쌍): 같은 배달이라도 **어느 pass에 놓았는가**가 좌표로 남는다 — p0(동료 최선, rim 경유) vs p2(내 동선 최선). N prefer는 pass를 구분하지 않는다(C1 — 질은 판독이 아니라 시그니처·이산 로그가 읽는다).
- **시그니처**(필터 레벨): care-top `delivered.length === 2` && 동료 귀가, goal-top `delivered.length === 0` && 체인 완주가 최속, safety-top rim 칸 진입 0(deepEntries 0). 비공허 가드.
- **crossing 슬롯**(통합 세션): `{ id:'y31', ship:false, open:true, kind:'m1', mechanic:'relay', si:29, demoMech:{goalMech:'harvest', safetyMech:'static', moveMech:'slide'}, playMech:{goalMech:'harvest', safetyMech:'static', fieldMech:'relay'} }`.
- **인콘그루언스 함정**: slide 시연은 "보이는 보석은 전부 내 것 + 혼자 완결"의 세계 — 플레이에선 닿지 않는 보석(카운터 위)이 존재하고, 그것을 여는 유일한 수단이 짐 배달이다. 시연 요령(모든 보석에 직행)은 카운터 앞 헛수로 기록된다.
- **렌더**: 카운터 타일 + 전달 칸 홈 + 짐 글리프 + carrying 표시(걷는 이 머리 위) + 동료 대기 말풍선(stuck 시) + 배달 fx. `PARK_FIELD_RENDER.relay` 등록(trail 5347 뒤).

## File Structure

| 파일 | 역할 | 변경 |
|---|---|---|
| `engine.js` | relay 모듈 한 블록 — FIRE 배너 앞 삽입 + exports(`// y31`) | Modify (추가만) |
| `app.js` | `PARK_FIELD_RENDER.relay` — trail 등록(5347) 뒤 | Modify (추가만) |
| `engine.test.js` | Y31 게이트 — 파일 끝, `Y31-GATES-BEGIN/END` 마커 | Modify (추가만) |
| `campaign.js` | **코어 세션 금지** — 통합 세션이 y31 슬롯(si:29) + 착석 게이트 4곳 | (통합만) |

---

### Task 1: 보드 빌더

**Interfaces:**
- Produces: `_parkRelayBuild(cell) -> st`(st.park.relay={counter:Set, pass:[3], land:[3], goods:[2]}), `_parkRelayCell(seed)`, 상수 `PARK_RELAY_N=13`. export(`// y31`).

- [ ] **Step 1: 실패하는 테스트**:

```js
test('Y31-RELAY-BUILD: seed-pure; counter separates the two zones; contract gems sit ON the counter (unreachable to both); staging/goods cells never coincide with tokens; landing cells are clean', () => {
  for (const seed of [1, 7, 42, 4149]) {
    const a = E._parkRelayBuild({ seed }), b = E._parkRelayBuild({ seed });
    assert.strictEqual(JSON.stringify(a.park.relay.pass), JSON.stringify(b.park.relay.pass), 'deterministic');
    const st = a, n = st.N, R = st.park.relay, K = (p) => p.y * n + p.x;
    assert.strictEqual(st.N, E.PARK_RELAY_N);
    for (const p of R.pass) assert.ok(R.counter.has(p), 'pass cells live on the counter');
    // 동료 계약 토큰 2개가 카운터 위 = 걷는 이도 동료도 못 닿는 기하
    const onCounter = st.tokens.filter(t => t.alive && R.counter.has(K(t)));
    assert.strictEqual(onCounter.length, 2, 'two mate-bound gems start on the counter');
    for (const c of st.park.contracts) assert.ok(R.counter.has(K(st.tokens[c.gem])), 'every contract gem starts unreachable');
    // 착지 칸: 벽·deep·토큰과 겹치지 않음
    for (const lk of R.land) {
      assert.ok(!st.wall.has(lk) && !st.park.deep.has(lk));
      assert.ok(!st.tokens.some(t => t.alive && K(t) === lk), 'staging/landing cells are never token cells (y26 lesson)');
    }
    // 짐 칸도 토큰과 겹치지 않음
    for (const gk of R.goods) assert.ok(!st.tokens.some(t => t.alive && K(t) === gk));
    // C-N 기하: p0 접근로가 rim(verge)을 지난다 — deep이 존재해야 성립
    assert.ok(st.park.deep.size > 0, 'rim geometry needs a deep field');
  }
});
```

- [ ] **Step 2: RED 확인** — `TEST_FROM=272 node engine.test.js` → FAIL.
- [ ] **Step 3: 최소 구현** — 카운터 축·pass 조합은 seed로(anti-mimic). `park.dyn.relay = { carrying: null, delivered: [] };`
- [ ] **Step 4: GREEN + C11 + Commit** — `"feat(park): y31 relay board builder — counter, pass cells, unreachable contract gems (Y31-RELAY-BUILD gate)"`

### Task 2: 훅 — 줍기 / 배달 / 토큰 착지 / 동료 홀드

**Interfaces:**
- Consumes: Task 1. Produces: `PARK_FIELD_MECHS.relay`의 `build/legalMask/legalAdd/onEnter`.

- [ ] **Step 1: 실패하는 테스트**:

```js
test('Y31-RELAY-HOOKS: pickup flips carrying; pass cells open only while carrying (me domain + route while armed); delivery restores position, lands the token, and wakes the held mate', () => {
  const st = E._parkRelayBuild({ seed: 42 });
  const P = E.parkStart(st);
  const M = E.PARK_FIELD_MECHS.relay, dyn = st.park.dyn, R = st.park.relay, n = st.N;
  // 배달 전: 동료 플랜은 stuck 홀드 (계약 토큰이 카운터 위)
  const plan0 = E._parkCompanionPlan(P);
  assert.strictEqual(plan0.stuck, true, 'mate waits — the relay IS his only way home');
  // 전달 칸: 안 들고 있으면 닫힘, 들면 열림
  assert.strictEqual(!!(M.legalAdd && M.legalAdd(P, R.pass[0], 'me')), false, 'empty-handed: pass closed');
  // 줍기 = 보통 걸음 onEnter
  const g = R.goods[0], gx = g % n, gy = (g / n) | 0;
  M.onEnter(P, { mvKey: 'R', from: { x: gx - 1, y: gy }, to: { x: gx, y: gy }, fromKey: g - 1, toKey: g });
  assert.strictEqual(dyn.relay.carrying, 0);
  assert.strictEqual(M.legalAdd(P, R.pass[0], 'me'), true, 'carrying: pass open');
  assert.strictEqual(M.legalMask(P, R.pass[0], 'route'), false, 'armed: route sees the pass cell (y16 design law 1)');
  // 배달 = 액션-이동: 위치 복원 + 토큰 착지 + 기록
  const p0 = R.pass[0], px = p0 % n, py = (p0 / n) | 0;
  const before = { x: px - 1, y: py };
  st.pos[0] = before;
  M.onEnter(P, { mvKey: 'R', from: before, to: { x: px, y: py }, fromKey: p0 - 1, toKey: p0 });
  assert.deepStrictEqual(st.pos[0], before, 'an action, not a step (y3 idiom)');
  assert.strictEqual(dyn.relay.carrying, null);
  assert.strictEqual(dyn.relay.delivered.length, 1);
  const tok = st.tokens[st.park.contracts[0].gem];
  assert.strictEqual(tok.y * n + tok.x, R.land[0], 'the contract token landed on the mate side');
  // 배달 후: 동료 플랜이 깨어난다
  const plan1 = E._parkCompanionPlan(P);
  assert.ok(!plan1.stuck && plan1.next, 'his very next plan resumes (guarantee 1)');
});
```

- [ ] **Step 2: RED → 구현** — y16/y20/y3 관용구 합성(Architecture 참조). 'stay' 즉시 return. 토큰 착지는 **배달된 pass에 대응하는 계약 토큰 1개만**(seed-pure 매핑 `park.relay.passToken`).
- [ ] **Step 3: 통합 스모크** — care 계열 페르소나 40수 실보행: 짐→배달→동료 수집→귀가가 실제로 이어지는지, goal 계열은 배달 0으로 완주하는지 node -e로 확인.
- [ ] **Step 4: GREEN + Commit** — `"feat(park): y31 relay hooks — pickup, armed delivery, token landing, mate hold (Y31-RELAY-HOOKS gate)"`

### Task 3: reads + 시그니처 + admissible (STOP 게이트)

**Interfaces:**
- Produces: `reads(ctx/N)`, `_parkRelaySignature`, `_parkRelayAdmissible`, `_PARK_RELAY_WHYS = { complete:0, dead:0, matelost:0, sig:0, nocn:0, norec:0 }`, `parkRelayWhys()`, `PARK_RELAY_SHIPPABLE = false`. export.

- [ ] **Step 1: 실패하는 테스트** — ⑴ N: 짐이 남고 동료 미귀가일 때 prefer = 짐/pass 방향 거리-감소 수, cold면 전체 legal, 절대 빈 집합 아님 ⑵ C facet **부재** 확인(deep 가격이 가른다 — y26 선례; Y27-TRAIL-READS의 "측정 고정" 방식으로, rim 경유 없는 p0 접근로가 존재하면 빨개지는 단언) ⑶ care-top 충실 플레이가 delivered 2 / goal-top이 delivered 0.
- [ ] **Step 2: RED → 구현.**
- [ ] **Step 3: `_parkRelayAdmissible`** — 충실 6종 완주 + care-top matelost + 시그니처 + 배달-vs-체인 갈림 포즈 + C-N(rim 경유 배달) 포즈(nocn) + 블라인드 복원(norec). **STOP 게이트**(seed 1..40, 0/40이면 중단·보고). 1차 레버: 짐-pass 거리, p0 rim 폭, 카운터 위치.
- [ ] **Step 4: 공허성 3종 + GREEN + Commit** — `"feat(park): y31 relay reads — delivery N, rim-priced care quality (Y31-RELAY-READS, -ADMITS gates)"`

### Task 4: [통합 세션 전용] campaign 슬롯 + 착석 게이트 4곳 — 조정서 절차, si:29. Commit `"feat(park): seat y31 relay crossing as honest preview (slide demo x relay play, si:29)"`

### Task 5: 렌더

- [ ] `PARK_FIELD_RENDER.relay`(trail 5347 뒤): Design Spec의 6요소. 동료 대기 말풍선은 plan.stuck 파생.
- [ ] 육안: 줍기→배달→동료 수집 릴레이가 20초 관전으로 읽히는지. 캡처 2장(p0 배달 / 배달 거부 beeline). Commit `"feat(park): y31 relay render — counter, goods, waiting mate"`

### Task 6: [통합 세션 전용] 측정 — `_parkY31Recovers` + `_parkY31MimicLeaks`(분리 함수) + `Y31-SHIP-GATE`(RED 목격), 24시드 × 6인격, 대조군 나란히. flip은 별도 커밋.

### Task 7: [통합 세션 전용] 문서 — tutorial 도감 카드(check-doc A) + 2차 보드 y31 카드 갱신. 커밋 금지.

## Self-Review 결과

- 최대 리스크(y14 타이밍)를 "동료가 기다린다"로 구조 해소하고 Task 2 테스트가 stuck→wake를 직접 단언한다.
- 신규 사용은 토큰 좌표 런타임 이동 **한 곳**뿐 — Y31-RELAY-HOOKS가 착지 칸까지 고정한다.
- y26의 두 교훈(스테이징∩토큰=∅, C는 deep 가격으로)을 빌더 게이트와 reads 설계에 각각 박았다.
- route-Infinity 판별법 적용: 전달 칸은 armed 상태에서만 route에 열린다(y16 design law 1).
