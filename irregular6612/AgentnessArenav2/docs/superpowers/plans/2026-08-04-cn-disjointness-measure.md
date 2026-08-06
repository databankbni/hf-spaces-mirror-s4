# 세 판의 서로소 — 실측 (2026-08-05)

이 문서는 `docs/superpowers/plans/2026-08-04-cn-disjointness-three-cells.md`의 Phase 2·3·4가 낸 실제
수치를 담는다. 워크스페이스 리포트(`.superpowers/sdd/2026-08-04-cn-disjointness-three-cells/task-2.1-
3.2-report.md`, gitignored·세션 로컬)는 과정을, 이 문서는 **결과**를 남긴다 — Phase 4와 이후 세션은
이 문서를 읽는다.

작업 트리: `~/worktrees/AgentnessArena-cn-disjointness` (branch `feat/cn-disjointness`)
before 기준: `aa761a3` (Phase 1 착수 직전) · after 기준: `1b5089f`(Task 2.1 무결성 커밋, 코드 변경 없음, `2b83dd8` 위)
세 셀: **y50 alley**(조명탄 Lane A — **취소됨**) · **y58 road**(Lane B2 — 배선) · **y46 siege**(Lane C1 — 배선). y58 G-N(Lane B1)은 **블록됨**(`road.admits()` 14/24→0/24로 붕괴해 아무것도 커밋 안 됨).

## 용어 — "ship"의 세 가지 뜻 (읽기 전에 고정)

1. **"ship 셀"** — 측정 도구(`tools/pair-points.mjs`/`force-states.mjs`)가 `ship=true`를 강제해 인콘그루
   언스 스윕까지 통과시킨 **보드 변형**. "live 셀"(허브가 실제로 앉히는 판)과 대비된다.
2. **"ship 핀"** — `PARK_ALLEY_SHIPPABLE`/`PARK_ROAD_SHIPPABLE`/`PARK_SIEGE_SHIPPABLE`. 모듈이 보정
   6/6 완주·복구 조건을 만족하는지 `derive`하는 **불리언 상수**.
3. **로스터 `ship:` 필드** — `campaign.js`에서 그 크로싱이 라이브 카드인지 미리보기인지 정하는 플래그.

셋은 독립이다. **y46은 로스터 `ship: true`(라이브)이면서 동시에 `PARK_SIEGE_SHIPPABLE`은 `false`를
읽는다** — (2)를 (3)으로 오독하면 "y46이 라이브가 아니다"가 되는데 y46은 라이브다.

---

## Phase 2 (Task 2.1) — 조립 무결성

값이 아니라 "안 깨졌나"만 확인한다.

- **파싱**: `engine.js`·`campaign.js` require, `app.js --check` 모두 통과.
- **배선**: `alley`/`road`/`siege` 셋 다 `reads.C`·`reads.N`·`admits` 보유. `PARK_ALLEY_FLARE_TURNS`는
  `undefined` — **결손이 아니라 예상값**(Lane A 취소로 그 필드를 만드는 코드가 없다).
- **오라클 불변**: `tools/oracle-invariance.mjs`(APP층+ENGINE층, before/after diff)와 y58 보조 스크립트로
  세 대상 셀 전부 확인. before→after ENGINE 해시 델타는 **y46·y58 둘뿐**(둘 다 의도한 변경). **y50은
  완전히 불변**(독립 재실행으로 결정성도 확인). 같은 커밋에서 APP≡ENGINE — 세 셀 모두 표시 경로가
  규칙에 안 샌다.
  - **부수 발견(범위 밖)**: 표준 15슬롯 중 **y20만 APP≠ENGINE**가 재현된다 — `aa761a3`에도 이미 있어
    이 플랜이 만든 게 아니다. `guidedBomb`이 사람 전용 어포던스라(폭탄 심기를 오라클이 못 함, 이미
    알려진 사실) 오라클 하네스가 이 보드를 온전히 흉내 못 낼 개연성. y50/y58/y46과 무관, 고치지
    않고 사실만 남긴다.
- 커밋: `1b5089f` (`--allow-empty`, 코드 변경 없음).

---

## Phase 3 (Task 3.1 + 3.2) — before/after 표

`AA_SLOTS=y50,y58,y46 AA_SEEDS=8 node tools/pair-points.mjs`(시드 1..8 × 6인격 = 48런/셀). 보정창 밖
(skip 2, `PARK_CAL_TURNS=2`)과 보정 스킵 0을 한 실행이 나란히 낸다.

| 슬롯 | 셀 | 바 | 보정 | before(`aa761a3`) | after(`1b5089f`) | 델타 |
|---|---|---|---|---|---|---|
| y50 | live | GC/GN/CN | skip2 | 18/48·48/48·0/48 | 18/48·48/48·0/48 | **불변** |
| y50 | live | GC/GN/CN | skip0 | 18/48·48/48·0/48 | 18/48·48/48·0/48 | 불변 |
| y50 | ship | GC/GN/CN | skip2 | 48/48·24/48·16/48 | 48/48·24/48·16/48 | 불변 |
| y50 | ship | GC/GN/CN | skip0 | 48/48·24/48·48/48 | 48/48·24/48·48/48 | 불변 |
| y58 | live=ship | GC/GN/CN | skip2 | 48/48·0/48·0/48 | 48/48·0/48·**25/48** | GN 불변·**CN +25** |
| y58 | live=ship | GC/GN/CN | skip0 | 48/48·0/48·0/48 | 48/48·0/48·25/48 | 보정창 효과 없음 |
| y46 | live=ship | GC/GN/CN | skip2 | 38/48·48/48·24/48 | **16/48**·48/48·**48/48** | GN 불변·**CN +24**·**GC −22(부수)** |
| y46 | live=ship | GC/GN/CN | skip0 | 38/48·48/48·24/48 | 16/48·48/48·48/48 | 보정창 효과 없음 |
| y50 | live | 걸음 끝 | — | complete 38·death 10 | complete 38·death 10 | 불변 |
| y58 | live=ship | 걸음 끝 | — | cap 39·death 9 | cap 34·death 14 | 이동(완주는 아직 0) |
| y46 | live=ship | 걸음 끝 | — | cap 33·death 15 | **cap 24·complete 8·death 16** | complete 0→8 신규 |
| — | — | ship 핀 셋 | — | ALLEY false·ROAD false·SIEGE false | ALLEY false·ROAD false·SIEGE false | 불변 |

**y46 순변화(리뷰 반영):** 세 쌍 합계(분모 144=3쌍×48런) **110/144 → 112/144, 순 +2런**. GC −22런이
CN +24런을 거의 상쇄한다 — "CN이 48/48로 올랐다"만 읽으면 순변화가 커 보이지만 거의 제로섬이다
(완전한 워시는 아니다).

**siege(y46) admission**: before 0/40 · after 0/40 — `db2a8cb`("세 판 개편")까지 비셋된 **선재
회귀**, 이 플랜이 만든 게 아니다. `_parkSiegeRecovers`(ship 핀의 근거)·`pair-points`의 GC/GN/CN 모두
이 죽은 `admits()`를 **거치지 않는다** — `admits()`를 직접 거치는 수치는 이 0/40 하나뿐이라 위 표는
vacuous하지 않다.

**조명탄 비공허성 (Lane A 미구축)**: `D.flares||0` 합계는 항상 0 — `dyn.alley`에 애초에 `flares` 키가
없다(`crate,shields,blocks,downDir,targetWho,lastCharge,lastMove,round,goalClaim,sleeping,wakeIn,
mateStage`뿐). **이 0은 "쐈는데 안 맞았다"가 아니라 "그 필드가 아예 없다"는 구조적 사실** — Lane A
취소의 재확인일 뿐, y50에 대한 측정치가 아니다.

**강제 사슬(`tools/force-states.mjs y50 y58 y46`, 시드 1, 도달상태 40,000)**: y50 다섯 열(상태
9834·G침묵 2815·+CN 5·+서로소 5·+덮음 5·강제 GC107/GN0/CN5) **완전히 불변**. **y58·y46은
before/after 둘 다 UNFILTERED**(시드 1..5로 확장해도 동일) — brief는 "after에서 풀렸는지 본다"고
했지만 **풀리지 않았다**. 원인: Phase 1이 고친 것은 `C.prefer`/`N.prefer`(어떤 수를 선호하는가)이지
인콘그루언스 스윕 자체(어떤 셀이 살아남는가)가 아니라서, 스윕 결과 불변은 코드 변경 범위상
놀랍지 않다. `force-states`로는 "이 플랜이 강제 사슬을 고쳤다"는 주장을 낼 수 없다 —
`pair-points`의 CN 표현율 상승이 근거이지, `force-states` 쪽 증거는 없다.

**등록 테스트 총량**: `TEST_FROM=1 TEST_TO=1 node engine.test.js`(스위트 전체 실행 없이 총량만)
→ before 389, after **390**. Task 1.C1이 파일 끝에 테스트 하나(`Y46-SIEGE-CN-DISJOINT`)를 붙였다 —
앞 테스트의 인덱스·샤드 배정은 안 바뀐다.

### 예상 방향과의 대조

- y50 불변, y58 C-N만 이동(G-N 불변, Lane B1 블록과 일치), y46 C-N 이동 — **전부 예상대로**.
- **놓친 것**: y46 GC도 같이 움직였다(38→16/48, 부수 효과). siege.N.prefer의 침묵-폴백 분할이 N의
  선호를 넓힌 결과로 보이나, 정확한 기전은 관측-only 태스크 범위 밖이라 추정만 남긴다.
- UNFILTERED가 안 풀린 것은 brief의 은근한 기대와 어긋난다 — 정직하게 보고, 튜닝하지 않는다.

---

## Phase 3 (Task 3.3) — 전체 스위트 델타, 두 grain

**8샤드 after 실행은 이미 완료된 것을 받았다** (`/tmp/cn-after-shards/s0..s7.txt`, 재실행 안 함). 개별
샤드 첫 verdict:

```
s0 FAIL: Y20/Y26-DEMO-SHARED-CLAIM     s4 FAIL: PARK-SHIP-BAR-CALIBRATED
s1 FAIL: CAMP-CROSS-SWEEP              s5 FAIL: PARK-FIVE-FORCED
s2 FAIL: CROSS-REPAIR-P1-SWEEP         s6 ALL PASS 48 (of 390 total; chunked run)
s3 FAIL: CAMP-SHIP-UNMOVED             s7 FAIL: CROSS-DEMO-SEAM
```

### 두 grain

`/tmp/cn-after-names.txt`·`/tmp/cn-after-msgs.txt`를 baseline과 **정확히 같은 추출 규칙**(`FAIL: <name>`
다음 줄부터 첫 `^\s+at ` 스택줄 직전까지, 줄마다 트림+공백 접기, 연속 빈 줄은 하나로 뭉치고 각 줄에
`/`를 붙여 스페이스로 합친다 — `/tmp/cn-baseline-msgs.txt`와 바이트 단위로 대조해 역산·검증한
규칙)로 뽑았다.

- **이름 grain: 델타 0.** `diff /tmp/cn-baseline-names.txt /tmp/cn-after-names.txt` — 무출력.
- **메시지 grain: 델타 0.** `diff /tmp/cn-baseline-msgs.txt /tmp/cn-after-msgs.txt` — **바이트
  단위로 무출력.** `PARK-FIVE-FORCED`(s5)의 등록부 diff payload, `CAMP-SHIP-UNMOVED`(s3)의
  `14 !== 18`을 포함해 **8개 FAIL payload 전부 before/after 동일**하다.

**⚠ 이 델타가 무엇 위에서 잰 것인지 (2026-08-05 보강).** 위 "델타 0"은 참이고 그대로 유지한다 —
좁혀야 하는 건 **그것이 재는 범위**다. `npm run test:fast`도 8-way 개별 샤딩도 fail-fast라 각
샤드가 첫 FAIL에서 죽고, 그 샤드에 배정된 그 뒤 테스트는 **한 번도 실행되지 않는다**. 8개 샤드
각각의 첫-실패 인덱스로 정확히 세면(공식 `(idx−1) % 8`, `engine.test.js`의 `_idx` 순서 그대로):
실행되는 테스트 248개, **미실행 142개 — 등록 390개 중 36%**(샤드별 미실행 수 `[20,21,19,21,
21,20,0,20]`, s0..s7; s6만 전부 초록이라 미실행 0). 즉 위 "두 grain 델타 0"은 **390개 테스트
전체의 델타가 아니라 8개 샤드 verdict의 델타**다 — 정확히 잰 것에 대해서는 참이고 그 문장을
낮추지 않는다, 다만 재는 범위는 이렇게 좁다.

**한 표본으로 확인**: `CN-FIELD-PAIRS`(idx 290 → 샤드 1, 그 샤드는 idx 218의 `CAMP-CROSS-SWEEP`
에서 먼저 죽는다)를 `TEST_GREP='CN-FIELD-PAIRS' node engine.test.js`로 단독 실행하면 base
(`aa761a3`)·HEAD 양쪽에서 **바이트 단위로 동일한 payload로 red**다(`a module declared posed
pairs without being pinned here`, 배열에 `'road'`가 끼어드는 동일 diff). **선재하고 이 플랜과
무관한 red인데, 8-way 샤딩 아래서는 어느 실행에서도 안 보인다.** `Y46-SIEGE-CN-DISJOINT`·
`Y58-ROAD-CN-DISJOINT`(이 플랜이 새로 짓거나 다시 쓴 바로 그 두 게이트)도 정확히 같은
사각지대에 있다 — 아래 절.

**놓친 기대 — 정직하게 보고**: brief는 `PARK-FIVE-FORCED`가 "이번 작업이 착지하며 움직일 것으로
예상"했지만 **안 움직였다.** 다만 raw 샤드 파일 자체는 다르다(`diff /tmp/cn-base-shards/s5.txt
/tmp/cn-after-shards/s5.txt`가 2줄 delta) — 그 델타는 **FAIL 블록보다 앞선, PASS하는
`CAMP-READOUT-HONESTY` 테스트의 진단 출력**에서 난다: y46 리드아웃이
`UNDET(tie x2)[S-C unposed]` → `UNDET[G-S unposed]`로, y58이 `UNDET(tie x3)[G-C,S-C unposed]` →
`UNDET(tie x2)[G-C unposed]`로 바뀐다 — Phase 1의 오라클 걸음 변화가 실제로 스위트 어딘가엔
찍히지만, **두 grain 비교 범위(FAIL payload) 밖**이라 델타에 안 잡힌다. `PARK-FIVE-FORCED` 자신의
등록부 비교는 인콘그루언스 스윕(위 force-states의 UNFILTERED 불변과 같은 이유)에 걸려 안 움직인
것으로 보인다.

`CAMP-SHIP-UNMOVED`(s3)의 `14 !== 18`은 raw 샤드 파일 자체가 **바이트 단위로 완전히 동일** — 이
쪽은 Phase 1과 아예 무관한, 안정적인 선재 red다.

### 두 CN-DISJOINT 게이트가 샤딩 스위트에서 안 돈다 — 원인은 fail-fast 샤딩이지 389→390이 아니다

이 절의 제목은 원래 "389 → 390의 결론"이었다. 그 틀은 오독을 부른다 — 마치 **테스트를 하나
늘린 것 자체**가 사각지대의 원인처럼 읽힌다. 진짜 원인은 위 "두 grain" 절이 이미 보인 것:
**8-way fail-fast 샤딩은 각 샤드 첫 실패 지점 뒤를 구조적으로 실행하지 않는다** — 이건 이
브랜치가 만든 성질이 아니라 스위트 러너가 전부터 갖고 있던 성질이다(390개 중 142개가 이
사각지대에 있다). 파일 끝에 새 테스트를 추가하는 것은 그 사각지대를 **드러낼** 뿐, 만들지
않는다.

`Y46-SIEGE-CN-DISJOINT`(index 390, 파일의 **마지막** `test()`)는 `TEST_STRIDE=8`에서
`(390−1) % 8 = 5`, 샤드 5에 배정된다. 샤드 5는 그보다 훨씬 앞선 `PARK-FIVE-FORCED`(idx 230)
에서 먼저 죽는다(`process.exit(1)`, `engine.test.js:41`). 그래서 **`Y46-SIEGE-CN-DISJOINT`는
`npm run test:fast`로도, 8-way 개별 샤딩으로도 절대 실행되지 않는다.**

**`Y58-ROAD-CN-DISJOINT`도 같은 사각지대에 있다 — 이 문서가 처음엔 놓쳤던 두 번째 게이트다
(2026-08-05 보강).** 바로 Task 1.B2가 다시 쓴 그 게이트다 — §1이 기록한 대로, 옛 걸음에서는
12/24 시드가 green이었는데 인격 오라클이 실제로 지나는 81개 상태에서는 서로소가 0이었다(공허한
게이트였다는 것이 다시 쓴 이유). index **371** → `(371−1) % 8 = 2`, 샤드 2. 샤드 2는 그보다
앞선 `CROSS-REPAIR-P1-SWEEP`(idx 235, "base seeds 19..24" 그룹)에서 먼저 죽는다. 그래서 이
게이트도 `npm run test:fast`·8-way 개별 샤딩 어느 쪽으로도 절대 실행되지 않는다 — Task 1.B2가
"공허성을 고쳤다"고 한 바로 그 수정이, 샤딩된 스위트에는 여전히 안 보인다.

두 게이트 모두 도달하려면 반드시:

```
TEST_GREP='Y46-SIEGE-CN-DISJOINT' node engine.test.js
TEST_GREP='Y58-ROAD-CN-DISJOINT' node engine.test.js
./tools/g.sh 'Y46-SIEGE-CN-DISJOINT'
./tools/g.sh 'Y58-ROAD-CN-DISJOINT'
```

넷 다 확인됨 — `Y46-SIEGE-CN-DISJOINT`: `posed=104 disjoint=104/104 covers=48/104 (recorded,
not asserted)`, PASS. `Y58-ROAD-CN-DISJOINT`: 81/81 서로소(§1 실측), PASS. **후속 세션은 초록
`test:fast`를 이 두 테스트가 커버된다는 뜻으로 읽으면 안 된다 — 매번 `./tools/g.sh`로 따로
조준해야 한다.**

### 프레임 가독성 (`node tools/frame-legibility.mjs`) — 무결성 확인용, y50 조항은 무효

brief의 y50 기대("겨누는 박/안 겨누는 박 두 프레임의 픽셀이 달라야 한다")는 **Lane A 취소로 그린
게 없어 무효**다. 대신 도구가 실제로 다루는 것은 **황소의 fuse 텔레그래프 시계**(`aim.fuse`,
`PARK_ALLEY_TELEGRAPH=3`) — Lane A 조명탄과는 다른, 원래 있던 기능이다:

```
alley    cx:y50   TGT board Δ  4904  hud Δ     0  (armed@8)
alley    Δ  4904  =  3.78 셀  PRESENT
statue   cx:y46   TGT board Δ  6597  hud Δ     0  (armed@0)
statue   Δ  6597  =  3.82 셀  PRESENT
bomb     cx:y20   TGT UNARMED — 시계를 켤 수 없었다   (사람 전용 어포던스, 기존 발견과 일치)
피해 잔광: y46 하트손실 1회·잔광 1회, y52 하트손실 1회·잔광 1회
```

y58(road)은 이 도구에 프로브 항목이 아예 없다(표준 시계 목록에 없음). **도구 자체가 무관한 슬롯에서
크래시한다** — `bomb2`(cx:y22)와 `downed`(cx:y3)는 CLOCKS 목록에, `cx:y25`는 잔광 목록에 있지만
셋 다 로스터에서 이미 제거된 슬롯(`grep -n "id: 'y3'\|id: 'y22'\|id: 'y25'" campaign.js` → 무매치)이라
"no demo anim" uncaught exception으로 죽는다. `tools/frame-legibility.mjs`는 이 플랜에서 **한 줄도
안 바뀌었다**(`git diff aa761a3..HEAD` 0줄) — 선재 결함이고, 이 플랜의 세 셀(y50/y58/y46)과 무관해
고치지 않는다. **결론: 이 도구는 무결성 확인으로만 쓴다** — y50/y46의 시계 자체는 PRESENT로
나오지만, brief가 원래 묻고 싶었던 "조명탄 프레임"에 대한 답은 아니다.

---

## Phase 4 (Task 4.1) — y46 카드 문장

**`tutorial/`는 `.gitignore`(로컬 전용, 저장소 관례)라 이 워크트리(git worktree)에는 애초에
존재하지 않는다** (`test -f tutorial/index.html` → MISSING; 메인 체크아웃에는 있음). brief의
`git add tutorial/index.html`는 애초에 불가능하다 — 트랙되지 않는 파일이다.

**Phase 3의 CN 값(y46 48/48, skip2·skip0 동일)에 따라 brief의 "CN이 48/48이면" 분기가 적용된다.**
아래 문장이 `tutorial/index.html:2367`(메인 체크아웃 경로)에 적용돼야 하는 것 — 이 세션은 파일이
없어 **적용을 못 했다**, 다음 세션(또는 메인 체크아웃에서 작업하는 세션)이 그대로 적용할 것:

```
현행: "CN":{"q":"절반쯤 섭니다 — 내가 더 먼 탈출구를 고르는지가 갈리는 판에서만.","off":true}
변경: "CN":{"q":"노려보는 박에 멈춰 ♥를 지킬지, 더 먼 탈출구로 걸어 가까운 문을 그녀에게 남길지?"}
```

(`off` 제거 — CN이 48/48이라 확신 문장 분기.) 적용 시 `node tutorial/check-doc.mjs`를 반드시
돌리고, `tutorial/`는 gitignore이므로 커밋은 이 편집 없이 그대로(로컬 전용) 끝난다 — **강제
add하지 말 것.**

**⚠ 같은 패스에서 G-C 카드 줄도 반드시 다시 본다 (2026-08-05 보강).** 위 C-N 문장 교체와 정확히
같은 커밋(`2b83dd8`)이 y46의 **G-C도 같이 움직였다** — Task 3.2 표: `38/48(79%) → 16/48(33%)`.
C-N 카드만 고치고 G-C 카드 줄을 그대로 두면, 절반만 맞는 카드를 배송하는 것이다. `tutorial/
index.html:2367` 부근의 G-C 문장을 C-N과 같은 패스에서 찾아, 79%→33%로 떨어진 실측에 맞게
같이 고칠 것 — 이 문서는 그 정확한 새 문장까지는 처방하지 않는다(그건 tutorial 파일을 읽을 수
있는 세션의 몫이다), 다만 **손대지 않고 넘어가면 안 된다**는 것만 여기 못 박는다.

---

## Phase 4 (Task 4.2) — `ship` 판정

### y46: `ship:`을 건드리지 않는다 — 내리는 것도 반대한다 (2026-08-05 재정)

**증거:**
- 채점받는 쌍(`kind: 'm3'` → C-N)이 **24/48 → 48/48**(skip2·skip0 동일, 100% 표현). brief의
  demote 조건("C-N이 48/48이 아니고 충실 완주가 계속 0/48이면")은 **접속사 조건이 둘 다 참이어야
  발동**하는데, 첫째 조건(C-N ≠ 48/48)부터 거짓이라 이 기준으로는 demote 근거가 없다.
- 완주(`걸음 끝`의 `complete`)가 0 → 8로 새로 생겼다 — 사슬이 turn cap 없이 끝나는 사례가 실제로
  늘었다.
- GC −22런(부수 효과, kind m3의 채점 쌍이 아니므로 ship 기준에 직접 안 들어간다)과 세 쌍 합계 순
  +2/144(거의 제로섬)는 **주의 사항으로 기록하되 demote 근거로 쓰지 않는다** — brief의 기준은
  채점 쌍(C-N) 하나이지 세 쌍 합계가 아니다.
- `PARK_SIEGE_SHIPPABLE`(모듈 핀)은 `false` — 그러나 before(`aa761a3`)에도 이미 `false`였다
  (**이 플랜이 내린 게 아니다**, derive-never-assert대로 튜닝하지 않고 그대로 보고). `siege.admits()`
  0/40도 `db2a8cb`부터의 선재 회귀 — 마찬가지로 이 플랜과 무관.
- 위 세 관찰(모듈 핀 false·admission 0/40·GC 하락)은 **로스터 `ship:`과는 다른 층의 사실**이다
  (용어 절 참고) — 모듈 핀이 false라고 로스터 `ship:`을 내리면 (2)와 (3)을 혼동하는 것이고, y46은
  이미 그 상태로(로스터 true, 모듈 핀 false) 라이브였다.

**⚠ 위 층 분석과 별개로, 무게를 안 잰 반대 관찰 둘 (2026-08-05 보강).** 위 분석 자체는 맞고
그대로 둔다 — 다만 결론이 그 증거보다 세게 말했다. 두 가지를 못 보고 넘어갔다:

1. **y46의 "ship 셀"은 인콘그루언스 스윕을 한 번도 통과한 적이 없다.** `tools/pair-points.mjs`가
   찍는 진단 줄(`AA_SLOTS=y46 node tools/pair-points.mjs`)이 base(`aa761a3`)·HEAD 양쪽에서
   똑같이 `filtered false · sweep -1`이다 — **직접 재확인함**. 이 문서 §용어가 "ship 셀"을
   "그 스윕까지 통과한 보드 변형"으로 정의하는데, `sweep -1`은 스윕이 **소진돼 미필터 셀로
   폴백**했다는 뜻이다(정의 그대로 통과가 아니다). 그러니 위 "live = ship" 행은 **두 측정이
   서로를 확인해 주는 게 아니라, 같은 미필터 폴백을 두 번 잰 것**이다 — 안심의 근거로 인용할
   수 없다.
2. **저장소는 이미 반대 판정을 기록해 두고 있다.** `tutorial/index.html` (line 1007 부근,
   `.gitignore`로 이 워크트리엔 부재 — 시도했으나 `MISSING`, 메인 체크아웃 참고)는 y46을
   "①에서 멈춥니다 … `sweep = -1` = 인콘그루언스 후보 소진 … 측정과 `ship` 플래그가 반대"로
   기록한다. 이 플랜이 그 기록을 뒤집을 만큼 세게 재측정한 것은 아니다.

**결론 (2026-08-05, 재정 — 사실은 그대로 두고 주장만 낮춘다):**

> 이 브랜치는 y46 의 로스터 `ship:` 을 건드리지 않는다. 채점 쌍 C-N 은 24/48 → 48/48 로 올랐고
> 충실 완주가 0 → 8 로 생겼다. 내릴 근거로 제시될 수 있는 셋(모듈 핀 `false` · `admits()`
> 0/40 · `sweep = -1`)은 **전부 이 계획 이전의 선재 회귀**라 이 계획이 판정할 대상이 아니다.
> 판정은 별도 조사로 미룬다.

**이 브랜치에서 `ship`을 내리는 것은 반대한다 — 명시.** 이 플랜이 측정한 두 수(C-N 표현율,
완주)는 개선 방향이었다. 위 두 반대 관찰(스윕 폴백·`tutorial/index.html`의 기존 판정)이 그
개선을 무효로 만드는 것도 아니다 — 그것들은 **원인**(개편이 `sweep`/`admits()` 술어 자체를
깬 것, `db2a8cb`부터)과 **효과**(그 결과 이 셀이 실제로 앉는지)를 아직 분리하지 못했다는
사실만 보인다. 그 분리 없이 어느 방향으로도(올리거나 내리거나) 최종 판정을 내리는 것은 이
브랜치의 측정 범위를 넘는다 — `siege.admits()`/`PARK_SIEGE_SHIPPABLE`/인콘그루언스 스윕은
**이 플랜과 무관한 별도의 기술 부채**로 남겨 별도 조사가 맞다.

### y50 · y58: 에스컬레이션 없음

둘 다 로스터 `ship: false` 미리보기 그대로이고, `PARK_ALLEY_SHIPPABLE`/`PARK_ROAD_SHIPPABLE` 둘 다
before/after `false`로 불변 — **`true`로 뒤집힌 적 없다.** brief의 승격 4관문(시드 강건성
`PARK-SHIP-SEED-ROBUST` ≥ 10/12 포함)을 물을 필요가 없다 — 이 계획 범위에서는 그냥 그대로 둔다.

---

## 부록 — 남은 갭 (이 계획 범위 밖, 후속 계획으로)

- y58의 G-N(Lane B1)은 여전히 손 안 댐(`road.admits()` 붕괴로 블록).
- `siege.admits()` 0/40(`db2a8cb`부터)과 `PARK_SIEGE_SHIPPABLE` false는 y46 라이브 판정과 별개로
  남은 진짜 결함 — 후속 조사 필요.
- `tools/frame-legibility.mjs`의 죽은 슬롯 참조(y3/y22/y25)는 이 플랜과 무관한 선재 결함, 고치지
  않았다.
- y20의 APP≠ENGINE 오라클 불일치(Task 2.1 부수 발견)도 이 플랜과 무관한 선재 결함, 고치지 않았다.
