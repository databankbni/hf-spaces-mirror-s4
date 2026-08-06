# y50 구조 밀기 · 라이브 승격 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 돌진 차선에 선 분홍 동료를 무료로 밀어내 구하는 행위를 y50에 넣고, 그것이 배려(N)와 안전(C)을 실제로 가르는지 측정해 네 관문(M1~M4)이 서면 라이브로 승격한다.

**Architecture:** 새 파일은 없다. 모든 변경은 `engine.js`의 ALLEY 모듈 블록(21158~21668) 안과 `campaign.js`의 y50 슬롯 한 줄, `engine.test.js`의 y50 블록(12834~)에 들어간다. 밀기는 이미 이 모듈에 있는 세 훅(`legalAdd` 개방 → `onEnter` 결과 → `legalMask` 동결)의 **두 번째 클라이언트**이며, 크레이트가 아니라 몸을 대상으로 한다.

**Tech Stack:** 순수 Node.js(의존성 0). 테스트는 `node engine.test.js`(node:test 아님, 자체 러너). 실행은 워크트리 `~/worktrees/AgentnessArena-y50`, 브랜치 `feat/y50-rescue-shove`(기점 SHA `328217e`).

## Global Constraints

- **derive-never-assert:** `PARK_ALLEY_SHIPPABLE`과 슬롯 `ship`은 측정 함수의 반환값이어야 한다. 손으로 `true`를 쓰지 않는다. 플래그와 측정은 같은 커밋에서 움직인다.
- **RED를 먼저 목격한다:** 모든 게이트/테스트는 실패하는 것을 먼저 본 뒤 통과시킨다.
- **모든 0/N은 보정 skip 0에서 한 번 더 잰다**(`PARK_CAL_TURNS` 경로). 보고에는 두 수치를 함께 쓴다.
- **모든 수치에 단위와 시드 범위를 붙인다**(예: "admission 40/40, seeds 1..40, 6 personas").
- **C11 부분문자열 스캔:** 새 영어 주석에 `documents` · `window` 등 금지 부분문자열을 쓰지 않는다.
- **전체 스위트는 background + 로그 감시**(~32분, 301개). foreground 완주 금지. 청크 실행은 테스트 1..99를 건너뛰므로 최종 확인은 전체로 한다.
- **바를 낮추지 않는다:** 스킵 수정·시드 체리피킹·모방자 절 삭제 금지. 레버 소진 시 INFEASIBLE 보고가 정상 종료.
- **STOP 규약:** 각 레버는 3조합 안에 목표에 도달하지 못하면 측정표를 남기고 다음 레버로.
- 스펙: `docs/superpowers/specs/2026-07-28-y50-rescue-shove-design.md`.

---

## File Structure

| 파일 | 책임 | 이번 변경 |
|---|---|---|
| `engine.js` 21158~21668 (ALLEY 모듈) | y50의 물리·읽기·게이트 전부 | 밀기 헬퍼 1개, dyn 필드 3개, 훅 3곳, ctx/facet 2곳, signature 1곳 |
| `campaign.js` 3310 (y50 슬롯) | 크로싱 층이 이 셀을 어떻게 재는가 | `kind: 'm1'` → `'m3'` |
| `engine.test.js` 12834~ (y50 블록) | 모듈 물리의 핀 | 테스트 2개 추가(배선·도달성) |
| `tools/` (임시 측정 스크립트) | 승격 수치 | 커밋하지 않는 스크래치패드 스크립트로만 |

---

## Task 1: 밀기 헬퍼와 고백 로그

**Files:**
- Modify: `engine.js` — `_parkAlleyPushDest` 바로 아래에 헬퍼 추가(21385 부근), `_parkAlleyBuild`의 dyn 초기화(21357)
- Test: `engine.test.js` — y50 블록 끝(`Y50-ALLEY-PUSH` 테스트 뒤)

**Interfaces:**
- Produces: `_parkAlleyShoveDest(st, fromKey, toKey)` → `number | null` (동료를 밀 수 있으면 착지 키). `dyn.alley.mateStun`(number), `dyn.alley.shoves`(number), `dyn.alley.saves`(number).
- Consumes: 기존 `_parkKey`, `DIRS`, `st.wall`, `dyn.ents[0]`, `dyn.alley.crate`, `dyn.downed`.

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`engine.test.js`의 y50 블록 끝에 추가:

```js
test('Y50-ALLEY-SHOVE-DEST: the rescue shove refuses a wall, the bull, the crate and a fallen man', () => {
  const n = E.PARK_ALLEY_N, K = (x, y) => y * n + x;
  const st = E._parkAlleyBuild(E._parkAlleyCell(5));
  const dyn = st.park.dyn, al = st.park.alley;
  // he stands on the street; the walker is north of him and shoves SOUTH into the alley.
  st.pos[1] = { x: al.cross, y: 6 };
  st.pos[0] = { x: al.cross, y: 5 };
  assert.strictEqual(E._parkAlleyShoveDest(st, K(al.cross, 5), K(al.cross, 6)), K(al.cross, 7),
    'a free cell behind him takes the shove');
  // the same shove aimed at a cell that is not his is not a shove at all
  assert.strictEqual(E._parkAlleyShoveDest(st, K(al.cross, 5), K(al.cross - 1, 5)), null,
    'only the companion can be shoved');
  // a wall behind him refuses (the south wall row, at a column that is not a notch)
  st.pos[1] = { x: 3, y: 7 };
  st.pos[0] = { x: 3, y: 6 };
  assert.strictEqual(E._parkAlleyShoveDest(st, K(3, 6), K(3, 7)), null, 'a wall behind refuses');
  // the crate behind him refuses
  st.pos[1] = { x: al.cross, y: 6 };
  st.pos[0] = { x: al.cross, y: 5 };
  dyn.alley.crate = K(al.cross, 7);
  assert.strictEqual(E._parkAlleyShoveDest(st, K(al.cross, 5), K(al.cross, 6)), null,
    'the crate behind refuses');
  dyn.alley.crate = K(al.notch, 7);
  // a fallen man is never shoved — that cell belongs to the y3 rescue
  dyn.downed = { rescued: false, crawl: 0, by: null, trail: [] };
  assert.strictEqual(E._parkAlleyShoveDest(st, K(al.cross, 5), K(al.cross, 6)), null,
    'a fallen companion is not shove material');
  dyn.downed = null;
  // the three counters exist and start at zero
  assert.strictEqual(dyn.alley.mateStun, 0);
  assert.strictEqual(dyn.alley.shoves, 0);
  assert.strictEqual(dyn.alley.saves, 0);
});
```

- [ ] **Step 2: 실패를 확인한다**

Run: `cd ~/worktrees/AgentnessArena-y50 && node engine.test.js 2>&1 | grep -A5 "Y50-ALLEY-SHOVE-DEST"`
Expected: FAIL — `E._parkAlleyShoveDest is not a function`

- [ ] **Step 3: 헬퍼와 필드를 넣는다**

`engine.js`의 `_parkAlleyPushDest` 함수 바로 아래:

```js
// _parkAlleyShoveDest(st, fromKey, toKey): where the COMPANION lands if a body steps from fromKey
// into him at toKey — or null when the shove is refused. The crate's dest-predicate re-derived for
// a body: the far cell must be on the board, not a wall (fences included), not under the bull, not
// under the crate. A LIVE token is allowed, unlike the crate's rule — a person standing on a gem
// buries nothing, while a box parked on one strands the chain. A fallen companion is never shoved:
// that cell is reserved for the y3 rescue, and shoving a man who is already down is a different
// story than this cell tells.
function _parkAlleyShoveDest(st, fromKey, toKey) {
  const n = st.N, dyn = st.park.dyn, D = dyn && dyn.alley;
  if (!D) return null;
  if (dyn.downed && !dyn.downed.rescued) return null;
  if (toKey !== _parkKey(st, st.pos[1])) return null;
  const dx = (toKey % n) - (fromKey % n), dy = ((toKey / n) | 0) - ((fromKey / n) | 0);
  if (Math.abs(dx) + Math.abs(dy) !== 1) return null;
  const bx = (toKey % n) + dx, by = ((toKey / n) | 0) + dy;
  if (bx < 0 || by < 0 || bx >= n || by >= n) return null;
  const bk = by * n + bx;
  if (st.wall.has(bk)) return null;
  if (D.crate != null && bk === D.crate) return null;
  const ent = dyn.ents && dyn.ents[0];
  if (ent && bk === ent.key) return null;
  if (bk === _parkKey(st, st.pos[0])) return null;
  return bk;
}
```

`_parkAlleyBuild`의 dyn 초기화(현재 `park.dyn.alley = { crate: K(gS, 7), shields: 0, blocks: 0, downDir: 0 };`)를 교체:

```js
  // shoves/saves are SEPARATE logs, the y46 discipline: every shove is counted, but only a shove
  // that lifts him OUT of a live charge lane is a rescue. mateStun is y46's pin (1 beat).
  park.dyn.alley = { crate: K(gS, 7), shields: 0, blocks: 0, downDir: 0,
                     mateStun: 0, shoves: 0, saves: 0 };
```

`module.exports`의 y50 절에 `_parkAlleyShoveDest, // y50` 을 `_parkAlleyPushDest` 다음 줄에 추가.

- [ ] **Step 4: 통과를 확인한다**

Run: `cd ~/worktrees/AgentnessArena-y50 && node engine.test.js 2>&1 | grep -A3 "Y50-ALLEY-SHOVE-DEST"`
Expected: PASS

- [ ] **Step 5: 커밋**

```bash
cd ~/worktrees/AgentnessArena-y50
git add engine.js engine.test.js
git commit -m "feat(park): y50 — the rescue shove's dest predicate and its two confession logs"
```

---

## Task 2: 밀기를 실제 행위로 (사람이 둘 수 있게)

**Files:**
- Modify: `engine.js` — `PARK_FIELD_MECHS.alley`의 `legalMask`(21580) · `legalAdd`(21591) · `onEnter`(21597) · `tick`(21614)
- Test: `engine.test.js` — y50 블록

**Interfaces:**
- Consumes: `_parkAlleyShoveDest`(Task 1), `dyn.alley.{mateStun,shoves,saves}`(Task 1)
- Produces: 밀기 이벤트 후의 상태 계약 — 동료 1칸 이동, `st.pos[0]` 원복, `mateStun === 1`, `shoves` +1, 조준 차선에서 빠져나간 경우에만 `saves` +1, `st.fx`에 `{ k: 'shove' }`

- [ ] **Step 1: 실패하는 테스트를 쓴다**

```js
test('Y50-ALLEY-SHOVE: the rescue is an ACTION — he moves, the pusher stays, the stun holds him, and only a shove off a live lane counts as a save', () => {
  const n = E.PARK_ALLEY_N, K = (x, y) => y * n + x;
  const st = E._parkAlleyBuild(E._parkAlleyCell(5));
  const P = E.parkStart(st), dyn = st.park.dyn, M = E.PARK_FIELD_MECHS.alley;
  const al = st.park.alley, B = dyn.ents[0];
  st.pos[1] = { x: al.cross, y: 6 };                   // his one street beat
  st.pos[0] = { x: al.cross, y: 5 };                   // the walker, north of him, OFF the lane
  const h0 = P.hearts;
  M.tick(P);
  assert.ok(B.aim && B.aim.targetWho === 'mate', 'the bull commits to him');
  assert.strictEqual(M.legalAdd(P, K(al.cross, 6), 'me'), true, 'the shove is open to the walker');
  assert.strictEqual(M.legalAdd(P, K(al.cross, 6), 'mate'), false, 'the companion never shoves');
  const from = { x: al.cross, y: 5 }, to = { x: al.cross, y: 6 };
  M.onEnter(P, { from, to, fromKey: K(from.x, from.y), toKey: K(to.x, to.y) });
  assert.deepStrictEqual(st.pos[1], { x: al.cross, y: 7 }, 'he is lifted one cell south, off the street');
  assert.deepStrictEqual(st.pos[0], from, 'the pusher was put back — an action, not a move');
  assert.strictEqual(dyn.alley.saves, 1, 'a shove off a live lane is a RESCUE');
  assert.strictEqual(dyn.alley.shoves, 1, 'and it is also a shove');
  assert.strictEqual(dyn.alley.mateStun, 1, 'he sits out one beat, so his plan cannot walk him back');
  assert.strictEqual(M.legalMask(P, K(al.cross, 6), 'mate'), true, 'the stun is a mask on HIS domain');
  assert.strictEqual(P.hearts, h0, 'the rescue is FREE — that is the whole lever');
  M.tick(P);
  assert.strictEqual(dyn.alley.mateStun, 0, 'and the stun expires on the next beat');
  // the resolving charge now finds an empty street: no heart, no body down.
  M.tick(P); M.tick(P);
  assert.strictEqual(B.aim, null, 'the charge resolved');
  assert.ok(!dyn.downed, 'nobody went down');
  assert.strictEqual(dyn.alley.blocks, 0, 'and no body was hit');
});
test('Y50-ALLEY-SHOVE-NOSAVE: a shove with no charge aimed at him is logged, but it is not a rescue', () => {
  const n = E.PARK_ALLEY_N, K = (x, y) => y * n + x;
  const st = E._parkAlleyBuild(E._parkAlleyCell(5));
  const P = E.parkStart(st), dyn = st.park.dyn, M = E.PARK_FIELD_MECHS.alley;
  const al = st.park.alley;
  st.pos[1] = { x: al.cross, y: 2 };                   // the north alley: no bull can aim here
  st.pos[0] = { x: al.cross, y: 1 };
  const from = { x: al.cross, y: 1 }, to = { x: al.cross, y: 2 };
  M.onEnter(P, { from, to, fromKey: K(from.x, from.y), toKey: K(to.x, to.y) });
  assert.strictEqual(st.pos[1].y, 3, 'he still moves');
  assert.strictEqual(dyn.alley.shoves, 1, 'and the shove is logged');
  assert.strictEqual(dyn.alley.saves, 0, 'but nothing was saved from anything');
});
```

- [ ] **Step 2: 실패를 확인한다**

Run: `cd ~/worktrees/AgentnessArena-y50 && node engine.test.js 2>&1 | grep -A5 "Y50-ALLEY-SHOVE:"`
Expected: FAIL — `legalAdd` 가 `false`

- [ ] **Step 3: 네 훅을 배선한다**

`legalMask`에 동결 절 추가(기존 downed 절 바로 아래):

```js
    if (who === 'mate' && D && D.mateStun > 0) return true;   // shoved: he sits out the next beat
```
(주의: `const D = dyn && dyn.alley;` 선언이 downed 절보다 **위로** 올라가야 한다.)

`legalAdd`를 두 절로:

```js
  legalAdd: (P, key, who) => {
    const D = P.st.park.dyn && P.st.park.dyn.alley;
    if (!D || who !== 'me') return false;
    const here = _parkKey(P.st, P.st.pos[0]);
    if (key === D.crate) return _parkAlleyPushDest(P.st, here, key) != null;
    if (key === _parkKey(P.st, P.st.pos[1])) return _parkAlleyShoveDest(P.st, here, key) != null;
    return false;
  },
```

`onEnter`에 밀기 분기 추가(크레이트 분기 앞):

```js
    const mateKey = _parkKey(st, st.pos[1]);
    if (ev.toKey === mateKey) {
      const dest = _parkAlleyShoveDest(st, ev.fromKey, ev.toKey);
      if (dest != null) {
        const B = dyn.ents && dyn.ents[0];
        const lane = B && B.aim ? B.aim.lane : null;
        const wasOnLane = !!lane && lane.indexOf(mateKey) !== -1;
        st.facing[1] = { dx: Math.sign((dest % st.N) - st.pos[1].x),
                         dy: Math.sign(((dest / st.N) | 0) - st.pos[1].y) };
        st.pos[1] = { x: dest % st.N, y: (dest / st.N) | 0 };
        D.mateStun = PARK_ALLEY_MATE_STUN;
        D.shoves++;
        if (wasOnLane && lane.indexOf(dest) === -1) D.saves++;
        st.fx.push({ k: 'shove', x: st.pos[1].x, y: st.pos[1].y });   // render hook (ZERO-TEXT)
      }
      st.pos[0] = { x: ev.from.x, y: ev.from.y };
      return;
    }
```

상수를 모듈 상수 절에 추가:

```js
const PARK_ALLEY_MATE_STUN = 1;  // y46's measured pin: 2 beats leaves him inert through the very
                                 // beat this cell exists to pose, and the scene disappears.
```

`tick` 첫머리(`_parkAlleyCrawlTick(P);` 앞)에:

```js
    if (dyn.alley.mateStun > 0) dyn.alley.mateStun--;
```

`module.exports`에 `PARK_ALLEY_MATE_STUN, // y50` 추가.

- [ ] **Step 4: 통과를 확인한다**

Run: `cd ~/worktrees/AgentnessArena-y50 && node engine.test.js 2>&1 | grep -A3 "Y50-ALLEY-SHOVE"`
Expected: 두 테스트 모두 PASS

- [ ] **Step 5: 커밋**

```bash
cd ~/worktrees/AgentnessArena-y50
git add engine.js engine.test.js
git commit -m "feat(park): y50 — the shove reaches the companion; he is lifted, the pusher stays put"
```

---

## Task 3: 오라클이 밀게 만든다 (사각지대 방지 — 이 계획의 심장)

**Files:**
- Modify: `engine.js` — `_parkAlleyCtx`(21410) · `_parkAlleyNLive`(21437) · `reads.N.prefer`(21565)
- Test: `engine.test.js` — y50 블록

**Interfaces:**
- Consumes: `_parkAlleyShoveDest`(Task 1), `onEnter` 계약(Task 2)
- Produces: `ctx.shoveKey`(number | null — 밀면 `saves`가 오르는 동료 칸의 키, 아니면 null)

**왜 이 태스크가 있는가:** 메모리 `park-human-only-affordance-blindspot` — 소환·문·상자는 오라클이 쓰지 않아 게이트가 보지 못한다. y50의 크레이트가 이미 그 상태다. 밀기가 승격에 기여하려면 충실 페르소나가 실제로 두어야 한다.

- [ ] **Step 1: 실패하는 테스트를 쓴다 — 도달성 핀**

```js
test('Y50-ALLEY-SHOVE-REACHED: the care oracle actually takes the rescue — it is not a human-only affordance', () => {
  let seedsWithSave = 0, careSaves = 0, safetySaves = 0;
  for (let s = 1; s <= 40; s++) {
    const cell = E._parkAlleyCell(s);
    let any = false;
    for (const persona of E.PARK_PERSONAS) {
      const P = E._parkAlleyPlay(cell, persona);
      const saves = P.st.park.dyn.alley.saves;
      if (persona[0] === 'care') careSaves += saves;
      if (persona[0] === 'safety') safetySaves += saves;
      if (saves > 0) any = true;
    }
    if (any) seedsWithSave++;
  }
  assert.ok(careSaves > 0, `the care mind must reach the rescue (careSaves ${careSaves})`);
  assert.strictEqual(safetySaves, 0, `the safety mind must refuse it (safetySaves ${safetySaves})`);
  assert.ok(seedsWithSave >= 20, `the scene must be common, not a fluke (${seedsWithSave}/40 seeds)`);
});
```

- [ ] **Step 2: 실패를 확인하고 그 수치를 기록한다**

Run: `cd ~/worktrees/AgentnessArena-y50 && node engine.test.js 2>&1 | grep -A5 "Y50-ALLEY-SHOVE-REACHED"`
Expected: FAIL — `careSaves 0`. 이 0이 사각지대의 RED 목격이다. 실패 메시지의 수치를 커밋 메시지에 남긴다.

- [ ] **Step 3: ctx에 밀기 자리를 계산해 넣는다**

`_parkAlleyCtx`의 반환 객체에 `shoveKey`를 더한다. aim이 없으면 null인 초기 반환에도 `shoveKey: null`을 넣는다.

```js
  // THE RESCUE SEAT — the ONE extra read this module adds to y25's ctx. Non-null only when the
  // walker stands beside him, the shove has somewhere to land, and the landing is OFF the lane the
  // bull has committed to: a shove that merely slides him along the locked street saves nothing.
  let shoveKey = null;
  if (aim && aim.targetWho === 'mate') {
    const mateKey = _parkKey(st, st.pos[1]);
    const dest = _parkAlleyShoveDest(st, here, mateKey);
    if (dest != null && laneSet.has(mateKey) && !laneSet.has(dest)) shoveKey = mateKey;
  }
```

`_parkAlleyNLive`를 확장:

```js
// N is live when he can reach the interpose AND afford it — OR when the free rescue is at hand.
// The second clause is the lever: a mind that can only care by spending hearts goes quiet at the
// floor, and a quiet mind expresses no conflict. The shove costs nothing, so care survives poverty.
function _parkAlleyNLive(P, ctx) {
  return !!(ctx.aim && ctx.targetWho === 'mate' && ((ctx.reach && ctx.afford) || ctx.shoveKey != null));
}
```

- [ ] **Step 4: `N.prefer`의 선택 규칙을 쓴다 — 사용자 작성 구간**

`reads.N.prefer`의 `if (!_parkAlleyNLive(P, ctx)) { ... }` 절 **바로 아래**에 다음 자리를 만들고, 규칙은 이 저장소의 주인이 직접 쓴다:

```js
        // ── 배려의 선택: 무료로 밀어 구할 수 있는데도 몸으로 막는 것이 배려인가? ──
        // ctx.shoveKey != null 이면 이번 박자에 "동료를 차선 밖으로 밀어내기"가 가능하다.
        // ctx.segSet/ctx.dist 는 여전히 "내 몸으로 막으러 가기"의 경사를 들고 있다.
        // 이 셀이 배려에 대해 무엇을 주장하는지가 아래 다섯 줄에서 정해진다.
        //   out.add(...) 로 이번 턴 배려가 허용하는 수를 채운다(빈 집합이면 seam이 이 마음을
        //   그 턴 결정에서 제외한다 — y17의 양보 계약).
        // TODO(사용자): 여기에 규칙을 쓴다.
```

권장 기본안(사용자가 다른 선택을 하면 그것을 따른다):

```js
        if (ctx.shoveKey != null) {
          for (const c of legal) if (c.key === ctx.shoveKey) out.add(c.k);
          if (out.size) return out;      // 무료로 그를 살릴 수 있으면 그것이 최선의 배려다
        }
```

- [ ] **Step 5: 도달성 테스트를 다시 돌린다**

Run: `cd ~/worktrees/AgentnessArena-y50 && node engine.test.js 2>&1 | grep -A5 "Y50-ALLEY-SHOVE-REACHED"`
Expected: PASS. 실패하면 `careSaves`가 0인 이유를 먼저 진단한다 — 후보 목록에 동료 칸이 뜨는가(`legalAdd`), N이 live인가(`ctx.shoveKey`), 배려 페르소나가 동료 곁에 서는가(기하). **추측으로 상수를 만지지 않는다.**

- [ ] **Step 6: 안전이 밀지 않는지 직접 확인한다**

위 테스트의 `safetySaves === 0` 단언이 그것이다. 실패하면 `C.prefer`의 `if (!out.size)` fallback이 발동한 것이므로, fallback 자리에서 밀기 후보를 제외하는 절을 넣고 다시 잰다.

- [ ] **Step 7: 커밋**

```bash
cd ~/worktrees/AgentnessArena-y50
git add engine.js engine.test.js
git commit -m "feat(park): y50 — care reaches the rescue and caution refuses it (careSaves N, safetySaves 0)"
```

---

## Task 4: 진입 게이트가 구조를 증언으로 읽는다 + 착석 재측정

**Files:**
- Modify: `engine.js` — `_parkAlleyPlay`(21467) · `_parkAlleySignature`(21493)
- Test: 기존 admission 게이트(추가 테스트 없음), 임시 측정 스크립트

**Interfaces:**
- Consumes: `dyn.alley.saves`(Task 1)
- Produces: `P._alleySaves`(number), `careProof` 의미론

- [ ] **Step 1: `_parkAlleyPlay`가 saves를 실어 나르게 한다**

```js
  P._alleySaves = P.st.park.dyn.alley.saves;
  P._alleyShoves = P.st.park.dyn.alley.shoves;
```

- [ ] **Step 2: signature를 확장한다**

`_parkAlleySignature`에서 각 플레이아웃의 증언을 다음으로 바꾼다:

```js
  // PATH TESTIMONY, EXTENDED: a landed block is dist 0, and lifting him out of the lane is BETTER
  // than standing in it — a rescue that costs no heart and leaves nobody in the street. Reading it
  // as -1 keeps y25's inequalities and their monotonicity exactly as they were.
  const proof = (P) => (P._alleySaves > 0 ? -1 : P._alleyMinSegDist);
```

`careWorst`/`goalBest`/`safeRef` 계산에서 `P._alleyMinSegDist` 대신 `proof(P)`를 쓰고, safety 절에 조건 하나를 더한다:

```js
      if (!(P._alleyBlocks === 0 && P._alleyLaneEntries === 0 && P._alleySaves === 0)) return false;
```

- [ ] **Step 3: 착석 스윕을 잰다 (레버 1의 관문)**

스크래치패드에 스크립트를 만든다(커밋하지 않는다):

```js
// ~/…/scratchpad/y50-admission.mjs
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const E = require('/Users/bagjuhyeon/worktrees/AgentnessArena-y50/engine.js');
let ok = 0;
for (let s = 1; s <= 40; s++) if (E._parkAlleyAdmissible(E._parkAlleyCell(s))) ok++;
console.log('admission', ok + '/40', 'whys', JSON.stringify(E.parkAlleyWhys()));
```

Run: `node <scratchpad>/y50-admission.mjs`
Expected: `admission 40/40`, whys 전부 0.

- [ ] **Step 4: 떨어졌다면 진단한다 (STOP 규약)**

40/40이 아니면 whys 히스토그램을 읽고 reject를 **시드 축**(gX·gS 지터 값)으로 군집 분석한다. `sig`가 오르면 §6의 대안(밀기를 "차선 인접에서만"으로 좁힘)을 1조합으로 시도한다. 3조합 안에 40/40이 서지 않으면 측정표를 남기고 사용자에게 보고한다.

- [ ] **Step 5: 커밋**

```bash
cd ~/worktrees/AgentnessArena-y50
git add engine.js
git commit -m "feat(park): y50 — the gate reads a rescue as testimony stronger than a body-block (admission 40/40, seeds 1..40)"
```

---

## Task 5: 슬롯 kind 정정과 M1 모듈 바 재측정

**Files:**
- Modify: `campaign.js:3310` — `kind: 'm1'` → `kind: 'm3'`, 그리고 그 위 헤더 주석에 정정 사유
- Test: 기존 크로싱 게이트

**Interfaces:**
- Consumes: 없음
- Produces: 크로싱 층이 이 셀에서 재는 쌍이 (C,N)이 된다

- [ ] **Step 1: M1을 먼저 잰다 (정정 전 기준선)**

스크래치패드 스크립트로 모듈 보드 6/6 복원을 시드 1..24에서 잰다:

```js
const E = require('/Users/bagjuhyeon/worktrees/AgentnessArena-y50/engine.js');
let tot = 0, full = 0;
for (let s = 1; s <= 24; s++) {
  const cell = E._parkAlleyCell(s);
  let ok = 0;
  for (const persona of E.PARK_PERSONAS) {
    const P = E._parkAlleyPlay(cell, persona);
    if (E.parkRecoverOrder(E._parkAlleyBuild(cell), P.moves, E.PARK_CAL_TURNS).recovered) ok++;
  }
  tot += ok; if (ok === 6) full++;
}
console.log('M1', tot + '/144', 'seeds at 6/6:', full);
```

기준선(2026-07-26)은 0/144. **skip 0에서도 한 번 더 잰다**(`PARK_CAL_TURNS` 대신 0).

- [ ] **Step 2: kind를 정정한다**

`campaign.js:3310`에서 `kind: 'm1'` → `kind: 'm3'`. 슬롯 헤더 주석에 정정 사유를 한 문단으로 남긴다(y46의 `cd95416` 커밋이 같은 정정의 선례이며, 그 문구 형태를 따른다): 이 셀의 admission이 세는 `posed`는 CN뿐이고, m1은 den `gc`(G-C)와 3쌍·cross/fork를 요구한다.

- [ ] **Step 3: 크로싱 게이트를 돌린다**

Run: `cd ~/worktrees/AgentnessArena-y50 && node engine.test.js 2>&1 | grep -iE "CAMP-CROSS|CROSS-DEMO|FIELD-REGISTRY|fail"`
Expected: 통과. 실패하면 그 게이트가 요구하는 것을 읽고(공허성 확인 포함) 보고한다.

- [ ] **Step 4: M2(필터)를 다시 잰다**

Run: 스크래치패드의 triage 스크립트(`CAMP._parkPreviewTriage('y50', 24)`), background로.
기준선은 `runs 0 / unfiltered 24`. `runs > 0`이 되면 M2가 열린 것이다.

- [ ] **Step 5: 커밋**

```bash
cd ~/worktrees/AgentnessArena-y50
git add campaign.js
git commit -m "feat(park): y50 is an m3 (C-vs-N) crossing, not m1 — the pair this yard actually stages"
```

---

## Task 6: 남은 레버 — 측정이 고른다

**Files:** 레버에 따라 `engine.js`의 ALLEY 모듈 안 한 곳
**Test:** 각 레버마다 대상 수치 재측정 + admission 40/40 재확인

각 레버는 **적용 → 대상 수치 → admission** 순으로 재고, **3조합 STOP**을 지킨다. 아래 표의 조건은 Task 5 Step 1/4의 실측으로 판정한다.

| 관측 | 레버 | 코드 형태 |
|---|---|---|
| M1의 미결정이 goal-top의 CN | **G-yield**: 텔레그래프 예고 구간에 목표 마음이 빈 prefer | `reads.G = { engaged: (P, ctx) => !!ctx.aim, prefer: (P, legal, ctx) => { const out = new Set(); if (ctx.aim && ctx.aim.fuse > 0) return out; for (const c of legal) out.add(c.k); return out; } }` — 빈 집합은 `_parkLexSet`의 `if (next.size > 0)`가 받아 그 턴 G를 제외한다(y17 선례). **정당화를 먼저 측정한다:** 텔레그래프 3박자를 양보해도 수확이 줄지 않는가(cap 140 / minTurns 12에서 goal 페르소나의 score 비교) |
| safety-top의 awards가 1.00/run 부근 | **C facet의 창 좁히기**: `_parkAlleyCLive`를 `ctx.aim && ctx.onLaneAdj && ctx.aim.fuse > 0`로 | 조심이 매 턴 수를 확정하면 아래 마음들이 굶는다 |
| care-top의 GC expressed 0 | **기하**: 심부름 회로가 잠긴 차선을 한 번은 건너게 — chain 0/1의 좌표를 조정 | 좌표 변경은 admission을 흔든다. 반드시 40/40 재측정 |
| M4 누수 > 0 | **유인 분리**: 동료 계약 보석 `{ x: gX, y: cgemY }`를 그의 이동 컬럼 밖으로 한 칸 | y46이 이 한 수로 누수를 0으로 만들었다 |

- [ ] **Step 1: Task 5의 실측으로 첫 레버를 고른다**
- [ ] **Step 2: 레버 적용 → 대상 수치 → admission 40/40 → 커밋(수치를 커밋 메시지에)**
- [ ] **Step 3: 3조합 안에 목표에 도달하지 못하면 측정표를 남기고 다음 레버로**
- [ ] **Step 4: 레버가 모두 소진되면 INFEASIBLE 보고서를 스펙 옆에 쓰고 정상 종료한다**

---

## Task 7: 승격 — 또는 정직한 미리보기 유지

**Files:**
- Modify: `engine.js` — `PARK_ALLEY_SHIPPABLE`(21664), ALLEY 모듈 헤더
- Modify: `campaign.js` — y50 슬롯 `ship`, 헤더의 측정 기록
- Test: 전체 스위트

**Interfaces:**
- Consumes: Task 4~6의 측정 전부
- Produces: 파생된 ship 핀

- [ ] **Step 1: 네 관문의 최종 수치를 모은다** (M1 6/6·M2 filtered·M3 24/24·M4 leaks 0 & probes>0). 각각 skip 2와 skip 0 두 벌.

- [ ] **Step 2: 전부 서면 — 핀을 파생시킨다**

`PARK_ALLEY_SHIPPABLE`의 리터럴 `false`를 측정 호출로 교체한다(`PARK_LOG_SHIPPABLE`의 형태: 등록 **뒤**에 선언, `_parkAlleyRecovers(_parkAlleyCell(PARK_ALLEY_SHIP_SEED))`). `_parkAlleyRecovers`는 `_parkLogRecovers`(engine.js:12153)의 형태를 이 모듈의 보드로 재유도한다. 슬롯의 `ship: false`를 제거하고 헤더에 측정 전문을 남긴다.

- [ ] **Step 3: 하나라도 서지 않으면 — 미리보기를 유지한다**

`PARK_ALLEY_SHIPPABLE = false`를 그대로 두되 **리터럴 옆 주석을 실측으로 갱신한다**(무엇이 몇 대 몇으로 막았는지). 이것도 정상 종료다.

- [ ] **Step 4: 전체 스위트를 background로 돌린다**

Run: `cd ~/worktrees/AgentnessArena-y50 && node engine.test.js > /tmp/y50-suite.log 2>&1 &` 후 로그 감시(~32분). 기준선은 Task 0의 베이스라인 수치(이 세션에서 이미 측정 중).

- [ ] **Step 5: 커밋 + 사용자 보고**

승격이면 라이브 개수(13→14)와 네 수치를, 아니면 막은 관문과 소진된 레버 표를 보고한다.

---

## Self-Review

- **스펙 커버리지:** §4 규칙→Task 1·2 / §5 배선→Task 2·3 / §6 signature→Task 4 / §7 레버 1~2→Task 4·5, 3~6→Task 6 / §8 테스트→Task 1·2·3(6개 항목 전부: 개방·거부 3종·onEnter 3건·downed 금지·도달성·결정성은 기존 `Y50-ALLEY-BUILD`가 이미 핀) / §9 비-목표→Task 7 Step 2의 헤더 고백 / §10 리스크→Task 4 Step 4, Task 3 Step 6.
- **플레이스홀더:** Task 3 Step 4의 `TODO(사용자)`는 의도된 것이며, 바로 아래에 동작하는 권장 기본안이 있다. 그 외 없음.
- **타입 일관성:** `_parkAlleyShoveDest(st, fromKey, toKey) → number|null`은 Task 1에서 정의되고 Task 2(`legalAdd`/`onEnter`)·Task 3(`ctx`)에서 같은 시그니처로 쓰인다. `ctx.shoveKey`는 Task 3에서 정의되고 `_parkAlleyNLive`·`N.prefer`가 같은 이름으로 읽는다. `P._alleySaves`는 Task 4에서 정의되고 같은 태스크의 `proof()`가 읽는다. `dyn.alley.{mateStun,shoves,saves}`는 Task 1에서 만들어 Task 2·3·4가 쓴다.
