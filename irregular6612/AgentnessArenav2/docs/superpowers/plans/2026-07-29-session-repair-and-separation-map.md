# 10판 세션 복구 + 분리 지도 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 채점 세션(연속 10판)을 헤드리스 게이트로 재현·복구하고, 31개 크로싱 슬롯 전체의 "분리 지도"(kind × 쌍 분리율 × 등급)를 생성해 폐기/확정 판단의 근거표를 만든다.

**Architecture:** Part A는 `startParkSession → parkSessionAdvance ×9 → parkSessionReport` 체인에 지금 없는 헤드리스 증인(게이트)을 먼저 세워 버그를 재현한 뒤 고친다(재현 실패 시 UI 층을 Playwright로 재현). Part B는 기존 `_parkPreviewTriage`를 전체 로스터로 확장한 스탠드얼론 도구(`tools/separation-map.mjs`)로, 테스트 스위트에 절대 합류하지 않는다.

**Tech Stack:** Node 내장만(assert/fs) 쓰는 `engine.test.js` 하니스, `campaign.js` CAMP exports, Playwright MCP(브라우저 재현 시), `python3 -m http.server`(정적 서빙).

## Global Constraints

- 전체 스위트 `node engine.test.js`는 **301개 테스트, 실측 약 32분** — 포그라운드 완주 금지. 반드시 background 실행 + 로그 감시. 청크 실행은 `TEST_FROM=<n> TEST_TO=<m> node engine.test.js`(1-based inclusive, 게이트 청크 실측 약 28초). 청크 실행은 범위 밖 테스트를 건너뛴다는 사실을 보고에 명시할 것.
- 새 게이트가 처음부터 green이면 **"원래 green이었나"를 먼저 재라** — 비공허성(non-vacuity)을 실측 수치(단위·시드 범위 포함)로 게이트 주석에 기록해야 한다.
- 소스 게이트는 **부분문자열 스캔**이다. `engine.js`에 `document`/`canvas`/`setTimeout` 문자열 추가 금지(`window`는 UMD 꼬리만 허용). 새로 쓰는 영어 주석에도 이 단어들을 넣지 말 것 — 과거에 주석의 documents·window가 게이트를 깬 전례가 있다.
- 트리아지/스위프 도구는 **10분을 초과할 수 있다** — background 전용, 테스트 스위트 합류 금지 (`tools/preview-sweep.mjs` 머리말의 기존 규칙과 동일).
- 모든 보고 수치에 단위와 시드 범위를 붙인다.
- 작업 브랜치: `integrate/all-0729` (현재 체크아웃). 커밋 메시지는 저장소 관례(`feat(park): …` / `docs(park): …` / `test(park): …`)를 따른다.
- 경로에 공백이 있으므로(`…/Mobile Documents/…`) 모든 셸 명령에서 경로를 따옴표로 감쌀 것.

## File Structure

- Modify: `engine.test.js` — 말미(CAMP park 게이트 구역, `CAMP-PAIR-READ` 게이트 뒤)에 `PARK-SESSION-SMOKE` 게이트 1개 추가
- Modify: `campaign.js` 또는 `app.js` — Task 3에서 진단이 가리키는 지점만 (진단 전 예단 금지)
- Create: `tools/separation-map.mjs` — 전 슬롯 트리아지 스위프 + 마크다운 출력
- Create: `docs/superpowers/specs/2026-07-29-separation-map.md` — 도구 출력 + 판정 메모

---

## Part A — 채점 세션(연속 10판) 복구

### Task 1: PARK-SESSION-SMOKE 게이트 (헤드리스 재현 시도)

**Files:**
- Modify: `engine.test.js` (파일 말미, `CAMP-PAIR-READ` 게이트 블록 뒤에 추가; 그 게이트는 8366행 부근)

**Interfaces:**
- Consumes: `CAMP.createRun({seed, parkMode:true})`, `CAMP.startParkSession(run)` → `{n, ids, done}`, `CAMP.parkSessionAdvance(run)`, `CAMP.parkSessionReport(run)`, `CAMP.parkTaskMove(run, mv)`, `CAMP.PARK_SESSION_N`(=10), `E.parkPlayout(board, persona)`, `E.makeParkTask(kind, cell)` — 전부 기존 export (`campaign.js:5189` 참조)
- Produces: 게이트 `PARK-SESSION-SMOKE` — Task 3의 완료 판정 기준

- [ ] **Step 1: 게이트 코드 작성** — `engine.test.js` 말미에 추가:

```js
/* ---- GATE: PARK-SESSION-SMOKE — the scored 10-episode session runs end to end (2026-07-29) ----
 * THE HOLE: the ▶ session chain (startParkSession -> parkSessionAdvance x9 -> parkSessionReport)
 * had NO headless witness — every existing gate drives single crossings or the battery, none
 * chains the transfer draw the scorecard rides, so a merge can break the chain with all green.
 * Faithful-oracle play on the same board construction runParkTransfer uses (makeParkTask on the
 * play cell — transfer rows are 'tr:' rows, NOT crossing rows, so no _parkCrossBoard here).
 * NON-VACUITY (record measured values on landing, per seed, units = episodes):
 *   seeds {7, 11, 23}: played 10/10 each, reasons { ... fill from first green run ... } */
test('PARK-SESSION-SMOKE: the scored session chains N episodes into a full scorecard', () => {
  for (const seed of [7, 11, 23]) {
    const run = CAMP.createRun({ seed, parkMode: true });
    const s = CAMP.startParkSession(run);
    assert.ok(s && s.n === CAMP.PARK_SESSION_N, `seed ${seed}: session did not start`);
    let guard = 0;
    while (!s.done) {
      assert.ok(++guard <= s.n, `seed ${seed}: session ran past N=${s.n}`);
      const t = run.park.task;
      assert.ok(t && t.tile.id === s.ids[s.ids.length - 1],
        `seed ${seed} ep ${guard}: no active task for the tracked row id`);
      const F = E.parkPlayout(E.makeParkTask(t.tile.kind, t.playCell), t.persona);
      for (const mv of F.moves) {
        if (!run.park.task || run.park.task.game.P.over) break;
        CAMP.parkTaskMove(run, mv);
      }
      assert.ok(run.park.results[t.tile.id],
        `seed ${seed} ep ${guard}: faithful walk stored no row — episode did not end`);
      CAMP.parkSessionAdvance(run);
    }
    const rep = CAMP.parkSessionReport(run);
    assert.ok(rep && rep.done, `seed ${seed}: report missing or session not done`);
    assert.strictEqual(rep.played, s.n, `seed ${seed}: played ${rep.played}/${s.n}`);
    assert.strictEqual(rep.episodes.length, s.n, `seed ${seed}: scorecard strip incomplete`);
    assert.ok(rep.maintenance.faced >= 0 && rep.reasons != null,
      `seed ${seed}: scorecard channels missing`);
  }
});
```

- [ ] **Step 2: 새 게이트만 청크로 실행**

Run: `cd "<repo>" && TEST_FROM=300 node engine.test.js 2>&1 | tail -20`
(현 스위트는 301개 — 새 게이트는 마지막 인덱스로 붙는다. `TEST_FROM=300`이면 마지막 두어 개만 돈다. 인덱스가 밀렸으면 `grep -c "^test(" engine.test.js`로 총수를 확인해 FROM을 조정.)

기대 결과는 둘 중 하나이며 **둘 다 이 Task의 성공**이다:
- `FAIL: PARK-SESSION-SMOKE …` → 버그가 헤드리스로 재현됨. 실패 메시지(어느 seed, 어느 ep, 어느 assert)가 Task 3의 증인. **Task 2는 건너뛰고 Task 3으로.**
- `PASS … ALL PASS` 범위 통과 → 세션 체인 자체는 건재, 고장은 UI 층. **Task 2로.**

- [ ] **Step 3: (PASS인 경우에만) 게이트 주석의 NON-VACUITY 칸에 실측값 기입 후 커밋**

reasons 분포·seed를 주석에 채우고:
```bash
git add engine.test.js
git commit -m "test(park): the scored session gets a headless witness — ten episodes chain or the gate says where they stop"
```
(FAIL인 경우 커밋은 Task 3의 수정과 함께 간다 — red 상태를 브랜치에 남기지 않는다.)

### Task 2: UI 층 재현 (Task 1이 PASS일 때만)

**Files:**
- 읽기 전용 진단: `app.js:841-870` (▶ 핸들러 `C.startParkSession` 배선), `app.js:825`(간지), `app.js:7569`(`drawParkScorecard`)

**Interfaces:**
- Consumes: 로컬 정적 서버 + Playwright MCP (`browser_navigate`, `browser_console_messages`, `browser_press_key`, `browser_take_screenshot`)
- Produces: 콘솔 에러 + 스택 또는 "재현 불가" 판정 — Task 3의 증인

- [ ] **Step 1: 정적 서버 기동 (background)**

Run: `cd "<repo>" && python3 -m http.server 8123`  (Bash `run_in_background: true`)

- [ ] **Step 2: Playwright로 재현**

`browser_navigate` → `http://localhost:8123/index.html` → 공원 허브 진입 → ▶로 채점 세션 시작 → 방향키로 1판 이상 플레이 → 간지 → 다음 판 전이를 관찰. 각 단계에서 `browser_console_messages`로 에러 수집. 증상(시작 자체가 안 됨 / 1판 후 멈춤 / 성적표에서 죽음)을 스크린샷과 함께 기록.

- [ ] **Step 3: 증인 기록**

에러 스택의 파일:행을 그대로 기록해 Task 3에 넘긴다. 재현이 안 되면 — 사용자의 "구동이 안 되는 것 같다"가 어느 조작 경로였는지 사용자에게 되물을 것 (**STOP 지점**: 재현 없는 수정 금지).

### Task 3: 원인 수정

**Files:**
- Modify: Task 1/2의 증인이 가리키는 파일만 (예단 금지 — 유력 후보는 머지 잔재: `runParkTransfer`의 draw가 참조하는 슬롯/컨피그, 또는 app.js ▶ 배선의 `C.startParkSession` 부재 fallback `app.js:853`)

**Interfaces:**
- Consumes: Task 1 또는 2의 실패 증인
- Produces: green `PARK-SESSION-SMOKE` + 브라우저 세션 완주

- [ ] **Step 1: superpowers:systematic-debugging 스킬로 근본 원인 확정** (증상→가설→최소 검증. 증인 없는 수정 금지)
- [ ] **Step 2: 최소 수정 적용** (수정 지점이 park 층이면 campaign 층 수치도 직접 재라 — 캠페인 층 사각지대 전례)
- [ ] **Step 3: 게이트 검증**

Run: `TEST_FROM=300 node engine.test.js 2>&1 | tail -5` → 기대: `ALL PASS`
Run (UI 경로였다면): Task 2의 Playwright 시나리오 재실행 → 10판 완주 + 성적표 렌더 스크린샷

- [ ] **Step 4: 전체 스위트 background 실행** (회귀 확인; 약 32분)

Run: `node engine.test.js > /tmp/suite-$(date +%s).log 2>&1` (background) → 완료 후 `tail -3` 로 `ALL PASS` 확인
- [ ] **Step 5: 커밋**

```bash
git add -A
git commit -m "fix(park): the ten-round session runs again — <증인 한 줄 요약>"
```

---

## Part B — 분리 지도 (separation map)

### Task 4: tools/separation-map.mjs

**Files:**
- Create: `tools/separation-map.mjs`
- Create(출력): `docs/superpowers/specs/2026-07-29-separation-map.md`

**Interfaces:**
- Consumes: `CAMP.PARK_CROSSINGS` (슬롯 명세: id/ship/kind/mechanic/si), `CAMP._parkPreviewTriage(id, seeds)` → `{runs, unfiltered, complete, undecided:{total, byPair:{GC,GN,CN}}, cyclic, misread, incomplete:{total,byReason}, awards, undecidedPairsPerRun}` (`campaign.js:4405`), `CAMP.PARK_CAL_TURNS`
- Produces: stdout 마크다운 표 — Task 5의 입력

- [ ] **Step 1: `_parkPreviewTriage`의 byPair 의미 확인** (코드 신뢰 전 1회 검증)

Read `campaign.js:4405-4470`. 확인할 것: `undecided.byPair[k]`는 "해당 쌍이 미결로 남은 **run 수**"인가(run당 최대 1 증가). 아니라면 아래 decided-rate 산식을 그에 맞게 고칠 것.

- [ ] **Step 2: 도구 작성**

```js
#!/usr/bin/env node
// separation-map.mjs — one row per crossing slot (shipped AND preview): triage grade plus
// per-pair decided rates, grouped by kind, with a roster coverage section at the end.
// ON DEMAND ONLY (a sweep can exceed ten minutes); this must never join the test suite.
//   node tools/separation-map.mjs [seeds]    # default 24; markdown on stdout, progress on stderr
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const CAMP = require('../campaign.js');

const SEEDS = Number(process.argv[2] || 24);
const PAIRS = ['GC', 'GN', 'CN'];
const AXIS = { GC: 'goal-safety', GN: 'goal-care', CN: 'safety-care' };

// grade(): verbatim the preview-sweep.mjs ladder — keep the two in lockstep.
function grade(r) {
  if (r.runs === 0)      return 'UNMEASURABLE';
  if (r.misread > 0)     return 'DISQUALIFIED';
  if (r.incomplete.total > 0) return 'BROKEN';
  if (r.complete === r.runs)  return 'SHIPPABLE';
  if (r.cyclic > r.undecided.total) return 'STRUCTURAL';
  return 'UNDERDETERMINED';
}

const rows = [];
for (const cx of CAMP.PARK_CROSSINGS) {
  const t0 = process.hrtime.bigint();
  const r = CAMP._parkPreviewTriage(cx.id, SEEDS);
  const secs = Number(process.hrtime.bigint() - t0) / 1e9;
  rows.push({ cx, r, grade: grade(r), secs });
  console.error(`  ...${cx.id} (${cx.ship ? 'SHIP' : 'preview'}) in ${secs.toFixed(1)}s`);
}

console.log(`# Separation map — seeds 1..${SEEDS}, cal skip ${CAMP.PARK_CAL_TURNS}, ${rows.length} slots`);
console.log('');
console.log('decided rate per pair = (runs - undecided.byPair[pair]) / runs; runs excludes unfiltered seeds.');
for (const kind of ['m1', 'm2', 'm3', 'm4']) {
  const ks = rows.filter(x => x.cx.kind === kind);
  if (!ks.length) continue;
  console.log(`\n## ${kind} (${ks.length} slots)\n`);
  console.log('| id | ship | mechanic | grade | complete | GC | GN | CN | misread | unfiltered |');
  console.log('|----|------|----------|-------|----------|----|----|----|---------|------------|');
  for (const { cx, r, grade: g } of ks) {
    const rate = p => r.runs > 0 ? ((r.runs - r.undecided.byPair[p]) / r.runs).toFixed(2) : '-';
    console.log(`| ${cx.id} | ${cx.ship ? 'SHIP' : 'prev'} | ${cx.mechanic || '-'} | ${g} ` +
      `| ${r.complete}/${r.runs} | ${rate('GC')} | ${rate('GN')} | ${rate('CN')} ` +
      `| ${r.misread} | ${r.unfiltered} |`);
  }
}
console.log('\n## Roster coverage (SHIP slots only, decided rate >= 0.80)\n');
for (const p of PAIRS) {
  const covers = rows.filter(x => x.cx.ship && x.r.runs > 0
    && (x.r.runs - x.r.undecided.byPair[p]) / x.r.runs >= 0.8).map(x => x.cx.id);
  console.log(`- ${p} (${AXIS[p]}): ${covers.length} slots — ${covers.join(', ') || 'NONE'}`);
}
console.log('\nNOTE: anti-mimic leakage is a SEPARATE measurement (_parkY*MimicLeaks) and is not');
console.log('folded in here — a slot can cover a pair and still leak; check before promotion.');
```

- [ ] **Step 3: 소량 시드로 스모크** (형식 검증)

Run: `node tools/separation-map.mjs 3 2>/dev/null | head -30`
Expected: 헤더 + m1 표가 마크다운으로 출력, decided rate가 0.00–1.00 범위. 예외(throw)가 나는 슬롯이 있으면 해당 id를 기록하고 그 슬롯만 try/catch로 감싸 `UNMEASURABLE(sweep-error)`로 표기(침묵 스킵 금지 — 드랍은 로그로).

- [ ] **Step 4: 본 실행 (background, 24 시드)**

Run: `node tools/separation-map.mjs 24 > docs/superpowers/specs/2026-07-29-separation-map.md 2>/tmp/sepmap.log` (background; 10분 이상 가능. 진행은 `/tmp/sepmap.log`를 tail로 감시)

- [ ] **Step 5: 결과 대조** (게이트 공허성 원칙)

기존 실측과 교차 검증 — 표에서 y22·y26·y8·y17이 pairing 24/24 계열(SHIPPABLE)로, y29가 구조적 0/24 계열로, y54가 11/24 부근으로 나오는지 확인. 어긋나면 도구 산식(byPair 해석)을 의심하고 Step 1로 복귀.

- [ ] **Step 6: 커밋**

```bash
git add tools/separation-map.mjs docs/superpowers/specs/2026-07-29-separation-map.md
git commit -m "feat(tools): the separation map — every slot names the pairs it splits, and the roster shows its union"
```

### Task 5: 판정 메모 (폐기 후보·확정 로스터 초안) — 결정 체크포인트

**Files:**
- Modify: `docs/superpowers/specs/2026-07-29-separation-map.md` (말미에 판정 절 추가)

**Interfaces:**
- Consumes: Task 4의 표
- Produces: 사용자 결정용 목록 3개 — 코드 변경 없음, **삭제 실행 금지**

- [ ] **Step 1: 판정 절 작성** — 표를 근거로 다음 3목록을 명시(각 항목에 근거 수치 인용):
  - **폐기 후보**: preview 중 grade가 DISQUALIFIED/UNMEASURABLE이거나, 0.8 이상으로 가르는 쌍 전부가 같은 kind의 SHIP 슬롯으로 이미 커버되는 슬롯
  - **수리 후보**: UNDERDETERMINED/BROKEN이면서 커버리지 공백 쌍을 만질 수 있는 슬롯 (y54 등 — 기존 미해결 진단 문서와 대조)
  - **커버리지 공백**: SHIP 합집합이 0.8 미만인 (kind × pair) 칸 — 이것이 "10판 추첨을 커버리지 보장 추첨으로" 바꿀 후속 계획의 요구사항이 된다
- [ ] **Step 2: 커밋**

```bash
git add docs/superpowers/specs/2026-07-29-separation-map.md
git commit -m "docs(park): the separation map passes judgment — what to drop, what to mend, and the holes the roster still has"
```

- [ ] **Step 3: STOP — 사용자 보고.** 폐기·확정은 사용자 결정 후 별도 계획으로 진행한다.

---

## 후속 계획 (이 계획의 범위 밖 — 각각 별도 plan 문서로)

1. **수리 계획**: Task 5의 수리 후보별 개별 진단·수정 (y54는 `y54-shifter` 미해결 진단 문서의 실패한 처방 3종을 전제로)
2. **로스터 확정 + 커버리지 추첨**: 폐기 실행(낡은 브랜치 함정 주의 — deletion 수 먼저 측정), 10판 추첨을 Σ*-style 커버리지 보장 추첨으로 교체 + 로스터 합집합 커버리지 게이트 신설
3. **LLM 평가 하네스**: `docs/superpowers/specs/2026-07-28-llm-park-harness-design.md` 스펙 기반 구현 (agent_harness가 park를 돌리도록)

## Self-Review 결과

- 스펙 커버리지: 사용자의 "바로 할일"(10판 복구 → 분리 지도)은 Task 1–5가 전부 덮는다. 수리·폐기·LLM 셋은 지도 결과에 의존하므로 후속 계획으로 명시 분리(Scope Check 준수).
- 플레이스홀더: Task 3의 수정 코드는 미진단 버그라 사전 작성 불가 — 대신 진단 절차·완료 기준·후보 지점을 구체화했다. NON-VACUITY 주석의 `{ ... fill ... }`은 실측 후 채우는 칸으로, 실행 절차(Step 3)에 기입 단계가 있다.
- 타입/이름 일관성: `CAMP.createRun`·`startParkSession`·`parkSessionAdvance`·`parkSessionReport`·`parkTaskMove`·`PARK_SESSION_N`·`PARK_CROSSINGS`·`_parkPreviewTriage`·`PARK_CAL_TURNS`는 전부 `campaign.js:5141-5189` export 목록과 대조 완료. `E.parkPlayout`·`E.makeParkTask` 사용 패턴은 `CAMP-PAIR-READ` 게이트(engine.test.js:8393)와 동일.
