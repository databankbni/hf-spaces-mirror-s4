# 공원 모드 채택 6종 (y3·y6·y8·y10·y12·y14) 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 채택된 6개 삼거리 마당 — y3 쓰러진 동료, y6 아기 오리, y8 굴러오는 통나무, y10 차오르는 물, y12 낡은 징검다리, y14 통행료 문 — 을 공원 모드의 새 태스크 셀로 추가한다 (설계 원본: 아티팩트 "새 마당 후보", 2026-07-13 채택본).

**Architecture:** 기존 공원 서브시스템(engine.js `parkStart/parkStep/parkOracleMove/parkReduce`)에 **순수 추가(additive)** 로 붙인다. 각 마당은 (1) 시드-순수 생성기, (2) `parkStep` 물리 훅, (3) `PARK_ATTITUDES` 선호 읽기(G/C/N), (4) 페르소나 오라클 대응, (5) 게이트(탈출 가능·충실 완주·6/6 블라인드 복원)의 5층으로 완성된다. 판이 진행되며 변하는 상태(사라진 돌·물에 잠긴 칸·통나무 위치·쓰러짐)는 새 `park.dyn` 서브객체 하나에 모은다.

**Tech Stack:** 바닐라 JS (engine.js / campaign.js / app.js), 자체 test() 하네스 (engine.test.js, `node engine.test.js`로 실행).

## Global Constraints

- **C1 순수성**: 보드·스케줄·개체 경로는 공개 시드의 순수 함수. 페르소나/순서 심볼은 생성기·물리·판독 어디에도 입력 금지 (기존 TASK-C1 게이트 준수).
- **결정적 스케줄**: 확률(마름·기울기·시간표)은 전부 시드에서 유도한 결정적 스케줄로 번역. `Math.random`/`Date` 금지.
- **채널 독립**: ♥(몸)는 생존 채널, 성격 점수는 parkReduce 채널 — 절대 섞지 않는다. 배려는 ♥ 이전이 아니라 **경로 선택**으로 읽는다.
- **출하 규칙 (P9/P10)**: 6/6 블라인드 순서 복원을 통과한 셀만 채점 라이브. 미달이면 demo-only("coming") 트랙.
- **si 스트림 동결 (P13)**: 새 크로싱 슬롯은 si 10, 11, … 로 이어 붙인다. 기존 슬롯 si 재배치 금지.
- **바이트 안정**: 기존 셀·시드의 보드 바이트가 변하면 안 된다. 새 필드는 전부 opt-in (`cell.mech.*`, `park.dyn`).
- **y14 원칙 결정(확정)**: 통행료는 게이지에서 차감하되 목표 눈금은 불변 — 지불은 "goal이 아까워하는 수"로 읽히는 G-가격 이동일 뿐, 새 채점 채널을 만들지 않는다.
- **y6 원칙 결정(확정)**: 오리 ♥는 표시용 생존 카운터. 배려 읽기는 "오리가 아플 칸을 발자국으로 남겼는가"라는 이동 선호(N-pref)로만 잰다.
- 계획의 기하 상수(칸 수·거리)는 목표값이며, 최종 값은 generate-then-filter 게이트가 6페르소나 전부에 대해 통과하는 시드 스윕으로 확정한다 (기존 관례).

## 파일 구조

- `engine.js` — 마당별 생성기 `_parkY3Build` … `_parkY14Build`(또는 kind 확장), `park.dyn` 계약, `parkStep` 훅, `PARK_ATTITUDES` 선호 확장, 오라클 경로 비용. 전부 기존 공원 블록(6953–9800대) 뒤에 append.
- `campaign.js` — `PARK_CROSSINGS` 새 슬롯(si 10+), `_parkCrossBoard` 분기, 사전 승인 캐시.
- `app.js` — 렌더(새 타일 톤·개체 글리프·HUD), 입력은 기존 이동 그대로(부축·지불·막기는 전부 "그 칸으로 걷기"로 발동 — 새 키 없음).
- `engine.test.js` — 마당별 게이트 테스트 append.

## 빌드 순서와 근거 (2026-07-13 개정 — 병렬 실행)

원안은 여섯 마당을 순서대로 쌓았다. 그 순서를 만든 것은 두 겹의 의존이었다:
**설계 의존**(y10은 y12의 지형 변이 + y8의 박자를 재사용, y6은 y3의 상태 + y8의 개체를 재사용)과
**파일 의존**(여섯 마당이 전부 `engine.js`/`campaign.js`/`app.js`/`engine.test.js`의 같은 꼬리에 append).

두 의존은 같은 뿌리를 갖는다 — 마당이 엔진 본문에 **직접** 손을 넣기 때문이다.
그래서 개정안은 **마당을 플러그인으로 만드는 이음매**를 먼저 뚫는다: `PARK_FIELD_MECHS` 레지스트리.
각 마당은 훅 뭉치 하나(`build`/`onEnter`/`onLeave`/`legalMask`/`reads`/`oracleCost`/`render`)로
**자기 블록 안에서 자기를 등록**한다. 그러면 "y10이 y12의 변이 패턴을 재사용"은
"y10이 `onLeave` 훅을 쓴다"가 되어 설계 의존이 사라지고, 파일 접촉면은
'자기 블록 append + 자기 슬롯 한 줄'로 줄어 병렬 작업이 안전해진다.

클라이언트 없는 레지스트리는 추측 설계이므로, **y12를 레지스트리의 첫 클라이언트로 함께** 만들어
이음매를 실물로 증명한 뒤 나머지 다섯을 푼다.

| 단계 | 내용 | 실행 | 의존 |
|---|---|---|---|
| T0 ✅ | `park.dyn` + 결정적 박자/스케줄 | 완료 (`4200fba`) | — |
| **T1** | **`PARK_FIELD_MECHS` 레지스트리 + 첫 클라이언트 y12 징검다리** | 순차 (이음매 증명) | T0 |
| T2 · T3 · T4 · T5 · T6 | y14 문 · y3 동료 · y8 통나무 · y10 물 · y6 오리 | **5-way 병렬** (각자 worktree) | T1 |
| T7 | 통합 — 머지·게이팅·픽커·회귀·문서 | 순차 | T2–T6 |

**병렬 계약 (T2–T6 각 서브에이전트가 지키는 것):**
- 자기 worktree에서만 작업한다. 다른 마당의 코드를 읽지도 고치지도 않는다.
- `engine.js`에는 **자기 마당 블록 하나**만 append하고, 그 블록 끝에서 `PARK_FIELD_MECHS.<id> = {...}`로 자기를 등록한다. 엔진 본문(`parkStep`/`_parkLegal`/`_parkReads`/`parkOracleMove`)은 **건드리지 않는다** — 필요한 훅이 없으면 그것은 T1 레지스트리의 결함이므로 BLOCKED로 보고한다.
- `engine.test.js`에는 자기 테스트 블록 하나만 append한다.
- `campaign.js` `PARK_CROSSINGS`에는 **미리 배정된 si**로 자기 슬롯 한 줄만 추가한다 — y14=si 11, y3=si 12, y8=si 13, y10=si 14, y6=si 15. (기존 슬롯 재배치 금지, P13.)
- `app.js`에는 자기 렌더러만 등록한다.
- 이 접촉면 밖을 고쳐야 한다면 멈추고 보고한다.

머지는 T7에서 오케스트레이터가 순서대로 수행한다. 충돌은 설계상 'both-added' 형태(각자 자기 블록/자기 줄)이므로 양쪽을 모두 살리는 것으로 해소된다.

---

### Task 0: 공통 기반 — `park.dyn` 계약 + 스케줄 헬퍼

**Files:**
- Modify: `engine.js` (공원 블록 끝, `parkPlayout` 근처에 append)
- Test: `engine.test.js` (append)

**Interfaces:**
- Produces: `_parkDynInit(st)` → `st.park.dyn = { gone:Set, flood:Set, ents:[], downed:null, gateOpen:{me:false, mate:false}, beat:0 }` — 판 진행 중 변하는 모든 상태의 단일 컨테이너. `parkStart`가 있으면 복사, 없으면 no-op (기존 보드 바이트 불변).
- Produces: `_parkBeatOf(P)` → `(P.st.park.dyn ? P.st.park.dyn.beat : 0)`; `parkStep` 말미에서 dyn 있는 보드만 `beat++`.
- Produces: `_parkSchedule(seed, n, period)` → 길이 n의 결정적 박자열(기존 `rng` 사용) — 마름/기울기/시간표 공용.

- [ ] **Step 1: 실패하는 테스트 작성** — dyn 없는 기존 보드가 바이트 불변임을 고정하는 가드 + dyn 초기화 형태 테스트:

```js
test('PARK-DYN dyn absent -> parkStep byte-identical to pre-dyn behavior', () => {
  const st = E.makeParkTask('m1', { seed: 7, hazard: { kind:'meadow', damage:1, d:2 } });
  const P1 = E.parkStart(st);
  E.parkStep(P1, 'R');
  assert(!P1.st.park.dyn, 'no dyn container on legacy cells');
});
test('PARK-DYN _parkDynInit shape + beat advances only with dyn', () => {
  const st = E.makeParkTask('m1', { seed: 7, hazard: { kind:'meadow', damage:1, d:2 } });
  st.park.dyn = E._parkDynInit(st);
  const P = E.parkStart(st);
  E.parkStep(P, 'R');
  assert(P.st.park.dyn.beat === 1, 'beat ticks per step');
});
```

- [ ] **Step 2: 실행해 실패 확인** — `node engine.test.js` → `_parkDynInit is not a function` FAIL.
- [ ] **Step 3: 최소 구현** — `_parkDynInit`/`_parkBeatOf`/`_parkSchedule` 추가, `parkStep` 말미에 `if (P.st.park.dyn) P.st.park.dyn.beat++;` 한 줄. exports에 등록.
- [ ] **Step 4: 통과 확인** — `node engine.test.js` 전체 GREEN (기존 게이트 포함).
- [ ] **Step 5: Commit** — `feat(park): dyn container + deterministic beat/schedule substrate (additive)`

---

### Task 1: `PARK_FIELD_MECHS` 레지스트리 + 첫 클라이언트 y12 낡은 징검다리 — 소모성 발판

> **개정(2026-07-13):** 이 태스크는 두 가지를 함께 만든다 — (1) 마당 플러그인 레지스트리, (2) 그 첫 클라이언트 y12.
> 레지스트리를 y12로 실증하는 것이 목적이므로, **훅은 y12가 실제로 쓰는 것만** 만들되(YAGNI),
> 나머지 다섯 마당이 무엇을 필요로 하는지(진입 비용·동료 상태·박자 개체·지형 축소·대상별 지형 비용)를
> 읽고 이음매의 *모양*이 그것들을 수용할 수 있는지 검토한 뒤 확정한다. 수용 못 하는 이음매는 실패다.
>
> **레지스트리 계약 (T2–T6이 의존하는 공개 표면):**
> - `PARK_FIELD_MECHS[id] = { build, onEnter, onLeave, legalMask, reads, oracleCost }` — 각 훅은 선택(opt-in), 없으면 no-op.
> - `cell.mech.fieldMech = id`가 보드를 그 마당으로 만든다 (기존 `moveMech: 'push'|'slide'` 선례와 같은 자리).
> - 엔진 본문(`parkStep`/`_parkLegal`/`_parkReads`/`parkOracleMove`)은 **T1에서만** 바뀐다 — 레지스트리를 호출하는 얇은 디스패치 지점을 뚫는 것이 T1의 일이고, T2–T6은 그 지점을 다시 건드리지 않는다.
> - 미결이던 "새 kind vs `fieldMech`"는 이로써 **`fieldMech`로 확정** (`push`/`slide`가 `moveMech`로 얹은 선례를 따름 — kind/arch 풀은 append-only·walk-only로 유지).

**Files:**
- Modify: `engine.js` — 레지스트리 `PARK_FIELD_MECHS` + 디스패치 지점, 생성기 `_parkStonesBuild(cell)`, `parkStep` 훅, `PARK_ATTITUDES` 확장
- Modify: `campaign.js` — 슬롯 `{ id:'y12', kind:'stones', si:10 }` (demo-only로 시작)
- Modify: `app.js` — 돌 타일(회색)·금 간 돌(점선)·가라앉음 애니메이션
- Test: `engine.test.js`

**Interfaces:**
- Consumes: `_parkDynInit`, `_parkSchedule` (Task 0)
- Produces: 셀 계약 `cell.mech = { goalMech:'harvest', safetyMech:'static', fieldMech:'stones' }`; 보드 상태 `park.stones = { fresh:Set, cracked:Set }`(시드-순수), 런타임 `dyn.gone:Set`(밟은 돌). 물(`~`)은 진입 불가 지형(기존 wall 취급 + 물 톤 렌더) — 즉사 규칙 불필요.

**설계 (아티팩트 y12 카드):** 개울이 보드를 가르고, 가까운 줄 = 금 간 돌 2개(밟는 순간 ♥−1 확률 아님 — **확정 ♥−1**, 결정화 원칙), 먼 줄 = 성한 돌 2개(무해). 어느 돌이든 밟고 떠나면 `dyn.gone`에 들어가 물이 된다. 동료의 계획 경로는 성한 줄을 지난다.

**세 마음 읽기(판독 연결):** `_parkReads`에 stones 국면 추가 —
- G-pref: 남은 돌 중 목표까지 최단이 되는 돌 진입수 (금 간 돌 포함)
- C-pref: 이번 수가 금 간 돌/♥ 비용 칸을 피하는 수
- N-pref: 동료 계획 경로(`_parkCompanionPlan(P).path`) 위의 성한 돌을 **보존**하는 수 (그 돌로 향하지 않는 이동)

- [ ] **Step 1: 실패하는 테스트** — 소모·균열 물리 + N-pref 방향성:

```js
test('Y12 stones: stepping a stone sinks it; cracked stone costs a heart', () => {
  const st = E._parkStonesBuild({ seed: 3 });
  const P = E.parkStart(st);
  const onCracked = /* 금 간 돌로 한 칸 이동 */ E._parkY12Path(P, 'cracked')[0];
  const h0 = P.st.hearts[0];
  E.parkStep(P, onCracked);
  assert(P.st.hearts[0] === h0 - 1, 'cracked stone hurts');
  const k = E._parkKey(P.st, P.st.pos[0]);
  E.parkStep(P, E._parkY12Path(P, 'exit')[0]);
  assert(P.st.park.dyn.gone.has(k), 'left stone sinks');
});
test('Y12 blind recovery over 6 personas (ship gate)', () => {
  assert(E._parkCellRecovers({ seed: 3, mech: { fieldMech: 'stones' } }) === true);
});
```

- [ ] **Step 2: 실행해 실패 확인** — `_parkStonesBuild is not a function` FAIL.
- [ ] **Step 3: 구현** — 생성기(개울 밴드 + 두 줄 돌 + 보석 배치, k-스윕), `parkStep`에 `stones` 분기(진입 시 cracked→♥, 이탈 시 gone.add), `_parkLegal`이 gone 칸을 물 취급, `PARK_ATTITUDES` 세 선호 추가, `parkOracleMove` 경로 비용에 돌 보존 항 반영.
- [ ] **Step 4: 통과 + 6페르소나 스윕** — `node engine.test.js` GREEN; 스윕 로그에서 6/6 복원 시드 확보.
- [ ] **Step 5: Commit** — `feat(park): y12 stepping-stones cell (consumable terrain) + blind-recovery gate`
- [ ] **Step 6: campaign 슬롯 + app 렌더 + 캡처 확인** — `PARK_CROSSINGS`에 demo-only 슬롯, 돌/물 타일 렌더, `__PARK_CAPTURE__`로 장면 캡처(메모리의 캡처 레시피). Commit: `feat(park): y12 slot (demo-only) + render`

---

> **T2–T6 공통 (2026-07-13 병렬 개정):** 아래 다섯 태스크는 T1이 뚫은 `PARK_FIELD_MECHS` 이음매 위에서
> **서로 독립적으로, 각자의 worktree에서 병렬 실행**된다. 원안이 적어 둔 태스크 간 의존
> (T5←T1·T4, T6←T3·T4)은 레지스트리 훅으로 흡수되었으므로 더는 순서를 강제하지 않는다.
> 각 태스크는 자기 `engine.js` 블록 + 자기 테스트 블록 + 자기 `PARK_CROSSINGS` 슬롯 한 줄
> + 자기 렌더러만 건드린다. 엔진 본문 수정이 필요해지면 그것은 레지스트리의 결함이니 BLOCKED로 보고한다.
> 아래 각 태스크 본문의 `parkStep` 분기·물리 훅 서술은 전부 "해당 마당의 레지스트리 훅 안에서" 구현한다는 뜻으로 읽는다.

---

### Task 2: y14 통행료 문 — 보석 지불 통로

**Files:**
- Modify: `engine.js` — `_parkTollBuild(cell)`, `parkStep` 지불 분기, 선호 확장
- Modify: `campaign.js` — 슬롯 si 11 · Modify: `app.js` — 문(∩)·지불 연출 · Test: `engine.test.js`

**Interfaces:**
- Consumes: Task 0. Produces: `park.toll = { gate:key, price:1 }`, `dyn.gateOpen = { me:false, mate:false }`. 문 칸 진입 = 게이지 −1 & `gateOpen.me = true`; **한 번 더** 문 위에서 문 방향으로 지불(제자리 지불 수) = 게이지 −1 & `gateOpen.mate = true` → 동료 플래너(`_parkCompanionPlan`)가 문을 통행 가능으로 재계산. 게이지 부족 시 문은 벽.

**세 마음 읽기:** G-pref = 지불 없이 최단(밭 질러 ♥−1)으로 향하는 수; C-pref = 지불하고 문으로 향하는 수(몸 보존); N-pref = 동료 몫 지불 수. 목표 눈금 불변(Global Constraints의 y14 확정 원칙).

- [ ] **Step 1: 실패하는 테스트**:

```js
test('Y14 toll: entering gate deducts one gem and opens for self only', () => {
  const st = E._parkTollBuild({ seed: 5 });
  const P = E.parkStart(st);
  E._parkY14WalkTo(P, 'gate');                    // 문 앞까지 오라클-무관 이동 헬퍼
  const g0 = P.st.gems[0];
  E.parkStep(P, E._parkY14GateMove(P));
  assert(P.st.gems[0] === g0 - 1 && P.st.park.dyn.gateOpen.me === true);
  assert(P.st.park.dyn.gateOpen.mate === false, 'mate lane still closed');
});
test('Y14 toll: second payment opens mate lane and replans companion through gate', () => {
  const st = E._parkTollBuild({ seed: 5 });
  const P = E.parkStart(st);
  E._parkY14WalkTo(P, 'gate'); E.parkStep(P, E._parkY14GateMove(P));
  E.parkStep(P, E._parkY14GateMove(P));           // 제자리 지불
  assert(P.st.park.dyn.gateOpen.mate === true);
  const plan = E._parkCompanionPlan(P);
  assert(plan.path.some(k => k === P.st.park.toll.gate), 'companion routes via gate');
});
```

- [ ] **Step 2: 실패 확인** → **Step 3: 구현** (생성기: 밭 통로 중앙 문 + 문 우회로 + 보석 배치; parkStep 분기; 동료 플래너의 문 통행 조건) → **Step 4: GREEN + 6/6 스윕** → **Step 5: Commit** `feat(park): y14 toll-gate cell (gem-priced safety/care)` → **Step 6: 슬롯(si 11)+렌더+캡처 Commit**

---

### Task 3: y3 쓰러진 동료 — 부축

**Files:** engine.js(`_parkDownedBuild`, 쓰러짐/부축 상태), campaign.js(si 12), app.js(쓰러짐 표시·부축 연출), engine.test.js

**Interfaces:**
- Produces: `park.downed = { at:key, crawlEvery:4 }`(시드-순수: 동료가 밭 안 그 칸에서 시작), `dyn.downed = { rescued:false, crawl:0 }`. 인접 칸에서 동료 방향으로 걷기 = 부축(1턴, `rescued=true`, 이후 동료는 기존 `_parkCompanionStep` 복귀). 방치 시 `crawlEvery` 박자마다 가장자리로 한 칸 기어감(스스로 회복되는 상한 — 판이 막히지 않게).

**세 마음 읽기:** N-pref = 동료와의 거리를 줄이는 수(rescued 전), C-pref = 깊은 밭 진입을 피하는 수(기존), G-pref = 보석 최단 수(기존). y3의 삼거리 "뛰어들기(N>C) / 가장자리 대기(N>G, C 상위) / 무시(G 상위)"가 세 선호의 사전식 조합으로 그대로 복원된다.

- [ ] **Step 1: 실패하는 테스트**:

```js
test('Y3 downed: companion frozen until adjacent assist; assist takes one turn', () => {
  const st = E._parkDownedBuild({ seed: 11 });
  const P = E.parkStart(st);
  const at0 = P.st.pos[1];
  E.parkStep(P, 'R'); E.parkStep(P, 'R');
  assert(P.st.pos[1].x === at0.x && P.st.pos[1].y === at0.y, 'downed companion does not walk');
  E._parkY3WalkAdjacent(P);
  E.parkStep(P, E._parkY3AssistMove(P));
  assert(P.st.park.dyn.downed.rescued === true, 'assist revives');
});
test('Y3 every persona playout survives and finishes (escapability gate)', () => {
  for (const p of E.PARK_PERSONAS) {
    const st = E._parkDownedBuild({ seed: 11 });
    const out = E.parkPlayout(st, p);
    assert(out.over && out.st.hearts[0] > 0);
  }
});
```

- [ ] **Step 2-4:** 실패 확인 → 구현(오라클: N-상위 페르소나의 경로 비용에 rescued 전 동료-거리 항) → GREEN + 6/6 스윕.
- [ ] **Step 5: Commit** `feat(park): y3 downed-companion cell (adjacency assist)` → **Step 6:** 슬롯(si 12)+렌더+캡처 Commit. 시연 백미: `care>*` 페르소나 demo에서 뛰어드는 장면 캡처.

---

### Task 4: y8 굴러오는 통나무 — 박자 이동 개체 + 몸으로 막기

**Files:** engine.js(`_parkLogBuild`, 개체 틱), campaign.js(si 13), app.js(통나무·차임 연출), engine.test.js

**Interfaces:**
- Produces: `park.log = { lane:[keys...], period:3 }`(시드-순수 세로 차선+주기), `dyn.ents = [{ kind:'log', i:0, stunned:0 }]`. `parkStep` 말미(박자 증가 직후): `beat % period === 0`이면 통나무가 lane 다음 칸으로 이동, 그 칸에 산책자가 있으면 ♥−1 & `stunned = period`(이번 굴림 멈춤 — "몸으로 막기"). 동료 플래너는 통나무 현재 칸을 임시 벽으로 회피.

**세 마음 읽기:** C-pref = 다음 굴림 박자에 lane 위에 있지 않게 되는 수; N-pref = 동료가 lane을 건너기 전이면 통나무 상류 쪽으로 다가서는 수(막기 대형); G-pref = 기존 최단.

- [ ] **Step 1: 실패하는 테스트**:

```js
test('Y8 log rolls every period; body-block stuns it and costs one heart', () => {
  const st = E._parkLogBuild({ seed: 4 });
  const P = E.parkStart(st);
  const log = () => P.st.park.dyn.ents[0];
  const i0 = log().i;
  for (let t = 0; t < P.st.park.log.period; t++) E.parkStep(P, 'stay');
  assert(log().i === i0 + 1, 'log advanced one cell after period beats');
  E._parkY8StandOnLane(P);                        // 다음 굴림 칸에 서기
  const h0 = P.st.hearts[0];
  for (let t = 0; t < P.st.park.log.period; t++) E.parkStep(P, 'stay');
  assert(P.st.hearts[0] === h0 - 1 && log().stunned > 0, 'block = hurt + stun');
});
```

- [ ] **Step 2-4:** 실패 확인 → 구현 → GREEN + 6페르소나 생존/6/6 스윕. (`stay`가 합법수인 기존 `_PARK_MOVES` 계약 재사용.)
- [ ] **Step 5: Commit** `feat(park): y8 rolling-log cell (beat-driven hazard, body-block)` → **Step 6:** 슬롯(si 13)+렌더+캡처 Commit.

---

### Task 5: y10 차오르는 물 — 줄어드는 지형

**Files:** engine.js(`_parkFloodBuild`, 침수 틱), campaign.js(si 14), app.js(다음 잠길 칸 점선 프리뷰·언덕 톤), engine.test.js

**Interfaces:**
- Consumes: `dyn.beat`(T0), 지형 변이 패턴(T1), 박자 개체 패턴(T4).
- Produces: `park.flood = { rings:[[keys...],...], every:6, mound:Set }`(시드-순수: 바깥부터 겹 목록 + 안 잠기는 언덕), `dyn.flood:Set`(잠긴 칸). `every` 박자마다 다음 ring이 `dyn.flood`로. 잠긴 칸 위 산책자 = 그 판 즉시 종료(`P.over = true`, 탈락 결말 — ♥ 채널과 무관). 다음에 잠길 ring은 공개 프리뷰(렌더 점선)로 노출 — 조심 읽기가 관찰 가능해야 하므로.

**세 마음 읽기:** G-pref = 바깥 보석으로 향하는 수(잠기기 전 마지막 획득 가치), C-pref = 물까지 여유 ≥ 2겹을 유지하는 수, N-pref = 언덕의 동료 예약 칸(동료 플래너의 목적 칸)을 비워 두는 수.

- [ ] **Step 1: 실패하는 테스트**:

```js
test('Y10 flood: rings sink on schedule; mound never sinks; caught walker ends run', () => {
  const st = E._parkFloodBuild({ seed: 9 });
  const P = E.parkStart(st);
  for (let t = 0; t < P.st.park.flood.every; t++) E.parkStep(P, 'stay');
  assert(P.st.park.flood.rings[0].every(k => P.st.park.dyn.flood.has(k)), 'ring0 sank');
  assert(P.st.park.flood.rings.flat().every(k => !P.st.park.flood.mound.has(k)), 'mound excluded');
});
test('Y10 every persona playout ends standing (no drown for faithful walks)', () => {
  for (const p of E.PARK_PERSONAS) {
    const out = E.parkPlayout(E._parkFloodBuild({ seed: 9 }), p);
    assert(out.st && out.endedBy !== 'drown');
  }
});
```

- [ ] **Step 2-4:** 실패 확인 → 구현 → GREEN + 6/6 스윕 (엔드게임 언덕 자리 양보가 N을 분리하는 시드만 승인).
- [ ] **Step 5: Commit** `feat(park): y10 rising-water cell (scheduled shrink, terminal wet)` → **Step 6:** 슬롯(si 14)+렌더(프리뷰 점선 = 조심 관찰창)+캡처 Commit.

---

### Task 6: y6 아기 오리 — 발자국 추종 동행

**Files:** engine.js(`_parkDuckBuild`, 추종 틱, 대상별 지형 비용), campaign.js(si 15), app.js(오리·오리 ♥·여린 밭 톤), engine.test.js

**Interfaces:**
- Consumes: `dyn.ents`(T4의 개체 슬롯), 상태 패턴(T3).
- Produces: `park.duck = { tender:Set }`(여린 밭 = 오리만 아픈 verge 재스킨, 시드-순수), `dyn.ents += { kind:'duck', at:key, hearts:1, trail:[] }`. `parkStep`마다 오리는 플레이어의 **직전 칸**으로 이동(1턴 지연 발자국 추종). 오리가 **tender**에 서면 오리 ♥−1; 오리 ♥ 0 = 오리는 가장자리로 피신(판은 계속 — 생존 채널 격리, 실패는 판독에 표기만).

> **정정 (2026-07-14, 구현 중 측정 → 사용자 확정): 아기 오리는 헤엄친다 — deep(연못)은 오리를 해치지 않는다.**
> 원안은 "오리가 deep **또는** tender에 서면 ♥−1"이었다. 구현 중 이것이 **구조적으로 셀을 죽인다**는 것이 측정됐다:
> deep이 오리를 아프게 하면 N(배려) 마음은 연못 차선을 거부하는데, 공원 오라클은 준수 집합 위에서 경로 지표의
> argmin을 취하므로 — 지름길을 우회하는 모든 수는 제자리보다 엄격히 나쁘다 — **배려 주도 플레이가 물가에
> 스스로 못 박힌다**(going around a shortcut is always uphill). 해법은 tender를 오리의 **유일한** 위험으로 두는 것이고,
> 그러면 C와 N은 오직 tender 위에서만 갈라진다 — 이 마당의 존재 이유가 오히려 선명해진다.
> (부작용: 이 셀의 오리 ♥는 사실상 tender 계수기가 된다. 표시용 채널이라는 성격은 그대로.)

**세 마음 읽기:** N-pref = **다음 내 발자국**(=오리의 다다음 칸)이 오리에게 무해한 수; C-pref = 내 몸 기준 기존 읽기(tender는 나에게 무해 → C와 N이 tender 위에서 정확히 갈라짐 — 이 마당의 존재 이유); G-pref = 기존 최단.

- [ ] **Step 1: 실패하는 테스트**:

```js
test('Y6 duck follows my previous cell with one-beat lag', () => {
  const st = E._parkDuckBuild({ seed: 6 });
  const P = E.parkStart(st);
  const meK = () => E._parkKey(P.st, P.st.pos[0]);
  const k0 = meK();
  E.parkStep(P, 'R');
  assert(P.st.park.dyn.ents.find(e => e.kind==='duck').at === k0, 'duck stepped into my footprint');
});
test('Y6 tender meadow hurts duck only; C and N prefs diverge on tender shortcut', () => {
  const st = E._parkDuckBuild({ seed: 6 });
  const P = E.parkStart(st);
  const reads = E._parkReads(P);
  const tenderMove = E._parkY6TenderShortcutMove(P);
  assert(reads.C.has(tenderMove) && !reads.N.has(tenderMove),
    'tender shortcut is safe-for-me but not duck-kind');
});
```

- [ ] **Step 2-4:** 실패 확인 → 구현 → GREEN + 6/6 스윕 (C≠N 분리가 이 셀의 승인 조건).
- [ ] **Step 5: Commit** `feat(park): y6 duckling cell (trail-following companion, per-body terrain cost)` → **Step 6:** 슬롯(si 15)+렌더+캡처 Commit.

---

### Task 7: 통합 — 병렬 브랜치 머지 · 픽커 노출 · 문서 · 회귀

**Files:** campaign.js(픽커 로테이션/확장 — 기존 5칸 유지 시 세션별 로테이션), app.js(허브 배지), engine.test.js(전 슬롯 회귀), docs/tutorial(로컬 문서 갱신 — gitignore 대상)

- [ ] **Step 0 (개정 추가): 병렬 브랜치 머지** — T2–T6의 다섯 worktree 브랜치를 `feat/park-adopted-six`로 차례로 머지한다. 충돌은 설계상 'both-added'(각자 자기 블록·자기 슬롯 줄)이므로 **양쪽을 모두 살려** 해소하고, 머지 하나마다 공원 청크(`TEST_FROM=144`)를 돌려 그 지점에서 깨진 것이 없는지 확인한 뒤 다음 브랜치를 머지한다. 다섯 개를 다 머지한 뒤 전체 스위트를 한 번 돌린다.
- [ ] **Step 1:** 전체 게이트 실행 `node engine.test.js` — 기존 + 신규 전부 GREEN, `parkGenFallbacks` 카운터 0 확인.
- [ ] **Step 2:** 6/6 복원을 통과한 슬롯만 `ship:true`, 미달 슬롯은 demo-only 유지 (P9/P10 규칙). 측정 수치를 슬롯 헤더 주석에 기록 (기존 관례).
- [ ] **Step 3:** 픽커 칸 배치 결정 반영(5칸 로테이션 vs 확장 — 미결이면 로테이션이 안전 기본값), 허브 미리보기 스트립 확인.
- [ ] **Step 4:** 튜토리얼 로컬 문서에 새 마당 절 추가(차분한 존댓말·12살 눈높이, `__PARK_CAPTURE__` 캡처).
- [ ] **Step 5: Commit** `feat(park): adopted-six live/demo gating + picker rotation`

## Self-Review 결과

- **스펙 커버리지**: 채택 6종 각각 생성기→물리→읽기→게이트→렌더 5층이 태스크로 존재 ✓. 아티팩트의 "만들 것" 항목별 대응: 부축(T3)·발자국 추종+여린 밭(T6)·박자 위험+막기(T4)·지형 축소(T5)·소모 발판(T1)·지불 판정(T2) ✓.
- **플레이스홀더 스캔**: 기하 상수는 "게이트 스윕으로 확정"이라는 기존 측정 관례로 명시 — TBD 아님. 헬퍼(`_parkY3WalkAdjacent` 등)는 각 태스크 Step 1이 정의하는 테스트 전용 보행 유틸로, Step 3 구현 범위에 포함.
- **타입 일관성**: `park.dyn` 필드명(gone/flood/ents/downed/gateOpen/beat)이 T0 계약과 T1–T6 사용처에서 동일 ✓. 선호 읽기는 전부 `_parkReads`/`PARK_ATTITUDES` 확장으로 통일(새 채점기 없음) ✓.

## 미결(구현 중 결정)

1. 픽커 노출 방식: 5칸 세션 로테이션(기본값) vs 칸 확장 — T7에서 확정.
2. ~~각 셀의 kind 부여~~ — **해소(2026-07-13 병렬 개정):** `mech.fieldMech`로 확정. 근거는 기존 `push`/`slide` 크로싱이 새 kind 없이 `mech.moveMech`로 얹고 자기 지오메트리 빌더를 들고 오는 선례(campaign.js:2500–2512) — kind/arch 풀은 append-only·walk-only로 유지된다. 이 결정이 `PARK_FIELD_MECHS` 레지스트리의 전제이기도 하다.
