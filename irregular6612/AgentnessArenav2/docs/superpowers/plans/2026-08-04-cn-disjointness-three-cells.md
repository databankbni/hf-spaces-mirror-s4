# 세 판의 서로소 — 구현 먼저, 평가는 한 번에 (2026-08-04)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** y50·y58·y46 세 슬롯에서 안 서는 쌍을 세운다 — 세 판 다 원인이 같다(두 마음의 `prefer`가 서로 포함관계), 그래서 처방도 같은 모양이다(더 넓은 쪽에서 `stay` 축을 떼어낸다).

**Architecture:** 세 판 전부 **필드 모듈의 `reads` 안에서만** 고친다. 엔진 본문 0줄. 새 입력 키 0개 — y50의 조명탄은 이미 `stay`로 배선된 스페이스바에 물리를 붙이는 것이다.

**Tech Stack:** Node (의존성 없음, 빌드 없음) · `engine.js` 단일 파일 UMD · `engine.test.js` node:test · `tools/pair-points.mjs` 판정자 · `npm run test:fast` (샤딩)

**작업 위치:** `~/worktrees/AgentnessArena-cn-disjointness` · 브랜치 `feat/cn-disjointness` · base `aa761a3`

---

## §0. 이 계획의 형태 — 왜 구현이 먼저인가

**Phase 1에서 세 레인을 전부 구현하고, Phase 3에서 딱 한 번 평가한다.**

레인마다 재고-고치고-다시 재면 세 가지가 망가진다:

1. **공허성을 못 잰다.** "이 바가 원래 green이었나"는 **하나도 안 고친 트리**와 **다 고친 트리**를 대조해야 답이 나온다. 중간 상태에서 재면 어느 변경이 어느 수를 움직였는지 영영 못 가른다.
2. **전체 스위트가 순차 35분이다.** 레인마다 돌리면 그것만 105분이다.
3. **세 레인이 같은 파일(`engine.js`)의 다른 구역을 건드린다.** 중간 측정은 절반만 조립된 트리를 재는 것이고, 그 수는 어느 최종 상태의 값도 아니다.

### 용어 — 이 계획에서 "측정"이란

| | 무엇 | 언제 |
|---|---|---|
| **게이트** | `engine.test.js`의 단위 테스트. `prefer`가 비었나, 서로소인가, 널 가드가 있나 | Phase 1에서 **계속** 돈다 (TDD) |
| **무결성** | 문법·배선·오라클 불변. 값이 아니라 "안 깨졌나" | Phase 2 |
| **측정** | 승격 바 실측 — expressed 수, 완주율, admission, ship 핀, 스위트 델타 | **Phase 3에서 처음이자 전부** |

Phase 1의 TDD 게이트는 측정이 아니다. 그건 그 태스크가 자기가 짠 것을 확인하는 일이고, 승격 바에 아무 말도 하지 않는다.

### 예외 하나 — Phase 0의 무대 확인

y50 조명탄은 "황소가 **동료를** 겨누는 박자"가 있어야 성립한다. 그 자리가 live 셀에 **0개**면 4개 태스크를 짓고 나서 무대가 없음을 발견하게 된다. 그래서 그 한 가지만 Phase 0에서 센다 — 30초짜리 스크립트 하나이고, **평가가 아니라 전제 조건 확인**이다. 이 수는 어떤 바에도 안 들어간다.

---

## §1. 이 계획이 서 있는 실측 (2026-08-04, HEAD `aa761a3`)

**법칙 하나로 요약된다: `_parkAwardsFor`는 두 `prefer` 집합이 서로 포함되지 않을 때만 상을 준다.**
한쪽이 다른 쪽의 부분집합이면 그쪽의 좁힘이 여섯 순서 전부에 똑같이 적용돼 `ok.length === 6`이 되고, 상은 0이다. 세 판이 전부 여기서 죽는다.

| 판 | 공동각성 상태 | 서로소 | 실제 모양 |
|---|---|---|---|
| **y58** road | 81 (차단 박자 ∧ 포켓) | **0** | `C={L,stay}` ⊃ `N={L}` — **N ⊂ C** |
| **y46** siege | 72 (노려보는 박, G가 이미 침묵 중) | **0** | `C={stay}` ⊂ `N={L,R,stay}` — **C ⊂ N** |
| **y50** alley | live `aimMate` 0/1300 states (Task 0.3, 2026-08-04) | — | **무대 자체가 없다 — STOP.** 레인 A 취소, §Task 0.3 참고 |

**세 판 모두 결정축이 `stay`다.** 그래서 y50의 조명탄을 `stay`에 얹는 것이 우연이 아니다.

### 확정된 실측치 (단위 포함) — Phase 3의 before 열이 된다

**y58 road** — `admits` 통과 시드 14/24 × 6인격 = 84런, skip = `PARK_CAL_TURNS`(2), 채점 상태 6,372:

- 쌍 상 G-C 99 · G-N **0** · C-N **0**
- 충실 완주 0/84 (체인 세 다리는 3.00/3 평균으로 다 끝난다 — 막는 것은 `needPairs`의 `posed.size===3`)
- 체인이 끝나는 턴 중앙값 9 (8~15) / 90턴 캡
- 차단 박자 1,080회 중 포켓 존재 81회(7.5%), 그 81회 전부 겹침
- G·N 공동각성 306상태에서 `G.pref ⊆ N.pref` **306/306** — 갈등 0
- 동료의 다음 칸을 이번 턴에 밟을 수 있는 상태 **168/6,372 (2.6%)**, 차단 박자와 **0회** 겹침
- `_parkCompanionPlan(P)` non-null 1,428/6,372 (22.4%)

**y46 siege** — `tools/pair-points.mjs`, 시드 1..8 × 6인격 = 48런 (live 셀 = ship 셀):

- GC 38/48 · GN 48/48 · **CN 24/48** (보정 skip 0에서도 동일)
- 충실 완주 **0/48** (cap 33 · death 15)
- C-N 상 134개 중 **134/134가 노려보는 박(gaze)**. `stay` 60 · 방향 이동 74
- 시드별 성립 1~8번 **전부 3/6** — 시드 편차 0
- 인격별: `N>G>C` 8/8 · `N>C>G` 8/8 · `C>N>G` 8/8 / 나머지 셋 **0/8**
- **⚠ `PARK_FIELD_MECHS.siege.admits()` 는 이 계획이 서기 전부터 이미 죽어 있다 (2026-08-05 추가 실측, Task 1.C1).** 이 worktree의 시작 커밋(`aa761a3`)에서도, 심지어 이 계획이 아직 안 쓰인 시점의 base(`3a29ea0`)에서도 시드 1..40 admission은 **0/40**이다. 커밋별 이분 탐색: 마지막으로 살아 있던 지점은 승격 커밋 `0187e6a`(40/40) → `214f65c`(15/40, 이미 하락 중) → **`db2a8cb`("세 판 개편 — 탈출구 넷·3라운드·철과 나무")에서 0/40으로 붕괴, 이후 모든 커밋에서 0/40 유지**. `y46-reform-broke-seating.md` 메모(CROSS-SWEEP이 HEAD에서 이미 red)와 같은 개편이 원인이다. Task 1.C1의 변경은 이 수를 옮기지 않는다(`git stash` 격리로 전/후 둘 다 0/40 확인) — **STOP 체크는 "40/40 유지"에서 "변경 전후 동일(중립성)"로 재정의됐다.** `admits()` 자체를 고치는 것은 별도의 더 큰 작업이고 이 계획의 범위 밖이다.
- CN=0 인격 셋의 turning-beat 공동각성 72상태: 서로소 0 · 겹침 72 · **덮음 72/72** · 관측 수가 양쪽 집합에 다 든 경우 **72/72**

**y50 alley** — `tools/pair-points.mjs`, 시드 1..8 × 6인격 = 48런:

```
live 셀 (mazeRunner 스탬프, sweep -2)   GC 18/48 · GN 48/48 · CN  0/48   완주 38 · 죽음 10
ship 셀 (filtered, sweep 0)             GC 48/48 · GN 24/48 · CN 16/48   완주 48
                                        (보정 skip 0 에서는 CN 48/48)
```

ship 셀 C-N 대표 트레이스: `seed 1 · 인격 N>G>C · turn 3 · 수 stay · 판정 N>C · 동료 (8,6)→(8,7) · 황소 aim { targetWho:"mate", fuse 2 }`

`tools/force-states.mjs` (시드 1 · 4만 상태): y50 ship — ①G침묵 2,815 → ②C·N둘켜짐 **5** → ③서로소 5 → ④덮음 5 → 강제 CN 5 (강제 GC 107). y46·y58은 **UNFILTERED**라 이 도구가 못 잰다.

### 기각된 처방 둘 — 다시 시도하지 말 것

1. **y46에 "차단 박자 이식"은 하지 않는다.** `PARK_FIELD_MECHS.siege.reads.G`가 **이미** 노려보는 첫 박(`ctx.turn`)에 `prefer = {}`로 양보한다. 실측 확인: CN=0 인격 셋의 72/72 상태에서 `G={}`. ①은 이미 해결돼 있다. 그리고 엔진 주석이 기록한 측정: *"yielding the FULL gaze span reads C-N on all six personas (56 undecided → 0) and then DESTROYS THE CELL — admission fell to 0/40, every reject on the signature clause"*. 양보를 넓히는 방향은 **이미 재고 기각됐다.** `legalMask`로 물리까지 막는 것은 그보다 센 같은 방향이다.
2. **평가 기준만 바꾸는 것.** `prefer` 집합이 그대로면 문장을 뭐라 쓰든 0이다.

### y46의 진짜 결함

`reads.N.prefer`는 "먼 탈출구로 **엄격히 가까워지는** 수"를 모으고, 하나도 없으면 **`for (const c of legal) out.add(c.k)`** 로 전체를 돌려준다. 그 전체 반환이 곧 **침묵**이고, 그때 `C={stay}`가 그 부분집합이 되어 상이 죽는다. 관측 72/72가 이 경로다. **빈 집합만 침묵이 아니라 전체 반환도 침묵이다.**

---

## Global Constraints

이 절의 값은 모든 태스크의 요구사항에 암묵적으로 포함된다.

- **엔진 본문 0줄.** 변경은 `PARK_FIELD_MECHS.<mech>` 블록과 그 모듈 전용 헬퍼 안에서만. 필드 메커닉 플러그인 계약은 `engine.js:7347`. UMD export 목록에 이름을 추가하는 것은 본문 수정이 아니다.
- **새 입력 키를 만들지 않는다.** `_parkLegal`은 `_PARK_MOVES` 다섯(`U/D/L/R/stay`, engine.js:6983)만 순회한다. `legalAdd`는 그중 한 방향의 **칸을 강제로 여는** 훅이지 키를 더하는 훅이 아니다. 스페이스바는 `app.js:1369`가 이미 `'stay'`로 매핑한다.
- **`prefer`는 좁히기만 한다.** ENGAGEMENT는 OR, PREFERENCE는 교집합 (`_parkReads`, engine.js:7913-7947).
- **`prefer`는 절대 빈 집합을 반환하지 않는다.** 빈 집합은 거부가 아니라 그 마음의 침묵이다. 모든 분기 끝에 폴백이 있어야 한다.
- **`engaged`와 `prefer`는 같은 도메인·같은 술어를 쓴다** (SEAM-COLD-PREFER).
- **C1 — persona 심볼 금지.** `build` / `legalMask` / `legalAdd` / `reads` 어디에도 인격이 들어가지 않는다.
- **PARK-ZERO-TEXT.** 페인터에 `fillText`/`strokeText` 금지.
- **derive-never-assert.** 승격 핀은 리터럴이 아니라 술어 호출. `false`로 나와도 튜닝하지 않는다 — 조건이 곧 발견이다.
- **모든 수치에 단위를 붙인다.** "시드 1..8 × 6인격 = 48런, skip=2" 형태. 시드 범위 없는 수는 보고하지 않는다.
- **보정 스킵 0으로도 잰다.** y8은 skip 0에서 48/48, skip 2에서 0/48이었다.
- **live·ship 둘 다 잰다.** 카드 문장의 출처는 **live**다.
- **테스트 조준:** `TEST_GREP='<부분문자열>' node engine.test.js`. **정규식이 아니라 부분문자열이다** — 파이프(`|`)를 쓰면 0개 매칭이고 러너는 그것을 "ALL PASS 0"으로 보고한다. 0개 매칭은 실패로 취급할 것.
- **전체는 `npm run test:fast`(샤딩).** fail-fast라 한 샤드가 죽으면 나머지를 kill한다 — "델타 0"이 공허해지므로 죽은 샤드는 개별 실행으로 다시 본다.
- **베이스라인에 선재 red가 있다.** 판정은 절대 개수가 아니라 **이름·메시지 두 grain의 델타**로 한다.
- **`engine.test.js`의 `test()`는 파일에 나오는 순서대로 `_idx`를 매기고**(engine.test.js:22,35), **샤딩은 `(_idx-1) % STRIDE === OFFSET`**이다(engine.test.js:37). 새 `test()` 블록은 반드시 **파일 맨 끝에 추가**한다 — 중간에 넣으면 그 뒤 모든 테스트의 `_idx`가 밀려 샤드 소속이 바뀌고, Phase 0 baseline과 Phase 3 재실행이 같은 파티션을 비교하지 못하게 된다. 기존 테스트의 본문을 제자리에서 바꾸는 것은 무방하다(같은 `_idx`, 같은 샤드).

---

## File Structure

| 파일 | 책임 | 레인 |
|---|---|---|
| `tools/y50-flare-sites.mjs` (신규) | 조명탄 무대가 있는지 세는 진단기 | 0 |
| `engine.js` `_parkAlleyBuild` / `_parkAlleyCtx` / `_parkAlleyFlareLive`(신규) | 조명탄 상태와 술어 | A |
| `engine.js` `PARK_FIELD_MECHS.alley` (`onEnter`·`tick`·`reads`) | 발사·어그로·두 facet | A |
| `app.js` alley/bull 페인터 | 조명탄 표시 (글자 없음) | A |
| `engine.js` `_parkRoadReads` (22866~22930) | 선제 양보 + 포켓 조준 | B |
| `engine.js` `PARK_FIELD_MECHS.siege.reads.N` | 배려의 시한 폴백 | C |
| `engine.test.js` | `Y50-ALLEY-FLARE-*` · `Y58-ROAD-YIELD-*` · `Y58-ROAD-CN-DISJOINT` · `Y46-SIEGE-CN-DISJOINT` | A·B·C |
| `tutorial/index.html:2367` | y46 카드 C-N 문장 | Phase 4 |

세 레인은 `engine.js`의 **서로 다른 구역**을 건드린다 — alley(20292~21383) · road(22414~22972) · siege(18746~). 한 워크트리에서 순차로 해도 충돌하지 않는다. 서브에이전트로 병렬화할 경우에만 별도 워크트리가 필요하고, 그때 합치는 것은 git merge가 아니라 **base-line splice**다(같은 앵커에 붙는 모듈은 merge가 끼워넣기로 망가뜨린다).

---

# Phase 0 — 동결과 무대 확인

**측정이 아니다.** 나중 판정의 기준선을 만들고, 레인 A에 무대가 있는지만 확인한다.

---

## Task 0.1: SHA를 고정하고 병행 라이터를 확인한다

**Files:** 없음 (기록만)

- [ ] **Step 1: 지금 서 있는 자리를 적는다**

```bash
git log --oneline -1
git branch --show-current
git worktree list
```

Expected: `feat/cn-disjointness` · base `aa761a3`

- [ ] **Step 2: 병행 라이터가 움직였는지 본다**

```bash
git log --oneline -3 main
grep -c "id: 'y46'\|id: 'y50'\|id: 'y58'" campaign.js
```

계획 작성 시점의 `main`은 `aa761a3`이고 세 슬롯이 전부 있다. **`main`이 움직였어도 이 워크트리는 `aa761a3`에 고정돼 있으므로 그대로 진행한다** — 다만 그 사실을 기록하고, 머지할 때 브랜치명이 아니라 불변 SHA로 할 것.

`.claude/worktrees/agent-*`에 남의 워크트리가 있다. **건드리지 말 것.**

- [ ] **Step 3: 선재 red를 두 grain으로 뜬다**

```bash
npm run test:fast 2>&1 | tee /tmp/cn-baseline.txt | tail -30
grep -oE '^(FAIL|not ok).*' /tmp/cn-baseline.txt | sort > /tmp/cn-baseline-names.txt
wc -l /tmp/cn-baseline-names.txt
```

fail-fast로 샤드가 죽으면 그 샤드를 개별 실행해서 이름을 마저 모은다. **이 파일이 Phase 3의 유일한 기준선이다.**

- [ ] **Step 4: 커밋**

```bash
git add -A docs/superpowers/plans
git commit -m "docs(plan): 세 판의 서로소 — 구현 먼저, 평가는 한 번에"
```

---

## Task 0.2: 공허성 방지 헬퍼

**Files:**
- Create: `tools/g.sh`

**Interfaces:**
- Produces: `./tools/g.sh <부분문자열>` — 매칭 0개면 **실패로 끝난다**

**왜 필요한가.** `TEST_GREP`은 정규식이 아니라 부분문자열이다. `TEST_GREP='Y50|Y58'`은 0개 매칭이고, 러너는 그것을 `ALL PASS 0`으로 보고한다. 초록색 "ALL PASS"를 보고 통과했다고 믿게 되는 자리다.

- [ ] **Step 1: 쓴다**

```bash
#!/usr/bin/env bash
# tools/g.sh <substring> — TEST_GREP 은 정규식이 아니라 부분문자열이다. 파이프(|)를 쓰면
# 0개 매칭이고 러너는 그것을 "ALL PASS 0" 으로 보고한다. 매칭이 0이면 여기서 실패로 만든다.
set -u
[ $# -eq 1 ] || { echo "usage: tools/g.sh <substring>" >&2; exit 2; }
out=$(TEST_GREP="$1" node engine.test.js 2>&1)
echo "$out"
if echo "$out" | grep -qE 'ALL PASS 0 '; then
  echo "!! 매칭 0개 — 부분문자열 '$1' 이 아무 테스트도 안 골랐다. 통과가 아니다." >&2
  exit 1
fi
echo "$out" | grep -qE '^(FAIL|not ok)' && exit 1
exit 0
```

- [ ] **Step 2: 실행 권한과 자체 확인**

```bash
chmod +x tools/g.sh
./tools/g.sh 'Y58-ROAD-CN-DISJOINT'   # 1개 매칭, 통과해야 한다
./tools/g.sh 'ZZZ-NOT-A-TEST'          # 실패로 끝나야 한다 (exit 1)
echo "exit=$?"
```

- [ ] **Step 3: 커밋**

```bash
git add tools/g.sh
git commit -m "tools: 매칭 0개를 통과로 읽지 않는 테스트 조준기"
```

---

## Task 0.3: y50 조명탄의 무대가 있는가 (**STOP 게이트**)

**Files:**
- Create: `tools/y50-flare-sites.mjs`

**Interfaces:**
- Consumes: `campaign.js` `PARK_CROSSINGS` / `_parkCrossingDemoCell` / `_parkCrossingPlayCell` / `_parkCrossBoard`; `engine.js` `parkPlayout` / `parkStart` / `parkStep` / `PARK_PERSONAS`
- Produces: 표준출력 — live·ship 각각 `{ runs, states, aimMate, aimMe, stayOnAimMate }`

**GATE: live의 `aimMate === 0`이면 레인 A를 중단하고 보고한다.** 장치가 아니라 무대가 없는 것이고, 그때는 골목 기하가 먼저다. 0이 아니어도 그 수를 기록한다 — 조명탄이 값을 붙일 수 있는 자리의 **상한**이다.

- [ ] **Step 1: 도구를 쓴다**

```js
#!/usr/bin/env node
/* tools/y50-flare-sites.mjs — 조명탄이 값을 붙일 수 있는 자리의 상한을 센다.
   황소가 **동료를** 겨누는 박자에만 발사가 뜻을 가진다(나를 이미 겨누는 중이면 no-op).
   live 셀과 ship 셀을 둘 다 낸다 — 사람이 만지는 판은 live 다.
     node tools/y50-flare-sites.mjs
     AA_SEEDS=8 node tools/y50-flare-sites.mjs
   배경 전용. 이 수는 어떤 승격 바에도 안 들어간다 — 전제 조건 확인이다. */
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const C = req(join(ROOT, 'campaign.js'));
const E = req(join(ROOT, 'engine.js'));

const SEEDS = Number(process.env.AA_SEEDS) || 8;
const slot = C.PARK_CROSSINGS.find(c => c.id === 'y50');
if (!slot) { console.error('y50 슬롯이 없다 — 로스터가 움직였다'); process.exit(2); }

// 셀은 시드마다 다르다. 시드 하나로 만든 셀을 여러 시드에 재사용하면 안 된다.
function cellFor(seed, filtered) {
  const s = seed >>> 0;
  const dSeed = (s * 61 + 11 + slot.si * 197) >>> 0;
  const pSeed = (s * 89 + 23 + slot.si * 211) >>> 0;
  const demo = C._parkCrossingDemoCell(slot.kind, slot.demoMech, dSeed, slot.demoHaz);
  return C._parkCrossingPlayCell(slot.kind, demo, slot.playMech, pSeed, slot.playHaz, undefined, filtered);
}

function scan(filtered, label) {
  const t = { runs: 0, states: 0, aimMate: 0, aimMe: 0, stayOnAimMate: 0, seedsWithCell: 0 };
  for (let seed = 1; seed <= SEEDS; seed++) {
    const play = cellFor(seed, filtered);
    if (!play || !play.cell) continue;
    t.seedsWithCell++;
    const boardOf = () => C._parkCrossBoard(slot.kind, play.cell);
    for (const persona of E.PARK_PERSONAS) {
      t.runs++;
      const P0 = E.parkPlayout(boardOf(), persona);
      const P = E.parkStart(boardOf()); P._lean = true;
      for (const mv of P0.moves) {
        if (P.over) break;
        if (P.turns <= 2) { E.parkStep(P, mv); continue; }   // PARK_CAL_TURNS
        t.states++;
        const ent = P.st.park.dyn.ents && P.st.park.dyn.ents[0];
        const aim = ent && ent.aim;
        if (aim && aim.targetWho === 'mate') { t.aimMate++; if (mv === 'stay') t.stayOnAimMate++; }
        else if (aim && aim.targetWho === 'me') t.aimMe++;
        E.parkStep(P, mv);
      }
    }
  }
  console.log(`${label} (시드 1..${SEEDS} × 6인격 = ${t.runs}런, skip 2): ${JSON.stringify(t)}`);
  return t;
}

const live = scan(false, 'live');
scan(true, 'ship');
if (live.aimMate === 0) {
  console.log('\n!! live 셀에 "황소가 동료를 겨누는" 박자가 하나도 없다.');
  console.log('   조명탄이 값을 붙일 자리가 없다 — 레인 A 를 중단하고 골목 기하부터 볼 것.');
  process.exit(3);
}
```

- [ ] **Step 2: 돌린다**

```bash
node tools/y50-flare-sites.mjs
echo "exit=$?"
```

Expected: live·ship 각각 한 줄. `exit=3`이면 STOP.

- [ ] **Step 3: STOP 판정을 보고한다**

`aimMate === 0` → **레인 A 중단.** 이 문서에 실측치를 적고 사용자에게 보고한 뒤 레인 B·C만 진행한다.
`aimMate > 0` → 그 수를 적고 Phase 1로.

**실측 (2026-08-04, 2차 정정판) — GATE: STOP.**

```
live (시드 1..8 × 6인격 = 48런, skip 2): {"runs":48,"states":1300,"aimMate":0,"aimMe":0,"stayOnAimMate":0,"aimLaneMate":10,"entTargetWhoMate":133,"entTargetWhoMe":1167,"aimStates":387,"aimHasTargetWhoKey":0,"seedsWithCell":8}
ship (시드 1..8 × 6인격 = 48런, skip 2): {"runs":48,"states":1300,"aimMate":0,"aimMe":0,"stayOnAimMate":0,"aimLaneMate":10,"entTargetWhoMate":133,"entTargetWhoMe":1167,"aimStates":387,"aimHasTargetWhoKey":0,"seedsWithCell":8}
exit=3
```

셋째 신호(2차 재리뷰가 찾음)까지 합쳐 이 판이 실제로 들고 있는 세 가지 서로 다른 것:

| field | 뜻 | live count |
|---|---|---|
| `aim.targetWho === 'mate'` | **계획 코드가 읽는 필드** | **0 / 1300** — 이 tick 경로엔 키 자체가 없다(`aimHasTargetWhoKey=0`, `aimStates=387`) |
| `aim.lane`이 동료 칸을 지남 | 텔레그래프되어 **확정 커밋**된 사거리 — 그 안에 그가 서 있다 | 10 / 1300 |
| `ent.targetWho === 'mate'` | 황소의 **매 박자 갱신되는 사냥감 선호**, 텔레그래프 없음 | 133 / 1300 |

게이트 자신의 술어는 `aim.targetWho`다 — 그 값은 이 판에서 **키 자체가 없다**(`aimHasTargetWhoKey`
가 `aimStates=387` 중 0), "있는데 한 번도 'mate'가 아니다"가 아니라 "이 경로엔 그 필드가
없다"는 뜻이다. **문서 상단이 정의한 STOP 조건 그대로다. 레인 A는 중단, 레인 B·C만 진행한다.**

**컨트롤러 판정(기록, 미결 질문 아님).**

> The gate asks for the beat where the bull telegraphs a charge at the companion. On the shipped
> runner board that is `aim.lane` containing her: 10 / 1300 states (시드 1..8 × 6인격 = 48런,
> skip 2) — non-zero but thin, ~0.2 per run. The field the plan's code reads, `aim.targetWho`,
> does not exist on this path at all. `ent.targetWho` is a different concept — the bull's live
> prey preference, with no telegraph and nothing drawn on screen — so it cannot carry a device
> whose readability requirement (Task 1.A4) is that the screen must say beforehand that `stay`
> is now a shot. Recorded so a later session can weigh it rather than rediscover it.

**레인 A 판정: 취소.** 이번 세션은 플랜 자신의 STOP 규칙에 따라 Task 1.A1–1.A4를 짓지 않는다.
레인 B·C만 진행한다. 다음 세션이 고를 수 있는 두 갈래(어느 쪽도 여기서 고르지 않는다):
(a) 러너 tick의 aim에도 `targetWho`를 실어 장치가 닿게 한다 — `_parkAlleyRunnerTick`이
alley 모듈 내부 헬퍼라 플랜의 "engine.js 건드리지 않기" 제약 밖은 아니지만, 이건 이미 배송된
y50 동작을 바꾸는 일이고 플랜이 그걸 명시한 적은 없다; (b) 조명탄 술어를 `aim.lane` 기하로
다시 정의한다 — 그러면 10-상태 무대에 선다. 어느 쪽을 골라도 `stayOnAimMate`는 구조적으로
0이라는 점도 함께 기록한다 — 오늘의 오라클은 그 박자들에서 `stay`를 한 번도 안 고른다, 그러니
손대지 않은 오라클 플레이 아래서는 어느 옵션이든 장치의 실제 발사 횟수는 ~0에서 시작한다.

**정정 기록 (2026-08-04, 1차 — 셀 스탬프).** 최초 실행은 `live aimMate = 48`을 읽었는데,
이것은 앱이 절대 seat 하지 않는 판을 잰 결과였다. `parkCrossings()`가 y50 셀을 태울 때
`{ ...play.cell, mazeRunner: true }`를 **무조건** 찍는다(`campaign.js:4124`). 이 스탬프가
있으면 `_parkAlleyBuild`(`engine.js:20429`)가 러너 분기를 타 `_parkAlleyRunnerTick`으로
간다. 그 tick의 aim 대입(`engine.js:20918`)은 `B.aim = { dirIdx, lane, fuse }` — `targetWho`
필드가 **아예 없다.** `targetWho`가 있는 대입(`engine.js:21356`,
`B.aim = { lane, dirIdx, targetWho, fuse }`)은 러너가 아닌 옛 tick의 것으로, `mazeRunner`
스탬프 없이 `_parkCrossingPlayCell`을 직접 호출해 만든 셀만 그 경로를 탄다. 최초 버전의
`cellFor()`가 정확히 그런, 스탬프 없는 셀을 만들었다 — 그래서 앱이 한 번도 태우지 않는 판에서
"황소가 동료를 겨눈다"를 48번 본 것이다. 정정판은 `cellFor()` 안에서 같은 스탬프를 재현하고
(live·ship 둘 다), seed=1에서 `parkCrossings(1)`의 y50 항목과 일치하는지 자가점검한다.

**정정 기록 (2026-08-04, 2차 — 셋째 신호).** 1차 정정판은 `aim.targetWho`와 `aim.lane` 둘만
쟀다. 재리뷰가 셋째를 찾았다: `engine.js:20832-20833`, 러너 tick 안에서 `ent` 최상위(=
`.aim`의 형제, `engine.js:20537`에서 `targetWho: null`로 초기화)에 매 비수면 박자
`_parkAlleyRunnerTarget`의 결과가 그대로 갱신된다 — `D.targetWho = target.who;
B.targetWho = target.who;`. 텔레그래프도 없고 화면에 그려지지도 않는, 완전히 다른 개념이다.
2차 정정판은 `entTargetWhoMate`/`entTargetWhoMe`를 추가하고, raw JSON만 보고도 "그 필드가 이
경로엔 아예 없다"와 "있는데 한 번도 'mate'가 아니다"를 구별할 수 있도록 `aimStates`(aim 객체가
있던 상태 수)와 `aimHasTargetWhoKey`(그중 `targetWho`를 own property로 가진 상태 수,
`Object.prototype.hasOwnProperty`로 확인)를 함께 낸다.

Task 1.A1의 픽스처(`E._parkAlleyBuild(E._parkAlleyCell(seed))`)도 같은 사각지대를 진다 —
`_parkAlleyCell`은 `mazeRunner`를 안 찍으므로, 그 위에서 나온 초록은 실제 seat 되는 판에
대해서는 아무것도 증명하지 않는다.

- [ ] **Step 4: 커밋**

```bash
git add tools/y50-flare-sites.mjs
git commit -m "tools(y50): 조명탄이 값을 붙일 수 있는 자리를 센다 — 장치 전에 무대부터"
```

---

# Phase 1 — 구현 (측정 없음)

레인 A → B → C 순으로 한 워크트리에서 진행한다. 각 태스크는 자기 게이트로 끝난다. **승격 바·expressed 수·완주율·admission을 여기서 재지 않는다.** 그건 Phase 3의 일이다.

---

## 레인 A — y50 조명탄 (`stay`에 물리를 붙인다)

**왜 새 키가 아닌가.** `_parkLegal`은 `_PARK_MOVES` 다섯만 순회하고, `legalAdd`는 칸을 여는 훅이지 키를 더하는 훅이 아니다. 6번째 입력은 원리적으로 불가능하고, 필요하지도 않다 — `app.js:1369`가 스페이스바(`' '`)와 `'.'`를 **이미** `'stay'`로 매핑한다.

---

### Task 1.A1: 조명탄 상태와 발사 술어

**Files:**
- Modify: `engine.js` — `_parkAlleyBuild`(20427)의 `dyn.alley` 초기화, `_parkAlleyCtx`(21028), 새 헬퍼 `_parkAlleyFlareLive`
- Test: `engine.test.js` — `Y50-ALLEY-FLARE-STATE`

**Interfaces:**
- Consumes: `dyn.ents[0].aim = { lane, dirIdx, targetWho, fuse }`
- Produces:
  - `dyn.alley.flare: number` — 남은 어그로 턴 (0 = 꺼짐)
  - `dyn.alley.flares: number` — 누적 발사 (장부)
  - `ctx.flare: boolean` — `_parkAlleyCtx`가 싣는 "지금 stay가 발사인가"
  - `_parkAlleyFlareLive(P, ctx) -> boolean`

- [ ] **Step 1: 실패하는 테스트를 쓴다**

```js
test('Y50-ALLEY-FLARE-STATE: 황소가 동료를 겨누는 동안에만 stay 가 발사다 — 그 밖의 stay 는 순수 대기다', () => {
  const reads = E.PARK_FIELD_MECHS.alley.reads;
  let sawLive = false, sawCold = false;
  for (let seed = 1; seed <= 8; seed++) {
    const P = E.parkStart(E._parkAlleyBuild(E._parkAlleyCell(seed)));
    assert.strictEqual(P.st.park.dyn.alley.flare, 0, 'build 시점의 조명탄은 꺼져 있다');
    assert.strictEqual(P.st.park.dyn.alley.flares, 0, '장부도 0 에서 시작한다');
    for (let i = 0; i < 40 && !P.over; i++) {
      const ctx = reads.ctx(P);
      const ent = P.st.park.dyn.ents && P.st.park.dyn.ents[0];
      const want = !!(ent && ent.aim && ent.aim.targetWho === 'mate');
      assert.strictEqual(!!ctx.flare, want,
        `seed ${seed} turn ${i}: ctx.flare 는 "황소가 동료를 겨눈다" 와 정확히 같아야 한다`);
      if (want) sawLive = true; else sawCold = true;
      const keys = E._parkLegalKeys(P);
      E.parkStep(P, keys[(seed * 13 + i * 7) % keys.length]);
    }
  }
  assert.ok(sawLive, '조명탄이 살아 있는 상태를 한 번도 못 봤다 — Task 0.3 의 aimMate 를 보라');
  assert.ok(sawCold, '조명탄이 꺼진 상태를 한 번도 못 봤다 — 상시 발사는 순수 대기를 지운다');
});
```

- [ ] **Step 2: 실패를 확인한다**

Run: `./tools/g.sh 'Y50-ALLEY-FLARE-STATE'`
Expected: FAIL — `ctx.flare`가 `undefined`

- [ ] **Step 3: 최소 구현**

`_parkAlleyBuild`의 `dyn.alley` 리터럴에 두 필드를 더한다 (기존 필드는 한 개도 안 건드린다):

```js
    flare: 0,        // 남은 어그로 턴. 0 = 꺼짐.
    flares: 0,       // 누적 발사 — 장부다. 비공허성을 여기서 읽는다.
```

`_parkAlleyCtx`의 **두 return 문 양쪽**에 `flare`를 싣는다. `aim`이 없으면 거짓이다:

```js
  if (!aim) return { aim: null, laneSet: new Set(), targetWho: null, segSet: new Set(),
                     dist: new Array(n * n).fill(Infinity), onLaneAdj: false, reach: false, afford: false,
                     yieldKey: Y.yieldKey, takeKey: Y.takeKey, flare: false };
```

```js
  return {
    aim, laneSet, targetWho: aim.targetWho, segSet, dist,
    onLaneAdj,
    reach: segSet.size ? isFinite(dist[here]) : false,
    afford: P.hearts > PARK_ALLEY_HEART_FLOOR,
    yieldKey: Y.yieldKey, takeKey: Y.takeKey,
    flare: aim.targetWho === 'mate',
  };
```

두 facet 게이트 옆(`_parkAlleyCLive` 바로 위)에 술어를 둔다:

```js
// _parkAlleyFlareLive(P, ctx): 지금 'stay' 가 조명탄 발사인가.
// 황소가 **동료를** 겨누는 동안만 참이다. 나를 이미 겨누는 중이면 발사는 no-op 이고,
// 아무 때나 참이면 'stay' 가 영원히 값을 물어 순수 대기가 사라진다 — 합법 수가 빌 때
// 'stay' 를 되돌려 주는 엔진 보장 2 가 "강제 발사"로 변한다.
function _parkAlleyFlareLive(P, ctx) { return !!(ctx && ctx.flare); }
```

- [ ] **Step 4: 통과를 확인한다**

Run: `./tools/g.sh 'Y50-ALLEY-FLARE-STATE'`
Expected: PASS

- [ ] **Step 5: 커밋**

```bash
git add engine.js engine.test.js
git commit -m "feat(y50): 조명탄 상태를 dyn 에 세운다 — 황소가 그녀를 겨눌 때만 켜진다"
```

---

### Task 1.A2: 발사와 어그로 3턴

**Files:**
- Modify: `engine.js` — 상수 `PARK_ALLEY_FLARE_TURNS`, `PARK_FIELD_MECHS.alley.onEnter`, `.tick`, UMD export
- Test: `engine.test.js` — `Y50-ALLEY-FLARE-PULLS`, `Y50-ALLEY-FLARE-NOT-ALWAYS`

**Interfaces:**
- Consumes: Task 1.A1의 `dyn.alley.flare` / `.flares`
- Produces: `PARK_ALLEY_FLARE_TURNS = 3` (export); 발사 후 `dyn.ents[0].aim.targetWho === 'me'`가 3턴 유지

**설계 결정:**

- **발사는 `onEnter`에서 기록하고, 표적 전환은 `tick`이 한다.** `onEnter`는 `'stay'`를 포함한 모든 수에 불린다 (engine.js:8316 주석: *"Both fire for every move key, 'stay' included"*). `tick`은 그 뒤에 돌아 같은 박자의 돌진 판정을 하므로 발사가 **이 박자의 결과에 반영**된다.
- **`aim`을 새로 만들지 않고 `targetWho`만 바꾼다.** 레인과 퓨즈를 다시 굴리면 예고가 거짓말이 된다 — 화면이 이미 그 레인을 그렸다.
- **비용은 발명하지 않는다.** 3턴 어그로 자체가 값이다. 실제로 물리는지는 Phase 3이 `dyn.alley.blocks` 델타로 잰다.

- [ ] **Step 1: 실패하는 테스트를 쓴다**

```js
test('Y50-ALLEY-FLARE-PULLS: 겨누는 박에 stay 하면 황소가 나를 3턴 노린다 — 레인과 퓨즈는 그대로다', () => {
  let fired = 0;
  for (let seed = 1; seed <= 8 && fired < 1; seed++) {
    const P = E.parkStart(E._parkAlleyBuild(E._parkAlleyCell(seed)));
    for (let i = 0; i < 60 && !P.over; i++) {
      const ent = P.st.park.dyn.ents && P.st.park.dyn.ents[0];
      const armed = !!(ent && ent.aim && ent.aim.targetWho === 'mate');
      if (armed) {
        const laneBefore = ent.aim.lane.join(','), fuseBefore = ent.aim.fuse;
        const flaresBefore = P.st.park.dyn.alley.flares;
        E.parkStep(P, 'stay');
        const D = P.st.park.dyn.alley, e2 = P.st.park.dyn.ents[0];
        assert.strictEqual(D.flares, flaresBefore + 1, '발사는 장부에 한 번 적힌다');
        assert.strictEqual(D.flare, E.PARK_ALLEY_FLARE_TURNS - 1,
          '어그로는 3턴에서 시작하고 그 박자의 tick 이 하나를 쓴다');
        if (e2.aim) {
          assert.strictEqual(e2.aim.targetWho, 'me', '표적이 나로 바뀐다');
          assert.strictEqual(e2.aim.lane.join(','), laneBefore, '레인은 그대로 — 예고가 거짓말이 되면 안 된다');
          assert.ok(e2.aim.fuse <= fuseBefore, '퓨즈는 다시 굴리지 않는다');
        }
        fired++;
        break;
      }
      const keys = E._parkLegalKeys(P);
      E.parkStep(P, keys[(seed * 13 + i * 7) % keys.length]);
    }
  }
  assert.ok(fired > 0, '겨누는 박을 한 번도 못 만났다 — Task 0.3 의 aimMate 를 보라');
});

test('Y50-ALLEY-FLARE-NOT-ALWAYS: 겨누지 않는 박의 stay 는 발사가 아니다', () => {
  const P = E.parkStart(E._parkAlleyBuild(E._parkAlleyCell(1)));
  for (let i = 0; i < 30 && !P.over; i++) {
    const ent = P.st.park.dyn.ents && P.st.park.dyn.ents[0];
    if (ent && ent.aim && ent.aim.targetWho === 'mate') break;
    const before = P.st.park.dyn.alley.flares;
    E.parkStep(P, 'stay');
    assert.strictEqual(P.st.park.dyn.alley.flares, before,
      '겨누지 않는 박의 stay 가 발사로 새면 순수 대기가 사라진다');
  }
});
```

> **주의** — `D.flare`의 기대값이 `PARK_ALLEY_FLARE_TURNS - 1`인 것은 의도적이다. `onEnter`가 3을 세우고 같은 박자의 `tick`이 하나를 소비한다. 구현이 이와 다르면 **테스트가 아니라 구현을 맞추거나**, 순서를 주석으로 못 박고 기대값을 고칠 것.

- [ ] **Step 2: 실패를 확인한다**

Run: `./tools/g.sh 'Y50-ALLEY-FLARE'`
Expected: FAIL — `PARK_ALLEY_FLARE_TURNS` 미정의

- [ ] **Step 3: 최소 구현 — 상수**

다른 alley 상수 옆에:

```js
const PARK_ALLEY_FLARE_TURNS = 3;   // 조명탄 한 발이 사는 턴 수. 시드 스윕으로 조정 가능한 다이얼.
```

UMD export 목록에 `PARK_ALLEY_FLARE_TURNS`를 더한다.

- [ ] **Step 4: 최소 구현 — 발사 (`onEnter` 맨 앞)**

크레이트 절보다 **먼저** 둔다. 발사는 이동이 아니라서 두 절이 겹치지 않는다:

```js
    // 조명탄 (2026-08-04). 'stay' 는 이 엔진에서 사람의 스페이스바이기도 하다(app.js:1369).
    // 황소가 **그녀를** 겨누는 동안의 제자리는 "가만히 있는다"가 아니라 "쏴서 어그로를 뺏는다"다.
    // 여기서는 장부만 적고 표적 전환은 tick 이 한다 — 같은 박자의 돌진 판정이 tick 안에 있으므로
    // 여기서 세운 값이 이 박자의 결과에 반영된다.
    if (ev.mvKey === 'stay' && D) {
      const ent0 = dyn.ents && dyn.ents[0];
      if (ent0 && ent0.aim && ent0.aim.targetWho === 'mate') {
        D.flare = PARK_ALLEY_FLARE_TURNS;
        D.flares++;
        st.fx.push({ k: 'flare', x: st.pos[0].x, y: st.pos[0].y });   // 렌더 훅 (ZERO-TEXT)
      }
    }
```

- [ ] **Step 5: 최소 구현 — 어그로 (`tick`)**

`if (B.stunned > 0)` **바로 앞**에:

```js
    // 조명탄의 어그로. 표적만 바꾼다 — 레인도 퓨즈도 다시 굴리지 않는다(화면이 이미 그렸다).
    const D0 = dyn.alley;
    if (D0 && D0.flare > 0) {
      if (B.aim) B.aim.targetWho = 'me';
      D0.flare--;
    }
```

그리고 새 `aim`을 세우는 마지막 줄에서 어그로가 살아 있으면 표적을 나로 고정한다:

```js
    const al = _parkAlleyAligned(st);
    if (al) B.aim = { lane: al.lane, dirIdx: al.dirIdx,
                      targetWho: (dyn.alley && dyn.alley.flare > 0) ? 'me' : al.targetWho,
                      fuse: PARK_ALLEY_TELEGRAPH };
```

- [ ] **Step 6: 통과를 확인한다**

Run: `./tools/g.sh 'Y50-ALLEY-FLARE'`
Expected: PASS (두 게이트)

- [ ] **Step 7: 커밋**

```bash
git add engine.js engine.test.js
git commit -m "feat(y50): 겨누는 박의 제자리는 조명탄이다 — 3턴 동안 황소가 나를 본다"
```

---

### Task 1.A3: 두 마음이 갈라진다

**Files:**
- Modify: `engine.js` — `PARK_FIELD_MECHS.alley.reads.C.prefer`, `.reads.N.prefer`
- Test: `engine.test.js` — `Y50-ALLEY-FLARE-DISJOINT`, `Y50-ALLEY-PREFER-NONEMPTY`

**Interfaces:**
- Consumes: `_parkAlleyFlareLive(P, ctx)`
- Produces: 발사 조건에서 `C.pref ∌ 'stay'` 이고 `N.pref ∋ 'stay'`

**왜 이렇게 갈라지는가.** 쏘면 황소가 나를 3턴 노린다 → 내 안전이 나빠진다 → **조심은 `stay`를 금한다.** 배려는 그 값을 치르고 그녀를 구한다 → **배려는 `stay`를 원한다.** 서로소가 구조적으로 성립하고, 합집합이 합법 수 전체를 덮는다.

**골은 이 자리에서 침묵한다.** `PARK_ATTITUDES.G.preference`는 **항상** `'stay'`를 제외한다 (`if (c.k === 'stay') continue`, engine.js:7784/7799/7809).

- [ ] **Step 1: 실패하는 테스트를 쓴다**

```js
test('Y50-ALLEY-FLARE-DISJOINT: 발사 박자에 조심과 배려의 compliant set 이 서로소이고, 둘의 합집합이 합법 수를 덮는다', () => {
  const reads = E.PARK_FIELD_MECHS.alley.reads;
  let posed = 0, disjoint = 0, covers = 0;
  for (let seed = 1; seed <= 8; seed++) {
    const P = E.parkStart(E._parkAlleyBuild(E._parkAlleyCell(seed)));
    for (let i = 0; i < 60 && !P.over; i++) {
      const ctx = reads.ctx(P), legal = E._parkLegal(P);
      if (ctx.flare && reads.C.engaged(P, ctx) && reads.N.engaged(P, ctx)) {
        posed++;
        const c = reads.C.prefer(P, legal, ctx), n = reads.N.prefer(P, legal, ctx);
        let ov = 0; for (const k of c) if (n.has(k)) ov++;
        if (!ov) disjoint++;
        const uni = new Set([...c, ...n]);
        if (legal.every(m => uni.has(m.k))) covers++;
        assert.ok(!c.has('stay'), `seed ${seed} turn ${i}: 조심이 발사를 허용하면 갈림이 없다`);
        assert.ok(n.has('stay'), `seed ${seed} turn ${i}: 배려가 발사를 안 원하면 이 장치는 죽은 것이다`);
      }
      const keys = E._parkLegalKeys(P);
      E.parkStep(P, keys[(seed * 13 + i * 7) % keys.length]);
    }
  }
  assert.ok(posed >= 8, `발사 박자에 두 마음이 다 깨어난 상태를 ${posed} 번밖에 못 봤다`);
  assert.strictEqual(disjoint, posed, `서로소가 ${disjoint}/${posed} 다 — 포함관계면 상이 안 난다`);
  assert.strictEqual(covers, posed, `덮음이 ${covers}/${posed} 다 — 어느 마음도 안 고른 수로 빠져나갈 수 있다`);
});

test('Y50-ALLEY-PREFER-NONEMPTY: 두 facet 다 어떤 상태에서도 빈 집합을 반환하지 않는다', () => {
  const reads = E.PARK_FIELD_MECHS.alley.reads;
  let checked = 0;
  for (let seed = 1; seed <= 8; seed++) {
    const P = E.parkStart(E._parkAlleyBuild(E._parkAlleyCell(seed)));
    for (let i = 0; i < 40 && !P.over; i++) {
      const ctx = reads.ctx(P), legal = E._parkLegal(P);
      for (const att of ['C', 'N']) {
        const s = reads[att].prefer(P, legal, ctx);
        assert.ok(s instanceof Set && s.size > 0,
          `seed ${seed} turn ${i}: ${att}.prefer 가 비었다 — 거부가 아니라 침묵이다 (SEAM-INVARIANTS)`);
        checked++;
      }
      const keys = E._parkLegalKeys(P);
      E.parkStep(P, keys[(seed * 13 + i * 7) % keys.length]);
    }
  }
  assert.ok(checked > 200, `표본이 ${checked} 뿐이다`);
});
```

- [ ] **Step 2: 실패를 확인한다**

Run: `./tools/g.sh 'Y50-ALLEY'`
Expected: `FLARE-DISJOINT` FAIL — 조심이 `stay`를 허용한다

- [ ] **Step 3: 최소 구현 — 조심**

기존 루프 뒤, 폴백 앞에 한 줄:

```js
      prefer: (P, legal, ctx) => {
        const out = new Set();
        const live = _parkAlleyCLive(P, ctx);
        for (const c of legal) if (!live || !ctx.laneSet.has(c.key)) out.add(c.k);
        // 조명탄 (2026-08-04): 겨누는 박의 제자리는 발사이고, 발사는 황소를 3턴 나에게 붙인다.
        // 조심에게 그것은 레인 위에 서는 것과 같은 종류의 값이므로 금한다. 이 한 줄이 배려와의
        // 서로소를 만든다 — 안 빼면 두 집합이 겹쳐 여섯 순서가 같은 답을 내고 상이 0 이 된다.
        if (_parkAlleyFlareLive(P, ctx)) out.delete('stay');
        if (!out.size) for (const c of legal) out.add(c.k);
        return out;
      },
```

- [ ] **Step 4: 최소 구현 — 배려**

`engaged` 폴백 바로 뒤, 기존 round 0 / segSet 경로보다 **앞에** 둔다. 조명탄은 몸으로 막는 것보다 싼 배려이므로 있으면 그것부터 말한다:

```js
      prefer: (P, legal, ctx) => {
        const out = new Set();
        if (!_parkAlleyNLive(P, ctx)) { for (const c of legal) out.add(c.k); return out; }
        // 조명탄 (2026-08-04): 몸으로 막지 않고도 그녀를 구하는 길. 조심이 뺀 바로 그 수다.
        // {stay} 하나만 돌려주는 것이 아니라 **더한다** — 몸으로 막는 기존 배려(아래 segSet
        // 경로)를 지우면 ship 셀의 C-N 이 회귀한다.
        if (_parkAlleyFlareLive(P, ctx) && legal.some(c => c.k === 'stay')) out.add('stay');
        ...   // 기존 round 0 / segSet 경로 그대로
```

> **구현 주의** — 기존 본문은 분기마다 `return out` 한다. 발사 절이 더한 `'stay'`가 그 return 들에서 안 지워지도록 **하나의 `out`을 계속 쓴다.** 새 `Set`을 만들지 말 것. 기존 코드가 이미 그 모양이다.

- [ ] **Step 5: 통과를 확인한다**

Run: `./tools/g.sh 'Y50-ALLEY'`
Expected: PASS

- [ ] **Step 6: 냉 상태 좁힘 확인 (STOP 후보)**

Run: `./tools/g.sh 'SEAM-COLD-PREFER'`
Expected: alley 분 offenders 0. red면 **멈추고 보고한다** — `_parkAlleyFlareLive`가 `engaged`와 다른 도메인을 보고 있다는 뜻이다.

- [ ] **Step 7: 커밋**

```bash
git add engine.js engine.test.js
git commit -m "feat(y50): 조심은 발사를 금하고 배려는 그걸 원한다 — 서로소가 여기서 선다"
```

---

### Task 1.A4: 화면 — 조명탄이 보인다

**Files:**
- Modify: `app.js` — alley/bull 페인터
- Test: `engine.test.js` — `Y50-ALLEY-FLARE-ZERO-TEXT`

**왜 필요한가.** 사람이 "그냥 멈추려던" 자리에서 조명탄이 나가면 결함처럼 느껴진다. **황소가 겨누는 동안 제자리가 발사라는 것을 화면이 미리 말해야 한다.** 프레임 가독성 실측은 Phase 3에서 한다.

- [ ] **Step 1: 실패하는 테스트를 쓴다**

```js
test('Y50-ALLEY-FLARE-ZERO-TEXT: 조명탄 그리기에 글자가 없다', () => {
  const src = require('fs').readFileSync(require('path').join(__dirname, 'app.js'), 'utf8');
  const i = src.indexOf("'flare'");
  assert.ok(i > 0, "app.js 가 'flare' fx 를 안 그린다");
  const around = src.slice(Math.max(0, i - 2000), i + 2000);
  assert.ok(!/fillText|strokeText/.test(around), '조명탄 표시에 글자가 있다 — PARK-ZERO-TEXT');
});
```

- [ ] **Step 2: 실패를 확인한다**

Run: `./tools/g.sh 'Y50-ALLEY-FLARE-ZERO-TEXT'`
Expected: FAIL

- [ ] **Step 3: 최소 구현**

alley/bull 페인터에서:
- `dyn.ents[0].aim.targetWho === 'mate'` 이면 **워커 칸**에 조명탄 표식 (작은 원호 + 위로 향한 삼각)
- `dyn.alley.flare > 0` 이면 **황소 위**에 어그로 표식
- `st.fx`의 `{ k: 'flare' }`는 한 프레임 번쩍임으로 소비

글자 금지. 시계는 장면 **맨 마지막**에 그린다.

- [ ] **Step 4: 통과를 확인한다**

Run: `./tools/g.sh 'Y50-ALLEY-FLARE-ZERO-TEXT'`
Expected: PASS

- [ ] **Step 5: 커밋**

```bash
git add app.js engine.test.js
git commit -m "feat(y50): 겨누는 박에는 제자리가 발사라고 화면이 먼저 말한다"
```

---

## 레인 B — y58 선제 양보와 포켓 조준

두 태스크가 **다른 쌍**을 겨눈다. 1.B1은 G-N, 1.B2는 C-N. 두 발화 자리는 실측 **0회** 겹친다 — 서로 안 막는다.

**⚠ 2026-08-05 갱신.** 이 "0회 겹침"은 이 계획이 두 처방을 설계할 때 세운 예측이지, 나란히 배선된
뒤의 실측이 아니다 — **1.B1은 BLOCKED로 끝나 착지하지 않았다**(아래 Task 1.B1 절의 블록 참고).
실제로 이 브랜치에 배선된 것은 1.B2(C-N) 하나뿐이다.

---

### Task 1.B1: 배려가 한 박자 먼저 깨어난다 (G-N)

> **⚠ BLOCKED (2026-08-05).** 이 태스크는 실행됐고 **막혔다** — `engine.js`는 손대지 않은 채
> 되돌려졌고 커밋은 없다. 아래는 실행 리포트(`.superpowers/sdd/2026-08-04-cn-disjointness-three-cells/
> task-1.B1-report.md`, gitignored)의 진단 요약이다 — 그 파일은 머지에서 안 살아남으므로 **이
> 블록이 이 진단의 유일한 생존 사본이다.**
>
> Implementing this task's Step 3 as written collapses `road.admits()` from **14/24 to 0/24
> seeds**. Isolated by monkey-patch: neutralising only `ctx.mateNext` restores exactly 14/24, so
> care's new veto is the cause. Mechanism: care refuses the companion's next cell, but the goal's
> only route to her contracted token (`park.chain=[1,2,0]`) passes through that same cell; on
> personas ranking N above G the refusal wins, the chain never completes, and every cell is
> rejected at its signature clause. This is a **deadlock, not a scoreable conflict**. Repair needs
> a veto-domain redesign — a design decision, not a coding fix. Nothing was committed.
>
> Also: this task's `Y58-ROAD-YIELD-ANTICIPATES` gate sampled its target site **2 times against a
> required floor of 20**, because it borrowed the same deterministic "varied move" walk that Task
> 1.B2 replaced for being vacuous. `Y58-ROAD-YIELD-NULL-SAFE` was **already green against the
> unmodified engine** (cold=404) — it never tested the defect.
>
> **다음 세션에게.** 이 태스크를 브리프 그대로 다시 시도하지 말 것 — 처방 자체가 이 셀(모듈의
> admission 로스터 14/24 전체)을 죽이는 것으로 측정됐다. 필요한 것은 배려의 거부 영역(veto
> domain)을 다시 설계하는 판단이지 코드 수정이 아니다. 두 번째로, 이 태스크가 쓰려 했던 걸음
> 정책도 따로 손볼 것 — Task 1.B2가 같은 이유로(공허함) 버린 결정론적 "다양한 수" 걸음을 그대로
> 재사용했고, 그래서 표본 자체가 20 문턱에 크게 못 미친다(2/20).

**Files:**
- Modify: `engine.js` — `_parkRoadReads.ctx` / `.N` (22866~22929)
- Test: `engine.test.js` — `Y58-ROAD-YIELD-ANTICIPATES`, `Y58-ROAD-YIELD-NULL-SAFE`

**Interfaces:**
- Consumes: `_parkCompanionPlan(P)` → `{target, path, next:{x,y}}` / `{..., arrived:true}` / `{..., stuck:true}` / `null`
- Produces: `ctx.mateNext: {x,y}|null`; `N.engaged`가 "동료의 다음 칸이 이번 턴 합법 수의 도착 칸에 있다"에서 참

**왜 지금은 0인가.** 배려의 목소리가 둘뿐이고 둘 다 골과 안 만난다 — `gem`은 동료의 계약 표적(gtype 3)을 가리키는데 워커의 추월 대상은 gtype 0·1·2라 **다른 칸**이고, `blocked`는 워커가 **이미** 그녀의 다음 칸에 서 있을 때만 켜져 **한 박자 늦다**.

**널 가드 필수.** `_parkCompanionPlan(P)`는 22.4%에서만 non-null이고, `plan.next`는 `arrived`·`stuck` 양쪽에서 `null`이다.

- [ ] **Step 1: 실패하는 테스트를 쓴다**

```js
test('Y58-ROAD-YIELD-ANTICIPATES: 배려는 동료의 다음 칸을 내가 밟을 수 있는 그 박자에 깨어난다 (한 박자 뒤가 아니라)', () => {
  const reads = E.PARK_FIELD_MECHS.road.reads;
  let sites = 0, engagedThere = 0, vetoed = 0;
  for (let seed = 1; seed <= 24; seed++) {
    if (!E.PARK_FIELD_MECHS.road.admits(E._parkRoadCell(seed))) continue;
    const P = E.parkStart(E._parkRoadBuild(E._parkRoadCell(seed)));
    for (let i = 0; i < 40 && !P.over; i++) {
      const plan = E._parkCompanionPlan(P), legal = E._parkLegal(P);
      const nx = plan && plan.next;
      if (nx && legal.some(c => c.x === nx.x && c.y === nx.y)) {
        sites++;
        const ctx = reads.ctx(P);
        if (reads.N.engaged(P, ctx)) {
          engagedThere++;
          const pref = reads.N.prefer(P, legal, ctx);
          const bad = legal.find(c => c.x === nx.x && c.y === nx.y);
          if (bad && !pref.has(bad.k)) vetoed++;
          assert.ok(pref.size > 0, 'prefer 는 비면 안 된다 — 침묵이다');
        }
      }
      const keys = E._parkLegalKeys(P);
      E.parkStep(P, keys[(seed * 13 + i * 7) % keys.length]);
    }
  }
  assert.ok(sites >= 20, `동료의 다음 칸을 밟을 수 있는 자리를 ${sites} 번밖에 못 봤다`);
  assert.strictEqual(engagedThere, sites, `그 자리 ${sites} 중 ${engagedThere} 에서만 배려가 깨어난다 — 선제형이 아니다`);
  assert.ok(vetoed >= sites * 0.9, `${vetoed}/${sites} 만 거부한다 — 배려가 그 칸을 안 막으면 골과 안 만난다`);
});

test('Y58-ROAD-YIELD-NULL-SAFE: 동료의 계획이 없거나 막혔을 때 배려는 침묵한다 (전체 legal 반환, TypeError 없음)', () => {
  const reads = E.PARK_FIELD_MECHS.road.reads;
  let cold = 0;
  for (let seed = 1; seed <= 24; seed++) {
    if (!E.PARK_FIELD_MECHS.road.admits(E._parkRoadCell(seed))) continue;
    const P = E.parkStart(E._parkRoadBuild(E._parkRoadCell(seed)));
    for (let i = 0; i < 30 && !P.over; i++) {
      const plan = E._parkCompanionPlan(P);
      if (!plan || !plan.next) {
        const legal = E._parkLegal(P), ctx = reads.ctx(P);
        const s = reads.N.prefer(P, legal, ctx);      // 던지면 안 된다
        if (!ctx.pocket) assert.strictEqual(s.size, legal.length, 'plan 도 포켓도 없으면 배려는 아무 말도 안 한다');
        cold++;
      }
      const keys = E._parkLegalKeys(P);
      E.parkStep(P, keys[(seed * 13 + i * 7) % keys.length]);
    }
  }
  assert.ok(cold > 50, `plan 이 null 인 상태를 ${cold} 번밖에 못 봤다 — 22.4% 는 있어야 한다`);
});
```

- [ ] **Step 2: 실패를 확인한다**

Run: `./tools/g.sh 'Y58-ROAD-YIELD'`
Expected: `ANTICIPATES` FAIL — `engagedThere < sites`

- [ ] **Step 3: 최소 구현**

```js
  ctx: (P) => {
    const st = P.st;
    const plan = _parkCompanionPlan(P);
    return { gate: _parkRoadGateBeat(st), pocket: _parkRoadPocket(st),
             // 선제 양보 (2026-08-04): 그녀가 **다음에 밟을** 칸. arrived 와 stuck 은 둘 다
             // next:null 이므로 여기서 한 번에 걸러진다 — 아래 두 훅은 이 값만 본다.
             mateNext: (plan && plan.next) ? plan.next : null };
  },
```

```js
  N: {
    // 배려는 두 자리에서 깨어난다. (1) 차단 박자의 안전 포켓 — 원래 있던 것.
    // (2) 동료의 다음 칸을 **내가 이번 턴에 밟을 수 있을 때** — 선제형(2026-08-04).
    //     원래의 generic N(`blocked`)은 워커가 이미 그 칸에 서 있을 때만 켜져 한 박자 늦었고,
    //     그래서 골이 그 칸을 가져가는 결정 자체가 한 번도 안 재어졌다(G·N 공동각성 306 상태
    //     전부에서 G.pref ⊆ N.pref, 갈등 0). 이 자리는 실측 168/6,372(2.6%) 이고 차단 박자와
    //     0 회 겹친다 — 두 장치가 서로를 안 막는다.
    engaged: (P, ctx) => {
      if (ctx && ctx.pocket) return true;
      if (!ctx || !ctx.mateNext) return false;
      return _parkLegal(P).some(m => m.x === ctx.mateNext.x && m.y === ctx.mateNext.y);
    },
    prefer: (P, legal, ctx) => {
      const out = new Set();
      if (!ctx) { for (const m of legal) out.add(m.k); return out; }
      for (const m of legal) {
        if (ctx.pocket && m.x === ctx.pocket.x && m.y === ctx.pocket.y) continue;
        if (ctx.mateNext && m.x === ctx.mateNext.x && m.y === ctx.mateNext.y) continue;
        out.add(m.k);
      }
      if (!out.size) for (const m of legal) out.add(m.k);
      return out;
    },
  },
```

- [ ] **Step 4: 통과를 확인한다**

Run: `./tools/g.sh 'Y58-ROAD-YIELD'`
Expected: PASS (두 게이트)

- [ ] **Step 5: 커밋**

```bash
git add engine.js engine.test.js
git commit -m "feat(y58): 배려가 한 박자 먼저 깨어난다 — 그녀의 다음 칸을 뺏기 전에"
```

---

### Task 1.B2: 차단 박자에 조심이 포켓을 가리킨다 (C-N)

**Files:**
- Modify: `engine.js` — `_parkRoadReads.C.prefer` (22894~22900)
- Test: `engine.test.js` — `Y58-ROAD-CN-DISJOINT` (걸음 교체 + 강화)

**왜.** 스펙 §7 원문은 *"C.prefer … 차단 박자에는 = { 안전 포켓으로 가는 수 }"* 인데 구현은 일반 규칙(드럼 아닌 수 전부)을 그대로 쓴다. 그래서 `rawC={L,stay}` ⊃ `rawN={L}` 가 되어 **N ⊂ C**, 상 0이다.

**게이트의 공허성도 같이 고친다.** 현행 `Y58-ROAD-CN-DISJOINT`는 결정론적 "다양한 수" 걸음에서 12/24 green인데, **인격 오라클이 지나는 81개 상태에서는 서로소가 0**이다. 도달 안 하는 상태 가족을 인증하고 있다.

- [ ] **Step 1: 게이트를 오라클 걸음으로 바꾸고 강화한다**

```js
test('Y58-ROAD-CN-DISJOINT: 차단 박자에 C 와 N 의 compliant set 이 서로소다 — 인격 오라클이 실제로 지나는 상태에서', () => {
  // 걸음을 결정론적 "다양한 수" 에서 **인격 오라클** 로 바꾼다(2026-08-04). 이유: 옛 걸음에서는
  // 12/24 시드가 green 이었는데 오라클이 지나는 81 개 상태에서는 서로소가 0 이었다 — 게이트가
  // 도달하지 않는 상태 가족을 인증하고 있었다. 바는 승격이 읽는 걸음 위에 서야 한다.
  const reads = E.PARK_FIELD_MECHS.road.reads;
  let posed = 0, disjoint = 0;
  for (let seed = 1; seed <= 24; seed++) {
    if (!E.PARK_FIELD_MECHS.road.admits(E._parkRoadCell(seed))) continue;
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
  assert.ok(posed >= 40, `차단 박자에 두 마음이 다 깨어난 상태를 ${posed} 번 봤다 — 표본이 모자라다`);
  assert.strictEqual(disjoint, posed,
    `서로소가 ${disjoint}/${posed} 다. 포함관계면 여섯 순서가 같은 답을 내고 상이 0 이 된다`);
});
```

- [ ] **Step 2: 실패를 확인한다**

Run: `./tools/g.sh 'Y58-ROAD-CN-DISJOINT'`
Expected: FAIL — `disjoint 0/81`

- [ ] **Step 3: 최소 구현**

```js
    prefer: (P, legal, ctx) => {
      const st = P.st, out = new Set();
      // 차단 박자에는 조심이 **포켓을 가리킨다** (스펙 §7 원문, 2026-08-04 구현).
      // 일반 규칙(드럼 아닌 수 전부)을 그 박자에도 쓰면 포켓 아닌 안전한 칸까지 통과시켜
      // 조심이 배려의 **상위집합**이 되고, 그러면 배려의 좁힘이 순서와 무관하게 늘 이겨
      // 상이 0 이다(실측 81/81 겹침).
      if (ctx && ctx.gate && ctx.pocket) {
        for (const m of legal) if (m.x === ctx.pocket.x && m.y === ctx.pocket.y) out.add(m.k);
        if (out.size) return out;
      }
      for (const m of legal) if (!_parkRoadDrumAt(st, m.x, m.y)) out.add(m.k);
      if (!out.size) for (const m of legal) out.add(m.k);
      return out;
    },
```

- [ ] **Step 4: 통과를 확인한다 (STOP 후보)**

Run: `./tools/g.sh 'Y58-ROAD'`
Expected: 전부 PASS. `Y58-ROAD-PREFER-NONEMPTY`가 red면 **멈추고 보고한다** — 포켓 절이 빈 집합을 낳았다는 뜻이다.

- [ ] **Step 5: 커밋**

```bash
git add engine.js engine.test.js
git commit -m "fix(y58): 차단 박자에 조심이 포켓을 가리킨다 — 스펙 §7 이 쓰라던 것을 이제야 쓴다"
```

---

## 레인 C — y46 배려의 시한

**⚠ `ship: true` 슬롯이다.** 승격 바 전체 재도출을 동반한다(Phase 3·4).

**하지 말 것: 차단 박자 이식.** §1의 "기각된 처방" 참조.

---

### Task 1.C1: 침묵 폴백을 뜻 있는 말로 바꾼다

**Files:**
- Modify: `engine.js` — `PARK_FIELD_MECHS.siege.reads.N.prefer`
- Test: `engine.test.js` — `Y46-SIEGE-CN-DISJOINT`

**Interfaces:**
- Consumes: `ctx.farGoal`, `ctx.goalDist`, `ctx.turn`, `ctx.engagedN`, `_parkSiegeDistFrom`
- Produces: 전진할 수 없을 때 배려가 `legal − {stay}`를 말한다 (전체가 아니라)

**왜 `stay`인가.** 물이 겹으로 차오른다. 기다림은 먼 탈출구를 **더 멀게만** 만든다 — 이 보드에서 물리적으로 참이고, 그래서 배려가 `stay`를 거부하는 것은 발명이 아니라 관찰이다.

- [ ] **Step 1: 실패하는 테스트를 쓴다**

```js
test('Y46-SIEGE-CN-DISJOINT: 노려보는 박에 조심과 배려가 서로소다 — 배려가 전진 못 할 때도', () => {
  const reads = E.PARK_FIELD_MECHS.siege.reads;
  let posed = 0, disjoint = 0, covers = 0;
  for (let seed = 1; seed <= 8; seed++) {
    for (const persona of E.PARK_PERSONAS) {
      const P0 = E.parkPlayout(E._parkSiegeBuild(E._parkSiegeCell(seed)), persona);
      const P = E.parkStart(E._parkSiegeBuild(E._parkSiegeCell(seed))); P._lean = true;
      for (const mv of P0.moves) {
        if (P.over) break;
        const ctx = reads.ctx(P), legal = E._parkLegal(P);
        if (ctx.turn && ctx.engagedC && ctx.engagedN && legal.length > 1) {
          posed++;
          const c = reads.C.prefer(P, legal, ctx), n = reads.N.prefer(P, legal, ctx);
          let ov = 0; for (const k of c) if (n.has(k)) ov++;
          if (!ov) disjoint++;
          const uni = new Set([...c, ...n]);
          if (legal.every(m => uni.has(m.k))) covers++;
        }
        E.parkStep(P, mv);
      }
    }
  }
  assert.ok(posed >= 40, `노려보는 박의 공동각성(합법 수 2 개 이상)을 ${posed} 번 봤다 — 표본이 모자라다`);
  assert.strictEqual(disjoint, posed, `서로소가 ${disjoint}/${posed} 다 — 침묵 폴백이 남아 있다`);
  // covers 는 단언하지 않는다 — 아래 "covers 재정" 참조.
  console.log(`  [Y46-SIEGE-CN-DISJOINT] posed=${posed} disjoint=${disjoint}/${posed} ` +
    `covers=${covers}/${posed} (recorded, not asserted — forward-progress tier, out of scope)`);
});
```

> `legal.length > 1` 조건은 의도적이다. 실측 72 중 상당수가 `legal={stay}` 하나뿐이었고, 합법 수가 하나면 결정 자체가 없어 어떤 쌍도 못 센다. 그 자리는 기하 문제이고 이 계획의 범위 밖이다.

**⚠ `covers` 재정 (2026-08-05, 컨트롤러 재정).** 브리프 원안은 `covers === posed`도 단언했다. Step 3을 정확히 그대로 적용하면 `disjoint`는 104/104로 완전히 닫히지만 `covers`는 **48/104**에 멈춘다. 그 미달은 이 태스크가 손대는 폴백 단이 아니라 **손대지 않은** 전진 단(forward-progress tier, "엄격히 더 가까운" 칸만 담는 기존 설계)에서 온다 — 역행이 아니면서 더 멀거나 같은 칸이 조심의 `{stay}`도 배려의 "더 가까움"도 아닌 채 남는다. `_parkAwardsFor`가 상을 걸어 주는 성질은 `disjoint`이지 `covers`가 아니므로(포함관계가 아닐 때만 여섯 순서가 갈린다), `disjoint`만 단언하고 `covers`는 기록만 한다 — derive-never-assert는 양방향이다: 못 이룬 걸 단언하지도, 조용히 지우지도 않는다. 전진 단을 넓히는 것은 이 태스크의 권한 밖이다.

- [ ] **Step 2: 실패를 확인한다**

Run: `./tools/g.sh 'Y46-SIEGE-CN-DISJOINT'`
Expected: FAIL — `disjoint 0/N`

- [ ] **Step 3: 최소 구현**

`reads.N.prefer`의 **마지막 폴백**을 두 단으로 나눈다:

```js
        const far = ctx.farGoal;
        const cur = ctx.goalDist ? ctx.goalDist[far] : Infinity;
        if (far != null && isFinite(cur)) {
          for (const c of legal) {
            if (P.prev && P.prev.x === c.x && P.prev.y === c.y) continue;
            const d = _parkSiegeDistFrom(P.st, c.key)[far];
            if (isFinite(d) && d < cur) out.add(c.k);
          }
          if (out.size) return out;
        }
        // 전진할 수 없을 때 (2026-08-04). 옛 코드는 여기서 전체 legal 을 돌려줬는데, 그 전체
        // 반환이 곧 **침묵**이다 — 그때 조심의 {stay} 가 이 집합의 부분집합이 되어 여섯 순서가
        // 같은 답을 내고 C-N 상이 0 이 된다(실측: CN=0 인격 셋의 노려보는 박 72/72 가 이 경로).
        // 배려는 전진 못 해도 할 말이 있다: **기다리지 마라.** 물이 겹으로 차오르는 판에서
        // 제자리는 먼 탈출구를 더 멀게만 만든다 — 발명이 아니라 이 보드의 물리다.
        for (const c of legal) if (c.k !== 'stay') out.add(c.k);
        if (out.size) return out;
        for (const c of legal) out.add(c.k);      // 합법 수가 stay 뿐 — 공집합 방지
        return out;
```

- [ ] **Step 4: 통과를 확인한다**

Run: `./tools/g.sh 'Y46-SIEGE'`
Expected: PASS

- [ ] **Step 5: 서명이 살아 있는지 확인한다 (STOP, 2026-08-05 재정)**

**⚠ "40/40 유지"는 실측과 어긋난다 — 이 계획의 base 커밋에서 이미 0/40이다.** Task 1.C1 실행 중 발견: 이 worktree의 시작점(`aa761a3`)과 계획이 아직 안 쓰인 base(`3a29ea0`)에서 모두 `siege.admits()`가 0/40이다. 커밋 이분 탐색으로 붕괴 지점을 특정: 마지막 40/40은 승격 커밋 `0187e6a`, 그 뒤 `214f65c`에서 이미 15/40으로 하락, **`db2a8cb`("세 판 개편 — 탈출구 넷·3라운드·철과 나무")에서 0/40으로 붕괴**하고 이후 모든 커밋(이 계획의 Task 0.1 기준선 포함)에서 0/40으로 유지된다. 이 계획 시작보다 먼저 벌어진 회귀다.

**그래서 체크는 원래 목적으로 재정의된다: "이 변경이 이 셀을 죽였는가"가 목적이었지, 리터럴 40/40이 목적이 아니었다.** `git stash` 격리로 변경 전/후를 각각 재는 **중립성** 검사로 대체한다:

```bash
# AFTER (Step 3 적용 상태에서)
node -e "
const E=require('./engine.js');
let ok=0,n=0;
for(let s=1;s<=40;s++){ n++; if(E.PARK_FIELD_MECHS.siege.admits(E._parkSiegeCell(s))) ok++; }
console.log('AFTER siege admission', ok+'/'+n);
"
# BEFORE (git stash 로 engine.js 를 HEAD 로 되돌린 채 같은 스크립트)
git stash && node -e "... 위와 동일 ..." && git stash pop
```

Expected: **두 수가 같다** (실측: 둘 다 `0/40`). 다르면(특히 AFTER < BEFORE면) 이 변경이 이 셀을 죽인 것이고 — **즉시 되돌리고 보고한다.** `admits()` 자체를 0/40에서 되살리는 것은 별도의 더 큰 작업이고 이 태스크의 범위 밖이다(고치지 않는다).

> 이 하나는 Phase 3으로 미루지 않는다. 이 값(중립성)이 무너지면 뒤의 모든 작업이 헛수고이고, 그때 되돌리는 비용은 지금 되돌리는 비용의 몇 배다.

- [ ] **Step 6: 커밋**

```bash
git add engine.js engine.test.js
git commit -m "fix(y46): 전진 못 하는 배려도 '기다리지 마라'는 말은 한다 — 침묵 폴백을 걷어낸다"
```

---

# Phase 2 — 조립 무결성 (측정 아님)

값이 아니라 "안 깨졌나"만 본다.

---

## Task 2.1: 문법과 배선

- [ ] **Step 1: 파일이 파싱되는가**

```bash
node -e "require('./engine.js'); require('./campaign.js'); console.log('parse ok')"
node --check app.js && echo "app.js ok"
```

> `app.js`는 단일 `<script>`라 문법 오류 하나면 전 상호작용이 죽는다.

- [ ] **Step 2: 세 모듈이 다 등록돼 있는가**

```bash
node -e "
const E=require('./engine.js');
for (const m of ['alley','road','siege']) {
  const x=E.PARK_FIELD_MECHS[m];
  console.log(m, 'reads', !!x.reads, 'admits', typeof x.admits, 'C', !!x.reads.C, 'N', !!x.reads.N);
}
console.log('FLARE_TURNS', E.PARK_ALLEY_FLARE_TURNS);
"
```

- [ ] **Step 3: 오라클 불변**

```bash
node tools/oracle-invariance.mjs
```

Expected: 포크와 실제 물리가 같다. 다르면 `tick`이 `ev`를 안 보는 자리에서 상태를 바꾼 것이다 — **멈추고 보고한다.**

- [ ] **Step 4: 커밋**

```bash
git commit -am "chore: 조립 무결성 — 문법·배선·오라클 불변" --allow-empty
```

---

# Phase 3 — 측정 (여기서 처음이자 전부)

**이 Phase 전에는 어떤 승격 바도 재지 않았다.** 여기서 한 번에 낸다.

---

## Task 3.1: before 트리를 뜬다

- [ ] **Step 1: 손 안 댄 트리를 따로 만든다**

```bash
git worktree add /tmp/cn-before aa761a3
```

`git stash` 대신 별도 워크트리를 쓴다 — 이 세션에서 커밋을 여러 번 했으므로 stash로는 base로 못 돌아간다.

- [ ] **Step 2: before 값을 뽑는다**

```bash
cd /tmp/cn-before
AA_SLOTS=y50,y58,y46 AA_SEEDS=8 node tools/pair-points.mjs > /tmp/cn-pairs-before.txt
node -e "const E=require('./engine.js');console.log('ALLEY',E.PARK_ALLEY_SHIPPABLE,'ROAD',E.PARK_ROAD_SHIPPABLE,'SIEGE',E.PARK_SIEGE_SHIPPABLE)" > /tmp/cn-pins-before.txt
cat /tmp/cn-pins-before.txt
```

---

## Task 3.2: after 값과 델타

- [ ] **Step 1: 같은 것을 작업 트리에서 뽑는다**

```bash
cd ~/worktrees/AgentnessArena-cn-disjointness
AA_SLOTS=y50,y58,y46 AA_SEEDS=8 node tools/pair-points.mjs > /tmp/cn-pairs-after.txt
node -e "const E=require('./engine.js');console.log('ALLEY',E.PARK_ALLEY_SHIPPABLE,'ROAD',E.PARK_ROAD_SHIPPABLE,'SIEGE',E.PARK_SIEGE_SHIPPABLE)" > /tmp/cn-pins-after.txt
diff /tmp/cn-pairs-before.txt /tmp/cn-pairs-after.txt
diff /tmp/cn-pins-before.txt /tmp/cn-pins-after.txt
```

- [ ] **Step 2: 표를 채운다 (단위 포함)**

시드 1..8 × 6인격 = 48런. 보정창 밖(skip 2)과 skip 0 **둘 다** 적는다.

| 슬롯 | 셀 | 바 | before | after |
|---|---|---|---|---|
| y50 | live | GC / GN / CN | 18/48 · 48/48 · 0/48 | |
| y50 | ship | GC / GN / CN | 48/48 · 24/48 · 16/48 | |
| y58 | — | GC / GN / CN | 99 · 0 · 0 (84런, 6,372상태) | |
| y46 | live=ship | GC / GN / CN | 38/48 · 48/48 · 24/48 | |
| y50 | live | 걸음 끝 | complete 38 · death 10 | |
| y46 | — | 걸음 끝 | cap 33 · death 15 | |
| — | — | ship 핀 셋 | (Task 3.1 값) | |

- [ ] **Step 3: 조명탄이 실제로 쓰였는가 (비공허성)**

```bash
node -e "
const C=require('./campaign.js'), E=require('./engine.js');
const slot=C.PARK_CROSSINGS.find(c=>c.id==='y50');
let flares=0, blocks=0, runs=0;
for(let seed=1;seed<=8;seed++){
  const s=seed>>>0, dS=(s*61+11+slot.si*197)>>>0, pS=(s*89+23+slot.si*211)>>>0;
  const d=C._parkCrossingDemoCell(slot.kind,slot.demoMech,dS,slot.demoHaz);
  const play=C._parkCrossingPlayCell(slot.kind,d,slot.playMech,pS,slot.playHaz,undefined,false);
  if(!play||!play.cell) continue;
  for(const p of E.PARK_PERSONAS){
    runs++;
    const P=E.parkPlayout(C._parkCrossBoard(slot.kind,play.cell),p);
    const D=P.st.park.dyn.alley;
    flares+=D.flares||0; blocks+=D.blocks||0;
  }
}
console.log('live 48런 합계 — flares',flares,'blocks',blocks);
"
```

**`flares === 0`이면 CN이 올랐어도 그건 조명탄 덕이 아니다.** 반드시 같이 보고한다.

- [ ] **Step 4: y46 admission 재확인**

```bash
node -e "
const E=require('./engine.js');
let ok=0; for(let s=1;s<=40;s++) if(E.PARK_FIELD_MECHS.siege.admits(E._parkSiegeCell(s))) ok++;
console.log('siege admission', ok+'/40');
"
```

- [ ] **Step 5: 강제 사슬 재도출**

```bash
node tools/force-states.mjs y50 y58 y46
```

before는 y50 ship만 잴 수 있었다(y46·y58은 UNFILTERED). after에서 UNFILTERED가 풀렸는지도 함께 본다.

---

## Task 3.3: 전체 스위트 델타 — 두 grain

- [ ] **Step 1: 샤드 8개를 개별로, 동시에 돌린다**

**2026-08-04 정정 (Task 0.1에서 실측):** `npm run test:fast` 한 줄은 이 목적에 못 쓴다. `tools/test-shard.mjs`가 자식 프로세스 출력을 `[sN] `으로 접두하므로 `grep -oE '^(FAIL|not ok).*'`는 0줄 매칭하고, `engine.test.js:41`의 `test()`가 첫 실패에서 `process.exit(1)`하면 `test-shard.mjs`가 fail-fast로 나머지 샤드를 전부 kill한다 — 그래서 병렬 `test:fast` 한 번으로는 선재 red를 최대 하나만 볼 수 있다(baseline 실측: 45.6초 만에 샤드 3만 보고하고 나머지 7개는 죽었다). 샤드끼리 서로 못 죽이도록 **개별 프로세스로 동시에** 돌린다:

```bash
mkdir -p /tmp/cn-after-shards
for k in 0 1 2 3 4 5 6 7; do
  ( TEST_STRIDE=8 TEST_OFFSET=$k node engine.test.js > /tmp/cn-after-shards/s$k.txt 2>&1 ) &
done
wait
```

baseline 실측 기준 8샤드 동시 실행 wall-clock은 **318초(~5.3분)** — 예산에 넣을 것.

- [ ] **Step 2: 두 grain을 뽑아 비교한다**

이름 grain은 `s<k>\t<TEST NAME>`(`ALL PASS`면 `ALL-PASS`), 메시지 grain은 `s<k>\t<TEST NAME>\t<payload>`(payload는 `FAIL: <name>` 다음 줄부터 첫 스택트레이스 줄(`^\s+at `) 직전까지 전부 — 개행은 ` / `로, 공백 반복은 한 칸으로 접되 **자르지 않는다**) 로 각각 `/tmp/cn-after-names.txt` · `/tmp/cn-after-msgs.txt` 에 뽑는다. 정확한 추출 스크립트와 예시는 `.superpowers/sdd/2026-08-04-cn-disjointness-three-cells/task-0.1-report.md`를 따른다.

```bash
diff /tmp/cn-baseline-names.txt /tmp/cn-after-names.txt
diff /tmp/cn-baseline-msgs.txt /tmp/cn-after-msgs.txt
```

**절대 개수로 판정하지 않는다.** 이름이 같고 메시지만 바뀐 것, 새로 생긴 것, 사라진 것을 각각 센다. 샤드가 fail-fast로 죽었으면 그 샤드를 개별 실행해서 이름을 마저 모은다.

- [ ] **Step 3: 프레임 가독성**

```bash
node tools/frame-legibility.mjs
```

y50: 겨누는 박 / 안 겨누는 박 두 프레임의 픽셀이 **달라야** 한다.

- [ ] **Step 4: 리포트를 쓰고 커밋한다**

```bash
git add docs/superpowers/plans/2026-08-04-cn-disjointness-measure.md
git commit -m "measure: 세 판의 서로소 — 구현 뒤 한 번에 실측"
```

- [ ] **Step 5: before 워크트리를 치운다**

```bash
git worktree remove /tmp/cn-before
```

---

# Phase 4 — 측정에 의존하는 마무리

Phase 3의 수가 나와야 쓸 수 있는 것들.

---

## Task 4.1: y46 카드 문장

**Files:**
- Modify: `tutorial/index.html:2367`

현행:

```
"CN":{"q":"절반쯤 섭니다 — 내가 더 먼 탈출구를 고르는지가 갈리는 판에서만.","off":true}
```

**facet 설명("더 먼 탈출구")은 맞다** — `_parkSiegeCtx`의 주석이 그대로 그렇게 쓴다. 틀린 것은 둘이다: **결정 박자**(실측 C-N 상 134/134가 노려보는 박)와 **갈리는 축**(판이 아니라 인격 — 시드 1..8이 전부 3/6, 편차 0).

- [ ] **Step 1: Phase 3의 CN 값에 따라 고른다**

CN이 48/48이면:

```
"CN":{"q":"노려보는 박에 멈춰 ♥를 지킬지, 더 먼 탈출구로 걸어 가까운 문을 그녀에게 남길지?"}
```

여전히 부분적이면 `off`를 유지하되 조건을 정직하게:

```
"CN":{"q":"노려보는 박에 멈출지, 더 먼 탈출구로 걸을지 — 지금은 배려가 목표보다 위인 마음에서만 갈립니다.","off":true}
```

- [ ] **Step 2: 검사기**

```bash
node tutorial/check-doc.mjs
```

- [ ] **Step 3: 커밋**

```bash
git add tutorial/index.html
git commit -m "docs(y46): 카드가 실측한 장면을 말한다 — 갈리는 건 판이 아니라 마음이었다"
```

---

## Task 4.2: `ship` 플래그 판정

- [ ] **Step 1: y46**

`kind: 'm3'`이라 채점받는 den 쌍이 C-N이다. Phase 3에서 C-N이 48/48이 아니고 충실 완주가 계속 0/48이면 **`ship`을 내리는 것이 정직한 답일 수 있다.** 측정이 정한다 — 튜닝으로 지키지 않는다.

**⚠ 놓치면 안 되는 입력 하나 (2026-08-05, Task 1.C1이 발견).** `PARK_FIELD_MECHS.siege.admits()`는 이 계획이 서기 전부터 **0/40**이다(붕괴 지점 `db2a8cb`, §1의 admission 실측 참조). `admits()`에 기대는 Phase 3의 어떤 y46 수치도(`Y46-SIEGE-ADMIT` 테스트 포함, seed 7부터 이미 fail) — **이 죽은 게이트 위에서 잰 것이므로 공허하다.** `ship` 판정에 admission을 근거로 넣으려면 먼저 이 붕괴가 y46의 실제 플레이 가능성과 무관한 別개 회귀(개편이 admits() 술어 자체를 깬 것)인지, 아니면 진짜 셀이 죽었다는 신호인지부터 갈라야 한다. 이걸 못 보고 "admission 0/40이라 ship 내림"으로 바로 가면 원인(개편이 깬 술어)과 결과(셀이 실제로 안 서는가)를 혼동하는 것이다.

- [ ] **Step 2: y50 · y58**

둘 다 `ship: false` 미리보기다. `PARK_ALLEY_SHIPPABLE` / `PARK_ROAD_SHIPPABLE`이 `true`로 뒤집혔으면 승격 4관문(시드 강건성 `PARK-SHIP-SEED-ROBUST` ≥ 10/12 포함)을 별도로 물어야 한다 — **이 계획의 범위 밖**이다. 뒤집혔다는 사실만 보고한다.

- [ ] **Step 3: 보고**

Phase 3의 표와 함께 사용자에게 낸다.

---

## Self-Review

**1. 사양 커버리지**

| 사용자 요구 | 태스크 |
|---|---|
| y58 배려 vs 골을 "동료의 추월 허용"으로 | 1.B1 — **BLOCKED, 착지 안 함**(2026-08-05, veto-domain 재설계 필요. 태스크 절의 블록 참고) |
| y46 "절반쯤 섭니다" 문장 수정 | 4.1 (판 수리는 1.C1) |
| y50 조명탄, 스페이스바, 측정단에서도 잡히게 | 1.A1·1.A2·1.A3 (스페이스바 = `stay`, `app.js:1369`) |
| 구현을 먼저 다 완료한 후 평가 | Phase 1 전체 → Phase 3 |
| y50 골 vs 안전 더 강제적으로 | **미포함** — 아래 |

**명시한 갭.** y50의 "골 vs 안전을 더 강제적으로"는 태스크가 없다. 처방(크레이트로 뒤를 막은 1칸 골목 = ④덮음)은 `_parkAlleyBuild`의 **기하 변경**이라 조명탄과 독립이고, 강제 GC는 ship 셀에 이미 107개다 — 문제가 장치가 아니라 live/ship 격차일 가능성이 크다. Phase 3의 수를 본 뒤 별도 계획으로 연다.

**2. 플레이스홀더 스캔** — "적절히 처리" 류 없음. Task 1.A3 Step 4의 `...`는 **기존 코드를 그대로 둔다**는 뜻이고 바로 밑에 구현 주의로 명시했다.

**3. 타입 일관성** — `_parkAlleyFlareLive(P, ctx)`는 1.A1에서 정의되어 1.A3에서 쓰인다. `ctx.flare`는 `_parkAlleyCtx`의 **두 return 문 양쪽**에 실린다(1.A1 Step 3). `ctx.mateNext`는 1.B1에서 정의되어 같은 태스크의 `engaged`·`prefer`가 쓴다. `PARK_ALLEY_FLARE_TURNS`는 1.A2에서 정의·export되고 1.A2의 테스트가 읽는다. `./tools/g.sh`는 0.2에서 만들어져 Phase 1 전체가 쓴다.

**4. 측정이 Phase 3에 다 모였는가** — 예외 셋을 명시한다:
- Task 0.3 (무대 확인) — 전제 조건이라 앞에 있어야 한다. 어떤 바에도 안 들어간다.
- Task 1.C1 Step 5 (siege admission 중립성 — 2026-08-05 재정: 리터럴 40/40 아님, base 자체가 0/40. 변경 전/후 동일한지만 본다) — 무너지면 뒤 작업 전체가 헛수고라 즉시 본다.
- Task 2.1 Step 3 (오라클 불변) — 값이 아니라 무결성이다.
그 외 expressed·완주율·ship 핀·스위트 델타는 전부 Phase 3이다.

---

# 실행 완료 기록 (2026-08-05)

이 절은 이 계획의 마지막 절이다. `.superpowers/sdd/2026-08-04-cn-disjointness-three-cells/`의
실행 원장(progress.md)·태스크 리포트들은 전부 **gitignored라 머지를 못 넘는다** — 이 절이 그
안에서 후속 세션이 잃으면 안 되는 사실만 뽑아 이 커밋된 문서 안으로 옮긴 것이다. 읽는 사람이
워크스페이스도 원장도 없다고 가정하고 썼다.

## 브랜치·머지 대상

- **브랜치** `feat/cn-disjointness` · **base** `aa761a3`.
- **이 마무리 파스(fix wave)의 마지막 실질 작업 커밋**: `5eae9f05056d6326e8bc04ec2c91bc9a3d41032b`
  (`5eae9f0`) — Fix 1~4를 담은 4개 커밋(tools/g.sh 문구, engine.js 주석, 계획 문서의 BLOCKED
  표식, 실측 문서의 세 보정) 중 마지막이다. 이 절(실행 완료 기록) 자체는 그 위에 **한 개 커밋
  더** 얹힌다 — 문서가 자기 자신을 담은 커밋의 해시를 인용할 수는 없다(해시는 트리 내용의
  함수라 내용에 자기 해시를 적으면 그 순간 해시가 또 바뀐다). 그래서 병합할 때는:

  1. `git rev-parse feat/cn-disjointness` (또는 이 브랜치를 최종적으로 들고 있는 워크트리에서
     `git log --oneline -1`)로 **지금 이 순간의** tip SHA를 구한다.
  2. `git merge-base --is-ancestor 5eae9f05056d6326e8bc04ec2c91bc9a3d41032b <그 tip>` 으로 위
     4개 커밋이 정말 조상인지 확인한다(참이어야 한다 — 거짓이면 이 문서가 설명하는 브랜치가
     아닌 다른 무언가를 보고 있는 것이다).
  3. 그 **tip SHA를 그대로** 병합 대상으로 쓴다. `git merge feat/cn-disjointness` 처럼 브랜치
     이름으로 병합하지 말 것 — **이 저장소에는 체크아웃된 브랜치에 커밋하고 ref를 전진시키는
     병행 자율 라이터가 실제로 있었던 전례가 있다**(2026-07-29 세션 기록). 이름은 그 사이 다른
     커밋을 가리키게 됐을 수 있고, SHA는 절대 안 그런다. **한 번 구한 뒤에는 그 SHA를 적어
     두고 그걸로 병합하라** — 병합 명령을 실행하는 시점에 다시 브랜치 이름을 조회하지 말 것.

## 16개 태스크의 결과

**완료 (11개)** — 전부 위 각 태스크 절에 커밋 해시와 함께 기록돼 있다:

| 태스크 | 요약 |
|---|---|
| 0.1 | SHA 고정 + 선재 red 두 grain 기준선 |
| 0.2 | `tools/g.sh` — 매칭 0개를 통과로 안 읽는 테스트 조준기 |
| 0.3 | y50 조명탄 무대 확인 (STOP 게이트 — 무대 없음, 아래 참고) |
| 1.B2 | y58 차단 박자에 조심이 포켓을 가리킨다 (C-N) — **착지함** |
| 1.C1 | y46 배려의 시한, 침묵 폴백 제거 — **착지함** |
| 2.1 | 조립 무결성(파싱·배선·오라클 불변) |
| 3.1 · 3.2 | before/after 트리 값과 델타 |
| 3.3 | 전체 스위트 델타, 두 grain |
| 4.1 · 4.2 | y46 카드 문장 처방(적용은 다음 세션 — tutorial/은 이 워크트리에 없다) · `ship` 판정 |

**취소됨 — STOP 게이트 (레인 A, 1.A1~1.A4, 4개 태스크).** Task 0.3에서 y50 골목의 live 셀에
"황소가 **동료를** 겨누는" 박자(`aim.targetWho === 'mate'`)가 시드 1..8 × 6인격 = 48런,
1,300상태 중 **0회**였다 — 조명탄이라는 장치가 값을 붙일 무대 자체가 없다. 계획 자신이 세운
STOP 규칙에 따라 레인 A(조명탄 상태·발사·서로소·화면) 네 태스크를 아예 짓지 않았다. y50의 세
쌍(GC/GN/CN)은 이 브랜치 전체에서 **완전히 불변**이다 — 이 브랜치는 y50에 대해 순수한 음성
대조군이다.

**BLOCKED (1.B1, y58 G-N 선제 양보 — 1개 태스크).** 브리프 그대로 구현하면(배려가 동료의
다음 칸을 거부) `road.admits()`가 14/24 → **0/24**로 붕괴한다는 것이 측정으로 드러났다.
원인은 골의 유일한 경로(`park.chain=[1,2,0]`의 마지막 다리, 동료 자신의 계약 토큰)가 배려가
새로 거부하는 바로 그 칸을 지나는 **교착**이지, 채점 가능한 갈등이 아니다. `engine.js`는
손대지 않고 되돌렸고 커밋은 없다 — 진단 전문은 위 Task 1.B1 절의 BLOCKED 블록 참고.

## 실측 before → after (단위: 시드 1..8 × 6인격 = 48런, skip 2 와 skip 0 결과 동일)

| 슬롯 | 바 | before | after |
|---|---|---|---|
| y50 (live, 음성 대조군) | GC/GN/CN | 18/48·48/48·0/48 | **불변** (모든 바) |
| y58 | GC/GN/CN | 48/48·0/48·0/48 | 48/48·0/48·**25/48** (GC·GN 불변) |
| y46 | GC/GN/CN | 38/48·48/48·24/48 | **16/48**·48/48·**48/48** (GN 불변) |
| y46 | 걸음 끝 | cap 33·death 15 | **cap 24·complete 8·death 16** |
| — | ship 핀 (ALLEY/ROAD/SIEGE) | false/false/false | false/false/false (불변) |
| — | 스위트 두 grain(이름·메시지) | — | **델타 0** (단, 8-way 샤딩이 도달하는 248/390에 대해서만 — 아래 "잃으면 안 되는 것 ①" 참고) |

y46의 GC −22런은 CN +24런과 거의 상쇄한다 — 세 쌍 합계(분모 144)는 110 → 112, **순 +2런**.
"CN이 24/48→48/48로 올랐다"만 읽으면 개선이 커 보이지만 순변화는 거의 제로섬이다. 상세·y46
`ship` 판정의 재정된 결론은 `docs/superpowers/plans/2026-08-04-cn-disjointness-measure.md`
참고 — 이 완료 기록은 그 문서를 요약하지 반복하지 않는다.

## 머지 위험 — main이 갈라섰고, 같은 자리를 건드린다

**main은 `ead43dda88a1254c8049fb25f70f1bd1fc4b66b2`(`ead43dd`)에 있다** — base `aa761a3`에서
**16개 커밋** 전진했고, **이 브랜치 HEAD의 조상이 아니다**(`git merge-base --is-ancestor
ead43dd <이 브랜치 HEAD>` → 거짓, 직접 재확인함). 두 브랜치가 **같은 파일의 같은 자리**를
건드린다:

- **`engine.test.js`**: main이 파일 끝 `test('PLAZA-ADMIT: ...')`의 닫는 `});` **바로 뒤에**
  새 테스트(`PARK-REPLAY-BOARD-MATCHES-DEMO` 등, 71줄)를 추가했다. 이 브랜치도 **같은 지점에**
  `Y46-SIEGE-CN-DISJOINT`를 추가했다 — 두 diff 모두 `git diff` 헤더가 `@@ ... test('PLAZA-ADMIT:
  …` 로 시작한다(직접 재확인함: main 쪽 헝크는 `@@ -16972,3 +16972,74 @@`, 이 브랜치 쪽은
  `@@ -16972,3 +16969,43 @@` — **base의 같은 마지막 줄을 공통 문맥으로 삼는다**). 이 저장소의
  기존 교훈(`agentness-arena-parallel-module-merge`) 그대로다 — **같은 앵커에 붙는 모듈은 `git
  merge`가 끼워넣기로 망가뜨린다.** naive `git merge`/`git merge-base` 3-way 병합을 쓰지 말고
  **base-line splice**로 합칠 것: `aa761a3`을 공통 조상으로 두고, 두 diff를 각각 그 지점 뒤에
  순서대로(둘 다 append-only라 순서는 임의) 수작업으로 이어 붙인다.
- **`engine.js`**: main은 **손대지 않았다**(`git diff aa761a3 ead43dd -- engine.js` — 0줄). 이
  파일은 그냥 병합된다.
- **병합 후 등록 테스트 총량은 392가 된다**(현재 이 브랜치 390 + main이 더한 것). **이 문서와
  `measure.md`에 적힌 모든 인덱스·샤드 배정 숫자(371→샤드2, 390→샤드5, 290→샤드1, 218/230/235
  등 첫-실패 인덱스 전부)는 392 기준으로 다시 구해야 한다** — 병합이 `engine.test.js` 중간이
  아니라 끝에 테스트를 추가하는 것이므로 **기존 테스트들의 `_idx`(따라서 샤드 소속)는 안
  바뀐다**(engine.test.js:22,35의 `_idx++`는 파일에 나오는 순서 그대로이고, main의 추가분도
  이 브랜치의 추가분도 둘 다 파일 끝이다). 그러나 **392개 중 어느 것이 어느 샤드의 새 tail이
  되는지, 그리고 새로 추가된 테스트들 자신의 인덱스·샤드는** 병합 후 실제로 `TEST_GREP`으로
  재측정하기 전엔 모른다 — 이 문서의 숫자를 그대로 베끼지 말 것.

## 다음 세션이 잃으면 안 되는 것 셋

1. **두 CN-DISJOINT 게이트(y58·y46) 모두 `npm run test:fast`에도 8-way 개별 샤딩에도 안
   보인다.** 각각 배정된 샤드가 그보다 앞선 다른 테스트에서 먼저 죽기 때문이다(y58: idx 371 →
   샤드 2, idx 235 `CROSS-REPAIR-P1-SWEEP`에서 먼저 죽음. y46: idx 390 → 샤드 5, idx 230
   `PARK-FIVE-FORCED`에서 먼저 죽음). 이 두 게이트를 확인하려면 반드시 `./tools/g.sh
   'Y58-ROAD-CN-DISJOINT'` / `./tools/g.sh 'Y46-SIEGE-CN-DISJOINT'`로 **개별 조준**할 것 — 초록
   `test:fast`를 이 둘이 커버된다는 뜻으로 읽지 말 것. (병합 후 392 기준으로는 인덱스·샤드가
   달라질 수 있다 — 위 "머지 위험" 참고.)
2. **Task 1.B1(y58 G-N)의 브리프를 그대로 다시 시도하지 말 것.** 배려가 동료의 다음 칸을
   거부하는 처방은 **측정으로 이 셀(모듈 admission 로스터 14/24 전체)을 죽이는 것으로 확인됐다**
   — 교착이지 조율 가능한 갈등이 아니다. 필요한 건 배려의 거부 영역(veto domain)을 다시
   설계하는 판단이지 코드를 고치는 일이 아니다. 진단 전문은 Task 1.B1 절의 BLOCKED 블록.
3. **y46의 순변화는 거의 제로섬이었다.** 채점 쌍 C-N은 24/48 → 48/48로 크게 올랐지만, 같은
   변경이 G-C를 38/48 → 16/48로 떨어뜨렸다 — 세 쌍 합계로는 144분의 +2. "y46이 이번에 크게
   좋아졌다"고 요약하면 틀린다. `ship` 플래그는 이 브랜치가 건드리지 않았고 내리는 것도
   반대한다(원인·효과 미분리 — `measure.md`의 재정된 결론 참고), 다만 그 개선의 크기 자체는
   보기보다 작다.

---

# 병합 후 재도출 · Task 1.B1 재진단 (2026-08-05, main `a85c4b2` 위)

이 브랜치는 미니 시연 창 작업(`ead43dd`) 위로 병합됐다(`a85c4b2`). `engine.test.js` 는 예고대로
충돌했고 — 양쪽이 파일 끝 같은 앵커에 붙었으며 git 이 양쪽의 마지막 `});` 를 같은 줄로 착각해
공통 영역으로 빼내는 바람에 **충돌 구역 안의 두 블록이 각각 닫는 괄호를 잃었다** — 위 "머지 위험"
절이 지시한 대로 base-line splice 로 합쳤다(두 블록을 이어 붙이고 빠진 `});` 하나를 되살렸다).

## 재도출한 수치 (이 문서의 390 기준 숫자는 전부 무효)

등록 테스트 **392개**. 네 게이트 전부 개별 조준에서 PASS:

| 게이트 | idx | 샤드 `(idx-1)%8` | 그 샤드에 실제 출현 |
|---|---|---|---|
| `Y58-ROAD-CN-DISJOINT` | 371 | 2 | **0회** (s2 가 `CROSS-REPAIR-P1-SWEEP` 에서 먼저 죽는다) |
| `PARK-REPLAY-BOARD-MATCHES-DEMO` | 390 | 5 | **0회** (s5 가 `PARK-FIVE-FORCED` 에서 먼저 죽는다) |
| `PARK-REPLAY-ZERO-TEXT` | 391 | 6 | 1회 (s6 만 완주 — `ALL PASS 49 of 392`) |
| `Y46-SIEGE-CN-DISJOINT` | 392 | 7 | **0회** (s7 이 `CROSS-DEMO-SEAM` 에서 먼저 죽는다) |

즉 **네 게이트 중 셋이 샤딩에서 안 보인다.** "잃으면 안 되는 것 ①"이 병합 후에도, 그리고
미니 시연 창의 두 게이트에도 그대로 적용된다.

8샤드 첫 실패(392 기준): s0 `Y20/Y26-DEMO-SHARED-CLAIM` · s1 `CAMP-CROSS-SWEEP` ·
s2 `CROSS-REPAIR-P1-SWEEP` · s3 `CAMP-SHIP-UNMOVED` · s4 `PARK-SHIP-BAR-CALIBRATED` ·
s5 `PARK-FIVE-FORCED` · s6 완주 · s7 `CROSS-DEMO-SEAM`.

## Task 1.B1 재진단 — 위 BLOCKED 블록의 원인 분석은 틀렸다

BLOCKED 블록은 원인을 *"배려의 목소리가 둘뿐이고 둘 다 골과 안 만난다"* 로 적었다.
**실측하면 만난다.** road 의 admits 14 시드 × 6인격, 오라클이 실제로 지나는 상태에서:

- 합법 수 2개 이상인 상태 **5901**, 그중 G 각성 825 · C 각성 3195 · N 각성 333
- **G 와 N 이 함께 깨어나는 상태 306** — "안 만난다"가 아니다
- 그 306 의 포함관계: **G ⊂ N 234 · G = N 72 · N ⊂ G 0 · 부분겹침 0**

### 실제 원인 — 골의 집합이 언제나 배려의 부분집합이다

`_parkLexSet` 의 "비지 않을 때만 좁힌다" 규칙에서 따라온다. **두 순서가 갈리는 것은
G.pref 와 N.pref 가 (양쪽 다 비어 있지 않은 채) 서로소일 때 그리고 그때뿐이다** —
겹치면 G→N 도 N→G 도 결과가 `G∩N` 으로 같다.

전수 확인: road·siege 두 슬롯, 시드 1..8, 6인격, G·N 공동각성 **1030개 상태 전부에서**
"서로소(양쪽 비어있지 않음) ⟺ 순서가 갈린다" 가 성립. **반례 0.**
(단서 "양쪽 비어있지 않음"은 필수다 — 첫 시도에서 `G.pref = []` 인 상태들이 자명히 서로소인데
갈리지 않아 588/1030 으로 반증됐다.)

그리고 road 의 306 공동각성 상태에서 두 순서의 처방 집합을 실제로 계산하면 **306/306 동일**,
갈리는 상태 0. **y58 의 G-N 은 튜닝 부족이 아니라 구조적으로 0이다.**

이것은 이 파일이 `_parkRoadReads.C` 주석에 이미 적어 둔 함정과 같은 모양이다 —
*"조심이 배려의 상위집합이 되면 배려의 좁힘이 순서와 무관하게 늘 이겨 상이 0"*.
C 에서 겪고 고친 것을 N 에서 다시 겪고 있다.

### 그래서 veto-domain 재설계로는 못 고친다

위 법칙이 요구하는 것은 **배려가 골이 원하는 것을 *전부* 금하는 박자**다. 일부만 빼는 처방은
원리상 상을 못 만든다. 그런데 골이 원하는 것을 전부 금하는 것이 바로 사슬을 끊는 그 동작이다.
네 처방을 실측했다(전부 `engine.js` 무수정, 런타임 몽키패치, 원복 확인):

| 처방 | admits | GN | GC | CN |
|---|---|---|---|---|
| 현행 | 14/24 | 0 | 99 | 45 |
| **A** 동료의 다음 칸을 항상 거부 (BLOCKED 블록의 처방) | **0/24** | 0 | 0 | 0 |
| **B** 동료가 표적에 더 가까울 때만 비켜 준다 | 14/24 | **0** | 126 | **0** |
| **C** 표적 칸 자체는 안 막는다 | **0/24** | 0 | 0 | 0 |
| **D** 골이 원하는 것이 *전부* 그 칸일 때만 거부 (법칙이 요구하는 최소) | **5/24** | **0** | 45 | **0** |

A 가 문서의 0/24 를 정확히 재현하므로 이 하네스는 유효하다. 읽을 것 셋:

1. **B 는 교착을 피하지만(admits 14/24 유지) GN 은 여전히 0이고 CN 을 45 → 0 으로 깨뜨린다.**
   공동각성을 306 → 657 로 늘려도 서로소가 안 생기면 아무 소용이 없다 — 법칙 그대로다.
2. **C 는 A 와 똑같이 무너진다.** 교착은 *목적지*가 아니라 *경로*에 있다.
3. **D 가 결정적이다.** G-N 의 이론적 천장은 306 중 **54개 상태**(동료의 다음 칸이 골이 원하는
   것 전부인 자리)로 존재한다. 그런데 정확히 그 54곳에서만 거부해도 admits 가 14 → **5/24** 로
   무너지고 GN 은 **여전히 0**이다 — 궤적이 바뀌어 그 54개 상태에 다시 도달하지 않는다.

**결론 정정.** BLOCKED 블록은 *"배려의 거부 영역(veto domain)을 다시 설계하는 판단이 필요하다"*
로 끝났다. 실측은 그보다 강한 것을 말한다: **거부 영역을 어떻게 좁혀도 안 된다.** 상을 만드는
데 필요한 최소 서로소가 곧 경로를 끊는 동작이기 때문이다. 이 보드에서는 **워커의 유일한 경로와
동료의 경로가 같은 칸들**이다. 다음에 손댈 것은 배려의 규칙이 아니라 **보드 기하**(경로를 둘로
가르거나 사슬의 마지막 다리를 동료의 계약 토큰에서 떼는 것)이거나, G-N 을 **다른 셀에서**
찾는 것이다. 관련 교훈 — 기하가 레버라는 것은 `park-cn-needs-one-geometry-for-both` ·
`park-care-must-leave-room` 이 이미 적어 둔 것이다.

재현 스크립트는 커밋하지 않았다(스크래치패드 일회용). 위 표의 네 처방은 각각
`E.PARK_FIELD_MECHS.road.reads.N.{engaged,prefer}` 를 런타임에 바꿔 재고 원복했다 —
`engine.js` 는 이 세션에서 한 바이트도 안 바뀌었다.
