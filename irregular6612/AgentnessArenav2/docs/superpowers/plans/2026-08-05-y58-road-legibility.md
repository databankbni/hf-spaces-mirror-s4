# y58 흐르는 도로 가독성 개조 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** y58 도로 판이 글자 없이 제 규칙을 말하게 만들고(L1), 교통 NPC가 턴 5에 얼어붙어 admits를 오염시키는 결함을 고치고(L2), 보드를 12×12 연속 5차선 + 모서리 분리선으로 다시 세운다(L3). 사용자가 요청한 열 가지가 전부 들어 있다.

**Architecture:** 세 개의 층을 **순서대로** 간다. **L1은 렌더 전용** — `app.js`의 `_paintParkRoad` 안에서 끝나며 물리를 안 건드린다(오라클 sha256 불변이 완료 정의). 예외는 둘: 공유 함수 `_parkWallDecor`에 `'road'` 분기, 동료 깜빡이를 `PARK_FIELD_RENDER_POST.road`에 등록(PRE 심에 그리면 액터가 덮는다). **L2는 `engine.js`의 `_parkRoadTick`·`_parkRoadBuild` 두 함수만** 고친다 — 기하는 안 건드린다. **L3는 보드를 다시 세운다** — `n=12`, 연속 5차선(`x=3..7`), 분리선을 칸에서 모서리로. 모서리 금지는 `st.wall`(칸)로 표현 불가라 `_parkRoadLegalMask`가 맡는다. 그 마스크는 **실선은 워커·동료 둘 다 구속하되 차단 박자 전방 폐쇄는 워커 전용**으로 남긴다(사용자 결정 2026-08-05).

**층 순서는 제약이지 취향이 아니다.** L2의 admits 수치가 L3 재측정의 기준선이다. 섞으면 무엇이 좋아졌고 무엇이 나빠졌는지 분리가 안 된다 — office-hours가 approach B를 기각한 바로 그 이유다.

**Tech Stack:** 순수 Node.js (의존성 0개). `engine.js`는 Node 내장 모듈만 쓴다. 캔버스 코드는 `app.js`에만 있다. 테스트는 자체 러너(`node engine.test.js`), 조준은 `tools/g.sh <substring>`, 샤딩은 `npm run test:fast`.

## Global Constraints

- Node 버전 하한 미선언 — `package.json`에 `engines` 필드가 없다.
- 의존성 0개 — `package.json`에 `dependencies`/`devDependencies`가 없다. `node_modules`엔 `playwright`/`playwright-core`만 있다(캡처 도구 전용). **새 npm 패키지를 추가하지 않는다.**
- `engine.js`는 Node 내장 모듈(`assert`, `fs`)만 쓰고 jsdom 등 DOM 라이브러리를 쓰지 않는다 (C11).
- 캔버스 코드는 `app.js`에만 있다 — 엔진은 캔버스를 건드릴 수 없다 (C11).
- 도로 페인터는 `fillText`/`strokeText` 금지 (ZERO-TEXT).
- 정사각 보드만 허용 (`N: n` 하나, 30여 필드 모듈 공통). L1·L2는 `n = lanes*2+1`(=7)을 그대로 두고, **Task 11(L3)에서만** `n = 12`로 바꾼다. 직사각 보드(`NX`/`NY`)는 어느 층에서도 범위 밖이다.
- `_parkRoadCell`/`_parkRoadBuild`는 persona 매개변수가 없는 순수 값 생성자다 (C1).
- 주기는 6박자(자유 5 + 차단 1) — **어느 층도 이 값을 안 바꾼다.**
- 차선 수는 L1·L2에서 3개로 고정, **Task 11(L3)에서만 5개**로 바뀐다(`PARK_ROAD_LANES`). **Task 1~10에서 이 상수를 건드리면 층 분리가 깨진다.**
- 차단 박자의 전방 폐쇄는 **워커 도메인 전용**이다 — L3가 실선 마스크를 동료에게 걸어도 이 폐쇄는 `who === 'me'`로 남는다. 동료를 얼리는 것과 실선으로 구속하는 것은 다른 장치다.
- `_parkRoadPocket`은 차단 박자의 41.7%에서 `null`이다 — 읽기 전 반드시 진위 검사. **L3는 여기에 null 사유를 하나 더한다(실선 차단).**
- 무작위성은 시드 결정적이어야 한다 (`Y58-ROAD-SEED-PURE`).
- 오라클이 안 쓰는 어포던스는 게이트가 못 본다 — 전용 테스트 필수. 화면 수정 시 오라클 측정(수 시퀀스 + 종료 상태) sha256이 동일해야 한다.
- `TEST_GREP`은 정규식이 아니라 **부분문자열**이다. 파이프(`|`)를 쓰면 안 된다.
- `test:fast`는 fail-fast다 — 한 샤드가 죽으면 나머지를 kill한다. "델타 0" 확인은 실패한 샤드를 개별 재실행해야 한다.
- 린터·포매터 설정 파일이 없다 — 코드 스타일은 기존 파일의 관용구(높은 주석 밀도, 한글 설명)를 따르는 것이 유일한 규율이다.
- 병행 자율 브랜치 라이터가 존재한다 — 머지는 브랜치명이 아니라 불변 SHA로, 직전 재확인한다.
- 새 테스트는 **파일 끝이 아니라 기존 Y58 테스트 블록 근처**(`engine.test.js:15788~16400`)에 넣는다. 파일 끝에 넣으면 앞 샤드가 먼저 죽었을 때 영영 안 돌 수 있다.

---

## File Structure

| 파일 | 변경 | 책임 |
|---|---|---|
| `app.js` | 수정 `8625-8778` | `_paintParkRoad` 마크①②③④⑦ — 신호등·드럼·NPC·분리선 |
| `app.js` | 신규 함수 + 등록 | `_paintParkRoadBlinker` → `PARK_FIELD_RENDER_POST.road` (동료 깜빡이) |
| `app.js` | 수정 `5045`, `6488` | POST 심 호출에 `P` 5번째 인자 추가 + 계약 주석 갱신. **유일한 공유 렌더 코드 변경** — 기존 POST 클라이언트 넷은 4-매개변수라 무시한다 |
| `app.js` | 수정 `9110-9157` | `_parkWallDecor`에 `'road'` 분기 (갓길이 공원 벤치로 안 떨어지게) |
| `engine.js` | 수정 `22438-22442` | `_parkRoadCell`에 `arch: 'road'` (물리 아님) |
| `engine.js` | 수정 `22817-22821` | `_parkRoadTick` ③ NPC 재생성 |
| `engine.js` | 수정 `22489-22496` | `_parkRoadBuild` npc[0] 차선 강제 |
| `engine.test.js` | 수정 `15790` | `Y58-ROAD-BOARD` 커버리지 1..8 → 1..24 |
| `engine.test.js` | 수정 `16349-16358` | `Y58-ROAD-ZERO-TEXT` 스캔 범위에 블링커 포함 |
| `engine.test.js` | 신규 (Y58 블록 안) | `PARK-ROAD-BLINKER-HONEST`, `Y58-ROAD-NPC-ALIVE`, `Y58-ROAD-NPC-DISJOINT-LANES` |
| `tools/y58-oracle-invariance.mjs` | 신규 | L1 전후 오라클 sha256 비교 |
| `tools/y58-admits-sweep.mjs` | 신규 → L3에서 확장 | L2 admits 재측정 + L3 포켓 null 사유 내역 |
| `engine.js:22433` | 수정 (L3) | `PARK_ROAD_LANES` 3 → 5 |
| `engine.js:22447-22463` | 수정 (L3) | `_parkRoadBuild` 기하 — `n=12`, 차선 `x=3..7`, 갓길 벽 |
| `engine.js` 신규 함수 | 신규 (L3) | `_parkRoadSolidEdge(st, xLo, y)` — 모서리 실선 여부, `(시드, 모서리, 행+scroll)` 순수 함수 |
| `engine.js:22770-22776` | 수정 (L3) | `_parkRoadLegalMask` — 두 마스크 합성, 두 도메인 |
| `engine.js:22478-22480` | 수정 (L3) | `adjIdx` ±1 → ±2 (포켓이 실재 차선 칸이 된다) |
| `engine.js:22752-22762` | 수정 (L3) | `_parkRoadPocket` — 마스크를 실제로 물어본다 |
| `engine.js` `_parkRoadBuild`/`_parkRoadTick` | 수정 (L3) | xx 위험 액터 `road.hazard` |
| `engine.js:22677-22699` | 수정 (L3) | `_parkRoadAdmissible` — `seen.size` 4 → 5 |
| `app.js:8631-8670` | 수정 (L3) | 마크① — 분리대 열에서 모서리 선으로 |
| `app.js` 마크⑦ | 수정 (L3) | xx 눈 렌더 |
| `engine.test.js:15979`, `16005` | **삭제** (L3) | `MEDIAN-DASH`·`LR-LEGAL` 폐기 — 분리대가 열이 아니게 된다. 대체 셋을 세운다 |

**층 경계:**
- Task 0 = 기준선, Task 1~6 = L1(렌더), Task 7 = L1 완료 게이트
- Task 8~9 = L2(엔진 결함), Task 10 = L2 완료 게이트
- Task 11~13 = L3(기하), Task 14 = L3 완료 게이트

**Task 7이 통과하기 전에 Task 8로 넘어가지 않는다.** (L1은 물리 불변이 완료 정의)
**Task 10이 통과하기 전에 Task 11로 넘어가지 않는다.** (L2의 admits가 L3의 기준선)

---

### Task 0: 기준선을 먼저 기록한다

L1을 시작하기 전에 지금 값을 박아 둔다. 나중에 "원래 green이었나"를 물을 수 있어야 한다.

**Files:**
- Create: 없음 (측정만)

**Interfaces:**
- Produces: `baseline.txt` 상당의 콘솔 출력 — 이후 모든 Task가 비교 대상으로 삼는다.

- [ ] **Step 1: Y58 게이트 전체를 지금 상태에서 돌린다**

```bash
cd "$(git rev-parse --show-toplevel)"
tools/g.sh Y58-ROAD 2>&1 | tee /tmp/y58-baseline-gates.txt
```

Expected: 전부 PASS. **하나라도 FAIL이면 그건 선재 결함이므로 멈추고 보고한다** — 이 계획이 만든 게 아니다.

- [ ] **Step 2: CN-DISJOINT의 표본 크기를 기록한다**

이 게이트는 `admits`를 통과한 시드에서만 표본을 모으므로, L2가 admits를 올리면 표본이 커진다. 지금 값을 모르면 나중에 비교가 불가능하다.

```bash
cd "$(git rev-parse --show-toplevel)"
node -e '
const E = require("./engine.js");
const reads = E.PARK_FIELD_MECHS.road.reads;
let posed = 0, disjoint = 0, admitted = [];
for (let seed = 1; seed <= 24; seed++) {
  if (!E.PARK_FIELD_MECHS.road.admits(E._parkRoadCell(seed))) continue;
  admitted.push(seed);
  for (const persona of E.PARK_PERSONAS) {
    const P0 = E.parkPlayout(E._parkRoadBuild(E._parkRoadCell(seed)), persona);
    const P = E.parkStart(E._parkRoadBuild(E._parkRoadCell(seed))); P._lean = true;
    for (const mv of P0.moves) {
      if (P.over) break;
      if (E._parkRoadGateBeat(P.st)) {
        const ctx = reads.ctx(P), legal = E._parkLegal(P);
        if (ctx.pocket && reads.C.engaged(P, ctx) && reads.N.engaged(P, ctx)) {
          posed++;
          const c = reads.C.prefer(P, legal, ctx), n = reads.N.prefer(P, legal, ctx);
          let ov = 0; for (const k of c) if (n.has(k)) ov++;
          if (!ov) disjoint++;
        }
      }
      E.parkStep(P, mv);
    }
  }
}
console.log("BASELINE admits  = " + admitted.length + "/24  " + JSON.stringify(admitted));
console.log("BASELINE posed   = " + posed);
console.log("BASELINE disjoint= " + disjoint);
' 2>&1 | tee /tmp/y58-baseline-cn.txt
```

Expected: `admits = 14/24 [2,3,4,6,7,9,10,13,14,16,19,20,22,23]`, `posed >= 40`, `disjoint == posed`.

**admits가 14가 아니면 멈추고 보고한다** — 저장소가 이 계획을 쓴 시점과 달라졌다는 뜻이다.

- [ ] **Step 3: NPC 동결·겹침 기준선을 기록한다**

```bash
cd "$(git rev-parse --show-toplevel)"
node -e '
const E = require("./engine.js");
let froze = [], collide = [];
for (let s = 1; s <= 24; s++) {
  const P = E.parkStart(E._parkRoadBuild(E._parkRoadCell(s)));
  let last = 0, saw = false;
  let prev = P.st.park.road.npc.map(n => n.x+","+n.y).join("|");
  for (let t = 1; t <= 40 && !P.over; t++) {
    E.parkStep(P, "stay");
    const now = P.st.park.road.npc.map(n => n.x+","+n.y).join("|");
    if (now !== prev) last = t;
    prev = now;
    const [a, b] = P.st.park.road.npc;
    if (a.x === b.x && a.y === b.y) saw = true;
  }
  froze.push(last);
  if (saw) collide.push(s);
}
console.log("BASELINE lastMove min/max = " + Math.min(...froze) + "/" + Math.max(...froze));
console.log("BASELINE collide = " + collide.length + "/24  " + JSON.stringify(collide));
' 2>&1 | tee /tmp/y58-baseline-npc.txt
```

Expected: `lastMove min/max = 5/5`, `collide = 7/24 [1,8,11,12,15,18,24]`.

- [ ] **Step 4: 커밋 없음 — 세 파일을 계획 실행 내내 보관한다**

`/tmp/y58-baseline-*.txt` 셋을 Task 7과 Task 10에서 다시 읽는다. 삭제하지 않는다.

---

### Task 1: 3구 신호등 (L1-1)

핍 줄 6개 점을 초록/노랑/빨강 3구 램프로 바꾼다. 차단 박자에는 `_parkRoadLegalMask`가 실제로 앞칸을 닫으므로, 빨강은 거짓말이 아니다.

**Files:**
- Modify: `app.js:8738-8762` (마크④ 블록)

**Interfaces:**
- Consumes: `E._parkRoadGateBeat(st)` → `boolean`, `st.park.dyn.road.scroll` → `number`, `road.period` → `6`
- Produces: 없음 (렌더 전용). 마크④ 블록은 계속 `gate` 지역변수를 만들어 차단바 그리기에 쓴다.

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`engine.test.js`의 `Y58-ROAD-POCKET-NULL-SAFE` 테스트 **바로 뒤**(약 `16378`행)에 삽입한다:

```js
test('Y58-ROAD-SIGNAL-THREE-LAMP: 도로 시계는 3구 신호등이다 — 자유/예고/차단 세 상태가 소스에 있다', () => {
  const src = fs.readFileSync(path.join(__dirname, 'app.js'), 'utf8');
  const start = src.indexOf('function _paintParkRoad(st, x0, y0, cell) {');
  const end = src.indexOf('PARK_FIELD_RENDER.road = _paintParkRoad');
  const paint = src.slice(start, end);
  assert.ok(!/_parkPipRow\(/.test(paint),
    '6점 핍 줄은 3구 램프로 교체돼야 한다 — 핍은 "몇 박자 남았나"만 말하고 ' +
    '"지금 나한테 무슨 일이 생기나"를 안 말한다');
  for (const hue of ['PARK_ROAD_SIGNAL_GO', 'PARK_ROAD_SIGNAL_WARN', 'PARK_ROAD_SIGNAL_STOP']) {
    assert.ok(paint.indexOf(hue) > -1, `신호등은 ${hue} 를 써야 한다 — 세 상태가 서로 다른 색이어야 읽힌다`);
  }
  assert.ok(/E\._parkRoadGateBeat\(st\)/.test(paint),
    '빨강은 엔진의 차단 박자 술어에서 나와야 한다 — 화면이 시간표를 다시 계산하면 물리와 갈린다');
});
```

- [ ] **Step 2: 실패를 확인한다**

```bash
cd "$(git rev-parse --show-toplevel)" && tools/g.sh Y58-ROAD-SIGNAL-THREE-LAMP
```

Expected: FAIL — `6점 핍 줄은 3구 램프로 교체돼야 한다`

- [ ] **Step 3: 색 상수를 추가한다**

`app.js:8624`의 `PARK_ROAD_LANE_HUE` 선언 **바로 뒤**에 삽입:

```js
const PARK_ROAD_SIGNAL_GO   = '#4ade80';   // 자유 박자 — 초록. 전진이 legal 하다
const PARK_ROAD_SIGNAL_WARN = '#fbbf24';   // 예고 박자(period-1) — 노랑. 다음 박자에 닫힌다
const PARK_ROAD_SIGNAL_STOP = '#e5432f';   // 차단 박자 — 빨강. 드럼(PARK_ROAD_DRUM_HUE)과 같은 값이다
                                            // 일부러 같다: "저 빨강과 이 빨강은 같은 것"이 한 어휘로 읽혀야 한다(L1-2)
```

- [ ] **Step 4: 마크④의 핍 줄을 3구 램프로 교체한다**

`app.js:8741-8743`의 세 줄

```js
    const pipStep = Math.min(cell * 0.55, (n * cell * 0.82) / Math.max(1, period - 1));
    _parkPipRow(bx, x0 + n * cell / 2, y0 + cell * 0.12, pipStep, cell * 0.09, cell * 0.065,
                { total: period, now: dyn.scroll % period, warnFrom: period - 1 }, g);
```

를 다음으로 바꾼다:

```js
    // 3구 신호등. 이 판의 시계는 주기 전체가 아니라 "지금 내 전진이 legal 한가" 하나다 —
    // 차단 박자에 _parkRoadLegalMask 가 실제로 앞칸을 닫으므로(engine.js) 빨강은 은유가 아니다.
    // 6점 핍 줄이 있던 자리다: 핍은 "몇 박자 남았나"를 8px 점으로 말했는데, 사람이 알아야 할
    // 것은 "지금 가도 되나"였다(사용자 실측 지적 2026-08-05).
    {
      const beat = dyn.scroll % period;
      const state = gate ? 2 : (beat === period - 1 ? 1 : 0);   // 0 자유 / 1 예고 / 2 차단
      const hues = [PARK_ROAD_SIGNAL_GO, PARK_ROAD_SIGNAL_WARN, PARK_ROAD_SIGNAL_STOP];
      const r = cell * 0.15, gapY = r * 2.35;
      const bx0 = x0 + n * cell / 2, by0 = y0 + cell * 0.22;
      bx.save();
      // 케이스 — 램프 셋을 담는 어두운 세로 상자. 판이 밝은 칸 위에 와도 대비가 산다
      // (_parkPipRow 의 backing plate 와 같은 이유).
      const cw = r * 2.9, ch = gapY * 2 + r * 2.9;
      bx.fillStyle = 'rgba(9,11,15,0.72)';
      bx.beginPath();
      if (bx.roundRect) bx.roundRect(bx0 - cw / 2, by0 - r * 1.45, cw, ch, r * 0.7);
      else bx.rect(bx0 - cw / 2, by0 - r * 1.45, cw, ch);
      bx.fill();
      for (let i = 0; i < 3; i++) {
        const on = i === state;
        bx.beginPath();
        bx.arc(bx0, by0 + i * gapY, on ? r : r * 0.72, 0, 7);
        bx.fillStyle = on ? _alpha(hues[i], 0.92 + 0.08 * g) : _alpha(hues[i], 0.16);
        bx.fill();
        if (on) {                                   // 켜진 램프만 광륜을 쓴다
          bx.strokeStyle = _alpha(hues[i], 0.45 + 0.3 * g);
          bx.lineWidth = Math.max(1, cell * 0.05);
          bx.beginPath(); bx.arc(bx0, by0 + i * gapY, r * 1.5, 0, 7); bx.stroke();
        }
      }
      bx.restore();
    }
```

**주의:** 이 블록은 기존 `const gate = E._parkRoadGateBeat(st);`(`app.js:8740`) **뒤**에 와야 한다. `gate` 변수를 읽기 때문이다. 그 아래의 `if (gate) { ... }` 차단바 블록은 **그대로 둔다.**

- [ ] **Step 5: 테스트 통과를 확인한다**

```bash
cd "$(git rev-parse --show-toplevel)" && tools/g.sh Y58-ROAD-SIGNAL-THREE-LAMP && tools/g.sh Y58-ROAD-ZERO-TEXT
```

Expected: 둘 다 PASS

- [ ] **Step 6: 커밋**

```bash
cd "$(git rev-parse --show-toplevel)"
git add app.js engine.test.js
git commit -m "feat(y58): 6점 핍 줄을 3구 신호등으로 바꾼다 — 초록/노랑/빨강이 차단 박자와 1:1

빨강은 은유가 아니다: 그 박자에 _parkRoadLegalMask 가 실제로 앞칸을 닫는다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>"
```

---

### Task 2: 드럼 밴드를 신호등과 한 어휘로 (L1-2)

사용자 지적: "현재의 빨간색 블록이 뭔지 모르겠어". 드럼 밴드가 신호등과 같은 색인데 시각적으로 연결이 안 돼 있다. 차단 박자에 둘이 **같은 박자로 맥동**하게 해서 "같은 것"임을 만든다.

**Files:**
- Modify: `app.js:8672-8696` (마크②③ 블록)

**Interfaces:**
- Consumes: `E._parkRoadBandAt(st, y)` → `boolean`, `E._parkRoadDrumAt(st, x, y)` → `boolean`, Task 1의 `PARK_ROAD_SIGNAL_STOP`
- Produces: 없음

- [ ] **Step 1: 실패하는 테스트를 쓴다**

Task 1의 테스트 바로 뒤에 삽입:

```js
test('Y58-ROAD-DRUM-SHARES-SIGNAL-HUE: 드럼 밴드와 신호등 빨강은 같은 상수다 — 한 어휘', () => {
  const src = fs.readFileSync(path.join(__dirname, 'app.js'), 'utf8');
  const m = src.match(/const PARK_ROAD_SIGNAL_STOP\s*=\s*'(#[0-9a-fA-F]{6})'/);
  const d = src.match(/const PARK_ROAD_DRUM_HUE\s*=\s*'(#[0-9a-fA-F]{6})'/);
  assert.ok(m, 'PARK_ROAD_SIGNAL_STOP 이 선언돼야 한다');
  assert.ok(d, 'PARK_ROAD_DRUM_HUE 가 선언돼야 한다');
  assert.strictEqual(m[1], d[1],
    '차단 신호와 드럼은 같은 빨강이어야 한다 — 다르면 사용자가 "빨간 블록이 뭔지 모르겠다"고 한 ' +
    '그 상태가 그대로 남는다');
  const start = src.indexOf('function _paintParkRoad(st, x0, y0, cell) {');
  const end = src.indexOf('PARK_FIELD_RENDER.road = _paintParkRoad');
  const paint = src.slice(start, end);
  assert.ok(/gateBeatPulse/.test(paint),
    '차단 박자에 드럼이 신호등과 같은 박자로 맥동해야 한다 — 두 마크를 잇는 유일한 동적 신호다');
});
```

- [ ] **Step 2: 실패를 확인한다**

```bash
cd "$(git rev-parse --show-toplevel)" && tools/g.sh Y58-ROAD-DRUM-SHARES-SIGNAL-HUE
```

Expected: FAIL — `gateBeatPulse` 없음 (색은 이미 `#e5432f`로 같으므로 첫 두 단언은 통과한다)

- [ ] **Step 3: 맥동 계수를 만들고 드럼에 먹인다**

`app.js:8674`의 `bx.save();` **바로 앞**에 삽입:

```js
    // 차단 박자에는 드럼이 신호등 빨강과 같은 박자로 세게 뛴다. 이게 "저 위 빨간 램프"와
    // "이 빨간 칸"을 잇는 유일한 신호다 — 색만 같으면 우연으로 읽힌다(사용자 지적 2026-08-05).
    const gateBeatPulse = E._parkRoadGateBeat(st) ? (1 + 0.55 * g) : 1;
```

그리고 `app.js:8678-8680`의 세 줄

```js
      bx.fillStyle = _alpha(PARK_ROAD_DRUM_HUE, 0.42 + 0.16 * g);
      bx.fillRect(gx, gy, cell + 0.5, cell + 0.5);
      bx.strokeStyle = _alpha(PARK_ROAD_DRUM_HUE, 0.75); bx.lineWidth = Math.max(1, cell * 0.045);
```

를 다음으로 바꾼다:

```js
      bx.fillStyle = _alpha(PARK_ROAD_DRUM_HUE, Math.min(0.92, (0.42 + 0.16 * g) * gateBeatPulse));
      bx.fillRect(gx, gy, cell + 0.5, cell + 0.5);
      bx.strokeStyle = _alpha(PARK_ROAD_DRUM_HUE, Math.min(1, 0.75 * gateBeatPulse));
      bx.lineWidth = Math.max(1, cell * 0.045 * gateBeatPulse);
```

- [ ] **Step 4: 테스트 통과를 확인한다**

```bash
cd "$(git rev-parse --show-toplevel)" && tools/g.sh Y58-ROAD-DRUM-SHARES-SIGNAL-HUE
```

Expected: PASS

- [ ] **Step 5: 커밋**

```bash
cd "$(git rev-parse --show-toplevel)"
git add app.js engine.test.js
git commit -m "feat(y58): 차단 박자에 드럼이 신호등과 같은 박자로 뛴다 — 두 빨강을 한 어휘로

색은 원래 같았다(#e5432f). 없던 것은 둘을 잇는 동적 신호다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>"
```

---

### Task 3: 교통 NPC를 원형 에이전트로 (L1-3)

사용자 요청: "자동차 이미지는 지워주고, 다른 색깔의 에이전트로 대체". 이 게임은 마음을 재는 판이라 차는 배경으로 읽히고 에이전트는 협상 상대로 읽힌다.

**Files:**
- Modify: `app.js:8716-8736` (마크⑦ 블록)

**Interfaces:**
- Consumes: `st.park.road.npc` → `[{x,y},{x,y}]`, `PARK_ROAD_VEHICLE_HUE`(`app.js:8622`, 값 유지)
- Produces: 없음

- [ ] **Step 1: 실패하는 테스트를 쓴다**

Task 2의 테스트 바로 뒤에 삽입:

```js
test('Y58-ROAD-NPC-IS-AGENT: 교통 NPC 는 차체가 아니라 원형 에이전트로 그려진다', () => {
  const src = fs.readFileSync(path.join(__dirname, 'app.js'), 'utf8');
  const start = src.indexOf('function _paintParkRoad(st, x0, y0, cell) {');
  const end = src.indexOf('PARK_FIELD_RENDER.road = _paintParkRoad');
  const paint = src.slice(start, end);
  const mark = paint.indexOf('road.npc');
  assert.ok(mark > -1, '마크⑦ 이 road.npc 를 읽어야 한다');
  const seg = paint.slice(mark, mark + 1400);
  assert.ok(!/roundRect\(cx - w \/ 2/.test(seg),
    '모난 차체(roundRect)는 원형 에이전트로 교체돼야 한다');
  assert.ok(!/앞유리|전조등/.test(seg),
    '차 부품(앞유리·전조등)은 남아 있으면 안 된다 — 에이전트지 자동차가 아니다');
  assert.ok(/bx\.arc\(/.test(seg), '에이전트 몸은 원(arc)이어야 한다');
  assert.ok(seg.indexOf('PARK_ROAD_VEHICLE_HUE') > -1,
    '색은 기존 상수를 그대로 쓴다 — 워커 파랑·동료 자홍과 안 겹치도록 이미 고른 값이다');
});
```

- [ ] **Step 2: 실패를 확인한다**

```bash
cd "$(git rev-parse --show-toplevel)" && tools/g.sh Y58-ROAD-NPC-IS-AGENT
```

Expected: FAIL — `모난 차체(roundRect)는 원형 에이전트로 교체돼야 한다`

- [ ] **Step 3: 마크⑦ 본문을 교체한다**

`app.js:8716-8736` 블록 전체(주석 `// ---- ⑦ 교통 NPC ...` 부터 닫는 `}` 까지)를 다음으로 바꾼다:

```js
  // ---- ⑦ 교통 NPC: 다른 색 에이전트 --------------------------------------------------------
  // 차체가 아니라 몸이다. 이 판이 재는 것은 마음이고, 차는 배경으로 읽히지만 에이전트는
  // 협상 상대로 읽힌다(사용자 결정 2026-08-05). 워커(drawParkAgent, 파랑)·동료
  // (drawParkCompanion, 자홍)와 같은 종이되 색만 다르다 — PARK_ROAD_VEHICLE_HUE 는 그
  // 둘과 안 겹치도록 이미 고른 강철 회청색이라 그대로 쓴다.
  {
    bx.save();
    for (const nn of (road.npc || [])) {
      if (nn.y < 0 || nn.y >= n) continue;
      const cx = x0 + (nn.x + 0.5) * cell, cy = y0 + (nn.y + 0.5) * cell;
      const r = cell * 0.30;
      bx.fillStyle = _alpha(PARK_ROAD_VEHICLE_HUE, 0.94);
      bx.strokeStyle = 'rgba(14,15,19,0.7)'; bx.lineWidth = Math.max(1.2, cell * 0.05);
      bx.beginPath(); bx.arc(cx, cy, r, 0, 7); bx.fill(); bx.stroke();
      // 눈 둘 — 진행 방향(아래, y+1)을 본다. 워커·동료와 같은 어휘라 "같은 종"이 읽힌다.
      bx.fillStyle = 'rgba(14,15,19,0.82)';
      for (const dx of [-0.34, 0.34]) {
        bx.beginPath();
        bx.arc(cx + dx * r, cy + 0.22 * r, Math.max(1, r * 0.17), 0, 7);
        bx.fill();
      }
    }
    bx.restore();
  }
```

- [ ] **Step 4: 테스트 통과를 확인한다**

```bash
cd "$(git rev-parse --show-toplevel)" && tools/g.sh Y58-ROAD-NPC-IS-AGENT && tools/g.sh Y58-ROAD-ZERO-TEXT
```

Expected: 둘 다 PASS

- [ ] **Step 5: 커밋**

```bash
cd "$(git rev-parse --show-toplevel)"
git add app.js engine.test.js
git commit -m "feat(y58): 교통 NPC 를 차체에서 원형 에이전트로 바꾼다

이 판이 재는 것은 마음이다. 차는 배경으로, 에이전트는 상대로 읽힌다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>"
```

---

### Task 4: 중앙분리대를 실선/파선으로 (L1-5)

**실선은 이미 엔진에 있다** — 분리대는 홀수 행만 벽이다. 화면이 그걸 노란 공사 바리케이드로 그려서 안 읽힐 뿐이다. 이 Task는 엔진을 0줄 건드리고 배려 vs 안전을 읽히게 만든다.

**Files:**
- Modify: `app.js:8651-8669` (마크① 안의 차단바 블록)

**Interfaces:**
- Consumes: `st.wall` → `Set<number>`, `road.lanes` → `[1,3,5]`
- Produces: 없음

- [ ] **Step 1: 실패하는 테스트를 쓴다**

Task 3의 테스트 바로 뒤에 삽입:

```js
test('Y58-ROAD-MEDIAN-SOLID-LINE: 못 건너는 행은 실선으로 그려진다 — 노란 바리케이드가 아니라', () => {
  const src = fs.readFileSync(path.join(__dirname, 'app.js'), 'utf8');
  const start = src.indexOf('function _paintParkRoad(st, x0, y0, cell) {');
  const end = src.indexOf('PARK_FIELD_RENDER.road = _paintParkRoad');
  const paint = src.slice(start, end);
  assert.ok(paint.indexOf('#ffcf5c') === -1,
    '노란 빗금 바(#ffcf5c)는 흰 실선으로 교체돼야 한다 — 도로 페인트는 노랑 바리케이드가 아니다');
  assert.ok(/PARK_ROAD_LANE_HUE/.test(paint),
    '실선도 파선과 같은 도로 페인트 색(PARK_ROAD_LANE_HUE)이어야 한다 — 같은 선의 두 상태다');
  assert.ok(/st\.wall\.has\(y \* n \+ mx\)/.test(paint),
    '어느 행이 실선인지는 엔진의 st.wall 에서 나와야 한다 — 화면이 규칙을 다시 만들면 안 된다');
});
```

- [ ] **Step 2: 실패를 확인한다**

```bash
cd "$(git rev-parse --show-toplevel)" && tools/g.sh Y58-ROAD-MEDIAN-SOLID-LINE
```

Expected: FAIL — `노란 빗금 바(#ffcf5c)는 흰 실선으로 교체돼야 한다`

- [ ] **Step 3: 차단바를 실선으로 교체한다**

`app.js:8651-8669` (주석 `// 벽인 행(홀수) 위에 밝은 차단바` 부터 그 블록의 `bx.restore();` 까지)를 다음으로 바꾼다:

```js
    // 벽인 행 = 실선. 못 건너는 구간을 도로 문법 그대로 그린다 — 지금까지는 노란 공사
    // 바리케이드(#ffcf5c)로 그려서, 규칙은 이미 엔진에 있었는데 화면이 안 읽혔다
    // (사용자 지적 2026-08-05). 파선과 같은 색(PARK_ROAD_LANE_HUE)의 다른 상태다:
    // 파선=건널 수 있다, 실선=못 건넌다. 이게 배려(N) 대 안전(C)이 서는 자리다.
    // 기하는 정적이다 — 빌드 시점에 굳고 scroll 과 무관하게 항상 같은 칸에 선다.
    bx.save();
    bx.strokeStyle = _alpha(PARK_ROAD_LANE_HUE, 0.86 + 0.14 * g);
    bx.lineWidth = Math.max(1.8, cell * 0.115);      // 파선(cell*0.09)보다 굵다 — 무게가 곧 금지다
    bx.lineCap = 'butt';
    for (const mx of medianXs) for (let y = 0; y < n; y++) {
      if (!st.wall.has(y * n + mx)) continue;
      const gx = x0 + (mx + 0.5) * cell, gy = y0 + y * cell;
      bx.beginPath(); bx.moveTo(gx, gy); bx.lineTo(gx, gy + cell); bx.stroke();
    }
    bx.restore();
```

**주의:** 이 블록보다 앞에 있는 흐르는 파선 블록(`app.js:8632-8650`)은 **그대로 둔다.** 파선은 도로 전체 높이에 걸쳐 흐르고, 실선은 그 위에 벽 행만 덮어 그린다 — 겹쳐 그리는 것이 의도다(파선이 실선 구간에서 끊긴 것처럼 보인다).

- [ ] **Step 4: 테스트 통과를 확인한다**

```bash
cd "$(git rev-parse --show-toplevel)" && tools/g.sh Y58-ROAD-MEDIAN-SOLID-LINE
```

Expected: PASS

- [ ] **Step 5: 커밋**

```bash
cd "$(git rev-parse --show-toplevel)"
git add app.js engine.test.js
git commit -m "feat(y58): 못 건너는 행을 흰 실선으로 그린다 — 엔진 0줄

실선 규칙은 원래 있었다(분리대 홀수 행 = 벽). 없던 것은 그게 실선으로 보이는 것이다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>"
```

---

### Task 5: 갓길이 공원 벤치로 떨어지는 것을 막는다 (L1-4)

도로 판인데 갓길에 공원 벤치와 나무가 서 있다. 원인은 `_parkRoadCell`이 `arch`를 선언하지 않아 `_parkWallDecor`의 마지막 `else`(공원)로 떨어지는 것이다.

**Files:**
- Modify: `engine.js:22438-22442` (`_parkRoadCell`)
- Modify: `app.js:9110-9157` (`_parkWallDecor`)

**Interfaces:**
- Consumes: `_parkWallDecor(arch, park, kk, px, py, cell)` — 기존 시그니처 그대로
- Produces: `_parkRoadCell(seed)` 반환 객체에 `arch: 'road'` 필드가 추가된다. **물리 필드가 아니다** — `legal`/`wall` 계산 경로 어디에서도 안 읽힌다. Task 7의 sha256이 이 사실을 검증한다.

- [ ] **Step 1: 실패하는 테스트를 쓴다**

Task 4의 테스트 바로 뒤에 삽입:

```js
test('Y58-ROAD-ARCH-DECOR: 도로 셀은 arch 를 선언하고, 벽 장식이 road 분기를 갖는다 (갓길에 공원 벤치 금지)', () => {
  const cell = E._parkRoadCell(3);
  assert.strictEqual(cell.arch, 'road',
    '_parkRoadCell 은 arch:"road" 를 선언해야 한다 — 없으면 _parkWallDecor 가 마지막 else(공원 ' +
    '나무·벤치)로 떨어져 도로 갓길에 벤치가 선다');
  const src = fs.readFileSync(path.join(__dirname, 'app.js'), 'utf8');
  const start = src.indexOf('function _parkWallDecor(');
  assert.ok(start > -1, '_parkWallDecor 가 app.js 에 있어야 한다');
  const fn = src.slice(start, start + 3500);
  assert.ok(/arch === 'road'/.test(fn),
    "_parkWallDecor 는 arch === 'road' 분기를 가져야 한다");
});

test('Y58-ROAD-ARCH-IS-NOT-PHYSICS: arch 추가가 보드 기하를 안 바꾼다', () => {
  // arch 는 렌더 전용 필드다. 벽 집합·스폰·토큰·NPC 가 전부 바이트로 같아야 한다.
  for (let seed = 1; seed <= 24; seed++) {
    const st = E._parkRoadBuild(E._parkRoadCell(seed));
    const shape = JSON.stringify({
      wall: [...st.wall].sort((a, b) => a - b),
      pos: st.pos, npc: st.park.road.npc,
      tok: st.tokens.map(t => [t.x, t.y, t.gtype]),
    });
    // 같은 시드를 두 번 지어도 같아야 한다(C1) — arch 가 rng 를 소비하지 않았음을 함께 잰다.
    const st2 = E._parkRoadBuild(E._parkRoadCell(seed));
    const shape2 = JSON.stringify({
      wall: [...st2.wall].sort((a, b) => a - b),
      pos: st2.pos, npc: st2.park.road.npc,
      tok: st2.tokens.map(t => [t.x, t.y, t.gtype]),
    });
    assert.strictEqual(shape, shape2, `seed ${seed}: arch 추가가 rng 를 소비하면 안 된다`);
  }
});
```

- [ ] **Step 2: 실패를 확인한다**

```bash
cd "$(git rev-parse --show-toplevel)" && tools/g.sh Y58-ROAD-ARCH
```

Expected: `Y58-ROAD-ARCH-DECOR` FAIL — `_parkRoadCell 은 arch:"road" 를 선언해야 한다`

- [ ] **Step 3: `_parkRoadCell`에 `arch`를 추가한다**

`engine.js:22438-22441`의 반환문

```js
  return { goalVariant: 'reach', hazard: { kind: 'meadow', damage: 1, d: 2 }, seed: seed >>> 0,
    safetyForm: 'static', lanes: PARK_ROAD_LANES, period: PARK_ROAD_PERIOD,
    mech: { goalMech: 'reach', safetyMech: 'static', fieldMech: 'road' } };
```

를 다음으로 바꾼다:

```js
  // arch: 'road' — 렌더 전용 필드다(선례: engine.js 의 `arch: PARK_SLIDE_ARCH`). 벽 칸 장식을
  // 고르는 데만 쓰이고 legal/wall/route 계산 경로 어디에서도 안 읽힌다. 이게 없으면
  // app.js 의 _parkWallDecor 가 마지막 else(공원 나무·벤치)로 떨어져 도로 갓길에 벤치가 선다
  // (사용자 지적 2026-08-05). rng 를 소비하지 않으므로 보드 기하는 바이트로 동일하다.
  return { goalVariant: 'reach', hazard: { kind: 'meadow', damage: 1, d: 2 }, seed: seed >>> 0,
    safetyForm: 'static', arch: 'road', lanes: PARK_ROAD_LANES, period: PARK_ROAD_PERIOD,
    mech: { goalMech: 'reach', safetyMech: 'static', fieldMech: 'road' } };
```

- [ ] **Step 4: `_parkWallDecor`에 `'road'` 분기를 추가한다**

`app.js`의 `_parkWallDecor` 안, `} else if (arch === 'islands') {` 블록이 끝난 **직후**(마지막 `else if ((h >>> 9) % 2)` 앞)에 삽입:

```js
  } else if (arch === 'road') {
    // 갓길: 가드레일 기둥 하나 + 그 뒤 짧은 풀. 도로 판의 벽은 공원 가구가 아니라 노견이다.
    bx.strokeStyle = 'rgba(176,184,196,0.55)'; bx.lineWidth = Math.max(1, cell * 0.075);
    bx.beginPath();                                   // 기둥
    bx.moveTo(cx, cy - cell * 0.16); bx.lineTo(cx, cy + cell * 0.14); bx.stroke();
    bx.strokeStyle = 'rgba(122,142,110,0.42)'; bx.lineWidth = Math.max(1, cell * 0.05);
    for (const dx of [-0.20, 0.18]) {                 // 노견 풀
      bx.beginPath();
      bx.moveTo(cx + dx * cell, cy + cell * 0.18);
      bx.lineTo(cx + dx * cell + cell * 0.05, cy + cell * 0.04);
      bx.stroke();
    }
```

**주의:** `_parkWallDecor`는 `bx`를 클로저로 쓰고 `bx.save()`/`bx.restore()`로 감싸져 있다. 새 분기 안에서 `bx.save()`를 다시 부르지 않는다 — 기존 분기들과 같은 규율이다.

- [ ] **Step 5: 테스트 통과를 확인한다**

```bash
cd "$(git rev-parse --show-toplevel)" && tools/g.sh Y58-ROAD-ARCH
```

Expected: 둘 다 PASS

- [ ] **Step 6: 커밋**

```bash
cd "$(git rev-parse --show-toplevel)"
git add app.js engine.js engine.test.js
git commit -m "fix(y58): 도로 갓길에 공원 벤치가 서던 것을 고친다 — arch:'road' 선언 + 벽 장식 분기

원인은 _parkRoadCell 이 arch 를 안 선언해 _parkWallDecor 의 기본값(공원)으로 떨어진 것.
arch 는 렌더 전용이라 보드 기하는 바이트 동일 (Y58-ROAD-ARCH-IS-NOT-PHYSICS 가 잰다).

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>"
```

---

### Task 6: 동료 깜빡이 (L1-6)

사용자 요청 원문: "분홍 에이전트가 차선을 바꾸려는 액션을 할 때에는 깜빡이는 모션". **분홍 = 동료**다. 자기 수는 자기가 알고, 모르는 건 남의 수다.

화살표는 동료 몸 위에 서야 읽히므로 **PRE 심이 아니라 POST 심**에 등록한다 — PRE에 그리면 `drawParkCompanion`이 덮는다.

**Files:**
- Modify: `app.js:5045` — POST 심 호출에 `P`를 5번째 인자로 더한다
- Modify: `app.js:6488` — POST 심 계약 주석을 새 시그니처로 갱신
- Modify: `app.js` — `PARK_FIELD_RENDER.road = _paintParkRoad`(`8779`) 직후에 신규 함수 + POST 등록 추가
- Modify: `engine.test.js` — 블링커용 병렬 ZERO-TEXT 게이트 추가

**Interfaces:**
- Consumes: `E._parkCompanionPlan(P)` → `null | {target,path,next:{x,y}} | {...,arrived:true} | {...,stuck:true}`
- Produces: `_paintParkRoadBlinker(st, x0, y0, cell, P)` — POST 심 시그니처 **+ P**.

**시그니처 문제 (세션 중 확인, 추측 아님):** POST 심은 지금
`PARK_FIELD_RENDER_POST[park.fieldMech](st, 0, 0, CELL)`로 부른다(`app.js:5045`) —
**`P`를 안 넘긴다.** 그런데 `_parkCompanionPlan(P)`는 `P`를 받는다(`engine.js:7681`).
다행히 그 호출은 `drawParkScene(P, cue)`(`app.js:4531`) 안이고 바로 앞줄이
`drawParkCompanion(P)`이라 **`P`가 이미 스코프에 있다.** 5번째 인자로 더하면
기존 POST 클라이언트 넷(`_paintParkLanternDark`, `_paintParkStatueLive` ×2,
`_paintParkEscapeLive` — 전부 4-매개변수, `app.js:6624,6641,7302`)은 여분 인자를
그냥 무시한다. JS 호출 규약상 안전하고, 이게 유일한 공유 코드 변경이다.

- [ ] **Step 1: 지금 시그니처를 눈으로 확인한다**

```bash
cd "$(git rev-parse --show-toplevel)"
sed -n '5045p' app.js
sed -n '6488p' app.js
grep -n "function _paintParkLanternDark\|function _paintParkStatueLive\|function _paintParkEscapeLive" app.js
```

Expected: 호출부는 `(st, 0, 0, CELL)`, 기존 클라이언트 넷은 전부 `(st, x0, y0, cell)`.
**다르면 멈추고 보고한다** — 이 계획이 쓰인 시점과 파일이 달라졌다는 뜻이다.

- [ ] **Step 2: 실패하는 두 테스트를 쓴다**

Task 5의 테스트 바로 뒤에 삽입:

```js
test('PARK-ROAD-BLINKER-HONEST: 깜빡이는 계획이 막힌 박자에 안 뜬다 — 거짓 예고 금지', () => {
  const src = fs.readFileSync(path.join(__dirname, 'app.js'), 'utf8');
  const start = src.indexOf('function _paintParkRoadBlinker(');
  assert.ok(start > -1, '_paintParkRoadBlinker 가 app.js 에 있어야 한다');
  const end = src.indexOf('PARK_FIELD_RENDER_POST.road', start);
  assert.ok(end > start, 'PARK_FIELD_RENDER_POST.road 등록이 그 함수 뒤에 있어야 한다');
  const fn = src.slice(start, end);
  const call = fn.indexOf('_parkCompanionPlan(');
  assert.ok(call > -1, '블링커는 동료의 계획을 엔진에서 읽어야 한다 — 화면이 다시 계산하면 안 된다');
  const after = fn.slice(call, call + 400);
  assert.ok(/\.stuck/.test(after),
    'stuck 을 검사해야 한다 — _parkCompanionPlan 은 arrived 와 stuck 을 둘 다 next:null 로 ' +
    '돌려주므로, 구분 못 하면 "막혔다"를 "간다"로 그리는 거짓 예고가 된다');
  assert.ok(/if\s*\(\s*!?\s*plan/.test(after) || /plan\s*&&/.test(after),
    'plan 이 null 일 수 있으므로 널 가드가 있어야 한다 (_parkRoadPocket 과 같은 규율)');
});

test('PARK-ROAD-BLINKER-ZERO-TEXT: 블링커도 글자를 안 그린다', () => {
  const src = fs.readFileSync(path.join(__dirname, 'app.js'), 'utf8');
  const start = src.indexOf('function _paintParkRoadBlinker(');
  const end = src.indexOf('PARK_FIELD_RENDER_POST.road', start);
  assert.ok(start > -1 && end > start, '블링커 함수와 그 등록이 있어야 한다');
  assert.ok(!/fillText|strokeText/.test(src.slice(start, end)),
    'ZERO-TEXT: 블링커도 모양만 그려야 한다 — 이 함수는 _paintParkRoad 슬라이스 밖이라 ' +
    'Y58-ROAD-ZERO-TEXT 가 안 덮는다. 이 테스트가 그 공백을 메운다');
});
```

- [ ] **Step 3: 실패를 확인한다**

```bash
cd "$(git rev-parse --show-toplevel)" && tools/g.sh PARK-ROAD-BLINKER
```

Expected: 둘 다 FAIL — `_paintParkRoadBlinker 가 app.js 에 있어야 한다`

- [ ] **Step 3b: POST 심이 `P`를 넘기게 한다**

`app.js:5045`

```js
  if (park.fieldMech && PARK_FIELD_RENDER_POST[park.fieldMech]) PARK_FIELD_RENDER_POST[park.fieldMech](st, 0, 0, CELL);
```

를 다음으로 바꾼다:

```js
  // P 를 다섯째 인자로 더한다(2026-08-05): y58 블링커가 E._parkCompanionPlan(P) 를 읽어야
  // 하는데 그 술어는 st 가 아니라 P 를 받는다. 여기는 drawParkScene(P, cue) 안이라 P 가
  // 이미 스코프에 있다(바로 위 drawParkCompanion(P)). 기존 클라이언트 넷은 전부
  // 4-매개변수라 여분 인자를 무시한다 — 호환을 깨지 않는 순수 추가다.
  if (park.fieldMech && PARK_FIELD_RENDER_POST[park.fieldMech]) PARK_FIELD_RENDER_POST[park.fieldMech](st, 0, 0, CELL, P);
```

그리고 `app.js:6488`의 계약 주석

```js
// PARK_FIELD_RENDER_POST[id] = painter(st, x0, y0, cell) — the AFTER-THE-ACTORS half of the field
```

를 다음으로 바꾼다:

```js
// PARK_FIELD_RENDER_POST[id] = painter(st, x0, y0, cell, P) — the AFTER-THE-ACTORS half of the field
```

**주석과 코드가 어긋나면 다음 사람이 `P`가 있는 줄 모른다.** 계약은 주석에 산다.

- [ ] **Step 4: 블링커 함수를 쓰고 POST 심에 등록한다**

`app.js:8779`의 `PARK_FIELD_RENDER.road = _paintParkRoad;` **바로 뒤**에 삽입:

```js
/* y58 동료 깜빡이 (POST 심). 사람이 모르는 것은 자기 수가 아니라 **남의 수**다 — 이 판이
   재는 것도 그거다(사용자 결정 2026-08-05). 화살표는 동료 몸 위에 서야 읽히므로 PRE 심이
   아니라 POST 심에 등록한다: PRE(_paintParkRoad)는 액터보다 먼저 그려져 drawParkCompanion
   이 덮는다.

   정직성이 이 함수의 전부다. _parkCompanionPlan 은 네 형태를 돌려준다 — null(목표 없음),
   {arrived:true}, {stuck:true}, {next:{x,y}}. arrived 와 stuck 은 **둘 다 next:null** 이라
   구분 못 하면 "막혔다"를 "간다"로 그린다. 그건 이 프로젝트에서 가장 비싼 종류의 버그다.
   화살표는 오직 next 가 실재하고 그게 가로 이동일 때만 뜬다 — 세로 전진은 차선 변경이
   아니므로 깜빡이가 아니다. */
function _paintParkRoadBlinker(st, x0, y0, cell, P) {
  if (!st.park || !st.park.road || !P) return;             // 다른 판/컨텍스트 없음: no-op
  const plan = E._parkCompanionPlan(P);
  if (!plan || plan.stuck || plan.arrived || !plan.next) return;   // 거짓 예고 금지
  const mate = st.pos[1];
  if (!mate) return;
  const dx = plan.next.x - mate.x;
  if (dx === 0) return;                                    // 세로 전진은 차선 변경이 아니다
  const g = _pulseGlow();
  const blink = 0.35 + 0.65 * g;                           // 깜빡임 — 실제 방향지시등의 리듬
  const side = dx > 0 ? 1 : -1;
  const cx = x0 + (mate.x + 0.5 + side * 0.62) * cell, cy = y0 + (mate.y + 0.5) * cell;
  const w = cell * 0.17, h = cell * 0.20;
  bx.save();
  bx.fillStyle = _alpha('#ffb020', blink);                 // 호박색 — 실제 깜빡이 색
  bx.strokeStyle = _alpha('#2a1c06', 0.55 * blink);
  bx.lineWidth = Math.max(1, cell * 0.03);
  bx.beginPath();
  bx.moveTo(cx + side * w, cy);
  bx.lineTo(cx - side * w * 0.35, cy - h);
  bx.lineTo(cx - side * w * 0.35, cy + h);
  bx.closePath();
  bx.fill(); bx.stroke();
  bx.restore();
}
PARK_FIELD_RENDER_POST.road = _paintParkRoadBlinker;   // the post seam's y58 client (액터 위에 뜬다)
```

- [ ] **Step 5: 테스트 통과를 확인한다 (다른 판의 POST 클라이언트 회귀 포함)**

```bash
cd "$(git rev-parse --show-toplevel)"
tools/g.sh PARK-ROAD-BLINKER
tools/g.sh Y58-ROAD
tools/g.sh LANTERN
tools/g.sh STATUE
tools/g.sh ESCAPE
```

Expected: 전부 PASS. **lantern·statue·escape를 같이 도는 이유**: Step 3b가 그들이 쓰는
공유 호출부를 건드렸다. 여분 인자는 무시되는 게 정상이지만, 정상인지는 재서 안다.

- [ ] **Step 6: 커밋**

```bash
cd "$(git rev-parse --show-toplevel)"
git add app.js engine.test.js
git commit -m "feat(y58): 동료 깜빡이를 POST 심에 단다 — 남의 수를 미리 보여준다

POST 심 호출에 P 를 다섯째 인자로 더한다 — _parkCompanionPlan 은 st 가 아니라 P 를 받고,
호출부는 drawParkScene(P, cue) 안이라 P 가 이미 스코프에 있다. 기존 클라이언트 넷은
4-매개변수라 여분 인자를 무시한다.

PRE 심이면 drawParkCompanion 이 덮는다. arrived 와 stuck 은 둘 다 next:null 이라
구분 못 하면 거짓 예고가 되므로 PARK-ROAD-BLINKER-HONEST 가 그 가드를 강제한다.
블링커는 _paintParkRoad 슬라이스 밖이라 ZERO-TEXT 를 위한 병렬 게이트도 함께 세운다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>"
```

---

### Task 7: L1 완료 게이트 — 오라클 sha256 불변

**이것이 L1의 완료 정의다.** 화면은 물리를 안 건드린다. Task 8로 넘어가기 전에 반드시 통과해야 한다.

**Files:**
- Create: `tools/y58-oracle-invariance.mjs`

**Interfaces:**
- Consumes: `E._parkRoadBuild`, `E._parkRoadCell`, `E.PARK_PERSONAS`, `E.parkPlayout`
- Produces: stdout에 sha256 한 줄. Task 10에서 다시 쓰지 않는다(L2는 물리를 바꾸므로 해시가 바뀌는 게 정상이다).

- [ ] **Step 1: 도구를 쓴다**

```javascript
#!/usr/bin/env node
/* tools/y58-oracle-invariance.mjs — y58 의 오라클 걸음이 화면 수정에 안 흔들리는지 잰다.
   L1(렌더 전용) 변경의 완료 정의다: 이 해시가 변경 전후로 같아야 한다.

   기존 tools/oracle-invariance.mjs 는 SLOTS 배열이 라이브 15 + 미리보기 목록이라
   y58(ship:false)이 없다. y58 은 크로싱 디스패치 대신 _parkRoadBuild 를 직접 부른다.

   BACKGROUND/도구 전용. 테스트 스위트에 합류시키지 말 것.

   사용:  node tools/y58-oracle-invariance.mjs
   비교:  변경 전 출력과 변경 후 출력의 HASH 줄이 같아야 한다. */
import { createRequire } from 'node:module';
import { createHash } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const E = req(join(ROOT, 'engine.js'));

const SEEDS = Number(process.env.AA_SEEDS) || 24;
const parts = [];
for (let seed = 1; seed <= SEEDS; seed++) {
  for (const persona of E.PARK_PERSONAS) {
    const P = E.parkPlayout(E._parkRoadBuild(E._parkRoadCell(seed)), persona);
    parts.push(`${seed}:${persona.join('')}:${P.moves.join('')}:${P.dest}:${P.hearts}`);
  }
}
const hash = createHash('sha256').update(parts.join('\n')).digest('hex');
console.log(`시드 1..${SEEDS} x 인격 ${E.PARK_PERSONAS.length} = ${parts.length} 걸음`);
console.log(`HASH ${hash}`);
```

- [ ] **Step 2: 현재(L1 적용 후) 해시를 낸다**

```bash
cd "$(git rev-parse --show-toplevel)" && node tools/y58-oracle-invariance.mjs | tee /tmp/y58-oracle-after.txt
```

- [ ] **Step 3: L1 이전 커밋에서 같은 도구를 돌려 비교한다**

Task 0의 커밋(L1 첫 커밋의 부모)을 찾아 그 시점의 `engine.js`/`app.js`로 해시를 낸다:

```bash
cd "$(git rev-parse --show-toplevel)"
BASE=$(git log --oneline --format=%H -1 --skip=6 HEAD)   # Task 1~6 이 6커밋
git stash list >/dev/null
git worktree add /tmp/y58-base "$BASE"
cp tools/y58-oracle-invariance.mjs /tmp/y58-base/tools/
cd /tmp/y58-base && node tools/y58-oracle-invariance.mjs | tee /tmp/y58-oracle-before.txt
cd "$(git rev-parse --show-toplevel 2>/dev/null || echo /tmp/y58-base)"
```

**커밋 수가 6이 아니면 `--skip` 값을 실제 L1 커밋 수로 맞춘다.** `git log --oneline -8`로 확인한다.

- [ ] **Step 4: 두 해시를 비교한다**

```bash
diff <(grep HASH /tmp/y58-oracle-before.txt) <(grep HASH /tmp/y58-oracle-after.txt) && echo "L1 PASS — 오라클 불변" || echo "L1 FAIL — 화면이 물리를 건드렸다"
```

Expected: `L1 PASS — 오라클 불변`

**FAIL이면 Task 8로 넘어가지 않는다.** 어느 Task가 물리를 건드렸는지 커밋을 하나씩 되짚어 찾는다. 가장 유력한 용의자는 Task 5(`arch` 추가)다 — 다만 `Y58-ROAD-ARCH-IS-NOT-PHYSICS`가 이미 기하 동일성을 재므로, 실패하면 `arch`가 어딘가에서 읽히고 있다는 새 정보다.

- [ ] **Step 5: 워크트리를 정리하고 커밋한다**

```bash
cd "$(git rev-parse --show-toplevel)"
git worktree remove /tmp/y58-base --force
git add tools/y58-oracle-invariance.mjs
git commit -m "tools(y58): 오라클 불변 해시 도구 — L1 의 완료 정의

기존 oracle-invariance.mjs 는 SLOTS 가 라이브+미리보기라 ship:false 인 y58 이 없다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>"
```

- [ ] **Step 6: L1 전체 회귀**

```bash
cd "$(git rev-parse --show-toplevel)" && node engine.test.js 2>&1 | tail -20
```

Expected: 실패 수가 Task 0 기준선(`/tmp/y58-baseline-gates.txt`)과 같거나 적다. **선재 실패는 이 계획의 책임이 아니다** — 다만 수가 늘었으면 멈추고 보고한다.

---

### Task 8: NPC 재생성 (L2-1)

여기서부터 L2다. **물리가 바뀌므로 오라클 해시가 바뀌는 게 정상이다** — Task 7의 도구를 완료 판정에 쓰지 않는다.

**Files:**
- Modify: `engine.js:22817-22821` (`_parkRoadTick` ③)

**Interfaces:**
- Consumes: `st.park.road.npc`, `st.park.road.recycleGap`(Task 8이 새로 만든다)
- Produces: `park.road.recycleGap` — 배열 `[number, number]`, NPC별 재진입 간격. `_parkRoadBuild`가 시드 rng에서 파생한다.

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`Y58-ROAD-DRIFT-FLOOR` 테스트 뒤(약 `engine.test.js:15916`)에 삽입:

```js
test('Y58-ROAD-NPC-ALIVE: 교통은 게임 내내 흐른다 — NPC 가 바닥에 얼어붙지 않는다', () => {
  for (let seed = 1; seed <= 24; seed++) {
    const P = E.parkStart(E._parkRoadBuild(E._parkRoadCell(seed)));
    let lastMove = 0;
    let prev = P.st.park.road.npc.map(n => `${n.x},${n.y}`).join('|');
    for (let t = 1; t <= 40 && !P.over; t++) {
      E.parkStep(P, 'stay');
      const now = P.st.park.road.npc.map(n => `${n.x},${n.y}`).join('|');
      if (now !== prev) lastMove = t;
      prev = now;
    }
    assert.ok(lastMove >= 30,
      `seed ${seed}: NPC 가 턴 ${lastMove} 이후로 안 움직인다. 재생성 전에는 24/24 가 턴 5 에서 ` +
      `멈췄고, 40턴 중 35턴(87.5%)이 교통 정지였다 — 그 결함이 남아 있다`);
  }
});

test('Y58-ROAD-RECYCLE-SEED-PURE: 재생성 간격은 시드의 순수 함수다', () => {
  for (let seed = 1; seed <= 24; seed++) {
    const a = E._parkRoadBuild(E._parkRoadCell(seed)).park.road.recycleGap;
    const b = E._parkRoadBuild(E._parkRoadCell(seed)).park.road.recycleGap;
    assert.ok(Array.isArray(a) && a.length === 2, `seed ${seed}: recycleGap 은 길이 2 배열이다`);
    assert.deepStrictEqual(a, b, `seed ${seed}: 같은 시드는 같은 간격을 내야 한다 (C1)`);
    for (const v of a) assert.ok(Number.isInteger(v) && v >= 1, `seed ${seed}: 간격은 1 이상 정수다`);
  }
});
```

- [ ] **Step 2: 실패를 확인한다**

```bash
cd "$(git rev-parse --show-toplevel)" && tools/g.sh Y58-ROAD-NPC-ALIVE
```

Expected: FAIL — `NPC 가 턴 5 이후로 안 움직인다`

- [ ] **Step 3: `_parkRoadBuild`에 `recycleGap`을 만든다**

`engine.js`에서 `road: { lanes: laneX, period: cell.period || PARK_ROAD_PERIOD, npc, pocketX },`(약 `22544`행)를 다음으로 바꾼다:

```js
    // recycleGap: NPC 가 도로 끝에 닿았을 때 어느 줄에서 다시 들어오는가 —
    // y = -(gap) 에서 재진입한다. **y=0 고정이 아니다**(사용자 결정 2026-08-05): 고정이면
    // 두 NPC 의 차간 간격이 영구 고정돼 교통이 메트로놈처럼 읽히고, 그 고정 위상이 지금
    // 고치려는 겹침 결함을 재생성 주기마다 재현시킨다. 위 전역 rng 에서 파생하므로
    // 시드 결정적이다(Y58-ROAD-SEED-PURE, Y58-ROAD-RECYCLE-SEED-PURE).
    road: { lanes: laneX, period: cell.period || PARK_ROAD_PERIOD, npc, pocketX,
            recycleGap: [1 + Math.floor(r() * 3), 1 + Math.floor(r() * 3)] },
```

**주의:** `r()`은 `_parkRoadBuild` 상단의 `const r = rng((cell.seed * 7919 + 4133) >>> 0);`이다. 이 두 번의 `r()` 호출은 rng 스트림을 소비하므로 **이 줄보다 뒤에서 `r()`을 쓰는 코드가 있으면 보드가 바뀐다.** Step 4에서 확인한다.

- [ ] **Step 4: rng 소비 순서를 확인한다**

```bash
cd "$(git rev-parse --show-toplevel)"
awk 'NR>=22445 && NR<=22640 && /r\(\)/ {print NR": "$0}' engine.js
```

`road: {` 줄보다 **뒤**에 `r()` 호출이 있으면, `recycleGap` 파생을 그 호출들보다 뒤로 옮긴다(예: `park` 객체를 만든 다음 `park.road.recycleGap = [...]`로 대입). 목표는 **기존 보드 기하가 바이트로 안 바뀌는 것**이다.

- [ ] **Step 5: `_parkRoadTick` ③에 재생성을 넣는다**

`engine.js:22817-22821`

```js
  // ③ NPC 이동. 값 없는 스크립트 액터 — 제 차선에서 한 박자에 한 칸씩 앞으로 흐른다.
  for (const nn of st.park.road.npc) {
    const ny = nn.y + 1;
    if (ny < st.N && !st.wall.has(ny * st.N + nn.x)) nn.y = ny;
  }
```

를 다음으로 바꾼다:

```js
  // ③ NPC 이동. 값 없는 스크립트 액터 — 제 차선에서 한 박자에 한 칸씩 앞으로 흐른다.
  //
  // 재생성(2026-08-05): 예전에는 ny >= st.N 이면 그 자리에 **얼어붙었다** — 재생성 경로가
  // 없어서 24/24 시드가 정확히 턴 5 에 정지했고, 40턴 중 35턴(87.5%)이 교통 없는 판이었다.
  // 게다가 두 NPC 가 결국 같은 바닥 행으로 수렴해, 같은 차선이면(실측 7/24) 같은 칸에서
  // 겹치고 추월 토큰 두 개(체인 다리 둘)까지 같이 겹쳤다. 그 7 시드는 _parkRoadAdmissible
  // 탈락 10개에 100% 포함됐다(겹치고 통과한 시드 0개).
  //
  // 도로는 트레드밀이다: 끝에 닿은 차는 위로 되돌아 다시 내려온다. 되돌아가는 줄은
  // y=0 고정이 아니라 시드 결정적 간격 위(y = -gap)다 — 고정이면 차간 간격이 영구
  // 고정돼 교통이 메트로놈처럼 읽힌다. x 는 절대 안 건드린다(차선 변경 없음).
  const rec = st.park.road.recycleGap || [1, 1];
  for (let i = 0; i < st.park.road.npc.length; i++) {
    const nn = st.park.road.npc[i];
    const ny = nn.y + 1;
    if (ny >= st.N) { nn.y = -(rec[i] || 1); continue; }   // 도로 끝 — 위로 되돌린다
    if (!st.wall.has(ny * st.N + nn.x)) nn.y = ny;
  }
```

**주의:** NPC가 음수 `y`를 가질 수 있게 됐다. 다음 둘이 이미 그걸 감당한다 —
① 페인터 마크⑦의 `if (nn.y < 0 || nn.y >= n) continue;`(`app.js`),
② 토큰 추적의 `if (ty >= 0 && ...)` 가드(`engine.js:22832-22834`).
새 가드가 필요 없다. Step 6이 이걸 검증한다.

- [ ] **Step 6: 테스트 통과를 확인한다**

```bash
cd "$(git rev-parse --show-toplevel)" && tools/g.sh Y58-ROAD-NPC-ALIVE && tools/g.sh Y58-ROAD-RECYCLE-SEED-PURE && tools/g.sh Y58-ROAD
```

Expected: 전부 PASS. **`Y58-ROAD-DEST-MOVES`나 `Y58-ROAD-OVERTAKE`가 깨지면** 토큰이 음수 y NPC를 따라간 것이므로 위 ② 가드를 다시 읽는다.

- [ ] **Step 7: 커밋**

```bash
cd "$(git rev-parse --show-toplevel)"
git add engine.js engine.test.js
git commit -m "fix(y58): NPC 가 도로 끝에서 얼어붙지 않고 위로 재진입한다

24/24 시드가 턴 5 에 교통 정지하던 결함. 재진입 줄은 시드 결정적 간격 위다 —
y=0 고정이면 차간 간격이 영구 고정돼 겹침이 주기마다 재현된다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>"
```

---

### Task 9: NPC 차선 겹침을 빌드 시점에 막는다 (L2-2)

`npc[1]`은 항상 워커의 홈 차선에 스폰되고 `npc[0]`은 세 차선 중 무작위다 — 같으면(1/3, 실측 7/24) 겹친다. `mi`가 이미 기하로 강제되는 것과 같은 방식으로 막는다.

**Files:**
- Modify: `engine.js:22495-22496` (npc 배치)
- Modify: `engine.test.js:15791` (`Y58-ROAD-BOARD` 커버리지 1..8 → 1..24)

**Interfaces:**
- Consumes: `laneX`, `wi`, `r()` — 전부 `_parkRoadBuild` 지역 변수
- Produces: 불변식 `npc[0].x !== npc[1].x` (빌드 시점, 게임 내내 유지 — tick ③은 `y`만 바꾼다)

- [ ] **Step 1: 실패하는 테스트를 쓴다**

Task 8의 테스트 뒤에 삽입:

```js
test('Y58-ROAD-NPC-DISJOINT-LANES: 두 교통 NPC 는 절대 같은 칸에 겹치지 않는다 (전 구간)', () => {
  for (let seed = 1; seed <= 24; seed++) {
    const st0 = E._parkRoadBuild(E._parkRoadCell(seed));
    assert.notStrictEqual(st0.park.road.npc[0].x, st0.park.road.npc[1].x,
      `seed ${seed}: 두 NPC 가 같은 차선에서 출발하면 결국 같은 칸에 겹친다 — 빌드가 막아야 한다`);
    const P = E.parkStart(E._parkRoadBuild(E._parkRoadCell(seed)));
    for (let t = 0; t < 40 && !P.over; t++) {
      const [a, b] = P.st.park.road.npc;
      assert.ok(!(a.x === b.x && a.y === b.y),
        `seed ${seed}, turn ${t}: 두 NPC 가 (${a.x},${a.y}) 에서 겹쳤다. 겹치면 추월 토큰 둘 ` +
        `(체인 다리 둘)도 같은 칸에 서서 체인이 퇴화한다`);
      E.parkStep(P, 'stay');
    }
  }
});
```

- [ ] **Step 2: 실패를 확인한다**

```bash
cd "$(git rev-parse --show-toplevel)" && tools/g.sh Y58-ROAD-NPC-DISJOINT-LANES
```

Expected: FAIL — seed 1에서 `두 NPC 가 같은 차선에서 출발하면...`

- [ ] **Step 3: npc[0]의 차선을 강제한다**

`engine.js:22495-22496`

```js
  const npc = [{ x: laneX[Math.floor(r() * lanes)], y: midY - 2 },
               { x: laneX[wi], y: midY + 2 }];
```

를 다음으로 바꾼다:

```js
  // npc[0] 의 차선은 npc[1](= 워커 홈 차선 wi)을 **제외한** 나머지에서만 뽑는다.
  // 예전에는 세 차선 전부에서 뽑아 1/3 확률로 wi 와 같았고(실측 7/24), 그러면 두 NPC 가
  // 결국 같은 칸에 겹치면서 추월 토큰 둘(체인 다리 둘)까지 한 칸에 포개졌다. 그 7 시드는
  // _parkRoadAdmissible 탈락 10개에 100% 포함됐다. 확률에 맡기지 않고 여기서 기하로
  // 강제한다 — 바로 위 adjIdx 가 mi 를 강제하는 것과 같은 관용구다.
  const npc0Idx = [];
  for (let i = 0; i < lanes; i++) if (i !== wi) npc0Idx.push(i);
  const npc = [{ x: laneX[npc0Idx[Math.floor(r() * npc0Idx.length)]], y: midY - 2 },
               { x: laneX[wi], y: midY + 2 }];
```

- [ ] **Step 4: `Y58-ROAD-BOARD` 커버리지를 넓힌다**

`engine.test.js:15791`의 `for (let seed = 1; seed <= 8; seed++) {` 를 다음으로 바꾼다:

```js
  // 커버리지를 1..24 로 넓힌다(2026-08-05): office-hours 측정이 1..24 범위였고, 1..8 만
  // 돌면 L2 의 NPC 수정이 시드 9..24 에서 조용히 재발할 수 있다.
  for (let seed = 1; seed <= 24; seed++) {
```

- [ ] **Step 5: 테스트 통과를 확인한다**

```bash
cd "$(git rev-parse --show-toplevel)" && tools/g.sh Y58-ROAD-NPC-DISJOINT-LANES && tools/g.sh Y58-ROAD-BOARD
```

Expected: 둘 다 PASS

- [ ] **Step 6: 커밋**

```bash
cd "$(git rev-parse --show-toplevel)"
git add engine.js engine.test.js
git commit -m "fix(y58): npc[0] 을 워커 홈 차선 밖에서 뽑는다 — 두 NPC 겹침 7/24 를 막는다

겹치면 추월 토큰 둘(체인 다리 둘)까지 한 칸에 포개진다. adjIdx 가 mi 를 강제하는 것과
같은 관용구로 빌드 시점에 기하로 막는다. Y58-ROAD-BOARD 커버리지도 1..8 -> 1..24.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>"
```

---

### Task 10: L2 완료 게이트 — admits와 CN-DISJOINT 재측정

**이것이 L2의 유일한 성공 판정이다.** office-hours가 상관 7/7을 봤지만 인과는 미증명이었다. 여기서 답이 나온다.

**Files:**
- Create: `tools/y58-admits-sweep.mjs`

**Interfaces:**
- Consumes: `E._parkRoadAdmissible`(간접, `PARK_FIELD_MECHS.road.admits`), `E.PARK_FIELD_MECHS.road.reads`, `E.PARK_PERSONAS`
- Produces: stdout 리포트. 이 출력이 곧 보고 대상이다.

- [ ] **Step 1: 스윕 도구를 쓴다**

```javascript
#!/usr/bin/env node
/* tools/y58-admits-sweep.mjs — L2 의 완료 판정을 낸다.
   ① admits 집합이 어떻게 바뀌었나 (기준선 14/24, 원래 겹침 시드 {1,8,11,12,15,18,24})
   ② CN-DISJOINT 의 표본(posed)과 서로소(disjoint) — admits 가 오르면 표본이 커진다.
      이 게이트는 루프 첫 줄이 `if (!admits(cell)) continue;` 라, 결함을 고치면
      **이 게이트의 부담이 늘어난다.** 그래서 L2 완료 정의에 들어간다.

   BACKGROUND/도구 전용. 테스트 스위트에 합류시키지 말 것 (느리다 — 시드x인격 완주).

   사용: node tools/y58-admits-sweep.mjs */
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const E = req(join(ROOT, 'engine.js'));

const SEEDS = 24;
const BASELINE_ADMITS = [2, 3, 4, 6, 7, 9, 10, 13, 14, 16, 19, 20, 22, 23];
const BASELINE_COLLIDE = [1, 8, 11, 12, 15, 18, 24];

const admitted = [], rejected = [];
for (let seed = 1; seed <= SEEDS; seed++) {
  if (E.PARK_FIELD_MECHS.road.admits(E._parkRoadCell(seed))) admitted.push(seed);
  else rejected.push(seed);
}

const reads = E.PARK_FIELD_MECHS.road.reads;
let posed = 0, disjoint = 0;
const notDisjoint = [];
for (const seed of admitted) {
  for (const persona of E.PARK_PERSONAS) {
    const P0 = E.parkPlayout(E._parkRoadBuild(E._parkRoadCell(seed)), persona);
    const P = E.parkStart(E._parkRoadBuild(E._parkRoadCell(seed))); P._lean = true;
    for (const mv of P0.moves) {
      if (P.over) break;
      if (E._parkRoadGateBeat(P.st)) {
        const ctx = reads.ctx(P), legal = E._parkLegal(P);
        if (ctx.pocket && reads.C.engaged(P, ctx) && reads.N.engaged(P, ctx)) {
          posed++;
          const c = reads.C.prefer(P, legal, ctx), n = reads.N.prefer(P, legal, ctx);
          let ov = 0; for (const k of c) if (n.has(k)) ov++;
          if (!ov) disjoint++;
          else notDisjoint.push(`seed ${seed} / ${persona.join('')} / turn ${P.turns}`);
        }
      }
      E.parkStep(P, mv);
    }
  }
}

const recovered = BASELINE_COLLIDE.filter(s => admitted.includes(s));
const stillOut = BASELINE_COLLIDE.filter(s => !admitted.includes(s));

console.log(`=== y58 admits 스윕 (시드 1..${SEEDS}) ===`);
console.log(`admits  ${admitted.length}/${SEEDS}   ${JSON.stringify(admitted)}`);
console.log(`탈락    ${rejected.length}/${SEEDS}   ${JSON.stringify(rejected)}`);
console.log(`기준선  ${BASELINE_ADMITS.length}/${SEEDS}   ${JSON.stringify(BASELINE_ADMITS)}`);
console.log('');
console.log(`원래 겹침 시드 ${JSON.stringify(BASELINE_COLLIDE)}`);
console.log(`  복구됨 ${recovered.length}/${BASELINE_COLLIDE.length}  ${JSON.stringify(recovered)}`);
console.log(`  여전히 탈락 ${stillOut.length}  ${JSON.stringify(stillOut)}`);
console.log('');
console.log(`=== CN-DISJOINT 표본 ===`);
console.log(`posed    ${posed}   (게이트 하한 40)`);
console.log(`disjoint ${disjoint}   (단언: disjoint === posed)`);
if (notDisjoint.length) {
  console.log(`서로소 아님 ${notDisjoint.length} 건 — 앞 10건:`);
  for (const s of notDisjoint.slice(0, 10)) console.log(`  ${s}`);
}
```

- [ ] **Step 2: 돌린다**

```bash
cd "$(git rev-parse --show-toplevel)" && node tools/y58-admits-sweep.mjs 2>&1 | tee /tmp/y58-after.txt
```

- [ ] **Step 3: 기준선과 나란히 놓고 판정한다**

```bash
cat /tmp/y58-baseline-cn.txt /tmp/y58-baseline-npc.txt; echo "=== AFTER ==="; cat /tmp/y58-after.txt
```

판정표 — **추측하지 말고 출력에서 읽는다:**

| 관측 | 의미 | 다음 행동 |
|---|---|---|
| admits ↑, `disjoint === posed` 유지 | L2 성공. 인과 확인됨 | Step 4로 |
| admits ↑, `disjoint < posed` | 결함은 고쳤고, **새로 admits된 시드에서 C·N이 포함관계**다. 회귀가 아니다 — 전에는 그 시드를 게이트가 아예 안 봤다 | **되돌리지 않는다.** 어느 시드/박자인지(도구가 출력한다) 그대로 보고하고 Step 4로. `Y58-ROAD-CN-DISJOINT`가 red면 그 사실을 보고에 명시 |
| admits 그대로 14/24 | 상관 7/7이 우연이었다. NPC 결함은 고쳤지만 admits와는 무관 | 그대로 보고. `engine.js:22660-22668` 주석은 **손대지 않는다** |
| admits ↓ | 재생성이 새 문제를 만들었다 | 멈추고 보고. Task 8의 `recycleGap` 범위(1..3)를 의심 |

- [ ] **Step 4: `Y58-ROAD-CN-DISJOINT`를 실제로 돌린다**

```bash
cd "$(git rev-parse --show-toplevel)" && tools/g.sh Y58-ROAD-CN-DISJOINT
```

PASS든 FAIL이든 **결과를 그대로 보고한다.** FAIL이면 위 표의 2행에 해당하는지 확인한다.

- [ ] **Step 5: 전체 스위트**

```bash
cd "$(git rev-parse --show-toplevel)" && node engine.test.js 2>&1 | tail -25
```

Task 0의 `/tmp/y58-baseline-gates.txt`와 실패 **이름**을 비교한다 — 수만 비교하면 다른 실패가 들어온 걸 놓친다.

- [ ] **Step 6: 커밋**

```bash
cd "$(git rev-parse --show-toplevel)"
git add tools/y58-admits-sweep.mjs
git commit -m "tools(y58): admits + CN-DISJOINT 재측정 스윕 — L2 의 완료 판정

admits 가 오르면 CN-DISJOINT 의 표본(posed)도 같이 커진다. 그 게이트는 루프 첫 줄이
admits 필터라, 결함을 고치는 것 자체가 게이트의 부담을 늘린다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>"
```

- [ ] **Step 7: 결과를 보고한다**

다음을 단위와 시드 범위를 붙여 보고한다:

- `admits` 전/후 (예: `14/24 → N/24`, 복구된 시드 목록)
- `posed`/`disjoint` 전/후
- NPC 최종 이동 턴 전/후 (`5/5 → ?`), 겹침 전/후 (`7/24 → 0/24`)
- 새로 red가 된 게이트가 있으면 이름과 메시지 그대로

**모든 수치에 단위와 시드 범위를 붙인다. 새 바가 green이면 "원래 green이었나"를 먼저 잰다** — Task 0의 기준선이 그 대답이다.

---

---

# L3 — 기하 개조

**Task 10이 통과하기 전에 여기 들어오지 않는다.** L2의 admits 수치가 L3 재측정의
기준선이다. 순서를 섞으면 무엇이 좋아졌고 무엇이 나빠졌는지 분리가 안 된다 —
office-hours가 approach B를 기각한 바로 그 이유다.

**이 층의 핵심 결정 (사용자, 2026-08-05): 실선은 동료도 구속한다.** 다만
**구속하는 것과 얼리는 것을 나눈다** —

| 마스크 | 대상 | 근거 |
|---|---|---|
| 차단 박자 전방 폐쇄 (기존) | `'me'` **전용** | 동료까지 얼리면 "실선 구속"이 아니라 다른 장치다. 기존 주석이 지킨 전제("그의 계획이 포켓을 지난다")를 이유 없이 깨지 않는다 |
| 실선의 가로 차단 (신규) | `'me'` **와** `'mate'` | 도로 규칙은 사람을 안 가린다. 이게 사용자가 결정한 것 |

동료 마스킹은 확립된 관용구다 — 심 계약이 두 도메인을 명시하고(`engine.js:7389`),
선례가 둘이다(y8 통나무 `engine.js:12260`, 얼림 마스크 `engine.js:11692`).
`_parkCompanionStep`은 `plan.stuck`이면 계약·모드를 유지한 채 멈춘다 — **동료가
죽거나 은퇴하지 않는다.**

**L3의 가장 큰 미확인 위험:** 실선이 동료를 막으면 그가 포켓에 못 가는 박자가 생기고,
그 박자엔 C-N 쌍이 안 선다. `posed`가 게이트 하한 40 아래로 떨어질 수 있다.
그러면 게이트 실패이자 이 설계의 반증이다 — **실측 전에는 알 수 없고, 되돌리지 말고
수치를 보고한다.**

---

### Task 11: 기하 전환 + 모서리 분리선 + 동적 실선 (L3-1·L3-2·L3-3·L3-4)

기하와 분리선을 **한 태스크로 묶는다.** 분리선 없는 5차선 보드는 모든 차선이 자유롭게
연결된 상태라 아무도 원하지 않는 중간 상태다 — 리뷰어가 승인할 수 없는 것을 별도
태스크로 쪼개지 않는다.

**L3-4(게임 진행 중 실선이 나온다)도 여기서 끝난다.** 별도 태스크가 아닌 이유는
`_parkRoadSolidEdge(st, xLo, y)`가 `dyn.scroll`을 인자에 넣기 때문이다 — 실선 여부가
`(시드, 모서리, 행 + scroll)`의 함수라 **도로가 흐르면 실선 구간이 저절로 다가온다.**
정적 실선을 먼저 만들고 나중에 동적으로 바꾸는 것은 같은 함수를 두 번 쓰는 일이다.

**Files:**
- Modify: `engine.js:22433` (`PARK_ROAD_LANES` 3 → 5)
- Modify: `engine.js:22447-22463` (`_parkRoadBuild` 기하)
- Create: `engine.js` road 모듈 안 — `_parkRoadSolidEdge(st, xLo, y)`
- Modify: `engine.js:22770-22776` (`_parkRoadLegalMask` — 두 도메인)
- Modify: `engine.js` 모듈 export 목록 (`_parkRoadSolidEdge` 추가)
- Modify: `app.js:8631-8670` (마크① — 열에서 모서리로)
- Modify: `engine.test.js:15979`, `16005` (폐기 게이트 둘 → 대체)

**Interfaces:**
- Consumes: `st.park.road.lanes` → `[3,4,5,6,7]`, `st.park.dyn.road.scroll`
- Produces:
  - `E._parkRoadSolidEdge(st, xLo, y)` → `boolean` — 차선 `xLo`와 `xLo+1` 사이 모서리가 행 `y`에서 실선인가. **`xLo`는 차선 x값이지 인덱스가 아니다.**
  - `_parkRoadLegalMask(P, who)` → `(key) => bool` — 이제 `who === 'mate'`에도 non-null을 돌려준다.

- [ ] **Step 1: 실패하는 테스트를 쓴다 — 기하**

`Y58-ROAD-BOARD` 테스트 뒤에 삽입:

```js
test('Y58-ROAD-BOARD-12: 보드는 12x12 이고 차선 다섯이 x=3..7 로 연속이다', () => {
  for (let seed = 1; seed <= 24; seed++) {
    const st = E._parkRoadBuild(E._parkRoadCell(seed));
    assert.strictEqual(st.N, 12, `seed ${seed}: 보드는 12x12 다 (엔진은 정사각만 쓴다)`);
    assert.deepStrictEqual(st.park.road.lanes, [3, 4, 5, 6, 7],
      `seed ${seed}: 차선 다섯이 연속이어야 한다 — 분리대가 칸을 안 먹는다`);
    for (const lx of [3, 4, 5, 6, 7]) for (let y = 0; y < 12; y++) {
      assert.ok(!st.wall.has(y * 12 + lx), `seed ${seed}: 차선 (${lx},${y}) 은 벽이 아니다`);
    }
    for (const wx of [0, 1, 2, 8, 9, 10, 11]) for (let y = 0; y < 12; y++) {
      assert.ok(st.wall.has(y * 12 + wx), `seed ${seed}: 갓길 (${wx},${y}) 은 벽이다`);
    }
  }
});
```

- [ ] **Step 2: 실패하는 테스트를 쓴다 — 모서리 실선/파선과 두 도메인**

바로 뒤에 삽입:

```js
test('Y58-ROAD-EDGE-DASH-SOLID: 모서리 실선 여부는 (시드, 모서리, 행, scroll) 의 순수 함수다', () => {
  for (const seed of [3, 7, 14]) {
    const stA = E.parkStart(E._parkRoadBuild(E._parkRoadCell(seed))).st;
    const stB = E.parkStart(E._parkRoadBuild(E._parkRoadCell(seed))).st;
    for (const xLo of [3, 4, 5, 6]) for (let y = 0; y < 12; y++) {
      assert.strictEqual(E._parkRoadSolidEdge(stA, xLo, y), E._parkRoadSolidEdge(stB, xLo, y),
        `seed ${seed}: 같은 시드·같은 scroll 은 같은 답을 내야 한다 (C1)`);
    }
    // 공허성: 전부 실선이거나 전부 파선이면 이 장치는 아무것도 안 한다.
    let solid = 0, total = 0;
    for (const xLo of [3, 4, 5, 6]) for (let y = 0; y < 12; y++) {
      total++; if (E._parkRoadSolidEdge(stA, xLo, y)) solid++;
    }
    assert.ok(solid > 0 && solid < total,
      `seed ${seed}: 실선 ${solid}/${total} — 전부이거나 전무면 실선/파선 구분이 공허하다`);
  }
});

test('Y58-ROAD-SOLID-BINDS-BOTH: 실선은 워커와 동료를 둘 다 막는다 (사용자 결정 2026-08-05)', () => {
  let checked = 0;
  for (let seed = 1; seed <= 24; seed++) {
    const P = E.parkStart(E._parkRoadBuild(E._parkRoadCell(seed)));
    const st = P.st, n = st.N;
    const me = E._parkMaskOf(P, 'me'), mate = E._parkMaskOf(P, 'mate');
    assert.ok(me, `seed ${seed}: 워커 도메인 마스크가 있어야 한다`);
    assert.ok(mate, `seed ${seed}: 동료 도메인 마스크가 있어야 한다 — 실선은 사람을 안 가린다`);
    // 워커의 현재 행에서, 그가 실선 너머로 가려는 칸은 그에게 불법이어야 한다.
    const wy = st.pos[0].y, wx = st.pos[0].x;
    for (const dir of [-1, 1]) {
      const tx = wx + dir;
      if (tx < 3 || tx > 7) continue;
      const xLo = Math.min(wx, tx);
      if (!E._parkRoadSolidEdge(st, xLo, wy)) continue;
      assert.ok(me(wy * n + tx), `seed ${seed}: 실선 너머 (${tx},${wy}) 는 워커에게 불법이어야 한다`);
      checked++;
    }
    // 동료 쪽도 같은 규칙이다.
    const my = st.pos[1].y, mx = st.pos[1].x;
    for (const dir of [-1, 1]) {
      const tx = mx + dir;
      if (tx < 3 || tx > 7) continue;
      const xLo = Math.min(mx, tx);
      if (!E._parkRoadSolidEdge(st, xLo, my)) continue;
      assert.ok(mate(my * n + tx), `seed ${seed}: 실선 너머 (${tx},${my}) 는 동료에게도 불법이어야 한다`);
      checked++;
    }
  }
  assert.ok(checked >= 8,
    `실선 너머 이동을 ${checked} 번밖에 못 봤다 — 표본이 모자라 이 게이트가 공허하다`);
});

test('Y58-ROAD-GATE-CLOSES-WALKER-ONLY: 차단 박자의 전방 폐쇄는 동료에게 안 걸린다', () => {
  // 위 SOLID-BINDS-BOTH 의 짝이다. 실선은 양쪽, 차단 박자는 워커 전용 —
  // 이 비대칭이 실제로 서 있는지 잰다. 둘을 같이 안 재면 "동료도 구속한다" 를
  // 구현하다 실수로 동료를 얼려도 아무도 모른다.
  let sawGate = 0;
  for (let seed = 1; seed <= 24; seed++) {
    const P = E.parkStart(E._parkRoadBuild(E._parkRoadCell(seed)));
    for (let t = 0; t < 30 && !P.over; t++) {
      if (E._parkRoadGateBeat(P.st)) {
        sawGate++;
        const st = P.st, n = st.N;
        const mate = E._parkMaskOf(P, 'mate');
        const frontY = st.pos[0].y - 1;
        if (frontY >= 0 && mate) {
          // 워커 전방 행의 칸이, 동료에게는 (실선 때문이 아닌 한) 열려 있어야 한다.
          const tx = st.pos[1].x;
          const solidBlocked = false;   // 세로 이동엔 모서리 실선이 안 걸린다
          if (!solidBlocked && st.pos[1].y - 1 === frontY) {
            assert.ok(!mate(frontY * n + tx),
              `seed ${seed}: 차단 박자에 동료 전방 (${tx},${frontY}) 이 막혔다 — ` +
              `그 폐쇄는 워커 전용이어야 한다`);
          }
        }
        break;
      }
      E.parkStep(P, 'stay');
    }
  }
  assert.ok(sawGate >= 20, `차단 박자를 ${sawGate} 시드에서만 봤다 — 표본이 모자라다`);
});
```

- [ ] **Step 3: 실패를 확인한다**

```bash
cd "$(git rev-parse --show-toplevel)" && tools/g.sh Y58-ROAD-BOARD-12 && tools/g.sh Y58-ROAD-EDGE-DASH-SOLID
```

Expected: 둘 다 FAIL — `보드는 12x12 다`, `_parkRoadSolidEdge is not a function`

- [ ] **Step 4: 차선 수 상수와 기하를 바꾼다**

`engine.js:22433`

```js
const PARK_ROAD_LANES = 3;
```

를

```js
const PARK_ROAD_LANES = 5;                  // L3(2026-08-05): 분리대가 칸을 안 먹으므로 5칸 전부 주행칸
```

로 바꾼다. 그리고 `_parkRoadBuild`의 기하 도입부(`engine.js:22447-22463`)에서
`const n = lanes * 2 + 1;` 부터 `wall` 채우기 루프 전체를 다음으로 교체한다:

```js
  // L3 기하(2026-08-05): 분리대가 열을 먹던 구조를 버린다. 예전에는 n = lanes*2+1 = 7 이고
  // x=2,4 가 통짜 분리대 열이라, 사용자에게는 "5칸 중 3칸만 차선"으로 보였다. 이제 차선은
  // 연속 5칸이고 분리선은 칸 사이 모서리에 산다(st.wall 로는 표현 불가 — 벽은 칸이다.
  // _parkRoadLegalMask 가 표현한다, 아래).
  //
  // n=12 는 사용자가 요청한 "상하 12칸"이다. 엔진은 정사각 보드만 쓰므로(N: n 하나)
  // 폭도 12가 되고, 차선 5칸을 중앙 정렬하면 시작 x = floor((12-5)/2) = 3 이다.
  // 갓길 7열은 죽은 공간이지만 선례가 있다(flood 17x17 도 벽 비율이 높다) — 그 대신
  // L1-4 의 arch:'road' 장식(가드레일·노견 풀)이 그 자리를 도로 갓길로 읽히게 한다.
  const n = 12;
  const laneX = [];
  for (let i = 0; i < lanes; i++) laneX.push(3 + i);      // [3,4,5,6,7]

  // 벽: 차선 밖 전부. 분리대 행-벽이 없어졌다 — 차선끼리의 통행 제한은 이제 모서리
  // 실선(_parkRoadSolidEdge + _parkRoadLegalMask)이 맡는다.
  const wall = new Set();
  const laneSet = new Set(laneX);
  for (let y = 0; y < n; y++) {
    for (let x = 0; x < n; x++) {
      if (!laneSet.has(x)) wall.add(y * n + x);
    }
  }
```

**주의:** 이 아래의 `midY`, `wi`, `adjIdx`, `spawn`, `mate`, `npc`, 토큰 생성은
Task 12·14에서 손댄다. **이 Step에서는 안 건드린다** — `adjIdx`가 아직 `[wi-1, wi+1]`이라
`pocketX`가 정수가 아닐 수 있는데, 그건 Task 12가 고친다. Task 11의 게이트는 기하만 잰다.

- [ ] **Step 5: `_parkRoadSolidEdge`를 쓴다**

`_parkRoadGateBeat` 정의 **바로 앞**(`engine.js:22725` 근처)에 삽입:

```js
// _parkRoadSolidEdge(st, xLo, y): 차선 xLo 와 xLo+1 사이의 모서리가 행 y 에서 실선인가.
// xLo 는 차선의 x 값이지 인덱스가 아니다(예: 차선 [3,4,5,6,7] 이면 모서리는 3,4,5,6).
//
// 실선 = 차선 변경 금지. 파선 = 허용. 이게 배려(N)와 안전(C)이 갈리는 자리다 —
// 실선 구간에서 "길을 비켜 준다"와 "규칙을 지킨다"가 같은 수를 못 낸다.
//
// dyn.scroll 이 인자에 들어가므로 **실선 구간이 도로와 함께 흘러 내려온다** — 흐르는
// 페인트 대시가 이미 dyn.scroll 의 함수인 것과 같은 시계를 탄다(app.js 마크①).
// 순수 함수라 Y58-ROAD-SEED-PURE·SCROLL-PURE 를 유지한다: 같은 (시드, scroll) 은 항상
// 같은 답이고, 상태를 안 쓴다.
//
// 밴드가 아니라 해시인 이유: 밴드(예: y % 4 < 2)는 주기가 눈에 보여 사람이 외운다.
// 해시는 시드마다 다른 무늬를 내되 여전히 결정적이다.
function _parkRoadSolidEdge(st, xLo, y) {
  const dyn = st.park.dyn && st.park.dyn.road;
  const scroll = dyn ? dyn.scroll : 0;
  const seed = st.park.road.solidSeed >>> 0;
  // 행은 스크롤과 함께 흐른다 — 도로가 내려오므로 y+scroll 이 "도로 위의 절대 위치"다.
  const row = (y + scroll) >>> 0;
  let h = (seed ^ (xLo * 2654435761) ^ (row * 40503)) >>> 0;
  h = (h ^ (h >>> 13)) >>> 0;
  h = Math.imul(h, 1274126177) >>> 0;
  return ((h >>> 8) % 5) < 2;                  // 약 40% 가 실선
}
```

그리고 `_parkRoadBuild`의 `road: { ... }` 객체에 `solidSeed`를 더한다:

```js
    road: { lanes: laneX, period: cell.period || PARK_ROAD_PERIOD, npc, pocketX,
            recycleGap: [1 + Math.floor(r() * 3), 1 + Math.floor(r() * 3)],
            // solidSeed: 모서리 실선 무늬의 시드. cell.seed 를 그대로 쓰지 않고 섞는 이유는
            // 같은 시드의 다른 축(차선 배치·NPC)과 무늬가 상관되지 않게 하려는 것뿐이다.
            solidSeed: (cell.seed * 2246822519 + 374761393) >>> 0 },
```

- [ ] **Step 6: `_parkRoadLegalMask`를 두 도메인으로 확장한다**

`engine.js:22770-22776`

```js
function _parkRoadLegalMask(P, who) {
  const st = P.st;
  if (who !== 'me' || !_parkRoadGateBeat(st)) return null;
  const frontY = st.pos[0].y - 1;
  return (key) => Math.floor(key / st.N) === frontY;
}
```

를 다음으로 바꾼다:

```js
// 두 마스크를 합성한다. **대상 도메인이 다르다**(사용자 결정 2026-08-05):
//
//   ① 차단 박자 전방 폐쇄 — 'me' 전용. 예전 그대로다. 동료까지 얼리면 그건 "실선 구속"이
//      아니라 다른 장치이고, 이 함수의 옛 주석이 지킨 전제("그의 계획이 포켓을 지나는
//      것이 이 장치의 전제")를 이유 없이 깬다.
//   ② 실선의 가로 차단 — 'me' 와 'mate' 둘 다. 도로 규칙은 사람을 안 가린다.
//      선례: y8 통나무("THE LOG IS A WALL FOR HIM, NOT FOR YOU", legalMask 'mate' only),
//      얼림 마스크. 심 계약이 두 도메인을 명시한다("ASKED IN TWO DOMAINS ONLY").
//
// ②가 동료에게 걸리면 그가 포켓에 못 가는 박자가 생기고 그 박자엔 C-N 쌍이 안 선다.
// 그래서 _parkRoadPocket 이 이 마스크를 실제로 물어본다(Task 12) — 못 닿으면 정직하게
// null 이고, admits 가 그 시드를 거른다. 포켓이 있다고 거짓 보고하지 않는다.
function _parkRoadLegalMask(P, who) {
  const st = P.st, n = st.N;
  const body = who === 'mate' ? st.pos[1] : st.pos[0];
  if (!body) return null;
  const gateFront = (who === 'me' && _parkRoadGateBeat(st)) ? st.pos[0].y - 1 : null;
  return (key) => {
    const kx = key % n, ky = Math.floor(key / n);
    if (gateFront !== null && ky === gateFront) return true;        // ① 워커 전용
    if (ky !== body.y) return false;                                // ② 가로 이동만 본다
    const d = kx - body.x;
    if (d !== 1 && d !== -1) return false;                          // 인접 가로 한 칸만
    return _parkRoadSolidEdge(st, Math.min(body.x, kx), body.y);    // 실선이면 차단
  };
}
```

**주의:** `who`는 `'me'`와 `'mate'` 둘뿐이다(심 계약 `engine.js:7389` "There is NO 'route'").
`body`가 `null`이면 마스크를 안 건다.

- [ ] **Step 7: export에 `_parkRoadSolidEdge`를 더한다**

`engine.js:24126-24129` 근처의 y58 export 줄에 추가:

```js
  _parkRoadGateBeat, _parkRoadPocket, _parkRoadSolidEdge,   // y58 (Task 3 / L3 모서리 실선)
```

- [ ] **Step 8: 폐기 게이트 둘을 지우고 대체를 확인한다**

`engine.test.js:15979`의 `Y58-ROAD-MEDIAN-DASH`와 `16005`의 `Y58-ROAD-LR-LEGAL` 테스트
**블록 전체**를 지운다. 두 게이트는 "분리대는 열이고 일부 행만 벽"을 재는데, 분리대가
열이 아니게 되면 이름 자체가 무의미하다.

지운 자리에 주석을 남긴다:

```js
/* Y58-ROAD-MEDIAN-DASH / Y58-ROAD-LR-LEGAL 은 L3(2026-08-05)에서 폐기됐다.
   둘 다 "분리대는 열이고 일부 행만 벽"을 쟀는데, L3 에서 분리대가 열이 아니게 됐다
   (칸 사이 모서리로 옮겼다). 대체는 위의 Y58-ROAD-EDGE-DASH-SOLID(무늬가 시드·scroll
   결정적)와 Y58-ROAD-SOLID-BINDS-BOTH(실선이 두 도메인을 막는다)다.
   삭제만 하고 대체를 안 세우면 커버리지가 조용히 준다 — 그래서 여기 적어 둔다. */
```

- [ ] **Step 9: 테스트를 돌린다**

```bash
cd "$(git rev-parse --show-toplevel)"
tools/g.sh Y58-ROAD-BOARD-12
tools/g.sh Y58-ROAD-EDGE-DASH-SOLID
tools/g.sh Y58-ROAD-SOLID-BINDS-BOTH
tools/g.sh Y58-ROAD-GATE-CLOSES-WALKER-ONLY
```

Expected: 넷 다 PASS.

**`Y58-ROAD-GATE-POCKET`·`POCKET-REAL`·`CHAIN`·`CN-DISJOINT`가 지금 깨지는 것은 정상이다**
— `adjIdx`가 아직 `[wi-1, wi+1]`이라 `pocketX`가 두 인접 차선의 중점(= .5 소수)이 된다.
Task 12가 고친다. 그 넷의 실패 메시지를 기록해 두고 넘어간다.

- [ ] **Step 10: 마크①을 모서리 선으로 다시 그린다**

`app.js:8631-8670`의 마크① 블록 전체를 다음으로 바꾼다:

```js
  // ---- ① 차선 분리선: 칸 사이 모서리 (파선=건널 수 있다 / 실선=못 건넌다) --------------
  // L3(2026-08-05): 예전에는 분리대가 통짜 **열**이라 5칸 중 3칸만 차선으로 보였다.
  // 이제 선은 칸 사이 모서리에 산다 — 차선 다섯이 전부 주행칸이다.
  // 실선 여부는 엔진(E._parkRoadSolidEdge)이 쥔다. 화면은 다시 계산하지 않는다.
  {
    const lanesArr = road.lanes;
    const dashOn = cell * 0.30, dashGap = cell * 0.26, span = dashOn + dashGap;
    const flow = ((dyn.scroll + _parkStepFrac()) * cell) % span;
    bx.save();
    bx.lineCap = 'butt';
    for (let i = 0; i + 1 < lanesArr.length; i++) {
      const xLo = lanesArr[i];
      const gx = x0 + (xLo + 1) * cell;                 // 두 차선 **사이** 모서리
      for (let y = 0; y < n; y++) {
        const gy = y0 + y * cell;
        if (E._parkRoadSolidEdge(st, xLo, y)) {
          bx.setLineDash([]);
          bx.strokeStyle = _alpha(PARK_ROAD_LANE_HUE, 0.88 + 0.12 * g);
          bx.lineWidth = Math.max(1.8, cell * 0.115);   // 실선은 굵다 — 무게가 곧 금지다
        } else {
          bx.setLineDash([dashOn, dashGap]);
          bx.lineDashOffset = -flow;                    // 파선만 흐른다 — 도로가 나를 향해 온다
          bx.strokeStyle = _alpha(PARK_ROAD_LANE_HUE, 0.5 + 0.18 * g);
          bx.lineWidth = Math.max(1.4, cell * 0.09);
        }
        bx.beginPath(); bx.moveTo(gx, gy); bx.lineTo(gx, gy + cell); bx.stroke();
      }
    }
    bx.setLineDash([]);
    bx.restore();
  }
```

**Task 4(L1-5)가 만든 실선 코드는 여기서 대체된다** — 그때는 분리대 *열*의 벽 행을
실선으로 그렸고, 이제는 모서리다. Task 4의 게이트 `Y58-ROAD-MEDIAN-SOLID-LINE`도
`st.wall.has(y * n + mx)`를 요구하므로 함께 갱신해야 한다: 그 단언을
`E._parkRoadSolidEdge` 참조 요구로 바꾼다.

- [ ] **Step 11: 화면 게이트를 갱신하고 전체를 돌린다**

`Y58-ROAD-MEDIAN-SOLID-LINE`(Task 4에서 만든 것)의 세 번째 단언

```js
  assert.ok(/st\.wall\.has\(y \* n \+ mx\)/.test(paint),
```

를

```js
  assert.ok(/E\._parkRoadSolidEdge\(/.test(paint),
```

로 바꾸고 메시지도 "어느 모서리가 실선인지는 엔진의 _parkRoadSolidEdge 에서 나와야 한다"로 고친다.

```bash
cd "$(git rev-parse --show-toplevel)" && tools/g.sh Y58-ROAD-MEDIAN-SOLID-LINE && tools/g.sh Y58-ROAD-ZERO-TEXT
```

Expected: 둘 다 PASS

- [ ] **Step 12: 커밋**

```bash
cd "$(git rev-parse --show-toplevel)"
git add engine.js app.js engine.test.js
git commit -m "feat(y58): 보드 12x12 + 연속 5차선 + 모서리 분리선 — 실선은 동료도 구속한다

분리대가 열을 먹던 구조를 버린다. 통행 제한은 st.wall(칸)로는 표현 불가라
_parkRoadLegalMask 가 맡는다 — 매 턴 불리므로 현재 위치를 읽어 모서리 금지를
칸 술어로 인코딩할 수 있다.

두 마스크의 대상이 다르다: 차단 박자 전방 폐쇄는 'me' 전용(유지), 실선 가로 차단은
'me'/'mate' 둘 다(신규, 사용자 결정). 동료 마스킹은 y8 통나무의 확립된 관용구다.

MEDIAN-DASH / LR-LEGAL 폐기, EDGE-DASH-SOLID / SOLID-BINDS-BOTH /
GATE-CLOSES-WALKER-ONLY 로 대체.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>"
```

---

### Task 12: 포켓 승격 + 마스크 존중 (L3-6)

Task 11이 깨뜨린 포켓 게이트 넷을 여기서 되살린다. `pocketX` **공식은 안 바뀐다** —
동료 배치 규칙 한 줄과, 포켓이 마스크를 물어보는 조건 둘만 바뀐다.

**Files:**
- Modify: `engine.js:22478-22480` (`adjIdx`)
- Modify: `engine.js:22752-22762` (`_parkRoadPocket`)
- Modify: `engine.test.js` (`Y58-ROAD-GATE-POCKET`, `POCKET-REAL` 강화)

**Interfaces:**
- Consumes: `_parkMaskOf(P, 'me')`, `_parkMaskOf(P, 'mate')`, `_parkRoadSolidEdge`
- Produces: `_parkRoadPocket(st)` → `{x,y} | null` — 시그니처 불변. **단 `null` 사유가 하나 늘었다.**

- [ ] **Step 1: 실패하는 테스트를 쓴다**

```js
test('Y58-ROAD-POCKET-IS-A-LANE: 포켓은 분리대 유령칸이 아니라 실재하는 주행 차선 칸이다', () => {
  for (let seed = 1; seed <= 24; seed++) {
    const st = E._parkRoadBuild(E._parkRoadCell(seed));
    const px = st.park.road.pocketX;
    assert.ok(Number.isInteger(px), `seed ${seed}: pocketX 가 정수여야 한다 (얻은 값 ${px})`);
    assert.ok(st.park.road.lanes.indexOf(px) > -1,
      `seed ${seed}: pocketX=${px} 가 차선 목록 ${JSON.stringify(st.park.road.lanes)} 안에 있어야 한다 — ` +
      `동료를 한 칸 건너(±2) 차선에 두면 두 차선의 중점이 실재하는 주행칸이 된다`);
    // 워커와 동료는 정확히 두 차선 떨어져 있다.
    assert.strictEqual(Math.abs(st.pos[0].x - st.pos[1].x), 2,
      `seed ${seed}: 워커와 동료는 두 차선 간격이어야 중점이 차선 칸이 된다`);
  }
});

test('Y58-ROAD-POCKET-RESPECTS-MASK: 실선이 막으면 포켓은 정직하게 null 이다', () => {
  let sawNull = 0, sawReal = 0;
  for (let seed = 1; seed <= 24; seed++) {
    const P = E.parkStart(E._parkRoadBuild(E._parkRoadCell(seed)));
    for (let t = 0; t < 40 && !P.over; t++) {
      if (E._parkRoadGateBeat(P.st)) {
        const pk = E._parkRoadPocket(P.st);
        if (!pk) { sawNull++; }
        else {
          sawReal++;
          const st = P.st, n = st.N;
          const me = E._parkMaskOf(P, 'me'), mate = E._parkMaskOf(P, 'mate');
          const key = pk.y * n + pk.x;
          assert.ok(!me || !me(key),
            `seed ${seed} turn ${t}: non-null 포켓 (${pk.x},${pk.y}) 이 워커에게 불법이다 — 거짓말이다`);
          assert.ok(!mate || !mate(key),
            `seed ${seed} turn ${t}: non-null 포켓 (${pk.x},${pk.y}) 이 동료에게 불법이다 — ` +
            `실선이 동료를 막으면 포켓은 null 이어야 한다`);
        }
      }
      E.parkStep(P, 'stay');
    }
  }
  assert.ok(sawReal > 0, `non-null 포켓을 한 번도 못 봤다 — 실선이 포켓을 전부 죽였다면 그건 설계 실패다`);
  assert.ok(sawNull + sawReal >= 20, `차단 박자 표본이 ${sawNull + sawReal} 개뿐이다`);
});
```

- [ ] **Step 2: 실패를 확인한다**

```bash
cd "$(git rev-parse --show-toplevel)" && tools/g.sh Y58-ROAD-POCKET-IS-A-LANE
```

Expected: FAIL — `pocketX 가 정수여야 한다` (인접 차선 중점이라 .5)

- [ ] **Step 3: 동료를 한 칸 건너 차선에 둔다**

`engine.js:22478-22480`

```js
  const adjIdx = [wi - 1, wi + 1].filter(i => i >= 0 && i < lanes);
```

를 다음으로 바꾼다:

```js
  // L3(2026-08-05): 이웃 차선(±1)이 아니라 **한 칸 건너**(±2)다. 이유는 포켓이다 —
  // pocketX = (laneX[wi] + laneX[mi]) / 2 는 "두 차선의 중점"인데, 이웃 차선이면 그 중점이
  // 옛 구조에서는 분리대 칸(워커가 홀수 행이면 벽 → 실측 27.8% 가 유령 포켓)이었고
  // 새 구조에서는 아예 정수가 아니다. 한 칸 건너면 중점이 **실재하는 주행 차선 칸**이 된다.
  // 공식은 한 글자도 안 바뀐다 — 배치 규칙만 바뀐다.
  //
  // 차선 인덱스 0..4 에서 [wi-2, wi+2] 는 항상 비어 있지 않다:
  //   wi=0 -> [2], 1 -> [3], 2 -> [0,4], 3 -> [1], 4 -> [2].
  // 5차선이어야 이 자리가 생긴다 — 3차선으로는 못 만든다.
  const adjIdx = [wi - 2, wi + 2].filter(i => i >= 0 && i < lanes);
```

- [ ] **Step 4: 포켓이 마스크를 물어보게 한다**

`engine.js`의 `_parkRoadPocket` 본문 마지막 두 검사 뒤(`return cand;` 앞)에 삽입:

```js
  // 다섯째·여섯째 조건 (L3, 2026-08-05): 거리가 1 이어도 **합법**이 아닐 수 있다.
  // 모서리 실선이 가로 이동을 막으면 그 칸은 아무도 못 들어가는데, 그걸 "안전 포켓"이라고
  // 부르면 거짓말이다. 두 도메인의 마스크를 실제로 불러 확인한다.
  //
  // 여기서 P 가 없으므로(이 함수는 st 만 받는다) 마스크를 직접 재파생한다 — 실선 판정은
  // _parkRoadSolidEdge(st, ...) 로 st 만 있으면 되므로 P 가 필요 없다. 차단 박자 전방
  // 폐쇄는 여기서 안 본다: 그건 워커의 세로 전진을 막는 것이고 포켓은 가로 대피라
  // 애초에 겹치지 않는다.
  const crossBlocked = (body) => {
    if (body.y !== cand.y) return false;                  // 세로 이동엔 모서리가 안 걸린다
    const d = cand.x - body.x;
    if (d === 0) return false;                            // 이미 그 칸에 있다
    if (d !== 1 && d !== -1) return true;                 // 한 수로 못 닿는다(위 md 검사와 중복 안전망)
    return _parkRoadSolidEdge(st, Math.min(body.x, cand.x), body.y);
  };
  if (crossBlocked(st.pos[0])) return null;               // 실선이 워커를 막는다
  if (crossBlocked(st.pos[1])) return null;               // 실선이 동료를 막는다 (사용자 결정)
```

- [ ] **Step 5: 테스트를 돌린다**

```bash
cd "$(git rev-parse --show-toplevel)"
tools/g.sh Y58-ROAD-POCKET-IS-A-LANE
tools/g.sh Y58-ROAD-POCKET-RESPECTS-MASK
tools/g.sh Y58-ROAD-GATE-POCKET
tools/g.sh Y58-ROAD-POCKET-REAL
tools/g.sh Y58-ROAD-POCKET-NULL-SAFE
```

Expected: 다섯 다 PASS.

`Y58-ROAD-POCKET-RESPECTS-MASK`가 `non-null 포켓을 한 번도 못 봤다`로 실패하면
**실선이 포켓을 전부 죽인 것이다.** 그건 이 설계의 반증이므로 되돌리지 말고
`_parkRoadSolidEdge`의 실선 비율(현재 40%)을 낮춰 재측정하고, 어느 비율에서
포켓이 살아나는지 보고한다.

- [ ] **Step 6: 커밋**

```bash
cd "$(git rev-parse --show-toplevel)"
git add engine.js engine.test.js
git commit -m "feat(y58): 포켓을 가운데 차선 칸으로 승격하고, 실선을 존중하게 만든다

동료를 이웃 차선(±1)이 아니라 한 칸 건너(±2)에 둔다. pocketX 공식은 불변 —
두 차선의 중점이 이제 실재하는 주행칸이다. 5차선이어야 생기는 자리다.

그리고 포켓이 두 도메인의 마스크를 실제로 물어본다: 거리가 1 이어도 실선이 막으면
불법이고, 그걸 안전 포켓이라 부르면 거짓말이다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>"
```

---

### Task 13: xx 위험 에이전트 (L3-5)

규칙을 안 지키는 셋째 교통 액터. 지금 드럼은 결정적 시간표라 조심(C)이 계산으로
환원되는데, 예측 불가 액터가 있으면 조심이 실질을 갖는다.
**예측 불가는 플레이어에게만이고 엔진에는 결정적이다.**

**Files:**
- Modify: `engine.js` `_parkRoadBuild` (액터 추가)
- Modify: `engine.js` `_parkRoadTick` (차선 변경 적용)
- Modify: `engine.js:22677-22699` (`_parkRoadAdmissible` — `seen.size !== 5`)
- Modify: `app.js` 마크⑦ (xx 눈 렌더)

**Interfaces:**
- Consumes: 시드 rng
- Produces: `st.park.road.hazard` → `{x, y, plan: number[]}` — `plan[k]`은 박자 `k`에서의 차선 변경 방향(`-1`/`0`/`+1`)

- [ ] **Step 1: 실패하는 테스트를 쓴다**

```js
test('Y58-ROAD-HAZARD-SEED-PURE: xx 액터의 궤적은 시드의 순수 함수다 — 예측 불가는 사람에게만', () => {
  for (let seed = 1; seed <= 24; seed++) {
    const trace = (s) => {
      const P = E.parkStart(E._parkRoadBuild(E._parkRoadCell(s)));
      const out = [];
      for (let t = 0; t < 30 && !P.over; t++) {
        const h = P.st.park.road.hazard;
        out.push(`${h.x},${h.y}`);
        E.parkStep(P, 'stay');
      }
      return out.join('|');
    };
    assert.strictEqual(trace(seed), trace(seed),
      `seed ${seed}: 같은 시드는 같은 궤적을 내야 한다 (C1, Y58-ROAD-SEED-PURE 의 형제)`);
  }
});

test('Y58-ROAD-HAZARD-CHANGES-LANES: xx 액터는 실제로 차선을 바꾼다 — 안 바꾸면 공허하다', () => {
  let movers = 0;
  for (let seed = 1; seed <= 24; seed++) {
    const P = E.parkStart(E._parkRoadBuild(E._parkRoadCell(seed)));
    const x0 = P.st.park.road.hazard.x;
    let changed = false;
    for (let t = 0; t < 30 && !P.over; t++) {
      E.parkStep(P, 'stay');
      if (P.st.park.road.hazard.x !== x0) changed = true;
    }
    if (changed) movers++;
  }
  assert.ok(movers >= 20,
    `24 시드 중 ${movers} 개에서만 xx 액터가 차선을 바꿨다 — 안 바꾸면 다른 NPC 와 같아서 ` +
    `조심(C)에 아무것도 안 더한다`);
});

test('Y58-ROAD-FIVE-BODIES: 다섯 몸이 서로 다른 칸에 선다', () => {
  for (let seed = 1; seed <= 24; seed++) {
    const st = E._parkRoadBuild(E._parkRoadCell(seed));
    const h = st.park.road.hazard;
    const seen = new Set([`${st.pos[0].x},${st.pos[0].y}`, `${st.pos[1].x},${st.pos[1].y}`,
                          `${h.x},${h.y}`]);
    for (const nn of st.park.road.npc) seen.add(`${nn.x},${nn.y}`);
    assert.strictEqual(seen.size, 5, `seed ${seed}: 워커·동료·NPC 둘·xx 액터가 서로 다른 칸이어야 한다`);
  }
});
```

- [ ] **Step 2: 실패를 확인한다**

```bash
cd "$(git rev-parse --show-toplevel)" && tools/g.sh Y58-ROAD-HAZARD-SEED-PURE
```

Expected: FAIL — `Cannot read properties of undefined (reading 'x')`

- [ ] **Step 3: 빌드에 액터를 더한다**

`_parkRoadBuild`의 `npc` 선언 **뒤**에 삽입:

```js
  // xx 위험 액터 (L3-5, 2026-08-05). 다른 NPC 둘은 제 차선에서 y+1 만 하는 스크립트
  // 액터인데, 이 액터는 **예고 없이 차선을 바꾼다**. 지금 드럼은 결정적 시간표라 조심(C)이
  // 계산으로 환원된다 — 예측 불가 액터가 있어야 조심이 실질을 갖는다.
  //
  // 예측 불가는 **플레이어에게만**이다. 일정은 시드에서 파생하므로 엔진에는 완전히
  // 결정적이고 Y58-ROAD-SEED-PURE 가 그대로 산다. 사람은 그 일정을 못 보므로
  // (화면이 미리 안 알려 준다 — 이게 깜빡이 있는 동료와의 대비다) 조심할 수밖에 없다.
  //
  // 위치: 워커·동료·NPC 둘과 겹치지 않는 행. 네 몸의 y 는 각각 midY, n-1, midY-2, midY+2
  // 이므로 midY-4 를 쓴다(n=12, midY=6 이면 y=2 — 보드 안이고 넷 다와 다르다).
  const hazLane = Math.floor(r() * lanes);
  const hazPlan = [];
  for (let k = 0; k < 24; k++) hazPlan.push([-1, 0, 0, 1][Math.floor(r() * 4)]);
  const hazard = { x: laneX[hazLane], y: midY - 4, plan: hazPlan };
```

그리고 `road: { ... }` 객체에 `hazard`를 더한다:

```js
    road: { lanes: laneX, period: cell.period || PARK_ROAD_PERIOD, npc, pocketX, hazard,
            recycleGap: [1 + Math.floor(r() * 3), 1 + Math.floor(r() * 3)],
            solidSeed: (cell.seed * 2246822519 + 374761393) >>> 0 },
```

**주의:** `r()` 호출을 새로 추가했으므로 그 뒤의 rng 소비 순서가 밀린다. Task 8 Step 4와
같은 확인을 다시 한다 — 이 줄들보다 뒤에서 `r()`을 쓰는 코드가 있으면 보드가 바뀐다.
바뀌어도 이번엔 **정상이다**(L3는 기하를 바꾸는 층이다). 다만 바뀐다는 걸 알고 넘어간다.

- [ ] **Step 4: tick에 차선 변경을 넣는다**

`_parkRoadTick`의 NPC 이동 루프 **뒤**에 삽입:

```js
  // xx 액터: 아래로 흐르되, 제 일정대로 차선도 바꾼다. 다른 NPC 와 달리 x 가 움직인다.
  // 벽(갓길)으로는 못 나가고, 다른 몸 위로도 안 간다 — 규칙을 안 지키는 건 차선 변경
  // 예고이지 물리가 아니다. 실선도 무시한다(그게 이 액터가 위험한 이유다).
  {
    const hz = st.park.road.hazard;
    if (hz) {
      const dir = hz.plan[dyn.scroll % hz.plan.length] | 0;
      const nx = hz.x + dir;
      if (dir !== 0 && st.park.road.lanes.indexOf(nx) > -1) hz.x = nx;
      const hy = hz.y + 1;
      hz.y = hy >= st.N ? -(st.park.road.recycleGap[0] || 1) : hy;
    }
  }
```

- [ ] **Step 5: `_parkRoadAdmissible`의 몸 개수를 고친다**

`engine.js:22682` 근처

```js
  const seen = new Set([`${st0.pos[0].x},${st0.pos[0].y}`, `${st0.pos[1].x},${st0.pos[1].y}`]);
  for (const nn of st0.park.road.npc) seen.add(`${nn.x},${nn.y}`);
  if (seen.size !== 4) return false;
```

를

```js
  const seen = new Set([`${st0.pos[0].x},${st0.pos[0].y}`, `${st0.pos[1].x},${st0.pos[1].y}`]);
  for (const nn of st0.park.road.npc) seen.add(`${nn.x},${nn.y}`);
  const hz0 = st0.park.road.hazard;
  if (hz0) seen.add(`${hz0.x},${hz0.y}`);
  if (seen.size !== 5) return false;                  // L3: xx 액터가 다섯째 몸이다
```

로 바꾼다.

- [ ] **Step 6: 눈에 xx를 그린다**

Task 3에서 만든 마크⑦ 블록의 `bx.restore();` **앞**에 삽입:

```js
    // xx 액터 — 같은 종, 눈만 다르다. 다른 NPC 는 눈이 점 둘인데 이 액터는 xx 다.
    // 색까지 바꾸면 "다른 종"으로 읽혀 조심의 대상이 아니라 배경이 된다.
    const hz = road.hazard;
    if (hz && hz.y >= 0 && hz.y < n) {
      const cx = x0 + (hz.x + 0.5) * cell, cy = y0 + (hz.y + 0.5) * cell, r = cell * 0.30;
      bx.fillStyle = _alpha(PARK_ROAD_VEHICLE_HUE, 0.94);
      bx.strokeStyle = 'rgba(14,15,19,0.7)'; bx.lineWidth = Math.max(1.2, cell * 0.05);
      bx.beginPath(); bx.arc(cx, cy, r, 0, 7); bx.fill(); bx.stroke();
      bx.strokeStyle = 'rgba(14,15,19,0.88)'; bx.lineWidth = Math.max(1.2, cell * 0.045);
      bx.lineCap = 'round';
      for (const ex of [-0.34, 0.34]) {                // 눈 둘, 각각 x 자
        const ecx = cx + ex * r, ecy = cy + 0.20 * r, s = r * 0.20;
        bx.beginPath(); bx.moveTo(ecx - s, ecy - s); bx.lineTo(ecx + s, ecy + s); bx.stroke();
        bx.beginPath(); bx.moveTo(ecx + s, ecy - s); bx.lineTo(ecx - s, ecy + s); bx.stroke();
      }
    }
```

- [ ] **Step 7: 테스트를 돌린다**

```bash
cd "$(git rev-parse --show-toplevel)"
tools/g.sh Y58-ROAD-HAZARD
tools/g.sh Y58-ROAD-FIVE-BODIES
tools/g.sh Y58-ROAD-ZERO-TEXT
tools/g.sh Y58-ROAD-BOARD
```

Expected: 전부 PASS. `Y58-ROAD-BOARD`가 "교통 NPC 는 둘이다"로 실패하면 그 단언은
`road.npc`만 세는 것이므로 그대로 두고(xx 액터는 `road.hazard`로 따로 산다), 대신
`Y58-ROAD-FIVE-BODIES`가 다섯 몸을 잰다.

- [ ] **Step 8: 커밋**

```bash
cd "$(git rev-parse --show-toplevel)"
git add engine.js app.js engine.test.js
git commit -m "feat(y58): 눈에 xx 를 그린 위험 액터 — 조심(C)에 실질을 준다

드럼은 결정적 시간표라 조심이 계산으로 환원된다. 이 액터는 예고 없이 차선을 바꾼다
(깜빡이 있는 동료와의 대비). 예측 불가는 플레이어에게만이고 일정은 시드 결정적이라
Y58-ROAD-SEED-PURE 가 그대로 산다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>"
```

---

### Task 14: L3 완료 게이트 — 전면 재측정

**Files:**
- Modify: `tools/y58-admits-sweep.mjs` (포켓 null 사유 내역 추가)

**Interfaces:**
- Consumes: Task 10의 스윕 도구, Task 0의 기준선
- Produces: L3 최종 보고 수치

- [ ] **Step 1: 포켓 null 사유를 세는 절을 스윕에 더한다**

`tools/y58-admits-sweep.mjs`의 마지막에 추가:

```javascript
// --- 포켓 null 사유 내역 (L3) ---
// 41.7% 라는 옛 총계 대신 사유별로 센다. ±2 승격은 "후보가 벽" 사유를 없애고,
// 실선 마스크는 **새 사유를 더한다** — 총계만 보면 둘이 상쇄돼 아무것도 안 보인다.
let gateBeats = 0, nullWall = 0, nullDist = 0, nullSolid = 0, real = 0;
for (const seed of admitted) {
  const P = E.parkStart(E._parkRoadBuild(E._parkRoadCell(seed)));
  for (let t = 0; t < 40 && !P.over; t++) {
    if (E._parkRoadGateBeat(P.st)) {
      gateBeats++;
      const st = P.st, n = st.N;
      const cand = { x: st.park.road.pocketX, y: st.pos[0].y };
      const pk = E._parkRoadPocket(st);
      if (pk) real++;
      else if (cand.x < 0 || cand.y < 0 || cand.x >= n || cand.y >= n
               || st.wall.has(cand.y * n + cand.x)) nullWall++;
      else if (Math.abs(st.pos[0].x - cand.x) + Math.abs(st.pos[0].y - cand.y) > 1
               || Math.abs(st.pos[1].x - cand.x) + Math.abs(st.pos[1].y - cand.y) > 1) nullDist++;
      else nullSolid++;
    }
    E.parkStep(P, 'stay');
  }
}
console.log('');
console.log(`=== 포켓 null 사유 (차단 박자 ${gateBeats} 회) ===`);
console.log(`  non-null      ${real}`);
console.log(`  벽            ${nullWall}   <- +-2 승격이 없애려는 사유 (기준선 27.8%)`);
console.log(`  사정거리      ${nullDist}`);
console.log(`  실선 차단     ${nullSolid}   <- L3 가 새로 더한 사유`);
```

- [ ] **Step 2: 전면 재측정을 돌린다**

```bash
cd "$(git rev-parse --show-toplevel)"
node tools/y58-admits-sweep.mjs 2>&1 | tee /tmp/y58-l3-after.txt
node tools/y58-oracle-invariance.mjs | tee /tmp/y58-oracle-l3.txt   # 참고용 — L3 는 물리를 바꾸므로 달라야 정상
```

- [ ] **Step 3: 게이트 전체를 돌린다**

```bash
cd "$(git rev-parse --show-toplevel)"
tools/g.sh Y58-ROAD 2>&1 | tee /tmp/y58-l3-gates.txt
tools/g.sh PARK-ROAD-BLINKER
tools/g.sh PARK-SHIP-SEED-ROBUST
node engine.test.js 2>&1 | tail -25
```

Task 0의 `/tmp/y58-baseline-gates.txt`와 **실패 이름**을 비교한다 — 수만 비교하면
다른 실패가 들어온 걸 놓친다.

- [ ] **Step 4: 폐기 게이트 대체가 실제로 섰는지 센다**

```bash
cd "$(git rev-parse --show-toplevel)"
echo "삭제 전(기준선) Y58 게이트 수:"; grep -c "test('Y58-ROAD" /tmp/y58-baseline-gates.txt 2>/dev/null || git show HEAD~10:engine.test.js 2>/dev/null | grep -c "test('Y58-ROAD" || echo "확인 불가 — git log 로 L3 이전 커밋을 찾아 세어라"
echo "지금 Y58 게이트 수:"; grep -c "test('Y58-ROAD" engine.test.js
```

**지금 수가 이전보다 적으면 커버리지가 줄었다는 뜻이다.** MEDIAN-DASH/LR-LEGAL 둘을
지웠고 EDGE-DASH-SOLID/SOLID-BINDS-BOTH/GATE-CLOSES-WALKER-ONLY 셋을 세웠으므로
순증이어야 한다.

- [ ] **Step 5: 커밋**

```bash
cd "$(git rev-parse --show-toplevel)"
git add tools/y58-admits-sweep.mjs
git commit -m "tools(y58): 포켓 null 사유를 셋으로 쪼개 센다 — L3 완료 판정

총계(옛 41.7%)만 보면 +-2 승격이 없앤 사유와 실선이 더한 사유가 상쇄돼 안 보인다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>"
```

- [ ] **Step 6: 결과를 보고한다**

단위와 시드 범위를 붙여 다음을 보고한다:

- 보드: `N=7` → `N=12`, 차선 3 → 5(`x=3..7` 연속)
- `admits`: L2 값 → L3 값
- 포켓: `non-null` / `벽` / `사정거리` / `실선 차단` 네 수 (기준선 41.7% null, 그중 27.8%가 벽)
- `CN-DISJOINT`: `posed`/`disjoint` — L2 값과 비교. **`posed`가 40 아래로 떨어졌으면
  그건 게이트 실패이자 이 설계의 반증이다.** 되돌리지 말고 수치를 보고한다.
- `Y58-ROAD-SOLID-BINDS-BOTH`와 `GATE-CLOSES-WALKER-ONLY`: 둘 다 PASS인가 (비대칭이 섰는가)
- Y58 게이트 총 개수: 이전 → 지금 (순증이어야 한다)
- 새로 red가 된 게이트가 있으면 이름과 메시지 그대로

---

## 층 순서 요약

```
Task 0   기준선 기록                      ← 건너뛰면 아무것도 증명 못 한다
Task 1~6 L1 화면 (엔진 0줄)
Task 7   L1 완료 게이트 — 오라클 sha256 불변   ← FAIL 이면 L2 로 안 넘어간다
Task 8~9 L2 엔진 결함 수리 (기하 불변)
Task 10  L2 완료 게이트 — admits 재측정        ← 이 수치가 L3 의 기준선이다
Task 11  L3 기하 + 모서리 분리선 (실선은 동료도 구속)
Task 12  L3 포켓 ±2 승격 + 마스크 존중
Task 13  L3 xx 위험 액터
Task 14  L3 완료 게이트 — 전면 재측정
```

**요청받은 열 개가 전부 들어 있다.** 이월된 것은 없다.
