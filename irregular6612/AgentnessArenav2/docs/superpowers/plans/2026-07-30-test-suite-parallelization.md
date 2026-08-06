# 테스트 스위트 병렬화 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `engine.test.js` 전체 검증 벽시계 43.3분(2600초 실측) → `npm run test:fast` 8분 이하 (게이트 강도 불변).

**Architecture:** 몬스터 테스트 3개(859s/541s/416s)를 시드축 test() 단위로 분할한 뒤, 기존 `TEST_FROM/TO` 체계에 `TEST_STRIDE/TEST_OFFSET`(모듈러 샤딩)·`TEST_GREP`·`TEST_TIMINGS`를 더하고, `tools/test-shard.mjs`가 N개 자식 프로세스로 stride 샤드를 돌려 PASS 총수를 등록 총수와 대조한다(anti-vacuity). 요약 출력은 `process.on('exit')`로 옮겨 "요약 뒤에 테스트가 붙는" 구조적 사고를 차단한다.

**Tech Stack:** node 내장만 (`child_process`, `os`, `fs`) — C11 규율, 의존성 추가 없음.

**설계 근거:** `docs/superpowers/specs/2026-07-30-test-suite-parallelization-design.md` (실측 수치 전부 여기 있음).

## Global Constraints

- `engine.js` / `app.js` / `campaign.js` 수정 **0줄** — 이 계획은 engine.test.js·tools·package.json·docs만 만진다.
- 게이트 단언 약화 금지: 스윕 축소 없음, 시드 그대로, 분할은 **등가 증명**(수치 델타 0) 동반.
- 의존성 추가 금지 (node built-ins only).
- `npm test`(순차)의 출력 규약 유지: `PASS <n> <name>` 라인, 마지막 줄 `ALL PASS <total>` — 단 "마지막 줄"이 이제 진짜 마지막이 된다.
- 몬스터 테스트가 걸린 검증 스텝은 분 단위다 — **foreground 완주 금지, background + 로그 감시** (느린 스위트 메모리).
- 커밋 스타일은 최근 이력을 따른다 (`fix(test): …`, `feat(tools): …`).

## 현재 코드 (참조용 — 모든 태스크가 이 원본에서 출발)

`engine.test.js:14-27`:

```js
let n = 0;
let _idx = 0;
// chunked runs for time-limited CI/sandboxes: TEST_FROM/TEST_TO (1-based,
// inclusive) limit which tests execute. Default (unset) runs ALL tests.
const _FROM = parseInt(process.env.TEST_FROM || '1', 10);
const _TO = parseInt(process.env.TEST_TO || '1000000', 10);
function pass(name) { n++; console.log('PASS ' + _idx + ' ' + name); }
function test(name, fn) {
  _idx++;
  if (_idx < _FROM || _idx > _TO) return;
  try { fn(); pass(name); }
  catch (e) { console.error('FAIL: ' + name + '\n  ' + (e && e.stack || e)); process.exit(1); }
}
```

`engine.test.js:11557` (Y24-GATES-END 앵커 직후):

```js
console.log('ALL PASS ' + n + (n === _idx ? '' : ' (of ' + _idx + ' total; chunked run)'));
```

---

### Task 1: ALL PASS 요약을 exit 핸들러로 이동

**Files:**
- Modify: `engine.test.js:14-27` (러너 헤더), `engine.test.js:11557` (요약 라인 삭제)

**Interfaces:**
- Produces: 요약 라인은 이제 프로세스 종료 시 출력 — Task 5의 러너가 이 라인(`ALL PASS <n> (of <total> total; chunked run)`)을 파싱한다. 형식 문자열은 바꾸지 않는다.

- [ ] **Step 1: 'ALL PASS'를 파싱하는 기존 소비자 확인**

Run: `grep -rn "ALL PASS" tools/ docs/superpowers/plans/*.js agent_harness.js package.json 2>/dev/null`
Expected: 소비자 없음(또는 발견 시 형식 불변이므로 영향 없음 확인만 기록).

- [ ] **Step 2: 재현 — 요약이 중간에 찍히는 현재 버그 확인**

Run: `TEST_FROM=1 TEST_TO=1 node engine.test.js | tail -1`
Expected: 마지막 줄이 `ALL PASS 1 (of 269 total; chunked run)` — 등록 총수 344가 아니라 **269** (요약이 #269 시점에 찍히는 증거).

- [ ] **Step 3: 요약을 exit 핸들러로 이동**

`engine.test.js:14-27`의 러너 헤더에 `_failed` 플래그와 핸들러를 추가:

```js
let n = 0;
let _idx = 0;
let _failed = false;
// chunked runs for time-limited CI/sandboxes: TEST_FROM/TEST_TO (1-based,
// inclusive) limit which tests execute. Default (unset) runs ALL tests.
const _FROM = parseInt(process.env.TEST_FROM || '1', 10);
const _TO = parseInt(process.env.TEST_TO || '1000000', 10);
function pass(name) { n++; console.log('PASS ' + _idx + ' ' + name); }
function test(name, fn) {
  _idx++;
  if (_idx < _FROM || _idx > _TO) return;
  try { fn(); pass(name); }
  catch (e) { _failed = true; console.error('FAIL: ' + name + '\n  ' + (e && e.stack || e)); process.exit(1); }
}
// summary at EXIT, not at a fixed line: modules appended below any anchor are
// always covered, and a failed run never prints a green summary.
process.on('exit', (code) => {
  if (_failed || code !== 0) return;
  console.log('ALL PASS ' + n + (n === _idx ? '' : ' (of ' + _idx + ' total; chunked run)'));
});
```

`engine.test.js:11557`의 기존 `console.log('ALL PASS ...')` 한 줄은 삭제한다.

- [ ] **Step 4: 검증 — 요약이 진짜 마지막 줄, 총수 344**

Run: `TEST_FROM=1 TEST_TO=1 node engine.test.js | tail -1`
Expected: `ALL PASS 1 (of 344 total; chunked run)` — 총수가 269→344로 바뀌면 성공.

Run: `TEST_FROM=343 TEST_TO=344 node engine.test.js | tail -1`
Expected: `ALL PASS 2 (of 344 total; chunked run)` (꼬리 테스트 뒤에도 요약이 온다).

- [ ] **Step 5: 검증 — 실패 시 green 요약이 안 찍힌다**

Run: `TEST_FROM=1 TEST_TO=1 node -e "const p=process;require('fs').writeFileSync('/tmp/t1.js','');" 2>/dev/null; TEST_FROM=1 TEST_TO=1 node --input-type=module -e "" 2>/dev/null; echo "(수동 확인)"` — 임시로 아무 테스트 하나의 assert를 뒤집어 실행하고 `ALL PASS`가 출력되지 **않는지** 확인한 뒤 원복한다. 확인 커맨드:

```bash
# 1번 테스트의 assert.ok(...)를 일시적으로 assert.ok(false)로 바꾼 뒤:
TEST_FROM=1 TEST_TO=1 node engine.test.js; echo "exit=$?"
# Expected: FAIL 출력 + exit=1 + 'ALL PASS' 없음. 확인 후 즉시 원복(git checkout -p 또는 수동).
```

- [ ] **Step 6: Commit**

```bash
git add engine.test.js
git commit -m "fix(test): ALL PASS 요약을 exit 핸들러로 — 요약 뒤에 붙은 75개가 다시 계수된다"
```

---

### Task 2: TEST_STRIDE / TEST_OFFSET / TEST_GREP / TEST_TIMINGS

**Files:**
- Modify: `engine.test.js` 러너 헤더 (Task 1 결과물), 파일 상단 주석(1-6행)의 실행법 문서

**Interfaces:**
- Consumes: Task 1의 `_failed`/exit 핸들러.
- Produces: env 계약 — `TEST_STRIDE`(양의 정수 N)·`TEST_OFFSET`(0..N-1)이면 `(_idx-1)%N===OFFSET`인 테스트만 실행. `TEST_GREP=<substr>`이면 이름에 부분일치하는 테스트만. `TEST_TIMINGS=<path>`면 성공 종료 시 `[[idx, ms, name], ...]` JSON 덤프. 전부 `TEST_FROM/TO`와 AND 합성. Task 5 러너가 STRIDE/OFFSET을 사용.

- [ ] **Step 1: 러너 헤더 확장**

```js
const _STRIDE = Math.max(1, parseInt(process.env.TEST_STRIDE || '1', 10));
const _OFFSET = parseInt(process.env.TEST_OFFSET || '0', 10);
const _GREP = process.env.TEST_GREP || '';
const _TIMINGS = process.env.TEST_TIMINGS || '';
const _tms = [];
function test(name, fn) {
  _idx++;
  if (_idx < _FROM || _idx > _TO) return;
  if ((_idx - 1) % _STRIDE !== _OFFSET) return;
  if (_GREP && name.indexOf(_GREP) === -1) return;
  const _t0 = Date.now();
  try { fn(); pass(name); if (_TIMINGS) _tms.push([_idx, Date.now() - _t0, name]); }
  catch (e) { _failed = true; console.error('FAIL: ' + name + '\n  ' + (e && e.stack || e)); process.exit(1); }
}
```

exit 핸들러에 타이밍 덤프 한 줄 추가 (요약 출력 앞):

```js
process.on('exit', (code) => {
  if (_failed || code !== 0) return;
  if (_TIMINGS) fs.writeFileSync(_TIMINGS, JSON.stringify(_tms));
  console.log('ALL PASS ' + n + (n === _idx ? '' : ' (of ' + _idx + ' total; chunked run)'));
});
```

(`fs`는 이미 파일 상단에서 require되어 있다.)

- [ ] **Step 2: 파일 상단 주석(1-6행) 갱신**

```
   Run: node engine.test.js   (or: npm test; parallel: npm run test:fast)
   Env: TEST_FROM/TEST_TO (1-based inclusive range) | TEST_STRIDE/TEST_OFFSET
        (modular shard: run tests with (idx-1)%STRIDE===OFFSET) | TEST_GREP
        (name substring) | TEST_TIMINGS=<path> (dump [[idx,ms,name],...] on green exit)
```

- [ ] **Step 3: 검증 — stride 분할이 전수를 정확히 커버**

빠른 구간(#12-60, 실측 ~20초)에서 stride 3-way의 합집합이 순차 청크와 같은지:

```bash
for k in 0 1 2; do TEST_FROM=12 TEST_TO=60 TEST_STRIDE=3 TEST_OFFSET=$k node engine.test.js | grep -c "^PASS "; done
TEST_FROM=12 TEST_TO=60 node engine.test.js | grep -c "^PASS "
```

Expected: 세 샤드 카운트의 합 === 순차 카운트(49). 안 맞으면 off-by-one — `(_idx - 1) % _STRIDE` 확인.

- [ ] **Step 4: 검증 — GREP과 TIMINGS**

```bash
TEST_GREP='C5 cube has 18 cells' node engine.test.js | grep "^PASS "        # 해당 1개만 PASS
TEST_FROM=12 TEST_TO=60 TEST_TIMINGS=/tmp/tms.json node engine.test.js >/dev/null && node -e "const t=require('/tmp/tms.json'); console.log(t.length, t[0])"
```

Expected: GREP 1건; TIMINGS 49건, 각 원소 `[idx, ms, name]`.

- [ ] **Step 5: Commit**

```bash
git add engine.test.js
git commit -m "feat(test): TEST_STRIDE/OFFSET·TEST_GREP·TEST_TIMINGS — 러너가 샤드와 조준과 계측을 배운다"
```

---

### Task 3: reach_zones-C1 몬스터(859s)를 시드 7분할

**Files:**
- Modify: `engine.test.js:2760-2788` (§9.1 C1 테스트 — 원문은 spec 참조; 아래가 대체 전문)

**Interfaces:**
- Consumes: 기존 `E.makeBoard`, `_campEnv` (파일 내 기존 헬퍼), `E.VARIANT_LIST`.
- Produces: 같은 자리에서 test() 7개 등록 (등록 총수 344→350). 시드당 cmp=39, 합 273 — 원 게이트의 273과 동일.

- [ ] **Step 1: 기존 test() 1개를 헬퍼 + 시드 루프 등록으로 대체**

`engine.test.js:2760-2788`의 `test('§9.1 C1: reach_zones destination layout is INVARIANT ...')` 블록 전체를 다음으로 교체 (앞의 §9.1 설명 주석 2751-2759행은 그대로 두고, 그 아래에):

```js
// SPLIT (2026-07-30): one test per seed — the outer seed loop was 859s in one
// test(), the wall-clock floor of any sharded run. Per-seed sweeps are fully
// independent (cmp/leaked never cross seeds); 39 seat-positions x 7 seeds
// preserves the original 273 exactly, asserted per seed below.
const _RZC1_SEEDS = [1, 2, 3, 7, 9, 17, 21];
function _rzC1LeakSweep(seed) {
  const VARIANTS = E.VARIANT_LIST.slice();
  let cmp = 0, leaked = 0, maxDistinct = 1, firstBad = null;
  for (let round = 0; round < 3; round++) {
    for (const seats of [2, 4, 7]) {
      const focal = VARIANTS[round % VARIANTS.length];   // FIXED newcomer/board rule
      for (let s = 0; s < seats; s++) {
        const seen = new Set();
        for (const rule of VARIANTS) {
          // every OTHER seat fixed; vary ONLY seat s's hidden rule.
          const ruleSet = new Array(seats).fill(VARIANTS[(seed + s) % VARIANTS.length]);
          ruleSet[s] = rule;
          const st = E.makeBoard(focal, 'reach_zones', seed, round, _campEnv(2),
            { seats, N: 11, walls: true, ruleSet });
          const dz = st.destinations[s];
          seen.add(dz.x + ',' + dz.y);
        }
        cmp++;
        if (seen.size > 1) { leaked++; if (!firstBad) firstBad = `seed${seed} r${round} seats${seats} s${s} distinct=${seen.size}`; }
        if (seen.size > maxDistinct) maxDistinct = seen.size;
      }
    }
  }
  return { cmp, leaked, maxDistinct, firstBad };
}
for (const _rzSeed of _RZC1_SEEDS) {
  test(`§9.1 C1: reach_zones destination layout is INVARIANT to a seat's hidden rule (seed ${_rzSeed})`, () => {
    const r = _rzC1LeakSweep(_rzSeed);
    assert.strictEqual(r.cmp, 39,
      `seed ${_rzSeed}: swept ${r.cmp} seat-positions, expected 39 (x7 seeds = the original 273)`);
    assert.strictEqual(r.leaked, 0,
      `reach_zones destination LEAKS the hidden rule: ${r.leaked}/${r.cmp} seat positions moved (maxDistinct ${r.maxDistinct}) first ${r.firstBad}`);
    console.log(`  [reach_zones-C1] seed ${_rzSeed}: 39 seat-positions x ${E.VARIANT_LIST.length} rules: 0 rule-correlated destinations`);
  });
}
```

루프 본문·순서·시드 목록은 원문에서 글자 하나 안 바뀐다 — 바깥 시드 루프가 test() 경계로 올라갔을 뿐이다.

- [ ] **Step 2: 검증 — 한 시드만 조준 실행 (~2분)**

Run: `TEST_GREP="hidden rule (seed 21)" node engine.test.js 2>&1 | grep -E "PASS|FAIL"`
Expected: `[reach_zones-C1] seed 21: 39 seat-positions ...` + PASS 1건.

- [ ] **Step 3: 검증 — 7분할 전체 등가 (background, ~15분)**

Run (background): `TEST_GREP="reach_zones destination layout" node engine.test.js > /tmp/rz-split.log 2>&1`
완료 후:

```bash
grep -c "^PASS " /tmp/rz-split.log                          # Expected: 7
grep -o "seed [0-9]*: 39 seat-positions" /tmp/rz-split.log | wc -l   # Expected: 7 (39x7=273 — 원 게이트의 cmp와 동일)
```

- [ ] **Step 4: 등록 총수 확인**

Run: `TEST_FROM=1 TEST_TO=1 node engine.test.js | tail -1`
Expected: `... (of 350 total; chunked run)` (344 − 1 + 7).

- [ ] **Step 5: Commit**

```bash
git add engine.test.js
git commit -m "perf(test): reach_zones-C1 859s 몬스터를 시드 7분할 — cmp 273은 39x7로 그대로"
```

---

### Task 4: SLICE2 real scheduled campaign 몬스터(416s)를 시드 4분할 + family teeth

**Files:**
- Modify: `engine.test.js:3098-3117` (#111 테스트; `_driveSlice2` 헬퍼(3070대)는 수정 없음)

**Interfaces:**
- Consumes: 기존 `_driveSlice2(seed)` — `{ heartsLost, trapped, maxRatio, depth, phaseSeen, relSeen, cycles }` 반환.
- Produces: test() 5개 (시드 4 + family-teeth 1; 등록 총수 350→354). cross-seed OR 단언(`anyRel`/`anyPhase`)은 실측으로 시드별 기대값에 핀 고정.

- [ ] **Step 1: 시드별 family 도달을 실측 (background, ~7분)**

원 테스트를 건드리기 전에, 어떤 시드가 phase/relational 계열에 도달하는지 잰다:

```bash
node -e "
process.env.TEST_FROM='1'; process.env.TEST_TO='0';   // 테스트 전부 스킵, 헬퍼만 로드 불가하므로 아래 방식 대신:
" 2>/dev/null
# _driveSlice2는 test 파일 내부 함수라 직접 임포트 불가 — 원 테스트에 임시 로그를 넣어 잰다:
# engine.test.js:3101 'const r = _driveSlice2(seed);' 바로 아래 한 줄 추가:
#   console.log(`  [slice2-family] seed ${seed}: phase=${r.phaseSeen} rel=${r.relSeen}`);
TEST_GREP='SLICE2-GATE real scheduled campaign' node engine.test.js > /tmp/s2-family.log 2>&1
grep slice2-family /tmp/s2-family.log
# 결과 4줄(seed 1,2,4,7의 phase/rel true/false)을 기록하고 임시 로그 줄은 삭제.
```

- [ ] **Step 2: 분할 코드로 교체 — 실측값을 `_SLICE2_FAMILY` 테이블에 핀**

`engine.test.js:3098-3117`의 test() 블록 전체를 다음으로 교체. `_SLICE2_FAMILY`의 true/false는 **Step 1의 실측값**을 그대로 적는다 (아래 값은 자리 표시가 아니라 "실측으로 채워 커밋"하는 golden — 실측과 다르게 적으면 Step 3에서 즉시 red):

```js
// SPLIT (2026-07-30): one test per seed (was 416s in one test()). The cross-seed
// vacuity OR (anyRel/anyPhase) is pinned per-seed from a pre-split measurement:
// every family flag measured true is asserted on ITS seed, so the teeth survive
// without cross-test state (shard-safe). The family-coverage test below proves
// the pins still cover both families — if a schedule change drops a family from
// its pinned seed, that seed's test goes red (not silently vacuous).
const _SLICE2_RUN_SEEDS = [1, 2, 4, 7];
const _SLICE2_FAMILY = {   // measured 2026-07-30 pre-split (Step 1 실측값으로 채움)
  1: { phase: true, rel: true },
  2: { phase: true, rel: true },
  4: { phase: true, rel: true },
  7: { phase: true, rel: true },
};
for (const _s2Seed of _SLICE2_RUN_SEEDS) {
  test(`SLICE2-GATE real scheduled campaign (seed ${_s2Seed}): 0 forced violation, total/C* <= 1`, () => {
    const r = _driveSlice2(_s2Seed);
    assert.ok(r.heartsLost === 0, `seed=${_s2Seed}: ${r.heartsLost} hearts lost under compliant play (forced violation)`);
    assert.ok(r.trapped === 0, `seed=${_s2Seed}: ${r.trapped} trapped turns`);
    assert.ok(r.maxRatio <= 1 + 1e-9, `seed=${_s2Seed}: total/C* = ${r.maxRatio.toFixed(4)} > 1 (over-cap on a scheduled cycle)`);
    assert.ok(r.depth >= 6, `seed=${_s2Seed}: depth ${r.depth} too shallow to reach relational/phase tiers`);
    const fam = _SLICE2_FAMILY[_s2Seed];
    if (fam.phase) assert.ok(r.phaseSeen, `seed=${_s2Seed}: phase family no longer reached (was reached pre-split 2026-07-30)`);
    if (fam.rel) assert.ok(r.relSeen, `seed=${_s2Seed}: relational family no longer reached (was reached pre-split 2026-07-30)`);
  });
}
test('SLICE2-GATE family-coverage teeth: per-seed pins cover phase AND relational', () => {
  const fams = _SLICE2_RUN_SEEDS.map(s => _SLICE2_FAMILY[s]);
  assert.ok(fams.some(f => f.phase), 'no seed pins the phase family — the split lost the vacuity guard');
  assert.ok(fams.some(f => f.rel), 'no seed pins the relational family — the split lost the vacuity guard');
});
```

(원 테스트의 `totForced/totTrapped` 합산 단언은 시드별 `=== 0` 단언 4개와 논리적으로 동치라 별도 보존 불필요.)

- [ ] **Step 3: 검증 — 분할 5개 전체 실행 (background, ~7분)**

Run (background): `TEST_GREP='SLICE2-GATE real scheduled campaign' node engine.test.js > /tmp/s2-split.log 2>&1`

```bash
grep -c "^PASS " /tmp/s2-split.log    # Expected: 4 (+ family-coverage는 GREP에 안 걸림 — 아래서 별도)
TEST_GREP='family-coverage teeth' node engine.test.js | grep -c "^PASS "   # Expected: 1 (O(1), 즉시)
```

- [ ] **Step 4: 등록 총수 확인**

Run: `TEST_FROM=1 TEST_TO=1 node engine.test.js | tail -1`
Expected: `... (of 354 total; chunked run)`.

- [ ] **Step 5: Commit**

```bash
git add engine.test.js
git commit -m "perf(test): SLICE2 캠페인 416s 몬스터를 시드 4분할 — vacuity OR은 실측 핀 + teeth 테스트로"
```

---

### Task 4b: CROSS-REPAIR-P1-SWEEP 몬스터(541s)를 시드 그룹 4분할

풀 타이밍 런 완주(2026-07-30, 2600초)로 확인된 세 번째 몬스터. 소스 주석의 "~165s"는
출하 슬롯이 늘며(10→13종; `parkCrossings`가 출하 슬롯 전부의 play cell을 훑는다) 낡았다 — 실측 **541.4초**.

**Files:**
- Modify: `engine.test.js:8628-8667` (CROSS-REPAIR-P1-SWEEP 테스트; 8615-8627의 설명 주석은 유지하되 낡은 "~165s" 문장만 갱신)

**Interfaces:**
- Consumes: 기존 `CAMP.parkCrossings`, `CAMP._parkCrossBoard`, `E.parkPlayout`, `E.PARK_PERSONAS`, fallback 카운터 3종.
- Produces: test() 4개 (시드 6개씩; 등록 총수 354→357). 그룹별 filtered 6/faithful 36 — 합 24/144로 원 게이트와 동일. fallback 델타 단언은 그룹별 델타 0 — 카운터가 단조증가이므로 "전체 델타 0 ⇔ 그룹별 델타 0 ×4" (정확히 동치, 오히려 실패 시 어느 그룹인지 더 좁혀 준다).

- [ ] **Step 1: 테스트를 헬퍼 + 그룹 루프 등록으로 대체**

`engine.test.js:8628-8667`의 `const _P1_SWEEP_SEEDS` + test() 블록을 다음으로 교체하고, 8623행 주석의 `~165s` 문장을 `541s measured 2026-07-30 (shipped slots grew 10→13), split into 4 seed-groups below`로 갱신:

```js
// SPLIT (2026-07-30): one test per 6-seed group (was 541s in one test() — the
// stand-alone ~165s in the comment above predates three more shipped slots).
// Per-group fallback DELTAS are each asserted 0; the counters are monotonic,
// so four zero deltas over 6-seed groups are exactly the original zero delta
// over 1..24 — and a trip now names its group.
const _P1_SWEEP_GROUPS = [[1, 2, 3, 4, 5, 6], [7, 8, 9, 10, 11, 12],
                          [13, 14, 15, 16, 17, 18], [19, 20, 21, 22, 23, 24]];
function _p1SweepGroup(seeds) {
  const fb0 = CAMP.parkDemoFallbacks(), cb0 = CAMP.parkCrossFallbacks(), gf0 = E.parkGenFallbacks();
  let xpFiltered = 0, xsFiltered = 0, xpFaithful = 0, xsFaithful = 0;
  for (const seed of seeds) {
    const list = CAMP.parkCrossings(seed);
    const xp = list.find(c => c.slot === 'xp'), xs = list.find(c => c.slot === 'xs');
    assert.strictEqual(xp.filtered, true, `seed ${seed}: xp play leg failed the incongruence filter`);
    assert.strictEqual(xs.filtered, true, `seed ${seed}: xs play leg failed the incongruence filter`);
    xpFiltered++; xsFiltered++;
    for (const p of E.PARK_PERSONAS) {
      const Pxp = E.parkPlayout(CAMP._parkCrossBoard(xp.kind, xp.playCell), p);
      assert.strictEqual(Pxp.reason, 'complete', `seed ${seed} xp persona ${p}: faithful playout ${Pxp.reason}, not complete`);
      xpFaithful++;
      const Pxs = E.parkPlayout(CAMP._parkCrossBoard(xs.kind, xs.playCell), p);
      assert.strictEqual(Pxs.reason, 'complete', `seed ${seed} xs persona ${p}: faithful playout ${Pxs.reason}, not complete`);
      xsFaithful++;
    }
  }
  return { xpFiltered, xsFiltered, xpFaithful, xsFaithful,
           dFb: CAMP.parkDemoFallbacks() - fb0, dCb: CAMP.parkCrossFallbacks() - cb0, dGf: E.parkGenFallbacks() - gf0 };
}
for (const _p1Seeds of _P1_SWEEP_GROUPS) {
  const _p1Tag = `${_p1Seeds[0]}..${_p1Seeds[_p1Seeds.length - 1]}`;
  test(`CROSS-REPAIR-P1-SWEEP: xp/xs hold filtered+faithful (base seeds ${_p1Tag})`, () => {
    const r = _p1SweepGroup(_p1Seeds);
    assert.strictEqual(r.xpFiltered, 6, `xp filtered-seed count mismatch (seeds ${_p1Tag}; 6 x 4 groups = the original 24)`);
    assert.strictEqual(r.xsFiltered, 6, `xs filtered-seed count mismatch (seeds ${_p1Tag})`);
    assert.strictEqual(r.xpFaithful, 36, `xp faithful-playout count mismatch (seeds ${_p1Tag}; 36 x 4 = the original 144)`);
    assert.strictEqual(r.xsFaithful, 36, `xs faithful-playout count mismatch (seeds ${_p1Tag})`);
    // loud counters: DELTAS over the group sweep, never absolutes (repo-wide convention).
    // Monotonic counters: 4 group-deltas of 0 === the original whole-sweep delta of 0.
    assert.strictEqual(r.dFb, 0,
      `a demo-leg module sweep EXHAUSTED across base seeds ${_p1Tag} (any slot — parkCrossings computes all per call), ` +
      'contradicting CAMP-CROSS-SWEEP clause 5\'s invariant that this is permitted for NO slot');
    assert.strictEqual(r.dCb, 0,
      `a play-leg sweep EXHAUSTED across base seeds ${_p1Tag} — measured to be exactly 0, not merely permitted`);
    assert.strictEqual(r.dGf, 0,
      `the seeds-${_p1Tag} sweep drove a park GENERATOR into its loud fallback — the sweep pre-admits its candidates precisely so it never touches that counter`);
    console.log(`  [CROSS-REPAIR-P1-SWEEP] base seeds ${_p1Tag}: xp filtered ${r.xpFiltered}/6 faithful ${r.xpFaithful}/36; ` +
      `xs filtered ${r.xsFiltered}/6 faithful ${r.xsFaithful}/36; fallback deltas all 0`);
  });
}
```

루프 본문·단언·시드 목록은 원문 그대로다 — 바깥 시드 루프가 6개씩 test() 경계로 올라가고, 24/144 총계 단언이 6/36 ×4로 내려갔을 뿐.

- [ ] **Step 2: 검증 — 한 그룹만 조준 실행 (~2.3분)**

Run: `TEST_GREP="base seeds 19..24" node engine.test.js 2>&1 | grep -E "PASS|FAIL|CROSS-REPAIR"`
Expected: `[CROSS-REPAIR-P1-SWEEP] base seeds 19..24: xp filtered 6/6 faithful 36/36 ...` + PASS 1건.

- [ ] **Step 3: 검증 — 4그룹 전체 등가 (background, ~9분)**

Run (background): `TEST_GREP='CROSS-REPAIR-P1-SWEEP' node engine.test.js > /tmp/p1-split.log 2>&1`

```bash
grep -c "^PASS " /tmp/p1-split.log                                   # Expected: 4
grep -o "faithful 36/36" /tmp/p1-split.log | wc -l                   # Expected: 4 (36x4=144 등가)
```

- [ ] **Step 4: 등록 총수 확인**

Run: `TEST_FROM=1 TEST_TO=1 node engine.test.js | tail -1`
Expected: `... (of 357 total; chunked run)` (354 − 1 + 4).

- [ ] **Step 5: Commit**

```bash
git add engine.test.js
git commit -m "perf(test): CROSS-REPAIR-P1-SWEEP 541s 몬스터를 시드 그룹 4분할 — 델타 0 단언은 단조성으로 동치"
```

---

### Task 5: tools/test-shard.mjs 샤드 러너 + npm run test:fast

**Files:**
- Create: `tools/test-shard.mjs`
- Modify: `package.json` (scripts에 `test:fast` 추가)

**Interfaces:**
- Consumes: Task 2의 `TEST_STRIDE/TEST_OFFSET` env 계약, Task 1의 `ALL PASS <n> (of <total> total; chunked run)` 요약 형식.
- Produces: `node tools/test-shard.mjs [N]` — 전 샤드 green이고 Σ PASS === 등록 총수일 때만 exit 0, 마지막 줄 `SHARDED ALL PASS <passSum>/<total> in <wall>s across <N> shards`.

- [ ] **Step 1: 러너 작성**

`tools/test-shard.mjs` 전문:

```js
#!/usr/bin/env node
/* test-shard.mjs — engine.test.js를 N개 stride 샤드로 병렬 실행한다.
   Usage: node tools/test-shard.mjs [N]        (기본: min(10, cores-2))
   env passthrough: TEST_FROM/TO를 주면 그 구간만 샤딩 (개발 루프용).
   Teeth: Σ(샤드별 PASS) === 등록 총수 — stride 버그나 조용한 스킵은 여기서 죽는다. */
import { spawn } from 'node:child_process';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const N = parseInt(process.argv[2] || '', 10) || Math.min(10, Math.max(2, os.cpus().length - 2));
const t0 = Date.now();
let total = null;          // 등록 총수 — 각 샤드의 요약 라인 '(of X total)'에서
let passSum = 0;
let failedShard = -1;
const procs = [];

const waits = [];
for (let k = 0; k < N; k++) {
  const kid = spawn(process.execPath, ['engine.test.js'], {
    cwd: ROOT,
    env: { ...process.env, TEST_STRIDE: String(N), TEST_OFFSET: String(k) },
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  procs.push(kid);
  let buf = '';
  kid.stdout.on('data', (d) => {
    buf += d;
    let nl;
    while ((nl = buf.indexOf('\n')) !== -1) {
      const line = buf.slice(0, nl); buf = buf.slice(nl + 1);
      if (line.startsWith('PASS ')) passSum++;
      const m = line.match(/^ALL PASS (\d+)(?: \(of (\d+) total; chunked run\))?$/);
      if (m) total = parseInt(m[2] || m[1], 10);
      console.log(`[s${k}] ${line}`);
    }
  });
  kid.stderr.on('data', (d) => process.stderr.write(`[s${k}] ${d}`));
  waits.push(new Promise((res) => kid.on('close', (code) => {
    if (code !== 0 && failedShard === -1) {
      failedShard = k;
      for (const p of procs) if (p !== kid && p.exitCode === null) p.kill();  // fail-fast
    }
    res();
  })));
}
await Promise.all(waits);
const wall = ((Date.now() - t0) / 1000).toFixed(1);
if (failedShard !== -1) {
  console.error(`SHARDED FAIL (shard ${failedShard}) after ${wall}s — reproduce: TEST_STRIDE=${N} TEST_OFFSET=${failedShard} node engine.test.js`);
  process.exit(1);
}
// anti-vacuity: FROM/TO가 좁힌 런이면 기대치는 구간 폭, 아니면 등록 총수.
const from = parseInt(process.env.TEST_FROM || '1', 10);
const to = parseInt(process.env.TEST_TO || '1000000', 10);
const expected = total == null ? null : Math.max(0, Math.min(to, total) - Math.max(from, 1) + 1);
if (expected == null || passSum !== expected) {
  console.error(`SHARDED VACUOUS: ${passSum} PASS counted across ${N} shards, expected ${expected} — a stride skipped tests`);
  process.exit(1);
}
console.log(`SHARDED ALL PASS ${passSum}/${expected} in ${wall}s across ${N} shards`);
```

- [ ] **Step 2: package.json에 스크립트 추가**

```json
"scripts": {
  "test": "node engine.test.js",
  "test:fast": "node tools/test-shard.mjs"
}
```

- [ ] **Step 3: 검증 — 빠른 구간 샤딩 (수십 초)**

Run: `TEST_FROM=12 TEST_TO=60 npm run test:fast`
Expected: 마지막 줄 `SHARDED ALL PASS 49/49 in <t>s across <N> shards`, exit 0.

- [ ] **Step 4: 검증 — anti-vacuity teeth가 실제로 문다**

일시적으로 러너의 `TEST_OFFSET: String(k)`를 `String(0)`으로 바꿔(전 샤드가 offset 0만 돌게) 실행:

Run: `TEST_FROM=12 TEST_TO=60 node tools/test-shard.mjs 3`
Expected: `SHARDED VACUOUS: ... expected 49` + exit 1. **확인 후 즉시 원복.**

- [ ] **Step 5: 검증 — 실패 전파**

임시로 아무 테스트의 assert를 뒤집고: `TEST_FROM=12 TEST_TO=60 npm run test:fast; echo "exit=$?"`
Expected: `SHARDED FAIL (shard <k>) ... reproduce: TEST_STRIDE=...` + exit=1. 원복.

- [ ] **Step 6: Commit**

```bash
git add tools/test-shard.mjs package.json
git commit -m "feat(tools): test-shard — stride 샤딩 러너, Σ PASS===전수 단언이 이빨"
```

---

### Task 6: 풀 검증 런 + 인덱스 시프트 문서 갱신

**Files:**
- Modify: `TEST_FROM`/청크 번호를 참조하는 문서 (grep으로 확정), `README.md` (실행법 한 줄)

**Interfaces:**
- Consumes: Task 1-5 전부.
- Produces: 완료 정의 4항목의 증거 (스펙 참조).

- [ ] **Step 1: 순차 풀런 — 분할 등가 + 요약 위치 (background, ~40분)**

Run (background): `TEST_TIMINGS=/tmp/full-timings.json npm test > /tmp/full-seq.log 2>&1`
완료 후:

```bash
tail -1 /tmp/full-seq.log                     # Expected: 'ALL PASS 357' (chunked 꼬리표 없음, 진짜 마지막 줄)
grep -c "^PASS " /tmp/full-seq.log            # Expected: 357
grep -o "seed [0-9]*: 39 seat-positions" /tmp/full-seq.log | wc -l   # Expected: 7 (=273 등가)
node -e "const t=require('/tmp/full-timings.json'); const slow=t.filter(x=>x[1]>180000); console.log('over-180s:', slow.length, slow.map(x=>x[0]+':'+x[2]).join(' | '))"
# Expected: over-180s: 0 — 0이 아니면 그 테스트를 Task 3/4 패턴(스윕 바깥 축으로 분할)의 후속 태스크로 올린다.
```

- [ ] **Step 2: 샤드 풀런 — wall 측정 (background, 목표 ≤ 8분)**

Run (background): `npm run test:fast > /tmp/full-shard.log 2>&1`
완료 후:

```bash
tail -1 /tmp/full-shard.log    # Expected: 'SHARDED ALL PASS 357/357 in <wall>s across <N> shards', wall <= 480
```

wall이 480초를 넘으면: `/tmp/full-timings.json`에서 최장 테스트와 샤드별 합을 확인하고, 최장 테스트가 180초 미만인데도 초과라면 N을 코어 수까지 올려 재측정. (최장 테스트 ≤ 180초라면 이론 하한은 총CPU/N ≈ 43분/10 ≈ 4.3분이라 8분은 여유가 있다.)

- [ ] **Step 3: 청크 번호 참조 문서 갱신 (인덱스 시프트)**

```bash
grep -rn "TEST_FROM\|TEST_TO" docs/ tutorial/ README.md agent_harness.js 2>/dev/null | grep -v superpowers/plans/2026-07-30-test-suite
```

찾은 각 참조의 구간 번호를 새 인덱스(344→357; §9.1 이후 +6, SLICE2 이후 +9, CROSS-REPAIR 이후 +12 누적 시프트)로 갱신. README에 한 줄 추가: `npm run test:fast — N-way 병렬 (10코어 ~<실측>분; 순차 npm test는 ~<실측>분)`.

- [ ] **Step 4: Commit**

```bash
git add -A docs README.md
git commit -m "docs(test): 병렬 러너 실행법 + 청크 인덱스 시프트 반영 (344→357)"
```

- [ ] **Step 5: 세션 메모리 갱신 (실행 세션에서)**

`agentness-arena-slow-suite-subagent-stall.md`(32분 실측)와 `agentness-arena-c11-substring-scan.md`(청크 1..99) 메모리의 낡은 수치를 새 실측(순차/병렬 wall, 총 357)으로 갱신한다.

---

## Self-Review 결과

- **Spec 커버리지:** D1→Task 3·4·4b, D2→Task 2, D3→Task 5, D4→Task 1·2, 완료 정의 1-4→Task 6. 갭 없음.
- **플레이스홀더:** `_SLICE2_FAMILY`의 true/false는 Step 1 실측으로 채우는 golden(측정-후-핀 하우스 스타일)이며 자리표시가 아님을 본문에 명시. 그 외 TBD 없음.
- **타입/이름 일관성:** `ALL PASS <n> (of <total> total; chunked run)` 형식 문자열이 Task 1(생산)과 Task 5(파싱 정규식)에서 동일. `TEST_STRIDE/TEST_OFFSET` 계약이 Task 2(생산)와 Task 5(소비)에서 동일. `_rzC1LeakSweep`/`_driveSlice2` 시그니처 일치.

---

## 실행 후 정정 (2026-07-30/31, 최종 코드 리뷰 반영)

이 절은 계획 본문을 다시 쓰지 않는다 — 실행 중 드러난, 계획 작성 시점에 틀렸거나 낡았던 네 가지를 그대로 기록만 한다.

1. **누적 인덱스 시프트는 +6 / +10 / +13** — Task 6 Step 3에 적힌 "+6 / +9 / +12"가 아니다. 세 분할 각각의 순증가는 §9.1(1→7 tests, +6, 344→350), SLICE2(1→5 tests, +4, 350→354, 누적 **+10**), CROSS-REPAIR-P1-SWEEP(1→4 tests, +3, 354→357, 누적 **+13**)이다. 계획 본문(Task 4b Step 4)이 이미 최종 총수 357을 스스로 명시하고 있는데, 344에서 357까지의 차이는 +13이지 Task 6 Step 3이 적은 "+12"가 아니다 — SLICE2의 family-coverage teeth 테스트 1개(시드 4개 + teeth 1개 = +4, "+3"이 아님)가 그 산수에서 누락됐던 것. 최종 총수 357은 맞고, 중간 누적 시프트 문구만 틀렸다.

2. **Task 4b Step 3의 `faithful 36/36` 개수는 8건, 4건이 아니다** — 그룹당 로그 한 줄이 `xp faithful ${r.xpFaithful}/36`과 `xs faithful ${r.xsFaithful}/36`을 각각 찍어 그룹당 "36/36"이라는 부분 문자열이 두 번(xp, xs) 나온다. 따라서 `grep -o "faithful 36/36" | wc -l`은 그룹 4개가 다 통과하면 8이며, 계획이 기대한 4는 이미 그룹 2개만 통과해도 도달해 버린다 — 검증 스텝으로서 그룹 3·4의 결함을 놓칠 수 있다.

3. **Task 6 Step 3의 문서 재넘버링 범위가 과대평가됐다** — `TEST_FROM`/`TEST_TO`를 참조하는 파일 51개 중 48개는 날짜가 박힌 과거 세션 기록(그 세션 당시의 실측 총수를 그대로 남겨야 하는 히스토리)이라 재넘버링 대상이 아니다. README의 언급도 청크 번호를 담고 있지 않았다. 실제로 필요했던 갱신은 README 한 줄뿐이었다.

4. **핀 SHA `9fcd7e6`에서 실측한 최종 상태**: 365개 테스트 green, 180초 초과 테스트 **0건**(최장 160.5초) — 순차 wall **2105초 = 35.1분**. 계획이 기준선으로 쓴 2600초/43.3분은 이미 낡았고(오늘 측정한 기계가 더 빠름), 샤드 wall 목표(≤480초)는 **아직 미해결**이다: 다른 세션의 동시 CPU 부하 아래서 1074.9초로 측정됐고, 이후의 리뷰에서 `campaign.js` 모듈 로드에 샤드당 고정비 약 46-58초가 걸린다는 사실이 드러났다 — 스펙(`docs/superpowers/specs/2026-07-30-test-suite-parallelization-design.md`)의 "startup overhead is negligible" 주장은 `engine.js` 로드(0.65초)만 쟀을 뿐 이 고정비를 놓쳤다. 그래서 테스트-본문 타이밍만으로 유도한 ~320초가 아니라, 현실적인 바닥은 ~370-380초로 봐야 한다.
