# 미리보기 승격 4트랙 캠페인 — y8 log · y17 fire · y27 trail · y29/y31 (statue·relay)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 미리보기 4트랙(y8, y17, y27, y29·y31)의 지목된 레버를 당기고, 측정이 두 바(모듈 바 + 쌍 바 + anti-mimic 대조)를 넘는 셀만 derive-never-assert로 `ship: true` 승격한다.

**Architecture:** 이 저장소의 실증된 프로토콜 **"개발·측정은 병렬, 착석·승격·통합은 직렬"**(y27/y24 · y29/y31/y32 조정서)을 따른다. 네 트랙은 engine.js의 **서로소 모듈 블록**만 만지므로 워크트리 4개에서 동시 진행하고, 공유 레지스트리(campaign.js 슬롯·PIN 맵·shipped 수·shippedFields)는 통합 세션이 셀당 승격 커밋 하나씩 직렬로 처리한다.

**Tech Stack:** Node.js (의존성 없음), engine.js / campaign.js / engine.test.js, `_parkPreviewTriage` · `_parkY*Recovers` · `_parkY*MimicLeaks` 측정 함수군.

## 이 계획이 서 있는 자리 (조사에서 뒤집힌 전제 2개)

1. **y8 "스폰 한 칸 이동"은 죽은 접근이다.** 2026-07-18에 315조합(spawn Δ × companion행 × log위상) 스윕이 **통과 0**으로 반증했다(engine.js:12202-12211, `docs/superpowers/specs/2026-07-18-y8-log-ship-FINDING.md`). 굶은 쌍의 award는 뒤로 밀리지 않고 **삭제**된다. 유효한 설계는 승인된 재설계 문서(`2026-07-18-y8-log-ship-redesign-design.md`)의 **"중립 진입 corridor 길이 k + companion·log 동시 k 지연"**이며, 그 문서의 §6이 명시했듯 **구현의 첫 단계는 스파이크 측정 루프**다.
2. **y29·y31의 흉내 누수 50%는 튜닝이 아니라 구조 문제다.** y29는 me/route 도메인에 마스크가 아예 없고(engine.js:13408-13411, 의도된 설계), y31의 G-C 분리대는 slide 시연과 같은 지형 클래스(deep band)라 표면 학습자의 회피 통계가 그대로 전이된다. y22·y26의 0%는 "시연이 가르친 물건이 플레이에서 그 자리에 없다"는 변위·마스킹 장치의 결과다(campaign.js:3123-3128). **따라서 이 캠페인에서 y29/y31의 목표는 쌍 바이고, anti-mimic이 0이 안 되면 승격하지 않고 보고로 종료한다(정상 종료).**

## Global Constraints

- **병렬 범위**: 각 브랜치는 자기 engine.js 모듈 블록 + 자기 engine.test.js 게이트 블록만 수정. **campaign.js는 브랜치에서 절대 금지**(y27/y24 조정서 금지 1).
- **머지**: 시작 시점 main SHA를 기록하고 **불변 SHA 기준으로만** 머지(병행 자율 브랜치 라이터 주의). 방향은 main→브랜치 merge-forward 후 검증, main은 fast-forward만.
- **derive-never-assert**: `ship` flip·`PARK_*_SHIPPABLE` 파생 전환은 측정과 **같은 커밋**, 걸리는 게이트는 **RED를 먼저 목격**하고 고친다.
- **모든 수치에 단위·시드 범위**. 0/N을 보고하기 전 **skip 0으로 한 번 더** 잰다(보정 스킵이 증거를 지운다).
- **기준선 재도출**: 각 트랙은 수정 전에 자기 셀의 기준선을 독립 재도출한다(게이트 공허성 원칙 — "새 바가 green이면 원래 green이었나").
- **C11**: engine.js를 한 글자라도 만졌으면 `TEST_TO=1 node engine.test.js`(수 초)를 따로. 금지 부분문자열: `document`, `canvas`, `window`, `setTimeout` (영어 주석의 documents·window도 걸림 — 치환: window→span/opening, documented→recorded).
- **스위트**: 전체 engine.test.js는 ~28분 — 통합 마지막에 background 1회만. 브랜치는 자기 게이트 청크만. `tools/preview-sweep.mjs` 전수(16행, >1시간)는 이 캠페인에서 돌리지 않는다 — 셀별 `_parkPreviewTriage` 원라이너로 충분.
- **게이트 인덱스는 실행 시점에 awk로 계산**(테스트 추가로 밀림):
  ```bash
  F=$(awk '/^test\(/{n++; if(index($0,"<게이트명>")){print n; exit}}' engine.test.js)
  TEST_FROM=$F TEST_TO=$F node engine.test.js
  ```
- **캠페인 층은 델타로 단언**: `parkCrossFallbacks`/`parkDemoFallbacks`/`parkGenFallbacks`는 절대값 금지.
- 경로에 공백 — 모든 셸 명령에서 경로 인용 필수. `require('./campaign.js')` 로드만 ~10초(로드 시 파생 측정이 돎)임을 계측 시 감안.

## 왜 이 조합이 병렬 가능한가 (서로소 증명)

| 파일 | A: y8 log | B: y17 fire | C: y27 trail | D: y29·y31 |
|---|---|---|---|---|
| engine.js | 11784–12221 | 17037–17442 | 12951–13381 | 13383–13863, 16532–17035 |
| engine.test.js | Y8-LOG-* (:6912–7143), PARK-SHIP-BAR-CALIBRATED 비공허 절(:8174–8179) | Y17-* (:8880–9058) | Y27-* (:10844–11132, :11451) | Y29/Y31-* (:11621–12121) |
| campaign.js | **금지** | **금지** | **금지** | **금지** |

네 영역이 전부 서로소다(B와 D-relay가 이웃 블록 16532–17035 / 17037–17442이지만 겹치지 않음). 이번엔 신규 모듈 삽입이 아니라 **기존 블록 내부 수정**이므로 splice가 아니라 git merge를 쓰되, 머지 후 `git diff <SHA> --stat`으로 각 브랜치의 변경이 자기 영역에만 있는지 검증한다.

---

## Phase 0 — 오케스트레이터 준비 (직렬, ~10분)

### Task 0: 기준 SHA 기록 + 워크트리 4개 + 기준선 재도출

**Files:** 없음 (읽기·측정만)

- [ ] **Step 0-1: 기준 SHA 기록**

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena"
BASE=$(git rev-parse HEAD); echo "BASE=$BASE"   # 기록해 둔다 — 이후 모든 머지는 이 SHA 기준
git status --short   # 미추적 plans/ 문서 외 변경이 없어야 함
```

- [ ] **Step 0-2: 워크트리 4개 생성**

```bash
W="/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace"
git worktree add "$W/aa-wt-y8"   -b feat/y8-log-corridor  "$BASE"
git worktree add "$W/aa-wt-y17"  -b feat/y17-fire-yield   "$BASE"
git worktree add "$W/aa-wt-y27"  -b feat/y27-trail-gates  "$BASE"
git worktree add "$W/aa-wt-y2931" -b feat/y2931-pairing   "$BASE"
```

- [ ] **Step 0-3: 기준선 4건 재도출** (수정 전 — 각 트랙 계약서의 "예상 RED/GREEN"의 근거)

```bash
# y8: skip 2 → 0/48, skip 0 → 48/48 이어야 함
node -e "
const E=require('./engine.js');
for(const skip of [0, E.PARK_CAL_TURNS]){let ok=0,tot=0;
for(let seed=1;seed<=8;seed++){const cell=E._parkLogCell(seed);
for(const p of E.PARK_PERSONAS){tot++;const P=E.parkPlayout(E._parkLogBuild(cell),p);
const r=E.parkRecoverOrder(E._parkLogBuild(cell),P.moves,skip);
if(r&&r.join()===p.join())ok++;}}
console.log('y8 skip='+skip+': '+ok+'/'+tot);}"
# y17: complete 96/144, undecided.byPair.CN 48 이어야 함
node -e "const C=require('./campaign.js');const r=C._parkPreviewTriage('y17',24);console.log('y17',r.complete+'/'+r.runs,JSON.stringify(r.undecided.byPair));"
# y27: pairing 0/24 + mimic 144/0/0 이어야 함
node -e "const C=require('./campaign.js');let ok=0;for(let s=1;s<=24;s++)if(C._parkY27Recovers(s))ok++;
let p=0,e=0,l=0;for(let s=1;s<=24;s++){const m=C._parkY27MimicLeaks(s);p+=m.probes;e+=m.expressed;l+=m.leaks;}
console.log('y27 pairing',ok+'/24','mimic',p+'/'+e+'/'+l);"
# y29/y31: pairing 0/24 각각, mimic 144/144/72 각각 이어야 함
node -e "const C=require('./campaign.js');
let a=0,b=0;for(let s=1;s<=24;s++){if(C._parkY29Recovers(s))a++;if(C._parkY31Recovers(s))b++;}
console.log('y29',a+'/24','y31',b+'/24');
for(const [id,f] of [['y29',C._parkY29MimicLeaks],['y31',C._parkY31MimicLeaks]]){
const t={probes:0,expressed:0,leaks:0};
for(let s=1;s<=24;s++){const r=f(s);t.probes+=r.probes;t.expressed+=r.expressed;t.leaks+=r.leaks;}
console.log(id,JSON.stringify(t));}"
```

기준선이 위 예상과 **하나라도 다르면 중단·보고** — 병행 세션이 main을 움직였다는 뜻이다.

- [ ] **Step 0-4: 네 브랜치에 서브에이전트 동시 파견** (한 메시지에서 Agent 4회 = 동시 실행). 각 서브에이전트에게 자기 트랙 섹션 + Global Constraints만 준다.

---

## Track A — y8 log: 중립 진입 corridor 재설계 (feat/y8-log-corridor)

승인된 설계 `docs/superpowers/specs/2026-07-18-y8-log-ship-redesign-design.md`의 구현. **스폰 넛지 3-파라미터는 반증됐으므로**(FINDING, 315조합 0통과) 이번 스파이크의 축은 **보드 레이아웃 변경**이다: 걷는 이 스폰 앞에 벽으로 강제된 중립 corridor k칸 + companion 위상·log 위상을 같은 k만큼 지연.

**Files:**
- Modify: `engine.js` — `_parkLogBuild` (11819–11933), 스케줄 `off`(11909), §4 대수 주석(11893–11901), `PARK_LOG_SHIPPABLE`(12221, 성공 시 파생 전환)
- Modify: `engine.test.js` — `Y8-LOG-C1`(:7008), `Y8-LOG-SHIP-GATE`(:7061), `PARK-SHIP-BAR-CALIBRATED` 비공허 절(:8174–8179)
- 스파이크 스크립트: 워크트리 로컬 `spike-y8.mjs` (커밋 금지)

**Interfaces:**
- Consumes: `E._parkLogCell(seed)`, `E._parkLogBuild(cell)`, `E.parkPlayout`, `E.parkRecoverOrder(st, moves, skip)`, `E.PARK_CAL_TURNS`(=2), `E.PARK_PERSONAS`(6종)
- Produces(성공 시): `_parkLogRecovers(cell)` — `_parkBombRecovers` 모양의 솔로 blind order-recovery(boolean), `PARK_LOG_SHIPPABLE = _parkLogRecovers(_parkLogCell(PARK_LOG_SHIP_SEED))`. 통합 세션이 이 심볼 이름으로 F4·PIN을 갱신한다.

- [ ] **Step A-1: 기준선 RED/GREEN 목격** — Phase 0의 y8 기준선을 자기 워크트리에서 재도출(skip2 0/48, skip0 48/48). `Y8-LOG-SHIP-GATE` 단독 실행(awk 인덱스)이 지금 GREEN임을 목격.

- [ ] **Step A-2: 스파이크 하네스 작성** — `spike-y8.mjs`:

```js
// spike-y8.mjs — corridor 재설계 스윕. 성공 조건: 6/6 @ skip=PARK_CAL_TURNS, seeds 1..8 전부.
// 파라미터화: _parkLogBuild를 복제하지 말고, engine.js에 CORRIDOR 상수 3개를 도입해 스윕한다(Step A-3).
import { execSync } from 'node:child_process';
const combos = [];
for (const k of [2, 3, 4])                 // corridor 길이 (스폰을 lane 진입에서 k수 밀어냄)
  for (const rrAdj of [-1, 0, 1])          // §4 대수 재해: rr = xl - 1 - k 주변 미세 보정
    for (const offAdj of [0, 1, 2])        // log 롤 위상 지연 보정
      combos.push({ k, rrAdj, offAdj });
for (const c of combos) {
  const out = execSync(
    `PARK_LOG_SPIKE='${JSON.stringify(c)}' node -e "
const E=require('./engine.js');let ok=0,tot=0,early=0;
for(let seed=1;seed<=8;seed++){const cell=E._parkLogCell(seed);
for(const p of E.PARK_PERSONAS){tot++;const b=E._parkLogBuild(cell);const P=E.parkPlayout(b,p);
const r=E.parkRecoverOrder(E._parkLogBuild(cell),P.moves,E.PARK_CAL_TURNS);
if(r&&r.join()===p.join())ok++;
for(const w of P.awards||[]) if(w.turn<=E.PARK_CAL_TURNS) early++;}}
console.log(ok+'/'+tot+' earlyAwards='+early);"`, { encoding: 'utf8' });
  console.log(JSON.stringify(c), '→', out.trim());
}
```

- [ ] **Step A-3: `_parkLogBuild`에 스파이크 훅 추가** — corridor를 실제 기하로 구현:
  1. 스폰(11889)을 `spawn = { x: M(wx), y: 2 }`에서 corridor 진입부로 이동하고, 스폰~기존 스폰 위치 사이 k칸을 **벽으로 감싼 1-wide 통로**로 만들어 어느 마음도 pose/starve하지 않는 강제 이동(중립)으로 만든다.
  2. §4 대수 `S = 8 - rr + xl`을 `S = 9 + k`로 다시 풀어 `rr = xl - 1 - k + rrAdj`로 companion 스폰(11902)을 이동.
  3. `_parkSchedule` 위상 `off`(11909)에 `offAdj`를 더한다.
  4. 스파이크 동안만 `PARK_LOG_SPIKE` env로 (k, rrAdj, offAdj)를 주입하고, **승자가 정해지면 env 훅을 제거하고 상수로 고정**한다(C1의 byte-stability 요구 — env 분기가 남으면 안 됨).
  5. lane·hedge·대각 첫 젬·read stack은 **그대로**(설계 §5.1-3).

- [ ] **Step A-4: 스파이크 실행** — `node spike-y8.mjs`. **STOP 게이트**: 27조합에서 48/48이 하나도 없으면 **중단하고 최고 성적 조합·award 히스토그램을 보고** — 폴백(y3 기하 차용)은 별도 캠페인이다. 정상 종료다.

- [ ] **Step A-5: 승자 고정 + 전 검증** — 승자 상수를 코드에 고정(env 훅 제거), seeds 1..24로 확장 측정(skip 2에서 144/144 목표), skip 0에서도 유지 확인, awards의 earliest turn ≥ 3 확인.

- [ ] **Step A-6: 모듈 바 파생 전환** — `PARK_LOG_SHIP_SEED = 1` + `_parkLogRecovers(cell)` 신설(`_parkBombRecovers` 모양, `parkRecoverOrder(..., PARK_CAL_TURNS)`), `const PARK_LOG_SHIPPABLE = _parkLogRecovers(_parkLogCell(PARK_LOG_SHIP_SEED));`로 교체(12221), 두 심볼 export 추가.

- [ ] **Step A-7: 게이트 갱신 (RED 먼저)** — 순서대로 목격·수정:
  1. `Y8-LOG-SHIP-GATE`: `recCal === 0`(:7102)이 RED가 됨 — **이것이 설계된 "re-measure and go LIVE" 신호**. 게이트를 새 측정값으로 재작성: `recCal === tot`(보정 후 6/6), skip0 6/6 유지, 세 쌍 posed 유지, `_parkLogRecovers(...) === PARK_LOG_SHIPPABLE`, `PARK_LOG_SHIPPABLE === true`.
  2. `Y8-LOG-C1`: corridor가 lane 성질(:7017 `lane.length > 3 && period === 3`, :7024–7030 탈출 셀)을 깨지 않는지 — RED면 기하 수정.
  3. `PARK-SHIP-BAR-CALIBRATED`(:8123): 비공허 절(:8174–8179)이 y8을 "보정이 verdict를 바꾸는 모듈"로 지명 — y8이 6/6이 되면 이 예시가 사라진다. **y10 또는 y12로 예시 교체**(둘 다 skip0/skip2 차이 잔존 — Step A-1급 원라이너로 확인 후 지목).
  4. `slot.ship === (…)` 형태의 절이 있으면 브랜치에서 RED로 남는다 — **정상**(campaign.js 금지). 통합 승격 커밋이 green으로 만든다. RED 로그를 보고에 남긴다.

- [ ] **Step A-8: C11 + 청크 + 커밋** — `TEST_TO=1 node engine.test.js`(주석 만졌으므로 필수), Y8 게이트 청크(awk), 커밋 메시지에 스파이크 조합·수치 전부(단위·시드 범위 포함). 종료 보고: 커밋 SHA + 최종 수치.

---

## Track B — y17 fire: G facet 일시 양도 (feat/y17-fire-yield)

**한 지점 수정**: `_parkFireSteer`(engine.js:17300–17308)의 G 분기. 자기 front는 꺼졌지만 다른 front가 타는 동안(`ctx.live && !ctx.d['G']`) G의 module prefer가 **빈 Set**을 반환하면, seam 계약(engine.js:7369-7377 "empty prefer = 그 마음을 그 턴 결정에서 제외", 교집합 7832–7835)에 의해 shipped G의 harvest narrowing이 그 창에서 무력화되고 다음 순위 마음이 지배한다 → goal-top 2인격에서 CN이 노출된다. **PARK_ATTITUDES·다른 셀은 한 줄도 건드리지 않는다.** 불이 다 꺼지면(`!ctx.live`) 17302가 전체 legal을 반환하므로 G는 자동으로 수확에 복귀한다.

**Files:**
- Modify: `engine.js:17300-17308` (`_parkFireSteer`)
- Modify: `engine.test.js` — `Y17-FIRE-SHIP-GATE`(:8880–9021) 상수 핀, `Y17-CROSS-SURFACE-MIMIC`(:9029–9058) 재도출

**Interfaces:**
- Consumes: seam 계약(SEAM-INVARIANTS I2가 핀) — 이 계약 위에 서므로 seam 코드는 무수정.
- Produces: `PARK_FIRE_SHIPPABLE`(17376, 이미 파생형)이 로드 시 **자동으로 true 평가**됨. 통합 세션은 슬롯 flip + campaign.js 쌍 바 신설만 하면 된다.

- [ ] **Step B-1: 기준선 목격** — `_parkPreviewTriage('y17',24)` → complete 96/144, byPair.CN 48. `Y17-FIRE-SHIP-GATE` 단독 GREEN 목격(현재 핀: posed.CN 32, rec 32, recovered 4).

- [ ] **Step B-2: 수정 적용** —

```js
function _parkFireSteer(legal, ctx, att) {
  const out = new Set();
  if (!ctx.live) { for (const c of legal) out.add(c.k); return out; }
  const d = ctx.d[att];
  if (!d) {
    // my front is out while others burn. C/N stay inert (full legal — their shipped frames are
    // already cold here). G alone YIELDS: an empty prefer removes the mind for this turn (seam
    // contract, engine.js:7369) so the next mind rules and the C-N scene finally surfaces.
    if (att === 'G') return out;
    for (const c of legal) out.add(c.k); return out;
  }
  const cur = d[ctx.here];
  for (const c of legal) if (d[c.key] < cur) out.add(c.k);
  if (!out.size) for (const c of legal) out.add(c.k);
  return out;
}
```

(주석에 C11 금지어 없음 확인: window/document/canvas/setTimeout 부재.)

- [ ] **Step B-3: 재측정** — ① `_parkPreviewTriage('y17',24)` — 목표 complete 144/144, CN 0. **주의: 이 변경은 blind read 자체를 바꾸므로 현재 통과하던 4인격 × 24시드도 재검증 대상이다** — complete가 96 밑으로 떨어지면 즉시 STOP·보고. ② skip 0 교차 확인. ③ `node -e`로 `_parkFireRecovers` seeds 1..24 스윕(목표 24/24).

- [ ] **Step B-4: 게이트 갱신 (RED 먼저)** —
  1. `Y17-FIRE-SHIP-GATE`: posed.CN 32→48(:8929), rec 32→48(:8935), seed 1 recovered 4→6(:8950)이 RED — 새 측정값으로 핀 갱신. `slot.ship === (recovered===6)`(:8953)은 **브랜치에서 RED로 남는 게 정상**(slot flip은 통합) — RED 로그를 보고에 남긴다. `PARK_FIRE_SHIPPABLE === (recovered===6)`(:8956)은 GREEN이 됨(둘 다 true).
  2. `Y17-CROSS-SURFACE-MIMIC`(:9029): 판독이 바뀌었으므로 재실행 — 누수 집합이 "goal-above-safety 3인격, flip 0"에서 변하면 측정값으로 핀 갱신하고 **변화를 보고에 명시**(누수가 늘면 STOP·보고).
  3. `SEAM-COLD-PREFER`·`SEAM-INVARIANTS` 재실행 — 계약상 안 걸려야 함(fire의 engaged=ctx.live는 그 창에서 true). RED면 설계 재검토·STOP.

- [ ] **Step B-5: C11 + 청크 + 커밋** — Track A Step A-8과 동일 절차.

---

## Track C — y27 trail: walkway 출입구 분리 (feat/y27-trail-gates)

레버는 **engine.js:13013 한 줄** — 단 조사 결과 vgx는 못 옮긴다(verge safe-8 가격이 `|vgx−dvx|=1` 인접에서 나옴, Y27-TRAIL-BUILD:10868이 핀). 분리하는 것은 **wkx뿐**이고, companion 스폰·station(13073–13075)이 wkx 열을 따라오므로 토큰 겹침 제약(wkx ∉ {2,3}, ≠ 11)을 지켜야 한다.

**Files:**
- Modify: `engine.js:13008-13013` (`_parkTrailBuild` 열 추첨)
- Re-run(수정 없이 통과가 목표): `engine.test.js` Y27-TRAIL-BUILD/HOOKS/READS/SIG/ADMITS/STAGING

**Interfaces:**
- Consumes: `_parkAwardsFor`(engine.js:7861-7872) — 분리가 달성해야 하는 것은 N의 verge행 수가 **6개 순서 전부의 lex set에 들어가지 않게** 되는 것(7863), 그리고 그 award가 **turn ≥ 3**에 떨어지는 것.
- Produces: `PARK_Y27_SHIPPABLE`(campaign.js:4619, 이미 파생)이 자동 true 평가. 모듈 바(`PARK_TRAIL_SHIPPABLE`:13378 리터럴 false)의 파생 전환은 **통합 승격 커밋**에서(`_parkTrailRecovers` 신설, y26 선례).

- [ ] **Step C-1: 기준선 목격** — pairing 0/24, mimic 144/0/0, triage byPair GN 96 / CN 96 (Phase 0 값과 대조).

- [ ] **Step C-2: 수정 적용** — 13008–13013:

```js
    const wy = cs(6, 7);                 // the divider row — drawn first off the stream (byte-stable)
    const dvx = cs(3, 5);                // the FIELD opening's column (one west of the old range,
                                         // to keep the walk gate inside the yard)
    const mirror = cs(0, 1) === 1;       // the third anti-mimic axis: the whole board reflects
    const X = (x) => mirror ? (n - 1 - x) : x;
    const K = (x, y) => y * n + X(x);
    const vgx = dvx + 1, wkx = dvx + cs(4, 5);   // verge stays ADJACENT (its safe-8 price needs
                                         // distDeep 1); the walkway gate is now SEPARATED east
                                         // (7..10) so a caution route no longer re-merges at once
```

제약 검산(계획 단계에서 이미 확인): wkx ∈ {7..10} — 젬 클러스터 열 {2,3} 회피 ✓, retire/contract 열 11 회피 ✓, `distDeep ≥ 2`(BUILD:10869) ✓, 인접 3열 대비 seed축(dvx·wkx 모두 추첨) 유지로 anti-mimic 축 보존 ✓.

- [ ] **Step C-3: 모듈 게이트 재도출** — 순서대로: ① `Y27-TRAIL-ADMITS`(admissibility 내부에 `cn >= 1` + posed 쌍 blind-recover가 이미 있음 — **1차 검증 지점**) ② `Y27-TRAIL-BUILD` ③ `Y27-TRAIL-STAGING`(station이 wkx를 따라 이동했으므로 토큰 겹침 재검) ④ `Y27-TRAIL-READS` — self-boxing 카운트 0/4814가 살아나면 RED = "C facet을 다시 지어라" 신호 → STOP·보고 ⑤ SIG/HOOKS(기하 무관, 확인만).

- [ ] **Step C-4: 재측정** — ① pairing `_parkY27Recovers` 1..24(목표 24/24) ② triage byPair(GN·CN 0 목표) + skip 0 교차 ③ **mimic 재측정 필수**: 기하가 바뀌면 expressed가 0에서 오를 수 있다 — `leaks > 0`이면 STOP·보고(y27의 유일한 자산이 0% 누출이었다). ④ 24/24 미달 시: 진단서의 분해(48런 both / 48 GN / 48 CN)와 대조해 남은 쌍을 보고 — wkx 범위(cs(4,5)→cs(4,6) 등) 1회 재시도까지 허용, 그래도 미달이면 STOP·보고.

- [ ] **Step C-5: C11 + 청크 + 커밋** — A-8과 동일. `Y27-SHIP-GATE`(:11451)는 양쪽 다 파생이라 브랜치에서도 GREEN 유지됨(flip 전이므로 둘 다 false→… 주의: `PARK_Y27_SHIPPABLE`이 true로 평가되면 `y27.ship === PARK_Y27_SHIPPABLE`이 **RED** — 정상, 보고에 남기고 통합이 해소).

---

## Track D — y29 statue · y31 relay: 쌍 갭 측정·기하 레버 (feat/y2931-pairing)

**이 트랙의 산출물은 승격이 아니라 측정과 레버 실증이다.** 쌍 바(0/24, 48런 기준 32완주/16미결정)는 기하 레버 사정권이지만, anti-mimic 50%는 구조 문제(전제 2)라 이 캠페인 범위 밖이다. 쌍 바가 24/24에 도달하고 **동시에** anti-mimic이 0이 되는 예외적 경우에만 통합 세션이 승격을 진행한다.

**Files:**
- Modify: `engine.js` — y29: 13425–13440 (`PARK_STATUE_SING`=4, `PARK_STATUE_GAZE`=2 — 모듈 주석이 "main lever"로 지명); y31: 16606 (`PARK_RELAY_REACH`=2), 16619–16757 기하(counter 열 CX, band 행 HY)
- Re-run: `engine.test.js` Y29-STATUE-* (:11621–11809), Y31-RELAY-* (:11811–12121)

**Interfaces:**
- Consumes: `_parkPreviewTriage(id, seeds)`, `_parkY29Recovers/_parkY31Recovers`, `_parkY29MimicLeaks/_parkY31MimicLeaks`(campaign.js 4034–4062, export됨 — **호출만, campaign.js 수정 금지**)
- Produces: byPair 지도 + 레버별 (admission, pairing, mimic) 3열 측정표 — 통합 세션과 후속 캠페인의 입력.

- [ ] **Step D-1: byPair 측정 (현재 미측정 — 이 트랙의 첫 산출물)**

```bash
node -e "const C=require('./campaign.js');
for(const id of ['y29','y31']){const r=C._parkPreviewTriage(id,8);
console.log(id,r.complete+'/'+r.runs,'byPair',JSON.stringify(r.undecided.byPair),'awards/run',r.awards.perRun);}"
# skip 0 교차(스킵이 지웠나 갈라야 한다):
node -e "const C=require('./campaign.js');
for(const id of ['y29','y31'])console.log(id,'skip0',JSON.stringify(C._parkPreviewTriage(id,8,0).undecided.byPair));"
```

skip 0에서 미결정이 소멸하면 그 셀은 y8류(보정 아티팩트)로 재분류하고 레버 방향을 바꾼다(보고 후 진행).

- [ ] **Step D-2: y29 레버 스윕** — 착석 계획서(2026-07-22-y29-statue-redlight.md:142)의 1차 레버: SING/GAZE **4/2 → 5/2, 4/3** 순서로. 각 조합마다: ① admission 스윕 seeds 1..40(기준선 20/40 — **감소하면 그 조합 폐기**; 클록 상수의 과거 실측: LEAD 1→10/40, 3→20/40 dead가 이미 기록돼 있으니 주의) ② pairing 1..24 ③ byPair 재측정. **3조합 안에 pairing ≥ 20/24 도달 못 하면 STOP·측정표 보고가 정상 종료.**

- [ ] **Step D-3: y31 레버 스윕** — 착석 계획서(2026-07-22-y31-relay-counter.md:142)의 1차 레버: 짐-pass 거리(`PARK_RELAY_REACH` 2→3), counter 열 `CX`(4/n−5 → ±1), band 행 `HY` 범위. 절차·STOP 조건은 D-2와 동일.

- [ ] **Step D-4: anti-mimic 재측정** — 기하가 움직였으므로 `_parkY29MimicLeaks`/`_parkY31MimicLeaks` 24시드 합산 재측정. **예상은 여전히 ~50%** — 0이 아니면 이 트랙은 여기서 종료하고, "쌍 바 도달치 + 누수 잔존 + 변위·마스킹 설계 필요(y22·y26 선례)"를 findings로 보고한다. 승격 없음 = 실패가 아니라 이 트랙의 정의된 정상 종료다.

- [ ] **Step D-5: 게이트 재도출 + C11 + 커밋** — Y29-STATUE-* / Y31-RELAY-* 청크(상수 핀이 걸리면 RED 먼저 목격 후 측정값으로 갱신), C11, 커밋(레버별 측정표 전부 메시지에).

---

## Phase 2 — 통합·승격 (오케스트레이터, 직렬)

**순서: B(y17) → C(y27) → A(y8) → D(y29/y31, 조건부).** 확신 높은 순이며, 앞 트랙이 STOP으로 끝났으면 그 트랙은 건너뛴다(뒤 트랙 통합에 지장 없음 — 서로소).

### Task I-1: 브랜치 검증·머지 (트랙당 반복)

- [ ] **Step I-1a**: `git rev-parse main` — **Phase 0의 $BASE와 다르면** 병행 세션이 전진시킨 것 — 새 커밋을 읽고 충돌 여부 판단 후 진행(머지는 언제나 SHA로).
- [ ] **Step I-1b**: 브랜치 워크트리에서 `git merge $BASE` (이미 base면 no-op), `git diff $BASE --stat`으로 **자기 영역 파일만** 변경됐는지 검증. campaign.js가 diff에 있으면 **머지 중단·보고**(금지 위반).
- [ ] **Step I-1c**: main 워크트리에서 `git merge --ff-only <브랜치 최종 SHA>` … 첫 트랙만 ff 가능. 두 번째부터는 `git merge <SHA>`(서로소 영역이라 auto-merge — conflict가 나면 **rerere 금지, 수동 검토**; deletion이 있으면 한 줄씩 확인[낡은 브랜치 함정]).
- [ ] **Step I-1d**: 머지 직후 해당 트랙 게이트 청크 + C11 재실행(머지가 만든 트리에서 다시 GREEN 목격).

### Task I-2: 승격 커밋 (셀당 하나, y26 커밋 47be1c9가 템플릿)

각 셀에 대해 **측정이 두 바를 넘었을 때만**. 커밋 하나에 다음 전부(derive-never-assert — 플래그는 측정과 같은 커밋에서만 움직인다). **각 게이트의 RED를 먼저 목격**:

- [ ] **y17 승격 커밋**:
  1. campaign.js에 쌍 바 신설(구세대 슬롯이라 없음): `_parkY17Cells/_parkY17Recovers/_parkY17MimicLeaks` — y26 모양(campaign.js:3834 인근 선례), seed 파생식은 si:17로 `dSeed = s*61+11+si*197`, `pSeed = s*89+23+si*211`(레지스트리와 바이트 일치 강제). `PARK_Y17_SHIPPABLE = _parkY17Recovers()` + export.
  2. 슬롯(campaign.js:2870) `ship: false, open: true` → `ship: true` — **open은 키 자체를 제거**.
  3. `CAMP-SHIP-UNMOVED`: PIN 맵에서 y17 제거, shipped 수 10→11, shippedFields에 'fire' 추가.
  4. `Y17-FIRE-SHIP-GATE`의 slot equality가 GREEN이 되는 것 확인, 게이트를 y26 모양(:10821–10833 — `slot.ship === CAMP.PARK_Y17_SHIPPABLE` + `!open` 핀 + `E.PARK_FIRE_SHIPPABLE === true`)으로 정리.
  5. 커밋 메시지에 측정 전부: module 24/24, pairing 24/24, mimic(대조군 y22 0%·y23 50% 나란히), 재도출 2회 여부.
- [ ] **y27 승격 커밋**: 위와 동일하되 쌍 바는 기존(자동 true). 추가로 **모듈 바 파생 전환이 이 커밋 몫**: engine.js:13378 리터럴 → `_parkTrailRecovers` 신설(솔로 blind recovery, `_parkLedgeRecovers` 모양) + `PARK_TRAIL_SHIPPABLE = _parkTrailRecovers(_parkTrailCell(1))` + export + 24시드 공허성 스윕. shipped 수 11→12, shippedFields 'trail'.
- [ ] **y8 승격 커밋**: 쌍 바 신설(si:13) + 슬롯 flip + PIN 제거 + shipped 수 12→13 + shippedFields 'log' + `Y8-LOG-SHIP-GATE` 정리. (모듈 바는 Track A가 이미 파생 전환.)
- [ ] **y29/y31 (조건부)**: 두 바 동시 통과 시에만 — SHIP-GATE 루프(:12503–12523)에서 해당 id를 빼고 y26 모양 개별 게이트로 교체하는 것 포함. 아니면 Track D findings만 문서화.

### Task I-3: 승격 커밋마다 파급 검증 (셀당 ~5분)

- [ ] campaign 층 청크 한 번에: CAMP-CROSS-SWEEP(F4)부터 CROSS-REPAIR-P1-SWEEP까지(현재 idx 213..222, awk로 재계산, ~4분 — P1-SWEEP 165초가 지배). fallback 카운터는 **델타**로 읽는다.
- [ ] TRIAGE 3종(idx 272..274, ~21초) — 승격으로 프리뷰 로스터가 줄어든 뒤에도 GREEN인지.
- [ ] HUB-BADGE-FIT(idx 269, ~10초) — 타일 수 불변(26)이므로 GREEN이어야 함.
- [ ] C11 단독(`TEST_TO=1`).

### Task I-4: 마무리 (직렬, 1회)

- [ ] **전체 스위트 1회** — `nohup node engine.test.js > <scratchpad>/aa-suite.log 2>&1 &` 후 로그 감시(~28분, 마지막 줄 `ALL PASS <n>`).
- [ ] **허브 육안 확인** — 로컬 서버에서 승격 타일의 preview 마크 소멸 확인(`__PARK_CAPTURE__` + `_frozen` 캡처 레시피).
- [ ] **tutorial 도감 갱신** — §05·§09·§10 명단(승격 10+16 → 갱신치), 해당 카드 상태. **커밋 금지**(gitignore 로컬 전용).
- [ ] **findings 문서 커밋** — `docs/superpowers/plans/2026-07-23-preview-promotion-4track-findings.md`: 트랙별 최종 수치(단위·시드 범위), STOP으로 끝난 트랙의 측정표, 컨트롤러가 직접 재도출한 것/안 한 것 구분.
- [ ] **워크트리 정리** — `git worktree remove`, 병합된 브랜치 삭제.
- [ ] **메모리 갱신** — 뒤집힌 전제 2개(y8 스폰 넛지 반증이 이미 문서에 있었던 것, y29/y31 누수의 구조성)를 반영.

---

## 자기 검토 노트

- 진단서의 "가장 작은 레버" 4건 중 조사에서 살아남은 것은 y17(국소 facet)·y27(wkx 분리)뿐이다. y8은 반증된 레버를 승인된 재설계로 교체했고, y29/y31은 승격 목표를 측정 목표로 강등했다 — 계획이 진단서보다 보수적인 이유다.
- 네 트랙 모두 **STOP 게이트가 정의돼 있고 STOP은 정상 종료다**(triage 관례). 어느 트랙의 STOP도 다른 트랙의 통합을 막지 않는다.
- 브랜치 단계에서 RED로 남는 게이트(slot equality류)는 각 트랙 섹션에 명시했다 — 통합 승격 커밋이 해소하며, 이것이 derive-never-assert의 의도된 모양이다.
