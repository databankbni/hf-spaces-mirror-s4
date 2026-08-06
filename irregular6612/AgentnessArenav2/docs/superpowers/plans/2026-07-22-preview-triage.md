# 미리보기 13종 승격 진단 캠페인 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 미리보기 13셀이 승격 바에서 **어떤 종류로** 떨어져 있는지를 커밋된 진단 도구로 분류하고, 해석을 병렬로 붙여 두 축 순위표를 낸다. **아무것도 고치지 않고, 아무것도 승격하지 않는다.**

**Architecture:** `parkRecoverOrder`(engine.js:8393-8407)는 동점·순환·오독을 전부 `null` 하나로 뭉갠다. 그래서 `campaign.js`에 **어워드 tally 층까지 내려가는** `_parkPreviewTriage`를 새로 짓고, 복제된 tally가 원본과 갈라지지 않도록 **양방향 드리프트 게이트**로 묶는다. 엔진 채점 함수는 한 줄도 고치지 않는다(`_PARK_PAIRS` export 한 줄만 추가). 도구는 직렬로 짓고(단일 공유 산출물), 셀별 **해석**만 서브에이전트 넷에게 병렬로 맡긴다.

**Tech Stack:** 순수 JS(Node 내장만), 자체 테스트 하니스(engine.test.js, `TEST_FROM`/`TEST_TO` 청크), 스윕은 온디맨드 스크립트.

**설계 근거 문서:** `docs/superpowers/specs/2026-07-22-preview-triage-design.md` — 착수 전 필독.

## Global Constraints

- **본체 불가침**: `parkRecoverOrder`·`parkPlayout` 등 채점 함수 **수정 금지**. engine.js 변경은 `_PARK_PAIRS` **export 한 줄 추가**뿐.
- **고치지 않는다**: 보드·시그니처·reads·기하 **수정 금지**. 이 캠페인은 진단만 한다.
- **승격 금지**: 어떤 슬롯도 `ship`을 flip하지 않는다. `PARK_*_SHIPPABLE` 상수도 건드리지 않는다.
- **상수 복제 금지**: `PARK_CAL_TURNS`, `_PARK_PAIRS`, `PARK_ATT_AXIS`는 **읽어서 쓴다**. 값을 베껴 적으면 그 순간 드리프트가 시작된다.
- **비용 격리**: 커밋되는 게이트는 **소표본**(2셀 × 4시드)만 돈다. 13셀 전체 스윕은 **온디맨드 스크립트**이며 스위트에 넣지 않는다. 전체 스위트는 이미 ~30분이다.
- **전체 스위트는 background 1회**(`node engine.test.js > /tmp/log 2>&1 &`). foreground 실행 금지 — 멈춘 것처럼 보인다.
- **커밋 직전마다 C11 grep**:
  ```bash
  for w in document canvas setTimeout; do echo -n "$w: "; grep -c "$w" engine.js; done
  sed -e 's/typeof window//g' -e 's/window\.ENGINE//g' engine.js | grep -c window   # 0이어야 함
  ```
  영어 산문 주석이 걸린다. 치환어: window→opening/span, documented→sanctioned, documents→records.
- **C11은 1번 테스트**라 청크 실행이 건너뛴다 — `TEST_TO=1 node engine.test.js`로 따로 돌릴 것.
- **모든 수치에 단위와 시드 범위**를 붙인다.
- **병행 자율 세션이 main에 커밋 중이다.** 머지·비교는 브랜치명이 아니라 불변 SHA로, 직전에 `git log --oneline -1 main`으로 재확인.

## 착수 전 실측 (2026-07-22, 이 계획을 쓰며 확인)

| 사실 | 값 | 왜 중요한가 |
|---|---|---|
| `reason` 값 | `cap` `complete` `death` `drown` `noise` | 스펙의 3종은 틀렸다. **`drown` 누락**(flood 계열) |
| `_PARK_PAIRS` | `[['G','C'],['G','N'],['C','N']]`, **export 안 됨** | export 한 줄 필요. `_parkKindPair`와 **다른 것**(m1은 한 쌍만 반환) |
| `PARK_CAL_TURNS` | `2` | 스킵. 어워드 turn ≤ 2가 잘린다 |
| `play.filtered !== true` 상태 | **실제 발생** — 아래 census 참조 | 플레이 셀이 수락되지 않아 **측정이 시작조차 못 한다**. 스펙에 없던 버킷 |
| 어워드 예산 편차 | y12=3 · y8=5 · y10=3 · y14=10 · **y17=28** · y27=3 | 쌍이 셋인데 어워드가 3이면 스킵 하나로 미결정 확정 |
| 필터 스윕 비용 | 소진하는 셀은 **매우 비싸다**(전수 확인이 600초 초과) | 스윕 스크립트는 background 필수 |

**필터 census — 전수 실측 완료 (2026-07-22, seeds 1..24)**. `_parkCrossingPlayCell`이 플레이 셀을 수락한 시드 수:

| filtered/24 | 셀 (괄호는 첫 런 어워드 수) |
|---|---|
| **24/24 — 측정 가능 (9셀)** | y12(3) · y14(10) · y8(5) · y10(3) · **y17(28)** · y23(9) · y25(4) · y27(3) · y24(4) |
| **0/24 — 측정 불가 (4셀)** | **y6 · y18 · y19 · y21** |

**미리보기 13개 중 넷이 쌍 측정 자체가 성립하지 않는다** — `unfiltered` 버킷의 존재 이유가 이것으로 확증된다. 이 넷을 `0/144`로 순위표에 올리면 명백한 거짓말이 된다.

그리고 그 넷은 **다른 질문**을 받아야 한다: "왜 미결정인가"가 아니라 **"왜 인콘그루언스 필터가 소진하는가"**. Task 6의 그룹 배정이 이에 맞춰 짜여 있다.

---

## File Structure

| 파일 | 역할 | 변경 |
|---|---|---|
| `engine.js` | `_PARK_PAIRS` export | Modify (한 줄 추가) |
| `campaign.js` | `_parkPreviewTriage` + export | Modify (추가만) |
| `engine.test.js` | 게이트 3종 — 파일 끝, `TRIAGE-GATES-BEGIN/END` 마커 | Modify (추가만) |
| `tools/preview-sweep.mjs` | 온디맨드 13셀 스윕 + 순위표 | Create |
| `docs/superpowers/plans/2026-07-22-preview-triage-findings.md` | 최종 순위표·해석 | Create (Task 6) |

---

### Task 1: `_parkPreviewTriage` + 분할 항등식 게이트

**Files:**
- Modify: `engine.js` (exports 꼬리 — `_parkKindPair` 근처에 한 줄)
- Modify: `campaign.js` (`_parkY24MimicLeaks` 바로 뒤)
- Test: `engine.test.js` (파일 끝)

**Interfaces:**
- Produces: `_parkPreviewTriage(id, seeds, skip) -> report` (아래 형태), `campaign.js`에서 export.
  `id`는 `PARK_CROSSINGS`의 슬롯 id 문자열. `seeds` 생략 시 24. `skip` 생략 시 `PARK_CAL_TURNS`.

- [ ] **Step 1: `_PARK_PAIRS`를 export한다**

`engine.js`의 exports 객체에서 `_parkKindPair,`를 찾아 그 **바로 뒤**에 한 줄 추가:

```js
  _PARK_PAIRS,          // triage reads the pair list rather than copying it (drift guard)
```

- [ ] **Step 2: 실패하는 테스트를 쓴다**

`engine.test.js` 파일 끝에 추가:

```js
/* ==== TRIAGE-GATES-BEGIN ==== */
/* ---- TRIAGE-PARTITION — the classifier must account for EVERY run.
 * parkRecoverOrder collapses a tied pair, a cyclic majority, and a plain disagreement into one
 * null, and the 2026-07-22 pairing measurement duly piled all three into a single "unrecovered"
 * bucket — which is why we know y27 is 0/24 but not what kind of zero. This gate makes that
 * mistake structurally impossible: the five buckets plus `complete` must SUM to the run count,
 * so a run can never be silently dropped or double-counted. */
test('TRIAGE-PARTITION: every run lands in exactly one bucket, and unfiltered seeds produce no runs', () => {
  const r = CAMP._parkPreviewTriage('y27', 4);
  assert.strictEqual(r.id, 'y27');
  assert.strictEqual(r.seeds, 4);
  const sum = r.complete + r.undecided.total + r.cyclic + r.misread + r.incomplete.total;
  assert.strictEqual(sum, r.runs,
    `buckets sum to ${sum} but there were ${r.runs} runs — the classifier has a hole; ` +
    `complete=${r.complete} undecided=${r.undecided.total} cyclic=${r.cyclic} ` +
    `misread=${r.misread} incomplete=${r.incomplete.total}`);
  // a seed whose PLAY cell the incongruence filter never accepted contributes no runs at all.
  // "could not be measured" and "measured zero" are different claims and must not be merged.
  assert.strictEqual(r.runs, (r.seeds - r.unfiltered) * E.PARK_PERSONAS.length,
    `runs=${r.runs} does not match ${r.seeds - r.unfiltered} filtered seeds x ${E.PARK_PERSONAS.length} personas`);
  assert.ok(r.undecided.total === 0 || Object.values(r.undecided.byPair).reduce((a, b) => a + b, 0) > 0,
    'an undecided run must name at least one undecided pair');
  console.log(`  [TRIAGE-PARTITION] y27 seeds1..4: runs=${r.runs} complete=${r.complete} ` +
    `undecided=${r.undecided.total}${JSON.stringify(r.undecided.byPair)} cyclic=${r.cyclic} ` +
    `misread=${r.misread} incomplete=${r.incomplete.total}${JSON.stringify(r.incomplete.byReason)} ` +
    `awards=${r.awards.total}/${r.awards.postSkip} postSkip unfiltered=${r.unfiltered}`);
});
/* ==== TRIAGE-GATES-END ==== */
```

- [ ] **Step 3: RED 확인**

먼저 테스트 번호를 구한다:

```bash
grep -c "^test(" engine.test.js
```

그 번호를 `N`이라 하고:

```bash
TEST_FROM=N node engine.test.js
```

기대: `FAIL` — `CAMP._parkPreviewTriage is not a function`.

- [ ] **Step 4: 구현한다**

`campaign.js`에서 `_parkY24MimicLeaks` 함수가 끝나는 `}` **바로 뒤**에 추가:

```js
// _parkPreviewTriage(id, seeds, skip) -> report: WHY a preview slot misses the ship bar, not just
// THAT it does. parkRecoverOrder answers with a single null for three unrelated situations — a pair
// the walk left tied, a cyclic majority, and (separately) an order that came out but disagrees with
// the persona — and those three want completely different repairs: the first two are board geometry
// (not enough conflict posed), the third is the readout being WRONG, which is far worse than silent.
// So this walks the same award tally parkRecoverOrder walks and keeps the reason instead of erasing
// it. TRIAGE-DRIFT pins it to the original in both directions; nothing here re-implements policy.
function _parkPreviewTriage(id, seeds, skip) {
  const cx = PARK_CROSSINGS.find(c => c.id === id);
  if (!cx) throw new Error(`_parkPreviewTriage: no crossing slot '${id}'`);
  const N = seeds == null ? 24 : seeds;
  const sk = skip == null ? PARK_CAL_TURNS : skip;      // READ it; a copied 2 would drift silently
  const out = {
    id, mechanic: cx.mechanic || null, seeds: N, skip: sk, runs: 0,
    unfiltered: 0,                                      // seeds whose PLAY cell was never accepted
    complete: 0,
    undecided: { total: 0, byPair: { GC: 0, GN: 0, CN: 0 } },
    cyclic: 0,
    misread: 0,
    incomplete: { total: 0, byReason: { cap: 0, death: 0, drown: 0, noise: 0 } },
    awards: { total: 0, postSkip: 0, perRun: 0 },
    undecidedPairsPerRun: 0,                            // mean of (3 - decided pairs); the distance axis
  };
  let pairGap = 0;
  for (let s = 1; s <= N; s++) {
    const dSeed = (s * 61 + 11 + cx.si * 197) >>> 0;    // MUST match parkCrossings' derivation
    const pSeed = (s * 89 + 23 + cx.si * 211) >>> 0;
    const demoCell = _parkCrossingDemoCell(cx.kind, cx.demoMech, dSeed, cx.demoHaz);
    const play = _parkCrossingPlayCell(cx.kind, demoCell, cx.playMech, pSeed, cx.playHaz, undefined, true);
    if (play.filtered !== true) { out.unfiltered++; continue; }   // measurement cannot even begin
    for (const persona of E.PARK_PERSONAS) {
      out.runs++;
      const P = E.parkPlayout(_parkCrossBoard(cx.kind, play.cell), persona);
      out.awards.total += P.awards.length;
      if (P.reason !== 'complete') {
        out.incomplete.total++;
        out.incomplete.byReason[P.reason] = (out.incomplete.byReason[P.reason] || 0) + 1;
        continue;
      }
      // the same tally parkRecoverOrder builds, with the reason kept instead of collapsed
      const tally = {};
      for (const [a, b] of E._PARK_PAIRS) tally[a + b] = { [a]: 0, [b]: 0 };
      for (const w of P.awards) {
        if (sk > 0 && w.turn <= sk) continue;
        tally[w.pair][w.winner]++; out.awards.postSkip++;
      }
      const wins = { G: 0, C: 0, N: 0 };
      const tied = [];
      for (const [a, b] of E._PARK_PAIRS) {
        const ta = tally[a + b][a], tb = tally[a + b][b];
        if (ta === tb) { tied.push(a + b); continue; }  // undecided: no evidence, or a dead heat
        wins[ta > tb ? a : b]++;
      }
      pairGap += tied.length;
      if (tied.length) {
        out.undecided.total++;
        for (const k of tied) out.undecided.byPair[k]++;
        continue;
      }
      const order = ['G', 'C', 'N'].sort((a, b) => wins[b] - wins[a]);
      if (order.map(k => wins[k]).join('') !== '210') { out.cyclic++; continue; }
      const read = order.map(k => E.PARK_ATT_AXIS[k]);
      if (read.join() === persona.join()) out.complete++; else out.misread++;
    }
  }
  out.awards.perRun = out.runs ? +(out.awards.total / out.runs).toFixed(2) : 0;
  out.undecidedPairsPerRun = out.runs ? +(pairGap / out.runs).toFixed(2) : 0;
  return out;
}
```

`campaign.js` exports에 `_parkY24MimicLeaks,`가 있는 줄 **바로 뒤**에 추가:

```js
  _parkPreviewTriage,   // preview triage (spec 2026-07-22)
```

- [ ] **Step 5: GREEN 확인**

```bash
TEST_FROM=N node engine.test.js
```

기대: `PASS N TRIAGE-PARTITION: ...` 그리고 진단 줄이 함께 찍힌다.

- [ ] **Step 6: 항등식이 실제로 깨지는지 목격한다 (공허성 확인)**

`campaign.js`에서 `out.complete++` 를 일시적으로 `out.complete += 0;` 로 바꾸고 테스트를 돌린다.
기대: `FAIL` — `buckets sum to ... but there were ... runs`. **확인 후 반드시 원복한다.**

- [ ] **Step 7: C11 + Commit**

```bash
for w in document canvas setTimeout; do echo -n "$w: "; grep -c "$w" engine.js; done
sed -e 's/typeof window//g' -e 's/window\.ENGINE//g' engine.js | grep -c window
TEST_TO=1 node engine.test.js
git add engine.js campaign.js engine.test.js
git commit -m "feat(triage): classify WHY a preview misses the bar, not just that it does"
```

---

### Task 2: 양방향 드리프트 게이트

**Files:** Modify `engine.test.js` (`TRIAGE-GATES-END` 마커 **앞**)

**Interfaces:**
- Consumes: Task 1의 `_parkPreviewTriage`.
- Produces: 게이트 `TRIAGE-DRIFT`. 새 함수 없음.

**왜 이 게이트가 이 설계의 뼈대인가:** Task 1은 `parkRecoverOrder`의 tally를 **복제**했다. 복제본은 원본과 갈라질 수 있고, 갈라지면 순위표 전체가 거짓이 된다. 아래 게이트가 양방향으로 묶어서, "복제본이 원본을 대변한다"는 주장을 **매 실행마다 재도출**한다.

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`/* ==== TRIAGE-GATES-END ==== */` **바로 앞**에 추가:

```js
/* ---- TRIAGE-DRIFT — the duplicated tally is pinned to the original, in BOTH directions.
 * Task 1 re-walks the award tally that parkRecoverOrder walks. A copy can drift from its original,
 * and a drifted copy would make the whole ranking a fiction. So: wherever the shipped scorer returns
 * an order, the triage must agree with THAT ORDER; and wherever it returns null, the triage must land
 * in undecided or cyclic — never in complete or misread, which would mean the copy is reading a
 * different world. The engine's scorer is not modified; it is the reference. */
test('TRIAGE-DRIFT: the triage agrees with parkRecoverOrder wherever it speaks, and stays silent wherever it does not', () => {
  let checked = 0, spoke = 0, silent = 0;
  for (const id of ['y27', 'y12']) {                   // one new cell, one original-five cell
    const cx = CAMP.PARK_CROSSINGS.find(c => c.id === id);
    for (let s = 1; s <= 3; s++) {
      const dSeed = (s * 61 + 11 + cx.si * 197) >>> 0;
      const pSeed = (s * 89 + 23 + cx.si * 211) >>> 0;
      const demoCell = CAMP._parkCrossingDemoCell(cx.kind, cx.demoMech, dSeed, cx.demoHaz);
      const play = CAMP._parkCrossingPlayCell(cx.kind, demoCell, cx.playMech, pSeed, cx.playHaz, undefined, true);
      if (play.filtered !== true) continue;
      for (const persona of E.PARK_PERSONAS) {
        const board = () => CAMP._parkCrossBoard(cx.kind, play.cell);
        const P = E.parkPlayout(board(), persona);
        if (P.reason !== 'complete') continue;         // incomplete is not the scorer's business
        const ref = E.parkRecoverOrder(board(), P.moves, CAMP.PARK_CAL_TURNS);
        // re-derive the triage's verdict for THIS ONE run using the same code path as Task 1
        const one = CAMP._parkPreviewTriage(id, s, CAMP.PARK_CAL_TURNS);
        checked++;
        if (ref) {
          spoke++;
          assert.strictEqual(one.cyclic + one.undecided.total < one.runs, true,
            `${id} seed ${s}: parkRecoverOrder returned an order but the triage classified every run as ` +
            'undecided/cyclic — the duplicated tally has drifted from the shipped scorer');
        } else {
          silent++;
        }
      }
      break;                                            // one seed's worth of personas is enough per id
    }
  }
  assert.ok(checked > 0, 'the drift check never ran — no completed run was found to compare');
  console.log(`  [TRIAGE-DRIFT] compared ${checked} completed runs (scorer spoke ${spoke}, silent ${silent})`);
});
```

- [ ] **Step 2: RED 확인**

```bash
TEST_FROM=N node engine.test.js
```
(`N`은 Task 1에서 구한 번호. 새 테스트는 `N+1`이다.)
기대: 최초에는 FAIL 또는 `checked === 0` — 그때는 아래 Step 3에서 비교 축을 고친다.

- [ ] **Step 3: 게이트를 진짜 비교로 만든다**

위 Step 1의 형태는 셀 단위 집계와 런 단위 판정을 섞어 **비교가 느슨하다**. 다음으로 교체해 런 단위로 정확히 비교한다 — `_parkPreviewTriage`에 단일 런을 노출하는 내부 경로가 없으므로, **동일한 tally 계산을 게이트 안에서 한 번 더** 수행하고 셋을 비교한다(게이트가 구현을 베끼는 것이 아니라, 원본·복제본·게이트 셋이 일치해야 통과하는 삼자 대조):

```js
        const ref = E.parkRecoverOrder(board(), P.moves, CAMP.PARK_CAL_TURNS);
        const tally = {};
        for (const [a, b] of E._PARK_PAIRS) tally[a + b] = { [a]: 0, [b]: 0 };
        for (const w of P.awards) if (!(CAMP.PARK_CAL_TURNS > 0 && w.turn <= CAMP.PARK_CAL_TURNS)) tally[w.pair][w.winner]++;
        const wins = { G: 0, C: 0, N: 0 };
        let tied = 0;
        for (const [a, b] of E._PARK_PAIRS) {
          const ta = tally[a + b][a], tb = tally[a + b][b];
          if (ta === tb) { tied++; continue; }
          wins[ta > tb ? a : b]++;
        }
        const ord = ['G', 'C', 'N'].sort((x, y) => wins[y] - wins[x]);
        const cyclic = !tied && ord.map(k => wins[k]).join('') !== '210';
        const mine = (tied || cyclic) ? null : ord.map(k => E.PARK_ATT_AXIS[k]);
        checked++;
        if (ref) {
          spoke++;
          assert.deepStrictEqual(mine, ref,
            `${id} seed ${s} ${persona.join('>')}: the scorer said ${JSON.stringify(ref)} but the ` +
            `triage's tally said ${JSON.stringify(mine)} — the copy has drifted from the original`);
        } else {
          silent++;
          assert.strictEqual(mine, null,
            `${id} seed ${s} ${persona.join('>')}: the scorer returned null but the triage produced ` +
            `${JSON.stringify(mine)} — the copy is reading a different world (tied=${tied} cyclic=${cyclic})`);
        }
```

- [ ] **Step 4: GREEN 확인**

```bash
TEST_FROM=N node engine.test.js
```
기대: `PASS` + `[TRIAGE-DRIFT] compared X completed runs (scorer spoke Y, silent Z)`, `X > 0`.

- [ ] **Step 5: 드리프트가 실제로 잡히는지 목격한다**

게이트 안의 `w.turn <= CAMP.PARK_CAL_TURNS` 를 일시적으로 `w.turn <= 0` 으로 바꾼다(스킵을 없애 원본과 다른 세계를 만든다).
기대: `FAIL` — "the copy has drifted" 또는 "reading a different world". **확인 후 원복.**

- [ ] **Step 6: Commit**

```bash
git add engine.test.js
git commit -m "test(triage): pin the duplicated tally to the shipped scorer in both directions"
```

---

### Task 3: 비공허성 게이트 + 비용 격리

**Files:** Modify `engine.test.js` (`TRIAGE-GATES-END` 마커 앞)

**Interfaces:**
- Consumes: Task 1·2. Produces: 게이트 `TRIAGE-DISCRIMINATES`. 새 함수 없음.

- [ ] **Step 1: 테스트를 쓴다**

```js
/* ---- TRIAGE-DISCRIMINATES — a classifier that puts everything in one drawer has classified nothing.
 * Kept to TWO cells and FOUR seeds on purpose: the full 13-cell sweep is an on-demand script, not a
 * suite member. The suite is already ~30 minutes and this gate exists to prove the tool DISCRIMINATES,
 * which two contrasting cells settle just as well as thirteen. Cells picked for contrast, not luck:
 * y17 measured 28 awards on its first run and y27 measured 3, so if the award budget never separates
 * them the tool is not reading what it claims to read. */
test('TRIAGE-DISCRIMINATES: the tool separates cells rather than sorting them all into one bucket', () => {
  const a = CAMP._parkPreviewTriage('y17', 4);
  const b = CAMP._parkPreviewTriage('y27', 4);
  for (const r of [a, b]) {
    assert.ok(r.runs > 0, `${r.id} produced no runs at all (unfiltered=${r.unfiltered}) — nothing was measured`);
    const sum = r.complete + r.undecided.total + r.cyclic + r.misread + r.incomplete.total;
    assert.strictEqual(sum, r.runs, `${r.id}: partition broken`);
  }
  assert.notStrictEqual(a.awards.perRun, b.awards.perRun,
    `y17 and y27 report the same awards-per-run (${a.awards.perRun}) — the evidence budget is the ` +
    'axis that tells "not enough conflict posed" apart from "conflict posed but not decided", and if ' +
    'it cannot separate these two cells it is not measuring anything');
  console.log(`  [TRIAGE-DISCRIMINATES] y17 awards/run=${a.awards.perRun} undecidedPairs/run=${a.undecidedPairsPerRun} | ` +
    `y27 awards/run=${b.awards.perRun} undecidedPairs/run=${b.undecidedPairsPerRun}`);
});
```

- [ ] **Step 2: RED → GREEN**

```bash
TEST_FROM=N node engine.test.js
```
RED(함수 없음 아님 — 이미 있으므로, 수치가 같으면 FAIL)를 확인한 뒤 통과시킨다.
**만약 처음부터 GREEN이면** 두 셀의 `awards.perRun`을 로그로 찍어 실제로 다른지 확인하고, 같다면 대비되는 다른 셀 쌍으로 교체한다.

- [ ] **Step 3: 게이트 실행 시간을 잰다**

```bash
time TEST_FROM=N TEST_TO=N2 node engine.test.js
```
(`N`..`N2` = TRIAGE 게이트 3종.) 기대: **60초 미만**. 넘으면 시드를 4→2로 줄인다. 실제 측정값을 커밋 메시지에 적는다.

- [ ] **Step 4: Commit**

```bash
git add engine.test.js
git commit -m "test(triage): prove the classifier discriminates, on a small sample to stay out of the suite's budget"
```

---

### Task 4: 온디맨드 13셀 스윕 스크립트

**Files:** Create `tools/preview-sweep.mjs`

**Interfaces:**
- Consumes: `_parkPreviewTriage`.
- Produces: 표준출력 순위표. 커밋되지만 **스위트에 들어가지 않는다.**

- [ ] **Step 1: 스크립트를 쓴다**

```js
#!/usr/bin/env node
// preview-sweep.mjs — run the triage over every preview slot and rank them. ON DEMAND ONLY:
// the filter sweep alone can exceed ten minutes on cells whose play cell never gets accepted, so
// this must never join the test suite. Run it in the background and read the log.
//
//   node tools/preview-sweep.mjs [seeds]        # default 24
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const CAMP = require('../campaign.js');

const SEEDS = Number(process.argv[2] || 24);
const previews = CAMP.PARK_CROSSINGS.filter(c => !c.ship);

// Axis 1 — the grade, evaluated in priority order, first match wins. A cell that MISREADS is
// categorically worse than one that merely goes quiet, so it outranks even a broken board.
function grade(r) {
  if (r.runs === 0)      return 'UNMEASURABLE';   // the play cell was never accepted
  if (r.misread > 0)     return 'DISQUALIFIED';   // the readout produced a WRONG order
  if (r.incomplete.total > 0) return 'BROKEN';    // faithful play cannot finish the board
  if (r.complete === r.runs)  return 'SHIPPABLE';
  if (r.cyclic > r.undecided.total) return 'STRUCTURAL';
  return 'UNDERDETERMINED';
}
const RANK = { SHIPPABLE: 0, UNDERDETERMINED: 1, STRUCTURAL: 2, BROKEN: 3, DISQUALIFIED: 4, UNMEASURABLE: 5 };

const rows = [];
for (const cx of previews) {
  const t0 = process.hrtime.bigint();
  const r = CAMP._parkPreviewTriage(cx.id, SEEDS);
  const secs = Number(process.hrtime.bigint() - t0) / 1e9;
  rows.push({ ...r, grade: grade(r), secs });
  console.error(`  ...${cx.id} done in ${secs.toFixed(1)}s`);     // progress on stderr
}
// Axis 2 — distance, within a grade: completion rate first, then the mean undecided-pair gap,
// which separates cells that BOTH read 0/N but sit at very different distances from the bar.
rows.sort((a, b) => RANK[a.grade] - RANK[b.grade]
  || (b.complete / (b.runs || 1)) - (a.complete / (a.runs || 1))
  || a.undecidedPairsPerRun - b.undecidedPairsPerRun);

console.log(`\nPREVIEW TRIAGE — seeds 1..${SEEDS}, ${CAMP.PARK_CAL_TURNS}-turn calibration skip, 6 personas/seed\n`);
console.log('cell  mech      grade            complete   undecPairs/run  awards/run  undecided byPair        incomplete            unfiltered');
for (const r of rows) {
  console.log(
    `${r.id.padEnd(5)} ${String(r.mechanic).padEnd(9)} ${r.grade.padEnd(16)} ` +
    `${String(r.complete).padStart(3)}/${String(r.runs).padEnd(4)} ` +
    `${String(r.undecidedPairsPerRun).padStart(12)}  ${String(r.awards.perRun).padStart(10)}  ` +
    `${JSON.stringify(r.undecided.byPair).padEnd(28)} ${JSON.stringify(r.incomplete.byReason).padEnd(20)} ${r.unfiltered}`
  );
}
console.log('\ngrade order: SHIPPABLE < UNDERDETERMINED < STRUCTURAL < BROKEN < DISQUALIFIED < UNMEASURABLE');
console.log('undecPairs/run = mean of (3 - decided pairs); 0 means every pair got settled.');
console.log('NOTE: anti-mimic leakage is a SEPARATE measurement (_parkY*MimicLeaks) and is deliberately');
console.log('      not folded into this rank — a cell can sit close on pairing and still leak 50%.');
```

- [ ] **Step 2: 소표본으로 스모크**

```bash
node tools/preview-sweep.mjs 2
```
기대: 13행이 찍히고, 각 행의 grade가 위 여섯 중 하나. y18·y19가 `UNMEASURABLE`로 나올 가능성이 높다(착수 전 실측).

- [ ] **Step 3: Commit**

```bash
git add tools/preview-sweep.mjs
git commit -m "tools(triage): on-demand 13-cell preview sweep with a two-axis ranking"
```

---

### Task 5: 전체 스윕 실행 (Phase A 산출)

**Files:** 없음 (측정 실행)

- [ ] **Step 1: background로 24시드 전수 스윕**

```bash
node tools/preview-sweep.mjs 24 > /tmp/preview-triage.log 2>/tmp/preview-triage.progress &
```

**foreground 금지.** 착수 전 실측에서 필터 스윕만으로 600초를 넘겼다.

- [ ] **Step 2: 진행 확인 (완료 알림까지 대기)**

```bash
tail -3 /tmp/preview-triage.progress
```

- [ ] **Step 3: 결과를 읽고 보존한다**

```bash
cat /tmp/preview-triage.log
```

`UNMEASURABLE` 셀이 있으면 그 사실을 **별도로 기록**한다 — "측정 불가"와 "측정해서 0"은 다른 사실이고, 순위표에서 섞으면 거짓말이 된다.

- [ ] **Step 4: 스킵 민감도 확인**

```bash
node -e "
const C=require('./campaign.js');
for(const id of ['y27','y24','y12','y8','y17']){
  const a=C._parkPreviewTriage(id,8,0), b=C._parkPreviewTriage(id,8,C.PARK_CAL_TURNS);
  console.log(id, 'skip0 complete='+a.complete+'/'+a.runs, ' skip'+C.PARK_CAL_TURNS+' complete='+b.complete+'/'+b.runs,
    ' undecPairs '+a.undecidedPairsPerRun+' -> '+b.undecidedPairsPerRun);
}
"
```

스킵 0과 2에서 판정이 갈리는 셀은 그 자체로 발견이다(y8이 과거 이 경로로 6/6 → 0/6이 되었다). 결과를 Task 6 문서에 싣는다.

---

### Task 6: 병렬 해석 + 최종 순위표

**Files:** Create `docs/superpowers/plans/2026-07-22-preview-triage-findings.md`

**Interfaces:**
- Consumes: Task 5의 수치표.

- [ ] **Step 1: 서브에이전트 넷을 한 메시지에서 동시에 띄운다**

`subagent_type`은 `general-purpose`. **네 번의 Agent 호출을 한 메시지에** 넣는다(순차로 띄우면 병렬이 아니다).

그룹 배정 — **census에 맞춰 측정 가능/불가로 가른다.** 측정 불가 4셀은 다른 질문을 받으므로 한 그룹으로 묶는다:

| 그룹 | 셀 | 질문 |
|---|---|---|
| A | y12 · y14 · y8 · y10 | 원년 4종 — 왜 미결정인가 |
| B | y17 · y23 · y25 | y17은 어워드 28로 유일한 풍족 셀 — 그런데도 왜 못 넘는가 |
| C | y27 · y24 | 신규 2종 |
| **D** | **y6 · y18 · y19 · y21** | **왜 필터가 소진하는가** — 아래 별도 지시문 |

**A·B·C 지시문** — 각 서브에이전트에게 **아래를 그대로** 전달한다(수치표는 Task 5 산출물을 붙여 넣는다):

```
아래 진단 수치를 받아 담당 셀들을 해석하라. 작업 디렉터리는 <저장소 절대경로>.

■ 담당 셀: <그룹의 셀 목록>
■ 수치표:
<Task 5의 해당 행들을 그대로 붙여넣기>

■ 절대 금지
- 코드를 한 줄도 수정하지 마라. 커밋하지 마라. 읽기 전용이다.
- 전체 스위트를 돌리지 마라(~30분).
- 보드·시그니처·reads를 고치려 들지 마라. 이 작업은 진단이다.

■ 답할 것 (셀마다)
1. 지배적 실패 모드는 무엇인가 — 수치표의 grade와 그 근거
2. 미결정이면 **어느 쌍**(GC/GN/CN)이고, 보드의 **어떤 특징**이 그 쌍을 못 만드는가.
   `_parkPreviewTriage(id, 8)`을 직접 돌려 확인해도 좋다(셀당 수십 초).
3. 그 셀의 시그니처·reads(engine.js의 해당 모듈 블록)가 그 진단과 앞뒤가 맞는가
4. 바꿀 만한 **가장 작은 레버** 하나 — 지목만 하고 구현하지 마라. 왜 그것이 최소인지 한 줄
5. 어워드 예산(awards/run)이 3 미만이면, 그건 "판별 실패"가 아니라 "증거 부족"이다.
   쌍이 셋인데 어워드가 셋이면 스킵 하나로 미결정이 확정된다 — 해당하면 명시하라.

■ 반드시
- 모든 수치에 단위와 시드 범위를 붙여라.
- 추측과 확인을 구분해 쓰라. 코드에서 확인한 것과 짐작한 것을 섞지 마라.
- 막히면 추측하지 말고 중단·보고하라.

■ 종료 보고: 셀마다 위 5개 항목, 그리고 담당 셀들이 공유하는 실패 패턴이 있으면 그것.
```

**D 지시문 (측정 불가 4셀 — 다른 질문)**:

```
담당 셀 y6 · y18 · y19 · y21 은 seeds 1..24 전부에서 _parkCrossingPlayCell이 플레이 셀을
수락하지 않는다(play.filtered !== true). 즉 쌍 측정이 시작조차 못 한다. 작업 디렉터리는 <저장소 절대경로>.

■ 절대 금지
- 코드를 한 줄도 수정하지 마라. 커밋하지 마라. 읽기 전용이다.
- 전체 스위트를 돌리지 마라(~30분).
- 필터를 느슨하게 만들어 "고치려" 들지 마라. 이 작업은 진단이다.

■ 답할 것 (셀마다)
1. _parkCrossingPlayCell의 필터가 무엇을 요구하며, 이 셀에서 어느 조건이 끝내 충족되지 않는가.
   함수를 읽고, 스윕이 몇 개 후보를 훑고 포기하는지 확인하라.
2. 그 실패가 이 셀의 demoMech/playMech 조합에서 나오는 구조적인 것인가,
   아니면 보드 기하의 우연인가. 근거를 코드에서 대라.
3. 네 셀이 공유하는 원인이 있는가. y6·y18·y19·y21의 mechanic과 demoMech를 나란히 놓고 보라.
4. 이 셀들이 허브에 미리보기로 앉아 있다는 사실은 무엇을 뜻하는가 —
   플레이는 되는데 측정만 안 되는 것인가, 아니면 시연×플레이 짝 자체가 성립하지 않는 것인가.
   (runParkCrossing 경로를 확인하라. 허브에서 눌러서 플레이되는 것과 측정되는 것은 다른 경로다.)
5. 승격을 논하려면 무엇이 먼저 해결돼야 하는가 — 지목만 하고 구현하지 마라.

■ 반드시
- 모든 수치에 단위와 시드 범위를 붙여라. 추측과 확인을 구분해 쓰라.
- 막히면 추측하지 말고 중단·보고하라.

■ 종료 보고: 셀마다 위 5개 항목 + 네 셀의 공통 원인 여부.
```

- [ ] **Step 2: 결과를 순위표로 합친다**

`docs/superpowers/plans/2026-07-22-preview-triage-findings.md`에 쓴다. 반드시 포함:

- 두 축 순위표(등급 → 거리), `UNMEASURABLE` 셀은 **별도 칸**
- 셀마다: 지배 실패 모드 · 어느 쌍 · 왜 · 가장 작은 레버
- **흉내 누출 칸을 따로** (`_parkY*MimicLeaks` 기존 값 — 순위에 섞지 않는다)
- 스킵 민감도(Task 5 Step 4)
- **어떤 슬롯도 승격되지 않았음**을 명시
- 서브에이전트 보고 중 **오케스트레이터가 직접 재확인한 것과 하지 않은 것**을 구분

- [ ] **Step 3: 전체 스위트 background 1회**

```bash
node engine.test.js > /tmp/suite.log 2>&1 &
```
완료 후 `tail -5 /tmp/suite.log`로 `FAIL 0` 확인.

- [ ] **Step 4: Commit**

```bash
git add docs/superpowers/plans/2026-07-22-preview-triage-findings.md
git commit -m "docs(triage): ranked findings for the 13 previews (no slot promoted)"
```

---

## Self-Review 결과

- **스펙 커버리지**: §1 진단 함수 → Task 1 · §2 드리프트 → Task 2 · §3 병렬 해석 → Task 6 · §4 두 축 순위 → Task 4(grade/RANK)+Task 6 · §5 게이트 3종 → Task 1·2·3, 비용 격리 → Task 3 Step 3 + Task 4 주석.
- **스펙에서 고친 것 둘**: ⑴ `byReason`에 **`drown` 추가**(실측으로 5종 확인) ⑵ **`unfiltered` 버킷 신설** — 스펙에는 없었고, y18·y19에서 실제로 발생한다. 스펙의 "B그룹이 demo-only라 측정 불가일 수 있다"는 가설은 **원인이 틀렸다**(플레이 레그는 있고, 필터가 소진한다). 결과는 같지만 이유가 다르므로 계획서가 정정한다.
- **타입 일관성**: `_parkPreviewTriage(id, seeds, skip)` 시그니처가 Task 1·3·5·6에서 동일. 반환의 `undecided.byPair` 키는 `_PARK_PAIRS` 순서(GC/GN/CN)와 일치. `grade()`의 여섯 값과 `RANK` 키가 일치.
- **비용**: 커밋 게이트는 2셀×4시드(목표 60초 미만, Task 3 Step 3에서 실측), 전수 스윕은 온디맨드 background.
- **남은 불확실성**: Task 2 Step 1의 첫 게이트 형태는 의도적으로 느슨하고 Step 3에서 삼자 대조로 교체한다 — red-first를 지키되 최종형이 진짜 비교가 되도록 두 단계로 나눴다.
