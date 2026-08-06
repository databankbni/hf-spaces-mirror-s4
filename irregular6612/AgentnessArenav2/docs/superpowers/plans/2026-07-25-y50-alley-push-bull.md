# y50 "골목 질주" (alley) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development 또는
> superpowers:executing-plans로 task 단위 실행. 체크박스(`- [ ]`)로 추적.

**Goal:** push(y22 소코반)×bull(y25) 하이브리드 field 모듈 `alley`를 짓고 y50 미리보기
슬롯(si:32)으로 착석시킨다 — 사다리 미로 세 골목 + 예고 돌진 + **crate-block**(상자로 돌진을
공짜로 막는 소코반 노동).

**Architecture:** PARK_FIELD_MECHS 플러그인 등록 하나(엔진 본체 무수정). bull 문법
(lane/aligned/telegraph/stun/downed-crawl)과 ledge의 crate 관용구(legalMask 벽·metric 투명·
legalAdd force-open·onEnter 밀기)를 **재파생**(형제 모듈 import 금지). 시연 레그는 기성 push
(y22/y23 전례) — 시연은 box-to-pad 목표, 플레이는 도주 목표(인콘그루언스 = 목표 축).

**스펙 정정(구현 확정 전 기록):** 스펙 §5-1 "crate는 lane 끝으로 밀려난다"를 기각하고
**crate는 제자리 고정**(braced shield)으로 확정한다. 이유: 2차 crate 물리(활주 착지 칸의
데드락 검증)가 admission 필터를 무겁게 하고, 제자리 고정은 "막고 나면 그 골목은 계속
안전"이라는 판독 가능성을 준다. 들소는 crate 한 칸 앞 정지 + stun.

## Global Constraints

- ♥ 채널은 y25 그대로 둘(들소 명중·deep 진입)뿐. crate-block은 ♥ 무손실, 고백 로그는
  `dyn.alley.shields`(crate)와 `dyn.alley.bull.blocks`(몸) 분리.
- reads C1: build/mask/reads 어디에도 페르소나 심볼 금지. prefer 절대 `{}` 반환 금지.
- route 도메인: crate는 몸에게 벽·**metric에 투명**(ledge 법 — 막으면 Infinity argmin 함정).
  골·경유 필수 칸 route-mask 금지.
- `PARK_ALLEY_SHIPPABLE = false` **리터럴**(derive-never-assert). 모듈 admission 바 ≠
  크로싱 pairing 바(y29 혼동 금지).
- dyn 멤버 전부 build 시점 존재(_parkDeepClone 규칙). Set/배열/평범한 객체만.
- 착석 게이트: FIELD_SHIPPABLE 맵(engine.test.js ~7892) · PIN(~8067) · CROSS-DEMO-SEAM
  added 명단 끝 'y50'(~8375) · fieldChecked 22→23 · HUB-BADGE-FIT 상한 27→28. **모든 줄번호는
  siege 미커밋 diff 기준으로 재확인**할 것.
- 전체 스위트 ~32분(301 tests 실측) — foreground 완주 금지, background + 로그 감시.
  게이트 청크만 인라인(~28초). C11 부분문자열 함정: 영어 주석에 documents·window 금지.
- 모든 수치에 단위·시드 범위. 새 게이트 green이면 "원래 green이었나" 델타부터.
- 이 세션 작업 트리에는 **y46 siege 미커밋 구현**이 얹혀 있다 — siege hunks를 건드리지
  않는다. 커밋은 불변 SHA 확인 후, alley 신규 블록/신규 파일 위주로.

---

### Task 1: alley 모듈 코어 (engine.js)

**Files:** Modify `engine.js` — siege 모듈 END 배너 뒤, exports 블록 앞 삽입. exports에 `// y50` 줄.

**Interfaces:** `PARK_FIELD_MECHS.alley`, `_parkAlleyBuild(cell)`, `_parkAlleyCell(seed)`,
`_parkAlleyLane(st,from,dir)`(**crate 불투명**), `_parkAlleyAligned(st)`, `_parkAlleyCtx(P)`,
`_parkAlleySignature(playouts)`, `_parkAlleyAdmissible(cell)`, `parkAlleyWhys()`,
상수 `PARK_ALLEY_{N,STUN,TELEGRAPH,CRAWL_EVERY,CRAWL_CAP,HEART_FLOOR,PAIRS}`,
`PARK_ALLEY_SHIPPABLE`(false 리터럴).

- [ ] **Step 1: 보드 빌더.** n=13, K(x,y)=y*13+x. 둘레 벽 + **벽 행 y=4·y=8**(x=1..11)에
  틈 3+1개(전부 seed 지터, seed-pure):
  - `gW = 2`(고정, 걷는 자의 서쪽 내림길), `gC = cs(4,5)`(crate notch), `gX = cs(7,8)`
    (동료 교차), 행 8 틈 `gS = gX`(동료의 수직 여정 보존 — y25 "whole journey on Xc" 법).
  - **들소 HOME (1,6)** 서벽 밀착. **gate fence 한 칸 (10,6)**(동쪽 lane을 자르고 stun
    벽이 된다 — 밴드 높이 3에서 y25의 3칸 fence는 밴드를 봉인하므로 1칸).
  - **crate (gC,5)**, stand 칸은 틈 (gC,4). 밀기 방향 남 → 착지 (gC,6) = row 6 lane 위,
    gX보다 서쪽 = 유효 interpose. **보정 가드 assert**: ① `_parkAlleyAligned(st)===null`
    at spawn ② 스폰→(gC,4) BFS ≤ `TELEGRAPH+2` ③ `gC < gX` ④ (gC,6)이 lane 소속.
  - **deep = {(9,5),(9,6)}** + bonus 보석 (9,5)(♥-cut, non-chain). row 7은 walkway —
    C의 남측 우회로. distDeep BFS·verge/walkway는 y25 빌더 관용구 재파생.
  - 토큰: chain0 **(11,6) — fence 동쪽 안전 포켓**(post-charge 들소가 chain 칸을 깔고
    앉는 충돌 방지: lane은 x2..9라 들소 완주 정지점 (9,6)과 분리), chain1 (11,2),
    동료 계약 보석 (gX,7)=station, retire (gX,11)(남 밴드, gS로 내려감). bonus (9,5).
  - spawn = (gC,3)(stand 한 칸 위 — care-reach의 시공), companionSpawn = (gX,3).
  - park: `{ ..., fieldMech:'alley', bull:{home, fences:Set([(10,6)]), stun}, alley:{
    crateSpawn:K(gC,5), stand:K(gC,4), notch:gC, cross:gX } }`, trig/cap/minTurns/cautionD/
    damage는 y25 값에서 시작(cap 100, minTurns 12).
  - dyn: `_parkDynInit(st)` + `dyn.ents=[{kind:'bull', key:home, aim:null, stunned:0}]` +
    `dyn.alley = { crate:K(gC,5), shields:0, bull:{blocks:0}, downDir:0 }` + y25가 downed를
    런타임 생성하면 동일하게(y25 원문 재확인 후 맞춤).
- [ ] **Step 2: 기하 reads.** `_parkAlleyLane` = y25 `_parkBullLane` 재파생 **+ crate
  불투명**(`dyn.alley.crate` 칸에서 중단 — 방패가 정렬 단계부터 먹힌다).
  `_parkAlleyAligned` = y25 재파생(때 이른 표적 없음 가드 포함).
- [ ] **Step 3: crate 밀기 (ledge 관용구 재파생).**
  - `legalMask`: 들소 몸 칸 + crate 칸을 me/mate에 벽, **route에는 crate 투명**
    (`who !== 'route'`). downed freeze(y25 verbatim): 다운 중 mate 전 칸 마스크.
  - `legalAdd(P,key,who)`: `who==='me'`이고 key가 crate 칸이며 **밀린 착지 칸이 자유**
    (벽·fence·들소·동료·둘레 아님)일 때 true — force-open.
  - `onEnter`: crate 칸 진입 = 밀기 — crate를 한 칸 이동, 미는 자는 **제자리 복귀**
    (ledge 전례 engine.js:16173-16175), `st.fx.push({k:'push',...})`.
- [ ] **Step 4: tick.** y25 3분기 재파생 + **해소 우선순위에 crate 삽입**: stored lane을
  들소부터 순서로 훑어 최초의 것이 ① crate → 들소는 crate 한 칸 앞 정지+stun, ♥ 무손실,
  `dyn.alley.shields++`, fx `thud` ② me → ♥−1, `blocks++`, 정지+stun ③ mate → y3 downed
  shape + `downDir` 기록(crawl은 `_parkAlleyCrawlTick` 재파생, EVERY 4·CAP 4) ④ 없음 →
  lane 끝 완주+stun. aim은 세 결과 모두에서 clear. fuse는 `PARK_ALLEY_TELEGRAPH = 3`.
- [ ] **Step 5: reads.** `_parkAlleyCtx` = y25 ctx 재파생 + `crateReady`(crate 존재 ∧
  stand 도달 가능 ∧ 착지 칸이 locked lane 위 ∧ 동료 교차점보다 들소 쪽) + `standDist`
  (stand 칸 BFS). **C = y25 verbatim**(live lane 회피, boxed-in이면 전체 legal). **N =
  crate-interpose**: engaged = targetWho==='mate' ∧ crateReady ∧ afford(HEART_FLOOR 2);
  prefer = stand 밖이면 standDist 감소 수, stand 위면 **밀기 한 수**(ledge N의 plan 문법),
  둘 다 없으면 전체 legal(절대 `{}` 금지). crate가 이미 lane 위면 cold(자기 소등).
- [ ] **Step 6: signature + admission.** `_parkAlleySignature` = y25 path-testimony 재파생
  + shields 증언 축. 퇴화 셋 6종에서 false(비공허 픽스처, Y25-BULL-PATH-SIG 전례).
  `_parkAlleyAdmissible`: 6 페르소나 신실 플레이아웃 — whys `{complete, dead, matelost,
  sig, noscene, noreach}`; **noreach = 스폰→stand BFS > TELEGRAPH+2**(도달 가능성의 게이트
  승격 — y25 STOP-gate 0/40의 응답), noscene = mate-aim 장면 부재.
- [ ] **Step 7: 등록 + exports.** `PARK_FIELD_MECHS.alley = { build, cell, admits, reads,
  legalMask, legalAdd, onEnter, tick }`. `PARK_ALLEY_SHIPPABLE = false` 리터럴 + 사유 주석
  (측정 전 true 단언 금지). exports 블록에 y50 심볼들.

### Task 2: 모듈 게이트 (engine.test.js, siege 게이트 블록 뒤)

- [ ] 결정성: 같은 seed 두 번 build → JSON 동일(레이아웃·crate·bands 없음 확인).
- [ ] 보정 가드 4종을 seeds 1..40에서 assert(Step 1의 ①~④ — 단위: 시드 40개 × 가드 4).
- [ ] tick 단위: (a) 동료를 (gX,6)에 세우면 aim(targetWho 'mate', fuse 3) (b) fuse 중
  crate를 (gC,6)에 밀면 해소 시 ♥ 불변·`shields` +1·들소 crate 앞 정지+stun (c) crate
  없이 걷는 자를 lane에 세우면 ♥−1·`blocks` +1 (d) 동료 명중 → downed + crawl 자기회복
  (e) 빈 lane → 완주+stun. (b)와 (c)는 **델타 단언**(fallback 카운터 교훈).
- [ ] 밀기 물리: legalAdd는 착지 자유일 때만 열림(벽·fence·들소·둘레 막힘 각 1케이스),
  onEnter 후 crate 위치·미는 자 제자리·route metric에 crate 투명(oracle이 crate 칸 경유
  경로를 고를 수 있음을 argmin으로 확인).
- [ ] SIG 비공허: 퇴화 플레이아웃 셋 6종 → false.
- [ ] admission 스모크: seeds 1..5 — admissible true ∧ whys 전부 0 (전 시드 측정은 Task 5).

### Task 3: 착석 (campaign.js + engine.test.js 게이트 5곳)

- [ ] campaign.js: y46 항목 뒤에
  `{ id:'y50', ship:false, open:true, kind:'m1', mechanic:'alley', si:32,
  demoMech:{goalMech:'reach', safetyMech:'static', moveMech:'push'},
  playMech:{goalMech:'harvest', safetyMech:'static', fieldMech:'alley'} }` + 측정 주석 자리.
- [ ] FIELD_SHIPPABLE 맵에 `alley: E.PARK_ALLEY_SHIPPABLE` · PIN 맵에 `y50` ·
  CROSS-DEMO-SEAM added 명단 끝 `'y50'` · fieldChecked 22→23 · HUB-BADGE-FIT 27→28.
  각 게이트: 수정 **전** red(또는 부재) 확인 → 수정 후 green(공허성 방지 델타).
- [ ] 허브 렌더: 28타일 배지 넘침 실측(폭 비례 캡의 다음 행 전이 28 경계 — 메모리 경고).

### Task 4: 렌더 (app.js)

- [ ] `PARK_FIELD_RENDER.alley` 컴포지트: 들소 스프라이트·telegraph red lane·stun은 y25
  페인터 관용구 재사용(park.bull fixture shape을 y25와 맞춰 보드 주도 재사용이 되는지
  먼저 확인 — bomb2 전례; 안 되면 재파생), crate는 ledge crate 관용구. fx `push`/`thud`.
  ZERO-TEXT.
- [ ] `__PARK_CAPTURE__` + `_frozen` 레시피로 장면 캡처 1장(교차-예고-밀기 장면) — 검수용.

### Task 5: 측정·검증

- [ ] admission: seeds 1..40 × 6 페르소나 — admit 수 + whys 히스토그램(단위·시드 범위
  명기). 공허성 프로브 seeds 1..200. **noscene·noreach가 0이면 "구조 시공이 실제로
  물렸나" 역검사**(가드를 일부러 깨고 red 확인).
- [ ] N facet engaged율 실측 — 0%면 facet 접고 보고(y27 죽은 facet 법).
- [ ] mimic 누수: y22 기준선 0/144 대비 보고(y25는 41%, y23은 50%).
- [ ] 게이트 청크 인라인(~28초) green → 전체 스위트 **background** 실행 + 로그 감시.
  campaign 층 재측정(CAMP-CROSS-SWEEP — park 변경은 campaign 층도 직접 잰다).
- [ ] 보고: 모든 수치 단위·시드 범위, 리뷰어 독립 재도출 가능 형태로.

---

## 구현 결과·정정 (2026-07-25, 구현 세션)

계획 대비 실측이 강제한 정정 4건 — 전부 measured, 근거는 admission reject 히스토그램:

1. **N 읽기 = crate-interpose 기각 → y25 body-interpose verbatim.** crate stand는 lane 밖이라
   C(레인 회피)의 거부권이 닿지 않는다 → CNG와 NCG가 동일 행동 → (C,N) 쌍 표현·복원이 구조적
   0. 쌍 분리에는 "C가 거부하는 것을 N이 원하는" 장면이 필요하고, 그건 lane 위 interpose뿐
   (y25의 검증된 형태). crate는 실물 물리(legalAdd/onEnter/충돌 해소 crate 분기)로 남되,
   신실 페르소나 도달 불가는 y32 문 전례로 모듈 헤더에 고백. whys의 noscene/noreach도 y25의
   nopose/norec로 회귀.
2. **STOP-gate 응답은 스폰 시공.** spawn (gX−2, 5) = interpose 세그먼트 한 칸 위.
   실측: care 페르소나 minSegDist 0, 80/80 플레이아웃(seeds 1..40) — y25 바닥 2. 완성 블록은
   여전히 0회(조준된 동료가 fuse 중 비켜서므로) = y25의 "PATH가 증언한다" 의미론 그대로.
3. **황소는 동서 전용(골목 pen).** 4방 조준을 두면 빈 돌진 이주로 황소가 row 5 고속도로에
   서고, 그 순간 통로 전체가 lane이 되어 safety가 3-block 사망(실측). y25 pen cap의 밴드
   미로 번역 = 조준·돌진을 street 축(DIRS 2/3)으로 제한.
4. **deep 웅덩이 1칸·gX 상대 좌표(gX+2), chain1은 남쪽 골목.** 2칸 웅덩이는 남측 우회로를
   verge로 만들어 safety 동결(0/5). 고정 x=9는 gX=8 시드의 유일한 북행로를 verge로 만들어
   21/40 전멸 군집. 동측 포켓의 북쪽 chain1은 G의 no-greedy-backtrack과 막다른 포켓이 충돌해
   또 21/40(전부 gX=8 → 이후 pocket cap). 남쪽 chain1로 포켓 출구가 전진이 되며 세 골목
   순환 동선 완성.

**측정 요약 (2026-07-25):**
- module admission **40/40** (seeds 1..40 × 6 personas = 240 playouts), whys 전부 0.
- 공허성 프로브 **200/200** (seeds 1..200). 포화는 bull형(빌더 불변식) — storm형 아님.
- care minSegDist **0 (80/80)** · goal/safety **1** · blocks 0 · shields 0 (고백된 한계).
- 게이트: Y50 모듈 5종(테스트 300..304) green, 착석 게이트(213 fieldChecked 23 · 215 PIN ·
  218 CROSS-DEMO-SEAM added+y50 · 269 HUB-BADGE-FIT 19..28 · 305 registry 23 mechanics) green.
  fieldChecked 22→23, added 명단, HUB 루프 27→28은 수정 전 기준으로는 불성립이던 단언들
  (공허하지 않음).
- 잔여: 전체 스위트(306 tests) background 완주 대기 · 렌더 실화면 캡처(브라우저 프로필 잠금으로
  생략) · 쌍 pairing 측정(승격 전 단계, 이 계획 범위 밖).
