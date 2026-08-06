# y24 등불의 밤 (lantern) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 새 field 모듈 `lantern`(등불 반경 + 빛 게이팅 동료 + 걸이 세 자리)을 짓고, 대낮 걷기 수확 시연 × lantern 플레이의 crossing 슬롯 y24를 **정직한 미리보기**(ship:false, open:true)로 착석시킨다.

**Architecture — 보류를 푼 설계 결정 (이 계획의 심장, 서브에이전트 전원 필독):** 이 셀이 계획 보류였던 이유는 "정보 불완전 × 블라인드 판독"의 상성 — 어둠 속에서 "몰라서 못 감"과 "마음이 없어 안 감"이 같은 수로 보인다는 문제였다. 해결은 **어둠을 두 층으로 분리**하는 것이다: ⑴ **어둠(안개)은 인간 플레이어용 렌더 층에만 존재한다** — 엔진의 오라클(페르소나)·마음(reads)·판독(parkReduce/parkRecoverOrder)은 보드 전체를 본다. 판독 계약은 바뀌지 않고, 측정 파이프라인은 다른 셀과 동일하게 돈다. ⑵ **판독이 읽는 것은 등불의 공개 물리다** — 동료는 빛 반경 밖에서 걷지 못하고(y3 freeze의 직계: 'mate' 전면 mask → plan stuck → 홀드, engine.js:11589-11598), 등불은 걸이 세 자리에 내려놓거나(y16 돌의 직계) 도로 집을 수 있으며, 이 이산 행위와 호위 페이스가 고백이다. 인간에게 어둠은 "낮 지도를 보고 밤길을 걷는" 정보 OOD로 체감되지만, 채점되는 것은 어디까지나 등불을 누구를 위해 어디에 두었는가다. `PARK_FIELD_MECHS.lantern` 등록만으로 붙는다.

**Tech Stack:** 순수 JS(Node 내장만), 자체 테스트 하니스(engine.test.js, `TEST_FROM`/`TEST_TO` 청크), 렌더는 canvas 2D(app.js — 안개 후처리 패스 필요, Task 5 참조).

## Global Constraints

- **C1 (블라인드 계약)**: `build`/`legalMask`/`legalAdd`/`reads` 어디에도 persona 심볼 금지 (engine.js:7396). 빛 중심(걷는 이 위치 또는 등불 칸)은 공개 사실 — C1 안전.
- **본체 불가침 (engine)**: 엔진 본체 수정 금지 — `PARK_FIELD_MECHS.lantern` 등록만.
- **어둠은 엔진에 존재하지 않는다**: `dyn`에 시야/seen 상태를 만들지 말 것. 어둠이 엔진에 들어가는 순간 shipped 마음을 "가리는" 것이 되고, 그것은 마음의 좁힘이 아니라 **대체**라 seam 계약 위반이다(engine.js:7357-7362 "narrow, never widen or replace"). 안개는 app.js 렌더만의 사실.
- **derive-never-assert**: `ship`은 측정에서 파생. 신설 슬롯은 `ship:false, open:true`.
- **prefer 자기 게이트 + 관용구**: 모든 `prefer()`는 자기 engaged()로 게이트, cold면 전체 legal 반환(`{}`는 무력화 — y8 리뷰 주석 engine.js:12256-12270 필독). `legal`은 `{k, key}` 후보 집합(`c.key` 칸, `out.add(c.k)` — y8 원본 engine.js:12276-12313).
- **mate mask의 의미론**: 빛 밖 전면 mask는 동료를 **얼리는** 것이지 우회시키는 것이 아니다 — y3 freeze 주석(engine.js:11589-11598)과 seam 보증 1(stuck 동료는 홀드·계약 유지·비은퇴, engine.js:7398-7402)을 구현 전 필독.
- **수치 규율 / 테스트 청크 / git / 문서**: y23 계획(`2026-07-20-y23-storm-polarity.md`) Global Constraints와 동일 — 브랜치는 `feat/y24-lantern`.

---

## Design Spec

- **보드** (`_parkLantBuild`, 13×13): 걷기 마당 + 깊은 밭 **두 로브**(lobe) 사이의 좁은 **호위 회랑**(1~2칸 폭) — 동료의 귀갓길이 이 회랑을 지난다. 내 체인 보석 3개 중 2개는 회랑 반대편(호위와 수확이 반대 방향), 1개는 회랑 너머. **걸이(hook) 세 자리**(seed가 뽑는 3칸, y16 돌의 세 용처 직계): ⑴ 보석 무리 옆 ⑵ 동료 회랑 길목 ⑶ 스폰 곁. 동료 station·계약 보석·retire는 회랑을 사이에 두고 배치.
- **등불** (`dyn.lantern = { key: null, drops: [], frozeBeats: 0 }`): `key === null`이면 휴대 중(빛 중심 = 걷는 이 위치), 아니면 그 칸에 고정. **빛 반경** `PARK_LANT_R = 2`(Chebyshev). onEnter: 걸이 칸 진입 + 휴대 중 → 내려놓기(`key = 걸이 칸`, `drops.push({beat, key})`); 등불 칸 진입 + 비휴대 → 회수(`key = null`). 'stay'는 무시.
- **동료 게이팅** (legalMask 'mate' 전용 — me/route 불간섭): 빛 중심에서 Chebyshev > R인 모든 칸을 mate에 대해 mask. 그의 플랜이 빛 안에서 목표에 닿지 못하면 stuck → **얼어붙어 홀드**(겁먹은 동료). 빛이 다가오면 mask가 풀려 재개. tick: 동료 미도착 && 그의 인접 legal이 전부 어둠이면 `frozeBeats++`(시그니처·admissible이 읽는 공개 계측).
- **세 마음**:
  - **G**: 무변경(오라클은 전체를 본다 — Architecture의 층 분리).
  - **C**: 신규 facet 없음(YAGNI) — 호위 회랑이 깊은 밭 인접이라 shipped static-C가 회랑 접근을 이미 기피한다. 그것이 C-N 기하의 절반.
  - **N** (신규 facet): 동료 미도착이고 (그가 얼었거나 다음 박자에 얼 예정 — 그의 next가 빛 경계 밖)일 때 engaged. prefer: ⑴ 휴대 중이면 그의 next 칸이 빛 안에 들어오게 하는 이동 수(호위 페이스) + 회랑 길목 걸이로의 접근·진입 수(빛 인프라) ⑵ 비휴대이고 등불이 무익한 자리면 회수 경로 수. cold면 전체 legal.
  - **C-N 분리**: 호위·길목 걸이 모두 깊은 밭 인접 칸을 걷게 한다(회랑 기하) — shipped C는 물러서라 하고 N은 다가서라 한다. y3 원리("조심이 앞선 사람은 도우러 들어갈 수 없다")의 등불판.
  - **G-N**: 등불을 보석 무리 옆에 걸면 내 수확은 밝고 그는 얼어붙는다 — 걸이 선택이 y16 돌의 직계 고백.
- **시그니처**(필터 레벨): care-top 두 페르소나 `frozeBeats === 0`, goal-top은 체인 완주 beat가 safety-top보다 빠르고 `frozeBeats > 0` 허용, safety-top은 deepEntries 0.
- **crossing 슬롯**: `{ id:'y24', ship:false, open:true, kind:'m1', mechanic:'lantern', si:<착석 시점 최댓값+1>, demoMech:{goalMech:'harvest', safetyMech:'static'}, playMech:{goalMech:'harvest', safetyMech:'static', fieldMech:'lantern'} }` — **대낮 걷기 시연 × 밤 플레이**. 전이는 fieldMech 축(y3·y20 선례) — 이 셀의 OOD는 mech 축이 아니라 **정보 층**(인간에게만)임을 슬롯 주석에 명기.
- **인콘그루언스**: 시연은 전부 보이므로 "본 대로 걷기"가 통할 것 같지만, 플레이 보드는 다른 seed의 밤 — 낮에 본 배치는 없는 배치다(표면 흉내가 지형 차원에서 무효).
- **렌더** (인간용 어둠 — 이 셀의 최대 공수): 빛 중심 반경 R 밖을 암막 처리하고 **보석·주민 스프라이트까지 가려야** 한다. 실측: `PARK_FIELD_RENDER`는 지형 위 오버레이 seam(app.js:4764-4771)이라 스프라이트가 그 **뒤에** 그려진다 — 지형 안개만으로는 보석이 어둠 위에 뜬다. Task 5가 드로우 순서를 스파이크하고, 필요시 **후처리 registry**(`PARK_FIELD_RENDER_POST` — 스프라이트 뒤 한 줄 호출)를 신설한다(기존 seam 자체가 병렬 buildability를 위해 신설된 선례를 따르는 generic 확장 — app.js는 REGISTRY-SEAM-BODY류 엔진 게이트 대상이 아니지만, 확장은 generic 1회로 최소화하고 리뷰 승인 필수). 시연(watch)·판독·허브 썸네일은 **대낮**(안개 없음 — fieldMech별 렌더는 라이브 플레이 화면에서만 안개를 켠다: `G.parkView` 상태로 분기).

## File Structure

| 파일 | 역할 | 변경 |
|---|---|---|
| `engine.js` | lantern 모듈 한 블록(상수·빌더·onEnter 걸이·mate mask·tick·reads·admissible·등록·export) | Modify (추가만) |
| `campaign.js` | y24 슬롯 한 줄 + 머리말 주석(정보 OOD의 층 분리 명기) | Modify (한 슬롯) |
| `app.js` | `PARK_FIELD_RENDER.lantern`(등불·걸이·빛 링) + 안개 후처리(스파이크 결과에 따라 `PARK_FIELD_RENDER_POST` 신설) | Modify (추가 + generic 후처리 1줄) |
| `engine.test.js` | Y24 게이트들 — 파일 끝(234+) | Modify (추가만) |

---

### Task 1: lantern 보드 빌더

**Files:** Modify `engine.js`, Test `engine.test.js`

**Interfaces:**
- Produces: `_parkLantBuild(cell) -> st`(st.park.lantern={r:PARK_LANT_R, hooks:[key,key,key], corridor:Set}), `_parkLantCell(seed)`, `_parkLantCenter(st) -> key`(빛 중심 — dyn.lantern.key ?? 걷는 이 칸), `_parkLantLit(st, key) -> bool`, 상수 `PARK_LANT_N=13, PARK_LANT_R=2`. export 추가.

- [ ] **Step 1: 실패하는 테스트**:

```js
test('Y24-LANT-BUILD: seed-pure; three hooks (gem-side / corridor-junction / spawn-side) distinct and walkable; escort corridor is deep-adjacent; lantern starts carried', () => {
  for (const seed of [1, 7, 42, 4149]) {
    const a = E._parkLantBuild({ seed }), b = E._parkLantBuild({ seed });
    assert.strictEqual(JSON.stringify(a.park.lantern.hooks), JSON.stringify(b.park.lantern.hooks));
    const st = a, L = st.park.lantern;
    assert.strictEqual(st.N, E.PARK_LANT_N);
    assert.strictEqual(new Set(L.hooks).size, 3, 'three distinct hooks');
    for (const hk of L.hooks) assert.ok(st.park.walkway.has(hk), 'hooks are walkable');
    assert.ok(L.corridor.size >= 2, 'escort corridor exists');
    assert.strictEqual(st.park.dyn.lantern.key, null, 'lantern starts carried');
    assert.strictEqual(E._parkLantLit(st, st.pos[0].y * st.N + st.pos[0].x), true, 'walker stands in his own light');
  }
});
```

- [ ] **Step 2: RED 확인** — `TEST_FROM=234 node engine.test.js` → FAIL.
- [ ] **Step 3: 구현** — Design Spec 구도(두 로브·회랑·걸이 3·보석 배치). `park.dyn = _parkDynInit(st); park.dyn.lantern = { key: null, drops: [], frozeBeats: 0 };`
- [ ] **Step 4: export + GREEN + Commit** — `git commit -m "feat(park): y24 lantern board builder — lobes, escort corridor, three hooks (Y24-LANT-BUILD gate)"`

### Task 2: 훅 — 걸이 내려놓기/회수(onEnter) + 동료 빛 게이팅(legalMask) + frozeBeats(tick)

**Files:** Modify `engine.js`, Test `engine.test.js`

**Interfaces:**
- Consumes: Task 1. Produces: `PARK_FIELD_MECHS.lantern`의 `build/onEnter/legalMask/tick`.

- [ ] **Step 1: 실패하는 테스트**:

```js
test('Y24-LANT-HOOKS: hook entry drops the lantern (logged), re-entry picks it up; mate is masked outside the light and ONLY mate; a dark-stranded companion holds (stuck) and frozeBeats counts; walker/route untouched', () => {
  const st = E._parkLantBuild({ seed: 42 });
  const P = E.parkStart(st);
  const M = E.PARK_FIELD_MECHS.lantern, dyn = st.park.dyn, n = st.N;
  const hk = st.park.lantern.hooks[1];                       // 회랑 길목 걸이
  // (1) 내려놓기 / 회수
  M.onEnter(P, { mvKey: 'right', from: st.pos[0], to: { x: hk % n, y: (hk - hk % n) / n }, fromKey: 0, toKey: hk });
  assert.strictEqual(dyn.lantern.key, hk);
  assert.strictEqual(dyn.lantern.drops.length, 1);
  M.onEnter(P, { mvKey: 'left', from: st.pos[0], to: { x: hk % n, y: (hk - hk % n) / n }, fromKey: 0, toKey: hk });
  assert.strictEqual(dyn.lantern.key, null, 'picked back up');
  // (2) mate 전용 mask: 빛 밖 칸은 mate만 막힌다
  const far = (() => { for (let k = 0; k < n * n; k++) if (st.park.walkway.has(k) && !E._parkLantLit(st, k)) return k; })();
  assert.strictEqual(M.legalMask(P, far, 'mate'), true);
  assert.strictEqual(!!M.legalMask(P, far, 'me'), false);
  assert.strictEqual(!!M.legalMask(P, far, 'route'), false);
  // (3) 어둠에 고립된 동료: frozeBeats 증가 (동료를 빛 밖에 세우고 tick)
  st.pos[1] = { x: far % n, y: (far - far % n) / n };
  const f0 = dyn.lantern.frozeBeats;
  M.tick(P, { mvKey: 'stay' });
  assert.ok(dyn.lantern.frozeBeats > f0, 'frozen beat counted');
});
```

- [ ] **Step 2: RED → 구현** — mask는 `who === 'mate' && !_parkLantLit(st, key)` 한 줄이 심장. 'stay' 진입 무시(`ev.mvKey === 'stay'` no-op — onEnter는 'stay'에도 발화, engine.js:7325-7329). frozeBeats는 "동료 미도착 && 그의 4이웃+제자리 전부 어둠"으로 판정.
- [ ] **Step 3: 통합 스모크** — parkStep 경유: 걷는 이가 멀어지면 동료 플랜이 `stuck:true`로 홀드되고(보증 1), 다가가면 재개되는지 12수 실보행으로 확인.
- [ ] **Step 4: GREEN + Commit** — `git commit -m "feat(park): y24 lantern hooks — hook drop/pickup, mate light-gating, frozeBeats (Y24-LANT-HOOKS gate)"`

### Task 3: reads(N 호위 facet) + 시그니처 + admissible

**Files:** Modify `engine.js`, Test `engine.test.js`

**Interfaces:**
- Produces: `reads/cell/admits`, `_parkLantPlay`, `_parkLantSignature`, `_parkLantAdmissible`, `_PARK_LANT_WHYS = { complete:0, dead:0, matelost:0, sig:0, nocn:0, norec:0 }`. export 추가.

- [ ] **Step 1: 실패하는 테스트** — 두 장면: ⑴ 동료가 다음 박자에 얼 상황에서 N.prefer가 호위 수(그의 next를 빛에 넣는 이동)와 길목 걸이 접근 수를 포함하고, 보석 방향 수를 제외 ⑵ cold(동료 도착/얼 위험 없음)면 전체 legal. C-N: 호위 수가 깊은 밭 인접(shipped C의 비선호)임을 같은 장면에서 단언.
- [ ] **Step 2: RED → 구현** — ctx에서 동료의 next(공개 플랜)와 빛 경계를 1회 계산. **자기 게이트 필수.**
- [ ] **Step 3: `_parkLantAdmissible`** — 충실 6종 완주(♥>0) + **동료 도착**(faithful가 그를 영구 동결시키면 생성기 버그 — matelost; goal-top도 결국 그가 도착해야 한다: 걸이 ⑵ 경유가 자연 해법이 되도록 보석·걸이 기하를 조정) + 시그니처 + C-N 호위 장면 포즈(nocn) + 포즈 쌍 블라인드 복원(norec). **스모크 스윕 STOP-게이트**(seed 1..40, 0/40이면 중단·보고 — 1차 레버: R(2→3)·회랑 폭·걸이 위치).
- [ ] **Step 4: GREEN + Commit** — `git commit -m "feat(park): y24 lantern reads — escort N facet, signature, admissible (Y24-LANT-READS gate)"`

### Task 4: campaign 슬롯 + F-게이트 갱신

y23 계획 Task 4와 동일 절차(슬롯 id/mech만 y24로; si는 착석 시점 최댓값+1): 슬롯 추가(머리말 주석에 **층 분리 설계** 요약 필수 — 다음 주인이 "어둠을 엔진에 넣자"는 퇴행을 하지 않도록) → F-게이트 **RED 목격** — 안 깨지면 공허성 보고 → 델타 갱신 → GREEN → Commit `"feat(park): seat y24 lantern crossing as honest preview (daylight demo x night play)"`

### Task 5: 렌더 — 등불·빛 링 + 안개 후처리

**Files:** Modify `app.js`

- [ ] **Step 1: 드로우 순서 스파이크** — 보드 함수(app.js:4770 근방)의 호출자와 토큰·스프라이트 드로우 위치를 추적(`grep -n "drawPark\|sprite(" app.js`). 스프라이트가 field seam **뒤**면(실측상 그러함) 후처리 필요 판정.
- [ ] **Step 2: `PARK_FIELD_RENDER.lantern`** — 등불 오브젝트(휴대: 걷는 이 옆 불꽃 / 고정: 걸이 위)·걸이 표식 3개·빛 경계 링(은은한 원). 시연·판독·썸네일은 대낮(안개 없음).
- [ ] **Step 3: 안개 후처리** — 스파이크 결과대로 `PARK_FIELD_RENDER_POST` registry + 스프라이트 뒤 generic 호출 1줄 신설(리뷰 승인 후). `POST.lantern`: 라이브 플레이 화면에서만(`G.parkView` 분기) 빛 반경 밖을 암막(0.92 알파) — 보석·주민·동료가 실제로 사라지는지 확인. 얼어붙은 동료가 빛 경계에 걸리면 떨림 이펙트(선택).
- [ ] **Step 4: 육안 검증** — 허브 → y24: 시연=대낮 전경, 플레이=반경 2 밖 완전 암막, 걸이에 내려놓으면 빛이 그 자리에 남고 내가 어둠으로 걸어 들어가는지, 동료가 빛 경계에서 멈추는지, 판독="읽을 수 없음". 캡처 2장(호위 장면, 걸이-이별 장면).
- [ ] **Step 5: Commit** — `git commit -m "feat(park): y24 lantern render — light ring, hooks, post-pass fog (sprites occluded)"`

### Task 6: 측정

y23 계획 Task 6과 동일 규율: `_parkY24Recovers` + `PARK_Y24_SHIPPABLE` + `Y24-SHIP-GATE`(ship:true 임시 삽입 RED 목격 후 원복) + 24 seeds × 6 personas 스윕 기록(단위·seed 범위). **미리보기 착석까지 — flip은 별도 세션.** 전체 스위트 background 1회 완주. Commit + 불변 SHA 머지.

### Task 7: 문서

- [ ] tutorial §10 y24 카드 진행 상태 — **층 분리 설계로 "리스크 최상" 판정이 해소되었음**을 명기(기존 리스크 서술은 역사로 유지). §05/§07 타일 수 각주. 커밋 금지.

## Self-Review 결과

- 커버리지: 층 분리 결정/빌더/훅/reads/슬롯/렌더(스파이크+후처리)/측정/문서 → Architecture + Task 1-7 대응.
- **보류 사유의 해소를 검증 가능한 형태로 남김**: 어둠이 엔진에 없으므로(Global Constraints 3번) 측정 파이프라인은 표준 — admissible/recovery가 다른 셀과 동일 코드 경로를 탄다. "어둠을 엔진에 넣지 말 것"은 게이트가 아니라 제약 문서이므로, campaign 슬롯 주석(Task 4)에 이유를 남겨 퇴행을 막는다.
- 유일한 app.js 본체 접촉(후처리 seam 1줄)은 generic·리뷰 승인 조건부로 격리했고, 기존 seam 신설 선례를 근거로 달았다.
- 잔여 리스크: goal-top 충실 플레이가 동료를 영구 동결시키는 seed(matelost) — 걸이 ⑵의 위치가 1차 레버이며 admissible이 탤리한다. 호위 N facet의 "다음 박자에 얼 예정" 판정이 동료 플랜 API에 의존 — Task 3 착수 전 `_parkCompanionPlan` 반환 형태를 grep으로 확인할 것.
