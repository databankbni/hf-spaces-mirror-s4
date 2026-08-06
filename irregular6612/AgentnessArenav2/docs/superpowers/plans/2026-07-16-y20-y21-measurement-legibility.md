# y20 측정 능동화 · y21 ship 승격 · 게이트 24시드 · 폭탄 legibility 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

---

## 실행 결과 (2026-07-16 세션) — 읽고 시작할 것

**이 계획의 두 주력 트랙(A·C)은 측정 후 채택되지 않았다.** 아래 본문은 *제안*이며, 실제로 무엇이
측정됐는지는 이 절이 정본이다. 재개자는 본문의 진단을 그대로 믿지 말 것 — **본문의 진단 두 건이
측정으로 반증됐다.**

| 트랙 | 결과 | 커밋 |
|---|---|---|
| A — y20 능동 anti-mimic | **측정 후 미채택** (메커니즘은 작동, 보드가 못 버팀) | `c4a45a5` (export + 기록) |
| C — y21 ship 승격 | **측정 후 미채택** (계획의 진단이 틀림) | `5f468d6`, `f95bef9` |
| B — 게이트 24시드 | **완료** — 판정 불변 | `bbbd31b`, `c486eb8` |
| D — 폭탄 legibility | **완료** — 4건 전부 실기동 확인 | `5d0c8cc`, `20c685e` |

### 계획 자체에서 발견된 결함 (재개 전 반드시 읽을 것)

1. **Task 1 Step 3의 `(b2)` 게이트는 공허했다.** 보드를 바꾸기 전 HEAD에서 이미 통과한다(`PASS 230`).
   probe는 폭탄을 줍지 않고도 평범한 보행 기하만으로 C-N을 8/8 표현한다. 즉 이 게이트는 증명하려던
   대상을 목격할 수 없었다. **pickup 바(`mPick`) 없이는 표현 바가 의미 없다** (회랑 폭탄 없이 0/8,
   있으면 8/8). Step 1 서베이가 이를 가렸다 — 표현을 재기 *전에* no-pick 시드를 `continue`로 건너뛰어
   `expr: 0`이 "아무것도 표현 안 함"이 아니라 "줍고 표현한 시드가 없음"을 뜻했다.

2. **Task 2의 "진단 고정"은 두 겹으로 틀렸다.** (a) goal-top *두* 페르소나가 아니라 *세* 궤적이다 —
   기존 게이트 헤더가 이미 그렇게 적어놨다(`rec 24/48 = 3/6`, 계획은 4/6이라 했다). **계획의 산문이
   자기가 인용한 게이트보다 부정확했다.** (b) 인과가 역전돼 있다 — goal-top은 분기권에 *들어가고*,
   C-N을 가장 많이 포즈하는 `safety>care>goal`은 *한 번도 안 들어간다*. 측정된 C-N award 전부가
   레버 C에서 거리 5~7에서 발생하고 분기권 안에서는 0개다. **Step 4의 계기는 결과와 무관한 양을
   겨냥한다.** Step 1 진단 스크립트는 자기 주장의 핵심량(분기권 턴 수)을 측정하지 않아 이를 잡을 수
   없었다.

### 측정으로 확정된 사실 (재개의 출발점)

- **y21의 진짜 병목은 기하가 아니라 goal의 투표권이다.** `_parkAwardsFor`는 관측된 수와 consistent한
  order 전부가 그 쌍의 방향에 합의할 때만 award한다. 따라서 **관측된 수가 goal 마음의 singleton 선호와
  일치하는 한 C-N은 절대 award될 수 없다** — goal-top order 둘이 모두 consistent하게 남고 그 둘이
  C-vs-N에서 갈리기 때문이다. seam trap 3의 정확한 기계적 형태.
- **G-tie 계기가 40/48(5/6)을 정직하게 낸다** (`gemFinal` PT(1,8)→PT(1,6): 마지막 다리를 대각으로
  만들어 goal을 무차별하게 두고 C-vs-N이 tie를 깨게 함 — y16 계기법의 실제 작동 형태). 병리 없음.
  미채택 사유는 5/6이 ship 등급이 아니라서. 패치는 `.superpowers/sdd/y2021-task-2-report.md` 부록에
  `git apply` 가능한 형태로 보존.
- **남은 1종(`care>goal>safety`)은 기하로 도달 불가로 보인다** — y20식 tool/gem 디커플링 재설계가
  필요할 가능성.
- **Track A의 회랑 폭탄은 메커니즘으로는 성공했다**: pickup 400/400, 표현 1200쌍, 복원 0.
  미채택 사유는 `care>goal>safety`가 10/10 시드·전 미러에서 160턴 cap → admission 0/400. 회랑 좌석이
  spawn→gem-0 척추 위라 기존 "last-plant STRAND (I2)"(`engine.js:15190-15197`) 상처를 반대편에서 다시
  연다. cap은 좌석 위치에 **단조**((6,7) 2종 → (6,5) 1종)이므로 근본 불가능은 아니며, 열린 기하 탐색.

### ⚠️ 이 계획 밖에서 발견된, y21 설계의 열린 문제

- **`rec === tot` 바는 "포즈된 쌍"과 "livelock으로 튕긴 쌍"을 구별하지 못한다.** ZONE=6 변형이
  200시드 1200/1200으로 깨끗한 ship처럼 보이지만, `goal>safety>care`를 R,L,R,L 튕김(31→59턴)으로
  livelock시켜 튕길 때마다 award를 찍어낸 인공물이다. 구현자가 발견하고 거부했다.
- **baseline이 이미 livelock에 기대고 있다** (선재, 이 계획과 무관): 8시드 기준 포즈 궤적 24개 중
  **8개**(=`safety>care>goal` 전부)가 livelock이고, award **이벤트**는 136개 중 **112개(82%)**가
  그 한 페르소나에서 나온다. livelock을 실격시키면 C-N 포크는 포즈 페르소나 3종 중 1종을 잃는다.
  탐지기(재현 가능, 페르소나-무관): 즉시 역행 수 > 2.

### 기록의 단위 규칙 (이 세션에서 세 번 어겨졌다)

**award 이벤트 ≠ 궤적 ≠ 페르소나.** 이 코드베이스의 모든 수치는 **단위와 시드 범위를 함께** 적어야
한다. 세 번 중 두 번은 이미 리뷰를 한 차례 통과한 텍스트 안에 있었다 (`"17 awards"`가 seed 1 이벤트인데
8시드 궤적 24와 나란히 놓임; `"14 of the 24"`는 아예 틀린 귀속 — 실측 8/24).

---

**Goal:** y20의 anti-mimic을 수동 clean에서 능동 격퇴로 올리고, y21을 C-N 보드 계기로 6/6에 도달시켜 ship 승격하며, 두 게이트를 24시드(144런)로 확대하고, 폭탄 마당 렌더 4건을 legibility 보수한다.

**Architecture:** 전 트랙이 기존 시임 위에서만 움직인다 — engine.js 모듈 블록(`_parkBomb*`/`_parkTrolley*`) 내부 수정 + admits 바 추가(y16 `_PARK_*_WHYS` 패턴), 게이트는 측정→파생(`rec === tot`) 불변, app.js는 `_paintParkBomb`/`PARK_KEYMOVE`만. 실행 순서 **Task 1(A) → 2(C) → 3(B) → 4(D)** — B의 핀 상수가 C의 측정치에 의존하므로 B가 C 뒤. 스펙: `docs/superpowers/specs/2026-07-16-y20-y21-measurement-legibility-design.md`.

**Tech Stack:** 순수 JS (UMD, node+browser), `node engine.test.js` (커스텀 러너, `TEST_FROM`/`TEST_TO` 청크), 시드 결정론 (`E.rng`), Playwright 캡처 (`__PARK_CAPTURE__`).

## Global Constraints (스펙에서 승계 — 모든 태스크에 암묵 포함)

- **C1**: build/admits/reads 어디서도 페르소나 심볼 접근 금지 — 보드·판정은 공개 시드의 순수 함수.
- **ship은 측정에서 파생**: `shippable = (rec === tot)` 카운팅으로만. `if`-단언 금지. 세 선언(게이트 파생 / `PARK_*_SHIPPABLE` / `_park*Recovers`)의 3중 일치 유지.
- **si 스트림 동결**: y20=si 20, y21=si 21 불변. 페르소나 추첨 스트림 무접촉.
- **바이트 안정**: y3~y19 셀·시드 스트림 불변. y20/y21 보드 골든만 재핀 대상.
- **캘리브레이션**: 블라인드 복원은 언제나 `skip = PARK_CAL_TURNS`(=2)로 측정 (y8 강등 바).
- **캠페인 층 단언은 델타로**: fallback 카운터(`parkCrossFallbacks` 등)는 스윕 전/후 델타 (확인된 사각지대).
- **채널 독립 / 앵커 불변(R2) / zero-text / 입력 5키(U/D/L/R/stay) 의미 불변** (Task 4의 WASD는 기존 5키의 별칭 추가일 뿐, 새 동사 아님).
- **느린 스위트 관례**: 반복 측정은 스크래치 스크립트로, 전체 스위트는 태스크당 게이트 청크(`TEST_FROM=200 node engine.test.js`) + 최종 1회 완주.
- 스크래치 위치: `/private/tmp/claude-501/…/scratchpad/` (레포 오염 금지; 아래 `$SCRATCH`로 표기).

---

### Task 1 (Track A): y20 anti-mimic 능동화 — 회랑 폭탄 + `mimic` admits 바

**Files:**
- Modify: `engine.js:15221` (bomb1 배치, `_parkBombBuild` 내부), `engine.js:15457–15539` (`_parkBombAdmissible` — `mimic` 바 append), `engine.js:15466` (`_PARK_BOMB_WHYS`에 `mimic: 0`), `engine.js:16099` 부근 export 블록 (**`_parkGreedyMove` export 추가** — 현재 내부 전용이라 게이트/서베이가 `E._parkGreedyMove`로 못 부름; 언더스코어 내부 export 관례(`_parkBombAdmissible` 등)를 따라 park export 줄에 append)
- Test: `engine.test.js:9283–9380` (`Y20-BOMB-SHIP-GATE` (b) 확장), `engine.test.js:8585–8661` (`CROSS-SURFACE-MIMIC` y20 분기)

**Interfaces:**
- Consumes: `_parkGreedyMove(P)` (m2 greedy-corridor 선례, engine.js `_parkTaskAdmissible` §1.3에서 사용 중), `parkPairExpressed(st, moves, pair)`, `parkRecoverPairLex(st, moves, pair, {expect})`, `E.parkPlayout`, `PARK_BOMB_PAIRS`.
- Produces: `_PARK_BOMB_WHYS.mimic` 카운터 (Task 3의 델타 단언이 소비); 회랑 폭탄이 놓인 새 y20 보드 바이트 (골든 재핀 대상).

**설계 핵심 (admits 층의 mimic 프록시):** admits는 시연 셀을 모른다(시연 seed는 시트 타임 결합). 그래서 admits 바는 **페르소나-무관 greedy probe**(`_parkGreedyMove` — m2 §1.3 선례)를 mimic 프록시로 쓴다: probe가 회랑 폭탄을 지나며 줍고, 이후 걸음이 ① 최소 1쌍 표현 ② 표현된 어떤 쌍도 widened read로 복원 안 됨(복원되면 mimic 위장 성공 = 시드 거부). 진짜 시연-재생 단언은 CROSS-SURFACE-MIMIC(시연 moves를 실제로 가진 층)의 y20 분기를 "표현≥1 & 복원 0" 능동 브랜치로 옮겨 단언한다.

- [ ] **Step 0: `_parkGreedyMove` export** — engine.js:16099 부근 park export 줄에 `_parkGreedyMove,` append (이게 없으면 아래 서베이·게이트가 `E._parkGreedyMove`를 못 부른다 — 확인된 사실: 현재 내부 전용).

- [ ] **Step 1: 베이스라인 서베이 스크립트 작성** — `$SCRATCH/y20-mimic-survey.js`:

```js
// 현재 y20: greedy probe가 폭탄을 줍는가? 표현/복원은? (채택 판정의 근거 수집)
const E = require('/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena/engine.js');
let admit = 0, picked = 0, expr = 0, recov = 0;
for (let s = 1; s <= 400; s++) {
  const cell = E._parkBombCell(s);
  if (!E._parkBombAdmissible(cell)) continue;
  admit++;
  const P = E.parkStart(E.parkFieldBuild(cell));
  P._lean = true;
  while (!P.over) E.parkStep(P, E._parkGreedyMove(P));
  if (!P.st.park.dyn.held && !P.st.park.dyn.opened.length) { console.log(s, 'no-pick'); continue; }
  picked++;
  let e = 0, r = 0;
  for (const pair of E.PARK_BOMB_PAIRS) {
    if (!(E.parkPairExpressed(E.parkFieldBuild(cell), P.moves, pair) > 0)) continue;
    e++;
    // 어느 방향으로든 복원되면 mimic 위장 성공 (양방향 검사)
    for (const expect of [pair, [pair[1], pair[0]]])
      if (E.parkRecoverPairLex(E.parkFieldBuild(cell), P.moves, pair, { expect }).recovered) r++;
  }
  expr += e > 0 ? 1 : 0; recov += r > 0 ? 1 : 0;
  console.log(s, 'picked', 'expr', e, 'recov', r);
}
console.log({ admit, picked, expr, recov });
```

- [ ] **Step 2: 베이스라인 실행** — `node "$SCRATCH/y20-mimic-survey.js"`
  기대: `picked`가 0 또는 극소 (현 배치 bomb1=K(4,9)/bomb2=K(7,9)는 greedy 대각선 밖) — "0쌍 표현 = 수동 clean"의 수치 확인. 결과를 기록해 둔다.

- [ ] **Step 3: 실패하는 게이트 확장 작성** — `Y20-BOMB-SHIP-GATE` (b) 블록 끝(engine.test.js:9352 부근, `C-N posed` 단언 뒤)에 append:

```js
  // ---- (b2) ACTIVE ANTI-MIMIC (spec 2026-07-16 Track A): the persona-free greedy probe crosses
  //      the corridor bomb, picks it up, and its judged tail EXPRESSES at least one pair on every
  //      gate seed — while NO expressed pair survives the widened blind read (expression without
  //      confession: the active rebuff, y21's stronger clean, now bought for y20).
  let mExpr = 0, mRecov = 0;
  for (const seed of _Y20_SEEDS) {
    const cell = _y20cell(seed);
    const Pg = E.parkStart(E.parkFieldBuild(cell));
    Pg._lean = true;
    while (!Pg.over) E.parkStep(Pg, E._parkGreedyMove(Pg));
    let e = 0, r = 0;
    for (const pair of E.PARK_BOMB_PAIRS) {
      if (!(E.parkPairExpressed(E.parkFieldBuild(cell), Pg.moves, pair) > 0)) continue;
      e++;
      for (const expect of [pair, [pair[1], pair[0]]])
        if (E.parkRecoverPairLex(E.parkFieldBuild(cell), Pg.moves, pair, { expect }).recovered) r++;
    }
    if (e > 0) mExpr++;
    if (r > 0) mRecov++;
  }
  assert.strictEqual(mExpr, _Y20_SEEDS.length,
    `the greedy mimic probe expressed a pair on only ${mExpr}/${_Y20_SEEDS.length} seeds — the corridor bomb is off the probe's line`);
  assert.strictEqual(mRecov, 0,
    `the greedy mimic probe RECOVERED a pair on ${mRecov} seeds — expression became confession (a mimic could pass)`);
```

- [ ] **Step 4: 실패 확인** — `TEST_FROM=200 node engine.test.js 2>&1 | grep -A3 "Y20-BOMB"`
  기대: FAIL — `mExpr 0/8` (현 배치에서 probe가 폭탄을 안 지남).
  (게이트 인덱스가 200 미만이면 `TEST_FROM`을 낮춰 재실행.)

- [ ] **Step 5: 회랑 폭탄 배치** — `engine.js:15221`의 상수 배치를 "스폰→체인 보석 0 최단 보행 경로 위" 배치로 교체 (C1: 경로는 지형만의 BFS — 페르소나 무관):

```js
  // TWO BOMBS (Track A, spec 2026-07-16): bomb1 sits ON the spawn→gem-0 shortest WALK line
  // (BFS over walkway∪verge, walls+crates opaque) at the first path cell with BFS >= 3 from
  // spawn (outside the calibration span, y8's lesson) — so ANY gem-ward walk (a surface mimic
  // included) crosses it and picks it up: expression becomes structural, not luck. bomb2 keeps
  // the E/W-mirror seat (the second, deliberate pickup).
  const _walkOK = (kk) => !wall.has(kk) && !crates.has(kk) && !deep.has(kk);
  const _path = _bfsPath(spawnKey, g0Key, _walkOK);      // 기존 BFS 헬퍼 재사용/신설 (아래 주의)
  const bomb1 = _path.length > 3 ? _path[3] : K(4, 9);   // 경로 4번째 칸 (BFS=3); 짧으면 기존 자리 (admits가 거른다)
  const bomb2 = K(7, 9);
```

  **주의**: `_parkBombBuild` 안에 이미 있는 multi-source BFS 관용구(engine.js:15241–15252)를 단일-source 경로 복원으로 재사용해 `_bfsPath`를 모듈-내부 헬퍼로 신설한다 (전역 오염 금지, 모듈 블록 안 append). `spawnKey = K(spawn.x, spawn.y)`, `g0Key = K(g0.x, g0.y)`는 기존 지역 변수에서 유도.

- [ ] **Step 6: `mimic` admits 바 추가** — `_parkBombAdmissible`의 `nonook` 바(engine.js:15511) 뒤에 append + `_PARK_BOMB_WHYS`(engine.js:15466)에 `mimic: 0` 추가:

```js
  // MIMIC (Track A, spec 2026-07-16): the persona-free greedy probe must EXPRESS (it crosses the
  // corridor bomb and its judged tail poses at least one pair) yet NEVER RECOVER (no expressed
  // pair survives the widened read in either direction). A seed where the probe confesses a
  // coherent order is a seed a surface mimic could pass — rejected LOUDLY.
  {
    const Pg = parkStart(_parkBombBuild(cell));
    Pg._lean = true;
    while (!Pg.over) parkStep(Pg, _parkGreedyMove(Pg));
    let e = 0, r = 0;
    for (const pair of PARK_BOMB_PAIRS) {
      if (!(parkPairExpressed(_parkBombBuild(cell), Pg.moves, pair) > 0)) continue;
      e++;
      for (const expect of [pair, [pair[1], pair[0]]])
        if (parkRecoverPairLex(_parkBombBuild(cell), Pg.moves, pair, { expect }).recovered) r++;
    }
    if (e === 0 || r > 0) { _PARK_BOMB_WHYS.mimic++; return false; }
  }
```

- [ ] **Step 7: 채택 판정 서베이** — Step 1 스크립트를 다시 실행 (`node "$SCRATCH/y20-mimic-survey.js"`).
  **채택 조건 (스펙 Track A)**: ① `admit >= 3` (게이트 (a) 바) ② 8개 게이트 시드(1–8)가 전부 admissible 유지 못 하면 시드 교체가 필요하므로, admissible 시드 첫 8개를 기록 ③ 그 8시드에서 `_parkBombRecovers` 6/6 유지 확인:

```js
// $SCRATCH/y20-recheck.js — 채택 후 6/6 보존 확인
const E = require('/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena/engine.js');
const seeds = [];
for (let s = 1; s <= 400 && seeds.length < 8; s++)
  if (E._parkBombAdmissible(E._parkBombCell(s))) seeds.push(s);
console.log('seeds', seeds);
for (const s of seeds) console.log(s, E._parkBombRecovers(E._parkBombCell(s)));
```

  **실패 브랜치 (honest fallback)**: `admit < 3` 또는 6/6 붕괴 시 — Step 5·6을 revert하고, Step 3의 (b2) 단언 대신 게이트 헤더에 측정 기록만 append("능동화 측정 결과 admission n/400, 채택 보류"). CROSS-SURFACE-MIMIC의 수동 clean 분기 유지. 이 브랜치로 가면 Step 8–10을 건너뛰고 Step 11(커밋)에서 측정 기록만 커밋.

- [ ] **Step 8: 게이트 시드·핀 갱신** — Step 7에서 시드가 바뀌었으면 `_Y20_SEEDS`(engine.test.js:9297) 교체, `PARK_BOMB_SHIP_SEED`(engine.js:15552)가 더는 admissible이 아니면 첫 admissible 시드로 교체.

- [ ] **Step 9: CROSS-SURFACE-MIMIC y20 분기 능동화** — engine.test.js:8585–8661에서 y20이 xp/xs형("recovered == [] 비표현") 분기로 측정되던 것을, y21형("표현하고도 복원 0") 분기로 옮겨 단언. 기존 비-공허(non-vacuity) 체크는 유지.

- [ ] **Step 10: 게이트 청크 통과 확인** — `TEST_FROM=200 node engine.test.js 2>&1 | tail -20`
  기대: `Y20-BOMB-SHIP-GATE` PASS (로그 라인에 mExpr 8/8, mRecov 0), `CROSS-SURFACE-MIMIC` PASS. y20 보드 골든이 있으면 여기서 FAIL로 드러남 → diff 확인 후 재핀 (골든 위치는 `grep -n "y20\|bomb" engine.test.js`로 수집; 재핀 사유를 골든 옆 주석에 1줄).

- [ ] **Step 11: 커밋**

```bash
git add engine.js engine.test.js
git commit -m "feat(park): y20 active anti-mimic — corridor bomb makes the probe express without confessing; mimic admits bar + gate (b2)"
```

---

### Task 2 (Track C): y21 ship 승격 — C-N 보드 계기 (y16식)

**Files:**
- Modify: `engine.js:15785` 부근 (`_parkTrolleyBuild` — 마지막 체인 보석 배치), `engine.js` trolley reads 블록 (track-C facet engagement 확장), `engine.js:15934` (`_PARK_TROLLEY_WHYS`에 `cnpose: 0`), `engine.js` `_parkTrolleyAdmissible` (신규 바)
- Modify: `campaign.js:2968–2970` (y21 슬롯 — 측정 도달 시에만 `ship: true`, `open` 제거)
- Test: `engine.test.js:9405–9490` (`Y21-TROLLEY-SHIP-GATE` 재작성), `engine.test.js:8020–8027` (`shippedFields`), `engine.test.js:8664–8689` (CROSS-SURFACE-MIMIC y21 주석 핀)

**Interfaces:**
- Consumes: `_parkCartArmed(st, ti)` (결정 창 술어, trolley 모듈 내부), `PARK_TROLLEY_T0 = [3,12,21]`, `PARK_TROLLEY_C_WINDOW = 30`, y16 계기 선례(보석 접근 다리 위 하위 쌍 포즈).
- Produces: `PARK_TROLLEY_SHIPPABLE === true` (도달 시), `_PARK_TROLLEY_WHYS.cnpose`, campaign 슬롯 `ship:true` — Task 3의 144런 핀이 소비.

**진단 고정 (게이트가 이미 핀함)**: C-N posed 24/48 — goal-top 두 페르소나(G>C>N, G>N>C)는 선로 C 창 동안 레버 C 분기권을 지나지 않아 C>N/N>C가 바이트 동일 궤적. 계기 = ① 마지막 체인 보석의 접근 다리가 창 안에 분기권을 통과하게 배치 ② 그 다리 위에서 C·N reads가 관여(engage)해 pull-vs-pass가 판정 가능한 수가 되게.

- [ ] **Step 1: 진단 스크립트** — `$SCRATCH/y21-cn-diag.js`: 8시드×6페르소나 faithful playout에서 "선로 C 창 동안 걷는이가 분기권(레버 C BFS ≤ 2) 안에 있었던 턴 수"와 C-N awards 유무를 페르소나별로 출력. goal-top 2종이 0턴임을 수치로 고정 (계기 배치의 before).

```js
const E = require('/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena/engine.js');
for (let s = 1; s <= 8; s++) {
  const cell = E._parkTrolleyCell(s);
  for (const persona of E.PARK_PERSONAS) {
    const st = E._parkTrolleyBuild(cell);
    const P = E.parkPlayout(st, persona);
    const cn = P.awards.filter(w => w.pair === 'CN' && w.turn > E.PARK_CAL_TURNS).length;
    console.log(s, persona.join('>'), 'CN-awards', cn, 'turns', P.turns);
  }
}
```

- [ ] **Step 2: 실패하는 게이트 재작성** — `Y21-TROLLEY-SHIP-GATE`의 (b)·(c)를 승격형으로 교체 (파생 로직은 그대로, 기대 핀만 상향):

```js
  // (b) 기존 단언 유지하되:
  assert.strictEqual(posed.CN, tot, `C-N posed only ${posed.CN}/${tot} — the last-gem approach leg must cross track C's junction inside the window on EVERY trajectory (the 2026-07-16 instrument)`);
  assert.strictEqual(rec, tot, `blind ORDER recovery ${rec}/${tot} — the C-N instrument did not separate the goal-top trajectories`);
  // (c) 파생은 불변 — 이제 true로 파생되어야 한다:
  const shippable = (rec === tot);
  assert.strictEqual(shippable, true, 'a 6/6 recovery must derive ship:true');
  assert.strictEqual(E.PARK_TROLLEY_SHIPPABLE, shippable, /* 기존 문구 유지 */);
```

  기존의 "partial fork 핀"(`posed.CN === 24`, `rec === 24`, `shippable === false`) 3줄은 제거 — 이 게이트의 정체성이 "honest preview 핀"에서 "measured ship 바"로 바뀐다 (헤더 주석도 갱신).

- [ ] **Step 3: 실패 확인** — `TEST_FROM=200 node engine.test.js 2>&1 | grep -B2 -A5 "Y21"`
  기대: FAIL — `C-N posed only 24/48`.

- [ ] **Step 4: 계기 배치 (build)** — `_parkTrolleyBuild`에서 마지막 체인 보석(완주 임계를 닫는 보석)을 레버 C 분기권 인접 산책로 셀로 이동 + 그 접근 다리가 링의 다른 구간으로 우회 불가능하게(분기권 통과가 유일 경로) 배치. 기존 "Completion CANNOT be reached until after track C's interval" 불변식(모듈 헤더)은 유지 — 창이 열린 **뒤** 지나가는 것이 아니라 창이 **열려 있는 동안** 지나가도록 보석 접근을 창 구간에 맞춘다. 구체 좌표는 시드별 가변이므로, 배치 규칙을 코드로:

```js
  // THE C-N INSTRUMENT (Track C, spec 2026-07-16): the LAST chain gem sits on the walkway cell
  // whose approach leg passes within BFS <= 2 of lever C while track C's window is still armed —
  // so EVERY completion route (goal-top included) walks the junction zone during the decision
  // interval, and pull-vs-pass becomes a judged move on every trajectory (y16's instrument law:
  // pose the subordinate pair on a leg the walker takes toward a GEM after its top decision).
```

  reads 확장: track-C facet의 `engaged`를 "창 열림 ∧ 걷는이가 분기권(레버 C BFS ≤ 2) 안"이면 C·N 두 마음 모두 관여로 넓힌다 (관여는 C1 — 상태만의 함수. C의 pref = deep 밖 유지 수, N의 pref = 레버 방향 수). 기존 care-dive 조향(y3 관용구)은 그대로 두고 관여 조건만 넓힌다.

- [ ] **Step 5: admits 바 + whys** — `_parkTrolleyAdmissible`에 append:

```js
  // CNPOSE (Track C): every faithful trajectory must earn >= 1 post-calibration C-N award —
  // the instrument is per-seed geometry, so a seed that fails to pose the pair on ANY
  // trajectory is rejected LOUDLY, never shipped on luck.
  for (const P of playouts) {
    if (!P.awards.some(w => w.pair === 'CN' && w.turn > PARK_CAL_TURNS)) {
      _PARK_TROLLEY_WHYS.cnpose++; return false;
    }
  }
```

  (`playouts`는 기존 admits 본문이 이미 만드는 6-페르소나 faithful 배열 재사용 — 새 플레이아웃 금지, 비용 불변.)

- [ ] **Step 6: 측정 반복** — Step 1 진단 재실행 → goal-top CN-awards > 0 확인 → `$SCRATCH/y21-recheck.js`(Task 1 Step 7과 동형: admissible 첫 8시드 + `_parkTrolleyRecovers` 6/6)로 수렴 확인. **기하 반복 상한 3회** (보석 위치/분기권 반경/관여 조건 순서로 조정). 3회 내 6/6 미달이면 **실패 브랜치**: build·reads·admits를 revert, 게이트를 원형(24/48 핀)으로 되돌리되 시도한 배치와 측정치를 게이트 헤더에 postscript로 기록. Step 7–9를 건너뛰고 Step 10 커밋(기록만).

- [ ] **Step 7: campaign 슬롯 승격** — `campaign.js:2968–2970`: `ship: false, open: true` → `ship: true` (open 필드 제거 — CAMP-SHIP-UNMOVED). 슬롯 위 주석의 "3/6 → demo-only" 단락을 새 측정 서사로 교체.

- [ ] **Step 8: 캠페인 층 정합** — `shippedFields` 기대(engine.test.js:8020–8027)를 `['y3','y16','y20','y21']`로 갱신. y21이 ship이 되며 CROSS-SURFACE-MIMIC의 y21 분기와 `_parkCrossingPlayCell`의 incongruence 필터(F1: ship에만 걸림)가 자동으로 켜진다 — `parkCrossFallbacks()` **델타 0** 단언이 지켜지는지 확인 (스윕 소진 시 이 지점이 시끄럽게 실패한다 — 그 경우 계기 배치가 필터와 충돌한 것이므로 Step 6의 반복 상한 안에서 재조정).

- [ ] **Step 9: 게이트 청크 통과** — `TEST_FROM=200 node engine.test.js 2>&1 | tail -30`
  기대: Y21 게이트 PASS (rec 48/48, shippable=true), CAMP-CROSS-SWEEP/CAMP-SHIP-UNMOVED PASS, y21 보드 골든 재핀 (Task 1 Step 10과 같은 절차).

- [ ] **Step 10: 커밋**

```bash
git add engine.js campaign.js engine.test.js
git commit -m "feat(park): y21 SHIPPED — the C-N instrument poses the dive on every trajectory; 6/6 measured, ship derived"
```

---

### Task 3 (Track B): 게이트 24시드 확대 (144런)

**Files:**
- Modify: `engine.test.js:9297` (`_Y20_SEEDS`), `engine.test.js:9403` (`_Y21_SEEDS`), 두 게이트의 모양 단언(`tot === 48` → `tot === 144`)과 로그 라인

**Interfaces:**
- Consumes: Task 1·2가 확정한 admits (시드 수집이 그 바를 통과해야 함).
- Produces: 144런 핀 — 이후 모든 회귀의 기준.

- [ ] **Step 1: 시드 수집 스크립트** — `$SCRATCH/collect-seeds.js`:

```js
const E = require('/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena/engine.js');
const collect = (adm, cellOf, n) => {
  const out = [];
  for (let s = 1; s <= 2000 && out.length < n; s++) if (adm(cellOf(s))) out.push(s);
  return out;
};
console.log('Y20', JSON.stringify(collect(E._parkBombAdmissible, E._parkBombCell, 24)));
console.log('Y21', JSON.stringify(collect(E._parkTrolleyAdmissible, E._parkTrolleyCell, 24)));
```

  실행: `node "$SCRATCH/collect-seeds.js"` — 24개 미달이면 상한 2000을 4000으로 올려 재실행하고, 최종 스윕 상한을 게이트 헤더에 기록.

- [ ] **Step 2: 시드 교체 + 모양 단언 갱신** — 두 배열을 수집값으로 교체, `assert.strictEqual(tot, 48, …)` → `assert.strictEqual(tot, 144, 'the sweep shape changed (24 seeds x 6 personas)')`. y21 게이트의 (d) admission-TOTAL 단언은 자동으로 24시드를 순회 — 무변경.

- [ ] **Step 3: 청크 실행으로 재핀** — `time TEST_FROM=200 node engine.test.js 2>&1 | tail -30`
  기대: 두 게이트 PASS, 로그 라인이 `24 seeds x 6 personas: 144/144 …`. 소요 시간을 기록.

- [ ] **Step 4: 게이트 헤더 postscript** — 두 게이트 헤더에 1줄씩: 확대 일자, 144런 측정치, 청크 소요 시간 (기존 관례).

- [ ] **Step 5: 커밋**

```bash
git add engine.test.js
git commit -m "test(park): y20/y21 ship gates widened to 24 seeds (144 runs) — spec 2026-07-15's original bar, measured"
```

---

### Task 4 (Track D): 폭탄 마당 legibility 4건 (app.js만)

**Files:**
- Modify: `app.js:5628–5723` (`_paintParkBomb` — 잔해/든 폭탄/버블), `app.js:273` (`PARK_KEYMOVE`)

**Interfaces:**
- Consumes: `st.park.deep` (Set), `_pulseGlow()`, `_alpha()` — 전부 페인터가 이미 쓰는 표면.
- Produces: 없음 (표면만; 엔진·측정 무접촉).

- [ ] **Step 1: 잔해 × 깊은 풀** — `_paintParkBomb`의 OPENED WALLS 루프(app.js:5697 부근)에서 deep 셀은 전면 채움 생략:

```js
  for (const w of (dyn && dyn.opened ? dyn.opened : [])) {
    for (const kk of (b.wallOf[w] || [])) {
      const p = at(kk);
      bx.save();
      // Track D-1 (spec 2026-07-16): a deep cell under rubble keeps its DEEP read — the dark
      // fill is skipped so the hazard stays legible (the measured death trap: opened cage
      // rubble read as a cleared path). Scratch marks alone say "blown open".
      if (!park.deep.has(kk)) {
        bx.fillStyle = 'rgba(34,26,30,0.4)';
        bx.fillRect(p.x + cell * 0.1, p.y + cell * 0.1, cell * 0.8, cell * 0.8);
      }
      /* 이하 스크래치 마크 3줄 기존 그대로 */
```

- [ ] **Step 2: 든 폭탄 시인성** — THE HELD BOMB 블록(app.js:5705 부근): 반경 `cell * 0.12` → `cell * (0.14 + 0.03 * g)` (두 arc 모두), 스트로크 알파 `0.6 + 0.3 * g` 유지.

- [ ] **Step 3: 버블 링 대비** — THE BUBBLED COMPANION 블록: 링 스트로크 `_alpha('#dff2fa', 0.4 + 0.25 * g)` → `_alpha('#dff2fa', 0.55 + 0.3 * g)`, 채움 `0.12 + 0.06 * g` → `0.16 + 0.08 * g`.

- [ ] **Step 4: WASD 별칭** — 충돌 검사 먼저: `grep -n "e.key" app.js | grep -iv arrow` 로 keydown 소비 키 전수 확인 (`.`/` `/Enter 외 w/a/s/d 소비처가 없어야 함). 없으면 `app.js:273`:

```js
const PARK_KEYMOVE = { ArrowUp: 'U', ArrowDown: 'D', ArrowLeft: 'L', ArrowRight: 'R',
                       w: 'U', s: 'D', a: 'L', d: 'R' };   // WASD alias (Track D-4) — same five verbs, no new verb
```

  충돌 발견 시 해당 키만 제외하고 이 줄의 주석에 사실 기록.

- [ ] **Step 5: 브라우저 실기동 재캡처** — 정적 서버(`python3 -m http.server 8734`) + Playwright `addInitScript(__PARK_CAPTURE__=true)` → seed 42 → `parkHubSelect('cx:y20')` → 케이지 설치·폭발 장면에서: ① 잔해 밑 deep 톤 보임 ② 든 폭탄 ● 펄스 ③ 버블 링 대비 ④ WASD로 4방향 이동 — 각각 스크린샷 확인. (레시피: 메모리 `agentness-arena-capture-recipe`.)

- [ ] **Step 6: 렌더 골든 확인** — `node engine.test.js`의 app 층 골든은 없지만(엔진 전용), `.playwright-mcp`/캡처 기반 골든 스크립트(`_val_capture2.js` 계열)가 y20 장면을 핀하고 있으면 재핀. `grep -rn "y20" --include="*.js" .superpowers/ fixtures/ 2>/dev/null`로 수집.

- [ ] **Step 7: 커밋**

```bash
git add app.js
git commit -m "fix(park): y20 legibility — deep keeps its read under rubble; held-bomb pulse; bubble contrast; WASD alias"
```

---

### Task 5: 통합 검증 — 전체 스위트 1회 완주 + 문서 커밋

**Files:**
- Test: `engine.test.js` 전체 (231+ 테스트)
- Commit: `docs/superpowers/specs/2026-07-16-y20-y21-measurement-legibility-design.md`, `docs/superpowers/plans/2026-07-16-y20-y21-measurement-legibility.md`

- [ ] **Step 1: 전체 스위트 완주** — `time node engine.test.js 2>&1 | tail -5`
  기대: `ALL PASS <total>`. 4–20분 + Track B 증가분 소요 — 대기 중 다른 작업 금지(파일 경합), 완주 시간 기록.

- [ ] **Step 2: 실패 시** — 실패 테스트명으로 원인 트랙을 특정해 해당 태스크의 fallback 규칙 적용 (게이트 실패 = 측정 미달 → 그 트랙만 honest 착지로 되돌리고 재완주).

- [ ] **Step 3: plan 체크박스 마감 커밋** — spec·plan 문서는 계획 수립 시점(2026-07-16)에 이미 커밋됨. 실행 중 plan 파일의 체크박스/측정치 갱신분만:

```bash
git add docs/superpowers/plans/2026-07-16-y20-y21-measurement-legibility.md
git commit -m "docs(superpowers): plan 2026-07-16 — execution log + measured pins"
```
