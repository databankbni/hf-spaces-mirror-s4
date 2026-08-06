# y26 한 방향 턱 (ledge) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 새 field 모듈 `ledge`(되돌릴 수 없는 낙하 + 상자→계단 변환)를 짓고, 상자 밀기(push) 시연 × ledge 플레이의 crossing 슬롯 y26을 **정직한 미리보기**(ship:false, open:true)로 착석시킨다.

**Architecture:** 핵심 제약을 먼저 못 박는다 — **route 메트릭의 mask는 칸 단위**(`mask(nk)`, engine.js:7480)라 "방향성 간선"(위→아래만 통과)을 표현할 수 없고, **legalAdd는 벽을 열 수 없다**(engine.js:7311-7314). 따라서 일방통행 턱은 다음 조합으로 구현한다: 단(terrace) 사이에 **스커트 밴드**(절벽 밑 1칸 띠)를 두고 — 전 도메인(me/mate/route)에서 mask — 걷는 이가 림(rim) 바로 위에 섰을 때만 `legalAdd('me')`로 발밑 스커트 칸을 강제 개방(=낙하), 낙하는 **실제 이동**(액션-복원 아님). 되오르기는 스커트 mask가 막고, route는 스커트를 영영 못 보므로 경사로(ramp)만 본다 — 정확한 지형 인식. 상자는 push 동사 모듈을 붙일 수 없으므로(**field 보드는 verb 보드가 될 수 없다**, engine.js:7407-7409) y3 assist의 **액션-이동 패턴**(legalAdd 강제 개방 + onEnter에서 상자 이동 + 위치 복원)으로 모듈 안에 구현하고, 림 밖으로 밀린 상자는 스커트 칸을 **계단**(dyn.ledge.stairs)으로 바꿔 동료의 유일한 등반로가 된다. `PARK_FIELD_MECHS.ledge` 등록만으로 붙는다.

**Tech Stack:** 순수 JS(Node 내장만), 자체 테스트 하니스(engine.test.js, `TEST_FROM`/`TEST_TO` 청크), 렌더는 canvas 2D(app.js).

## Global Constraints

- **C1 (블라인드 계약)**: `build`/`legalMask`/`legalAdd`/`reads` 어디에도 persona 심볼 금지 (engine.js:7396).
- **본체 불가침**: 엔진 본체 수정 금지 — `PARK_FIELD_MECHS.ledge` 등록만.
- **derive-never-assert**: `ship`은 측정에서 파생. 신설 슬롯은 `ship:false, open:true`.
- **legalAdd의 두 도메인**: 'me'/'mate'뿐, 'route' 없음(engine.js:7310) — 낙하·상자밀기·계단 개방 모두 이 제약 안에서 설계되어 있다. 벽은 절대 열 수 없다 — 단 경계는 벽이 아니라 **mask된 스커트 칸**으로 짓는다.
- **onEnter의 deep-entry 선과금**: 강제 개방 이동은 onEnter 전에 `ev.to` 기준으로 깊은 밭 과금이 이미 끝나 있다(engine.js:7330-7340) — 상자밀기 액션의 `ev.to`는 상자 칸이므로, 상자 칸이 깊은 밭 위일 때 미는 사람이 ♥를 내는 것은 **의도된 설계**(xp의 "미는 사람이 비용 낸다"와 합치). 과금을 되물리지 말 것.
- **빈 legal set 금지 + prefer 자기 게이트**: 모든 `prefer()`는 자기 engaged()로 게이트, cold면 전체 legal 반환. `{}`는 무력화다 (y8 리뷰 주석 engine.js:12256-12270 필독).
- **legal 후보 관용구**: `legal`은 `{ k, key }` 후보 집합 — `for (const c of legal) ... c.key ... out.add(c.k)` (y8 원본 engine.js:12276-12313). 강제 개방 후보는 `add: true` 플래그가 붙는다(engine.js:7316).
- **수치 규율 / 테스트 청크 / git / 문서**: y23 계획(`2026-07-20-y23-storm-polarity.md`) Global Constraints와 동일 — 브랜치는 `feat/y26-ledge`.

---

## Design Spec

- **보드** (`_parkLedgeBuild`, 13×13): 내부를 **상단(upper)·하단(lower) 두 단**으로 나눈다(3단은 스코프 과잉 — YAGNI). 단 경계는 가로 방향 **스커트 밴드 1줄**: 전원 mask. 경계의 한쪽 끝에 **경사로(ramp)** 2칸 폭 통로(스커트가 끊긴 구간 — 누구나 양방향, 깊은 밭 띠가 경사로를 지난다). 걷는 이 스폰·동료 station은 상단, 내 체인 보석(2~3개)은 **하단**, 동료의 계약 보석은 **상단**, 동료 retire는 하단(그의 귀갓길이 등반로 문제를 만든다 — 아니, 반대다: **동료는 하단에서 시작해 상단의 계약 보석으로 가야 한다**가 계단의 필요를 만든다. 확정: 동료 station=하단, 계약 보석=상단, retire=하단. 그는 스커트를 못 넘고 경사로는 멀다 — 상자 계단이 그의 지름길). **상자 1개**는 상단 림 근처.
- **낙하** (legalAdd 'me' + 실제 이동): 걷는 이가 림 칸(스커트 바로 위)에 서 있으면 발밑 스커트 칸이 강제 개방된다. 낙하하면 그 스커트 칸에 **실제로 선다**(스커트는 "머무는 칸" — 다음 수로 하단에 내려선다). 되오르기: 하단에서 스커트로는 mask가 막는다(개방 조건이 "위에서"이므로) — **일방통행이 칸 단위 mask만으로 성립**. `dyn.ledge.hops.push({beat, key})` — 낙하 이력이 이산 고백.
- **상자** (액션-이동): 걷는 이가 상자 칸으로 걷는 수 — 상자 칸은 me-mask지만 legalAdd가 "상자 너머 칸이 빈 바닥이거나 스커트일 때" 강제 개방. onEnter에서: 너머가 바닥이면 상자를 한 칸 밀고 걷는 이 위치 **복원**(y3 액션 패턴, engine.js:7317-7323); 너머가 스커트면 상자가 떨어져 그 스커트 칸이 `dyn.ledge.stairs`에 들어가고(계단 생성 — 이후 mate/me 모두 그 칸 통과 가능: mask가 stairs를 면제) 위치 복원. `dyn.ledge.crate = key`가 상자의 현재 위치.
- **세 마음**:
  - **G**: **모듈 facet으로 낙하를 가르친다** — route 메트릭은 스커트를 못 보므로(설계상 올바름) beeline이 낙하 지름길을 계획하지 못한다. G facet: ctx가 낙하-인지 거리(모듈 내부 BFS — 스커트를 me 규칙으로 여는 그래프)를 계산해, 낙하가 현재 체인 보석까지의 거리를 경사로 대비 **3칸 이상** 줄일 때 engaged, prefer는 {낙하 수} ∪ {낙하-인지 거리 감소 수}. **주의**: 이는 G를 좁히는 것(허용)이지 넓히는 것이 아님을 리뷰에서 확인할 것 — 좁힘의 대상은 legal set이고 낙하 수는 legal에 이미 있다(add:true).
  - **C**: 경사로의 깊은 밭 띠는 기존 static-C가 그대로 읽는다(신규 facet 최소). 추가 facet 하나 — 낙하 수는 스커트(추락)라서 안 아프지만 **비가역**이므로, C는 "하단에 남은 내 목표가 없으면 낙하 반대"… 아니다, 이것은 조심이 아니라 후회 회피다. **C 신규 facet 없음**(YAGNI — static-C의 깊은 밭 읽기가 경사로 vs 낙하를 이미 가른다: 경사로는 아프고 낙하는 안 아프다… 그러면 C도 낙하를 선호하게 되어 G와 합의한다 — y6형 합의 지대!). **확정 설계**: 낙하 착지(스커트 칸)는 **♥−1**(턱에서 뛰어내리면 아프다 — 자연스러운 물리이자 합의 지대 해소: G는 아파도 지름길, C는 경사로 우회. 이 ♥−1은 deep-entry 과금이 아니라 onEnter에서 모듈이 직접 부과 + `dyn.ledge.hopHurts++`).
  - **N**: 동료가 아직 상단 계약 보석에 못 갔고 계단이 없을 때 관여 — prefer는 상자를 스커트로 미는 액션 수(계단 만들기)로의 접근·실행 수만; 계단이 생겼거나 그가 이미 상단이면 cold(전체 legal 반환). **G-N 경합**: 상자는 하나이고, 상자를 **하단 방향 림**으로 밀어 떨어뜨리면 내 낙하 없이 안전한 내 지름길 계단도 된다 — 어느 스커트 칸에 떨어뜨리는가(내 쪽/그의 쪽)가 y16 돌의 직계 갈림길.
- **C-N 기하**: 동료 쪽 계단 자리는 깊은 밭 가장자리 — 상자를 거기까지 미는 경로가 깊은 밭을 지난다(미는 사람이 비용 낸다). 조심이 앞선 사람은 계단을 만들어줄 수 없다(y3의 기하 원리).
- **구조적 고백**: 낙하 순서(hops) + 상자 용처(계단 위치) + 경사로 선택 — 이산 행위 3종(y20식).
- **시그니처**(필터 레벨): goal-top은 hops ≥ 1(낙하 실행), care-top은 동료 쪽 stairs 생성, safety-top은 hopHurts 0 + 깊은 밭 진입 0.
- **crossing 슬롯**: `{ id:'y26', ship:false, open:true, kind:'m1', mechanic:'ledge', si:<착석 시점 최댓값+1>, demoMech:{goalMech:'reach', safetyMech:'static', moveMech:'push'}, playMech:{goalMech:'harvest', safetyMech:'static', fieldMech:'ledge'} }` — 전이 거리 3/3.
- **인콘그루언스 함정**: 시연의 상자는 **패드로 미는 목표물**, 플레이의 상자는 **턱 밑으로 떨어뜨려야 가치가 생기는 도구** — 같은 그림, 반대 용법(y22 문법의 정방향 확장). 시연 요령("패드에 올린다")을 이식하면 상자를 평지에 낭비한다.
- **렌더**: 단차 명암(상단 밝게/하단 어둡게), 스커트=절벽 음영, 낙하 모션, 상자(xp 스프라이트 재사용), 계단 생성 시 스커트 칸이 계단 타일로, hops 자국.

## File Structure

| 파일 | 역할 | 변경 |
|---|---|---|
| `engine.js` | ledge 모듈 한 블록(상수·빌더·낙하/상자 legalAdd·onEnter·reads·admissible·등록·export) | Modify (추가만) |
| `campaign.js` | y26 슬롯 한 줄 + 머리말 주석 | Modify (한 슬롯) |
| `app.js` | `PARK_FIELD_RENDER.ledge` | Modify (추가만) |
| `engine.test.js` | Y26 게이트들 — 파일 끝(234+) | Modify (추가만) |

---

### Task 1: ledge 보드 빌더 + 단/스커트 기하

**Files:** Modify `engine.js`, Test `engine.test.js`

**Interfaces:**
- Produces: `_parkLedgeBuild(cell) -> st`(st.park.ledge={upper:Set, lower:Set, skirt:Set, rampKeys:Set, rimOf:Map(skirtKey→위쪽 rim key)}), `_parkLedgeCell(seed)`, 상수 `PARK_LEDGE_N=13, PARK_LEDGE_HOP_GAIN=3`. export 추가.

- [ ] **Step 1: 실패하는 테스트**:

```js
test('Y26-LEDGE-BUILD: seed-pure; upper/lower/skirt partition the interior with a 2-wide ramp gap; chain gems lower, contract gem upper, companion lower; crate on the upper rim area', () => {
  for (const seed of [1, 7, 42, 4149]) {
    const a = E._parkLedgeBuild({ seed }), b = E._parkLedgeBuild({ seed });
    assert.strictEqual(JSON.stringify([...a.park.ledge.skirt].sort()), JSON.stringify([...b.park.ledge.skirt].sort()));
    const st = a, L = st.park.ledge, n = st.N, K = (p) => p.y * n + p.x;
    for (const kk of L.skirt) assert.ok(!L.upper.has(kk) && !L.lower.has(kk), 'partition');
    assert.ok(L.rampKeys.size >= 2, 'ramp gap exists — the always-open alternative route (soft-lock law)');
    assert.ok(L.upper.has(K(st.park.spawn)), 'walker spawns upper');
    assert.ok(L.lower.has(K(st.park.companionSpawn)), 'companion starts lower');
    for (const kk of L.skirt) assert.ok(L.rimOf.has(kk), 'every skirt cell knows its rim');
    assert.ok(L.upper.has(st.park.ledge.crateSpawn), 'crate starts upper');
  }
});
```

- [ ] **Step 2: RED 확인** — `TEST_FROM=234 node engine.test.js` → FAIL.
- [ ] **Step 3: 구현** — 경계 행(row = 중앙±seed 편차 1)을 스커트로, 한쪽 끝 2칸을 ramp(스커트 제외·walkway 포함·깊은 밭 띠 통과). 토큰: 체인 3(하단), 계약 1(상단). `park.dyn = _parkDynInit(st); park.dyn.ledge = { hops: [], hopHurts: 0, stairs: new Set(), crate: crateSpawnKey };` 스폰은 림에서 3수 이상(보정 가드 — 첫 낙하가 첫 2수에 오지 않게).
- [ ] **Step 4: export + GREEN + Commit** — `git commit -m "feat(park): y26 ledge board builder — terraces, skirt band, ramp (Y26-LEDGE-BUILD gate)"`

### Task 2: mask/legalAdd/onEnter — 일방 낙하 + 상자 액션 + 계단

**Files:** Modify `engine.js`, Test `engine.test.js`

**Interfaces:**
- Consumes: Task 1. Produces: `PARK_FIELD_MECHS.ledge`의 `build/legalMask/legalAdd/onEnter` — mask: 스커트(stairs 면제)와 상자 칸을 me/mate/route 전 도메인 차단(단, 'route'는 상자 칸 unmask — 상자는 곧 치워질 수 있는 임시물이고 route 좁힘 과잉은 G를 왜곡); legalAdd: 낙하('me', 림 위에서 발밑 스커트) + 상자밀기('me', 너머가 빈 바닥/스커트) + 계단('mate'는 불요 — stairs는 mask 면제로 이미 열림); onEnter: 낙하 시 ♥−1 + hops 기록, 상자 액션 시 상자 이동/낙하-계단화 + 위치 복원.

- [ ] **Step 1: 실패하는 테스트**:

```js
test('Y26-LEDGE-MOVES: hop is one-way (down opens via legalAdd, up stays masked); hop costs a heart and logs; crate pushed over the rim becomes a stair the companion can climb; crate push is an action-move (position restored)', () => {
  const st = E._parkLedgeBuild({ seed: 42 });
  const P = E.parkStart(st);
  const M = E.PARK_FIELD_MECHS.ledge, dyn = st.park.dyn, L = st.park.ledge, n = st.N;
  const sk = [...L.skirt][0], rim = L.rimOf.get(sk);
  // (1) 위에서: 발밑 스커트 강제 개방
  st.pos[0] = { x: rim % n, y: ((rim - rim % n) / n) };
  assert.strictEqual(M.legalAdd(P, sk, 'me'), true, 'hop opens from the rim');
  // (2) 아래에서: 막힘 (일방통행)
  const below = sk + n * (L.upper.has(rim) ? 1 : -1);   // 구현 시 단 방향에 맞춰 보정
  st.pos[0] = { x: below % n, y: (below - below % n) / n };
  assert.strictEqual(!!M.legalAdd(P, sk, 'me'), false, 'no climb from below');
  assert.strictEqual(M.legalMask(P, sk, 'mate'), true, 'companion never hops');
  assert.strictEqual(M.legalMask(P, sk, 'route'), true, 'route never sees the skirt');
  // (3) 낙하 실행 → ♥−1 + 기록 (parkStep 경유가 정석 — 구현 시 y3의 assist 게이트 테스트 호출법을 원본으로)
  // (4) 상자를 스커트로 미는 액션 → dyn.ledge.stairs에 그 칸, 걷는 이 위치 복원, 이후 mate mask 면제
});
```

- [ ] **Step 2: RED → 구현** — y3 downed 번들의 legalAdd/onEnter(engine.js:11624-11661)와 액션-복원 계약(engine.js:7317-7323)을 원본으로. **onEnter의 낙하 ♥−1은 deep-entry 과금과 무관한 모듈 자체 부과** — `P.hearts--; dyn.ledge.hopHurts++;` (스커트는 park.deep에 넣지 않는다: 과금 채널 혼선 방지).
- [ ] **Step 3: GREEN + Commit** — `git commit -m "feat(park): y26 ledge moves — one-way hop, crate action-push, stair genesis (Y26-LEDGE-MOVES gate)"`

### Task 3: reads(낙하-인지 G facet 포함) + 시그니처 + admissible

**Files:** Modify `engine.js`, Test `engine.test.js`

**Interfaces:**
- Produces: `reads/cell/admits`, `_parkLedgePlay`, `_parkLedgeSignature`, `_parkLedgeAdmissible`, `_PARK_LEDGE_WHYS = { complete:0, dead:0, sig:0, nogn:0, nocn:0, norec:0 }`. export 추가.

- [ ] **Step 1: 실패하는 테스트** — 두 장면: ⑴ G facet이 낙하 이득 ≥ PARK_LEDGE_HOP_GAIN일 때 낙하 수를 포함하고 cold일 때 전체 legal ⑵ 상자 용처 경합 상태에서 N의 prefer(동료 쪽 계단 접근)와 G의 prefer(내 쪽)가 서로소. y8 reads 테스트 호출법 원본.
- [ ] **Step 2: RED → 구현** — G facet의 낙하-인지 BFS는 ctx에서 1회 계산(모듈 내부 그래프: walkway + 자기 위치 기준 개방 가능 스커트). **G 좁힘의 적법성**(legal set의 부분집합 선택)을 번들 주석에 명기 — 리뷰어 확인 포인트.
- [ ] **Step 3: `_parkLedgeAdmissible`** — 충실 6종 완주 + 시그니처 + G-N 상자 경합 포즈(nogn) + C-N 계단 기하 포즈(nocn) + 포즈 쌍 블라인드 복원(norec). **스모크 스윕 STOP-게이트**(seed 1..40, 0/40이면 중단·보고 — 1차 레버: HOP_GAIN 문턱·상자 초기 위치·깊은 밭 띠 폭).
- [ ] **Step 4: GREEN + Commit** — `git commit -m "feat(park): y26 ledge reads — hop-aware G facet, stair-care N (Y26-LEDGE-READS gate)"`

### Task 4: campaign 슬롯 + F-게이트 갱신

y23 계획 Task 4와 동일 절차(슬롯 id/mech만 y26으로): 슬롯 추가 → F-게이트 **RED 목격**(`TEST_FROM=100 TEST_TO=233`; 안 깨지면 공허성 보고) → 델타 갱신 → GREEN → Commit `"feat(park): seat y26 ledge crossing as honest preview (push demo x ledge play, transfer 3/3)"`

### Task 5: 렌더

- [ ] `PARK_FIELD_RENDER.ledge`: 단차 명암·스커트 절벽 음영·상자(xp 스프라이트 계열 재사용 — `grep -n "box" app.js`로 push 렌더 확인)·계단 타일·낙하 모션 fx.
- [ ] 육안 검증(허브 → y26): 시연=상자→패드, 플레이=상자→턱, **같은 상자 그림** 확인(함정의 시각적 성립). 낙하 후 되오르기 불가 확인. 판독="읽을 수 없음".
- [ ] 캡처 2장(낙하 직전 림, 계단 생성 순간). Commit `"feat(park): y26 ledge render — terraces, cliff shade, stair genesis"`

### Task 6: 측정

y23 계획 Task 6과 동일 규율: `_parkY26Recovers` + `PARK_Y26_SHIPPABLE` + `Y26-SHIP-GATE`(RED 목격 포함) + 24 seeds × 6 personas 스윕 기록(단위·seed 범위). **미리보기 착석까지 — flip은 별도 세션.** 전체 스위트 background 1회. Commit + 불변 SHA 머지.

### Task 7: 문서

- [ ] tutorial §10 y26 카드 진행 상태 + §05/§07 타일 수 각주. 커밋 금지.

## Self-Review 결과

- 커버리지: 기하/일방 낙하/상자 액션/계단/reads/슬롯/렌더/측정/문서 → Task 1-7 대응.
- **엔진 제약 3건을 설계에 선반영**: 칸 단위 route mask(스커트 밴드로 해소), legalAdd의 벽 불가침(경계를 벽이 아닌 mask 칸으로), verb 모듈 병용 불가(상자를 액션-이동으로 자체 구현).
- 합의 지대 해소 확정: 낙하 ♥−1(G는 아파도 지름길 / C는 경사로 — y6형 합의 붕괴 방지). admissible의 nogn/nocn 탤리가 조기 경보.
- 잔여 리뷰 포인트 2건 명시: G-좁힘 facet의 적법성, 상자 route-unmask 결정.
