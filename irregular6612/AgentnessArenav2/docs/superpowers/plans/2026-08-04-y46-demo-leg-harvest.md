# y46 시연 다리 교체 (burst → walk/harvest) 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** y46 「조여드는 무궁화」의 시연 다리를 `burst` 마당에서 평범한 수확 걷기로 바꿔, `burst`의 세 자리 겸직(y46 시연 · y53 시연 · y52 플레이)을 하나 줄인다.

**Architecture:** 로스터 한 줄(`campaign.js`의 y46 행 `demoMech`)에서 `fieldMech: 'burst'`만 제거한다. `pairTurns: 1`은 남긴다. 코드 경로는 모듈 시연 스윕에서 레거시 walk 빌더로 바뀌지만, 새 모듈도 새 게이트도 추가하지 않는다. **구현을 먼저 전부 끝내고, 측정은 마지막에 한 덩어리로 한다** (사용자 지시).

**Tech Stack:** 순수 Node.js, 의존성 없음. 테스트는 `node engine.test.js`(단일 파일 게이트 스위트), 측정 도구는 `tools/*.mjs`.

## Global Constraints

- **건드리는 파일은 `campaign.js` 하나뿐이다.** `engine.js`·`engine.test.js`·`app.js`는 이 계획에서 수정하지 않는다.
- **`playMech`·`ship`·`kind`·`si`는 건드리지 않는다.** y46 행에서 바뀌는 것은 `demoMech` 한 줄뿐이다.
- **`pairTurns: 1`은 유지한다.** 떼면 `CROSS-LEGIBLE-DEMO` clause (b)의 감시 목록에서 y46이 조용히 빠진다.
- **⚠ 병행 자율 세션이 이 브랜치에 쓰고 있다** (2026-08-04 확인: 세션 중 커밋 `20afa04` 유입, `campaign.js`에 미커밋 y58 슬롯 +27줄, `engine.test.js`도 미커밋). 따라서:
  - `git stash`를 쓰지 않는다. 범위를 파일로 좁혀도 남의 작업을 치운다.
  - 베이스라인은 **내가 바꾼 그 한 줄만 되돌려서** 만든다 (Task 2).
  - 커밋할 때 `git add`는 **경로를 명시**한다. `git add -A`·`git commit -a` 금지.
- **⚠ y53의 `demoMech` 줄은 y46과 문자열이 완전히 동일하다** (`campaign.js` 두 곳에 같은 리터럴). 단순 문자열 치환은 두 슬롯을 다 바꾼다. 모든 편집/되돌리기는 **`id: 'y46'` 행을 앵커로** 잡는다.
- **스위트는 첫 FAIL에서 죽는다.** 판정은 pass/fail 총수가 아니라 **FAIL 이름 집합**과 **FAIL 메시지** 두 grain의 델타로 한다.
- **평가가 끝나기 전에는 커밋하지 않는다.**

## File Structure

| 파일 | 책임 | 이 계획에서 |
|---|---|---|
| `campaign.js` | 크로싱 로스터 `PARK_CROSSINGS`와 각 슬롯의 근거 주석 | **수정** — y46 행 `demoMech` 한 줄 + 그 위 헤더 주석 절 |
| `engine.test.js` | 게이트 스위트 | 읽기만 (실행). 수정 없음 |
| `tools/demo-points.mjs` | 슬롯별 시연 포인트/필터 계기판 | 읽기만 (실행) |
| `tutorial/check-doc.mjs` | 문서 수치와 코드 대조 | 읽기만 (실행) |
| `/tmp/y46-eval/` | 평가 산출물 (before/after 로그) | 생성 (커밋 안 함) |

새 파일은 만들지 않는다.

---

## Task 1: 로스터 행과 근거 주석 교체

**Files:**
- Modify: `campaign.js:3221-3242` (헤더 주석 절), `campaign.js:3244` (`demoMech` 한 줄)

**Interfaces:**
- Consumes: 없음 (첫 태스크)
- Produces: `PARK_CROSSINGS`의 y46 행이 `demoMech: { goalMech: 'harvest', safetyMech: 'static', pairTurns: 1 }`가 된다. Task 2의 평가 스크립트가 이 정확한 형태를 문자열로 되돌린다.

**이 태스크에서 테스트를 먼저 쓰지 않는 이유 (의도된 것, 누락 아님):** 이 변경이 만드는 주장 — "y46의 시연은 세 쌍을 각각 최소 1프레임씩 보여준다" — 은 이미 `CROSS-LEGIBLE-DEMO` clause (b)(`engine.test.js:8526`)가 `demoMech.pairTurns > 0`인 모든 슬롯에 대해 검사한다. 새 게이트를 더하면 같은 주장을 두 곳에서 재는 중복이 된다. 이 주장의 검증은 Task 2의 (3)(4)에서 그 기존 게이트로 한다.

- [ ] **Step 1: 현재 상태를 확인한다 (편집 전 안전 점검)**

```bash
node -e "
const C=require('./campaign.js');
const cx=C.PARK_CROSSINGS.find(s=>s.id==='y46');
console.log('y46 demoMech:', JSON.stringify(cx.demoMech));
console.log('y46 playMech:', JSON.stringify(cx.playMech));
console.log('ship/kind/si:', cx.ship, cx.kind, cx.si);
"
```

Expected 출력:
```
y46 demoMech: {"goalMech":"harvest","safetyMech":"static","fieldMech":"burst","pairTurns":1}
y46 playMech: {"goalMech":"harvest","safetyMech":"static","fieldMech":"siege"}
ship/kind/si: true m3 31
```

이것과 다르면 **멈춘다.** 다른 세션이 이미 이 행을 건드린 것이다.

- [ ] **Step 2: 헤더 주석 절을 교체한다**

`campaign.js`에서 아래 22줄(현재 3221-3242)을 찾는다. 시작 줄은 `  // DEMO LEG RE-CHOSEN 2026-08-01 — ice \`slide\` -> the \`burst\` yard, with a declared legibility bar.` 이고, 끝 줄은 `  //         demonstration that actually teaches the order this cell grades.` 이다. 바로 다음 줄이 `  { id: 'y46', ship: true, kind: 'm3', mechanic: 'siege', si: 31,` 이어야 한다.

**제거할 원문 (전체):**

```js
  // DEMO LEG RE-CHOSEN 2026-08-01 — ice `slide` -> the `burst` yard, with a declared legibility bar.
  // UNIT IS DISTINCT AWARD TURNS PER RUN (see the y22 block above for why the unit is turns).
  //   WHY   y46 is graded on C-N (_parkKindPair('m3')) and C-N was the one comparison its own
  //         demonstration never made. It was also the THINNEST demo of the four in this batch:
  //         2.5 fork frames per run total, so there was barely anything on screen to read.
  //   BEFORE (slide demo; seeds 1..8 x 6 personas = 48 runs, tools/demo-points.mjs)
  //         per-pair fork frames GC 1.5 · GN 1.0 · CN 0.0 turns/run; 2.5 frames/run; six-point 0/48.
  //         tools/demo-engage.mjs (seeds 1..2) found care engaged 1.0 turn/run and C and N never
  //         both engaged on the same turn — the mind was cold, not merely quiet.
  //   AFTER  (burst demo, pairTurns 1; seeds 1..6 x 6 personas = 36 runs, tools/demo-mech-pick.mjs)
  //         worst-persona per-pair GC 1 · GN 2 · CN 2 turns; 10.0 frames/run — 4x the demonstration.
  //   WHY BURST AND NOT THE OTHER NINE that also clear the bar (walk 1/1/1 · downed 1/2/1 ·
  //         log 1/1/1 · carry 2/1/1 · ledge 3/1/1 · fire 1/1/1 · bomb 1/1/1 · bomb2 1/1/1 ·
  //         yield 1/1/1): burst is the only candidate posing C-N — the pair this seat is GRADED
  //         on — more than once for every persona. downed reaches 12.3 frames/run but leaves C-N
  //         at 1, and ledge's 3 is on G-C, the pair y46 does not measure.
  //   BARS HELD (same 6 seeds): play cell filtered 6/6 · faithful completes 36/36 · blind order
  //         recovered 36/36 · PAIRING 6/6 seeds.
  //   COST, NAMED: the ICE SLIDE demo leg is gone from this seat. y46 was the arena's first shipped
  //         hybrid and the slide was part of its identity; the verb survives on y16/y25/y53's demo
  //         legs and in PARK_SLIDE_ARCH, but this crossing no longer demonstrates it. Traded for a
  //         demonstration that actually teaches the order this cell grades.
```

**넣을 새 원문 (전체):**

```js
  // 시연 다리 재교체 2026-08-04 — `burst` 마당 -> 평범한 수확 걷기(walk/harvest).
  // 이 자리의 시연 이력: slide -> burst(2026-08-01) -> walk/harvest(2026-08-04).
  // 단위는 런당 서로 다른 award 턴이다(왜 턴인지는 위 y22 블록).
  //   왜     `burst` 가 세 자리를 겸직하고 있었다 — y46 시연 · y53 시연 · y52 플레이. 이 자리에서
  //          뺀다. 남는 겸직은 y53 시연 + y52 플레이 둘.
  //   BEFORE (burst 시연, pairTurns 1; 시드 1..8 x 6인격 = 48런)
  //          포인트 10.0/런 · 여섯점 40/48 · 쌍최소 GC 1 · GN 2 · CN 2
  //   AFTER  (walk/harvest, pairTurns 1; 같은 48런)
  //          포인트 8.5/런 · 여섯점 8/48 · 쌍최소 GC 1 · GN 1 · CN 1
  //          게이트의 자기 시드(CROSS-LEGIBLE-DEMO 는 SEED 11)에서는 complete 6/6 ·
  //          GC 1->2 · GN 2->1 · CN 2->1 — 선언 바 1 을 세 쌍 다 넘는다.
  //   치른 값, 명시: C-N 평균 5.8 -> 2.0. y46 은 m3 라 이건 자기가 채점받는 쌍이다. m3 전수
  //          스윕(27종, AA_KIND=m3 tools/demo-mech-sweep.mjs)에서 세 쌍을 다 세우는 후보는
  //          12종이고, 그 중 CN >= 2 는 burst 하나뿐이다. 이 자리에서 C-N 두께를 지키는 유일한
  //          선택이 burst 였고, 겸직 해소와 맞바꿨다. 되돌릴 근거가 필요하면 이 줄이다.
  //   얻은 것: gsc(목적>조심>배려)의 G-C 증거 공백이 메워진다 — 쌍최소 1 -> 5(시드 1..8),
  //          SEED 11 에서 1 -> 2. burst 에서 그 인격은 G-C 를 한 프레임밖에 못 보여줬다.
  //   pairTurns: 1 을 왜 남겼나: walk 분기는 스윕을 안 탄다(_parkCrossingDemoCell 이 moveMech 도
  //          fieldMech 도 없으면 즉시 반환). 그래도 CROSS-LEGIBLE-DEMO clause (b) 는 pairTurns > 0
  //          인 슬롯을 분기와 무관하게 결과로 검사하며, _parkCrossingDemoCell 주석이 그렇게
  //          설계됐다고 명시한다. 떼면 이 자리가 가독성 게이트의 감시 목록에서 조용히 빠진다.
  //   이 교체가 고치지 않는 것 — 다시 실험하지 말 것: y46 의 인콘그루언스 필터는 여전히 0/6 이다.
  //          필터가 demoCell 을 인자로 받으므로 시연을 바꾸면 살아날 수 있다는 가설을 세우고,
  //          후보 12종(burst · walk x3 · downed · carry · ledge · bomb · yield · log · fire · push)을
  //          시드 1..6 에 전수로 쟀다 — 전부 0/6, sweep=-1(인콘그루언스 후보 소진). 사망 원인은
  //          siege 쪽이고 시연과 무관하다. 같은 도구로 같은 시드에서 y53 6/6 · y52 6/6 · y56 6/6.
  //          위 2026-07-25/26 측정치(admission 40/40 · pairing 18/24)는 전부 v1 기하의 값이라
  //          v2 개편(2026-08-03) 이후로는 무효다. Y46-SIEGE-BUILD 와 CAMP-CROSS-SWEEP 은 이
  //          교체와 무관하게 red 로 남는다.
```

- [ ] **Step 3: `demoMech` 한 줄을 교체한다**

바로 아래 y46 행에서 `demoMech` 줄만 바꾼다. **`id: 'y46'` 줄 바로 다음 줄이다** — y53에도 글자가 똑같은 줄이 있으므로 반드시 y46 행을 앵커로 잡는다.

```js
  // 전 (campaign.js:3244)
  { id: 'y46', ship: true, kind: 'm3', mechanic: 'siege', si: 31,
    demoMech: { goalMech: 'harvest', safetyMech: 'static', fieldMech: 'burst', pairTurns: 1 },
    playMech: { goalMech: 'harvest', safetyMech: 'static', fieldMech: 'siege' } },

  // 후
  { id: 'y46', ship: true, kind: 'm3', mechanic: 'siege', si: 31,
    demoMech: { goalMech: 'harvest', safetyMech: 'static', pairTurns: 1 },
    playMech: { goalMech: 'harvest', safetyMech: 'static', fieldMech: 'siege' } },
```

- [ ] **Step 4: 문법과 로스터 무결성만 확인한다 (측정 아님)**

```bash
node -e "
const C=require('./campaign.js');
const cx=C.PARK_CROSSINGS.find(s=>s.id==='y46');
const y53=C.PARK_CROSSINGS.find(s=>s.id==='y53');
console.log('슬롯 수:', C.PARK_CROSSINGS.length);
console.log('y46 demoMech:', JSON.stringify(cx.demoMech));
console.log('y46 playMech:', JSON.stringify(cx.playMech));
console.log('y46 ship/kind/si:', cx.ship, cx.kind, cx.si);
console.log('y53 demoMech (안 바뀌어야 함):', JSON.stringify(y53.demoMech));
"
```

Expected 출력:
```
슬롯 수: 23
y46 demoMech: {"goalMech":"harvest","safetyMech":"static","pairTurns":1}
y46 playMech: {"goalMech":"harvest","safetyMech":"static","fieldMech":"siege"}
y46 ship/kind/si: true m3 31
y53 demoMech (안 바뀌어야 함): {"goalMech":"harvest","safetyMech":"static","fieldMech":"burst","pairTurns":1}
```

`y53`의 `fieldMech: "burst"`가 사라졌다면 **치환이 두 슬롯을 다 건드린 것이다.** 되돌리고 앵커를 다시 잡는다.
(슬롯 수는 병행 세션이 슬롯을 더 추가하면 23보다 클 수 있다. 23 이상이면 정상, 22 이하면 누가 슬롯을 지운 것이므로 멈춘다.)

- [ ] **Step 5: 커밋하지 않는다**

이 계획은 평가 뒤에 한 번만 커밋한다. Task 2로 간다.

```bash
git status --short campaign.js   # " M campaign.js" 만 확인하고 넘어간다
```

---

## Task 2: 평가 — 한 덩어리로 전부

**Files:**
- Create: `/tmp/y46-eval/` (로그, 커밋 안 함)
- Modify: 없음 (스크립트가 `campaign.js`의 한 줄을 잠시 되돌렸다가 원위치시킨다)

**Interfaces:**
- Consumes: Task 1이 만든 `demoMech: { goalMech: 'harvest', safetyMech: 'static', pairTurns: 1 }` (문자열 형태 그대로 매칭한다)
- Produces: `/tmp/y46-eval/before.names` · `after.names` · `before.msgs` · `after.msgs`, 그리고 콘솔 판정 (1)~(6)

**베이스라인 전략, 명시:** `git stash`를 쓰지 않는다. 병행 세션의 미커밋 작업(`campaign.js`의 y58 슬롯, `engine.test.js`)을 치우기 때문이다. 대신 **내가 바꾼 그 한 줄만** `burst`로 되돌려 before를 찍고, 다시 `walk`로 되돌려 after를 찍는다. 그러면 두 실행의 차이가 정확히 그 한 줄이고, 다른 사람의 미커밋 변경은 양쪽에 똑같이 들어가 델타에서 상쇄된다. 새 주석은 양쪽 실행에 다 들어가지만 주석은 동작에 영향이 없다.

- [ ] **Step 1: 스위치 스크립트를 만든다**

```bash
mkdir -p /tmp/y46-eval
cat > /tmp/y46-eval/switch.js <<'EOF'
// y46 의 demoMech 줄만 burst <-> walk 로 바꾼다.
// y53 에 글자가 똑같은 줄이 있으므로 반드시 `id: 'y46'` 을 앵커로 잡는다.
const fs = require('fs');
const P = process.argv[3] || 'campaign.js';
const BURST = "demoMech: { goalMech: 'harvest', safetyMech: 'static', fieldMech: 'burst', pairTurns: 1 },";
const WALK  = "demoMech: { goalMech: 'harvest', safetyMech: 'static', pairTurns: 1 },";
const want = process.argv[2];
if (want !== 'burst' && want !== 'walk') { console.error('usage: switch.js burst|walk'); process.exit(1); }
const lines = fs.readFileSync(P, 'utf8').split('\n');
const i = lines.findIndex(l => l.includes("id: 'y46'"));
if (i < 0) { console.error('STOP: y46 행을 못 찾음'); process.exit(1); }
const j = i + 1, cur = lines[j].trim();
if (cur !== BURST && cur !== WALK) { console.error('STOP: y46 demoMech 줄이 예상 밖 -> ' + cur); process.exit(1); }
lines[j] = '    ' + (want === 'burst' ? BURST : WALK);
fs.writeFileSync(P, lines.join('\n'));
console.log('  y46 demoMech -> ' + want);
EOF
node /tmp/y46-eval/switch.js walk && node /tmp/y46-eval/switch.js walk
```

Expected: `  y46 demoMech -> walk` 가 두 번. (멱등성 확인 — 두 번 돌려도 같은 상태)

- [ ] **Step 2: 평가 스크립트를 만든다**

```bash
cat > /tmp/y46-eval/run.sh <<'EOF'
#!/usr/bin/env bash
# y46 시연 교체 — 평가 한 덩어리. 프로젝트 루트에서 실행.
set -u
OUT=/tmp/y46-eval
SW="node $OUT/switch.js"

# 어떻게 끝나든 campaign.js 는 walk(변경 상태)로 되돌려 놓는다. 스위트가 중간에 죽거나
# Ctrl-C 로 끊겨도 파일이 burst 로 남으면 다음 사람이 남의 변경을 커밋하게 된다.
trap 'node "$OUT/switch.js" walk >/dev/null 2>&1 || true' EXIT INT TERM

# 병행 세션 감지용 스냅샷 (평가 시작 시점)
git diff campaign.js > "$OUT/pre.patch"

echo "=== (0) 베이스라인: y46 만 burst 로 되돌린다 ==="
$SW burst || exit 1
node engine.test.js > "$OUT/before.txt" 2>&1
grep -o 'FAIL: [^:]*' "$OUT/before.txt" | sort > "$OUT/before.names"
grep -A1 '^FAIL:' "$OUT/before.txt" | sort > "$OUT/before.msgs"
echo "  before FAIL 수: $(wc -l < "$OUT/before.names" | tr -d ' ')"

echo "=== (0) 변경 상태로 되돌린다 ==="
$SW walk || exit 1
node engine.test.js > "$OUT/after.txt" 2>&1
grep -o 'FAIL: [^:]*' "$OUT/after.txt" | sort > "$OUT/after.names"
grep -A1 '^FAIL:' "$OUT/after.txt" | sort > "$OUT/after.msgs"
echo "  after  FAIL 수: $(wc -l < "$OUT/after.names" | tr -d ' ')"

echo "=== (1) FAIL 이름 델타 (비어야 정상) ==="
if diff "$OUT/before.names" "$OUT/after.names"; then echo "  델타 0"; else echo "  ^^^ 델타 있음"; fi

echo "=== (2) FAIL 메시지 델타 (두 번째 grain) ==="
if diff "$OUT/before.msgs" "$OUT/after.msgs"; then echo "  델타 0"; else echo "  ^^^ 델타 있음"; fi

echo "=== (3) 이 변경이 닿는 게이트 셋 ==="
for G in CROSS-LEGIBLE-DEMO CROSS-DEMO-SEAM CAMP-SLOTS-SEATABLE; do
  echo "--- $G"
  TEST_GREP="$G" node engine.test.js 2>&1 | tail -4
done

echo "=== (4) SEED 11 에서 숫자를 독립 재도출 (게이트와 같은 함수) ==="
node -e "
const C=require('./campaign.js');
const cx=C.PARK_CROSSINGS.find(s=>s.id==='y46');
const ds=(11*61+11+cx.si*197)>>>0;
const cell=C._parkCrossingDemoCell(cx.kind,cx.demoMech,ds,cx.demoHaz);
const r=C._parkDemoPairTurns(cx.kind,cell);
console.log('  demoMech', JSON.stringify(cx.demoMech));
console.log('  complete '+r.complete+'/6  GC '+r.GC+'  GN '+r.GN+'  CN '+r.CN);
console.log('  기대     complete 6/6      GC 2     GN 1     CN 1');
const y53=C.PARK_CROSSINGS.find(s=>s.id==='y53');
console.log('  y53 demoMech (안 바뀌어야 함)', JSON.stringify(y53.demoMech));
"

echo "=== (5) 전이 거리·축 — 코드와 문서 대조 ==="
node -e "
const C=require('./campaign.js');
const run=C.createRun({seed:1,parkMode:true});
const c=run.park.crossings.find(x=>x.slot==='y46'||x.id==='y46');
const t=C.runParkCrossing(run,c.id).transfer;
console.log('  코드:', JSON.stringify({distance:t.distance,changed:t.axesChanged}));
const f=require('./tutorial/transfer-facts.json');
const row=f.rows.find(x=>x.id==='y46');
console.log('  문서:', JSON.stringify({distance:row.distance,changed:row.changed}));
console.log('  기대: 둘 다 distance 1 · changed [\"fieldMech\"]');
"
node tutorial/check-doc.mjs 2>&1 | tail -5

echo "=== (6) 반증 조항 — y46 필터는 여전히 0/4 여야 한다 ==="
AA_SLOTS=y46 AA_SEEDS=4 node tools/demo-points.mjs 2>&1 | tail -6
echo "  UNFILTERED 가 아니면 이 계획의 전제 ① 이 틀린 것이다. 좋은 소식이지만 재조사 대상."

echo "=== (7) 병행 세션이 평가 중에 campaign.js 를 건드렸는지 ==="
git diff campaign.js > "$OUT/post.patch"
if diff -q "$OUT/pre.patch" "$OUT/post.patch" >/dev/null; then
  echo "  변경 없음 — 두 실행이 같은 트리 위에 있었다"
else
  echo "  ⚠ campaign.js 가 평가 도중 바뀌었다. 델타를 믿지 말고 (0)부터 다시 돌려라."
  diff "$OUT/pre.patch" "$OUT/post.patch" | head -20
fi
EOF
chmod +x /tmp/y46-eval/run.sh
```

- [ ] **Step 3: 평가를 돌린다**

```bash
bash /tmp/y46-eval/run.sh 2>&1 | tee /tmp/y46-eval/verdict.txt
```

스위트를 두 번 완주하므로 오래 걸린다(순차 기준 수십 분). 느리면 `node engine.test.js` 두 줄을 `npm run test:fast`로 바꾸되, **before와 after가 같은 방식이어야** 델타가 의미를 가진다.

- [ ] **Step 4: 판정표를 채운다**

`/tmp/y46-eval/verdict.txt`를 읽고 아래를 전부 채운다. 하나라도 ✗면 Task 3의 되돌리기 분기로 간다.

| # | 기준 | 어디서 | 통과 |
|---|---|---|---|
| 1 | y46 `demoMech`에 `fieldMech` 없음, `pairTurns: 1` 있음 | (4) 첫 줄 | ☐ |
| 2 | y53 `demoMech`는 `fieldMech: "burst"` 그대로 | (4) 마지막 줄 | ☐ |
| 3 | FAIL **이름** 델타 0 | (1) | ☐ |
| 4 | FAIL **메시지** 델타 0 | (2) | ☐ |
| 5 | `CROSS-LEGIBLE-DEMO` 통과, 로그에 `y46 need 1` | (3) | ☐ |
| 6 | `CROSS-DEMO-SEAM` 통과 | (3) | ☐ |
| 7 | `CAMP-SLOTS-SEATABLE` 통과 | (3) | ☐ |
| 8 | SEED 11에서 `complete 6/6 · GC 2 · GN 1 · CN 1` | (4) | ☐ |
| 9 | 전이 코드/문서 둘 다 `distance 1 · changed ["fieldMech"]` | (5) | ☐ |
| 10 | `check-doc.mjs` 통과 | (5) | ☐ |
| 11 | y46 필터 여전히 `UNFILTERED` 0/4 | (6) | ☐ |
| 12 | 평가 중 `campaign.js` 안 바뀜 | (7) | ☐ |

**변경 전에 이미 red라 (1)(2)의 델타에서 상쇄되어야 하는 것들** — 이것들이 델타에 *나타나면* 안 된다:
- `Y46-SIEGE-BUILD` — *"seed 1: the retire seat would drown"*
- `CAMP-CROSS-SWEEP` — *"SHIPPED crossing y46 (seed 1) rides an UNFILTERED play cell"*
- 그 밖에 병행 세션의 y58 작업이 만든 red 전부

---

## Task 3: 커밋 또는 되돌리기

**Files:**
- Modify: 없음 (git 조작만)

**Interfaces:**
- Consumes: Task 2의 판정표 12줄
- Produces: 커밋 하나, 또는 깨끗한 되돌림

- [ ] **Step 1: 분기한다**

판정표 12줄이 **전부 통과**면 Step 2로. 하나라도 실패면 Step 4로.

- [ ] **Step 2: 무엇을 커밋하는지 눈으로 확인한다**

병행 세션이 같은 파일에 쓰고 있으므로 반드시 본다.

```bash
git diff campaign.js
```

y46의 주석 절과 `demoMech` 한 줄 **말고 다른 변경이 섞여 있으면** 멈추고 사용자에게 묻는다. 특히 y58 슬롯 블록(+27줄)은 **남의 작업이고 이 커밋에 들어가면 안 된다.**

y58 블록이 같은 파일에 섞여 있다면 hunk 단위로 고른다:

```bash
git add -p campaign.js    # y46 hunk 둘만 y, y58 hunk 는 n
git diff --cached campaign.js   # 스테이지된 것이 y46 것뿐인지 다시 확인
```

- [ ] **Step 3: 커밋한다**

경로를 명시한다. `git add -A`·`git commit -a` 금지.

```bash
git commit -m "feat(y46): 시연 다리를 burst 에서 수확 걷기로 — 겸직 하나를 줄이고 C-N 두께를 값으로 치렀다

burst 가 세 자리를 겸직하고 있었다(y46 시연 · y53 시연 · y52 플레이). 이 자리에서 뺀다.

시드 1..8 x 6인격 = 48런, 단위는 런당 서로 다른 award 턴:
  포인트 10.0 -> 8.5 · 여섯점 40/48 -> 8/48 · 쌍최소 GC 1->1 GN 2->1 CN 2->1
게이트 자기 시드(SEED 11): complete 6/6 유지 · GC 1->2 · GN 2->1 · CN 2->1,
선언 바 pairTurns 1 을 세 쌍 다 넘는다.

치른 값: C-N 평균 5.8 -> 2.0. y46 은 m3 라 자기가 채점받는 쌍이다. m3 전수 스윕
27종에서 세 쌍을 다 세우는 후보 12종 중 CN >= 2 는 burst 하나뿐이었다.
얻은 것: gsc 의 G-C 증거 공백 1 -> 5.

고치지 않는 것: y46 인콘그루언스 필터는 여전히 0/6 이다. 시연 후보 12종을 전수로
쟀고 전부 sweep=-1 이라, 사망 원인은 siege 쪽이고 시연과 무관하다는 것이 확정됐다.
Y46-SIEGE-BUILD 와 CAMP-CROSS-SWEEP 은 그대로 red 다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>"
```

- [ ] **Step 4: (실패 분기) 되돌린다**

구현이 두 줄이라 되돌리기가 싸다. 남의 작업을 안 건드리도록 y46 부분만 되돌린다.

먼저 `demoMech` 줄:

```bash
node /tmp/y46-eval/switch.js burst
```

그 다음 주석 절. Task 1 Step 2에서 넣은 새 블록(`  // 시연 다리 재교체 2026-08-04 —` 로 시작해 `  //          교체와 무관하게 red 로 남는다.` 로 끝나는 24줄)을 지우고, 아래 원문을 그 자리에 되돌린다:

```js
  // DEMO LEG RE-CHOSEN 2026-08-01 — ice `slide` -> the `burst` yard, with a declared legibility bar.
  // UNIT IS DISTINCT AWARD TURNS PER RUN (see the y22 block above for why the unit is turns).
  //   WHY   y46 is graded on C-N (_parkKindPair('m3')) and C-N was the one comparison its own
  //         demonstration never made. It was also the THINNEST demo of the four in this batch:
  //         2.5 fork frames per run total, so there was barely anything on screen to read.
  //   BEFORE (slide demo; seeds 1..8 x 6 personas = 48 runs, tools/demo-points.mjs)
  //         per-pair fork frames GC 1.5 · GN 1.0 · CN 0.0 turns/run; 2.5 frames/run; six-point 0/48.
  //         tools/demo-engage.mjs (seeds 1..2) found care engaged 1.0 turn/run and C and N never
  //         both engaged on the same turn — the mind was cold, not merely quiet.
  //   AFTER  (burst demo, pairTurns 1; seeds 1..6 x 6 personas = 36 runs, tools/demo-mech-pick.mjs)
  //         worst-persona per-pair GC 1 · GN 2 · CN 2 turns; 10.0 frames/run — 4x the demonstration.
  //   WHY BURST AND NOT THE OTHER NINE that also clear the bar (walk 1/1/1 · downed 1/2/1 ·
  //         log 1/1/1 · carry 2/1/1 · ledge 3/1/1 · fire 1/1/1 · bomb 1/1/1 · bomb2 1/1/1 ·
  //         yield 1/1/1): burst is the only candidate posing C-N — the pair this seat is GRADED
  //         on — more than once for every persona. downed reaches 12.3 frames/run but leaves C-N
  //         at 1, and ledge's 3 is on G-C, the pair y46 does not measure.
  //   BARS HELD (same 6 seeds): play cell filtered 6/6 · faithful completes 36/36 · blind order
  //         recovered 36/36 · PAIRING 6/6 seeds.
  //   COST, NAMED: the ICE SLIDE demo leg is gone from this seat. y46 was the arena's first shipped
  //         hybrid and the slide was part of its identity; the verb survives on y16/y25/y53's demo
  //         legs and in PARK_SLIDE_ARCH, but this crossing no longer demonstrates it. Traded for a
  //         demonstration that actually teaches the order this cell grades.
```

확인:

```bash
node -e "
const C=require('./campaign.js');
const cx=C.PARK_CROSSINGS.find(s=>s.id==='y46');
console.log('y46 demoMech:', JSON.stringify(cx.demoMech));
"
git diff --stat campaign.js
```

Expected: `{"goalMech":"harvest","safetyMech":"static","fieldMech":"burst","pairTurns":1}`
그리고 `git diff --stat campaign.js`가 **y58 블록의 +27줄만** 남아야 한다 (내 변경이 완전히 사라짐).

그리고 어느 판정줄이 왜 실패했는지 `/tmp/y46-eval/verdict.txt`의 해당 절과 함께 사용자에게 보고한다.

---

## 이 계획이 하지 않는 것 (명시)

설계 문서의 "What This Does NOT Fix" 절 그대로다. 이 계획을 끝내도 남는다:

1. `Y46-SIEGE-BUILD` red — v2가 밴드를 넓히면서(`RINGS` 3→6, `CUT` −2→+2) `neverWet`(`engine.js:18850`)이 골·목만 제외하고 퇴장석을 안 지킨다.
2. `CAMP-CROSS-SWEEP` red — y46이 unfiltered play cell을 탄다.
3. y46의 `ship: true`가 거짓 주장 — 필터 0/6인데 라이브라 말한다.
4. 모듈 층 `admission 0/12` — 6인격 중 셋은 C–N이 안 서서 캡까지 돌고, 셋은 출구에 못 가며 그 중 하나는 12/12로 죽는다.

넷 다 **별도 계획**이다. 이 계획의 범위가 아니다.

## 참고 — 설계 문서

`~/.gstack/projects/AgentnessArena/bagjuhyeon-main-design-20260804-150138.md`
(측정 근거 전문, 대안 비교, 게이트 영향 전수 조사표)
