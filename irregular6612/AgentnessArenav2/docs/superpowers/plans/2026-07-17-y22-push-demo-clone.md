# y22 소코반 시연 × 폭탄 Play clone 슬롯 — 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** PARK_CROSSINGS에 y22 프리뷰 슬롯(시연=소코반 push, Play=y20과 동일한 bomb 필드)을 추가해 "소코반을 보여주고 폭탄전을 치게 한다"를 브라우저에서 체감 검증한다.

**Architecture:** campaign.js의 크로싱 테이블에 슬롯 리터럴 1개를 append하고(엔진 0줄), 슬롯 수를 이름·문구로 고정한 골든 게이트 2곳을 갱신한다. ship 측정은 이번 범위가 아니다(`ship: false, open: true` 정직 프리뷰).

**Tech Stack:** 바닐라 JS (engine.js/campaign.js/app.js, 빌드 없음), 자체 테스트 하니스(`node engine.test.js`, `TEST_FROM`/`TEST_TO` 인덱스 필터), Playwright MCP(체감 검증).

## Global Constraints

- 스펙: `docs/superpowers/specs/2026-07-17-y22-push-demo-bomb-clone-design.md`
- y20 원본 슬롯·bomb 모듈·엔진(engine.js)은 **무수정** (clone 원칙, 엔진 0줄).
- `si: 22` — P13 stream freeze: 슬롯은 append only, 기존 si 재번호 금지.
- ship 측정(faithful/인콘그루언스/surface-mimic, 24 seed × 6 페르소나)은 **이번에 하지 않는다** — flag는 측정이 결정하므로 `ship: true`를 선언으로 달지 말 것.
- 전체 스위트는 ~28분 — 돌리지 말 것. 크로싱 게이트 청크만 인덱스 필터로 실행(~1분 미만).
- 작업 브랜치: `feat/y22-push-demo-clone` (스펙 커밋이 이미 올라가 있음).
- 커밋 메시지 끝에 `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`.

---

### Task 1: 슬롯 추가 + 골든 게이트 등록 (red → green)

크로싱 게이트가 실제로 무는지(red) 확인한 뒤에 green을 만든다 — 이 저장소의
게이트-공허성 원칙: "새 바가 green이면 원래 green이었는지 먼저 재라".

**Files:**
- Modify: `campaign.js` (~2968행: y21 슬롯 뒤, `];` 앞에 append / ~2063행: 슬롯 수 주석)
- Modify: `engine.test.js` (~8242행: CROSS-DEMO-SEAM added 리스트 / ~7936·7970행: CAMP-SLOTS-SEATABLE 문구 / ~7840행: 주석)

**Interfaces:**
- Consumes: `E.PARK_FIELD_MECHS.bomb`(y20의 play 모듈), `_parkCrossingDemoCell`의 `mv === 'push'` 분기(xs가 이미 사용) — 둘 다 기존 코드, 수정 없음.
- Produces: 픽커에서 seat 가능한 크로싱 슬롯 `id: 'y22'` (`parkHubSelect('cx:y22')`로 Task 2가 구동).

- [ ] **Step 1: 크로싱 게이트 청크 baseline green 확인**

테스트 인덱스는 추가/삭제로 밀리므로 실행 시점에 계산한다:

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena"
FROM=$(awk '/^test\(/{n++; if(index($0,"CAMP-CROSS-SWEEP: shipped")){print n; exit}}' engine.test.js)
TO=$(awk '/^test\(/{n++; if(index($0,"CROSS-DEMO-SEAM-FALLBACK: steady")){print n; exit}}' engine.test.js)
echo "range $FROM..$TO"; TEST_FROM=$FROM TEST_TO=$TO node engine.test.js
```

Expected: `range 213..220` 근처, 전부 pass(exit 0). 실패가 있으면 **여기서 멈추고 보고** — 내 변경 전에 이미 깨져 있는 것.

- [ ] **Step 2: campaign.js에 y22 슬롯 append**

`campaign.js`의 y21 슬롯 리터럴(`{ id: 'y21', ...trolley' } },`)과 테이블 닫는 `];` 사이에 삽입:

```js
  // y22 SOKOBAN DEMO x BOMB PLAY (design 2026-07-17) — a FEEL-TEST clone of y20's play leg.
  // The demo VERB is re-paired onto the push module (xs's Sokoban demo settings — the only
  // other order-legible demo modules are slide/push, measured at CROSS-REPAIR-P1) while the
  // play leg references the SAME bomb field module y20 ships: "watch Sokoban, play the bomb
  // yard". y20 itself is untouched (clone rule). ship: FALSE + open: TRUE — an honest preview
  // (the readout refuses to name an order); promotion to ship requires the full measured bars
  // (faithful + incongruence filter + surface-mimic control, 24 seeds x 6 personas) and the
  // flag stays DERIVED from that measurement, never asserted. si: 22 (P13 stream freeze).
  { id: 'y22', ship: false, open: true, kind: 'm1', mechanic: 'bomb', si: 22,
    demoMech: { goalMech: 'reach', safetyMech: 'static', moveMech: 'push' },
    playMech: { goalMech: 'harvest', safetyMech: 'static', fieldMech: 'bomb' } },
```

같은 파일 ~2063행의 픽커 원장 주석 `// 11 slots, ALL SEATABLE (Task 9), in two states ...`의
`11`을 `12`로 갱신.

- [ ] **Step 3: 게이트 청크 재실행 — CROSS-DEMO-SEAM이 red인지 확인**

Step 1과 동일한 명령 실행.

Expected: `CROSS-DEMO-SEAM` FAIL — `slots added since the pre-P1 golden are
["y16","y17","y18","y19","y20","y21","y22"]` vs 기대 리스트(y22 없음) mismatch.
**이 red가 게이트가 문다는 증거이므로 커밋 메시지에 기록할 것.**
(y22가 리스트에 없는 다른 FAIL이 먼저 나오면 멈추고 보고.)

- [ ] **Step 4: engine.test.js 게이트 갱신 (3곳)**

(a) ~8242행 — 의도적 추가 이름 리스트에 y22 등록 (P1_REPAIRED에는 넣지 **않는다**
— 그건 xp/xs 전용 closed list):

```js
  assert.deepStrictEqual(added, ['y16', 'y17', 'y18', 'y19', 'y20', 'y21', 'y22'],
```

(b) ~7936행 — 테스트명 문구:

```js
test('CAMP-SLOTS-SEATABLE: all 12 picker slots seat (ship || open); a preview seat is stamped', () => {
```

(c) ~7970행 — 로그 문구 `${CAMP.PARK_CROSSINGS.length}/11 slots seat:` → `/12 slots seat:`.
(d) ~7840행 — 주석 `so all 11 seat today` → `so all 12 seat today`.

(e) **계획 개정 2026-07-17 (실행 중 발견, 사용자 승인)** — ~7905행 `CAMP-CROSS-SWEEP`의
F4. 이 계획은 F4를 예상하지 못했다: F4는 fieldMech를 가진 모든 슬롯에
`slot.ship === FIELD_SHIPPABLE[fieldMech]`(등식)을 강제하는데, y22는 **shipped bomb
모듈을 프리뷰(ship:false)로 재사용하는 최초의 슬롯**이라 등식이 구조적으로 깨진다
(`y22.ship=false` vs `PARK_BOMB_SHIPPABLE=true`). 실행 세션이 red-first 도중 관측:
기대한 `CROSS-DEMO-SEAM` red보다 F4가 먼저 터졌다.

F4가 가정한 "모듈이 측정 통과 ⇒ 그 모듈을 쓰는 슬롯도 통과"는 틀렸다 — 측정된 것은
**모듈**이지 슬롯의 시연→Play **페어링**이 아니다. 사용자 결정: **가장 좁게** 연다 —
"프리뷰 도장(ship:false && open:true)이 찍힌 슬롯이 **shipped 모듈을 재사용**하는
경우"만 등식에서 면제. 그 외는 전부 등식 유지(미측정 모듈을 쓰는 기존 프리뷰
y12/y14/y6/y10도 등식 검사를 계속 받는다 — 그 모듈이 나중에 ship되면 여전히 물린다).
`fieldChecked` 하드 핀 12 → 13, 로그 `/12` → `/13`. 면제된 슬롯 수는 로그에 찍어
조용히 늘지 않게 한다.

- [ ] **Step 5: 게이트 청크 green 확인**

Step 1과 동일한 명령 실행.

Expected: 전부 pass, exit 0. 로그에 `[CAMP-SLOTS-SEATABLE] 12/12 slots seat`와
y22가 preview로 분류된 줄이 보여야 한다. `CROSS-DEMO-SEAM-FALLBACK: steady`가
FAIL(parkDemoFallbacks bump)하면 y22의 push 시연 seed sweep이 소진된 것 —
**숨기지 말고 보고** (loud-fallback 규약).

- [ ] **Step 6: 커밋**

```bash
git add campaign.js engine.test.js
git commit -m "feat(park): y22 preview slot — Sokoban demo x y20's bomb play (feel-test clone)

CROSS-DEMO-SEAM red-verified before registering y22 on the named-addition
list; CAMP-SLOTS-SEATABLE now 12/12. Engine untouched; ship stays measured.

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 2: 브라우저 체감 검증 (소코반 시연 → 핸드오프 → 폭탄 Play)

메모리의 공식 캡처 레시피(`__PARK_CAPTURE__` + `_frozen`)를 그대로 쓴다.
검증 산출물은 리포 루트의 PNG 2장(사용자 관례: 루트의 shot-*.png는 untracked로 둠).

**Files:**
- Create: `shot-y22-demo.png`, `shot-y22-play.png` (리포 루트, 커밋하지 않음)

**Interfaces:**
- Consumes: Task 1의 슬롯 id `'y22'` (`parkHubSelect('cx:y22')`), app.js가 노출하는
  캡처 드라이버(`window.__PARK_CAPTURE__ = true`를 app.js 로드 **전** `addInitScript`로 주입해야 노출됨).
- Produces: 스크린샷 2장 + 관찰 보고 (다음 결정 "ship 측정 착수 여부"의 입력).

- [ ] **Step 1: 로컬 서버 기동**

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena"
python3 -m http.server 8931 --bind 127.0.0.1   # run_in_background
```

- [ ] **Step 2: 캡처 훅 주입 + 결정적 런 시딩 + y22 구동 (Playwright MCP)**

`browser_run_code_unsafe`로 실행 (레시피 항목 1·5·7):

```js
await page.addInitScript(() => { window.__PARK_CAPTURE__ = true; });
await page.goto('http://127.0.0.1:8931/index.html');
await page.evaluate(() => {
  const G = window.__AA__;
  G.campaign = window.CAMPAIGN.createRun({ ...window.CAMPAIGN.LIVE_OPTS, seed: 42 });
  window.parkHubEnter();
  window.parkHubSelect('cx:y22');          // 시연(watch) 시작
  G.parkAnim._frozen = true;               // 프레임 고정
});
```

- [ ] **Step 3: 시연 프레임 전진 후 캡처 — 소코반 보드인지 확인**

```js
await page.evaluate(() => { for (let i = 0; i < 8; i++) window.parkDemoFrame(window.__AA__.parkAnim); });
```

`browser_take_screenshot` → `shot-y22-demo.png`.
Expected: **상자(box)·패드가 있는 소코반 보드**가 재생 중이어야 한다. 폭탄(●)·세 벽
크레이트가 보이면 demoMech가 안 먹은 것 — 멈추고 보고.

- [ ] **Step 4: 핸드오프 → Play 시작 캡처 — y20형 폭탄 보드인지 확인**

```js
await page.evaluate(() => {
  window.finishParkTaskDemo();             // 핸드오프 세리머니 → mode:'game'
  const t = window.__AA__.campaign.park.task;
  for (let i = 0; i < 6; i++) window.parkGameInput(window.ENGINE.parkOracleMove(t.game.P, t.persona));
});
```

`browser_take_screenshot` → `shot-y22-play.png`.
Expected: 크레이트 3벽 + 바닥의 폭탄 ● 2개가 있는 bomb 필드 보드,
`t.game.P.st.park.fieldMech === 'bomb'`. 몇 수 뒤 `dyn.held`가 true로 바뀌면
줍기까지 동작 확인된 것.

- [ ] **Step 5: 정리 + 관찰 보고**

서버 종료(`lsof -ti :8931 | xargs kill`), 브라우저 닫기. 사용자에게 두 스크린샷과
함께 보고: 시연(소코반)과 Play(폭탄)의 장르 거리가 의도한 "chess→poker" 체감을
주는지, readout이 순서 미판정(정직 프리뷰)으로 뜨는지. **커밋 없음** (PNG는
untracked 관례). 체감이 좋으면 다음 단계로 ship 측정(24 seed × 6 페르소나)을
별도 세션에서 제안.

---

## Self-Review 결과

- 스펙 커버리지: 슬롯 추가(§1)=Task 1 Step 2, 테스트 갱신(§2)=Task 1 Step 4,
  검증(§3)=Task 1 Step 1/3/5 + Task 2, 비범위(y20 무수정·ship 측정 없음)=Global
  Constraints. 누락 없음.
- 플레이스홀더 없음 — 모든 코드/명령/기대값 명시.
- 타입 일관성: 슬롯 필드는 y21 리터럴과 동일 스키마; `parkHubSelect('cx:y22')`의
  id 접두 `cx:`는 2026-07-16 y20에서 검증된 형식.
