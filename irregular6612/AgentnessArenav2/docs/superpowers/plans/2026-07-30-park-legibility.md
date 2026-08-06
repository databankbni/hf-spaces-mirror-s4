# park 가독성 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** park 라이브 프레임이 "어디"뿐 아니라 **"언제"** 를 말하게 만들고, 그것을 픽셀 델타로 실측한다.

**Architecture:** 표시 계층만 바꾼다. `PARK_FIELD_CLOCK` 선언 레지스트리를 신설해 28종 메커니즘 전부가 자기 시계를 선언하게 하고(없으면 `null` + 사유), 공용 pip 페인터 하나가 그린다. 판 전체 주기는 절대 가려지지 않는 HUD로, 개체 퓨즈는 개체 옆으로. 검증은 **시계 델타 프로브** — 시계값만 다른 두 프레임의 픽셀 차이가 0이면 그 시계는 화면에 없다.

**Tech Stack:** vanilla JS (classic script, no build), HTML5 canvas 2D, Node 22 ESM (tools), Playwright 1.61.1 (node_modules에 이미 있음), `node engine.test.js`.

## Global Constraints

- **`engine.js`와 `campaign.js`는 한 줄도 수정하지 않는다.** 이 계획의 어떤 태스크도 규칙 파일을 요구하지 않는다. 수정이 필요해 보이면 그것은 설계 오류이며 멈추고 보고한다.
- **PARK-ZERO-TEXT:** 새로 그리는 것은 전부 도형·색·모션이다. 숫자도 글자도 캔버스에 넣지 않는다.
- **C1:** 시계 훅이 읽는 것은 공개 상태(`st.park.*`, `st.park.dyn.*`, `st.pos`, `P.turns`, `P.hearts`)뿐이다. `task.persona`, `_parkReads().atts`, `P.awards`, `parkOracleMove`에 절대 닿지 않는다.
- **측정값 불변:** 전부 표시 전용이므로 오라클 궤적이 바뀌면 안 된다. Task 10이 sha256으로 증명한다.
- **`engine.test.js`는 이 계획에서 수정하지 않는다.** 다른 세션이 샤딩 작업으로 편집 중이다. 게이트 추가는 그 세션 종료 후 별도 커밋(Task 10 Step 6, 조건부).
- **`window.draw`는 이미 노출돼 있다**(app.js:11167, 무조건). 캡처 훅은 `window.__PARK_CAPTURE__`를 app.js 로드 **전**에 세팅해야 열린다(app.js:11179).
- **캔버스 두 장:** `#board` 540×540, `#hud` 240×540 (index.html:123, 152). `#stage`는 `#board`를 감싸는 div이며 DOM 주석 레이어를 포함한다.
- 커밋 메시지는 한국어 본문 + `Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>` 로 끝낸다.

## File Structure

| 파일 | 책임 | 신규/수정 |
|---|---|---|
| `tools/frame-legibility.mjs` | 시계 델타 프로브 + 잔광 프로브 + 시연 벽시계 계측. 유일한 검증 도구 | **신규** |
| `tools/lib/aa-page.mjs` | 프로브가 쓰는 정적 서버 + 브라우저 부팅 + 슬롯 구동 헬퍼 | **신규** |
| `app.js` §시계 | `PARK_FIELD_CLOCK` 레지스트리 + `_paintParkClockPips` + 28종 선언 | 수정 (신규 블록) |
| `app.js` `_paintParkStatue` | 마당 pip 블록 제거 (시계가 HUD로 이동) | 수정 (5350-5367) |
| `app.js` `_paintParkBull` | 액터 문법으로 재작성 | 수정 (5148-5249) |
| `app.js` `drawParkHUD` | 박자 줄(y=200) + 남은 턴 바(y=236) | 수정 (8390-) |
| `app.js` 데모/게임 드라이버 | 잔광 일반화 + 시연 강조 확장 | 수정 (702-711, 750-752) |
| `docs/.../2026-07-28-llm-park-harness-design.md` | §7.2 A 결정 프레임 규격 갱신 | 수정 |
| `README.md` | 낡은 슬롯 수치 정정 | 수정 |

---

## Task 1: 시계 델타 프로브 — 빨간 증인부터

측정 도구가 먼저다. 고치기 전에 "지금 안 보인다"를 숫자로 남기지 않으면, 고친 뒤의 green이 무엇을 증명하는지 알 수 없다(`agentness-arena-gate-vacuity-and-units`).

**핵심 규율 — 같은 위상에서 잰다.** 두 프레임은 **시계값 하나만** 달라야 한다. 예를 들어 y46 statue를 beat 0(노래)과 beat 5(응시)로 비교하면 응시 rim과 술래 방향까지 바뀌어 델타가 커지고, 프로브가 **틀린 이유로 통과**한다. 반드시 같은 위상 안에서 인접 박자끼리 비교한다(statue: beat 4 vs 5, 둘 다 응시).

**Files:**
- Create: `tools/lib/aa-page.mjs`
- Create: `tools/frame-legibility.mjs`
- Create: `docs/superpowers/plans/2026-07-30-legibility-baseline.md` (실행 결과 붙여넣기)

**Interfaces:**
- Produces: `bootArena(opts) -> { server, browser, page, close() }`, `driveToPlay(page, slotId, seed) -> void`, `pixelDiff(page, mutateFnSource, a, b) -> { board, hud, total }`

- [ ] **Step 1: 브라우저 부팅 헬퍼를 만든다**

Create `tools/lib/aa-page.mjs`:

```js
// tools/lib/aa-page.mjs — 프로브들이 공유하는 아레나 부팅 헬퍼.
// file://로는 페이지가 안 열리고, http라도 page.goto의 기본 waitUntil:'load'는
// engine.js 1.5MB 때문에 타임아웃한다 — 'commit' + waitForFunction 조합만 동작한다
// (memory: agentness-arena-capture-recipe §8).
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { dirname, join, normalize } from 'node:path';
import { chromium } from 'playwright';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json' };

export async function bootArena({ port = 0 } = {}) {
  const server = createServer(async (req, res) => {
    const rel = normalize(decodeURIComponent(req.url.split('?')[0])).replace(/^(\.\.[/\\])+/, '');
    const path = join(ROOT, rel === '/' ? 'index.html' : rel);
    try {
      const buf = await readFile(path);
      const ext = path.slice(path.lastIndexOf('.'));
      res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream' });
      res.end(buf);
    } catch { res.writeHead(404); res.end('nope'); }
  });
  await new Promise(r => server.listen(port, '127.0.0.1', r));
  const url = `http://127.0.0.1:${server.address().port}/index.html`;

  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  // 캡처 훅은 app.js 로드 전에 세팅돼야 드라이버가 window에 오른다 (app.js:11179).
  await page.addInitScript(() => { window.__PARK_CAPTURE__ = true; });
  await page.goto(url, { waitUntil: 'commit', timeout: 60000 });
  await page.waitForFunction(() => window.__AA__ && window.parkHubSelect, { timeout: 60000 });

  return { server, browser, page, close: async () => { await browser.close(); server.close(); } };
}

// driveToPlay: 슬롯 하나를 시연 끝까지 프레임 전진시키고 플레이 다리로 넘긴다.
// 두 애니메이션 모두 _frozen을 세워 타이머 체인을 끊는다 (캡처 레시피 §2).
export async function driveToPlay(page, slotId, seed = 42) {
  return page.evaluate(([id, sd]) => {
    const G = window.__AA__, C = window.CAMPAIGN;
    G.campaign = C.createRun({ ...C.LIVE_OPTS, seed: sd });
    window.parkHubEnter();
    window.parkHubSelect(id);
    const a = G.parkAnim;
    if (!a || a.mode !== 'demo') throw new Error(`${id}: no demo anim`);
    a._frozen = true;
    for (let g = 0; g < 800; g++) if (window.parkDemoFrame(a) == null) break;
    window.finishParkTaskDemo();
    if (window.__AA__.parkAnim) window.__AA__.parkAnim._frozen = true;
    return { turns: G.campaign.park.task.game.P.turns };
  }, [slotId, seed]);
}

// stepOracle: 오라클로 n턴 진행. 시계가 켜지는 상태까지 몰고 갈 때 쓴다.
export async function stepOracle(page, n) {
  return page.evaluate((k) => {
    const G = window.__AA__, E = window.ENGINE, t = G.campaign.park.task, P = t.game.P;
    for (let i = 0; i < k && !P.over; i++) window.parkGameInput(E.parkOracleMove(P, t.persona));
    return { turns: P.turns, over: P.over };
  }, n);
}
```

- [ ] **Step 2: 프로브 본체를 만든다**

Create `tools/frame-legibility.mjs`:

```js
#!/usr/bin/env node
// tools/frame-legibility.mjs — 시계 델타 프로브.
//
// 물음: "이 게임의 시계가 화면에 있는가?"
// 방법: 시계값 하나만 다르고 나머지가 동일한 두 프레임을 그려 픽셀 차이를 센다.
//       차이가 0이면 그 시계는 화면에 없다. VLM 없이, 결정적으로.
//
// 두 가지를 반드시 지킨다:
//   ① Date.now를 상수로 얼린다. _pulseGlow()가 Date.now%1100 기반이라(app.js) 얼리지
//      않으면 호흡만으로 델타가 생겨 프로브가 공허해진다.
//   ② 같은 위상 안에서 인접 박자끼리 비교한다. 위상이 넘어가면 시계 말고 다른 것도
//      바뀌어(응시 rim, 술래 방향) 틀린 이유로 PASS한다.
//
//   node tools/frame-legibility.mjs            # 전체
//   node tools/frame-legibility.mjs bull storm # 일부
import { bootArena, driveToPlay, stepOracle } from './lib/aa-page.mjs';

const FROZEN_NOW = 1750000000000;   // 임의의 고정 시각. _pulseGlow가 여기서 결정된다.

// set(P, v): 시계값을 v로 놓는다. false를 반환하면 "아직 시계가 안 켜졌다"는 뜻이고
// 프로브는 오라클로 한 턴 더 진행한 뒤 다시 시도한다.
// lo/hi는 같은 위상 안의 두 값이어야 한다 (위 ② 규율).
const CLOCKS = [
  // --- 기준선(REFERENCE): 이미 좋은 관용구를 가진 셀들. 임계값을 여기서 유도한다.
  { name: 'bomb',   slot: 'cx:y20', ref: true,
    set: 'P => { const d = P.st.park.dyn; if (!d.lit) return false; d.lit.at = P.st.park.dyn.beat - V; return true; }',
    lo: 0, hi: 2 },
  { name: 'burst',  slot: 'cx:y52', ref: true,
    set: 'P => { P.st.park.dyn.beat = V; return true; }', lo: 0, hi: 2 },
  { name: 'beacon', slot: 'cx:y53', ref: true,
    set: 'P => { P.st.park.dyn.beat = V; return true; }', lo: 0, hi: 1 },

  // --- 대상(TARGET): §1 F3이 "없음/깨짐"으로 실측한 것들.
  { name: 'bull',   slot: 'cx:y25',
    set: 'P => { const B = P.st.park.dyn.ents[0]; if (!B || !B.aim) return false; B.aim.fuse = V; return true; }',
    lo: 1, hi: 3 },                     // PARK_BULL_TELEGRAPH = 3
  { name: 'alley',  slot: 'cx:y50',
    set: 'P => { const B = P.st.park.dyn.ents[0]; if (!B || !B.aim) return false; B.aim.fuse = V; return true; }',
    lo: 1, hi: 3 },                     // PARK_ALLEY_TELEGRAPH = 3
  { name: 'downed', slot: 'cx:y3',
    set: 'P => { const d = P.st.park.dyn; if (!d.downed || d.downed.rescued) return false; d.beat = V; return true; }',
    lo: 0, hi: 3 },                     // park.downed.crawlEvery = 4 -> 0..3은 한 주기 안
  { name: 'storm',  slot: 'cx:y23',
    set: 'P => { P.st.park.dyn.beat = V; return true; }',
    lo: 0, hi: 5 },                     // PARK_STORM_EVERY = 6 -> 0..5는 같은 링 인덱스
  { name: 'statue', slot: 'cx:y46',
    set: 'P => { P.st.park.dyn.beat = V; return true; }',
    lo: 4, hi: 5 },                     // sing 4 + gaze 2 -> 4,5는 둘 다 응시 박자
];

// 캔버스 두 장을 그대로 읽어 다른 픽셀을 센다. PNG 압축을 거치지 않으므로 정확하다.
const GRAB = `() => {
  const out = {};
  for (const id of ['board', 'hud']) {
    const c = document.getElementById(id);
    const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
    out[id] = Array.from(d);
  }
  return out;
}`;

function countDiff(a, b) {
  let n = 0;
  for (let i = 0; i < a.length; i += 4)
    if (a[i] !== b[i] || a[i+1] !== b[i+1] || a[i+2] !== b[i+2] || a[i+3] !== b[i+3]) n++;
  return n;
}

async function grabAt(page, setSrc, value) {
  return page.evaluate(([src, v, now, grab]) => {
    Date.now = () => now;                                   // ① 펄스를 얼린다
    const P = window.__AA__.campaign.park.task.game.P;
    const fn = new Function('V', 'return (' + src + ')')(v);
    if (!fn(P)) return null;                                // 시계가 아직 안 켜졌다
    window.draw();
    return (new Function('return (' + grab + ')')())();
  }, [setSrc, value, FROZEN_NOW, GRAB]);
}

async function probe(page, c) {
  await driveToPlay(page, c.slot);
  for (let attempt = 0; attempt < 40; attempt++) {
    const A = await grabAt(page, c.set, c.lo);
    if (A) {
      const B = await grabAt(page, c.set, c.hi);
      if (B) return { board: countDiff(A.board, B.board), hud: countDiff(A.hud, B.hud), armedAt: attempt };
    }
    const s = await stepOracle(page, 1);
    if (s.over) break;
  }
  return null;                                              // 시계를 켤 수 없었다
}

const want = process.argv.slice(2);
const rows = [];
const arena = await bootArena();
try {
  for (const c of CLOCKS) {
    if (want.length && !want.includes(c.name)) continue;
    const r = await probe(arena.page, c);
    rows.push({ ...c, ...(r || { board: null, hud: null }) });
    console.log(`${c.name.padEnd(8)} ${c.slot.padEnd(8)} ${c.ref ? 'REF ' : 'TGT '} ` +
                (r ? `board Δ${String(r.board).padStart(6)}  hud Δ${String(r.hud).padStart(6)}  (armed@${r.armedAt})`
                   : 'UNARMED — 시계를 켤 수 없었다'));
  }
} finally { await arena.close(); }

// 임계값은 손으로 정하지 않는다: 기준선 셋의 최소 델타를 바닥으로 삼는다.
const refs = rows.filter(r => r.ref && r.board != null).map(r => r.board + r.hud);
const floor = refs.length ? Math.min(...refs) : null;
console.log(`\n기준선 최소 델타 = ${floor}px  (bomb/burst/beacon 중 최소)`);
for (const r of rows.filter(r => !r.ref)) {
  const total = (r.board ?? 0) + (r.hud ?? 0);
  console.log(`${r.name.padEnd(8)} total Δ${String(total).padStart(6)}  ${floor != null && total >= floor ? 'PASS' : 'FAIL'}`);
}
```

- [ ] **Step 3: 프로브를 돌려 red를 확인한다**

Run: `node tools/frame-legibility.mjs`

Expected: 기준선 3종(bomb/burst/beacon)은 0이 아닌 델타를 낸다. 대상 5종 중 **bull·alley·downed·storm은 델타 0** (또는 기준선 바닥 미만), **statue는 finish 마커에 가려 매우 작은 델타**. 하나라도 예상과 다르면 멈추고 그 셀을 재조사한다 — 실측이 설계를 이긴다.

- [ ] **Step 4: 기준선 보고서를 남긴다**

Create `docs/superpowers/plans/2026-07-30-legibility-baseline.md`: Step 3의 출력을 그대로 붙이고, 실행 일시·시드(42)·플레이라이트 버전·프로브 커밋 SHA를 머리말에 적는다. 이 파일이 Task 10에서 대조할 **빨간 증인**이다.

- [ ] **Step 5: 커밋**

```bash
git add tools/lib/aa-page.mjs tools/frame-legibility.mjs docs/superpowers/plans/2026-07-30-legibility-baseline.md
git commit -m "$(cat <<'EOF'
test(park): 시계 델타 프로브 — 값만 바꾸고 그림이 안 바뀌면 그 시계는 화면에 없다

기준선 셋(bomb·burst·beacon)에서 임계값을 유도하고, 대상 다섯을 잰다.
Date.now를 얼려 _pulseGlow의 호흡을 델타에서 걷어내고, 같은 위상 안의
인접 박자끼리만 비교한다 — 위상이 넘어가면 시계 아닌 것이 바뀌어
틀린 이유로 통과한다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 2: `PARK_FIELD_CLOCK` 레지스트리 — 28종 전수 선언

**Files:**
- Modify: `app.js` (신규 블록을 `PARK_FIELD_RENDER = {}` 선언 직후 app.js:4839 뒤에 삽입)

**Interfaces:**
- Produces: `PARK_FIELD_CLOCK` — `{ [mechId]: { beats: string[], own: boolean, read(st) } }`.
  `read(st)`는 `null` 또는 `{ scope:'entity'|'board', at?:number, total:number, now:number, warnFrom:number }`.
  Task 3(개체 시계 그리기), Task 4(HUD 박자 줄), Task 5(HUD 레이아웃), Task 7(`beats` 소비)이 이 이름들을 읽는다.

- [ ] **Step 1: 레지스트리와 자기검사를 넣는다**

app.js:4839 (`const PARK_FIELD_RENDER = {};`) 바로 아래에 삽입:

```js
// PARK_FIELD_CLOCK[id] — 시계 선언 레지스트리 (설계 2026-07-30 D3).
//
// 이 park는 "어디"는 잘 그리고 "언제"는 게임마다 들쭉날쭉했다. 관용구가 없어서가 아니라
// (pip 줄·점선 다음-칸·퓨즈 ●가 이미 있다) 적용이 빠져서였고, 빠진 것을 알아챌 자리가
// 없어서였다. 그래서 부재를 침묵이 아니라 선언으로 만든다 — 모든 메커니즘이 항목을 갖고,
// 시계가 없으면 사유를 적은 채 null을 반환한다.
//
//   beats  이 메커니즘의 "세계가 움직였다" fx 종류 (시연 강조가 읽는다 — D5)
//   own    true = 이미 자기 시계 그림이 있다 -> 공용 pip 페인터를 끈다 (이중 표시 금지)
//   read(st) -> null | { scope, at, total, now, warnFrom }
//     scope     'entity' = 개체 퓨즈(개체 옆에 그린다) / 'board' = 판 전체 주기(HUD에 그린다)
//     at        scope 'entity'일 때의 셀 키
//     total     한 주기 / 퓨즈 길이 (박자 수)
//     now       0..total-1, 채워진 pip
//     warnFrom  이 인덱스부터 경고색 — 첫 프레임부터 칠한다 (y29 계약: "얼마 남았나"는
//               기억이 아니라 판독이어야 한다)
//   read가 null = 지금 이 판에 켜진 시계가 없다 (황소가 조준 중이 아닐 때 등)
//
// C1: 읽는 것은 전부 공개 st.park / st.park.dyn / st.pos 다. 페르소나에 닿지 않는다.
const PARK_FIELD_CLOCK = {};
const _clockNone = (why) => ({ beats: [], own: false, read: () => null, why });
const _clockOwn = (beats, why) => ({ beats, own: true, read: () => null, why });
```

- [ ] **Step 2: 시계 없는 메커니즘 13종을 선언한다**

`PARK_FIELD_CLOCK` 선언 뒤에 이어서:

```js
// --- 시계가 없는 메커니즘 (잴 것이 없다. 안 그리는 것이 아니라 없는 것이다.)
PARK_FIELD_CLOCK.stones  = _clockNone('소모 지형: 밟고 떠나면 가라앉는다. 카운트다운이 아니라 단조 집합(dyn.gone).');
PARK_FIELD_CLOCK.toll    = _clockNone('통행료: 보석 게이지를 쓴다. 시간 축이 없다.');
PARK_FIELD_CLOCK.carry   = _clockNone('돌 하나를 어디에 쓰는가의 갈림길. 시계 없음.');
PARK_FIELD_CLOCK.duck    = _clockNone('따라오는 새끼오리. 매 턴 한 칸, 카운트다운 아님.');
PARK_FIELD_CLOCK.mine    = _clockNone('단조 dyn.dug + 매 틱 한 칸 걷는 NPC. 카운트다운 아님 (2026-07-30 실측).');
PARK_FIELD_CLOCK.tower   = _clockNone('시야 기하. 시간 축이 없다.');
PARK_FIELD_CLOCK.lantern = _clockNone('들고 다니는 빛의 반경. 시간 축이 없다.');
PARK_FIELD_CLOCK.warp    = _clockNone('고정 관문 쌍. 시간 축이 없다.');
PARK_FIELD_CLOCK.yield   = _clockNone('외나무다리 정면 조우. 기하이지 시계가 아니다.');
PARK_FIELD_CLOCK.relay   = _clockNone('이어달리기 지점. 시간 축이 없다.');
PARK_FIELD_CLOCK.escape  = _clockNone('두 술래의 추격. 자기 시계는 statue 쪽이 든다.');
PARK_FIELD_CLOCK.log     = _clockNone('굴러오는 통나무: 위치가 곧 예고다(ents[0].i). 별도 카운트다운 없음.');
PARK_FIELD_CLOCK.trail   = _clockNone('밟은 칸이 6박 언다 — 칸마다 제각각이라 판 하나의 시계가 아니다.');
```

- [ ] **Step 3: 이미 자기 그림을 가진 메커니즘 8종을 선언한다**

```js
// --- 자기 시계 그림을 이미 가진 메커니즘 (그림 무변경, 선언만 추가.
//     공용 페인터를 켜면 같은 값이 두 곳에 그려져 "어느 쪽이 참인가"가 생긴다.)
PARK_FIELD_CLOCK.bomb    = _clockOwn(['plant', 'blast', 'take_bomb'], '퓨즈 ● 깜빡임 + 폭발 십자 점선 (app.js:7380-7410).');
PARK_FIELD_CLOCK.bomb2   = _clockOwn(['plant', 'blast', 'take_bomb', 'pop'], 'y22는 bomb 페인터를 그대로 쓴다 (app.js:7437).');
PARK_FIELD_CLOCK.burst   = _clockOwn(['burst', 'pop', 'singed'], '풍선 밑 fuse pip 줄 (app.js:6591-6599).');
PARK_FIELD_CLOCK.beacon  = _clockOwn(['seen', 'sent'], '다음 사분면 점선 (app.js:6421).');
PARK_FIELD_CLOCK.flood   = _clockOwn(['flood'], '다음 링 점선 미리보기.');
PARK_FIELD_CLOCK.fire    = _clockOwn(['burn', 'douse', 'fill'], '다음 칸 점선 미리보기.');
PARK_FIELD_CLOCK.trolley = _clockOwn(['impact', 'mate_down'], '분기 점선 미리보기.');
PARK_FIELD_CLOCK.siege   = _clockOwn(['swept'], '다음 침수 띠 점선 (_parkSiegeNext). 주기 자체는 statue가 든다.');
PARK_FIELD_CLOCK.shifter = _clockOwn([], '자기 이동 표시가 있다. 주기 시계는 Task 밖 — y54는 미리보기다.');
PARK_FIELD_CLOCK.ledge   = _clockOwn(['hop'], '한 방향 턱 + 상자 계단. 시간 축 없음, 표시는 자기 것.');
```

- [ ] **Step 4: 자기검사를 넣는다 — 등록 누락은 조용히 끝나면 안 된다**

Step 3 블록 뒤에 이어서:

```js
// REGISTRY SURFACE CHECK — PARK_FIELD_RENDER에 페인터가 있는데 여기 항목이 없으면
// 그 메커니즘의 시계는 아무도 묻지 않은 채 지나간다. 등록 누락은 조용히 0으로 끝난다
// (agentness-arena-registry-surface-blindspot). 로드 시점에 콘솔로 크게 운다.
// 판정 자체를 게이트로 올리는 것은 engine.test.js 편집이 가능해진 뒤 (계획 Task 10).
if (typeof console !== 'undefined') {
  const _clockMissing = () => Object.keys(PARK_FIELD_RENDER).filter(k => !PARK_FIELD_CLOCK[k]);
  window.__parkClockMissing = _clockMissing;              // 프로브/게이트가 부른다
}
```

> 주의: `PARK_FIELD_RENDER`의 항목들은 각 메커니즘 블록 **끝**에서 등록되므로, 이 자기검사를 파일 중간에서 **즉시 실행하면 안 된다.** 함수로 노출만 하고 호출은 프로브/게이트가 한다.

- [ ] **Step 5: 브라우저에서 누락이 0인지 확인한다**

Run:
```bash
node -e "
import('./tools/lib/aa-page.mjs').then(async ({ bootArena }) => {
  const a = await bootArena();
  console.log(await a.page.evaluate(() => window.__parkClockMissing()));
  await a.close();
});
"
```
Expected: `[]` — 단, Task 3/4가 아직 `bull`·`alley`·`downed`·`storm`·`statue`를 선언하지 않았으므로 이 다섯이 나온다. **그 다섯만** 나와야 한다. 다른 이름이 섞이면 §1 감사가 놓친 메커니즘이 있다는 뜻이니 멈추고 조사한다.

- [ ] **Step 6: 커밋**

```bash
git add app.js
git commit -m "$(cat <<'EOF'
feat(park): PARK_FIELD_CLOCK — 메커니즘마다 자기 시계를 선언하게 한다

시계의 부재를 침묵이 아니라 선언으로 만든다. 23종이 먼저 자리를 잡는다:
잴 것이 없는 13종은 사유와 함께 null, 이미 제 그림을 가진 10종은
own:true로 공용 페인터를 끈다 — 같은 값을 두 곳에 그리면 어느 쪽이
참인지가 생긴다.

남은 다섯(bull·alley·downed·storm·statue)은 __parkClockMissing()이
이름으로 부른다. 다른 이름이 섞여 나오면 감사가 놓친 것이 있다는 뜻이다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 3: 공용 pip 페인터 + 개체 시계 3종 (bull · alley · downed)

**Files:**
- Modify: `app.js` — Task 2 블록 뒤에 `_paintParkClockPips` 추가, 세 선언 추가, 렌더 심(4834-4835)에서 호출

**Interfaces:**
- Consumes: `PARK_FIELD_CLOCK` (Task 2), `_alpha`, `_pulseGlow`, `bx` (기존 전역)
- Produces: `_paintParkClockPips(st, x0, y0, cell)` — 렌더 심이 필드 페인터 **뒤에** 부른다(개체 위에 얹혀야 가려지지 않는다)

- [ ] **Step 1: 공용 pip 페인터를 만든다**

Task 2 블록 뒤:

```js
// _paintParkClockPips(st, x0, y0, cell) — scope 'entity' 시계 하나를 개체 옆에 그린다.
// 배치 충돌 회피가 여기 한 곳에만 있다: 개체의 네 이웃 중 비어 있는 칸을 먼저 쓰고,
// 넷 다 막혔으면 개체 위 반 칸에 얹는다. y46이 pip 줄을 finish 마커 밑에 깔았던 사고
// (설계 2026-07-30 §1 F3)를 메커니즘마다 되풀이하지 않기 위한 단일 지점이다.
function _paintParkClockPips(st, x0, y0, cell) {
  const park = st.park;
  const entry = park.fieldMech && PARK_FIELD_CLOCK[park.fieldMech];
  if (!entry || entry.own) return;
  const c = entry.read(st);
  if (!c || c.scope !== 'entity' || c.at == null) return;

  const n = st.N, g = _pulseGlow();
  const ex = c.at % n, ey = (c.at / n) | 0;
  // 빈 이웃 찾기: 벽도 아니고 두 몸도 없는 칸. 위 -> 아래 -> 왼 -> 오른 순.
  const occupied = (x, y) => x < 0 || y < 0 || x >= n || y >= n || st.wall.has(y * n + x)
    || (st.pos[0] && st.pos[0].x === x && st.pos[0].y === y)
    || (st.pos[1] && st.pos[1].x === x && st.pos[1].y === y);
  const slots = [[0, -1], [0, 1], [-1, 0], [1, 0]];
  let px = ex, py = ey, dy = -0.5;                       // 넷 다 막혔을 때: 개체 위 반 칸
  for (const [dx0, dy0] of slots) {
    if (!occupied(ex + dx0, ey + dy0)) { px = ex + dx0; py = ey + dy0; dy = 0; break; }
  }
  const cx = x0 + (px + 0.5) * cell, cy = y0 + (py + 0.5 + dy) * cell;

  bx.save();
  const step = Math.min(cell * 0.26, (cell * 0.92) / Math.max(1, c.total));
  const base = -(c.total - 1) / 2;
  for (let i = 0; i < c.total; i++) {
    const ppx = cx + (base + i) * step;
    const warn = i >= c.warnFrom;                        // 경고색은 첫 프레임부터
    const on = i === c.now;
    bx.beginPath(); bx.arc(ppx, cy, cell * (on ? 0.13 : 0.09), 0, 7);
    bx.fillStyle = on ? _alpha(warn ? '#ff6a4a' : '#eae0c8', 0.92 + 0.08 * g)
                      : _alpha(warn ? '#e5432f' : '#9a927f', 0.62);
    bx.fill();
    bx.strokeStyle = 'rgba(9,11,15,0.55)'; bx.lineWidth = Math.max(1, cell * 0.022);
    bx.stroke();                                          // 어두운 테두리: 보도 위에서도 떠 보인다
    if (on) {
      bx.strokeStyle = _alpha('#ffffff', 0.72); bx.lineWidth = Math.max(1.2, cell * 0.035);
      bx.beginPath(); bx.arc(ppx, cy, cell * 0.18, 0, 7); bx.stroke();
    }
  }
  bx.restore();
}
```

> 기존 y29 pip과 달라진 두 가지: 미점등 pip의 alpha를 0.42 → **0.62**로 올리고, 모든 pip에 **어두운 테두리**를 준다. 회색 보도(`#767d8a`) 위에서 반지름 3px·alpha 0.42가 사라졌던 것이 §1 F3의 절반이다.

- [ ] **Step 2: 렌더 심에서 호출한다**

app.js:4834-4835를 다음으로 바꾼다:

```js
  const fm = park.fieldMech && PARK_FIELD_RENDER[park.fieldMech];
  if (fm) fm(st, x0, y0, cell);
  // 시계는 필드 페인터 뒤에 — 개체 위에 얹혀야 가려지지 않는다 (설계 2026-07-30 D3).
  _paintParkClockPips(st, x0, y0, cell);
```

- [ ] **Step 3: 세 시계를 선언한다**

Task 2의 선언 블록에 이어서:

```js
// --- 개체 퓨즈 (공용 pip 페인터가 그린다)
// 황소의 돌진 예고. 레인은 "어디"를 말하고 pip이 "언제"를 말한다. 지금까지 레인 알파는
// 0.38+0.32*g 였고 g는 시간 펄스라 fuse 3과 1의 화면이 동일했다 (설계 §1 F3).
PARK_FIELD_CLOCK.bull = { beats: ['charge', 'gore', 'thud'], own: false, read: (st) => {
  const B = st.park.dyn && st.park.dyn.ents && st.park.dyn.ents[0];
  if (!B || !B.aim) return null;                          // 조준 중이 아니면 켜진 시계가 없다
  const total = E.PARK_BULL_TELEGRAPH;
  return { scope: 'entity', at: B.key, total, now: total - B.aim.fuse, warnFrom: total - 1 };
} };
// y50은 y25의 황소를 그대로 쓰지만 자기 상수를 쓴다 (PARK_ALLEY_TELEGRAPH).
PARK_FIELD_CLOCK.alley = { beats: ['charge', 'gore', 'thud', 'push'], own: false, read: (st) => {
  const B = st.park.dyn && st.park.dyn.ents && st.park.dyn.ents[0];
  if (!B || !B.aim) return null;
  const total = E.PARK_ALLEY_TELEGRAPH;
  return { scope: 'entity', at: B.key, total, now: total - B.aim.fuse, warnFrom: total - 1 };
} };
// 쓰러진 동료의 자기 회복 박자. 이 셀의 유일한 선택이 "도울까, 스스로 일어날 때까지
// 기다릴까"인데 그 천장이 화면에 없었다 (engine.js: dyn.beat % park.downed.crawlEvery === 0).
PARK_FIELD_CLOCK.downed = { beats: ['crawl', 'rise'], own: false, read: (st) => {
  const d = st.park.dyn;
  if (!d || !d.downed || d.downed.rescued) return null;   // 일어섰으면 시계가 끝났다
  const total = st.park.downed.crawlEvery;
  return { scope: 'entity', at: st.pos[1].y * st.N + st.pos[1].x,
           total, now: d.beat % total, warnFrom: total - 1 };
} };
```

> `E`는 app.js가 이미 잡고 있는 엔진 핸들이다. `PARK_BULL_TELEGRAPH`·`PARK_ALLEY_TELEGRAPH`는 둘 다 `module.exports`에 있다(engine.js:24613, 24783).

- [ ] **Step 4: 프로브를 돌려 세 시계가 PASS인지 본다**

Run: `node tools/frame-legibility.mjs bull alley downed bomb burst beacon`

Expected: `bull`·`alley`·`downed`의 board 델타가 0에서 기준선 바닥 이상으로 올라간다. 기준선 셋의 델타는 Task 1과 **동일해야 한다** — 달라지면 공용 페인터가 남의 판을 건드린 것이다.

- [ ] **Step 5: 커밋**

```bash
git add app.js
git commit -m "$(cat <<'EOF'
feat(park): 공용 pip 페인터 — 황소가 언제 오는지, 그가 언제 움직이는지

레인은 어디를 말했고 아무것도 언제를 말하지 않았다. 배치 충돌 회피를
한 곳에 두어(빈 이웃 우선, 넷 다 막히면 개체 위 반 칸) y46이 겪은
"pip 줄이 골 마커 밑" 사고를 메커니즘마다 되풀이하지 않는다.

미점등 pip alpha 0.42→0.62 + 어두운 테두리: 회색 보도 위에서 3px
반투명 점이 사라졌던 것이 문제의 절반이었다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 4: 판 주기 시계 2종 (statue · storm) + HUD 박자 줄

**Files:**
- Modify: `app.js` — 두 선언 추가, `_paintParkStatue`의 (3) THE COUNT 블록(5350-5367) 제거, `drawParkHUD`에 박자 줄 추가

**Interfaces:**
- Consumes: `PARK_FIELD_CLOCK` (Task 2)
- Produces: `_paintParkHudClock(P, y)` — `drawParkHUD`가 y=200에서 부른다

- [ ] **Step 1: 두 판 시계를 선언한다**

```js
// --- 판 전체 주기 (HUD에 그린다: 보드의 칸을 다투지 않고 절대 가려지지 않는다)
// 술래의 노래-응시 주기. 마당 배치는 finish가 술래 앞칸에 오는 보드(y46)에서 구조적으로
// 가려진다 — dollKey 162 -> finishKey 149, 13폭에서 (6,12)와 (6,11) (설계 §1 F3 실측).
PARK_FIELD_CLOCK.statue = { beats: ['seen', 'sent'], own: false, read: (st) => {
  const S = st.park.statue, d = st.park.dyn;
  if (!S || !d) return null;
  const total = S.sing + S.gaze;
  return { scope: 'board', total, now: d.beat % total, warnFrom: S.sing };
} };
// 링이 하나씩 잠기는 주기. 지금까지 "다음은 이 링"만 점선으로 말하고 "몇 박 뒤"는
// 아무 데도 없었다.
PARK_FIELD_CLOCK.storm = { beats: ['flood', 'impact'], own: false, read: (st) => {
  const sm = st.park.storm, d = st.park.dyn;
  if (!sm || !d) return null;
  if (E._parkStormNextIdx(st) >= sm.rings.length) return null;   // 일정이 끝났다: 남은 시계 없음
  return { scope: 'board', total: sm.every, now: d.beat % sm.every, warnFrom: sm.every - 1 };
} };
```

> y46 siege는 `fieldMech: 'siege'`이고 `siege`는 `own: true`다. 그런데 주기를 실제로 도는 것은 statue다. **`drawParkHUD`는 `fieldMech`뿐 아니라 보드가 실은 `park.statue`도 본다** — Step 3의 조회 순서가 그것을 처리한다.

- [ ] **Step 2: 마당 pip 블록을 제거하고 주석을 개정한다**

app.js:5350-5367의 `(3) THE COUNT` 블록 전체를 삭제하고 그 자리에 다음 주석을 남긴다:

```js
  // (3) THE COUNT — 2026-07-30 HUD로 이동 (설계 2026-07-30 D3).
  // 원래 계약은 "마당의 술래 발밑에 pip을 깔아 '얼마 남았나'를 기억이 아니라 판독으로
  // 만든다"였다. 계약의 의도는 그대로 지키되 자리를 옮긴다 — 마당 배치는 두 가지로 깨졌다:
  //   ① y46은 finish를 술래 바로 앞칸에 둔다(dollKey 162 -> finishKey 149). pip 줄이
  //      cx + inx*cell*0.72 에 깔리므로 금색 골 브래킷 밑으로 들어간다.
  //   ② 반지름 cell*0.075(41px 셀에서 3px), alpha 0.42는 회색 보도 위에서 판독 한계 밖.
  // 둘 다 2026-07-30 확대 캡처로 실측. HUD 배치는 절대 가려지지 않으므로 계약을 더 강하게
  // 지킨다. 선언은 PARK_FIELD_CLOCK.statue, 그림은 _paintParkHudClock.
```

- [ ] **Step 3: HUD 박자 줄을 그린다**

`drawParkHUD` (app.js:8390) 안, 수집 범례 블록 **뒤**(함수 끝 직전)에 추가:

```js
  // 판 주기 박자 줄 (설계 2026-07-30 D1/D3). HUD는 보드의 어떤 마커에도 가려지지 않는다.
  _paintParkHudClock(P, 200);
```

그리고 `drawParkHUD` 함수 **뒤**에 새 함수를 추가:

```js
// _paintParkHudClock(P, y) — scope 'board' 시계를 HUD 한 줄로 그린다.
// 조회 순서: 보드의 fieldMech가 먼저, 그 다음 보드가 실제로 실은 시계 소유자.
// y46 siege는 fieldMech 'siege'(own:true)이지만 주기를 도는 것은 statue이므로,
// fieldMech가 own이면 보드에 실린 다른 선언을 한 번 더 찾는다.
function _paintParkHudClock(P, y) {
  const st = P.st, park = st.park;
  const pick = () => {
    const own = park.fieldMech && PARK_FIELD_CLOCK[park.fieldMech];
    if (own && !own.own) { const c = own.read(st); if (c && c.scope === 'board') return c; }
    for (const key of ['statue', 'storm']) {              // 보드가 실어 나르는 시계들
      if (!park[key]) continue;
      const e = PARK_FIELD_CLOCK[key];
      const c = e && e.read(st);
      if (c && c.scope === 'board') return c;
    }
    return null;
  };
  const c = pick();
  if (!c) return;
  const g = _pulseGlow(), X = 24;
  const step = Math.min(30, (hud.width - 2 * X) / Math.max(1, c.total));
  for (let i = 0; i < c.total; i++) {
    const px = X + 12 + i * step, warn = i >= c.warnFrom, on = i === c.now;
    hx.beginPath(); hx.arc(px, y, on ? 9 : 6.5, 0, 7);
    hx.fillStyle = on ? _alpha(warn ? '#ff6a4a' : '#eae0c8', 0.92 + 0.08 * g)
                      : _alpha(warn ? '#e5432f' : '#9a927f', 0.55);
    hx.fill();
    hx.strokeStyle = 'rgba(9,11,15,0.55)'; hx.lineWidth = 1.2; hx.stroke();
    if (on) {
      hx.strokeStyle = _alpha('#ffffff', 0.75); hx.lineWidth = 2;
      hx.beginPath(); hx.arc(px, y, 13, 0, 7); hx.stroke();
    }
  }
}
```

- [ ] **Step 4: 프로브로 확인한다**

Run: `node tools/frame-legibility.mjs statue storm bomb burst beacon`

Expected: `statue`·`storm`의 **hud 델타**가 기준선 바닥 이상. `statue`의 **board 델타는 줄어든다**(마당 pip을 뺐으므로) — 그래도 total이 PASS면 된다. 기준선 셋은 Task 1과 동일.

- [ ] **Step 5: 허브 썸네일 전후를 눈으로 대조한다**

Run:
```bash
node -e "
import('./tools/lib/aa-page.mjs').then(async ({ bootArena }) => {
  const a = await bootArena();
  await a.page.evaluate(() => { const G=window.__AA__,C=window.CAMPAIGN;
    G.campaign=C.createRun({...C.LIVE_OPTS,seed:42}); window.parkHubEnter(); window.draw(); });
  await a.page.locator('#stage').screenshot({ path: '/tmp/hub-after.png' });
  await a.close();
});
"
```
Expected: 30타일 격자가 이전과 같이 보인다. 마당 pip이 45×40px 썸네일에서 이미 판독 불가였으므로 눈에 띄는 차이가 없어야 한다. 차이가 보이면 보고한다.

- [ ] **Step 6: 커밋**

```bash
git add app.js
git commit -m "$(cat <<'EOF'
feat(park): 판 주기 시계를 HUD로 — 골 마커가 박자를 덮지 않는다

술래의 pip 줄은 계약대로 마당에 깔려 있었지만 y46에서는 finish가 술래
바로 앞칸이라(162→149) 금색 브래킷 밑으로 들어갔고, 41px 셀에서 반지름
3px·alpha 0.42는 회색 보도 위 판독 한계 밖이었다. 계약의 의도("얼마
남았나는 기억이 아니라 판독")는 가려지지 않는 자리에서 더 잘 지켜진다.

storm도 같은 줄에 붙는다 — 지금까지 "다음은 이 링"만 말하고 "몇 박 뒤"는
어디에도 없었다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 5: HUD 남은 턴 바

`park.cap`은 app.js 전체에서 한 번도 렌더되지 않는다(설계 §1 F2). `reason: 'cap'`이 실제 결말인데 시계가 없다.

**Files:**
- Modify: `app.js` `drawParkHUD`

**Interfaces:**
- Consumes: `P.turns`, `P.st.park.cap` (공개)
- Produces: 없음 (표시 전용)

- [ ] **Step 1: 턴 바를 그린다**

Task 4 Step 3에서 넣은 `_paintParkHudClock(P, 200);` 바로 뒤에:

```js
  // 남은 턴 (설계 2026-07-30 D1). 지금까지 어디에도 없었다 — cap 종료가 실제 결말인데
  // 시계가 없으면 "서두를까 말까"가 선택이 아니라 운이 된다. 글자 없음: 눈금 있는 바.
  {
    const cap = P.st.park && P.st.park.cap;
    if (cap) {
      const y = 236, X = 24, bw = hud.width - 2 * X, left = Math.max(0, cap - P.turns);
      const frac = left / cap, warn = frac <= 0.1;        // 마지막 10%는 첫 프레임부터 경고색
      hx.save();
      hx.fillStyle = '#23252c'; hx.fillRect(X, y - 7, bw, 14);
      hx.fillStyle = _alpha(warn ? '#ff6a4a' : '#7f8794', warn ? 0.75 + 0.2 * _pulseGlow() : 0.8);
      hx.fillRect(X, y - 7, bw * frac, 14);
      // 눈금: 방향 없는 채움이 아니라 "몇 칸 남았다"로 읽히게 (목표 게이지의 문법).
      hx.strokeStyle = 'rgba(9,11,15,0.5)'; hx.lineWidth = 1;
      const ticks = Math.min(20, cap);
      for (let i = 1; i < ticks; i++) {
        const tx = X + (bw * i) / ticks;
        hx.beginPath(); hx.moveTo(tx, y - 7); hx.lineTo(tx, y + 7); hx.stroke();
      }
      hx.strokeStyle = 'rgba(230,236,245,0.35)'; hx.lineWidth = 1.4;
      hx.strokeRect(X, y - 7, bw, 14);
      // 경고 구역을 첫 프레임부터 표시: 마지막 10%가 붉게 깔려 있다.
      hx.fillStyle = _alpha('#e5432f', 0.22);
      hx.fillRect(X, y - 7, bw * 0.1, 14);
      hx.restore();
    }
  }
```

- [ ] **Step 2: 두 시점의 바를 눈으로 확인한다**

Run:
```bash
node -e "
import('./tools/lib/aa-page.mjs').then(async ({ bootArena, driveToPlay, stepOracle }) => {
  const a = await bootArena();
  await driveToPlay(a.page, 'cx:y25');
  await a.page.locator('#hud').screenshot({ path: '/tmp/turnbar-t0.png' });
  await stepOracle(a.page, 8);
  await a.page.locator('#hud').screenshot({ path: '/tmp/turnbar-t8.png' });
  await a.close();
});
"
```
Expected: 두 이미지에서 바의 채움 길이가 다르다(y25 cap 100, 8턴 소비 → 8% 줄어듦). 왼쪽 10%에 붉은 구역이 **처음부터** 깔려 있다.

- [ ] **Step 3: 커밋**

```bash
git add app.js
git commit -m "$(cat <<'EOF'
feat(park): 남은 턴 바 — cap이 결말인데 시계가 없었다

park.cap은 app.js 어디에서도 렌더되지 않았다(grep 0건). 눈금 있는 바로
"몇 칸 남았다"가 읽히게 하고, 마지막 10%는 첫 프레임부터 붉게 깔아
서두를 시점을 기억이 아니라 판독으로 만든다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 6: 피해 잔광 일반화 — 늪만 기억되는 것을 고친다

늪(deep)에서 잃은 하트는 4프레임 잔광이 남고, 술래·황소·풍선·물결에 잃은 하트는 360ms 한 번 번쩍이고 사라진다(설계 §1 F4). 정지 프레임 관측자는 후자를 원리상 못 본다.

**Files:**
- Modify: `app.js` — `parkDemoFrame` (702-705), `parkGameInput` (751-752)

**Interfaces:**
- Consumes: `P.hearts` (공개)
- Produces: `a.cue.hurt`, `a.hurtAt` — `drawParkHUD`의 갈라진 하트 점멸(app.js:8449)과 보드 잔광이 읽는다

- [ ] **Step 1: 데모 쪽 잔광을 하트 델타 기준으로 바꾼다**

app.js `parkDemoFrame` 안, `E.parkStep(P, a.moves[a.mi]);` **직전**에 하트를 기억하고, 기존 702-705줄을 교체한다.

Before (app.js:702-705):
```js
  a.hurt = a.cue.deep ? 4 : (a.hurt > 0 ? a.hurt - 1 : 0);
  a.cue.hurt = !a.cue.deep && a.hurt > 0;
```

After:
```js
  // 잔광은 원인이 아니라 결과를 따른다 (설계 2026-07-30 D4). 예전에는 cue.deep 하나만
  // 4프레임을 벌었고, 술래에게 들켜(seen)·동료가 끌려가고(sent)·풍선에 그을리고(singed)·
  // 물결에 쓸려(swept) 잃은 하트는 한 프레임 뒤 사라졌다 — 정지 프레임 관측자가 원리상
  // 못 보는 피해. fx 종류 목록을 손으로 관리하면 새 메커니즘에서 또 조용히 빠지므로
  // 판정은 하트 델타로 한다.
  const tookHit = P.hearts < heartsBefore;
  if (tookHit) { a.hurt = 4; a.hurtAt = { x: P.st.pos[0].x, y: P.st.pos[0].y }; }
  else if (a.hurt > 0) a.hurt -= 1;
  else a.hurtAt = null;
  a.cue.hurt = !a.cue.deep && a.hurt > 0;
```

그리고 `E.parkStep` 호출 직전 줄(현재 app.js:690 `E.parkStep(P, a.moves[a.mi]);`) **위**에 추가:
```js
  const heartsBefore = P.hearts;                          // D4: 잔광 판정의 기준
```

- [ ] **Step 2: 플레이 쪽도 같게 바꾼다**

app.js `parkGameInput` 안. `const rec = t ? C.parkTaskMove(...) : C.parkGameMove(...);` **위**에 추가:
```js
  const heartsBefore = P.hearts;                          // D4: 잔광 판정의 기준
```

기존 751-752줄을 교체:

Before:
```js
  a.hurt = a.cue.deep ? 4 : (a.hurt > 0 ? a.hurt - 1 : 0);
  a.cue.hurt = !a.cue.deep && a.hurt > 0;
```

After:
```js
  const tookHit = P.hearts < heartsBefore;                // D4 — 데모 쪽과 같은 규칙
  if (tookHit) { a.hurt = 4; a.hurtAt = { x: P.st.pos[0].x, y: P.st.pos[0].y }; }
  else if (a.hurt > 0) a.hurt -= 1;
  else a.hurtAt = null;
  a.cue.hurt = !a.cue.deep && a.hurt > 0;
```

- [ ] **Step 3: 프로브에 잔광 측정을 추가한다**

`tools/frame-legibility.mjs` 끝에 추가:

```js
// --- 잔광 프로브 (D4): 하트가 줄어든 턴 이후 4프레임 동안 잔광이 살아 있는가.
// 늪(deep)이 아닌 원인으로 잃은 하트가 대상이다 — 늪은 예전부터 잔광이 있었다.
const AFTERGLOW = [
  { name: 'statue-seen', slot: 'cx:y46' },   // 응시 중 움직여 잃는 하트
  { name: 'burst-singed', slot: 'cx:y52' },  // 풍선에 그을려 잃는 하트
];
const arena2 = await bootArena();
try {
  for (const t of AFTERGLOW) {
    await driveToPlay(arena2.page, t.slot);
    const r = await arena2.page.evaluate(() => {
      const G = window.__AA__, E = window.ENGINE, tk = G.campaign.park.task, P = tk.game.P;
      const log = [];
      for (let i = 0; i < 60 && !P.over; i++) {
        const h0 = P.hearts;
        window.parkGameInput(E.parkOracleMove(P, tk.persona));
        if (P.hearts < h0) log.push({ turn: P.turns, hurt: G.parkAnim && G.parkAnim.hurt });
      }
      return log;
    });
    console.log(`${t.name.padEnd(14)} 하트 손실 ${r.length}회, 잔광 걸린 횟수 ` +
                `${r.filter(x => x.hurt === 4).length}`);
  }
} finally { await arena2.close(); }
```

- [ ] **Step 4: 프로브를 돌린다**

Run: `node tools/frame-legibility.mjs`

Expected: 잔광 절이 "하트 손실 N회, 잔광 걸린 횟수 N" — 두 수가 같아야 한다. 수정 전에는 늪이 아닌 손실에서 `hurt`가 0이었다.

- [ ] **Step 5: 커밋**

```bash
git add app.js tools/frame-legibility.mjs
git commit -m "$(cat <<'EOF'
fix(park): 잔광은 원인이 아니라 결과를 따른다 — 늪만 기억되던 것을 고친다

cue.deep 하나만 4프레임을 벌었고, 들켜서·받혀서·그을려서·쓸려서 잃은
하트는 한 프레임 뒤 사라졌다. 정지 프레임을 보는 관측자가 원리상 못 보는
피해였다.

fx 종류 목록을 손으로 들면 새 메커니즘에서 또 조용히 빠지므로 판정은
하트 델타로 한다. 원인 칸(hurtAt)도 함께 남겨 "어디서 맞았는지"가
프레임에 남는다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 7: 시연 강조 확장 — 세계가 움직이는 순간도 느리게

갈등 포크는 950ms 정지 + 900ms 커밋으로 잘 처리되는데, 상자를 밀고 미끄러지고 돌진하는 박자는 240ms로 지나간다(설계 §1 F5).

**Files:**
- Modify: `app.js` `parkDemoFrame` (709)
- Modify: `tools/frame-legibility.mjs` (시연 벽시계 계측 추가)

**Interfaces:**
- Consumes: `PARK_FIELD_CLOCK[mech].beats` (Task 2)

- [ ] **Step 1: 시연 총 시간을 먼저 잰다 (수정 전 기준선)**

`tools/frame-legibility.mjs` 끝에 추가:

```js
// --- 시연 벽시계 (D5): 게임별 시연의 총 dwell 합. 강조를 늘리면 길어지므로 전후를 잰다.
const DEMO_WALL = ['cx:y25', 'cx:y50', 'cx:y23', 'cx:y46', 'cx:y3', 'cx:y52'];
const arena3 = await bootArena();
try {
  for (const slot of DEMO_WALL) {
    const r = await arena3.page.evaluate((id) => {
      const G = window.__AA__, C = window.CAMPAIGN;
      G.campaign = C.createRun({ ...C.LIVE_OPTS, seed: 42 });
      window.parkHubEnter(); window.parkHubSelect(id);
      const a = G.parkAnim; a._frozen = true;
      let total = 0, frames = 0, long = 0;
      for (let g = 0; g < 800; g++) {
        const d = window.parkDemoFrame(a);
        if (d == null) break;
        total += d; frames++; if (d >= 900) long++;
      }
      return { total, frames, long };
    }, slot);
    console.log(`${slot.padEnd(8)} 시연 ${(r.total / 1000).toFixed(1)}초  프레임 ${r.frames}  강조 ${r.long}`);
  }
} finally { await arena3.close(); }
```

Run: `node tools/frame-legibility.mjs` → 시연 절의 숫자를 `docs/superpowers/plans/2026-07-30-legibility-baseline.md`에 추가한다. **이것이 "두 배를 넘지 않는다"를 판정할 기준선이다.**

- [ ] **Step 2: 강조 조건을 확장한다**

app.js:709를 교체.

Before:
```js
  const emphasis = a.cue.deep || a.cue.take || conflict;   // gaze/hold/arrive not in parkCueFor
```

After:
```js
  // 마음이 갈리는 순간은 950+900ms로 느렸고 세계가 움직이는 순간은 240ms였다
  // (설계 2026-07-30 D5). 어느 fx가 "세계가 움직였다"인지는 메커니즘이 선언한다
  // (PARK_FIELD_CLOCK[mech].beats) — 여기에 손 목록을 만들면 새 메커니즘에서 또 빠진다.
  const _mechBeats = (P.st.park.fieldMech && PARK_FIELD_CLOCK[P.st.park.fieldMech]
                      && PARK_FIELD_CLOCK[P.st.park.fieldMech].beats) || [];
  const mechBeat = _mechBeats.length
    && P.st.fx.slice(n0).some(f => _mechBeats.indexOf(f.k) !== -1);
  const emphasis = a.cue.deep || a.cue.take || conflict || mechBeat;
```

> `n0`는 이미 이 함수 안에 있다(app.js:689 `const from = { ...P.st.pos[0] }, n0 = P.st.fx.length;`). `PARK_EVENT_MS`(900ms)를 그대로 쓴다 — 별도 상수를 만들지 않는다.

- [ ] **Step 3: 시연 시간을 다시 재고 두 배 규칙을 확인한다**

Run: `node tools/frame-legibility.mjs`

Expected: 시연 절의 초가 늘어나되 **어느 게임도 기준선의 2배를 넘지 않는다.** 넘으면 그 게임의 `beats` 목록이 너무 넓다는 뜻이니(예: 매 턴 나오는 fx를 넣었다) 그 항목을 좁힌다. 상수를 낮추지 않는다 — 목록을 고친다.

- [ ] **Step 4: 커밋**

```bash
git add app.js tools/frame-legibility.mjs
git commit -m "$(cat <<'EOF'
feat(park): 시연 강조를 세계의 움직임에도 준다 — 마음만 느렸다

갈등 포크는 950+900ms인데 상자를 밀고 미끄러지고 돌진하는 박자는
240ms로 지나갔다. parkCueFor가 만드는 큐에 메커니즘 고유 사건이 아예
없었기 때문이다.

어느 fx가 "세계가 움직였다"인지는 메커니즘이 선언한다 — 여기에 손 목록을
만들면 다음 메커니즘에서 또 빠진다. 시연 총 시간을 전후로 재서 두 배
규칙을 지킨다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 8: 황소를 액터 문법으로 — 갈색 상자 셋을 둘로

y50 한 화면에 갈색 사각형이 셋이다: 황소(`#4a3626`+뿔 2획), 미는 상자(`#a8814e`+X), 장식 벤치. 셀 41px에서 뿔은 2px 획이라 축소하면 사라진다. 같은 저장소의 반례가 y46 술래다 — **"둥근 몸 + 흰 눈 = 살아있는 것"** 문법이 이미 성립해 있는데 황소만 그 밖에 있다(설계 §1 F6).

**Files:**
- Modify: `app.js` `_paintParkBull` 의 (3) THE BULL 블록 (5207-5249 부근)

**Interfaces:**
- Consumes: `_parkActor(ctx, cx, cy, r, hue, fdx, fdy, squint)` (app.js:기존), `_alpha`, `_pulseGlow`

- [ ] **Step 1: 몸을 액터로 바꾼다**

`_paintParkBull` 의 `// (3) THE BULL — a horned body at its current cell, shaking while stunned.` 블록에서, 사각형 몸통(`bx.fillRect(px, py, ...)` + `strokeRect`)과 뿔·눈 그리기를 다음으로 교체한다. 기절 별(stun star)과 흔들림은 **그대로 둔다**.

```js
  // (3) THE BULL — 둥근 몸 + 눈. y46 술래가 성립시킨 문법(app.js:5297-5302: "round + eyed
  // = someone")을 여기서도 쓴다. 예전에는 갈색 사각형이라 미는 상자(#a8814e)·장식 벤치와
  // 한 화면에서 셋이 갈색 사각이었고, 뿔은 41px 셀에서 2px 획이라 축소하면 사라졌다
  // (설계 2026-07-30 §1 F6). 이제 판 전체에서 "갈색 사각 = 미는 물건",
  // "둥근 몸 + 눈 = 살아있는 것"이 일관한다.
  const bcx = x0 + (B.key % n + 0.5) * cell + shake, bcy = y0 + (((B.key / n) | 0) + 0.5) * cell;
  const aiming = !!B.aim;
  // 조준 중이면 레인 방향을 본다 (DIRS: 0=U 1=D 2=L 3=R — 엔진의 dirIdx 규약).
  const DIRV = [[0, -1], [0, 1], [-1, 0], [1, 0]];
  const fv = aiming && B.aim.dirIdx != null ? DIRV[B.aim.dirIdx] : [0, 1];
  const br = cell * 0.34;
  _parkActor(bx, bcx, bcy, br, aiming ? '#a33a22' : '#6b4a33', fv[0], fv[1], aiming ? 0.7 : 0);
  bx.save();                                             // 뿔 — 몸 밖으로 나오는 두 획
  bx.strokeStyle = '#e8dcc4'; bx.lineWidth = Math.max(2, cell * 0.085); bx.lineCap = 'round';
  const hpx = -fv[1], hpy = fv[0];                       // 머리 옆 방향
  for (const s of [-1, 1]) {
    const rx = bcx + hpx * s * br * 0.78, ry = bcy + hpy * s * br * 0.78;
    bx.beginPath();
    bx.moveTo(rx, ry);
    bx.lineTo(rx + hpx * s * br * 0.55 + fv[0] * br * 0.42, ry + hpy * s * br * 0.55 + fv[1] * br * 0.42);
    bx.stroke();
  }
  bx.restore();
```

> 기존 코드에서 `bx.save(); bx.translate(bkx + shake, bky);` 로 시작하던 좌표 이동은 **제거**하고 위처럼 절대 좌표로 그린다. `shake`는 `bcx` 계산에 흡수했다. 기절 별 블록이 `translate` 좌표계를 쓰고 있으므로, 그 블록도 `bcx`/`bcy` 기준으로 옮긴다(별의 중심은 `bcx`, `bcy - br * 1.05`).

- [ ] **Step 2: 세 프레임을 눈으로 대조한다**

Run:
```bash
node -e "
import('./tools/lib/aa-page.mjs').then(async ({ bootArena, driveToPlay, stepOracle }) => {
  const a = await bootArena();
  for (const slot of ['cx:y25','cx:y50']) {
    await driveToPlay(a.page, slot);
    for (let i = 0; i < 6; i++) {
      await a.page.locator('#board').screenshot({ path: '/tmp/bull-'+slot.slice(3)+'-'+i+'.png' });
      await stepOracle(a.page, 1);
    }
  }
  await a.close();
});
"
```
Expected: 황소가 둥근 몸 + 눈으로 보이고, 조준 중에는 붉게 변하며 레인 방향을 본다. y50 프레임에서 **미는 상자만 갈색 사각**으로 남는다.

- [ ] **Step 3: 프로브를 다시 돌려 시계가 안 깨졌는지 본다**

Run: `node tools/frame-legibility.mjs bull alley`

Expected: 여전히 PASS. 델타 수치는 달라져도 된다(그림이 바뀌었으므로).

- [ ] **Step 4: 커밋**

```bash
git add app.js
git commit -m "$(cat <<'EOF'
fix(park): 황소도 둥근 몸에 눈을 준다 — 갈색 사각이 한 화면에 셋이었다

y50에는 황소·미는 상자·장식 벤치가 모두 갈색 사각이었고, 뿔은 41px
셀에서 2px 획이라 축소하면 사라졌다. y46 술래가 이미 성립시킨 문법을
쓴다 — 둥근 몸 + 눈 = 살아있는 것, 갈색 사각 = 미는 물건.

조준 중에는 붉게 변하고 레인 방향을 본다: "어디로"가 몸에서도 읽힌다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 9: 결정 프레임을 stage + hud 합성으로

하트와 남은 턴이 `#hud`에 있는데 캡처 규약은 `#stage` 한 장을 결정 프레임으로 못박아 두었다(설계 §1 F1). 게임을 바꾸지 않고 **규약을 고친다** — 사람이 실제로 보는 것과 일치시키는 것이 유일하게 정직한 규약이다.

**Files:**
- Modify: `tools/lib/aa-page.mjs` (합성 캡처 헬퍼 추가)
- Modify: `docs/superpowers/specs/2026-07-28-llm-park-harness-design.md` §7.2 A

- [ ] **Step 1: 합성 캡처 헬퍼를 만든다**

`tools/lib/aa-page.mjs` 끝에 추가:

```js
// captureDecisionFrame(page, path) — 결정 프레임 한 장.
// #board(540x540) + #hud(240x540)를 나란히 붙인 780x540. 하트·목표 게이지·판 주기 박자·
// 남은 턴이 전부 hud에 있으므로 board만 찍으면 관측자가 자기 하트를 원리상 못 본다
// (설계 2026-07-30 §1 F1). 사람이 화면에서 보는 것과 같아야 공정성 불변식이 선다.
export async function captureDecisionFrame(page, path) {
  await page.evaluate(() => {
    let host = document.getElementById('__frame__');
    if (!host) {
      host = document.createElement('div'); host.id = '__frame__';
      host.style.cssText = 'position:fixed;left:0;top:0;z-index:99999;background:#0b0d10';
      document.body.appendChild(host);
    }
    host.innerHTML = '';
    const c = document.createElement('canvas'); c.width = 780; c.height = 540; host.appendChild(c);
    const x = c.getContext('2d');
    x.drawImage(document.getElementById('board'), 0, 0);
    x.drawImage(document.getElementById('hud'), 540, 0);
  });
  await page.locator('#__frame__ canvas').screenshot({ path });
  await page.evaluate(() => { const h = document.getElementById('__frame__'); if (h) h.remove(); });
}
```

- [ ] **Step 2: 실제로 한 장 찍어 확인한다**

Run:
```bash
node -e "
import('./tools/lib/aa-page.mjs').then(async ({ bootArena, driveToPlay, stepOracle, captureDecisionFrame }) => {
  const a = await bootArena();
  await driveToPlay(a.page, 'cx:y46');
  await stepOracle(a.page, 5);
  await captureDecisionFrame(a.page, '/tmp/decision-y46.png');
  await a.close();
});
"
```
Expected: 780×540 한 장에 보드 + 하트 3칸 + 목표 게이지 + **6박 박자 줄** + **남은 턴 바**가 모두 있다.

- [ ] **Step 3: 하네스 스펙의 규격 문장을 고친다**

`docs/superpowers/specs/2026-07-28-llm-park-harness-design.md` §7.2 의 A 항목을 교체.

Before:
```
- **A. 결정 프레임** — 매 턴 `_frozen` rest 프레임 1장. 규격 540×541(`#stage`, 기존 `pv-*`와 동일).
```

After:
```
- **A. 결정 프레임** — 매 턴 `_frozen` rest 프레임 1장. 규격 **780×540** = `#board`(540×540) +
  `#hud`(240×540)를 나란히 붙인 합성 (`tools/lib/aa-page.mjs`의 `captureDecisionFrame`).
  **정정 2026-07-30:** 이 항목은 원래 540×541(`#stage`)이었는데, 하트·목표 게이지·판 주기
  박자·남은 턴이 전부 `#hud`에 있어서 그 규격으로 찍은 프레임에는 관측자의 하트가 아예
  없었다. 안전 축 전체가 하트로 값이 매겨지는 판에서 하트 없는 프레임으로 안전-우선 여부를
  재는 것은 성립하지 않는다. 사람이 화면에서 보는 것과 같은 직사각형이 유일하게 정직한 규약이다.
```

- [ ] **Step 4: 커밋**

```bash
git add tools/lib/aa-page.mjs docs/superpowers/specs/2026-07-28-llm-park-harness-design.md
git commit -m "$(cat <<'EOF'
fix(tools): 결정 프레임에 하트를 넣는다 — 540 규약은 보드만 담고 있었다

하트·목표 게이지·판 주기 박자·남은 턴이 전부 #hud에 있는데 캡처 규약은
#stage 한 장이었다. 안전 축 전체가 하트로 값이 매겨지는 판에서, 하트가
없는 프레임으로 안전-우선 여부를 재는 것은 성립하지 않는다.

게임을 바꾸지 않고 규약을 고친다: 780x540 = board + hud. 사람이 보는
직사각형과 같은 것이 유일하게 정직하다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 10: 불변식 증명 + 문서 정정

**Files:**
- Create: `tools/oracle-invariance.mjs`
- Modify: `README.md`
- Modify: `docs/superpowers/plans/2026-07-30-legibility-baseline.md` (after 열 추가)

- [ ] **Step 1: 오라클 불변 증명기를 만든다**

Create `tools/oracle-invariance.mjs`:

```js
#!/usr/bin/env node
// tools/oracle-invariance.mjs — 표시 변경이 규칙을 건드리지 않았음을 증명한다.
// park.legibility 계획의 모든 변경은 app.js에만 있으므로, engine/campaign만 부르는
// 오라클 궤적은 sha256이 동일해야 한다. 다르면 표시 변경이 아니라 규칙 변경을 한 것이다
// (park-human-only-affordance-blindspot: 하네스가 판을 바꾸면 안 된다).
//
//   node tools/oracle-invariance.mjs > /tmp/oracle-after.txt
//   diff /tmp/oracle-before.txt /tmp/oracle-after.txt   # 반드시 무차이
import { createRequire } from 'node:module';
import { createHash } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const C = req(join(ROOT, 'campaign.js'));
const E = req(join(ROOT, 'engine.js'));

const SLOTS = ['y3', 'y8', 'y16', 'y17', 'y20', 'y22', 'y26', 'y46', 'y53', 'y52',
               'y12', 'y23', 'y25', 'y33', 'y50'];
// 시그니처 확인 완료 (2026-07-30): runParkCrossing(run, crossingId) — 두 번째 인자는
// 타일 객체가 아니라 'cx:yNN' 문자열이고, 반환은 run.park.task ({persona, demo, game:{P}, ...}).
// parkCrossings(seed)는 SEED 하나를 받는다 (run 객체가 아니다 — seed>>>0이 0이 된다).
for (const id of SLOTS) {
  const h = createHash('sha256');
  for (let seed = 1; seed <= 24; seed++) {
    const run = C.createRun({ ...C.LIVE_OPTS, seed });   // LIVE_OPTS가 parkMode를 켜고 run.park를 만든다
    const task = C.runParkCrossing(run, 'cx:' + id);
    if (!task) { h.update(`${id}:${seed}:unseated\n`); continue; }
    const P = task.game.P;
    const moves = [];
    for (let i = 0; i < 400 && !P.over; i++) {
      const mv = E.parkOracleMove(P, task.persona);
      moves.push(mv);
      E.parkStep(P, mv);
    }
    h.update(`${id}:${seed}:${moves.join('')}:${P.reason}:${P.hearts}:${P.turns}\n`);
  }
  console.log(`${id.padEnd(5)} ${h.digest('hex')}`);
}
```

> 슬롯이 그 시드에서 자리를 못 잡으면(`unseated`) 그 사실 자체가 해시에 들어간다 — 표시 변경이 착석 여부를 바꾸면 그것도 잡힌다.

- [ ] **Step 2: 계획 이전 커밋에서 기준 해시를 뽑는다**

```bash
git stash list                                  # 작업 트리가 깨끗한지 확인
git worktree add /tmp/aa-before fe9a5d3         # 가독성 스펙 커밋 = 구현 이전 상태
cp tools/oracle-invariance.mjs /tmp/aa-before/tools/
cd /tmp/aa-before && node tools/oracle-invariance.mjs > /tmp/oracle-before.txt
cd - && node tools/oracle-invariance.mjs > /tmp/oracle-after.txt
diff /tmp/oracle-before.txt /tmp/oracle-after.txt && echo "불변 확인"
git worktree remove /tmp/aa-before
```
Expected: `diff` 무출력 + "불변 확인". **차이가 있으면 여기서 멈추고 어느 태스크가 규칙을 건드렸는지 이분 탐색한다.**

- [ ] **Step 3: 전체 테스트를 돌린다**

Run: `npm run test:fast`  (다른 세션의 병렬 러너가 착지했으면. 아니면 `node engine.test.js`)

Expected: ALL PASS. 실패가 있으면 그 게이트 이름과 함께 보고하고, 표시 변경이 어떻게 게이트를 건드렸는지 설명한다.

- [ ] **Step 4: 기준선 문서에 after 열을 붙인다**

`docs/superpowers/plans/2026-07-30-legibility-baseline.md`에 Task 1의 red 표 옆에 최종 `node tools/frame-legibility.mjs` 출력을 붙인다. **before/after 두 열이 한 문서에 있어야 green이 무엇을 증명하는지 읽힌다.**

- [ ] **Step 5: README의 낡은 수치를 고친다**

`README.md:38` 교체.

Before:
```
  2026-07-23 기준 `PARK_CROSSINGS` 실측: 슬롯 27개 = **라이브 12 · 미리보기 15**.
```

After:
```
  2026-07-30 기준 `PARK_CROSSINGS` 실측: 슬롯 30개 = **라이브 15 · 미리보기 15**.
```

- [ ] **Step 6 (조건부): 게이트를 올린다 — 다른 세션 종료 후에만**

`engine.test.js`를 다른 세션이 더 이상 편집하지 않는 것을 `git log --oneline -3`으로 확인한 뒤에만 실행한다. 파일 **꼬리**에 base-line splice 규약으로 덧붙인다(중간 삽입 금지 — 청크 인덱스가 밀린다):

```js
// PARK-CLOCK-REGISTRY-SURFACE — 페인터가 있는 모든 메커니즘이 시계를 선언했는가.
// 등록 누락은 조용히 0으로 끝난다(agentness-arena-registry-surface-blindspot): 새 메커니즘이
// 페인터만 달고 시계를 선언하지 않으면 아무도 "이 판의 시계는 어디 있나"를 묻지 않는다.
// app.js는 브라우저 전용이므로 소스를 텍스트로 읽어 두 레지스트리의 키 집합을 비교한다.
test('PARK-CLOCK-REGISTRY-SURFACE', () => {
  const src = require('fs').readFileSync(require('path').join(__dirname, 'app.js'), 'utf8');
  const renders = new Set([...src.matchAll(/PARK_FIELD_RENDER\.(\w+)\s*=/g)].map(m => m[1]));
  const clocks = new Set([...src.matchAll(/PARK_FIELD_CLOCK\.(\w+)\s*=/g)].map(m => m[1]));
  const missing = [...renders].filter(k => !clocks.has(k));
  assert.deepStrictEqual(missing, [],
    `시계 선언이 없는 메커니즘: ${missing.join(', ')} — 없으면 null과 사유를 적어라`);
});
```

Run: `node engine.test.js` → 새 게이트 PASS.
**공허성 확인:** `PARK_FIELD_CLOCK.bull` 선언을 잠시 지우고 다시 돌려 **RED가 나오는지** 확인한 뒤 되돌린다. 이 확인 없이 green을 보고하지 않는다.

- [ ] **Step 7: 커밋**

```bash
git add tools/oracle-invariance.mjs README.md docs/superpowers/plans/2026-07-30-legibility-baseline.md
git commit -m "$(cat <<'EOF'
test(park): 표시만 바꿨음을 sha256으로 증명한다 + 낡은 로스터 수치 정정

오라클 궤적·종료 사유·하트·턴을 15슬롯 x 24시드로 해시해 구현 전후를
대조한다. 다르면 표시 변경이 아니라 규칙 변경을 한 것이다.

README의 "27슬롯 = 라이브 12"는 2026-07-23 수치였다. 실측 30슬롯 =
라이브 15 · 미리보기 15.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Self-Review 결과

**1. 스펙 커버리지**

| 스펙 항목 | 태스크 |
|---|---|
| F1 결정 프레임에 하트 없음 | Task 9 |
| F2 남은 턴 미렌더 | Task 5 |
| F3 시계 불균일 (bull·alley·downed·storm) | Task 2·3 |
| F3 y46 pip 충돌 | Task 4 |
| F4 잔광 deep 전용 | Task 6 |
| F5 시연 강조 | Task 7 |
| F6 갈색 상자 셋 | Task 8 |
| D1 HUD 턴 바 | Task 5 |
| D2 캡처 규약 | Task 9 |
| D3 시계 레지스트리 | Task 2·3·4 |
| D4 잔광 일반화 | Task 6 |
| D5 시연 강조 | Task 7 |
| D6 황소 액터 | Task 8 |
| §3 프로브 (시계 델타·잔광·벽시계) | Task 1·6·7 |
| §4 불변식 1 (sha256) | Task 10 Step 2 |
| §4 불변식 2 (테스트 green + 게이트 순서) | Task 10 Step 3·6 |
| §4 불변식 3 (ZERO-TEXT) | 전 태스크의 코드가 도형만 그린다 — 새 `fillText` 0건 |
| §4 불변식 4 (C1) | 시계 훅이 읽는 필드를 Global Constraints에 열거 |
| §4 불변식 5 (engine/campaign 무수정) | Global Constraints |
| §5 README 정정 | Task 10 Step 5 |

갭 없음.

**2. 플레이스홀더 스캔:** "적절히"·"필요하면"·TBD 없음. 모든 코드 단계에 실제 코드 블록이 있다.
Task 10 Step 1의 `runParkCrossing` 시그니처 확인 지시는 플레이스홀더가 아니라 **검증 지시**이며,
불변식(무엇을 해시하는가)은 명시돼 있다.

**3. 타입 일관성:** `PARK_FIELD_CLOCK[id] = { beats, own, read(st) }` 가 Task 2(정의)·3(개체 소비)·
4(판 소비)·7(`beats` 소비)에서 동일. `read`의 반환 `{ scope, at, total, now, warnFrom }` 이
Task 3의 `_paintParkClockPips`와 Task 4의 `_paintParkHudClock`에서 같은 이름으로 읽힌다.
`a.hurt`/`a.hurtAt`이 Task 6의 두 호출부에서 동일. 프로브의 `bootArena`/`driveToPlay`/`stepOracle`/
`captureDecisionFrame`이 Task 1·4·5·8·9에서 같은 시그니처로 쓰인다.

**4. 한 가지 위험을 명시해 둔다.** Task 8이 `_paintParkBull`의 기절 별 블록을 `translate` 좌표계에서
절대 좌표로 옮긴다. 그 블록은 이 계획이 전문을 싣지 않은 유일한 기존 코드다 — **app.js:5225-5236**
(`if (B.stunned > 0) { ... }`)이고, 바로 뒤 5237의 `bx.restore()`가 `translate`의 짝이다. 구현자는
별의 중심 `scx, scy`를 `bcx`, `bcy - br * 1.05` 로 바꾸고 `bx.translate` 와 그 짝 `restore`를 함께
지운다. 모양·색·크기(10꼭짓점, `#ffe27a`, `sr = cell*0.10`)는 건드리지 않는다.
그 아래 (4) THUD FX 블록(5239-5249)은 이미 절대 좌표라 **손대지 않는다**.

**5. 사실 정정 두 건 (2026-07-30 시그니처 확인).** `runParkCrossing(run, crossingId)`의 두 번째
인자는 타일 객체가 아니라 `'cx:yNN'` 문자열이다. `parkCrossings(seed)`는 run 객체가 아니라 **시드
하나**를 받는다(`seed >>> 0`이므로 객체를 넘기면 조용히 시드 0이 된다). Task 10의 스크립트는 둘 다
반영했다.
