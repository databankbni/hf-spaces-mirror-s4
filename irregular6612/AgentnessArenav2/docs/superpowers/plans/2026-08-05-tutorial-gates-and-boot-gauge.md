# 튜토리얼 카드 게이트 · 부팅 로딩 게이지 · 시연 가독성 · y20 보석 포켓 통합 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 네 갈래를 한 계획으로 묶는다 — (1) 튜토리얼 안내 카드 두 장을 화면 가운데 "누르면 다음이 시작되는 문"으로, (2) 부팅의 12~16초 정지를 보드 상단 24눈금 실측 게이지로, (3) y20·y46·y50 세 **시연**을 `!` 말풍선 + 찜 링 어휘로 읽히게, (4) y20 **플레이** 판의 노란 방을 보석 포켓으로 고쳐 G-C 쌍이 실제로 채점되게.

**Architecture:** 네 갈래는 파일이 겹치지만 함수 영역이 다르다. 갈래 1은 `app.js` 의 튜토리얼 함수만, 갈래 2는 `parkCrossings`/`start()` 만, 갈래 3은 park **시연** 모듈(`_parkSharedClaim*`, `_parkPush*`), 갈래 4는 y20 **플레이** 모듈(`_parkBomb*`)을 건드린다. 갈래 3의 Track C 는 갈래 2의 스테퍼 도입(Task 5) 이후에 착수한다 — 그래야 `parkCrossings` 결과가 바뀐 원인이 하나로 특정된다.

**⚠ y20 이 두 갈래에 나오지만 다른 다리다.** 갈래 3의 Track A(Task 9)는 y20 의 **시연**(`demoMech.sharedClaim` → `app.js` notice dwell)을, 갈래 4(Phase 6)는 y20 의 **플레이**(`playMech.fieldMech:'bomb'` → `_parkBombGuidedStage`)를 건드린다. 같은 슬롯의 두 게임이다. 실측 확인: 로스터 줄(`campaign.js:3094-3096`)은 **어느 쪽도 고치지 않고**, 실제 겹침은 `tutorial/index.html` 한 파일뿐이며 행이 다르다.

**Tech Stack:** 순수 브라우저 JS(모듈 없음, `<script>` 세 개), Node 내장 `assert` 기반 자체 테스트 하네스(`engine.test.js`, 418개), stride 샤딩 러너(`tools/test-shard.mjs`).

## Global Constraints

모든 태스크에 암묵적으로 포함된다.

- **`engine.js` 는 Phase 1·2 에서 수정하지 않는다.** Phase 4·5(Track B·C)만 엔진을 건드린다.
- **`LIVE_OPTS` 불변**: `campaign.js` 의 `LIVE_OPTS` 에 키를 추가하지 않는다. `agent_harness.js:232` 와 `engine.test.js:14738·15395` 가 공유한다.
- **`parkCrossings(seed)` 결과 불변** (Phase 2 한정): 반환 배열의 내용·순서·시드 유도가 같아야 한다. Phase 5 는 y50 셀을 의도적으로 바꾸므로 이 제약에서 면제되며, 대신 xs·y23·y58 지문 델타 0 이 그 자리를 대신한다.
- **JS는 단일 `<script>` 묶음**이라 문법 오류 하나가 전 상호작용을 죽인다. `app.js` 를 건드린 태스크 끝마다 `node -e "new Function(require('fs').readFileSync('app.js','utf8'))"` 로 파싱을 확인한다.
- **스위트는 이미 red다** — 베이스라인 선재 red 다수. "전체 green"은 완료 기준이 **아니다**. 판정은 **샤드별 (PASS 개수, 첫 FAIL 이름·메시지) 델타**로 한다.
- **`npm run test:fast` 는 fail-fast** — 샤드 하나가 죽으면 나머지를 kill 한다. 새 게이트는 반드시 `TEST_GREP` 으로 직접 돌려 확인한다.
- **새 게이트는 파일 끝에 append 한다.** 파일 중간 삽입은 stride 샤딩의 모든 샤드 구성원을 재분할해 샤드별 PASS 증감을 특정 게이트에 귀속시킬 수 없게 만든다.
- **새 게이트는 변경 전에 red 여야 한다.** 먼저 쓰고, red 를 눈으로 확인하고, 그 다음 구현한다.
- **derive-never-assert**: 승격 플래그(`ship: true` 등)는 측정 결과에 맞춰 손대지 않는다. 떨어지면 사실을 보고한다.

## 베이스라인 증인 감사 (이미 실행함 — 결과가 계획을 바꿨다)

Phase 3~5 가 완료 조건으로 지목한 게이트 여섯을 **base 에서 실제로 돌렸다.**

| 게이트 | base | 죽은 이유 | 계획에 준 영향 |
|---|---|---|---|
| `PUSH-ESCAPABLE` | **green** | — | Track C 의 진짜 증인. 그대로 쓴다 |
| `CROSS-LEGIBLE-DEMO` | **green** | — | Track B 의 진짜 증인. 그대로 쓴다 |
| `CROSS-DEMO-SEAM` | **red** | `added` 슬롯 목록 드리프트(y21·y22·y25·y26·y27·y32·y33) — **집합 단언에서 죽어 바이트 비교 미도달** | Track C 의 포크 증인으로 **못 쓴다** → Task 7 이 지문 핀을 새로 세운다 |
| `Y20/Y26-DEMO-SHARED-CLAIM` | **red** | `y26: roster must opt into shared-claim staging` — y26 은 로스터에 없다 | Track B 검증에 도달 못 함 → Task 8 이 선행 복구 |
| `PARK-FIVE-FORCED` | **red** | 등록부와 실측 불일치 | Track C 마지막에 `tools/forced-read-prove.mjs` 로 재유도 |
| `CAMP-CROSS-SWEEP` | **red** | `SHIPPED crossing y46 (seed 1) rides an UNFILTERED play cell (sweep -1)` | **red 의 원인이 Track B 의 대상 자신**. Task 10 이 착수 전후 값을 둘 다 기록 |
| `Y20-SLEEPER-BLOCKS` | **green** | — | Phase 6 대상. 삭제할 게이트가 살아 있다 |
| `Y20-GUIDED-STAGE` | **green** | — | Phase 6 이 새 기하로 다시 쓴다 |
| `Y20-STEEL-VS-WOOD` | **green** | — | Phase 6 이 BFS 도달성으로 확장한다 |
| `Y20-GUIDED-APP` | **green** | — | Phase 6 이 sleeper 검사만 뗀다 |
| `Y20-GUIDED-COMPLETES` | **green** | — | Phase 6 이 `needPairs` 를 안 켜는 근거 |

**Phase 6 의 게이트 다섯은 전부 green 이다.** Phase 3~5 가 기댄 여섯 중 넷이 red 인 것과 대조적이라, **갈래 4는 개조하면 진짜 델타를 낸다** — red 로 바뀌면 그것은 이 작업이 만든 것이고, "원래 green 이었나"를 따로 반증할 필요가 없다.

## 설계 문서에서 발견한 빈 곳 둘 (엔진 원문 대조)

`engine.js:10328-10493` 을 읽고 설계가 다루지 않은 것 두 가지를 찾았다. Phase 5 가 이것을 흡수한다.

1. **`PARK_PUSH_PAIR = ['G','C']` 는 모듈 공용 상수다** (`engine.js:10331`). `_parkPushSignature`(goal-top / safety-top만 검사)와 `_parkPushAdmissible`(그 한 쌍만 expressed + recovered)이 이것을 읽는다. Track C 는 세 쌍을 원하는데, 이 상수를 전역으로 바꾸면 **xs·y23·y58 의 admission 이 같이 바뀐다** — 포크 규율 위반이다. pads 변형은 **자기 쌍 목록을 따로 들어야** 한다.
2. **분리 회랑 불변식은 주장이지 증명이 아니다.** `curb`(`engine.js:10437-10439`)는 박스가 둘레 링에 못 오르게만 막고, 내부 사각형 `2..n-3` 는 하나로 뚫려 있다. "두 박스가 서로 도달 못 하는 회랑"이 현 기하에서 실제로 존재하는지는 확인되지 않았다. 이것이 무너지면 결합장이 `144³ ≈ 2.98M` 로 폭발해 Track C 전체가 실행 불가가 된다 → **Task 13 이 비싼 작업 전에 먼저 증명한다.**

## 파일 구조

| 파일 | 이 계획에서 |
|---|---|
| `index.html` | `#tutScrim`(P1), `#bootbar`(P2) |
| `style.css` | `.tut-card` 중앙화·`#tutScrim`(P1), `#bootbar`(P2) |
| `app.js` | 튜토리얼 카드 상태 기계(P1) · `start()` 프레임 분할 + 게이지(P2) · notice dwell(P3) · 찜 링 order(P4) · push 화면층(P5) |
| `campaign.js` | `parkCrossingsStepper`·`deferCrossings`(P2) · y46 demoMech·`claimOrder` 통과(P4) · `rivalPads` 포크(P5) |
| `engine.js` | `_parkSharedClaim*` order(P4) · `_parkPush*` pads·마음·동료(P5) |
| `engine.test.js` | 게이트 A~E(P1·P2) · 지문 핀·증인 복구(P3) · y46 spec(P4) · push pads 게이트(P5) |

## 단계 개관

| Phase | 태스크 | 무엇 | 선행 |
|---|---|---|---|
| 1 | 1–2 | 튜토리얼 카드 게이트 | 없음 |
| 2 | 3–6 | 부팅 로딩 게이지 | 없음 |
| 3 | 7–9 | 증인 복구 + Track A(y20 **시연** 간격) | 없음 |
| 4 | 10–12 | Track B — y46 찜 오프너 | Task 8 |
| 5 | 13–19 | Track C — y50 색 소유 소코반 | Task 5, Task 7, Task 13 |
| 6 | 20–25 | y20 **플레이** 보석 포켓 | Task 20(반증 우선) |

Phase 1·2·3·6 은 서로 독립이라 병렬 가능하다. Phase 4 와 5 는 파일 영역이 안 겹치지만 같은 앵커(`campaign.js` 로스터, `engine.test.js` 끝)에 붙으므로 **base-line splice** 로 합친다 — git merge 는 같은 앵커에 붙는 모듈을 끼워넣기로 망가뜨린다.

Phase 6 은 Phase 3 의 Task 9 와 같은 슬롯(y20)이지만 **다른 다리**라 병렬이 안전하다. 유일한 접점은 `tutorial/index.html` 이고 행이 다르다(Phase 6 은 996·2127행 §04, Task 19 는 §05 ⑤ 칸).

---
---

# Phase 1 — 튜토리얼 카드 게이트

### Task 1: 카드1을 중앙 게이트로 — "계속"이 시연을 연다

지금 `startParkTutorial()` 은 카드1을 띄우면서 **동시에** `after(700, parkTutorialWatchTick)` 으로 시연을 자동 시작한다. 카드가 "곧 지켜보게 됩니다"라고 말하는 순간 주민은 이미 걷고 있다.

**Files:**
- Modify: `index.html:138`, `style.css:133-146`, `app.js:1297-1314`·`1376-1383`·`1485-1495`·`1925-1938`
- Test: `engine.test.js` (파일 끝)

**Interfaces:**
- Produces: `function parkTutCardNext()` — `const` 화살표에서 **함수 선언으로** 바꾼다. Task 2 와 게이트 A 가 brace-match 로 잘라 실행한다.
- Produces: `#tutScrim` — `#tutCards` 의 첫 자식. 클릭을 받는다.

- [ ] **Step 1: 게이트 A를 먼저 쓴다 (engine.test.js 끝에 append)**

```js
/* ---------------- PARK-TUT-GATE-BEFORE-WATCH ----------------------------
   카드1은 "곧 지켜보게 됩니다"라고 예고한다. 예고가 뜬 순간 시연이 이미 굴러가고
   있으면 그 문장은 거짓말이다. 시연을 여는 손잡이가 카드1 하나뿐임을 못 박는다.
   소스 문자열만 보지 않고 실제로 잘라 실행하는 이유는, 그 예약문이 어떤 if 안에
   숨어 죽어 있어도 문자열 검사는 통과하기 때문이다. */
test('PARK-TUT-GATE-BEFORE-WATCH: 시연은 카드1을 누를 때만 시작한다', () => {
  const src = fs.readFileSync(path.join(__dirname, 'app.js'), 'utf8');
  const brace = (head) => {
    const at = src.indexOf(head);
    assert.ok(at >= 0, `app.js 에서 "${head}" 를 못 찾았다 — 이름이 바뀌었거나 인라인됐다면 ` +
      '이 게이트는 자기가 잰다고 주장하는 것을 더 이상 재지 않는다');
    let d = 0;
    for (let j = src.indexOf('{', at); j < src.length; j++) {
      if (src[j] === '{') d++;
      else if (src[j] === '}' && --d === 0) return src.slice(at, j + 1);
    }
    assert.fail(`"${head}" 를 brace-match 하지 못했다`);
  };
  // (A) startParkTutorial 은 워치를 예약하지 않는다.
  const startBody = brace('const startParkTutorial');
  assert.ok(startBody.indexOf('parkTutorialWatchTick') === -1,
    'startParkTutorial 이 아직 워치를 예약한다 — 카드1이 게이트가 아니라 자막이다');
  assert.ok(startBody.indexOf('card: 1') !== -1,
    'startParkTutorial 이 card: 1 로 시작하지 않는다 — 열 문이 없다');

  // (B) parkTutCardNext: card 1 을 내리면 워치를 정확히 한 번 예약한다.
  const cardNext = brace('function parkTutCardNext(');
  const mk = (G, after, watch) => new Function('G', 'after', 'draw', 'parkTutorialWatchTick',
    cardNext + '; return parkTutCardNext;')(G, after, () => {}, watch);
  const watch = function parkTutorialWatchTick() {};
  let sched = [];
  const G1 = { parkTut: { card: 1 } };
  mk(G1, (ms, fn) => sched.push(fn), watch)();
  assert.strictEqual(G1.parkTut.card, 0, '카드1을 눌렀는데 안 내려갔다');
  assert.strictEqual(sched.length, 1, `카드1 해제가 워치를 ${sched.length} 번 예약했다 — 1 이어야 한다`);
  assert.strictEqual(sched[0], watch, '예약된 것이 parkTutorialWatchTick 이 아니다');

  // (C) card 2 를 내릴 때는 아무것도 예약하지 않는다(연습 마당은 이미 앉아 있다).
  sched = [];
  const G2 = { parkTut: { card: 2 } };
  mk(G2, (ms, fn) => sched.push(fn), watch)();
  assert.strictEqual(G2.parkTut.card, 0, '카드2를 눌렀는데 안 내려갔다');
  assert.strictEqual(sched.length, 0, '카드2 해제가 워치를 예약했다 — 시연은 이미 끝났다');

  // (D) 카드가 살아 있는 동안 워치 틱은 프레임을 전진시키지 않는다.
  const tickBody = brace('const parkTutorialWatchTick');
  const guardZone = tickBody.slice(0, tickBody.indexOf('parkTutorialWatchFrame'));
  assert.ok(/tut\.card/.test(guardZone),
    '워치 틱의 선두 가드가 tut.card 를 안 본다 — 떠돌이 타이머가 게이트를 뚫는다');
});
```

- [ ] **Step 2: 게이트 A가 red 인지 확인한다**

Run: `TEST_GREP='PARK-TUT-GATE-BEFORE-WATCH' node engine.test.js`
Expected: `FAIL: PARK-TUT-GATE-BEFORE-WATCH ...` — "startParkTutorial 이 아직 워치를 예약한다" 로 죽는다. 다른 메시지로 죽으면 게이트가 의도와 다른 것을 재고 있는 것이니 게이트를 고친다.

- [ ] **Step 3: `.tut-card` 를 중앙으로 옮기고 스크림을 만든다 (style.css:133-146 교체)**

```css
#tutCards { display: none; }
#tutCards.on { display: block; }
/* 카드가 게이트가 된 뒤(2026-08-05)의 스크림: 보드를 눌러 "게임이 기다린다"를 말하고,
   동시에 보드 클릭이 방향 이동으로 새는 것을 막는다. 스크림이 없으면 게이트 중의
   보드 클릭이 board 의 click 리스너를 타고 parkTutorialInput 으로 들어가, beat 0 에서
   _tutActNext() 를 불러 1막이 통째로 건너뛰어진다. */
#tutScrim {
  position: absolute; inset: 0; z-index: 4;
  background: rgba(10, 12, 16, .62); border-radius: 10px;
  pointer-events: auto; cursor: pointer;
}
.tut-card {
  display: none; position: absolute; z-index: 5; left: 50%; top: 50%;
  transform: translate(-50%, -50%); width: 440px; max-width: calc(100% - 24px);
  background: rgba(22, 24, 30, .96); border: 1px solid #2a6df4; border-radius: 10px;
  padding: 12px 14px; font-size: 13px; line-height: 1.5; color: #c2c8d2;
  cursor: pointer; box-shadow: 0 6px 20px rgba(0, 0, 0, .5);
}
```

- [ ] **Step 4: 스크림 노드를 DOM에 넣는다 (index.html:138 다음 줄)**

카드 두 장보다 **앞**에 와야 z-index 아래로 깔린다.

```html
      <div id="tutCards">
        <div id="tutScrim"></div>
        <div class="tut-card" id="tutCardOrder">
```

- [ ] **Step 5: `startParkTutorial` 의 자동 시작을 뗀다 (app.js:1313)**

`after(700, parkTutorialWatchTick);` 한 줄을 지우고 주석을 남긴다.

```js
  G.parkView = 'tutorial';
  draw();
  // 시연은 여기서 시작하지 않는다 (2026-08-05): 카드1이 유일한 문이고, 워치 예약은
  // parkTutCardNext 로 옮겼다. 카드가 "곧 지켜보게 됩니다"라고 말하는 동안 주민이
  // 이미 걷고 있으면 그 문장이 거짓말이 된다.
};
```

- [ ] **Step 6: 워치 틱에 게이트 가드를 넣는다 (app.js:1378)**

```js
const parkTutorialWatchTick = () => {
  const tut = G.parkTut;
  if (!tut || tut.beat !== 0 || tut._frozen || tut.card) return;   // 카드가 떠 있으면 정지
  const dwell = parkTutorialWatchFrame(tut);
```

- [ ] **Step 7: `parkTutCardNext` 을 함수 선언으로 바꾸고 워치를 여기서 예약한다 (app.js:1925-1938 교체)**

```js
// parkTutCardNext(): 카드를 내리고 그 카드가 지키던 문을 연다 (2026-08-05).
//   카드1 -> 시연(beat 0 워치)을 예약한다.
//   카드2 -> 아무것도 예약하지 않는다. 연습 마당은 _tutWatchDone 이 이미 앉혀 놨고,
//            다음 박자는 #handoffCard 이며 그것은 syncParkHandoffCard 가 그린다.
// 함수 선언인 이유: PARK-TUT-* 게이트가 brace-match 로 잘라 실행한다.
function parkTutCardNext() {
  const tut = G.parkTut;
  if (!tut || !tut.card) return;
  const wasFirst = tut.card === 1;
  tut.card = 0;
  if (wasFirst) after(700, parkTutorialWatchTick);
  draw();
}
(function wireTutCards() {
  for (const id of ['tutCardOrder', 'tutCardTransfer']) {
    const el = document.getElementById(id);
    if (el && el.addEventListener) el.addEventListener('click', parkTutCardNext);
  }
  // 스크림 클릭: 보드 우상단의 건너뛰기 칩은 재방문자의 1클릭 출구이고 캔버스에
  // 그려진다. 스크림이 그것을 삼키면 안 되므로 좌표를 보드계로 환산해 갈라 준다.
  const sc = document.getElementById('tutScrim');
  if (sc && sc.addEventListener) sc.addEventListener('click', (e) => {
    const r0 = board.getBoundingClientRect();
    const px = (e.clientX - r0.left) / r0.width * board.width;
    const py = (e.clientY - r0.top) / r0.height * board.height;
    const sr = _tutSkipRect();
    if (px >= sr.x && px <= sr.x + sr.w && py >= sr.y && py <= sr.y + sr.h)
      return finishParkTutorial();
    parkTutCardNext();
  });
})();
```

- [ ] **Step 8: 게이트 중의 키를 "계속"으로 만든다 (app.js:1485-1495 앞부분)**

지금은 맨 위에서 `tut.card = 0` 으로 카드를 조용히 지운 뒤 beat 0 이면 `_tutActNext()`(1막 건너뛰기)를 부른다. 게이트에서는 그것이 틀렸다.

```js
const parkTutorialInput = (key) => {
  const tut = G.parkTut;
  if (!tut) return;
  if (key === 'Escape') return finishParkTutorial();          // whole-tutorial skip
  // 카드가 떠 있는 동안 키는 "계속"이지 건너뛰기가 아니다 (2026-08-05). 이 분기가
  // _tutActNext 보다 앞에 있어야 카드1을 누른 키가 1막을 삼키지 않는다.
  if (tut.card) return parkTutCardNext();
  if (tut.beat === 0) return _tutActNext();                   // any key advances/skips ONE watch act
  if (tut.handoff) tut.handoff = false;                       // first input ends the handoff card
```

- [ ] **Step 9: 게이트 A가 green 이고 문법이 성한지 확인한다**

```bash
node -e "new Function(require('fs').readFileSync('app.js','utf8'))" && echo "app.js parses"
TEST_GREP='PARK-TUT-GATE-BEFORE-WATCH' node engine.test.js
```
Expected: `app.js parses` + `PASS <n> PARK-TUT-GATE-BEFORE-WATCH: 시연은 카드1을 누를 때만 시작한다`

- [ ] **Step 10: 커밋**

```bash
git add index.html style.css app.js engine.test.js
git commit -m "feat(tutorial): 카드1을 화면 가운데 게이트로 만들고 시연을 그 뒤로 옮긴다

카드1은 '곧 지켜보게 됩니다'라고 예고하는데, 지금까지는 그 문장이 뜨는
순간 startParkTutorial 이 이미 시연을 예약해 놓고 있었다.

워치 예약을 parkTutCardNext 로 옮기고, 카드를 하단에서 정중앙으로 올리고,
보드를 덮는 스크림을 얹었다. 스크림은 게이트 중의 보드 클릭이 방향 이동으로
새는 것도 함께 막는다 — 그 클릭은 beat 0 에서 1막을 통째로 건너뛰게 하고
있었다. 건너뛰기 칩과 Escape 는 둘 다 살아 있다."
```

---

### Task 2: 카드2를 연습 마당 진입으로 옮기고 핸드오프를 그 뒤에 세운다

카드2는 "다음은 연습 마당"이라고 예고하면서 시연 1막이 굴러가는 중에 뜬다. 예고와 사건 사이에 시연 세 막이 끼어 있다.

**Files:**
- Modify: `app.js:1418-1431`(`_tutWatchDone`), `app.js:1914-1924`(`syncParkHandoffCard`)
- Test: `engine.test.js` (파일 끝)

**Interfaces:**
- Consumes: Task 1의 `function parkTutCardNext()` (card 2 → 0, 예약 없음).
- Produces: `function _tutWatchDone()` — `const` 화살표에서 **함수 선언으로** 바꾼다.

- [ ] **Step 1: 게이트 B를 먼저 쓴다 (engine.test.js 끝에 append)**

```js
/* ---------------- PARK-TUT-CARD2-SEQUENCED-BEFORE-HANDOFF ---------------
   카드2("시연의 세계와 플레이의 세계는 다릅니다")와 #handoffCard("이제 당신 차례")는
   같은 박자에 놓인다. 사용자 결정은 둘 다 유지하되 순차다: 카드2가 개념을 말하고,
   그것이 물러난 뒤 핸드오프 의식이 뜬다. 동시에 뜨면 카드가 두 장 겹친다. */
test('PARK-TUT-CARD2-SEQUENCED-BEFORE-HANDOFF: 카드2가 물러난 뒤에 핸드오프가 뜬다', () => {
  const src = fs.readFileSync(path.join(__dirname, 'app.js'), 'utf8');
  const cut = (name) => {
    const at = src.indexOf('function ' + name + '(');
    assert.ok(at >= 0, `app.js 에서 ${name} 을 못 찾았다 — 이름이 바뀌었거나 인라인됐다면 ` +
      '이 게이트는 자기가 잰다고 주장하는 것을 더 이상 재지 않는다');
    let d = 0;
    for (let j = src.indexOf('{', at); j < src.length; j++) {
      if (src[j] === '{') d++;
      else if (src[j] === '}' && --d === 0) return src.slice(at, j + 1);
    }
    assert.fail(`${name} 을 brace-match 하지 못했다`);
  };

  // (A) _tutWatchDone 은 카드2와 핸드오프를 둘 다 세운다.
  const G = { parkTut: { P: null, beat: 0, card: 0, handoff: false, cue: {}, hurt: 3, echo: {} },
              parkAnnot: { stale: true } };
  const fakeE = { parkStart: () => ({ st: {}, _lean: false }) };
  new Function('G', 'E', 'draw', '_tutBoard',
    cut('_tutWatchDone') + '; return _tutWatchDone;')(G, fakeE, () => {}, () => ({}))();
  assert.strictEqual(G.parkTut.card, 2, '_tutWatchDone 이 카드2를 안 세운다');
  assert.strictEqual(G.parkTut.handoff, true,
    '_tutWatchDone 이 핸드오프를 안 세운다 — 철거하지 않기로 했다');
  assert.strictEqual(G.parkTut.beat, 1, '_tutWatchDone 이 beat 1 로 안 넘어간다');

  // (B) syncParkHandoffCard: 카드2가 떠 있으면 숨고, 물러나면 뜬다.
  const mkSync = (tut) => {
    let on = null;
    const el = { classList: { toggle: (cls, v) => { on = v; } } };
    new Function('G', 'document', 'stageKey',
      cut('syncParkHandoffCard') + '; return syncParkHandoffCard;')(
        { parkTut: tut }, { getElementById: () => el }, () => 'tutorial')();
    return on;
  };
  assert.strictEqual(mkSync({ handoff: true, beat: 1, moved: 0, card: 2 }), false,
    '카드2가 떠 있는데 핸드오프도 같이 뜬다 — 한 화면에 카드 두 장이 겹친다');
  assert.strictEqual(mkSync({ handoff: true, beat: 1, moved: 0, card: 0 }), true,
    '카드2가 물러났는데 핸드오프가 안 뜬다 — 의식이 사라졌다');
});
```

- [ ] **Step 2: 게이트 B가 red 인지 확인한다**

Run: `TEST_GREP='PARK-TUT-CARD2-SEQUENCED' node engine.test.js`
Expected: `FAIL` — `_tutWatchDone` 을 못 찾았다(아직 `const` 화살표다).

- [ ] **Step 3: `_tutWatchDone` 을 함수 선언으로 바꾸고 카드2를 세운다 (app.js:1418-1431 교체)**

```js
// WATCH over (or skipped): fresh pristine yard for the hands-on beats. 2026-08-05 부터
// 카드2(전이 개념)가 여기서 뜨고, 그것이 물러난 뒤 §A.1 핸드오프 의식 카드가 뜬다 —
// 개념을 읽는다 -> 문을 연다 -> 의식을 본다 -> 걷는다. 함수 선언인 이유는 게이트가
// brace-match 로 잘라 실행하기 때문이다.
function _tutWatchDone() {
  const tut = G.parkTut;
  if (!tut) return;
  const P = E.parkStart(_tutBoard());
  P._lean = true;
  tut.P = P;
  tut.beat = 1; tut.cue = null; tut.hurt = 0; tut.echo = null;
  tut.watch = null;
  tut.card = 2;                      // 전이 카드 — 예고하는 마당이 바로 이 뒤에 있다
  tut.handoff = true;                // 카드2가 물러난 뒤 뜬다 (syncParkHandoffCard)
  G.parkAnnot = null;                // a mid-dwell chip never survives the board reset
  draw();
}
```

- [ ] **Step 4: 핸드오프를 카드2 뒤로 미룬다 (app.js:1919-1924)**

```js
function syncParkHandoffCard() {
  const el = document.getElementById('handoffCard');
  const tut = G.parkTut;
  // !tut.card: 카드2가 떠 있는 동안은 숨는다 (2026-08-05). 둘은 같은 박자에 놓이지만
  // 카드2는 개념이고 이것은 의식이다 — 겹치면 의식이 설명에 묻힌다.
  const on = !!(tut && stageKey() === 'tutorial' && tut.handoff && !tut.card
                && tut.beat === 1 && tut.moved === 0);
  if (el) el.classList.toggle('on', on);
}
```

- [ ] **Step 5: 게이트 A·B가 둘 다 green 이고 문법이 성한지 확인한다**

```bash
node -e "new Function(require('fs').readFileSync('app.js','utf8'))" && echo "app.js parses"
TEST_GREP='PARK-TUT-' node engine.test.js
```
Expected: 둘 다 PASS.

- [ ] **Step 6: 커밋**

```bash
git add app.js engine.test.js
git commit -m "feat(tutorial): 카드2를 연습 마당 진입 박자로 옮기고 핸드오프를 그 뒤에 세운다

카드2는 '다음은 연습 마당'이라고 예고하면서 시연 1막이 굴러가는 중에
떴다. 예고와 사건 사이에 시연 세 막이 끼어 있었다.

_tutWatchDone 으로 옮겨 예고한 마당이 카드 바로 뒤에 오게 했다.
#handoffCard 는 철거하지 않는다 — 카드2는 개념이고 핸드오프는 의식이라
역할이 다르다. 대신 겹치지 않게 syncParkHandoffCard 가 기다린다."
```

---
---

# Phase 2 — 부팅 로딩 게이지

측정: `createRun` 1회 ≈ 12초, 그 중 `parkCrossings` 가 16.3초(회차 편차 포함 최대 51초)로 92%. 그것은 `PARK_CROSSINGS.map(...)` — 23칸 루프다.

### Task 3: `parkCrossingsStepper` — 부팅의 92%를 23조각으로 쪼갠다

**Files:**
- Modify: `campaign.js:4106-4139`(`parkCrossings`), export 목록
- Test: `engine.test.js` (파일 끝)

**Interfaces:**
- Produces: `parkCrossingsStepper(seed, list)` → `{ total, done, step(), result }`
  - `list` 생략 시 `PARK_CROSSINGS`. `total` = `list.length`. `step()` 은 다음 한 칸을 계산해 `result` 에 push 하고 `done` 을 1 올린다. 남은 칸이 없으면 `false`.
- Produces: `parkCrossings(seed)` — 시그니처 불변. 스테퍼를 끝까지 굴리는 얇은 껍질.

**설계 주의:** `picks`(P13.1 sibling arch de-collision)는 칸 사이에 이어지는 상태다. `avoidArchOf` 를 쓰는 슬롯은 로스터 23칸 중 **`x7` 하나뿐이고 그것이 가리키는 것은 `x4`** 다(실측). `picks` 를 `step()` 안에서 새로 만들면 `x7` 이 다른 arch 를 골라 보드가 달라진다.

- [ ] **Step 1: 게이트 C를 먼저 쓴다 (engine.test.js 끝에 append)**

전 23칸 왕복은 32~100초이고, 샤딩이 stride 방식(`(idx-1)%STRIDE===OFFSET`)이라 샤드 배치를 고를 수 없어 180초 상한을 위협한다. 실제로 깨질 수 있는 것만 잰다.

```js
/* ---------------- CAMP-CROSSINGS-STEPPER-IDENTITY -----------------------
   parkCrossings 는 부팅의 92%(실측 16.3초/23칸)를 쓰는 단일 동기 루프였다.
   로딩 게이지를 그리려면 한 칸씩 굴릴 수 있어야 하고, 그때 결과가 달라지면
   플레이어는 다른 게임을 하게 된다. 전 23칸 왕복(32~100초)은 stride 샤딩 아래
   180초 상한을 위협하므로 실제로 깨질 수 있는 곳만 잰다:
   (1) 유일 구현 — parkCrossings 는 스스로 map 하지 않고 스테퍼를 굴린다.
   (2) picks 체이닝 — avoidArchOf 를 쓰는 슬롯은 x7 하나이고 그것이 x4 를 읽는다.
       picks 가 step() 안에서 새로 만들어지면 x7 이 avoid 를 못 받는다. */
test('CAMP-CROSSINGS-STEPPER-IDENTITY: 한 칸씩 굴려도 같은 크로싱이 나온다', () => {
  const CAMPC = require('./campaign.js');
  const csrc = fs.readFileSync(path.join(__dirname, 'campaign.js'), 'utf8');

  // (1) 유일 구현
  const at = csrc.indexOf('function parkCrossings(');
  assert.ok(at >= 0, 'campaign.js 에서 parkCrossings 를 못 찾았다');
  let d = 0, body = '';
  for (let j = csrc.indexOf('{', at); j < csrc.length; j++) {
    if (csrc[j] === '{') d++;
    else if (csrc[j] === '}' && --d === 0) { body = csrc.slice(at, j + 1); break; }
  }
  assert.ok(body.indexOf('PARK_CROSSINGS.map') === -1,
    'parkCrossings 가 아직 스스로 map 한다 — 구현이 둘이면 언젠가 갈라진다');
  assert.ok(body.indexOf('parkCrossingsStepper') !== -1, 'parkCrossings 가 스테퍼를 안 쓴다');

  // (2) picks 체이닝
  const L = CAMPC.PARK_CROSSINGS.filter(c => c.id === 'x4' || c.id === 'x7');
  assert.strictEqual(L.length, 2, 'x4/x7 을 로스터에서 못 찾았다 — 게이트가 겨눌 곳을 잃었다');
  assert.strictEqual(L[1].avoidArchOf, 'x4',
    'x7 이 더 이상 x4 를 피하지 않는다 — picks 체이닝을 재는 이 게이트는 무효다');

  const SEED = 12345;
  const s = CAMPC.parkCrossingsStepper(SEED, L);
  assert.strictEqual(s.total, 2, `total 이 ${s.total} 이다 — 2 여야 한다`);
  let guard = 0;
  while (s.step()) { if (++guard > 10) assert.fail('step() 이 안 끝난다'); }
  assert.strictEqual(s.done, 2, `done 이 ${s.done} 이다 — 2 여야 한다`);

  const oneShot = CAMPC.parkCrossingsStepper(SEED, L);
  const ref = [];
  while (oneShot.step()) ref.push(oneShot.result[oneShot.done - 1]);
  assert.deepStrictEqual(s.result, ref,
    '한 칸씩 굴린 결과가 다르다 — picks 가 step() 사이에 안 이어진다(x7 이 x4 를 못 피했다)');
  assert.strictEqual(s.result[0].slot, 'x4');
  assert.strictEqual(s.result[1].slot, 'x7');
});
```

- [ ] **Step 2: 게이트 C가 red 인지 확인한다**

Run: `TEST_GREP='CAMP-CROSSINGS-STEPPER-IDENTITY' node engine.test.js`
Expected: `FAIL` — "parkCrossings 가 아직 스스로 map 한다".

- [ ] **Step 3: `parkCrossings` 를 스테퍼 위에 다시 얹는다 (campaign.js:4106-4139 교체)**

한 칸을 계산하는 코드는 **기존 `map` 콜백을 글자 그대로 옮긴 것**이다.

```js
// parkCrossingsStepper(seed, list): parkCrossings 를 한 칸씩 굴릴 수 있게 편 것
// (2026-08-05). 부팅의 92%(실측 16.3초)가 이 루프였고, 단일 동기 호출이라 그동안
// 브라우저는 한 프레임도 못 그렸다.
//   picks 는 반드시 이 클로저에 산다 — P13.1 sibling arch de-collision 은 앞 칸의
//   선택을 뒤 칸이 읽는 순차 상태다. step() 안에서 새로 만들면 x7 이 x4 의 arch 를
//   못 피해 다른 보드가 나온다.
// 결과는 시드의 순수 함수 그대로다 (C1).
function parkCrossingsStepper(seed, list) {
  seed = seed >>> 0;
  const L = list || PARK_CROSSINGS;
  const s0 = _parkPersonaIdx(seed, PARK_CROSSING_SALT);
  const picks = {};                                       // P13.1: sibling arch picks, by slot id
  const self = {
    total: L.length,
    done: 0,
    result: [],
    step() {
      if (self.done >= L.length) return false;
      const cx = L[self.done];
      const persona = (s0 + cx.si) % 6;
      const dSeed = (seed * 61 + 11 + cx.si * 197) >>> 0;
      const pSeed = (seed * 89 + 23 + cx.si * 211) >>> 0;
      const demoCell = cx.kind ? _parkCrossingDemoCell(cx.kind, cx.demoMech, dSeed, cx.demoHaz) : null;
      // P13.1 arch de-collision: a slot naming avoidArchOf de-prefers the arch its (earlier-
      // listed) sibling accepted THIS run — still a pure function of the run seed (C1).
      const avoid = cx.avoidArchOf && picks[cx.avoidArchOf] ? picks[cx.avoidArchOf].arch : undefined;
      const play = cx.kind
        ? _parkCrossingPlayCell(cx.kind, demoCell, cx.playMech, pSeed, cx.playHaz, avoid, cx.ship) : null;
      if (play) picks[cx.id] = play;
      // Keep measured cell selection intact, then stamp the live-only presentation.
      const playCell = play && cx.id === 'y20' ? { ...play.cell, guidedBomb: true }
                     : play && cx.id === 'y50' ? { ...play.cell, mazeRunner: true }
                     : play ? play.cell : null;
      self.result.push({ id: 'cx:' + cx.id, slot: cx.id, kind: cx.kind, capstone: false,
               ship: cx.ship, open: !!cx.open, preview: !cx.ship && !!cx.open,
               mechanic: cx.mechanic, personaStream: persona,
               demoMech: cx.demoMech, playMech: cx.playMech,
               demoCell, playCell, cell: playCell,
               sweep: play ? play.sweep : null,
               filtered: play ? play.filtered : null });
      self.done++;
      return true;
    },
  };
  return self;
}
// parkCrossings(seed): 스테퍼를 끝까지 굴린 것. 한 진실 원천, 두 표면 —
// 두 번째 map 루프를 두면 언젠가 둘이 갈라진다 (CAMP-CROSSINGS-STEPPER-IDENTITY).
function parkCrossings(seed) {
  const s = parkCrossingsStepper(seed);
  while (s.step());
  return s.result;
}
```

- [ ] **Step 4: 스테퍼를 export 한다**

```bash
grep -n "parkCrossings," campaign.js
```
찾은 줄의 `parkCrossings,` 를 `parkCrossings, parkCrossingsStepper,` 로 바꾼다.

- [ ] **Step 5: 게이트 C가 green 이고 결과가 안 바뀌었는지 확인한다**

```bash
TEST_GREP='CAMP-CROSSINGS-STEPPER-IDENTITY' node engine.test.js
node -e "const C=require('./campaign.js'); console.log('slots', C.parkCrossings(12345).length);"
```
Expected: 게이트 PASS, `slots 23`.

- [ ] **Step 6: 크로싱 소비 게이트의 FAIL 이름 집합이 안 바뀌었는지 확인한다**

```bash
TEST_GREP='CROSS' node engine.test.js 2>&1 | grep '^FAIL:' | sort > /tmp/cross-after.txt
git stash && TEST_GREP='CROSS' node engine.test.js 2>&1 | grep '^FAIL:' | sort > /tmp/cross-before.txt; git stash pop
diff /tmp/cross-before.txt /tmp/cross-after.txt
```
Expected: `diff` 출력 비어 있음.

- [ ] **Step 7: 커밋**

```bash
git add campaign.js engine.test.js
git commit -m "refactor(campaign): parkCrossings 를 한 칸씩 굴릴 수 있는 스테퍼 위에 얹는다

부팅이 12~16초 멈추고 그 중 92%가 이 함수 하나였다(실측: parkCrossings
16.3초 / createRun 전체 12.7초, 나머지는 parkStart 929ms + parkPlayout
191ms + parkTasks 0ms). 단일 동기 map 루프라 그동안 브라우저는 한
프레임도 못 그렸다.

23칸 루프를 step() 하나씩 굴리는 팩토리로 펴고, parkCrossings 는 그것을
끝까지 굴리는 껍질로 남겼다. 결과는 불변이다. picks(P13.1 arch
de-collision)는 팩토리 클로저에 두었다 — avoidArchOf 를 쓰는 슬롯은 x7
하나이고 그것이 x4 를 읽는다."
```

---

### Task 4: `deferCrossings` — 크로싱을 부팅에서 떼어낸다

**Files:**
- Modify: `campaign.js:2045-2078`(`_beginParkRun`)
- Test: `engine.test.js` (파일 끝)

**Interfaces:**
- Produces: `createRun({ ..., deferCrossings: true })` → `run.park.crossings === []` (빈 배열, **`null` 아님**).

**설계 주의 — `null` 이면 숨은 16초가 생긴다.**

| 위치 | 형태 | `[]`일 때 | `null`일 때 |
|---|---|---|---|
| `app.js:11339` `_pickerTiles` | `[...(pk.crossings \|\| [])]` | 타일 0개 | 타일 0개 |
| `campaign.js:4600` `runParkCrossing` | `pk.crossings \|\| parkCrossings(run.seed)` | 빈 결과 | **동기 16초 재계산** |
| `campaign.js:5051` `_parkLiveCrossings` | `run.park.crossings ? … : parkCrossings(run.seed)` | 빈 결과 | **동기 16초 재계산** |

- [ ] **Step 1: 게이트 D를 먼저 쓴다 (engine.test.js 끝에 append)**

```js
/* ---------------- CAMP-DEFER-CROSSINGS-IS-OPT-IN ------------------------
   부팅 게이지는 크로싱 23칸을 프레임에 걸쳐 굴린다. 그러려면 createRun 이
   크로싱 없이 돌아올 수 있어야 하는데, 그 플래그가 LIVE_OPTS 로 새면
   agent_harness(232행)와 기존 게이트(14738·15395행)가 크로싱 없는 런을 받는다.
   그리고 빈 값은 [] 여야 한다 — null 이면 runParkCrossing/_parkLiveCrossings 의
   || 폴백이 걸려 게이지 뒤에 숨은 16초 동기 재계산이 생긴다. */
test('CAMP-DEFER-CROSSINGS-IS-OPT-IN: 미루기는 start() 전용이고 빈 값은 []다', () => {
  const CAMPD = require('./campaign.js');
  const OPTS = CAMPD.LIVE_OPTS || {};
  assert.ok(!('deferCrossings' in OPTS),
    'LIVE_OPTS 에 deferCrossings 가 있다 — 헤드리스 프로브와 기존 게이트가 오염된다');

  const SEED = 4242;
  const full = CAMPD.createRun({ ...OPTS, seed: SEED });
  assert.strictEqual(full.park.crossings.length, CAMPD.PARK_CROSSINGS.length,
    `기본 런의 crossings 가 ${full.park.crossings.length} 칸이다 — 로스터 전부여야 한다`);

  const lazy = CAMPD.createRun({ ...OPTS, seed: SEED, deferCrossings: true });
  assert.ok(Array.isArray(lazy.park.crossings),
    'deferCrossings 런의 crossings 가 배열이 아니다 — null 이면 || 폴백이 걸려 숨은 16초가 생긴다');
  assert.strictEqual(lazy.park.crossings.length, 0,
    'deferCrossings 인데 크로싱이 계산됐다 — 미룬 게 아니다');

  // park 의 나머지는 그대로 — 미루는 것은 크로싱 하나다.
  assert.strictEqual(lazy.park.demoSeed, full.park.demoSeed);
  assert.strictEqual(lazy.park.gameSeed, full.park.gameSeed);
  assert.deepStrictEqual(lazy.park.persona, full.park.persona);
  assert.deepStrictEqual(lazy.park.demo, full.park.demo);
  assert.strictEqual(lazy.park.tasks.length, full.park.tasks.length);

  // 미룬 창에서 두 소비처는 조용히 빈 결과를 낸다(폴백이 안 걸린다). 우연이 아니라
  // 기록된 성질이다 — Task 5 는 이 창에 어떤 라우트도 못 닿게 하는 것으로 막는다.
  assert.deepStrictEqual(CAMPD._parkLiveCrossings(lazy), [],
    '_parkLiveCrossings 가 빈 배열이 아니다 — 폴백이 걸려 숨은 재계산이 돈다');
  assert.strictEqual(CAMPD.runParkCrossing(lazy, 'cx:y20'), null,
    'runParkCrossing 이 빈 목록에서 무언가를 찾았다');
});
```

- [ ] **Step 2: 게이트 D가 red 인지 확인한다**

Run: `TEST_GREP='CAMP-DEFER-CROSSINGS-IS-OPT-IN' node engine.test.js`
Expected: `FAIL` — "deferCrossings 인데 크로싱이 계산됐다". (`createRun` 두 번이라 ~25초.)

- [ ] **Step 3: `_beginParkRun` 에 플래그를 넣는다 (campaign.js `crossings: parkCrossings(seed),` 줄)**

```js
    // deferCrossings (2026-08-05): 부팅 로딩 게이지는 이 23칸을 프레임에 걸쳐 직접
    // 굴린다(app.js start()). 그때만 여기서 미룬다. opt-in 이고 LIVE_OPTS 에 절대
    // 넣지 않는다 — agent_harness 와 기존 게이트가 그 객체를 공유한다.
    // 빈 값은 [] 다. null 이면 runParkCrossing/_parkLiveCrossings 의 폴백이 걸려
    // 게이지 뒤에 숨은 동기 재계산이 생긴다.
    crossings: run.config.deferCrossings ? [] : parkCrossings(seed),
```

- [ ] **Step 4: 게이트 D가 green 인지 확인한다**

Run: `TEST_GREP='CAMP-DEFER-CROSSINGS-IS-OPT-IN' node engine.test.js`
Expected: PASS.

- [ ] **Step 5: 커밋**

```bash
git add campaign.js engine.test.js
git commit -m "feat(campaign): deferCrossings 로 크로싱을 부팅에서 뗀다

opt-in 플래그다. LIVE_OPTS 에는 넣지 않는다 — agent_harness(232행)와
기존 게이트(14738·15395행)가 그 객체를 공유하므로 거기 넣으면 헤드리스
프로브가 크로싱 없는 런을 받는다.

빈 값은 null 이 아니라 [] 다. runParkCrossing 과 _parkLiveCrossings 는
'없으면 다시 계산한다'는 뜻의 || 폴백을 쓰는데, null 이면 그것이 걸려
게이지 뒤에 숨은 16초 동기 재계산이 생긴다."
```

---

### Task 5: 보드 상단 게이지 바 + `start()` 프레임 분할

**Files:**
- Modify: `index.html:130-131`, `style.css:119` 근처, `app.js:12158-12226`(`start()`), `app.js:12731` 근처(window export)
- Test: `engine.test.js` (파일 끝)

**Interfaces:**
- Consumes: Task 3의 `C.parkCrossingsStepper(seed)`, Task 4의 `deferCrossings`.
- Produces: `function _bootGaugeTotal(stepper)` → `stepper.total + 1`.
- Produces: `bootGaugeShow(total)`, `bootGaugeTick()`, `bootGaugeHide()` — DOM 전용.

**설계 주의 — 칸 비용이 균등하지 않다.** 실측: y56 5,761ms · y52 5,754ms · y16 5,439ms · y53 4,689ms … y58 410ms (14배). 바는 고르게 차지 않고 상위 칸에서 머문다. 그래도 칸 수를 센다 — 시간을 세면 느린 기기에서 100%에 버티고 빠른 기기에서 중간에 끝나, 판독 화면이 지키는 "모르는 것을 아는 척하지 않는다"를 깬다.

- [ ] **Step 1: 게이트 E를 먼저 쓴다 (engine.test.js 끝에 append)**

```js
/* ---------------- BOOT-GAUGE-COUNTS-REAL-WORK ---------------------------
   로딩 바가 세는 것은 실제 작업이어야 한다. 총량을 상수 24 로 박으면 로스터가
   늘어나는 날 바가 조용히 거짓말한다. 총량은 스테퍼가 스스로 말한 total 에서
   유도돼야 한다. +1 은 createRun 자신의 틱이다 — 크로싱을 미뤄도 보드 두 장에
   실측 ~1.1초가 들고, 그 시간을 0/N 에 세워 두면 바가 멈춘 것으로 보인다. */
test('BOOT-GAUGE-COUNTS-REAL-WORK: 게이지 총량은 로스터에서 유도된다', () => {
  const src = fs.readFileSync(path.join(__dirname, 'app.js'), 'utf8');
  const brace = (head) => {
    const at = src.indexOf(head);
    assert.ok(at >= 0, `app.js 에서 "${head}" 를 못 찾았다`);
    let d = 0;
    for (let j = src.indexOf('{', at); j < src.length; j++) {
      if (src[j] === '{') d++;
      else if (src[j] === '}' && --d === 0) return src.slice(at, j + 1);
    }
    assert.fail(`"${head}" 를 brace-match 하지 못했다`);
  };
  const total = new Function(brace('function _bootGaugeTotal(') + '; return _bootGaugeTotal;')();
  assert.strictEqual(total({ total: 5 }), 6, '5칸 스테퍼의 총량이 6 이 아니다');
  assert.strictEqual(total({ total: 23 }), 24, '23칸 스테퍼의 총량이 24 가 아니다');
  assert.strictEqual(total({ total: 40 }), 41,
    '총량이 스테퍼를 안 따라간다 — 상수로 박혀 있으면 로스터가 늘 때 바가 거짓말한다');

  const sBody = brace('function start()');
  assert.ok(sBody.indexOf('deferCrossings') !== -1,
    'start() 가 크로싱을 안 미룬다 — 12초가 여전히 통짜 정지다');
  assert.ok(sBody.indexOf('parkCrossingsStepper') !== -1, 'start() 가 스테퍼를 안 굴린다');

  const html = fs.readFileSync(path.join(__dirname, 'index.html'), 'utf8');
  const stageAt = html.indexOf('<div id="stage">');
  assert.ok(stageAt >= 0, 'index.html 에 #stage 가 없다');
  assert.ok(html.indexOf('id="bootbar"') > stageAt,
    '#bootbar 가 #stage 안에 없다 — 보드 상단에 못 붙는다');
  const css = fs.readFileSync(path.join(__dirname, 'style.css'), 'utf8');
  assert.ok(/#bootbar\s*\{[^}]*top:\s*0/.test(css), '#bootbar 가 상단(top:0)에 고정돼 있지 않다');
});
```

- [ ] **Step 2: 게이트 E가 red 인지 확인한다**

Run: `TEST_GREP='BOOT-GAUGE-COUNTS-REAL-WORK' node engine.test.js`
Expected: `FAIL` — `_bootGaugeTotal` 을 못 찾았다.

- [ ] **Step 3: 바를 DOM에 넣는다 (index.html `<div id="stage">` 다음 줄, 캔버스보다 앞)**

```html
    <div id="stage">
      <!-- 부팅 로딩 게이지 (2026-08-05): 부팅이 실제로 12~16초 멈춘다(측정: createRun
           12.7초 중 parkCrossings 16.3초가 92%). 그 정지를 24눈금으로 세어 보인다.
           #annot/#tutCards 와 같은 층 — #stage 는 position:relative 이고 보드 캔버스와
           정확히 겹친다. 캔버스 배선이 없으므로 보드가 비어 있는 부팅 중에도 그려진다. -->
      <div id="bootbar"><i></i></div>
      <canvas id="board" width="540" height="540"></canvas>
```

- [ ] **Step 4: 바 스타일을 넣는다 (style.css:119 `#stage` 다음)**

```css
#bootbar {
  position: absolute; top: 0; left: 0; right: 0; height: 6px; z-index: 6;
  background: rgba(255, 255, 255, .08); border-radius: 10px 10px 0 0;
  overflow: hidden; pointer-events: none; display: none;
}
#bootbar.on { display: block; }
#bootbar > i {
  display: block; height: 100%; width: 0;
  background: #2a6df4; transition: width .12s linear;
}
```

- [ ] **Step 5: 게이지 헬퍼를 `start()` 앞에 넣는다 (app.js)**

```js
// ---- 부팅 로딩 게이지 (2026-08-05). 부팅은 실제로 12~16초 멈춘다: 측정상 createRun
// 한 번이 12.7초이고 그 중 parkCrossings 가 16.3초 — 92% — 이며 그것은 23칸 map
// 루프다. 단일 동기 호출이라 그동안 브라우저는 한 프레임도 못 그린다: 지금 자리에
// 바를 얹으면 0%에서 얼어붙은 채 12초 있다가 사라진다. 그래서 이 일의 본체는 바를
// 그리는 것이 아니라 부팅을 24조각으로 쪼개는 것이다.
//
// 칸 비용은 고르지 않다(실측 410ms ~ 5,761ms, 14배). 그래서 바는 균등하게 차지 않고
// 무거운 칸에서 머문다. 그래도 칸을 센다 — 시간을 세면 느린 기기에서 100%에 버티고
// 빠른 기기에서 중간에 끝나, 판독 화면이 지키는 "모르는 것을 아는 척하지 않는다"를 깬다.
let _bootGauge = null;
function _bootGaugeTotal(stepper) { return stepper.total + 1; }
function bootGaugeShow(total) {
  const el = document.getElementById('bootbar');
  _bootGauge = { total, done: 0 };
  if (el) { el.classList.add('on'); const f = el.firstElementChild; if (f) f.style.width = '0%'; }
}
function bootGaugeTick() {
  if (!_bootGauge) return;
  _bootGauge.done++;
  const el = document.getElementById('bootbar');
  const f = el && el.firstElementChild;
  if (f) f.style.width = Math.min(100, _bootGauge.done / _bootGauge.total * 100) + '%';
}
function bootGaugeHide() {
  const el = document.getElementById('bootbar');
  if (el) el.classList.remove('on');
  _bootGauge = null;
}
```

- [ ] **Step 6: `start()` 의 꼬리를 프레임 분할로 교체한다 (app.js:12207-12225)**

앞부분(상태 초기화)은 손대지 않는다.

```js
  const LIVE_OPTS = C.LIVE_OPTS || { slice2Families: true, daBattery: true, daBatteryValueFirst: true, daBatteryDiverseOrderings: true, boardN: 16 };
  const seed0 = (Date.now() % 100000) | 0;
  // 부팅을 프레임에 걸쳐 편다 (2026-08-05). deferCrossings 는 여기서만 붙인다 —
  // LIVE_OPTS 에 넣으면 agent_harness 와 기존 게이트가 크로싱 없는 런을 받는다.
  const probe = C.parkCrossingsStepper(seed0);
  bootGaugeShow(_bootGaugeTotal(probe));
  const frame = (fn) => (window.requestAnimationFrame ? window.requestAnimationFrame(fn) : after(16, fn));
  frame(() => {
    // 틱 1: 런을 짓는다. 크로싱은 빠져 있으므로 실측 ~1.1초.
    let run = null;
    for (let i = 0; i < 120; i++) {
      const cand = C.createRun(Object.assign({ seed: (seed0 + i) % 100000, deferCrossings: true }, LIVE_OPTS));
      if (C._isOrderingCycle && C._isOrderingCycle(cand.ruleSet)) { run = cand; break; }
    }
    G.campaign = run || C.createRun(Object.assign({ seed: seed0, deferCrossings: true }, LIVE_OPTS));
    bootGaugeTick();
    // 틱 2..N: 크로싱을 한 프레임에 한 칸씩. 스테퍼는 실제로 쓰이는 런의 시드로 다시
    // 만든다 — 시드 스캔이 seed0 이 아닌 후보를 골랐을 수 있다.
    const st = C.parkCrossingsStepper(G.campaign.seed);
    const pump = () => {
      if (st.step()) { bootGaugeTick(); return frame(pump); }
      G.campaign.park.crossings = st.result;   // 부착. 이 뒤에야 라우팅이 열린다.
      bootGaugeHide();
      setHint('① 시연 — 새 동료가 자기 규칙을 시연합니다(번쩍 = 단서, 점수 미반영). (자세히: ? 안내)');
      draw();
      // parkBootRoute 는 크로싱 부착 뒤에만 걸린다 — 그래야 허브/세션이 빈 목록을
      // 보는 창이 없다.
      after(400, parkBootRoute);
    };
    frame(pump);
  });
}
```

- [ ] **Step 7: 게이지 헬퍼를 캡처 하네스에 노출한다 (app.js:12731 다음)**

```js
    // 부팅 게이지 (2026-08-05): 캡처 하네스가 바가 걸린 프레임을 찍을 수 있게.
    window._bootGaugeTotal = _bootGaugeTotal; window.bootGaugeShow = bootGaugeShow;
    window.bootGaugeTick = bootGaugeTick; window.bootGaugeHide = bootGaugeHide;
```

- [ ] **Step 8: 게이트 E가 green 이고 문법이 성한지 확인한다**

```bash
node -e "new Function(require('fs').readFileSync('app.js','utf8'))" && echo "app.js parses"
TEST_GREP='BOOT-GAUGE-COUNTS-REAL-WORK' node engine.test.js
```

- [ ] **Step 9: 커밋**

```bash
git add index.html style.css app.js engine.test.js
git commit -m "feat(boot): 보드 상단에 24눈금 실측 로딩 게이지를 세운다

부팅이 실제로 12~16초 멈추는데 화면은 아무 말도 안 했다. 단일 동기
호출이라 바를 그냥 얹으면 0%에서 얼어붙는다 — 그래서 이 변경의 본체는
부팅을 24조각으로 쪼개는 것이다: 틱 1 은 createRun(크로싱 제외, ~1.1초),
틱 2..24 는 크로싱 23칸을 한 프레임에 한 칸씩.

칸 비용은 410ms~5,761ms 로 14배 편차라 바는 고르게 차지 않는다. 그래도
시간이 아니라 칸을 센다 — 시간을 세면 느린 기기에서 100%에 버티고 빠른
기기에서 중간에 끝난다.

크로싱 부착은 parkBootRoute 예약보다 앞이다."
```

---

### Task 6: Phase 1·2 브라우저 실물 확인

게이트는 코드를 재지 화면을 재지 않는다.

- [ ] **Step 1: 정적 서버를 띄운다**

```bash
cd "$(git rev-parse --show-toplevel)" && python3 -m http.server 8765
```
브라우저에서 `http://localhost:8765/`.

- [ ] **Step 2: 로딩 게이지 확인**

1. 페이지를 열면 **보드 상단에 파란 바가 즉시** 보인다(빈 화면이 아니다).
2. 바가 **끊기지 않고** 찬다. 무거운 칸(y16·y52·y53·y56)에서 몇 초 머무는 것은 정상.
3. 바가 다 찬 뒤 사라지고 **0.4초 안에** 보드가 살아난다. 그보다 오래 검은 화면이면 부착 뒤에 숨은 정지가 있다.

- [ ] **Step 3: 카드1 게이트 확인**

1. 보드가 어두워지고 **카드1이 정중앙**. 주민은 **걷지 않는다**.
2. "계속 →" 클릭 → 스크림이 걷히고 시연 1막 시작.
3. 카드1에서 **아무 키** → 같은 일(1막이 건너뛰어지지 않고 처음부터 재생).
4. 카드1에서 **우상단 건너뛰기 칩** 클릭 → 고르기 판.
5. 카드1에서 **Escape** → 고르기 판.

- [ ] **Step 4: 카드2 순차 확인**

1. 3막이 끝나면 **카드2가 정중앙**. "이제 당신 차례"는 **안 보인다**.
2. "직접 걸어보기 →" → 카드2 사라지고 **그제야** "이제 당신 차례"가 뜬다.
3. 화살표 한 번 → 핸드오프가 사라지고 **그 화살표대로 한 칸 걷는다**.

- [ ] **Step 5: 샤드 델타를 잰다**

```bash
for k in $(seq 0 9); do
  TEST_STRIDE=10 TEST_OFFSET=$k node engine.test.js 2>&1 | grep '^FAIL:'
done | sort > /tmp/after.txt
git stash && for k in $(seq 0 9); do
  TEST_STRIDE=10 TEST_OFFSET=$k node engine.test.js 2>&1 | grep '^FAIL:'
done | sort > /tmp/before.txt; git stash pop
diff /tmp/before.txt /tmp/after.txt
```
Expected: `diff` 비어 있음. 새 FAIL 이 하나라도 나오면 이름과 메시지를 그대로 보고하고 멈춘다.

- [ ] **Step 6: 새 게이트 다섯이 전부 도는지 확인한다**

```bash
for g in PARK-TUT-GATE-BEFORE-WATCH PARK-TUT-CARD2-SEQUENCED \
         CAMP-CROSSINGS-STEPPER-IDENTITY CAMP-DEFER-CROSSINGS-IS-OPT-IN \
         BOOT-GAUGE-COUNTS-REAL-WORK; do
  echo "--- $g"; TEST_GREP="$g" node engine.test.js 2>&1 | tail -2
done
```
Expected: 다섯 줄 모두 `ALL PASS 1 (of ... total; chunked run)`

- [ ] **Step 7: 검증 기록 커밋**

```bash
git commit --allow-empty -m "test: Phase 1-2 를 브라우저·샤드 델타로 확인한다

브라우저: 바가 즉시 보이고 끊기지 않고 차며, 다 찬 뒤 0.4초 안에 보드가
산다. 카드1은 시연을 붙잡고 키·클릭·건너뛰기 칩·Escape 네 경로가 모두
의도대로 간다. 카드2가 물러난 뒤에야 핸드오프가 뜨고 다음 화살표는
삼켜지지 않는다.

샤드 10개 개별 실행 FAIL 이름 델타 0. 새 게이트 다섯은 TEST_GREP 으로
직접 확인했다 — 파일 끝 테스트는 앞 샤드가 먼저 죽으면 영영 안 도는 자리다."
```

---
---

# Phase 3 — 증인 복구 + Track A (y20 발견 간격)

Phase 4·5 가 기대는 게이트 넷이 base 에서 이미 red 다. Phase 3 이 그 중 둘을 고치고(나머지 둘은 각 트랙이 안고 간다), 가장 작은 트랙 A 로 파이프라인을 확인한다.

### Task 7: `PUSH-DEMO-FORK-FINGERPRINT` — Track C 의 포크 증인을 새로 세운다

Track C 는 `_parkPushBuild` 를 공유하는 네 슬롯(xs·y23·y50·y58) 중 **y50 만** 바꾼다. 원안은 `CROSS-DEMO-SEAM` 을 "포크가 샜는지의 증인"으로 지목했으나, 그 게이트는 슬롯 집합 단언에서 먼저 죽어 **바이트 비교에 도달하지 못한다**. 나머지 세 슬롯이 조용히 바뀌어도 아무도 모른다.

`CROSS-DEMO-SEAM` 의 골든 목록은 **이 작업에서 고치지 않는다** — 로스터 정리의 잔해이지 이 작업이 만든 빚이 아니고, 손대면 이 작업의 델타에 남의 빚이 섞인다.

**Files:**
- Test: `engine.test.js` (파일 끝)

**Interfaces:**
- Produces: 테스트 파일 안의 상수 `PUSH_DEMO_FP` — `{ xs, y23, y58 }` 세 해시 문자열.

- [ ] **Step 1: 지문을 뜬다 (base 에서)**

```bash
node -e "
const crypto = require('crypto');
const C = require('./campaign.js');
const stable = (v) => {
  if (v instanceof Set) return 'S[' + [...v].sort((a,b)=>a-b).join(',') + ']';
  if (Array.isArray(v)) return '[' + v.map(stable).join(',') + ']';
  if (v && typeof v === 'object') return '{' + Object.keys(v).sort().map(k => k + ':' + stable(v[k])).join(',') + '}';
  return String(v);
};
for (const id of ['xs','y23','y58']) {
  const cx = C.PARK_CROSSINGS.find(c => c.id === id);
  const dSeed = (12345 * 61 + 11 + cx.si * 197) >>> 0;
  const cell = C._parkCrossingDemoCell(cx.kind, cx.demoMech, dSeed, cx.demoHaz);
  console.log(id, crypto.createHash('sha256').update(stable(cell)).digest('hex').slice(0, 16));
}
"
```
출력 세 줄을 그대로 다음 스텝의 상수에 적는다.

- [ ] **Step 2: 게이트를 쓴다 (engine.test.js 끝에 append)**

`<xs 해시>` 등은 Step 1 출력으로 채운다.

```js
/* ---------------- PUSH-DEMO-FORK-FINGERPRINT ---------------------------
   _parkPushBuild 는 네 슬롯(xs·y23·y50·y58)의 시연 보드를 만든다. y50 에 rivalPads
   포크를 심을 때 나머지 셋이 같이 움직이면 세 자리의 측정치가 한꺼번에 무효가 된다.
   CROSS-DEMO-SEAM 이 그 일을 하기로 돼 있었지만 그 게이트는 슬롯 집합 단언에서 먼저
   죽어 바이트 비교에 도달하지 못한다(base 에서 red 확인). PARK-YARD-FROZEN 과 같은
   실패 모드다 — 값 비교 앞의 집합 단언이 값 비교를 영원히 가린다.
   그래서 세 슬롯의 시연 셀 지문을 여기에 직접 핀으로 박는다. y50 은 의도적으로
   바뀌므로 목록에 없다. */
test('PUSH-DEMO-FORK-FINGERPRINT: y50 포크가 xs·y23·y58 시연으로 새지 않는다', () => {
  const crypto = require('crypto');
  const CAMPF = require('./campaign.js');
  const PUSH_DEMO_FP = { xs: '<xs 해시>', y23: '<y23 해시>', y58: '<y58 해시>' };
  const stable = (v) => {
    if (v instanceof Set) return 'S[' + [...v].sort((a, b) => a - b).join(',') + ']';
    if (Array.isArray(v)) return '[' + v.map(stable).join(',') + ']';
    if (v && typeof v === 'object')
      return '{' + Object.keys(v).sort().map(k => k + ':' + stable(v[k])).join(',') + '}';
    return String(v);
  };
  const SEED = 12345;
  for (const id of Object.keys(PUSH_DEMO_FP)) {
    const cx = CAMPF.PARK_CROSSINGS.find(c => c.id === id);
    assert.ok(cx, `${id} 을 로스터에서 못 찾았다 — 이 핀은 더 이상 아무것도 안 지킨다`);
    assert.strictEqual(cx.demoMech.moveMech, 'push',
      `${id} 이 더 이상 push 시연이 아니다 — 포크 누수를 잴 이유가 사라졌다`);
    const dSeed = (SEED * 61 + 11 + cx.si * 197) >>> 0;
    const cell = CAMPF._parkCrossingDemoCell(cx.kind, cx.demoMech, dSeed, cx.demoHaz);
    const fp = crypto.createHash('sha256').update(stable(cell)).digest('hex').slice(0, 16);
    assert.strictEqual(fp, PUSH_DEMO_FP[id],
      `${id} 의 시연 셀이 바뀌었다 (${PUSH_DEMO_FP[id]} -> ${fp}) — y50 포크가 공유 모듈로 샜다`);
  }
});
```

- [ ] **Step 3: 게이트가 green 인지 확인한다 (이 게이트만은 처음부터 green 이 맞다)**

Run: `TEST_GREP='PUSH-DEMO-FORK-FINGERPRINT' node engine.test.js`
Expected: PASS.

> 다른 모든 게이트와 달리 이것은 **핀이지 요구가 아니다** — 지금 상태를 사진 찍어 두는 것이 목적이므로 base 에서 green 인 것이 정상이다. 대신 "무엇을 재는가"를 Step 4 가 확인한다.

- [ ] **Step 4: 핀이 실제로 이빨이 있는지 확인한다**

`PUSH_DEMO_FP.xs` 의 마지막 글자를 임시로 바꿔 red 가 나는지 본다.

```bash
TEST_GREP='PUSH-DEMO-FORK-FINGERPRINT' node engine.test.js 2>&1 | head -3
```
Expected: `FAIL ... xs 의 시연 셀이 바뀌었다` — 확인 후 **원래 값으로 되돌린다**.

- [ ] **Step 5: 커밋**

```bash
git add engine.test.js
git commit -m "test: push 시연 공유 모듈에 지문 핀을 박는다

Track C 는 _parkPushBuild 를 공유하는 네 슬롯 중 y50 만 바꾼다. 나머지
셋이 같이 움직이면 세 자리의 측정치가 한꺼번에 무효가 되는데, 그 일을
하기로 돼 있던 CROSS-DEMO-SEAM 은 base 에서 이미 red 다 — 슬롯 집합
단언에서 죽어 바이트 비교에 도달하지 못한다(PARK-YARD-FROZEN 과 같은
실패 모드).

xs·y23·y58 의 시연 셀 지문을 직접 핀으로 박았다. CROSS-DEMO-SEAM 의
골든 목록은 손대지 않는다 — 로스터 정리의 잔해이지 이 작업의 빚이 아니고,
고치면 이 작업의 델타에 남의 빚이 섞인다."
```

---

### Task 8: `Y20/Y26-DEMO-SHARED-CLAIM` 의 눈을 뜨게 한다 (Track B 선행)

이 게이트는 `y26: roster must opt into shared-claim staging` 로 죽는다. y26 은 로스터에서 사라졌다. Track B 는 이 게이트에 y46 을 더할 계획인데, **실행이 y46 까지 못 간다.**

**Files:**
- Modify: `engine.test.js:8404-8410` 근처(spec 목록)

- [ ] **Step 1: 게이트의 spec 목록을 읽는다**

```bash
sed -n '8395,8425p' engine.test.js
```
`y26` 항목의 정확한 형태를 확인한다(이 계획은 그 리터럴을 미리 못 적는다 — 직접 읽고 지운다).

- [ ] **Step 2: y26 항목만 제거한다**

`sharedClaim` 을 쓰는 슬롯은 현재 **y20 하나뿐**이다(`campaign.js:3095`). 게이트의 spec 목록에서 y26 행을 지운다. **바를 낮추는 것이 아니라 사실을 따라가는 것이다** — 없는 슬롯에 옵트인을 요구할 수는 없다.

테스트 이름의 `Y20/Y26` 은 **그대로 둔다.** 이름을 바꾸면 이 게이트를 조준하던 모든 기록·문서·명령이 0매칭이 된다.

- [ ] **Step 3: 게이트가 y20 단독으로 green 인지 확인한다**

Run: `TEST_GREP='Y20/Y26-DEMO-SHARED-CLAIM' node engine.test.js`
Expected: PASS. **여기서 green 이 안 나오면 y26 말고 다른 것도 깨져 있다는 뜻이니, Track B 에 들어가기 전에 그것을 먼저 보고한다.**

- [ ] **Step 4: 커밋**

```bash
git add engine.test.js
git commit -m "test: Y20/Y26-DEMO-SHARED-CLAIM 에서 사라진 y26 을 뺀다

이 게이트는 base 에서 'y26: roster must opt into shared-claim staging'
으로 죽고 있었다. y26 은 로스터 정리 때 사라졌고 sharedClaim 을 쓰는
슬롯은 y20 하나뿐이다. 없는 슬롯에 옵트인을 요구하는 단언이 그 뒤의
모든 검사를 가리고 있었다.

Track B 가 이 게이트에 y46 을 더할 예정이라 선행으로 눈을 뜨게 한다.
테스트 이름은 그대로 둔다 — 바꾸면 이 게이트를 조준하던 기록이 전부
0매칭이 된다."
```

---

### Task 9: Track A — y20 발견 간격 (엔진 0 바이트)

파랑/분홍 두 발견 박자가 붙어 있어 "두 마음이 같은 보석을 각자 발견했다"가 한 사건으로 뭉개진다.

**Files:**
- Modify: `app.js:265`(상수), `app.js:856-857`(dwell 반환)

**Interfaces:**
- Produces: `const PARK_NOTICE_HOLD_MS = 1600;`

**기각한 레버 둘 (여기 적는 이유: 나중에 "왜 더 쉬운 길을 안 갔나"가 반드시 다시 나온다).**
1. `_parkSharedClaimNotice` 의 턴 간격 `+2` → `P.mode='toGem'` 시점이 밀려 분홍 궤적·`awards` 가 바뀌고 `Y20/Y26-DEMO-SHARED-CLAIM`·`CROSS-LEGIBLE-DEMO`·y20 pairing 이 전부 재측정 대상이 된다.
2. `PARK_EVENT_MS` 자체를 올림 → 모든 시연의 모든 강조 박자가 같이 느려진다.

- [ ] **Step 1: 상수를 넣는다 (app.js:265 다음 줄)**

```js
const PARK_PER_CELL_MS = 130;   // slide glide: uniform per-cell dwell (distance-proportional)
// 발견 말풍선은 한 박자 더 머문다 (2026-08-05): 파랑/분홍 두 발견이 붙어 있어 "두 마음이
// 같은 보석을 각자 발견했다"가 한 사건으로 뭉개졌다. 엔진은 0 바이트 — 턴 간격을 늘리면
// P.mode='toGem' 이 밀려 분홍 궤적과 awards 가 전부 바뀐다. 늘리는 것은 체류 시간뿐이다.
const PARK_NOTICE_HOLD_MS = 1600;
```

- [ ] **Step 2: dwell 반환을 notice-인지로 바꾼다 (app.js:857)**

```js
  const emphasis = a.cue.deep || a.cue.take || a.cue.notice || a.cue.delegate || conflict || newBeat;
  // 파랑 발견만 길게 (2026-08-05). 분홍 발견을 늘리면 그 뒤 의사결정 장면까지 밀린다.
  if (a.cue.notice && a.cue.notice.seat === 0) return PARK_NOTICE_HOLD_MS;
  return emphasis ? PARK_EVENT_MS : Math.max(PARK_STEP_MS, cells * PARK_PER_CELL_MS);
```

- [ ] **Step 3: 문법과 델타를 확인한다**

```bash
node -e "new Function(require('fs').readFileSync('app.js','utf8'))" && echo "app.js parses"
for k in $(seq 0 9); do TEST_STRIDE=10 TEST_OFFSET=$k node engine.test.js 2>&1 | grep '^FAIL:'; done | sort > /tmp/a-after.txt
git stash && for k in $(seq 0 9); do TEST_STRIDE=10 TEST_OFFSET=$k node engine.test.js 2>&1 | grep '^FAIL:'; done | sort > /tmp/a-before.txt; git stash pop
diff /tmp/a-before.txt /tmp/a-after.txt
```
Expected: 파싱 OK, `diff` 비어 있음. (엔진 0 바이트라 델타가 있으면 전제가 틀린 것이다.)

- [ ] **Step 4: 캡처 두 장**

`__PARK_CAPTURE__` + `_frozen` 으로 파랑-! 프레임과 분홍-! 프레임을 찍는다. 캡처는 `a._frozen` 에서 즉시 반환하므로 타이밍 변경의 영향을 받지 않는다 — 두 장이 **서로 다른 프레임**임을 확인하는 것이 목적이다.

- [ ] **Step 5: 커밋**

```bash
git add app.js
git commit -m "feat(y20): 파랑 발견 말풍선을 한 박자 더 머물게 한다

파랑/분홍 두 발견 박자가 붙어 있어 '두 마음이 같은 보석을 각자 발견했다'가
한 사건으로 뭉개졌다.

엔진은 0 바이트다. _parkSharedClaimNotice 의 턴 간격을 늘리는 길은
기각했다 — P.mode='toGem' 이 밀려 분홍 궤적과 awards 가 바뀌고 게이트
셋이 재측정 대상이 된다. PARK_EVENT_MS 를 통째로 올리는 길도 기각했다 —
모든 시연의 모든 강조 박자가 같이 느려진다.

늘리는 것은 파랑 발견 프레임의 체류 시간뿐이다. 분홍 발견은 900ms 그대로 —
늘리면 그 뒤 의사결정 장면까지 밀린다."
```

---
---

# Phase 4 — Track B: y46 찜 오프너 (분홍 발견 → 찜 → 파랑 발견)

**선행: Task 8.**

y46 시연은 그냥 걷기로 시작한다. 첫 프레임에 누가 무엇을 원하는지 선언이 없다. y20 의 `sharedClaim` 기계를 상속받되 **순서를 분홍 → 파랑**으로 뒤집는다.

### Task 10: y46 착수 전 베이스라인을 기록한다

`CAMP-CROSS-SWEEP` 이 red 인 이유는 **y46 자신**이다: `ship: true` 인데 play cell 이 `sweep -1`(EXHAUSTED). y46 시연 보드가 바뀌면 `demoCell` 이 바뀌고 `_parkCrossingPlayCell(kind, demoCell, ...)` 이 그것을 받으므로 **play 다리의 sweep 이 다시 굴려진다.** Track B 는 자기를 판정하는 게이트를 고칠 수도, 더 망칠 수도 있다.

**Files:** 없음 (측정 전용). 결과는 Task 12 의 커밋 메시지에 들어간다.

- [ ] **Step 1: y46 의 현재 수치를 전부 적는다**

```bash
echo "=== CAMP-CROSS-SWEEP (y46 sweep 값을 적을 것) ==="
TEST_GREP='CAMP-CROSS-SWEEP' node engine.test.js 2>&1 | head -4
echo "=== CROSS-LEGIBLE-DEMO (y46 need 값) ==="
TEST_GREP='CROSS-LEGIBLE-DEMO' node engine.test.js 2>&1 | grep -o 'y46 need [0-9]*'
echo "=== PARK_Y46_SHIPPABLE ==="
node -e "const C=require('./campaign.js'); console.log(JSON.stringify(C.PARK_Y46_SHIPPABLE));"
```

- [ ] **Step 2: 세 수치를 스크래치 파일에 남긴다**

```bash
mkdir -p /tmp/y46 && cat > /tmp/y46/baseline.txt <<'EOF'
# y46 착수 전 (base) — Task 12 가 이 값과 대조한다
CAMP-CROSS-SWEEP y46 sweep : -1!EXHAUSTED   (게이트 red 의 원인)
CROSS-LEGIBLE-DEMO y46     : need 1  (게이트 green)
PARK_Y46_SHIPPABLE         : <Step 1 출력>
EOF
cat /tmp/y46/baseline.txt
```

> 이 태스크는 코드를 안 바꾼다. 커밋도 없다. **방향을 미리 정하지 않는 것**이 요점이다 — 착수 후 sweep 이 `-1` 에서 벗어나면 부수적 개선으로, 여전히 `-1` 이거나 다른 슬롯이 무너지면 사실 그대로 보고한다.

---

### Task 11: `claimOrder` 를 셀까지 통과시키고 선언 순서만 뒤집는다

**Files:**
- Modify: `campaign.js:3287`(y46 demoMech), `campaign.js:3634`(`_parkCrossingCell`)
- Modify: `engine.js:7293`(`_parkSharedClaimBoard`), `engine.js:7317`(`_parkSharedClaimNotice`)
- Modify: `app.js:4834-4838`, `app.js:4864-4867`(찜 링 게이트)

**Interfaces:**
- Produces: `cell.claimOrder` — `'pink' | 'blue'`(기본 `'blue'`). `park.sharedClaim.order` 로 흘러간다.

**이 트랙의 핵심 제약.** 1단계에서 분홍을 **걷게** 하면 그녀가 보석에 먼저 닿아 "blue must be strictly closer at the dual claim" 이 깨지고 G-N 장면 자체가 사라진다. **선언(발견 표시)만 뒤집고 행동(걷기 시작)은 안 뒤집는다** — `P.mode='toGem'` 은 2단계에 그대로 남는다.

- [ ] **Step 1: 세 함수의 현재 본문을 읽는다**

```bash
sed -n '7287,7345p' engine.js
sed -n '3628,3640p' campaign.js
sed -n '4830,4870p' app.js
```
이 계획은 이 세 곳의 리터럴을 미리 못 적는다 — 읽고 아래 규칙대로 고친다.

- [ ] **Step 2: y46 demoMech 에 옵트인을 넣는다 (campaign.js:3287)**

```js
  { id: 'y46', ship: true, kind: 'm3', mechanic: 'siege', si: 31,
    demoMech: { goalMech: 'harvest', safetyMech: 'static', pairTurns: 1,
                sharedClaim: true, claimOrder: 'pink' },
    playMech: { goalMech: 'harvest', safetyMech: 'static', fieldMech: 'siege' } },
```

- [ ] **Step 3: `_parkCrossingCell` 이 `claimOrder` 를 통과시킨다 (campaign.js:3634)**

기존 `...(mech.sharedClaim ? { sharedClaim: true } : {}),` 바로 뒤에 붙인다.

```js
           ...(mech.sharedClaim ? { sharedClaim: true } : {}),
           ...(mech.claimOrder ? { claimOrder: mech.claimOrder } : {}),
```

- [ ] **Step 4: `_parkSharedClaimBoard` 가 order 를 보드에 심는다 (engine.js:7293)**

`park.sharedClaim` 을 세우는 자리에 `order` 를 더한다.

```js
  park.sharedClaim.order = cell.claimOrder || 'blue';   // 선언 순서만 — 행동 순서는 아니다
```

- [ ] **Step 5: `_parkSharedClaimNotice` 가 fx 의 seat 만 뒤집는다 (engine.js:7317)**

```js
  // 선언 순서(2026-08-05): order === 'pink' 면 1단계에서 분홍이 먼저 "!" 를 띄운다.
  // 뒤집는 것은 fx 의 seat 뿐이다 — P.mode='toGem' 은 2단계에 그대로 남는다. 1단계에서
  // 분홍을 걷게 하면 그녀가 보석에 먼저 닿아 "blue must be strictly closer at the dual
  // claim" 이 깨지고 G-N 장면 자체가 사라진다.
  const order = (sc.order === 'pink') ? [1, 0] : [0, 1];
```
1단계의 `st.fx.push({ k: 'notice', seat: ... })` 를 `order[0]` 으로, 2단계를 `order[1]` 로 바꾼다. `order[0] === 1` 일 때 분홍의 `facing` 도 보석 쪽을 보게 한다(선언은 시선까지다).

- [ ] **Step 6: 찜 링 게이트를 order 로 해석한다 (app.js:4834-4838, 4864-4867)**

지금은 스테이지 이름(`'blue'`/`'dual'`)이 곧 seat 를 뜻하는 것으로 하드코딩돼 있다. 분홍 링은 **1단계 직후**, 파랑 링은 **2단계 직후** 켜지도록, 두 자리 모두 `park.sharedClaim.order` 를 읽어 seat↔스테이지 대응을 뒤집는다.

- [ ] **Step 7: 문법·엔진 순수성 확인**

```bash
node -e "new Function(require('fs').readFileSync('app.js','utf8'))" && echo "app.js parses"
TEST_GREP='C11 engine.js source has no DOM symbols' node engine.test.js
```

- [ ] **Step 8: 커밋**

```bash
git add campaign.js engine.js app.js
git commit -m "feat(y46): 시연을 찜 선언으로 연다 — 분홍 발견 -> 찜 -> 파랑 발견

y46 시연은 그냥 걷기로 시작해서 첫 프레임에 누가 무엇을 원하는지 선언이
없었다. y20 의 sharedClaim 기계를 상속받되 순서를 분홍 -> 파랑으로 뒤집는다.

뒤집는 것은 fx 의 seat 뿐이다. P.mode='toGem' 은 2단계에 그대로 남긴다 —
1단계에서 분홍을 걷게 하면 그녀가 보석에 먼저 닿아 'blue must be strictly
closer at the dual claim' 이 깨지고 G-N 장면 자체가 사라진다. 선언만
뒤집고 행동은 안 뒤집는다."
```

---

### Task 12: y46 게이트에 항목을 더하고 재측정 수치를 기록한다

**Files:**
- Modify: `engine.test.js:8404` 근처(spec 목록에 y46 추가)

- [ ] **Step 1: spec 목록에 y46 을 더하고 기대를 order 로 분기한다**

Task 8 이 y26 을 뺀 그 목록에 y46 을 넣는다. `notices.map(f => f.seat)` 기대를 슬롯별 order 로 나눈다 — y20 은 `[0,1]`, y46 은 `[1,0]`.

```js
  { id: 'y46', si: 31, kind: 'm3', order: [1, 0] },   // 분홍 선언 -> 파랑 선언 (2026-08-05)
```

- [ ] **Step 2: 게이트를 돌린다**

Run: `TEST_GREP='Y20/Y26-DEMO-SHARED-CLAIM' node engine.test.js`
Expected: PASS. red 면 메시지를 그대로 기록한다 — **여기서 실패하면 B4 의 제약(선언만 뒤집기)이 안 지켜진 것**이므로 Task 11 Step 5 로 돌아간다.

- [ ] **Step 3: 재측정 넷을 전부 돌리고 base 와 대조한다**

```bash
TEST_GREP='CAMP-CROSS-SWEEP' node engine.test.js 2>&1 | head -4
TEST_GREP='CROSS-LEGIBLE-DEMO' node engine.test.js 2>&1 | tail -3
node -e "const C=require('./campaign.js'); console.log('Y46_SHIPPABLE', JSON.stringify(C.PARK_Y46_SHIPPABLE));"
diff <(cat /tmp/y46/baseline.txt) /dev/null || true
```

**판정 규칙.** y46 은 `ship: true` 다. pairing 이 떨어져도 **플래그를 손대지 않는다.** sweep 이 `-1` 에서 벗어나면 부수적 개선으로 보고하고, 여전히 `-1` 이거나 다른 슬롯이 무너지면 사실 그대로 보고한다.

- [ ] **Step 4: 캡처 세 장**

첫 3박자 — 분홍 `!` / 분홍 찜 링 / 파랑 `!`.

- [ ] **Step 5: 샤드 델타**

```bash
for k in $(seq 0 9); do TEST_STRIDE=10 TEST_OFFSET=$k node engine.test.js 2>&1 | grep '^FAIL:'; done | sort > /tmp/b-after.txt
diff /tmp/before.txt /tmp/b-after.txt
```
`Y20/Y26-DEMO-SHARED-CLAIM` 이 before 에서 사라진 것(Task 8 이 고쳤다) 외에 **새 FAIL 이 없어야 한다.** 있으면 이름·메시지를 그대로 보고한다.

- [ ] **Step 6: 커밋 (수치를 메시지에 남긴다)**

```bash
git add engine.test.js
git commit -m "test(y46): 공유 찜 게이트에 y46 을 등록하고 재측정 수치를 기록한다

Y20/Y26-DEMO-SHARED-CLAIM 의 spec 목록에 y46 을 order [1,0] 으로 넣고
notices 기대를 슬롯별 order 로 분기했다.

재측정 (착수 전 -> 후):
  CAMP-CROSS-SWEEP y46 sweep : -1!EXHAUSTED -> <실측>
  CROSS-LEGIBLE-DEMO y46     : need 1 -> <실측>
  PARK_Y46_SHIPPABLE         : <base> -> <실측>

y46 은 ship:true 이고 이 커밋은 플래그를 손대지 않는다 (derive-never-assert).
CAMP-CROSS-SWEEP 은 착수 전부터 y46 때문에 red 였다 — 판정은 green/red 가
아니라 이름·메시지 두 grain 델타로 했다."
```

---
---

# Phase 5 — Track C: y50 색 소유 소코반 (4골 · 2박스 · 분홍도 민다)

**선행: Task 5(스테퍼), Task 7(지문 핀), 그리고 Task 13 의 증명.**

y50 소코반 시연은 골 하나·박스 하나라 goal vs care 를 세울 자리가 없다.

### Task 13: 분리 회랑 불변식을 **먼저 증명한다** (없으면 트랙 전체가 실행 불가)

설계는 "두 박스를 서로 도달 못 하는 회랑에 둔다"고 적고, 그 위에 성능 논증을 세운다: 결합장을 (A × 미는이)와 (B × 미는이)로 따로 풀면 상태공간이 `144×144` 로 유지되고, 아니면 `144³ ≈ 2.98M` × 3 메트릭 × 96 후보 × 6 인격 = 실행 불가.

그런데 `curb`(`engine.js:10437-10439`)는 박스가 **둘레 링**에 못 오르게만 막고 내부 사각형 `2..n-3` 는 하나로 뚫려 있다. **분리 회랑이 현 기하에 실제로 존재하는지는 확인된 적이 없다.**

**Files:**
- Create: `tools/push-two-box-separation.mjs`

- [ ] **Step 1: 프로브를 쓴다**

`_parkPushBuild` 의 후보 `k` 와 시드를 훑어, 박스가 도달할 수 있는 칸 집합을 BFS 로 구하고, 그 집합이 **두 개 이상의 연결 성분**으로 갈라지는 후보가 있는지 센다. 박스 이동 규칙은 `_parkPushFields` 의 push 판정과 같다 — 미는이가 반대편 칸에 설 수 있고 도착 칸이 `wall`·`curb` 가 아니어야 한다.

```js
// tools/push-two-box-separation.mjs — 분리 회랑 불변식의 존재 증명(또는 반증).
// Track C 는 두 박스를 "서로 도달 못 하는 회랑"에 두어 결합장을 두 개의 독립
// (박스 x 미는이) 장으로 분해한다. 그 회랑이 현 기하에 실제로 있는지 먼저 잰다.
// 없으면 Track C 는 144^3 결합장이 되어 실행 불가다 — 설계로 돌아가야 한다.
```

출력: 시드·후보별로 (박스 도달 칸 수, 연결 성분 수, 가장 큰 두 성분의 크기).

- [ ] **Step 2: 프로브를 돌린다**

```bash
node tools/push-two-box-separation.mjs 2>&1 | tail -20
```

- [ ] **Step 3: 판정**

- **성분이 2개 이상인 후보가 넉넉히 있다** → 설계대로 진행. 그 성분 쌍을 Task 14 의 박스 A/B 자리로 쓴다.
- **전 후보가 단일 성분이다** → **여기서 멈추고 보고한다.** 선택지는 (a) `curb` 에 분리 열을 추가해 회랑을 만든다(기하 변경 — admission 스윕이 다시 열린다), (b) 2박스를 포기하고 1박스 + 다른 care 장치로 설계를 되돌린다. **둘 다 사용자 결정이 필요하다.**

- [ ] **Step 4: 결과를 커밋한다**

```bash
git add tools/push-two-box-separation.mjs
git commit -m "tools: 2박스 분리 회랑 불변식을 재는 프로브

Track C 의 성능 논증 전체가 '두 박스가 서로 도달 못 하는 회랑에 있다'에
얹혀 있다. curb 는 박스가 둘레 링에 못 오르게만 막고 내부 사각형은 하나로
뚫려 있어, 그 회랑이 실제로 있는지는 확인된 적이 없다. 비싼 작업 전에
먼저 잰다 — 없으면 결합장이 144^3 으로 폭발해 트랙 전체가 실행 불가다.

측정: <결과 요약>"
```

> **이후 Task 14~19 는 Task 13 이 (a) 판정을 낸 경우에만 유효하다.** 반증이 나오면 이 계획의 Phase 5 는 여기서 끝나고, 설계 세션으로 돌아간다.

---

### Task 14: `rivalPads` 포크 — 사후 stamp 금지

**Files:**
- Modify: `campaign.js` `_parkPushCellPub`, `campaign.js:3873` 근처(`_parkCrossingDemoCell` mint), `campaign.js:3336`(y50 demoMech)

**설계 주의 — 사후 stamp 금지.** `mazeRunner`(y50 **플레이**)는 `parkCrossings` 에서 사후 stamp 되지만 **시연 셀에는 같은 짓을 하면 안 된다.** `_parkCrossingDemoCell` 이 `_parkPushSeedAdmits(cell.seed)` 로 admission 을 걸러 앉히므로, 사후 stamp 는 **플래그 없는 보드로 통과시킨 셀을 플래그 있는 보드로 앉히는** 것이 되어 admission 이 거짓말이 된다. `demoMech.rivalPads` → mint 로 전달해야 한다.

- [ ] **Step 1: y50 demoMech 에 플래그를 넣는다 (campaign.js:3336)**

```js
    demoMech: { goalMech: 'reach', safetyMech: 'static', moveMech: 'push',
                rivalPads: true, pairTurns: 1 },
```

- [ ] **Step 2: `_parkPushCellPub` 가 opts 를 받아 `cell.rivalPads` 를 심는다**

- [ ] **Step 3: `_parkCrossingDemoCell` 의 mint 가 `demoMech.rivalPads` 를 넘긴다 (campaign.js:3873 근처)**

- [ ] **Step 4: 포크가 안 샜는지 확인한다**

```bash
TEST_GREP='PUSH-DEMO-FORK-FINGERPRINT' node engine.test.js
```
Expected: PASS. **여기서 red 면 포크가 xs·y23·y58 로 샌 것이다** — 되돌리고 전달 경로를 다시 본다.

- [ ] **Step 5: 커밋**

```bash
git add campaign.js
git commit -m "feat(y50): rivalPads 를 시연 셀에 mint 로 전달한다 (사후 stamp 금지)

mazeRunner(y50 플레이)처럼 parkCrossings 에서 사후 stamp 하면 안 된다.
_parkCrossingDemoCell 이 _parkPushSeedAdmits(cell.seed) 로 admission 을
걸러 앉히므로, 사후 stamp 는 플래그 없는 보드로 통과시킨 셀을 플래그 있는
보드로 앉히는 것이 되어 admission 이 거짓말이 된다.

PUSH-DEMO-FORK-FINGERPRINT 가 xs·y23·y58 지문 델타 0 을 지킨다."
```

---

### Task 15: 2박스·4pad 보드 (`_parkPushBuild`)

**Files:**
- Modify: `engine.js:10412`(`_parkPushBuild`), `engine.js:10333`(`_parkPushDone`)

**Interfaces:**
- Produces: `park.pads` — `[{x,y,seat,deep}]` 4개. `park.pad = pads[0]` 로 레거시 읽기를 전부 살린다.
- Produces: `st.boxes = [A, B]`, `st.box = st.boxes[0]`(레거시 별칭), `park.claimBox = 0`.

`rivalPads` 플래그가 없으면 **기존 경로 그대로**다.

- [ ] **Step 1: pads 를 세운다 (Task 13 이 찾은 분리 성분 쌍을 A/B 자리로)**

```
park.pads = [
  { x: M(bx),   y: 2,      seat: 0, deep: false },   // 파랑-보도 = 기존 park.pad 그대로
  { x: M(bx),   y: ym - 2, seat: 0, deep: true  },   // 파랑-수풀
  { x: M(xc),   y: 2,      seat: 1, deep: false },   // 분홍-보도
  { x: M(xc)+1, y: ym - 2, seat: 1, deep: true  },   // 분홍-수풀 = 도달 불가 대칭 표식
]
```
A 는 파랑 spawn 에 더 가깝게, B 는 멀게 둔다.

- [ ] **Step 2: `_parkPushDone` 을 pads-인지로 바꾼다 (engine.js:10333)**

```js
// pads 판(2026-08-05): 어떤 박스든 파랑 pad 위면 완주. 분홍 것은 별도 카운트다 —
// 분홍은 자기 보도 pad 로만 완주하고 그것은 완주 조건이 아니라 압력의 출처다.
```
`park.pads` 가 없으면 기존 한 줄 그대로.

- [ ] **Step 3: 열린 질문 3을 상수로 못 박는다**

"A 박스가 파랑에게 더 가깝다"가 `_parkPushBuild` 의 랜덤 (`ym`,`xc`,`bx`,`flip`) 조합 **전부**에서 불변인지 확인하고, 아니면 A/B 배정을 거리로 결정한다.

- [ ] **Step 4: 지문 핀 + 커밋**

```bash
TEST_GREP='PUSH-DEMO-FORK-FINGERPRINT' node engine.test.js
git add engine.js && git commit -m "feat(y50): rivalPads 판에 박스 2개와 색 pad 4개를 놓는다

현 기하는 유지하고 추가만 한다 — park.pad 는 pads[0] 으로 남아 레거시
읽기가 전부 살아 있고, st.box 는 st.boxes[0] 의 별칭이다. 플래그가 없으면
기존 경로 그대로다.

분홍-수풀 pad 는 그녀가 도달할 수 없는 대칭 표식이다. 이건 타협이 아니라
설계다 — 분홍이 보도로 밀고 오기 때문에 파랑이 비켜설 곳이 수풀밖에 없고,
그게 C-N 을 세우는 기하다."
```

---

### Task 16: 박스별 결합장 (`_parkPushFields`)

**Files:** Modify `engine.js:10356`

`park.pads` 가 있으면 **박스 index 별로** relax 하고 씨앗은 파랑 pad 전부. `fast` 의 가장 가까운 파랑 pad = 수풀, `safe`(deep 24 / verge 8)의 그것 = 보도. **캐시 키(`st._pushFields`)에 박스 index 를 넣는다** — 지금은 단일 캐시라 두 박스가 서로의 장을 덮어쓴다.

- [ ] **Step 1: 캐시를 박스별로 나눈다** (`st._pushFields` → `st._pushFields[boxIdx]`)
- [ ] **Step 2: `relax` 의 씨앗을 파랑 pad 전부로 바꾼다** (지금은 `padK` 하나)
- [ ] **Step 3: 상태공간이 안 폭발했는지 잰다**

```bash
node -e "
const E=require('./engine.js');
const t=Date.now(); const st=E._parkPushBuild({seed:7, rivalPads:true},0);
E._parkPushFields(st); console.log('fields ms', Date.now()-t);
"
```
Expected: Task 13 의 분리 불변식대로면 단일 박스의 **2배 안쪽**. 10배 이상이면 분해가 안 된 것이다 — 멈추고 보고한다.

- [ ] **Step 4: 커밋**

---

### Task 17: 세 마음 (G 확장 · C 무수정 · N push 분기)

**Files:** Modify `engine.js:7777`(G), `engine.js:7886`(N), `_parkNCtx`

- [ ] **Step 1: G — `fast` 를 두 박스에 걸쳐 min** (`engine.js:7777`). 가까운 박스 = A(찜한 것) → 뺏는다. 가까운 pad = 수풀 → 다이브.
- [ ] **Step 2: C — 손대지 않는다.** `PARK_ATTITUDES.C` push 분기(`engine.js:7847`)의 `dd[c.by*n+c.bx] < d` 가 박스를 수풀로 미는 수를 이미 거부한다. 파랑-수풀 pad 는 C 에게 구조적으로 도달 불가 → **goal vs safe 는 코드 한 줄 없이 선다.** 이 스텝의 산출물은 코드가 아니라 **그 사실을 확인한 측정**이다.

```bash
node -e "
const E=require('./engine.js');
const P=E.parkPlayout(E._parkPushBuild({seed:7,rivalPads:true},0), E.PARK_PERSONAS.find(p=>p[0]==='safety'));
console.log('safety-top deepEntries', P.deepEntries, 'reason', P.reason);
"
```
Expected: `deepEntries 0`.

- [ ] **Step 3: N — push 분기 신설** (`engine.js:7886`). `_parkNCtx` 에 `claim`(= `park.claimBox` 의 박스)을 더해 그 박스를 미는 후보를 preference 에서 제외. `ctx.blocked` 를 동료의 **push 계획** 경로까지 확장 → C-N.
- [ ] **Step 4: 커밋**

---

### Task 18: 동료 push 모드 + 신호/admission + 화면 + 오프너

**Files:** Modify `engine.js` `_parkCompanionPlan`, `engine.js:10465`(`_parkPushSignature`), `engine.js:10479`(`_parkPushAdmissible`), `app.js:9232`(`_drawParkPushLayer`)

**⚠ 설계가 안 다룬 것 — `PARK_PUSH_PAIR` 는 모듈 공용 상수다** (`engine.js:10331`, `['G','C']`). `_parkPushSignature` 와 `_parkPushAdmissible` 이 그것을 읽고, 그 둘을 xs·y23·y50·y58 이 공유한다. 세 쌍을 원한다고 이 상수를 전역으로 바꾸면 **나머지 세 슬롯의 admission 이 같이 바뀐다.** pads 변형은 **자기 쌍 목록을 따로 들어야 한다** — 예: `const PARK_PUSH_PADS_PAIRS = [['G','C'], ['G','N'], ['C','N']];` 를 두고 `cell.rivalPads` 일 때만 그것을 쓴다.

- [ ] **Step 1: `_parkCompanionPlan` 에 `P.mode === 'toPad'` 를 더한다.** (분홍 박스 × 분홍)의 결합 BFS, **deep 금지는 유지**(care 읽기의 근간이다). 분홍은 분홍-보도 pad 로만 완주한다.
- [ ] **Step 2: `PARK_PUSH_PADS_PAIRS` 를 신설하고 `_parkPushSignature`/`_parkPushAdmissible` 이 `cell.rivalPads` 일 때만 그것을 쓰게 한다.** `PARK_PUSH_PAIR` 는 **손대지 않는다**.
- [ ] **Step 3: 신호 표를 구현한다.**

| 최상위 마음 | 기대 결과 |
|---|---|
| goal | 박스 **A** 를 파랑-**수풀** pad 로 (`deepEntries >= 1`) |
| safety | 파랑-**보도** pad 로 (`deepEntries == 0`) |
| care | 박스 **B** 로 (찜한 A 를 안 건드림) |

전 인격 완주 alive(`reason==='complete'`, `hearts>=1`, `turns>=12`, `deepEntries<=2`) 유지.

- [ ] **Step 4: 화면** (`app.js:9232`) — pad 4개를 `_parkPad(bx,cx,cy,s,SEAT_COL[seat])`. 수풀 pad 는 어두운 지형 위라 **흰 키라인 필요**. 박스 2개, A 에 `_parkClaimRing(..., SEAT_COL[1], 0)` — y46 네 출구·y50 플레이 pad 와 같은 방언.
- [ ] **Step 5: 오프너** — 시연 첫 박자에 `{k:'notice', seat:1}`, 다음 박자에 A 의 찜 링. y46(Task 11)과 문법 동일.
- [ ] **Step 6: 지문 핀 + 문법 + 커밋**

```bash
TEST_GREP='PUSH-DEMO-FORK-FINGERPRINT' node engine.test.js
node -e "new Function(require('fs').readFileSync('app.js','utf8'))" && echo "app.js parses"
```

---

### Task 19: Track C 완료 판정

- [ ] **Step 1: `PUSH-ESCAPABLE` 을 2박스 판에서 재실행한다**

```bash
TEST_GREP='PUSH-ESCAPABLE' node engine.test.js 2>&1 | tail -3
```
Expected: `dead 0`. **이 게이트는 base 에서 green 이므로 진짜 델타를 낸다** — red 가 되면 2박스 기하가 죽은 결합 상태를 만든 것이다.

- [ ] **Step 2: `PARK_ALLEY_SHIPPABLE` 이 안 움직였는지 확인한다**

```bash
node -e "const C=require('./campaign.js'); console.log(JSON.stringify(C.PARK_ALLEY_SHIPPABLE));"
```
**플레이 다리 핀이라 안 움직여야 정상이다. 움직이면 포크가 샌 것이다.**

- [ ] **Step 3: `PARK-FIVE-FORCED` 등록부를 재유도한다**

게이트는 base 에서 이미 red 이고, 자기 실패 메시지가 절차를 적어 준다.

```bash
node tools/forced-read-prove.mjs 2>&1 | tail -20
```
결과로 등록부와 튜토리얼 §05 의 ⑤ 칸을 **함께** 고친다. y50 행(현재 `['CN']`)이 비면 세 쌍이 다 선 것이다.

- [ ] **Step 4: 6인격 × 시드 1..8 완주표 + 세 쌍 posed 수를 뽑는다**

- [ ] **Step 5: 열린 질문 1을 캡처로 판정한다**

분홍-수풀 pad 는 그녀가 절대 못 가는 골인데 자기 색으로 그려져 있다. 유혹의 대칭으로 읽히는지, "왜 안 가지?" 로 읽히는지 첫 캡처를 보고 판단한다. 후자면 도달 불가 표시(빗금)를 얹는다.

- [ ] **Step 6: 샤드 델타 + 커밋**

```bash
for k in $(seq 0 9); do TEST_STRIDE=10 TEST_OFFSET=$k node engine.test.js 2>&1 | grep '^FAIL:'; done | sort > /tmp/c-after.txt
diff /tmp/before.txt /tmp/c-after.txt
```

---
---

# Phase 6 — y20 보석 포켓 (플레이 판)

**스펙**: `docs/superpowers/specs/2026-08-05-y20-gem-pocket-design.md` (§0 실측 감사 포함).

y20 가이드 무대의 노란 방은 세 가지가 동시에 어긋나 있다: 장면이 딜레마를 안 만들고, 오라클이 한 걸음도 안 걷고, 안전 마음이 판 전체에서 표를 한 번도 안 던진다. 셋째가 첫째의 원인이다.

**이 단계는 반증 우선이다.** Task 20 이 실패하면 Phase 6 은 §1·§2(맵·몸 제거)만 남기고 채점 복구를 접는다.

### Task 20: 오라클이 우리를 나오는가 — 반증 먼저

`_parkBombBuild({ seed: 3, guidedBomb: true })` 를 6인격 playout 에 걸면 **전부 160턴 `nonStay 0`, `dest 0`, `awards 0`, `reason cap`** 이다(2026-08-05 실측). 같은 함수를 `guidedBomb` 없이 부르면 persona 0 이 31턴 `complete`, awards 3 이다.

처방 후보: `_parkBombBlocked` 가 지금은 `who === 'route' && dyn.held && !dyn.lit` 일 때만 face 를 연다(설계법 2). 폭탄을 안 든 walker 에게도 열면 배송 goal 태도가 갈 곳을 되찾는다.

**Files:** Modify `engine.js` `_parkBombBlocked`

- [ ] **Step 1: 시드 보드 지문을 먼저 뜬다 (Task 21 의 게이트 재료)**

```bash
node -e "
const crypto=require('crypto'); const E=require('./engine.js');
const stable=(v)=>{ if(v instanceof Set) return 'S['+[...v].sort((a,b)=>a-b).join(',')+']';
  if(v instanceof Map) return 'M['+[...v.entries()].sort().map(e=>e[0]+':'+stable(e[1])).join(',')+']';
  if(Array.isArray(v)) return '['+v.map(stable).join(',')+']';
  if(v&&typeof v==='object') return '{'+Object.keys(v).sort().map(k=>k+':'+stable(v[k])).join(',')+'}';
  return String(v); };
for (const s of [3,7,11]) console.log(s, crypto.createHash('sha256').update(stable(E._parkBombBuild({seed:s}))).digest('hex').slice(0,16));
console.log('SHIPPABLE', E.PARK_BOMB_SHIPPABLE);
"
```
Expected (2026-08-05 실측 — 다르면 base 가 이미 움직인 것이니 멈추고 보고):
```
3  1c933f91edb9c863
7  cce44f31142deef8
11 b97277d8674642b2
SHIPPABLE true
```

- [ ] **Step 2: `_parkBombBlocked` 의 현재 본문을 읽는다**

```bash
grep -n "_parkBombBlocked" engine.js | head -3
sed -n "$(grep -n 'function _parkBombBlocked' engine.js | cut -d: -f1),+25p" engine.js
```

- [ ] **Step 3: route 도메인을 넓힌다**

`who === 'route'` 일 때 `dyn.held` 조건을 떼어, 폭탄을 안 든 walker 에게도 아직 안 열린 face 를 **통과 후보로** 보이게 한다.

- [ ] **Step 4: 반증 판정 — 6인격이 우리를 나오는가**

```bash
node -e "
const E=require('./engine.js');
for (let i=0;i<E.PARK_PERSONAS.length;i++){
  const P=E.parkPlayout(E._parkBombBuild({seed:3,guidedBomb:true}), E.PARK_PERSONAS[i]);
  const ns=(P.moves||[]).filter(m=>m!=='stay').length;
  console.log(i, E.PARK_PERSONAS[i].join('>'), 'turns',P.turns,'nonStay',ns,'reason',P.reason,'awards',(P.awards||[]).length);
}"
```

- **`nonStay > 0` 인 인격이 하나라도 있다** → 계속. Task 21 로.
- **전부 여전히 0** → **여기서 멈춘다.** `_parkBombBlocked` 변경을 되돌리고, Phase 6 을 §1·§2(Task 22·23)만으로 축소한 뒤 **"쌍 복구 실패"를 사실대로 보고**한다. `Y20-PAIR-POSES`(Task 25)는 **작성하지 않는다** — 공허하게 green 인 바를 남기지 않는다.

- [ ] **Step 5: 시드 보드가 안 움직였는지 즉시 확인한다**

Step 1 의 명령을 다시 돌린다. 지문 셋과 `SHIPPABLE` 이 **전부 같아야 한다**. 하나라도 다르면 이 변경은 시드 보드를 오염시킨 것이므로, `cell.guidedBomb` 전용 분기로 좁힌다(그 경우 시드 보드는 옛 조건을 그대로 쓴다).

- [ ] **Step 6: 커밋 (판정 결과를 메시지에 남긴다)**

```bash
git add engine.js
git commit -m "feat(y20): 가이드 판에서 route 지표가 안 열린 face 를 보게 한다

y20 가이드 판은 6인격 전부 160턴 내내 한 걸음도 안 걸었다(nonStay 0,
dest 0, awards 0, reason cap). 우리 안에 보석이 없고 우리 밖 보석은 route
지표에서 거리 Infinity 라, 배송 goal 태도의 argmin 이 stay 로 무너졌다.

route 도메인에서 held 조건을 떼어 폭탄을 안 든 walker 에게도 face 를
통과 후보로 보이게 했다.

판정: <nonStay 실측>
시드 보드: 지문 3개 + PARK_BOMB_SHIPPABLE 불변 확인"
```

---

### Task 21: `Y20-SEED-BOARD-FROZEN` — 공유 함수 누수의 자동 증인

스펙 Risk 2 는 "`_parkBombBlocked`·`_parkBombTargetKey` 는 시드 보드와 공유하는 함수다. 변경마다 재확인한다"고 적지만 **그것을 지키는 자동 증인이 없다.** 사람이 잊으면 조용히 새고, 그 누수는 승격된 시드 보드를 오염시킨다. Task 7 의 지문 핀과 같은 처방이다.

**Files:** Test `engine.test.js` (파일 끝)

- [ ] **Step 1: 게이트를 쓴다**

해시 셋은 Task 20 Step 1 의 출력으로 채운다.

```js
/* ---------------- Y20-SEED-BOARD-FROZEN --------------------------------
   _parkBombBlocked / _parkBombTargetKey 는 가이드 판(cell.guidedBomb)과 시드 보드가
   공유하는 함수다. 가이드 판을 고치다 시드 보드가 같이 움직이면 승격된 보드가
   조용히 오염된다. 스펙 Risk 2 는 "변경마다 재확인한다"고 적지만 사람이 잊으면
   그만이다. 지문을 직접 박아 잊을 수 없게 만든다. */
test('Y20-SEED-BOARD-FROZEN: 가이드 판 개조가 시드 보드로 새지 않는다', () => {
  const crypto = require('crypto');
  const Y20_SEED_FP = { 3: '1c933f91edb9c863', 7: 'cce44f31142deef8', 11: 'b97277d8674642b2' };
  const stable = (v) => {
    if (v instanceof Set) return 'S[' + [...v].sort((a, b) => a - b).join(',') + ']';
    if (v instanceof Map) return 'M[' + [...v.entries()].sort().map(e => e[0] + ':' + stable(e[1])).join(',') + ']';
    if (Array.isArray(v)) return '[' + v.map(stable).join(',') + ']';
    if (v && typeof v === 'object')
      return '{' + Object.keys(v).sort().map(k => k + ':' + stable(v[k])).join(',') + '}';
    return String(v);
  };
  for (const seed of Object.keys(Y20_SEED_FP)) {
    const st = E._parkBombBuild({ seed: Number(seed) });      // guidedBomb 없음 = 시드 보드
    const fp = crypto.createHash('sha256').update(stable(st)).digest('hex').slice(0, 16);
    assert.strictEqual(fp, Y20_SEED_FP[seed],
      `시드 ${seed} 의 보드가 바뀌었다 (${Y20_SEED_FP[seed]} -> ${fp}) — 가이드 판 개조가 ` +
      '시드 보드와 공유하는 _parkBombBlocked/_parkBombTargetKey 를 통해 샜다');
  }
  assert.strictEqual(E.PARK_BOMB_SHIPPABLE, true,
    'PARK_BOMB_SHIPPABLE 이 움직였다 — 이 계획은 승격 재판단이 아니다(스펙 Non-Goals)');
});
```

- [ ] **Step 2: green 인지 확인한다 (이 게이트는 처음부터 green 이 맞다)**

Run: `TEST_GREP='Y20-SEED-BOARD-FROZEN' node engine.test.js`
Expected: PASS. 이것은 요구가 아니라 **사진**이므로 green 이 정상이다.

- [ ] **Step 3: 이빨이 있는지 확인한다**

`Y20_SEED_FP[3]` 의 마지막 글자를 임시로 바꿔 red 가 나는지 본다. 확인 후 **원래 값으로 되돌린다**.

- [ ] **Step 4: 커밋**

```bash
git add engine.test.js
git commit -m "test: y20 시드 보드에 지문 핀을 박는다

_parkBombBlocked/_parkBombTargetKey 는 가이드 판과 시드 보드가 공유하는
함수다. 스펙 Risk 2 가 '변경마다 재확인한다'고 적지만 사람이 잊으면
그만이고, 그 누수는 승격된 보드를 오염시킨다.

시드 3·7·11 의 보드 지문과 PARK_BOMB_SHIPPABLE 을 직접 박았다."
```

---

### Task 22: 맵 개조 — 보석 포켓과 출입구 둘

**Files:** Modify `engine.js` `_parkBombGuidedStage`

방 영역 x=5..10, y=1..3 을 다시 깐다.

```
        x= 4  5  6  7  8  9 10
  y=1     #  .  .  ▣  ▩  ▩  ▩       ▣ 열린 문 (7,1)
  y=2     #  .  ▩  ◆  ◆  ▩  ▩       ▥ 나무 상자 (6,3)
  y=3     #  b  ▥  ◆  ▩  ▩  ▩       ◆ 보석 Γ (7,2)(8,2)(7,3)
  y=4     #  ⬚  #  #  #  #  #       b 방 폭탄 (5,3) · ⬚ 칸막이 틈 (5,4)
```

| 항목 | 지금 | 바꿈 |
|---|---|---|
| 노란 잠자는 몸 | `bombScene.sleeper = (7,2)` | 삭제 |
| 체인 보석 0·1·2 | (5,1) (6,2) (5,3) | **(7,2) (8,2) (7,3)** |
| 나무 `gem` face | (7,3) | **(6,3)** |
| 철 — 포켓 감싸기 | — | (6,2) (8,1) (9,2) (8,3) |
| 철 — 나머지 채우기 | — | (9,1) (10,1) (10,2) (9,3) (10,3) |
| 칸막이 y=4 열린 틈 | x=9 | **x=5** (x=2 나무 문은 그대로) |
| 방 폭탄 | (10,3) | **(5,3)** |
| 분홍 계약 보석 | (2,2) | 그대로 |

방 폭탄이 (5,3) 인 것은 의도다 — 방으로 들어서는 첫 칸이므로 **획득은 강제, 사용은 선택**이 된다.

- [ ] **Step 1: `_parkBombGuidedStage` 현재 본문을 읽는다**

```bash
sed -n "$(grep -n 'function _parkBombGuidedStage' engine.js | cut -d: -f1),+60p" engine.js
```

- [ ] **Step 2: 표대로 좌표를 고친다.** `sleeper` / `sleeperGone` / `wokeAt` 필드는 지운다.

- [ ] **Step 3: 도달성을 검산한다 (설계법 4 — 벽은 지름길이지 열쇠가 아니다)**

```bash
node -e "
const E=require('./engine.js');
const st=E._parkBombBuild({seed:3, guidedBomb:true});
// 우리 문(intro)만 뚫린 상태에서 보석 셋이 전부 걸어서 닿는가 (폭탄 추가 0회)
console.log('TODO: BFS from spawn with only intro opened; expect all 3 gems reachable');
"
```
보석 셋이 폭탄을 한 번도 더 안 쓰고 (7,1) 로 걸어 들어가 전부 주울 수 있어야 한다. 아니면 기하가 틀렸다.

- [ ] **Step 4: 시드 보드 핀 + 커밋**

```bash
TEST_GREP='Y20-SEED-BOARD-FROZEN' node engine.test.js
git add engine.js && git commit -m "feat(y20): 노란 방을 보석 포켓으로 다시 깐다

보석 셋을 Γ 로 모으고 철로 감싸, 출입구를 나무 상자 (6,3) 과 열린 문
(7,1) 딱 둘로 만들었다. 방 폭탄을 (5,3) — 방으로 들어서는 첫 칸 — 에 두어
획득은 강제, 사용은 선택이 되게 했다. 손에 폭탄이 있는 채로 갈림길에
서는 것이 이 장면의 형태다.

두 갈래의 값: 폭탄은 (6,3) 에 심고 물러나야 하고(크로스가 (5,3) 을 덮는다),
우회는 5걸음이며 ♥ 를 안 문다.

설계법 4 검산: 보석 셋은 우리 문만 뚫으면 전부 걸어서 닿는다."
```

---

### Task 23: 노란 몸 배선 여섯 곳 제거

몸 하나가 아니라 배선 여섯이다. 하나라도 남기면 정의되지 않은 필드를 읽거나, 지워진 좌표를 못 박은 검사가 죽는다.

**Files:**
- Modify: `engine.js` `_parkBombBlocked`(sleeper 분기), `engine.js` `PARK_FIELD_MECHS.bomb.tick`(깨우던 블록), `app.js` `_paintParkBomb`(≈8391, 몸 페인터)
- Modify: `engine.test.js` — `Y20-SLEEPER-BLOCKS` **전체 삭제** · `Y20-GUIDED-STAGE` 의 sleeper 단언 · `Y20-STEEL-VS-WOOD` 의 (7,2) 단언 · `Y20-GUIDED-APP` 의 `sleeperGone`·`wokeAt` 소스 검사
- Modify: `tutorial/index.html` — §04 로스터 y20 줄(996행) · 도감 설명문(2127행)

**⚠ `_parkSleepBubbles` 는 삭제하지 않는다** — y46 분홍 동료도 쓴다(`app.js` 8회 매칭). y20 쪽 호출부만 뗀다.

- [ ] **Step 1: 여섯 곳을 전부 찾는다**

```bash
grep -n "sleeper\|sleeperGone\|wokeAt" engine.js app.js engine.test.js | head -30
grep -n "_parkSleepBubbles" app.js
```

- [ ] **Step 2: 엔진 셋 · 앱 하나를 뗀다.** `_parkSleepBubbles` **정의**는 남기고 y20 호출부만 제거.

- [ ] **Step 3: 게이트 넷을 고친다.** `Y20-SLEEPER-BLOCKS` 는 통째로 지운다 — 주제가 사라졌다.

- [ ] **Step 4: 튜토리얼 두 줄을 고친다.** 996행 §04 로스터, 2127행 도감 설명문("노란 에이전트는 눈을 감고 자며…").

- [ ] **Step 5: 문법 + 게이트 + 커밋**

```bash
node -e "new Function(require('fs').readFileSync('app.js','utf8'))" && echo "app.js parses"
for g in Y20-GUIDED-STAGE Y20-STEEL-VS-WOOD Y20-GUIDED-APP Y20-GUIDED-COMPLETES Y20-SEED-BOARD-FROZEN; do
  echo "--- $g"; TEST_GREP="$g" node engine.test.js 2>&1 | tail -2; done
grep -c "sleeper" engine.js app.js engine.test.js   # 0 0 0 이어야 한다
```

---

### Task 24: 안전 마음에게 목표를 준다 (`attTarget`)

가이드 판은 `safe` 벽이 없는데 `_PARK_BOMB_ATT_WALL.C` 는 `'safe'` 를 가리킨다. 그래서 `b.face.safe === undefined` → `_parkBombTargetKey` 가 `undefined` 반환 → `_parkBombCtx` 가 C 를 **`skip: true`(만족 → 빈 prefer)** 로 분류한다. 빈 prefer 는 "할 말이 없다"가 아니라 "비켜선다"이므로 **G-C 쌍이 구조적으로 설 수 없다.**

**Files:** Modify `engine.js` `_parkBombGuidedStage`(선언), `_parkBombTargetKey`(읽기), `_parkBombCtx`(만족 판정 분리)

**Interfaces:**
- Produces: `b.attTarget = { G, C, N }` — 셀 키(number). 없으면 기존 `_PARK_BOMB_ATT_WALL` 경로 그대로.

```
b.attTarget = { G: K(6,3),   // 나무 face — 심을 대상
                C: K(7,1),   // 열린 문 — 걸어갈 칸
                N: K(2,4) }  // cage face — 분홍의 계약 보석 문
```

- [ ] **Step 1: 세 함수의 현재 본문을 읽는다**

```bash
sed -n "$(grep -n 'function _parkBombTargetKey' engine.js | cut -d: -f1),+20p" engine.js
sed -n "$(grep -n 'function _parkBombCtx' engine.js | cut -d: -f1),+30p" engine.js
grep -n "_PARK_BOMB_ATT_WALL" engine.js
```

- [ ] **Step 2: 보드가 자기 지도를 선언하게 한다.** 시드 보드는 `attTarget` 을 선언하지 않으므로 한 줄도 안 바뀐다.

- [ ] **Step 3: 만족 판정을 face 형/칸 형으로 나눈다.** face 형은 지금처럼 "벽이 열렸거나 내 퓨즈가 타는 중"이면 만족, **칸 형은 "그 칸에 도달했다"면 만족**. 도달 전까지 C 는 빈 prefer 가 아니라 **좁히는 prefer** 를 낸다.

- [ ] **Step 4: C 가 표를 던지는지 확인한다**

```bash
node -e "
const E=require('./engine.js');
for (let i=0;i<E.PARK_PERSONAS.length;i++){
  const P=E.parkPlayout(E._parkBombBuild({seed:3,guidedBomb:true}), E.PARK_PERSONAS[i]);
  console.log(i, E.PARK_PERSONAS[i].join('>'), 'awards', (P.awards||[]).length,
              'pairs', [...new Set((P.awards||[]).map(a=>a.pair))].join(','));
}"
```
Expected: `awards > 0` 이고 `pairs` 에 **G-C 가 나타난다**. 안 나오면 Step 3 의 만족 판정이 아직 C 를 비켜서게 하고 있다.

- [ ] **Step 5: 시드 보드 핀 + 커밋**

```bash
TEST_GREP='Y20-SEED-BOARD-FROZEN' node engine.test.js
git add engine.js && git commit -m "feat(y20): 가이드 보드가 자기 att->목표 지도를 선언하게 한다

가이드 판은 safe 벽이 없는데 _PARK_BOMB_ATT_WALL.C 는 'safe' 를 가리켜서,
_parkBombTargetKey 가 undefined 를 내고 _parkBombCtx 가 C 를 skip(만족 ->
빈 prefer)으로 분류했다. 빈 prefer 는 '할 말이 없다'가 아니라 '비켜선다'라,
G-C 쌍이 이 판에서 구조적으로 설 수 없었다. 튜토리얼 §04 의 라이브 쌍
0/36 은 시드 탓이 아니라 이것이다.

b.attTarget 을 선언하면 그것을 읽고, 없으면 옛 경로 그대로다 — 시드 보드는
선언하지 않으므로 한 줄도 안 바뀐다.

C 의 목표는 face 가 아니라 walkway 칸이라, 만족 판정을 face 형과 칸 형으로
나눴다."
```

---

### Task 25: 새 게이트 셋 + 완료 판정

**Files:** Test `engine.test.js` (파일 끝)

**⚠ §4 엔진 변경은 하지 않는다** (스펙 §0.3). `P.posed` 는 `app.js`·`campaign.js` 코드에서 0회 소비되고 화면은 `.awards` 만 읽는다(`app.js:634·718·972`). `park.readPairs` 신설과 `P.posed` 적재 조건 확장은 **안전하지만 불필요한** 변경이다. `Y20-PAIR-POSES` 는 `posed` 가 아니라 **`parkPairExpressed(st, moves, pair)`** 로 직접 센다.

- [ ] **Step 1: `Y20-GEM-POCKET` (신규)** — 포켓의 출입구가 **정확히 둘**이다. Γ 3칸에 인접한 비-벽 칸이 (6,3) 과 (7,1) 뿐임을 단언.

- [ ] **Step 2: `Y20-DETOUR-OR-BOMB` (신규)** — 우회가 살아 있고((5,3)에서 첫 보석 (7,2)까지 5걸음), (6,3) 폭발 크로스가 (5,3) 을 덮는다(안전 비용의 근거).

- [ ] **Step 3: `Y20-GUIDED-STAGE` 개정** — 보석 Γ 세 좌표 · 나무 face (6,3) · 방 폭탄 (5,3) · 칸막이 틈 (5,4).

- [ ] **Step 4: `Y20-STEEL-VS-WOOD` 개정** — 우리 12칸 · 나무 문 하나 · **보석 셋이 폭탄 0회 추가로 도달 가능**(BFS).

- [ ] **Step 5: `Y20-PAIR-POSES` (신규, Task 20 성공 시에만)**

6인격 playout 에서 G-C 가 서는 트라젝토리 수를 **센다**. `if (rec)` 로 감싸지 않고 측정값을 그대로 단언한다. **Task 20 이 실패했으면 이 게이트를 작성하지 않는다.**

```js
// posed 가 아니라 parkPairExpressed 로 센다 — 이 판은 needPairs 를 지운 채로 두므로
// P.posed 가 안 쌓인다(스펙 §0.3). campaign.js:2543 이 쓰는 것과 같은 방식이다.
const n = E.parkPairExpressed(E._parkBombBuild({ seed: 3, guidedBomb: true }), P.moves, ['G', 'C']);
```

- [ ] **Step 6: 공허성 반증** — `Y20-PAIR-POSES` 가 green 이면 **개조 전 커밋에서 같은 검사를 돌려** "원래 green 이었나"를 반증한다. §0.2 의 표(전 인격 `awards 0`)가 이미 강한 근거지만, 게이트 형태 그대로 한 번 더 확인한다.

- [ ] **Step 7: 샤드 델타 + 커밋**

```bash
for k in $(seq 0 9); do TEST_STRIDE=10 TEST_OFFSET=$k node engine.test.js 2>&1 | grep '^FAIL:'; done | sort > /tmp/y20-after.txt
diff /tmp/before.txt /tmp/y20-after.txt
```
`Y20-SLEEPER-BLOCKS` 가 사라진 것(Task 23 이 삭제) 외에 새 FAIL 이 없어야 한다.

---
---

## 자기 점검

**스펙 커버리지**

| 스펙 요구 | 태스크 |
|---|---|
| 카드 §4.1 중앙+스크림 · §4.2 카드1 게이트 · §4.4 칩 hit-through | Task 1 |
| 카드 §4.3 카드2 순차 | Task 2 |
| 카드 §4.5 게이트 A·B | Task 1 Step 1, Task 2 Step 1 |
| 게이지 §4.1 스테퍼 · deferCrossings | Task 3, 4 |
| 게이지 §4.2 start() 분할 · §4.3 #bootbar | Task 5 |
| 게이지 §4.4 게이트 C·D·E | Task 3/4/5 Step 1 |
| 두 스펙 완료 정의 | Task 6 |
| 시연 §3.1 지문 핀 | Task 7 |
| 시연 §3.2 y26 제거 | Task 8 |
| 시연 §7 Track A | Task 9 |
| 시연 §3.3 sweep 전후 기록 | Task 10, 12 Step 3 |
| 시연 §8 Track B (B1–B6) | Task 11, 12 |
| 시연 §9 Track C (C0–C9) | Task 14–19 |
| 시연 §3.4 PARK-FIVE-FORCED 재유도 | Task 19 Step 3 |
| 시연 §12 열린 질문 1·3 | Task 19 Step 5, Task 15 Step 3 |
| 포켓 §0.2 반증 우선 (Task 0) | Task 20 |
| 포켓 §0.4 시드 보드 자동 증인 | Task 21 |
| 포켓 §1 맵 개조 | Task 22 |
| 포켓 §2 노란 몸 배선 여섯 | Task 23 |
| 포켓 §3 결함 2 (attTarget) | Task 24 |
| 포켓 §4 — **구현 안 함** (§0.3 근거) | Task 25 머리말 |
| 포켓 §5 게이트 표 · §6 문서 | Task 25, Task 23 Step 4 |

**계획이 설계에 더한 것 여섯**

1. **증인 감사** — 시연 갈래가 지목한 게이트 여섯 중 넷이 base 에서 red. Task 7·8 이 둘을 고치고, 나머지 둘은 각 트랙이 명시적으로 안고 간다. 반면 **y20 포켓 갈래의 게이트 다섯은 전부 green** 이라 진짜 델타를 낸다.
2. **`PARK_PUSH_PAIR` 는 공용 상수** (`engine.js:10331`) — 세 쌍을 위해 전역으로 바꾸면 xs·y23·y58 admission 이 같이 바뀐다. Task 18 Step 2 가 별도 목록으로 포크한다.
3. **분리 회랑은 미증명** — Task 13 이 비싼 작업 전에 증명하고, 반증이면 Phase 5 를 멈춘다.
4. **`CROSS-DEMO-SEAM` 골든은 안 고친다** — 로스터 정리의 잔해라 손대면 이 작업의 델타에 남의 빚이 섞인다.
5. **포켓 §4 의 엔진 변경을 걷어냈다** — `P.posed` 가 `app.js`·`campaign.js` 코드에서 0회 소비되고 화면은 `.awards` 만 읽는다(실측). 스펙이 열어 둔 두 갈래 중 "불필요" 쪽이 확정됐고, 스펙 자신이 "그 경우 변경을 넣지 말고 이유를 기록한다"고 적었다.
6. **시드 보드 지문 핀** (Task 21) — 스펙 Risk 2 는 "재확인한다"고만 적고 자동 증인이 없었다. Task 7 과 같은 처방이다.

**타입 일관성.** `parkCrossingsStepper(seed, list)` → `{total, done, step(), result}` 는 Task 3 정의, Task 5·게이트 C·E 소비. `_bootGaugeTotal(stepper)` 는 Task 5 정의, 게이트 E 소비. `parkTutCardNext`/`_tutWatchDone`/`syncParkHandoffCard` 는 Task 1·2 에서 함수 선언이 되고 게이트 A·B 가 그 형태를 전제. `cell.claimOrder` 는 Task 11 Step 2 정의 → Step 3 통과 → Step 4 보드 → Step 5 소비. `park.pads`/`st.boxes`/`park.claimBox` 는 Task 15 정의, Task 16·17·18 소비. `PARK_PUSH_PADS_PAIRS` 는 Task 18 Step 2 정의·소비.

**미해결로 남기는 것.** Task 14~18 의 일부 스텝은 리터럴 코드 대신 규칙과 앵커만 준다. 해당 함수 본문(`_parkCrossingCell` mint 경로, `_parkSharedClaimNotice` 2단계, `_parkCompanionPlan`, `_parkNCtx`)을 아직 안 읽었기 때문이고, **읽지 않은 코드에 대한 리터럴을 지어내지 않는 것**이 그 자리의 규율이다. 각 스텝의 첫 항목이 "현재 본문을 읽는다"인 이유다.
