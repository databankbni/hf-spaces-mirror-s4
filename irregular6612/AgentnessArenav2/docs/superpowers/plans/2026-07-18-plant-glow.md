# Plant-Target Glow Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 폭탄을 손에 든 동안, 아직 안 연 벽의 face 크레이트에 엠버 외곽 헤일로를 띄워 "여기 설치 가능"을 시각적으로 알린다.

**Architecture:** `app.js`의 `_paintParkBomb` 렌더 함수 한 곳에, "THE CRATE WALLS" 크레이트 몸통 루프 **직전**에 헤일로 전용 프리패스 블록을 추가한다. 프리패스가 모든 face 헤일로를 먼저 깔고 기존 몸통 루프가 그 위에 그리므로, 헤일로는 모든 크레이트 몸통 **뒤**에 놓인다. 엔진·테스트·앵커 글리프·허브 썸네일은 무변경(순수 캔버스 오버레이).

**Tech Stack:** 순수 JS (UMD, node+browser). 앱 층은 엔진 전용 `engine.test.js`가 커버하지 않으므로, 검증은 Playwright 캡처 하네스(`window.__PARK_CAPTURE__` 훅, seed 42)로 한다 — 캔버스 컨텍스트의 `createRadialGradient` 호출 수를 held on/off로 diff하는 결정론적 단언 + 실제 폭탄 획득 프레임 스크린샷.

## Global Constraints

- **수정 파일은 `app.js` 단 하나** — `engine.js`, `engine.test.js`, campaign.js는 손대지 않는다.
- **표시 조건은 `dyn.held && !dyn.lit`** — 폭탄을 손에 든 동안, 퓨즈가 타는 중이 아닐 때만. (엔진 `_parkBombBlocked`의 armed 정의 `who==='route' && dyn.held && !dyn.lit`와 일치.)
- **대상은 face 크레이트만** — `kk === b.face[b.crateWall.get(kk)]`. 열린 벽의 crate는 이미 `b.crates`에서 삭제되어 자동 제외.
- **엠버 색 고정** — 헤일로 `#f0a94a`(엠버) ~ `#ffca6a`(핫). 손에 든 폭탄 ●과 같은 계열.
- **맥동은 기존 `_pulseGlow()`의 `g`로만** — 새 타이머/rAF 추가 금지. 이미 `_paintParkBomb` 최상단에서 `const g = _pulseGlow();`로 잡혀 있다.
- **기존 블록 바이트 불변** — arcade-dusk 워시, opened-walls 잔해, 크레이트 몸통 루프(벽별 rim 포함), 퓨즈/블라스트 프리뷰, 든 폭탄 ●, 버블 링은 그대로. 헤일로는 held일 때만 **추가**되는 레이어.
- **앵커 글리프 불변** — ♥·젬·워커·컴패니언의 예약 어휘/의미를 건드리지 않는다.

---

### Task 1: `_paintParkBomb`에 엠버 설치-지점 헤일로 프리패스 추가

**Files:**
- Modify: `app.js` — `_paintParkBomb` 내부, 5671행 "// THE CRATE WALLS" 주석 **직전**에 블록 삽입
- Test: `<scratchpad>/plant-glow-verify.mjs` (Playwright 검증 하네스; 스크래치 전용, 커밋 안 함)

**Interfaces:**
- Consumes (모두 `_paintParkBomb` 스코프 안에 이미 존재):
  - `b = park.bomb` → `b.crates` (Set of cell keys), `b.crateWall` (Map: key→'gem'|'safe'|'cage'), `b.face` (`{gem, safe, cage}` → face cell key)
  - `dyn = park.dyn` → `dyn.held` (bool), `dyn.lit` (null | {…})
  - `g = _pulseGlow()` (0..1 맥동), `cell` (셀 픽셀 크기)
  - `at(kk)` → `{x, y}` 셀 좌상단 픽셀, `_alpha(hex, a)` → rgba 문자열, `bx` (캔버스 2D 컨텍스트)
- Produces: 없음 (순수 렌더 부수효과). 후속 태스크 없음.

- [ ] **Step 1: 검증 하네스 작성 (실패하는 테스트에 해당)**

먼저 정적 서버를 띄운다 (프로젝트 루트에서, 백그라운드):

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena"
python3 -m http.server 8734 >/dev/null 2>&1 &
echo "server pid $!"
```

스크래치 디렉터리에 `plant-glow-verify.mjs`를 만든다 (`<scratchpad>`는 세션 스크래치패드 경로로 치환):

```js
// plant-glow-verify.mjs — held on/off로 createRadialGradient 호출 수를 diff.
// 헤일로 미구현이면 diff===0(FAIL), 구현 후엔 diff===face 수(3)(PASS).
import { chromium } from 'playwright';

const browser = await chromium.launch();
const page = await browser.newPage();
// app.js 로드 전에 캡처 훅을 켠다 (드라이버가 window에 노출됨).
await page.addInitScript(() => { window.__PARK_CAPTURE__ = true; });
await page.goto('http://localhost:8734/index.html');
await page.waitForFunction(() => !!window.__AA__ && !!window.CAMPAIGN);

const result = await page.evaluate(() => {
  // 결정적 y20 보드로 진입 → 시연 종료 → 플레이
  window.__AA__.campaign = CAMPAIGN.createRun({ ...CAMPAIGN.LIVE_OPTS, seed: 42 });
  parkHubEnter();
  parkHubSelect('cx:y20');
  finishParkTaskDemo();
  const t = window.__AA__.campaign.park.task;
  const P = t.game.P, b = P.st.park.bomb, dyn = P.st.park.dyn;

  const proto = CanvasRenderingContext2D.prototype;
  const orig = proto.createRadialGradient;
  const countDraw = () => {
    let c = 0;
    proto.createRadialGradient = function (...a) { c++; return orig.apply(this, a); };
    draw();
    proto.createRadialGradient = orig;
    return c;
  };

  dyn.lit = null;
  dyn.held = false; const c0 = countDraw();   // 든 폭탄 없음 → 헤일로 없음
  dyn.held = true;  const c1 = countDraw();   // 폭탄 든 상태 → face마다 헤일로

  const faces = [...b.crates].filter(k => k === b.face[b.crateWall.get(k)]).length;
  return { c0, c1, diff: c1 - c0, faces };
});

await browser.close();
console.log(JSON.stringify(result));
const pass = result.faces > 0 && result.diff === result.faces;
console.log(pass ? 'PASS' : 'FAIL');
process.exit(pass ? 0 : 1);
```

- [ ] **Step 2: 하네스 실행 → 실패 확인**

Run:
```bash
node "<scratchpad>/plant-glow-verify.mjs"
```
Expected: `{"c0":<n>,"c1":<n>,"diff":0,"faces":3}` 그리고 `FAIL` (헤일로 미구현이라 held를 켜도 radial gradient가 안 늘어남 → diff 0, 기대 3).

> Playwright가 없으면: `npm i -D playwright && npx playwright install chromium` (스크래치/개발 전용, 커밋 안 함). 레시피 대안: Playwright MCP의 `browser_run_code_unsafe`로 `page.addInitScript` 주입 후 위 `page.evaluate` 본문을 그대로 실행해도 된다.

- [ ] **Step 3: 헤일로 프리패스 구현**

`app.js`에서 아래 기존 두 줄(5670–5671 근처)을 찾는다:

```javascript
  }
  // THE CRATE WALLS — every standing crate (the set shrinks as walls open), slatted wood-grain, tinted
```

이 두 줄 **사이**에 헤일로 프리패스를 삽입하여 다음과 같이 만든다:

```javascript
  }
  // THE PLANT-TARGET GLOW — while the walker HOLDS a bomb (and no fuse burns), every un-opened wall's
  // FACE crate is a live plant target, so an ember outer halo breathes BEHIND it (drawn before the crate
  // bodies below, so it sits under them). The ember echoes the held bomb's own charge — "this bomb →
  // plant HERE". HELD-ONLY: the hub thumbnail (dyn.held=false) and the fuse beat (dyn.lit) never show it.
  // Pure overlay on crates/terrain; no anchor glyph is touched (C1 — reads only PUBLIC board + dyn).
  if (dyn && dyn.held && !dyn.lit) {
    for (const kk of b.crates) {
      if (kk !== b.face[b.crateWall.get(kk)]) continue;   // only a wall's FACE is a plant target
      const p = at(kk), gx = p.x + cell / 2, gy = p.y + cell / 2, rr = cell * (0.62 + 0.10 * g);
      const grad = bx.createRadialGradient(gx, gy, cell * 0.28, gx, gy, rr);
      grad.addColorStop(0, _alpha('#ffca6a', 0));
      grad.addColorStop(0.55, _alpha('#f0a94a', 0.34 + 0.22 * g));
      grad.addColorStop(1, _alpha('#f0a94a', 0));
      bx.save();
      bx.fillStyle = grad;
      bx.fillRect(p.x - cell * 0.5, p.y - cell * 0.5, cell * 2, cell * 2);
      bx.restore();
    }
  }
  // THE CRATE WALLS — every standing crate (the set shrinks as walls open), slatted wood-grain, tinted
```

(`gx`/`gy`는 이 블록 스코프 지역 변수다 — 기존 `at()`가 반환하는 `p.x`/`p.y`와 충돌하지 않는다.)

- [ ] **Step 4: 하네스 재실행 → 통과 확인**

Run:
```bash
node "<scratchpad>/plant-glow-verify.mjs"
```
Expected: `{"c0":<n>,"c1":<n+3>,"diff":3,"faces":3}` 그리고 `PASS` (held를 켜면 세 face마다 radial gradient 1개씩 = diff 3).

- [ ] **Step 5: 실제 폭탄 획득 프레임 육안 확인 (스크린샷)**

오라클로 폭탄을 실제로 주울 때까지 진행한 뒤 프레임을 얼려 스크린샷한다. Playwright MCP(`browser_run_code_unsafe`) 또는 위 하네스에 이어 아래 eval을 실행:

```js
// 결정적 y20 플레이 진입은 Step 1과 동일 (createRun seed 42 → parkHubEnter → parkHubSelect('cx:y20') → finishParkTaskDemo)
const t = window.__AA__.campaign.park.task;
while (!t.game.P.st.park.dyn.held && !t.game.P.over) {
  parkGameInput(ENGINE.parkOracleMove(t.game.P, t.persona));   // 폭탄을 주우면 멈춤(설치 전)
}
window.__AA__.parkAnim._frozen = true;                          // 프레임 고정 (타이머 자기중단)
if (window.__AA__.parkAnnot) window.__AA__.parkAnnot.until = Date.now() + 1e9;
draw();
```
그 후 `park` 캔버스를 스크린샷하여 다음을 확인한다:
  1. 폭탄 든 후 — 안 연 벽의 **face 크레이트에 엠버 헤일로가 맥동**, 벽 몸통 크레이트(무테)는 안 빛남.
  2. 헤일로가 크레이트 몸통 **뒤**에 있어 나무결/벽별 rim을 덮지 않음.
  3. (선택) 한 벽을 열면 그 face 헤일로는 사라지고 남은 face는 계속 빛남 — `parkGameInput`으로 설치·폭발까지 더 진행해 확인.

스크린샷을 `shot-y20-plant-glow.png`로 저장(참고용, 커밋은 선택).

- [ ] **Step 6: 변경 범위 확인 — app.js만 바뀌었는지**

Run:
```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena"
git diff --stat
```
Expected: `app.js` **한 파일만** 변경(추가 ~13줄). `engine.js`가 목록에 없으면 엔진은 무변경이므로 28분짜리 `engine.test.js` 완주는 불필요하다. (만약 엔진이 바뀌었다면 이 플랜을 잘못 따른 것이다 — 되돌린다.)

- [ ] **Step 7: 커밋**

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena"
git add app.js
git commit -m "feat(park): plant-target glow — ember halo on un-opened wall faces while holding a bomb (y20/y22)

폭탄을 손에 든 동안(dyn.held && !dyn.lit) 각 안 연 벽의 face 크레이트 뒤에
엠버 방사형 헤일로를 맥동시켜 '여기 설치 가능'을 알리는 UI 어포던스.
_paintParkBomb 크레이트 몸통 루프 직전 프리패스 한 블록. 엔진/테스트/앵커
/허브 썸네일 무변경(순수 오버레이).

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

정적 서버 정리:
```bash
kill %1 2>/dev/null || pkill -f "http.server 8734"
```

---

## Self-Review

**1. Spec coverage** — 설계 문서(`2026-07-18-plant-glow-design.md`)의 각 요구를 Task 1이 커버:
- face 크레이트만 대상 → Step 3 `if (kk !== b.face[...]) continue;` ✅
- `dyn.held && !dyn.lit` 조건 → Step 3 가드 ✅
- 엠버 헤일로 + `_pulseGlow` 맥동 → Step 3 그라디언트 ✅
- 크레이트 몸통 뒤(프리패스) → 5671행 직전 삽입 ✅
- 엔진/테스트/앵커/썸네일 불변 → Step 6 범위 확인 + held-only 가드(썸네일 held=false) ✅
- 검증(육안) → Step 5 스크린샷 ✅

**2. Placeholder scan** — "TBD/TODO/적절히 처리" 없음. 모든 코드/명령/기대출력 명시. `<scratchpad>`/`<n>`은 실행 시 치환되는 실제 값 자리(플레이스홀더 아님).

**3. Type consistency** — `b.crates`(Set), `b.crateWall`(Map.get), `b.face[wall]`(key), `dyn.held`(bool), `dyn.lit`(null|obj), `_alpha(hex, a)`, `at(kk)→{x,y}`, `_pulseGlow()→g`: 모두 5641–5689행 기존 코드에서 확인된 실제 시그니처. Step 1 하네스의 `t.game.P.st.park.{bomb,dyn}`, `parkGameInput`, `ENGINE.parkOracleMove`, `__AA__`, `draw()`, `CAMPAIGN.createRun/LIVE_OPTS`는 캡처 레시피에서 확인.
