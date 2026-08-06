# y20 오프너 — 막힌 찜 연출 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** y20 플레이 초반, 분홍 동료가 자기 보석을 발견해 찜하고, 그 앞을 막은 나무 상자에 세 번 부딪힌 뒤 자기 자리로 돌아오는 표시 전용 연출을 만든다.

**Architecture:** 연출의 두 표시 마크(몸의 밀림, 상자의 흔들림)는 공개 보드 `st.park.bombScene` 위에 얹고, 단계 진행은 app.js의 타이머 체인(`parkBombIntroStep`)이 갖는다. 페인터는 보드만 읽는다는 저장소 규약(C1) 때문이다 — 같은 페인터를 미니 시연 창과 허브 썸네일이 공유하므로, 앱 상태를 읽게 만들면 그 두 표면이 오염된다. 엔진 틱은 한 번도 부르지 않으므로 턴 소모가 없고, 연출이 남기는 최종 상태는 기존 오프너가 남기던 상태와 완전히 같다.

**Tech Stack:** 순수 JavaScript. 빌드 없음. 엔진(`engine.js`)은 노드 CommonJS 모듈, 렌더러(`app.js`)는 브라우저 전용 단일 스크립트, 테스트는 노드 내장 `assert`만 쓰는 `engine.test.js` 한 파일.

## Global Constraints

스펙 `docs/superpowers/specs/2026-08-05-y20-opener-blocked-claim-design.md` 의 제약을 그대로 옮긴다. 모든 태스크에 암묵적으로 적용된다.

- **ZERO-TEXT**: 보드 표면에 글자를 그리지 않는다. `fillText` / `strokeText` 금지. 마크는 전부 도형이다.
- **C1 (페인터 규약)**: 페인터는 공개 보드(`st.park`, `st.park.dyn`)와 토큰/위치만 읽는다. `G.parkAnim` 등 앱 상태를 읽지 않는다.
- **기하 변경 0**: `_parkBombGuidedStage`의 벽·강철·나무·폭탄·보석 좌표를 하나도 바꾸지 않는다.
- **엔진 델타 0**: 연출은 엔진 틱을 부르지 않는다. 턴을 쓰지 않는다. 최종 상태는 pos[1] = (1,5), facing[1] = 북, `pinkClaimed = true`, `pinkNudge = crateHit = null`.
- **기존 게이트 문자열 보존**: `Y20-GUIDED-APP`이 못 박은 `a.cue = { notice: { seat: 1 } }` 과 `scene.pinkClaimed = true` 는 소스에 글자 그대로 남아야 한다.
- **말풍선 글리프는 느낌표**: 기존 공유 `drawParkNoticeMark`를 그대로 쓴다. 물음표 변형을 만들지 않는다.
- **충돌 3회**, 전 구간 입력 잠금(기존 `if (a.bombIntro) return`), 스킵 경로 없음.
- **새 테스트 위치**: `engine.test.js`의 기존 `Y20-GUIDED-APP` 테스트 **바로 뒤**(`Y20-GUIDED-STAGE` 주석 블록 앞)에 넣는다. 파일 끝에 붙이면 앞 샤드가 먼저 죽었을 때 영영 안 돌 수 있다.
- **테스트 실행**: `TEST_GREP='<이름 조각>' node engine.test.js` 로 조준 실행. 전체는 `node engine.test.js`. 샤드 병렬은 `npm run test:fast` 인데 fail-fast라 한 샤드가 죽으면 나머지를 kill하므로, 판정은 반드시 샤드 개별 실행이나 `TEST_GREP` 조준으로 한다.
- **러너는 첫 실패에서 죽는다** (`engine.test.js:41` 의 `process.exit(1)`). 한 실행이 뱉는 `FAIL:` 줄은 최대 한 개다.
- **C11**: `engine.js` 소스 전체에서 `document` / `canvas` / `window` / `setTimeout` 이 부분문자열로 금지된다. **영어 주석에 그 단어를 써도 게이트가 깨진다.** app.js에는 적용되지 않는다.
- **베이스라인**: 저장소에 선재 red 31건이 있다. "전부 green"이 아니라 **델타 0**으로 판정하되, 러너가 첫 실패에서 죽으므로 비교 단위는 "첫 `FAIL:` 줄의 이름·메시지와 그 앞의 PASS 개수"다(Task 5 Step 4).

---

## File Structure

| 파일 | 이 작업에서의 책임 |
|---|---|
| `engine.js` | `_parkBombGuidedStage`의 `park.bombScene` 리터럴에 표시 마크 두 필드(`pinkNudge`, `crateHit`)의 쉬는 값을 선언한다. 이 파일에는 연출 로직이 한 줄도 들어가지 않는다. |
| `app.js` (드라이버 구역, `finishParkTaskDemo` ~ `parkTaskOver`) | 단계기계와 타임라인. 상수 셋, 종료 함수 하나, 확장된 `parkBombIntroStep` 하나. |
| `app.js` (`drawParkCompanion`) | `pinkNudge`를 몸의 픽셀 오프셋으로 옮긴다. |
| `app.js` (`_paintParkBomb`의 크레이트 루프) | `crateHit`을 상자의 translate로 옮긴다. |
| `engine.test.js` (기존 `Y20-GUIDED-APP` 뒤) | 게이트 넷: 확장된 `Y20-GUIDED-APP`, 새 `Y20-OPENER-RETURNS`, `Y20-OPENER-FROZEN`, `Y20-OPENER-BLOCKED`. |

새 파일은 만들지 않는다. 이 저장소는 세 개의 큰 파일로 이루어진 확립된 구조이고, 연출 하나 때문에 그 구조를 바꾸지 않는다.

---

### Task 1: 보드에 표시 마크 두 필드를 선언한다

연출이 쓸 두 필드의 **쉬는 값**을 공개 보드에 못 박는다. 이 태스크만으로 화면은 한 픽셀도 바뀌지 않는다 — 바뀌는 것은 "이 보드에는 그런 필드가 있고, 쉴 때는 null이다"라는 계약이다.

**Files:**
- Modify: `engine.js:17569-17573` (`_parkBombGuidedStage` 안의 `park.bombScene` 리터럴)
- Test: `engine.test.js` (기존 `Y20-GUIDED-APP` 테스트 뒤에 삽입)

**Interfaces:**
- Consumes: 없음 (첫 태스크)
- Produces: `st.park.bombScene.pinkNudge` — `null` 또는 `{ dx: number, dy: number }`, 셀 단위. `st.park.bombScene.crateHit` — `null` 또는 `{ key: number, dx: number }`, `key`는 셀 키(`y * N + x`), `dx`는 셀 단위 흔들림 오프셋.

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`engine.test.js`를 열고 `Y20-GUIDED-APP` 테스트의 닫는 `});` 를 찾는다 (현재 파일에서 `'the blast must be visible: two beats awake, then the cell is his no longer');` 바로 다음 줄). 그 아래, `/* ---- GATE: Y20-GUIDED-STAGE` 주석이 시작되기 전에 다음을 넣는다.

```js
/* ---- GATE: Y20-OPENER-RETURNS — 오프너는 상태를 안 남긴다 (2026-08-05) ----
   분홍의 막힌 찜 연출은 표시 전용이다. 그가 돌아가 앉는 자리가 하나여야 하고
   (pinkWait = cageCell = retire = 계약 station), 연출용 두 필드의 쉬는 값은
   null 이어야 한다. 이 넷이 어긋나면 "자기 자리로 돌아온다"가 여러 자리를 뜻하게
   되고, 연출이 끝난 뒤에도 마크가 화면에 남는다. */
test('Y20-OPENER-RETURNS: 오프너의 자리는 하나이고, 연출 필드의 쉬는 값은 null 이다', () => {
  const st = E._parkBombBuild({ ...E._parkBombCell(3), guidedBomb: true });
  const n = st.N, K = (x, y) => y * n + x, park = st.park, sc = park.bombScene;
  assert.deepStrictEqual(sc.pinkWait, { x: 1, y: 5 });
  assert.strictEqual(park.bomb.cageCell, K(1, 5), 'cageCell 은 그가 앉는 칸이다');
  assert.deepStrictEqual(park.retire, { x: 1, y: 5 }, 'retire 도 같은 칸이다');
  assert.deepStrictEqual(park.contracts[0].station, { x: 1, y: 5 }, '계약 station 도 같은 칸이다');
  assert.strictEqual(sc.pinkNudge, null, '쉬는 값은 null — 연출이 끝나면 여기로 돌아온다');
  assert.strictEqual(sc.crateHit, null, '상자 흔들림도 마찬가지다');
});
```

- [ ] **Step 2: 실패를 확인한다**

Run: `TEST_GREP='Y20-OPENER-RETURNS' node engine.test.js`
Expected: FAIL. 메시지는 `쉬는 값은 null — 연출이 끝나면 여기로 돌아온다` (`undefined !== null`).

- [ ] **Step 3: 최소 구현**

`engine.js:17569` 의 `park.bombScene = {` 블록을 다음으로 바꾼다.

```js
  // THE OPENER'S TWO DISPLAY MARKS (2026-08-05). Both are null at rest and null again the moment
  // the opener ends. They exist so the two painters that have to show the blocked claim can read it
  // off the PUBLIC board instead of off the animation driver — a painter reads the board and never
  // app state (C1), and these same painters are shared by the mini replay panel and the hub
  // thumbnails, so a driver-read here would leak the opener onto surfaces it has no business on.
  //   pinkNudge — how far her body is shoved toward the crate she has just walked into, in cells.
  //   crateHit  — which crate is being struck on THIS frame, and how far the wood rocks. The offset
  //               travels with the mark rather than being derived from the pulse, so a frozen
  //               capture frame and its offset are pinned together (the pulse reads the wall clock).
  park.bombScene = {
    introPath: [{ x: 1, y: 7 }, { x: 1, y: 6 }, { x: 1, y: 5 }],
    pinkWait: { x: 1, y: 5 }, pinkClaimed: false,
    sleeper: { x: 7, y: 2 }, sleeperGone: false, wokeAt: -1,
    pinkNudge: null, crateHit: null,
  };
```

- [ ] **Step 4: 통과를 확인한다**

Run: `TEST_GREP='Y20-OPENER-RETURNS' node engine.test.js`
Expected: PASS

Run: `TEST_GREP='Y20-' node engine.test.js`
Expected: 기존 Y20 게이트 전부 PASS (`Y20-GUIDED-APP`, `Y20-GUIDED-STAGE`, `Y20-SLEEPER-BLOCKS`).

Run: `TEST_GREP='C11' node engine.test.js`
Expected: PASS. `C11 engine.js source has no DOM symbols` 는 engine.js 소스 전체에서 `document` / `canvas` / `window` / `setTimeout` 을 부분문자열로 금지한다 — **영어 주석에 그 단어를 쓰면 게이트가 깨진다**. 위 주석이 "mini replay panel" 이라고 쓴 이유가 그것이다.

- [ ] **Step 5: 커밋**

```bash
git add engine.js engine.test.js
git commit -m "feat(y20): 오프너 표시 마크 두 필드를 보드에 선언한다

pinkNudge 와 crateHit 의 쉬는 값은 null 이다. 페인터가 앱 상태 대신
공개 보드에서 연출을 읽게 하려는 것이고(C1), 같은 페인터를 미니 시연
창과 허브 썸네일이 공유하기 때문이다.

Y20-OPENER-RETURNS 는 그가 돌아가 앉는 자리가 하나임(pinkWait =
cageCell = retire = 계약 station)과 두 필드의 쉬는 값을 함께 못 박는다."
```

---

### Task 2: 오프너를 단계기계로 확장한다

연출의 본체다. 기존 3단계(접근 → 느낌표 → 착석)를 6단계(접근 → 느낌표 → 착석 → 나섬 → 충돌×3 → 복귀 → 종료)로 늘린다. 이 태스크가 끝나면 분홍이 실제로 (2,5)로 나가 상자 앞에서 머물다 돌아온다 — 다만 아직 몸이 밀리거나 상자가 흔들리지는 않는다(Task 4).

**Files:**
- Modify: `app.js:980-1028` (`finishParkTaskDemo` 와 `parkBombIntroStep`)
- Test: `engine.test.js` (기존 `Y20-GUIDED-APP` 테스트 본문 확장)

**Interfaces:**
- Consumes: Task 1의 `scene.pinkNudge` / `scene.crateHit` (둘 다 쓰기), `scene.pinkWait`, `scene.introPath`, `P.st.park.bomb.face.cage` (셀 키).
- Produces:
  - `PARK_BOMB_BUMPS` — `number`, 3.
  - `PARK_BOMB_BUMP_CELL` — `{ x: 2, y: 5 }`.
  - `PARK_BOMB_BUMP_OFF` — `{ dx: 0, dy: -0.35 }`.
  - `PARK_BOMB_ROCK` — `number`, 0.06.
  - `parkBombIntroFinish(P, scene, a)` — `void`. 연출의 최종 상태를 찍고 `a.bombIntro`를 `null`로 만든 뒤 `draw()`한다. Task 3이 캡처 점프에서 이 함수를 다시 부른다.
  - `a.bombIntro`의 모양: `{ index: number, phase: 'approach'|'walk'|'stepOut'|'bump'|'back'|'done', bumps?: number, shoved?: boolean }`.

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`engine.test.js`의 기존 `Y20-GUIDED-APP` 테스트에서 다음 두 줄을

```js
  assert.ok(intro.includes("a.cue = { notice: { seat: 1 } }") && intro.includes('scene.pinkClaimed = true'),
    'pink discovery must reveal her claim and use the shared exclamation bubble');
```

다음으로 바꾼다. (앞뒤의 다른 단언들은 그대로 둔다.)

```js
  assert.ok(intro.includes("a.cue = { notice: { seat: 1 } }") && intro.includes('scene.pinkClaimed = true'),
    'pink discovery must reveal her claim and use the shared exclamation bubble');
  // 2026-08-05 — 오프너가 뒷문장을 갖는다: 찜한 보석 앞의 나무 문으로 나가서, 세 번
  // 부딪히고, 자기 자리로 돌아온다. 단계 이름 셋과 충돌 횟수를 소스로 못 박는다.
  for (const ph of ['stepOut', 'bump', 'back']) {
    assert.ok(intro.includes(`'${ph}'`), `오프너에 ${ph} 단계가 있어야 한다`);
  }
  assert.ok(/PARK_BOMB_BUMPS\s*=\s*3\b/.test(src), '충돌은 세 번이다 — 두 번은 "한 번 튕기고 포기"로 읽힌다');
  assert.ok(intro.includes('scene.pinkNudge = null') && intro.includes('scene.crateHit = null'),
    '연출은 상태를 안 남긴다 — 두 마크를 쉬는 값으로 되돌려야 한다');
```

- [ ] **Step 2: 실패를 확인한다**

Run: `TEST_GREP='Y20-GUIDED-APP' node engine.test.js`
Expected: FAIL, 메시지 `오프너에 stepOut 단계가 있어야 한다`.

- [ ] **Step 3: 최소 구현 — `finishParkTaskDemo` 의 초기화**

`app.js:990-993` 의 다음 블록을

```js
  if (scene) {
    scene.pinkClaimed = false;
    P.st.pos[1] = { ...scene.introPath[0] };
  }
```

다음으로 바꾼다.

```js
  if (scene) {
    scene.pinkClaimed = false;
    scene.pinkNudge = null; scene.crateHit = null;   // 지난 에피소드의 마크가 남아 있지 않게
    P.st.pos[1] = { ...scene.introPath[0] };
  }
```

- [ ] **Step 4: 최소 구현 — 단계기계**

`app.js:997-1028` 의 `function parkBombIntroStep() { ... }` 전체(닫는 `}` 포함)를 다음으로 바꾼다.

```js
// PINK'S BLOCKED CLAIM — the opener, one phase per timer (design 2026-08-05).
// The guided stage exists to teach one sentence: wood does not open without a bomb. Until now the
// board only ever said the first half of it — what she WANTS — and stopped. These phases say the
// rest: she walks to the single door into her own gem's room, hits it three times, and goes back to
// her seat having got nothing. The lesson arrives before the player has spent a turn on it.
// DISPLAY ONLY. Nothing here calls the engine tick, so no turn is billed, and the state this leaves
// behind is the same state the old three-step opener left: (1,5), facing north, claimed.
const PARK_BOMB_BUMPS = 3;                          // 2 reads as "tried once and gave up"; 4+ only costs time
const PARK_BOMB_BUMP_CELL = { x: 2, y: 5 };         // the walkway square she strikes the door from
const PARK_BOMB_BUMP_OFF = { dx: 0, dy: -0.35 };    // how far the strike shoves her, in cells
const PARK_BOMB_ROCK = 0.06;                        // how far the wood rocks, in cells. Small: it HOLDS.
// parkBombIntroFinish(P, scene, a): the opener's end state, in one place. Both the last phase and
// the frozen-capture jump go through here, so the two can never drift into two different endings.
function parkBombIntroFinish(P, scene, a) {
  P.st.pos[1] = { ...scene.pinkWait };
  P.st.facing[1] = { dx: 0, dy: -1 };
  scene.pinkClaimed = true;
  scene.pinkNudge = null; scene.crateHit = null;
  a.cue = null;
  a.bombIntro = null;
  a.ceremony = Date.now();
  draw();
}
function parkBombIntroStep() {
  const run = G.campaign, a = G.parkAnim;
  const t = run && run.park && run.park.task;
  const P = t && t.game && t.game.P;
  const scene = P && P.st.park.bombScene;
  if (!a || a.mode !== 'game' || !a.bombIntro || !scene) return;
  const intro = a.bombIntro;
  const walkTo = (next) => {
    const from = P.st.pos[1];
    P.st.facing[1] = { dx: Math.sign(next.x - from.x), dy: Math.sign(next.y - from.y) };
    P.st.pos[1] = { x: next.x, y: next.y };
  };
  if (intro.phase === 'approach') {          // ① 발견 — 말풍선과 찜 링이 같은 박자에 뜬다
    intro.index = Math.min(1, scene.introPath.length - 1);
    walkTo(scene.introPath[intro.index]);
    scene.pinkClaimed = true;
    intro.phase = 'walk';
    a.cue = { notice: { seat: 1 } };
    draw();
    return after(900, parkBombIntroStep);
  }
  a.cue = null;
  if (intro.phase === 'walk') {              // ② 자기 자리까지 마저 걷는다
    if (intro.index < scene.introPath.length - 1) walkTo(scene.introPath[++intro.index]);
    if (intro.index >= scene.introPath.length - 1) intro.phase = 'stepOut';
    draw();
    return after(360, parkBombIntroStep);
  }
  if (intro.phase === 'stepOut') {           // ③ 상자 앞 칸으로 나선다
    walkTo(PARK_BOMB_BUMP_CELL);
    P.st.facing[1] = { dx: 0, dy: -1 };      // 그리고 문을 마주 본다
    intro.phase = 'bump'; intro.bumps = 0; intro.shoved = false;
    draw();
    return after(360, parkBombIntroStep);
  }
  if (intro.phase === 'bump') {              // ④ 세 번 부딪힌다 — 한 번이 밀림 프레임 + 복귀 프레임
    if (!intro.shoved) {
      scene.pinkNudge = { ...PARK_BOMB_BUMP_OFF };
      // 흔들림 부호를 충돌 번호에서 뽑는다: 벽시계(_pulseGlow)에서 유도하면 같은 연출
      // 프레임이 캡처마다 다른 각도로 찍힌다.
      scene.crateHit = { key: P.st.park.bomb.face.cage,
                         dx: (intro.bumps % 2 ? -PARK_BOMB_ROCK : PARK_BOMB_ROCK) };
      intro.shoved = true;
    } else {
      scene.pinkNudge = null; scene.crateHit = null;
      intro.shoved = false;
      if (++intro.bumps >= PARK_BOMB_BUMPS) intro.phase = 'back';
    }
    draw();
    return after(130, parkBombIntroStep);
  }
  if (intro.phase === 'back') {              // ⑤ 아무것도 못 얻고 자기 자리로 돌아간다
    walkTo(scene.pinkWait);
    intro.phase = 'done';
    draw();
    return after(360, parkBombIntroStep);
  }
  parkBombIntroFinish(P, scene, a);          // ⑥ 끝 — 남기는 상태는 옛 오프너와 같다
}
```

- [ ] **Step 5: 통과를 확인한다**

Run: `TEST_GREP='Y20-' node engine.test.js`
Expected: 전부 PASS.

Run: `node -e "new Function(require('fs').readFileSync('app.js','utf8'))"`
Expected: 출력 없음(문법 오류 없음). app.js는 단일 `<script>`라 문법 오류 하나면 전 상호작용이 죽는다 — 파싱을 반드시 눈으로 확인한다.

- [ ] **Step 6: 커밋**

```bash
git add app.js engine.test.js
git commit -m "feat(y20): 오프너에 뒷문장을 붙인다 — 문으로 나가 세 번 부딪히고 돌아온다

가이드 무대의 교훈은 '나무는 폭탄 없이 안 열린다' 인데, 지금까지 보드는
그가 무엇을 원하는지까지만 말하고 멈췄다. 여섯 단계로 늘려 나머지 절반을
말하게 한다: (2,5)로 나가 (2,4) 나무 문에 세 번 부딪히고 빈손으로 복귀.

표시 전용이다 — 엔진 틱을 안 부르므로 턴을 안 쓰고, 남기는 최종 상태는
옛 3단계 오프너와 같다. 종료 경로를 parkBombIntroFinish 로 뽑아 두 개의
다른 끝이 생길 여지를 없앴다."
```

---

### Task 3: 얼린 시계에서 연출을 건너뛴다

캡처 하네스는 `window.finishParkTaskDemo()` 를 부른 **직후** 새 `G.parkAnim` 에 `_frozen = true` 를 찍고 `ceremony`·`awaitInput` 을 지운다(`tools/cap-aim.mjs:11-12`). 그런데 `bombIntro` 는 안 지우므로, y20에서는 하네스가 `parkGameInput` 을 밀어도 `if (a.bombIntro) return` 에 전부 막힌다. 이미 있던 틈이고, 연출이 1.7초에서 3.2초로 늘면서 두 배가 된다.

`finishParkTaskDemo` 안에서 `_frozen` 을 검사해서는 못 고친다 — 그 시점의 `G.parkAnim` 은 방금 만들어진 객체라 `_frozen` 이 아직 없다. 검사는 **첫 콜백 안**이어야 한다.

**Files:**
- Modify: `app.js` (`parkBombIntroStep` 의 가드 줄 바로 뒤)
- Test: `engine.test.js` (Task 1이 넣은 `Y20-OPENER-RETURNS` 뒤)

**Interfaces:**
- Consumes: Task 2의 `parkBombIntroFinish(P, scene, a)`
- Produces: 없음 (앞으로 아무도 이 분기를 부르지 않는다)

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`engine.test.js`, `Y20-OPENER-RETURNS` 테스트의 닫는 `});` 바로 뒤에 넣는다.

```js
/* ---- GATE: Y20-OPENER-FROZEN — 얼린 시계는 연출을 안 재생한다 (2026-08-05) ----
   캡처 하네스는 finishParkTaskDemo() 직후에 _frozen 을 찍는다. 그러니 검사는
   그 함수가 아니라 첫 콜백 안에 있어야 하고(그 함수 안에서는 항상 false다),
   모든 단계 분기보다 앞이어야 한다. 순서가 뒤집히면 동결 캡처가 연출 중간
   프레임을 찍고, bombIntro 가 안 풀려 parkGameInput 이 통째로 막힌다. */
test('Y20-OPENER-FROZEN: 동결 검사는 가드 뒤·모든 단계 앞에 있다', () => {
  const src = fs.readFileSync(path.join(__dirname, 'app.js'), 'utf8');
  const intro = src.slice(src.indexOf('function parkBombIntroStep'), src.indexOf('const parkTaskOver'));
  const guard = intro.indexOf("!a.bombIntro || !scene");
  const frozen = intro.indexOf('a._frozen');
  const first = intro.indexOf("intro.phase === 'approach'");
  assert.ok(guard >= 0 && first >= 0, '가드 줄과 첫 단계 분기가 있어야 한다');
  assert.ok(frozen > guard, '동결 검사는 기존 가드 뒤에 온다 — 가드가 먼저 걸러야 한다');
  assert.ok(frozen < first, '동결 검사는 어떤 단계보다도 앞에 온다');
  assert.ok(intro.includes('parkBombIntroFinish'),
    '동결이면 최종 상태로 점프해야 한다 — 멈춰 서면 bombIntro 가 입력을 영영 잠근다');
});
```

- [ ] **Step 2: 실패를 확인한다**

Run: `TEST_GREP='Y20-OPENER-FROZEN' node engine.test.js`
Expected: FAIL, 메시지 `동결 검사는 기존 가드 뒤에 온다 — 가드가 먼저 걸러야 한다` (`a._frozen` 이 없어 `frozen`이 -1).

- [ ] **Step 3: 최소 구현**

`app.js` 의 `parkBombIntroStep` 에서 다음 줄

```js
  if (!a || a.mode !== 'game' || !a.bombIntro || !scene) return;
```

바로 아래에 한 줄을 넣는다.

```js
  // CAPTURE (tools/cap-*.mjs): the harness pins _frozen on the anim it gets back from
  // finishParkTaskDemo, so this is the FIRST place the flag can be seen — checking it inside
  // finishParkTaskDemo would always read false. Jump to the end rather than stalling: a stalled
  // bombIntro locks parkGameInput forever, and the harness drives play through exactly that door.
  if (a._frozen) return parkBombIntroFinish(P, scene, a);
```

- [ ] **Step 4: 통과를 확인한다**

Run: `TEST_GREP='Y20-OPENER-FROZEN' node engine.test.js`
Expected: PASS

Run: `TEST_GREP='Y20-' node engine.test.js`
Expected: 전부 PASS.

Run: `node -e "new Function(require('fs').readFileSync('app.js','utf8'))"`
Expected: 출력 없음.

- [ ] **Step 5: 커밋**

```bash
git add app.js engine.test.js
git commit -m "fix(y20): 얼린 시계에선 오프너를 건너뛰고 최종 상태로 점프한다

캡처 하네스는 finishParkTaskDemo() 직후에 _frozen 을 찍지만 bombIntro 는
안 지운다. 그래서 y20 캡처는 지금까지 parkGameInput 이 통째로 막혀 있었고,
타이머 체인은 얼린 시계와 무관하게 실시간으로 돌아 어느 프레임이 찍힐지
비결정적이었다. 연출이 3.2초로 늘면서 그 틈이 두 배가 된다.

검사는 첫 콜백 안이어야 한다 — finishParkTaskDemo 시점의 G.parkAnim 은
방금 만든 객체라 _frozen 이 항상 false다."
```

---

### Task 4: 밀림과 흔들림을 그린다

보드에 얹힌 두 마크를 픽셀로 옮긴다. 이 태스크가 끝나면 연출이 눈에 보인다.

**Files:**
- Modify: `app.js:9700-9702` (`drawParkCompanion` 의 `bob`/`cx`/`cy` 계산)
- Modify: `app.js:8250-8259` (`_paintParkBomb` 의 크레이트 루프)
- Test: `engine.test.js` (Task 3이 넣은 `Y20-OPENER-FROZEN` 뒤)

**Interfaces:**
- Consumes: Task 1의 `st.park.bombScene.pinkNudge` (`{dx, dy}` 셀 단위), `st.park.bombScene.crateHit` (`{key, dx}`)
- Produces: 없음

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`engine.test.js`, `Y20-OPENER-FROZEN` 테스트의 닫는 `});` 바로 뒤에 넣는다.

```js
/* ---- GATE: Y20-OPENER-PAINT — 두 마크는 공개 보드에서 읽는다 (2026-08-05) ----
   C1: 페인터는 보드를 읽고 앱 상태를 안 읽는다. 이 두 페인터는 미니 시연 창과
   허브 썸네일이 함께 쓰므로, G.parkAnim 을 읽게 되는 순간 오프너가 그 표면들로
   샌다. 그리고 보드 표면은 ZERO-TEXT 아래에 있다. */
test('Y20-OPENER-PAINT: 몸의 밀림과 상자의 흔들림은 bombScene 에서 읽고, 글자를 안 그린다', () => {
  const src = fs.readFileSync(path.join(__dirname, 'app.js'), 'utf8');
  const comp = src.slice(src.indexOf('function drawParkCompanion'), src.indexOf('function drawHeartCrack'));
  const paint = src.slice(src.indexOf('function _paintParkBomb'), src.indexOf('PARK_FIELD_RENDER.bomb'));
  assert.ok(comp.includes('pinkNudge'), '동료 페인터가 밀림을 읽어야 한다');
  assert.ok(!comp.includes('G.parkAnim'), 'C1: 동료 페인터는 앱 상태를 안 읽는다');
  assert.ok(!comp.includes('fillText') && !comp.includes('strokeText'),
    'ZERO-TEXT: 동료 페인터는 글자를 안 그린다');
  assert.ok(paint.includes('crateHit'), '상자 페인터가 흔들림을 읽어야 한다');
  assert.ok(!paint.includes('G.parkAnim'), 'C1: 상자 페인터는 앱 상태를 안 읽는다');
  assert.ok(!paint.includes('fillText') && !paint.includes('strokeText'),
    'ZERO-TEXT: 상자 페인터는 글자를 안 그린다');
});
```

- [ ] **Step 2: 실패를 확인한다**

Run: `TEST_GREP='Y20-OPENER-PAINT' node engine.test.js`
Expected: FAIL, 메시지 `동료 페인터가 밀림을 읽어야 한다`.

- [ ] **Step 3: 최소 구현 — 몸의 밀림**

`app.js:9701-9702` 의 두 줄

```js
  const bob = (P.wait > 0 && !asleep) ? -CELL * 0.09 * (0.5 + 0.5 * _pulseGlow()) : 0;
  const cx = (p.x + 0.5) * CELL, cy = (p.y + 0.5) * CELL + bob;
```

를 다음으로 바꾼다.

```js
  const bob = (P.wait > 0 && !asleep) ? -CELL * 0.09 * (0.5 + 0.5 * _pulseGlow()) : 0;
  // THE OPENER'S SHOVE (design 2026-08-05): while she is walking into the wooden face on y20's
  // guided stage, her body is pushed toward it and springs back. Read off the PUBLIC board (C1).
  // This is deliberately NOT `cue.recoil`: that mark means "stepped back off the brink", it belongs
  // to the blue walker, and it carries a shrink. One vocabulary must not carry two opposite
  // meanings — being pushed INTO something is the opposite of flinching away from it.
  const _sc = st.park.bombScene, nudge = (_sc && _sc.pinkNudge) || null;
  const cx = (p.x + 0.5) * CELL + (nudge ? nudge.dx * CELL : 0);
  const cy = (p.y + 0.5) * CELL + bob + (nudge ? nudge.dy * CELL : 0);
```

- [ ] **Step 4: 최소 구현 — 상자의 흔들림**

`app.js:8250-8259` 의 크레이트 루프

```js
  for (const kk of b.crates) {
    const p = at(kk), w = b.crateWall.get(kk), hue = WALL_HUE[w] || '#a8794a';
    const isFace = kk === b.face[w];
    bx.save();
    _parkWoodBox(bx, p.x, p.y, cell);
    bx.strokeStyle = _alpha(hue, isFace ? 0.7 + 0.25 * g : 0.4);   // the mind-tinted rim (face pulses)
    bx.lineWidth = Math.max(1.2, cell * (isFace ? 0.08 : 0.05));
    bx.lineJoin = 'round';
    bx.strokeRect(p.x + cell * 0.12, p.y + cell * 0.12, cell * 0.76, cell * 0.76);
    bx.restore();
  }
```

를 다음으로 바꾼다.

```js
  for (const kk of b.crates) {
    const p = at(kk), w = b.crateWall.get(kk), hue = WALL_HUE[w] || '#a8794a';
    const isFace = kk === b.face[w];
    // STRUCK (design 2026-08-05): the crate the companion has just walked into rocks and stops.
    // Small on purpose — the wood has to read as HOLDING, not as about to give way. The glyph is
    // untouched; this is a translate around it, and the offset rides on the mark rather than being
    // derived from the pulse, so a frozen capture frame and its angle are pinned together.
    const hit = park.bombScene && park.bombScene.crateHit;
    bx.save();
    bx.translate((hit && hit.key === kk) ? hit.dx * cell : 0, 0);
    _parkWoodBox(bx, p.x, p.y, cell);
    bx.strokeStyle = _alpha(hue, isFace ? 0.7 + 0.25 * g : 0.4);   // the mind-tinted rim (face pulses)
    bx.lineWidth = Math.max(1.2, cell * (isFace ? 0.08 : 0.05));
    bx.lineJoin = 'round';
    bx.strokeRect(p.x + cell * 0.12, p.y + cell * 0.12, cell * 0.76, cell * 0.76);
    bx.restore();
  }
```

- [ ] **Step 5: 통과를 확인한다**

Run: `TEST_GREP='Y20-OPENER-PAINT' node engine.test.js`
Expected: PASS

Run: `TEST_GREP='Y20-' node engine.test.js`
Expected: 전부 PASS.

Run: `node -e "new Function(require('fs').readFileSync('app.js','utf8'))"`
Expected: 출력 없음.

- [ ] **Step 6: 커밋**

```bash
git add app.js engine.test.js
git commit -m "feat(y20): 몸의 밀림과 상자의 흔들림을 그린다

둘 다 park.bombScene 에서 읽는다(C1) — 이 두 페인터는 미니 시연 창과 허브
썸네일이 함께 쓰므로 앱 상태를 읽게 되는 순간 오프너가 그 표면들로 샌다.

밀림에 cue.recoil 을 재사용하지 않았다. 그 마크는 '벼랑에서 물러섰다' 는
뜻이고 파랑 워커의 것이며 축소를 달고 온다. 무언가에 밀려 들어가는 것은
거기서 움츠러드는 것의 반대라, 한 어휘가 두 뜻을 갖게 두지 않는다."
```

---

### Task 5: 못 들어가는 이유를 규칙으로 못 박고, 전체 델타를 잰다

가장 중요한 게이트다. 분홍이 튕기는 것은 애니메이션이지만, **튕기는 이유**가 애니메이션이면 안 된다. 언젠가 보드가 바뀌어 문이 열려도 연출은 계속 부딪히는 시늉을 할 것이기 때문이다. 그리고 이 태스크에서 스위트 전체의 델타를 잰다.

**Files:**
- Test: `engine.test.js` (Task 4가 넣은 `Y20-OPENER-PAINT` 뒤)

**Interfaces:**
- Consumes: `E._parkBombBuild`, `E._parkBombCell`, `E.parkStart`, `E._parkBombBlocked(P, key, who)` — 전부 기존 export.
- Produces: 없음

- [ ] **Step 1: 게이트를 쓴다**

`engine.test.js`, `Y20-OPENER-PAINT` 테스트의 닫는 `});` 바로 뒤에 넣는다.

```js
/* ---- GATE: Y20-OPENER-BLOCKED — 못 들어가는 것은 연출이 아니라 규칙이다 (2026-08-05) ----
   상자 앞에서 튕기는 것은 애니메이션이지만 튕기는 이유는 애니메이션이면 안 된다.
   보드가 바뀌어 문이 열리는 날 연출도 같이 죽어야 하므로, 무대의 네 사실을
   값으로 못 박는다: 옆칸은 통로이고, 문은 나무 상자이며, 폭탄 없는 동료에게
   그 문은 막혀 있고, 그 너머가 그의 계약 보석이다. */
test('Y20-OPENER-BLOCKED: 옆칸은 열려 있고, 문은 나무 상자이며, 그 너머가 그의 보석이다', () => {
  const st = E._parkBombBuild({ ...E._parkBombCell(3), guidedBomb: true });
  const P = E.parkStart(st), n = st.N, K = (x, y) => y * n + x, b = st.park.bomb;
  const stand = K(2, 5), door = K(2, 4);
  assert.ok(!st.wall.has(stand) && !b.crates.has(stand), '상자 앞 칸 (2,5) 는 통로다');
  assert.strictEqual(b.face.cage, door, '문 (2,4) 는 cage 벽의 나무 얼굴이다');
  assert.ok(b.crates.has(door), '그리고 그것은 상자다');
  assert.strictEqual(E._parkBombBlocked(P, door, 'mate'), true,
    '폭탄 없는 동료에게 그 문은 막혀 있다 — 튕김은 규칙의 결과여야 한다');
  const gem = st.tokens[st.park.contracts[0].gem];
  assert.strictEqual(gem.y * n + gem.x, K(2, 2), '문 너머가 그의 계약 보석이다');
});
```

- [ ] **Step 2: 통과를 확인한다**

Run: `TEST_GREP='Y20-OPENER-BLOCKED' node engine.test.js`
Expected: PASS. (구현 코드를 안 건드리는 특성 게이트다 — 이미 참인 사실을 못 박는 것이므로 처음부터 green이면 맞다. RED를 보고 싶으면 `door` 를 `K(2, 6)` 으로 잠깐 바꿔 FAIL 하는지 확인하고 되돌린다.)

- [ ] **Step 3: 게이트가 공허하지 않은지 확인한다**

`engine.js` 의 `b.face` 줄에서 `cage: K(2, 4)` 를 `cage: K(2, 6)` 으로 잠시 바꾼다.

Run: `TEST_GREP='Y20-OPENER-BLOCKED' node engine.test.js`
Expected: FAIL. 게이트가 실제로 무언가를 재고 있음을 확인했으면 **바꾼 줄을 원래대로 되돌린다** (`git checkout engine.js` 는 다른 변경까지 날리므로 손으로 되돌릴 것).

Run: `TEST_GREP='Y20-OPENER-BLOCKED' node engine.test.js`
Expected: PASS

- [ ] **Step 4: 전체 스위트 델타를 잰다**

**먼저 러너의 성질을 알아야 한다.** `engine.test.js` 는 첫 실패에서 `process.exit(1)` 한다(파일 41번째 줄). 그러니 한 번의 실행이 뱉는 `FAIL:` 줄은 **최대 한 개**다. 저장소에 선재 red 31건이 있으므로 전체 실행은 항상 첫 red에서 죽고, "FAIL 집합 비교"는 성립하지 않는다. 판정 단위는 **첫 실패까지의 PASS 접두사**다.

기준선은 커밋 넷(Task 1~4) 이전 상태다. 작업 트리를 흔들지 않도록 별도 worktree에서 뽑는다.

```bash
SP=/private/tmp/claude-501/-Users-bagjuhyeon-Library-Mobile-Documents-com-apple-CloudDocs-Workspace-AgentnessArena/8fafab75-9924-4ce9-aa75-4d981534f9e7/scratchpad
git log --oneline -5                       # Task 1~4 커밋 넷이 맨 위에 있는지 눈으로 확인
git worktree add "$SP/aa-base" HEAD~4
(cd "$SP/aa-base" && node engine.test.js) > "$SP/before.txt" 2>&1; echo "base exit=$?"
node engine.test.js > "$SP/after.txt" 2>&1; echo "head exit=$?"
grep -c '^PASS ' "$SP/before.txt" "$SP/after.txt"
grep -E '^(FAIL:|ALL PASS)' "$SP/before.txt" "$SP/after.txt"
git worktree remove "$SP/aa-base"
```

Expected — 둘 중 하나다.

- **기준선이 green이면** (`ALL PASS <n>`): after도 `ALL PASS` 여야 하고, 총계가 정확히 **+4** (새 게이트 넷 `Y20-OPENER-RETURNS`, `Y20-OPENER-FROZEN`, `Y20-OPENER-PAINT`, `Y20-OPENER-BLOCKED`. `Y20-GUIDED-APP`은 기존 테스트를 확장한 것이라 개수를 안 늘린다).
- **기준선이 red면**: `FAIL:` 줄의 **이름과 메시지가 before/after 동일**해야 하고, 그 앞의 `PASS` 개수도 동일해야 한다. 첫 red가 새 게이트들보다 앞에 있으면 새 게이트는 이 실행에서 아예 안 돈 것이므로, `TEST_GREP='Y20-'` 조준 실행 결과로 대신 확인한다(Task 1~4의 Step에서 이미 통과했어야 한다).

`FAIL:` 줄의 이름이나 그 앞 PASS 개수가 달라졌으면 이번 변경이 무언가를 깼다는 뜻이다. 그 테스트 이름을 `TEST_GREP` 으로 조준해 원인을 본다.

- [ ] **Step 5: 눈으로 확인한다**

브라우저로 `index.html` 을 열고 y20 에피소드를 시연 끝까지 본 뒤, 플레이로 넘어가는 순간부터 약 3.2초를 관찰한다.

확인할 것 다섯:
1. 분홍이 (1,7)에서 (1,6)으로 올라오며 **빨간 느낌표 말풍선**이 뜬다.
2. 같은 박자에 (2,2)의 보석에 **점선 찜 링 + 하트**가 켜진다.
3. 분홍이 (1,5)에 잠깐 섰다가 오른쪽 (2,5)로 나서서 **위를 본다**.
4. 위쪽 나무 상자에 **세 번** 부딪힌다 — 몸이 위로 밀렸다 돌아오고, 상자가 좌우로 조금 흔들린다.
5. 분홍이 (1,5)로 돌아가 위를 보고 서고, **그 다음에야** 방향키가 먹는다.

- [ ] **Step 6: 커밋**

```bash
git add engine.test.js
git commit -m "test(y20): 못 들어가는 이유를 규칙으로 못 박는다

Y20-OPENER-BLOCKED 는 무대의 네 사실을 값으로 고정한다 — 옆칸 (2,5) 는
통로, 문 (2,4) 는 cage 벽의 나무 얼굴, 폭탄 없는 동료에게 그 문은 막혀
있고, 그 너머 (2,2) 가 그의 계약 보석이다.

튕김은 애니메이션이지만 튕기는 이유는 애니메이션이면 안 된다. 보드가
바뀌어 문이 열리는 날 이 게이트가 먼저 죽어서 연출이 거짓말을 시작했다고
알려 줘야 한다."
```

---

## Self-Review

**1. 스펙 커버리지**

| 스펙 절 | 태스크 |
|---|---|
| §2 무대 (새 기하 0) | Task 5 (`Y20-OPENER-BLOCKED`가 네 좌표를 고정), 어느 태스크도 기하를 수정하지 않음 |
| §3 상태 (`pinkNudge`, `crateHit`) | Task 1 |
| §4.1 타임라인 6단계 | Task 2 |
| §4.2 충돌 한 번의 두 프레임 | Task 2 (`intro.shoved` 토글) |
| §4.3 캡처 동결 | Task 3 |
| §5.1 몸의 밀림 | Task 4 |
| §5.2 상자의 흔들림 | Task 4 |
| §6 불변식 | Task 1 (`Y20-OPENER-RETURNS`), Task 5 Step 4 (델타 측정) |
| §7 경계 처리 | Task 2 (가드 줄 유지, `Math.min(1, ...)` 방어 유지) |
| §8.1 `Y20-GUIDED-APP` 확장 | Task 2 |
| §8.2 `Y20-OPENER-RETURNS` | Task 1 |
| §8.3 `Y20-OPENER-BLOCKED` | Task 5 |
| §8.4 `Y20-OPENER-FROZEN` | Task 3 |
| §8.5 ZERO-TEXT | Task 4 (`Y20-OPENER-PAINT`가 두 페인터 모두 스캔) |
| §8.6 수동 확인 | Task 5 Step 4·5 |

빠진 절 없음. 스펙 §8.5가 `drawParkCompanion` 에도 ZERO-TEXT 스캔을 요구했고, 그것은 Task 4의 `Y20-OPENER-PAINT` 게이트 안에 들어갔다.

**2. Placeholder 스캔**

TBD·TODO·"적절히 처리"·코드 없는 코드 단계 없음. 모든 단계가 실제 붙여넣을 수 있는 내용을 담았다.

**3. 타입 일관성**

- `pinkNudge`: Task 1이 `{dx, dy}`로 선언 → Task 2가 `{ ...PARK_BOMB_BUMP_OFF }` = `{dx: 0, dy: -0.35}` 로 씀 → Task 4가 `nudge.dx`·`nudge.dy` 로 읽음. 일치.
- `crateHit`: Task 1이 `{key, dx}`로 선언 → Task 2가 `{key: ..., dx: ±0.06}` 으로 씀 → Task 4가 `hit.key`·`hit.dx` 로 읽음. 일치.
- `parkBombIntroFinish(P, scene, a)`: Task 2가 정의 → Task 3이 같은 인자로 호출. 일치.
- `intro.phase` 값 여섯: Task 2가 만들고 Task 2·3의 게이트가 `'stepOut'`/`'bump'`/`'back'`/`'approach'` 를 문자열로 찾는다. 일치.

## Execution Handoff

계획을 `docs/superpowers/plans/2026-08-05-y20-opener-blocked-claim.md` 에 저장했다.
