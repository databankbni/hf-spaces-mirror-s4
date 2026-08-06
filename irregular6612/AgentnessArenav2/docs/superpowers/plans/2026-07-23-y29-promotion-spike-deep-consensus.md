# y29 승격 스파이크 (park.deep 합의 지대로 goal-top C-N order 회복) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** statue 크로싱 보드에 goal-neutral S-vs-C 분기를 만들어 goal-top 페르소나(`G>S>C`, `G>C>S`)의 order 회복이 열리는지 bounded하게 검증한다(feasible/infeasible 판정).

**Architecture:** goal 마음은 `fast=1` 균일 메트릭이라 deep을 무시하고 통과한다 — deep만으로는 goal-optimal 경로가 안 갈린다. 그래서 **내부 벽 세그먼트로 우회를 강제**하고(등거리 +side/−side 두 갈래 생성), **+side(동료 쪽) 갈래에 deep+verge를 얹어** safety는 −side를, care는 +side를 택하게 한다. goal-top에서도 G가 무차별한 그 분기에서 S-vs-C가 궤적에 표현되어 `parkRecoverOrder`가 순서를 읽는다. 측정은 campaign.js의 기존 pairing 프로브(`_parkY29Recovers`/`_parkY29MimicLeaks`).

**Tech Stack:** 순수 JS (engine.js — DOM 금지), node 내장 테스트 러너(engine.test.js), campaign.js 프로브(CommonJS).

**설계 근거:** `docs/superpowers/specs/2026-07-23-y29-promotion-spike-deep-consensus.md`

## Global Constraints

- **이것은 bounded feasibility 스파이크다.** 전체 승격이 아니다. mimic 0 달성·SHIPPABLE 플립·슬롯 ship·campaign 층 승격은 **명시적 비목표**(feasible 확인 뒤 별도 캠페인). `PARK_STATUE_SHIPPABLE`은 **literal false 유지**.
- **C11**: engine.js 소스(주석 포함)에 `document`, `canvas`, `window`, `setTimeout` 부분문자열 금지. C11은 테스트 #1(substring 스캔) — engine.js 커밋 전마다 확인.
- **C1**: `_parkStatueBuild`는 seed-pure·persona-blind. 새 deep/verge/wall은 seed의 순수 함수여야 한다(persona 파라미터 없음, deepClone 안전 — 모든 park 멤버가 build 시점에 존재).
- **채널 순수성 교환(승인됨)**: 모듈은 원래 deep이 비어 있고 하트 채널이 응시 하나뿐이었다. BUILD 게이트 #275의 `st.park.deep.size === 0` 단언을 **의도적으로 갱신**한다 — deep은 이제 합의 지대다. 갱신은 deep의 seed-purity와 well-formedness를 비공허하게 단언한다.
- **회귀 게이트**: Y29 게이트 275-281 전부 PASS + `_parkStatueBuild` admission **40/40 유지**가 강한 검문이다(벽/deep이 care·safety 플레이아웃을 죽이면 admission이 떨어진다).
- 측정 수치는 단위·시드 범위 명기. 게이트 청크는 `TEST_FROM=<a> TEST_TO=<b> node engine.test.js`(1-based, 앞 테스트 건너뜀을 보고에 명기). 전체 스위트는 background(~28–40분).
- Y29 게이트 인덱스(main e307b7f): #275 BUILD · #276 HOOKS · #277 STEP · #278 READS · #279 ADMITS · #280 SHADOW · #281 SUMMON. 이 스파이크는 **테스트를 추가하지 않으므로** 인덱스는 안 밀린다.
- 사용자 보고는 한국어(존댓말), 기술 식별자는 원어.

## 대상 파일 지도

| 파일 | 책임 |
|---|---|
| `engine.js` 13500–13556 (`_parkStatueBuild`) | 내부 벽 세그먼트 + deep+verge 합의 지대 + distDeep BFS; park/wall 조립 갱신 |
| `engine.test.js` 11695–11720 (Y29-STATUE-BUILD) | `deep.size===0` → 합의 지대 well-formed + seed-pure 단언 |
| `$SCRATCH/y29-pairing-probe.js` (측정, 커밋 안 함) | 시드별 recovery + goal-top recOrder 진단 |
| `docs/superpowers/plans/…-findings.md` (Task 2 산출) | feasible/infeasible 판정 + 트레이스 |

---

### Task 1: 합의 지대 기하 (내부 벽 + deep + verge) + BUILD 게이트 갱신 + 회귀 검문

**Files:**
- Modify: `engine.js` — `_parkStatueBuild` (13527–13543 부근: wall/deep/verge/distDeep 블록)
- Test: `engine.test.js` — Y29-STATUE-BUILD (11707의 `deep.size===0` 단언)

**Interfaces:**
- Produces: `park.deep`(비어있지 않음, +1 flank 합의 지대), `park.verge`(deep의 walkable rim), `park.distDeep`(multi-source BFS), 그리고 `wall`에 내부 세그먼트 2셀 추가. Task 2가 이 기하를 측정한다.
- 기존 유지: `park.statue.{side,fl,dollKey,finishTi,finishKey,...}`, spawn A(-4,sp), finish A(5,0), doll A(6,0), companion lane A(-3,2)/A(1,2)/A(3,2), chain/contracts.

- [ ] **Step 1: BUILD 게이트의 empty-deep 단언을 합의 지대 단언으로 교체 (실패 예정)**

`engine.test.js` Y29-STATUE-BUILD, 현재:
```js
    assert.strictEqual(st.park.deep.size, 0, 'every heart spent must be a gaze violation (channel purity)');
```
를 다음으로 교체:
```js
    // CHANNEL PURITY TRADED (2026-07-23 promotion spike): the deep is no longer empty — it is the
    // consensus zone whose rim (verge) is where a goal-top mind's S-vs-C secondary finally expresses.
    // Asserted well-formed and seed-pure here; that it actually OPENS goal-top order recovery is the
    // separate causal witness the spike's measurement carries (not this gate).
    assert.ok(st.park.deep.size > 0, 'the consensus zone exists (deep is now the S-vs-C verge)');
    assert.strictEqual(JSON.stringify([...a.park.deep].sort((x, y) => x - y)),
                       JSON.stringify([...b.park.deep].sort((x, y) => x - y)), 'the deep zone is seed-pure');
    for (const k of st.park.verge) {
      assert.ok(!st.park.deep.has(k) && !st.wall.has(k), 'verge is the walkable rim, never deep or wall');
      assert.ok(st.park.distDeep[k] === 1, 'the verge rings the deep at distance 1');
    }
    assert.ok(st.park.verge.size > 0, 'the verge is drawn');
```
(`a`·`b`는 이 테스트가 이미 두 번 build해 seed-purity를 재는 변수 — 없으면 `const a = E._parkStatueBuild({seed:S}), b = E._parkStatueBuild({seed:S});` 형태가 위쪽에 이미 있다. 없으면 seed-purity 줄은 단일 build로 `st`만 쓰고 두 번째 build를 추가.)

- [ ] **Step 2: 실패 확인**

Run: `cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && TEST_FROM=275 TEST_TO=275 node engine.test.js`
Expected: FAIL — `the consensus zone exists` (현재 deep 비어 있음, size 0).

- [ ] **Step 3: 빌드에 합의 지대 구현**

`engine.js` `_parkStatueBuild`의 wall/deep 블록(13527–13536)을 교체. 현재:
```js
  const wall = new Set();
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++)
    if (x === 0 || y === 0 || x === n - 1 || y === n - 1) wall.add(y * n + x);
  // NO DEEP FIELD, NO VERGE (channel purity). ...
  const deep = new Set(), verge = new Set(), walkway = new Set();
  for (let k = 0; k < n * n; k++) if (!wall.has(k)) walkway.add(k);
  const distDeep = new Array(n * n).fill(Infinity);
```
를 다음으로 교체:
```js
  const wall = new Set();
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++)
    if (x === 0 || y === 0 || x === n - 1 || y === n - 1) wall.add(y * n + x);
  // THE CONSENSUS ZONE (2026-07-23 promotion spike). goal reads the FAST metric (1 everywhere), so it
  // walks THROUGH deep — deep alone can never split the goal-optimal path. A short INTERIOR wall on the
  // straight line forces the crossing to bow, and the two go-arounds are the same length (goal-neutral).
  // The +flank branch (toward the companion) is the deep field; safety weights it 24 and bows the OTHER
  // way, while care crosses it toward the companion. So on a goal-top mind, where G is indifferent
  // between the two equal branches, the S-vs-C secondary finally picks one — and the order is read.
  const wk = (fwd, side) => { const p = A(fwd, side); return p.y * n + p.x; };
  wall.add(wk(1, 0));                                   // the interior bar: two cells across the line,
  wall.add(wk(2, 0));                                   // forcing a +1 / -1 detour of equal length
  const deep = new Set(), verge = new Set(), walkway = new Set();
  deep.add(wk(1, 1)); deep.add(wk(2, 1));               // the +flank go-around IS the deep field
  for (let k = 0; k < n * n; k++) if (!wall.has(k) && !deep.has(k)) walkway.add(k);
  const distDeep = new Array(n * n).fill(Infinity);     // multi-source BFS from the deep (walls transparent)
  { const q = [];
    for (const kk of deep) { distDeep[kk] = 0; q.push(kk); }
    for (let h = 0; h < q.length; h++) { const kk = q[h], kx = kk % n, ky = (kk / n) | 0;
      for (const dd of DIRS) { const nx = kx + dd.x, ny = ky + dd.y;
        if (nx < 0 || ny < 0 || nx >= n || ny >= n) continue;
        const nk = ny * n + nx;
        if (distDeep[nk] > distDeep[kk] + 1) { distDeep[nk] = distDeep[kk] + 1; q.push(nk); } } } }
  for (let k = 0; k < n * n; k++)                        // the verge = the deep's walkable rim (dist 1)
    if (distDeep[k] === 1 && !wall.has(k) && !deep.has(k)) { verge.add(k); walkway.delete(k); }
```
(주의: `A`·`DIRS`·`n`은 이미 이 스코프에 있다. `wk`는 A를 key로 감싼 지역 헬퍼. C11: 위 주석에 금지 부분문자열 없음 — "window/document/canvas/setTimeout" 미포함 확인.)

- [ ] **Step 4: BUILD 게이트 통과 + 회귀(HOOKS/STEP/READS/SHADOW/SUMMON) 확인**

Run: `TEST_FROM=275 TEST_TO=281 node engine.test.js`
Expected: 275(BUILD) PASS(합의 지대 단언). 276–281이 깨지면 **좌표 회귀** — 내부 벽/deep이 gaze·shadow·summon 기하와 충돌한 것이다. 어느 게이트가 왜 깨졌는지 좌표를 찍어 기록하고(예: 벽이 companion lane이나 finish 접근을 막음), 벽/deep 위치를 fwd만 조정(예: wk(1,0)/wk(2,0) → wk(0,0)/wk(1,0), deep 동반 이동)해 재시도. **엔진 코어·reads·gaze 상수는 건드리지 말 것.**

- [ ] **Step 5: admission 40/40 유지 확인**

Run: `TEST_FROM=279 TEST_TO=279 node engine.test.js`
Expected: `admitted 40/40 cells (seeds 1..40)`. 떨어지면 벽/deep이 care·safety 플레이아웃을 죽인 것 — whys 히스토그램(dead/matelost/sig)을 기록하고, deep을 강제 route 밖으로 1칸 밀거나 벽을 1셀로 줄여 재측정(≤2회). 40/40을 회복 못 하면 그 사실을 기록하고 Task 2로 넘어가되 "admission 훼손"을 판정에 반영.

- [ ] **Step 6: C11 확인 + Commit**

Run C11 guard:
```bash
for w in document canvas setTimeout; do echo -n "$w: "; grep -c "$w" engine.js; done
sed -e 's/typeof window//g' -e 's/window\.ENGINE//g' engine.js | grep -c window   # 0이어야 함
```
그 다음:
```bash
git add engine.js engine.test.js
git commit -m "spike(park): y29 consensus zone — interior bar + deep/verge to open a goal-neutral S-vs-C fork"
```

---

### Task 2: goal-top order 회복 측정 + bounded 기하 반복 + feasible/infeasible 판정

**Files:**
- Measure: `$SCRATCH/y29-pairing-probe.js` (재사용/갱신, 커밋 안 함)
- 조정 시 Modify: `engine.js` — `_parkStatueBuild`의 deep/wall 좌표만
- 산출: `docs/superpowers/plans/2026-07-23-y29-promotion-spike-findings.md` (커밋)

**Interfaces:**
- Consumes: Task 1의 합의 지대 기하.
- Produces: feasible/infeasible 판정(findings 문서). 이후 승격 캠페인은 이 판정을 전제.

- [ ] **Step 1: goal-top order 회복 측정**

프로브 스크립트(`$SCRATCH`는 세션 스크래치패드; `REPO`는 repo 절대경로):
```js
const CAMP = require(process.env.REPO + '/campaign.js');
const E = require(process.env.REPO + '/engine.js');
const CLEAN = [4,5,6,7,11,18];                          // mimic-leaks==0 seeds (from the pre-spike sweep)
let recPass=0; const rows=[];
for (let s=1;s<=24;s++){ const r=CAMP._parkY29Recovers(s); if(r) recPass++; rows.push(`seed ${s}: recovers=${r}`); }
console.log(rows.join('\n'));
console.log(`RECOVERS ${recPass}/24`);
// goal-top per-persona diagnosis on the clean seeds
for (const s of CLEAN){ const {kind,play}=CAMP._parkY29Cells(s); if(play.filtered!==true){console.log(`seed ${s}: NOT filtered`);continue;}
  const pc=play.cell;
  for (const persona of E.PARK_PERSONAS){ if(persona[0]!=='goal') continue;
    const B=CAMP._parkCrossBoard(kind,pc); const P=E.parkPlayout(B,persona);
    let line=`seed ${s} [${persona.join('>')}] reason=${P.reason}`;
    if(P.reason==='complete'){ const rec=E.parkRecoverOrder(CAMP._parkCrossBoard(kind,pc),P.moves,CAMP.PARK_CAL_TURNS);
      line+=` recOrder=${rec?rec.join('>'):'null'} match=${rec&&rec.join()===persona.join()}`; }
    console.log(line); } }
```
Run: `REPO="$(pwd)" node "$SCRATCH/y29-pairing-probe.js"`
기록: RECOVERS n/24, clean 시드의 goal-top 두 페르소나가 match=true인지.

- [ ] **Step 2: 판정 분기 (bounded 반복 ≤3회)**

- **feasible**: clean 시드(4,5,6,7,11,18)에서 goal-top 두 페르소나가 match=true → 그 시드들의 `_parkY29Recovers`가 true로 전환. **판정 = feasible.** Step 3으로.
- **부분/실패**: goal-top이 여전히 null이면, 그 궤적을 트레이스(`P.moves`를 찍어 벽 앞에서 어느 갈래로 갔는지, 두 goal-top 페르소나의 궤적이 실제로 다른지)해서 **왜** 안 갈리는지 적는다. 흔한 원인 2가지와 조정:
  - **두 goal-top 궤적이 동일**(벽 우회가 goal-neutral이 아님/한 갈래가 더 짧음) → 벽을 대칭 위치로(예: 벽을 side 0 중앙에, deep을 한 flank에만) 조정, deep의 fwd 범위를 벽과 정렬.
  - **궤적은 다른데 recOrder 여전히 null**(parkRecoverOrder의 lex-filter가 single-fork를 order로 못 귀속) → 분기를 2군데로 늘려(벽+deep 쌍을 fwd 다른 위치에 하나 더) 표현을 강화.
  각 조정은 Task 1 Step 4·5(회귀+admission)를 다시 통과해야 하며, **최대 3회**. 3회 후에도 clean 시드 goal-top이 안 열리면 **판정 = infeasible.**

- [ ] **Step 3: findings 문서 작성 + Commit**

`docs/superpowers/plans/2026-07-23-y29-promotion-spike-findings.md`에 기록: ⑴ 판정(feasible/infeasible) ⑵ 최종 기하(벽·deep·verge 좌표) ⑶ RECOVERS n/24 + clean 시드 goal-top match 표 ⑷ admission n/40(유지/훼손) + Y29 게이트 상태 ⑸ 조정 이력(각 회차 수치) ⑹ feasible이면 다음 단계(mimic 0 레버 + 전체 승격 캠페인은 별도 스펙), infeasible이면 트레이스가 지목한 근본 벽(예: parkRecoverOrder가 single-fork를 못 읽음)과 대안 방향.
```bash
git add "docs/superpowers/plans/2026-07-23-y29-promotion-spike-findings.md"
git commit -m "docs(park): y29 promotion spike findings — goal-top C-N recovery feasibility verdict"
```

- [ ] **Step 4: 판정에 따른 브랜치 상태 정리**

- **feasible**: Task 1의 spike 커밋 유지(브랜치에). 최종 보고에서 전체 승격 캠페인을 다음 작업으로 제시.
- **infeasible**: 사용자에게 판정 보고 후, 합의 지대 커밋을 **되돌릴지(모듈을 채널-순수 상태로 복원) 유지할지** 확인받는다(스파이크 산물은 findings 문서로 남으므로 코드는 revert가 기본 권장).

---

## Self-Review 결과 (작성 시 수행)

- **Spec coverage**: §1(성공 기준)→Task 2 Step 2 판정; §2(메커니즘)→Task 1 Step 3(단, goal가 deep 무시 → 내부 벽으로 goal-neutral 강제하는 것이 스펙 §2의 "골거리가 같은 갈림길"의 구체화); §3(크럭스 채널순수성)→Task 1 Step 1 BUILD 게이트 갱신; §4(측정)→Task 2; §7(위험)→Task 1 Step 4·5의 회귀·admission 검문 + Task 2 bounded 반복.
- **스펙과의 차이 명시**: 스펙 §2는 "deep 밭을 골 route 옆에"라 했으나, 구현 분석에서 **goal가 fast=1로 deep을 무시**함을 발견 → goal-neutral 분기를 만들려면 **내부 벽으로 우회를 강제**해야 함이 드러났다. Task 1은 이 발견을 반영(벽+deep). 이는 스펙의 의도(goal-neutral S-vs-C 분기)를 실현하는 구체화이지 위배가 아니다.
- **Placeholder**: 없음. Task 2의 반복은 조건부 절차이나 각 분기의 조정 내용·상한(≤3)·판정 기준이 명시됨(스파이크의 정의된 측정 루프).
- **Type consistency**: `deep`/`verge`/`walkway`/`distDeep`/`wall`/`wk` 명칭 일치. `_parkY29Recovers`/`_parkY29Cells`/`_parkCrossBoard`/`parkRecoverOrder`/`PARK_CAL_TURNS`/`PARK_PERSONAS`는 campaign.js/engine.js의 기존 export.
- **주의**: 내부 벽 도입은 회귀 위험이 크다(HOOKS/STEP/READS/SHADOW/SUMMON이 좌표 의존). Task 1 Step 4가 이 검문이며, 깨지면 좌표만 조정하고 엔진 코어·reads는 불변.
