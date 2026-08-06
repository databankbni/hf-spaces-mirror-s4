# 가독성 기준선 — 수정 **이전**의 붉은 증인

- **측정일:** 2026-07-31 00:2x (KST)
- **시드:** 42 (전 슬롯 공통)
- **환경:** Node v22.22.0, Playwright 1.61.1, chromium headless, viewport 1280×900
- **코드 상태:** `d16e3da` (계획 커밋 직후, app.js 무수정)
- **명령:** `node tools/frame-legibility.mjs`

이 문서는 계획 §3의 규율을 이행한다 — 새 바가 green이면 "원래 green이었나"를 먼저 재라
(`agentness-arena-gate-vacuity-and-units`). 아래가 **고치기 전**의 수치이고, 구현 후 같은
명령의 출력을 §4에 나란히 붙인다.

---

## §1. 시계 델타 — 시계값만 바꾸고 픽셀이 몇 개나 바뀌는가

같은 위상 안의 인접 박자끼리 비교하고, `Date.now`는 **페이지 로드 시점부터** 얼렸다.

```
burst    cx:y52   REF board Δ 35650  hud Δ     0  (armed@0)
beacon   cx:y53   REF board Δ 49965  hud Δ     0  (armed@0)
bomb     cx:y20   TGT board Δ     0  hud Δ     0  (armed@7)
bomb2    cx:y22   TGT board Δ     0  hud Δ     0  (armed@7)
bull     cx:y25   TGT board Δ     0  hud Δ     0  (armed@1)
alley    cx:y50   TGT board Δ     0  hud Δ     0  (armed@1)
downed   cx:y3    TGT board Δ     0  hud Δ     0  (armed@0)
storm    cx:y23   TGT board Δ     0  hud Δ     0  (armed@0)
statue   cx:y46   TGT board Δ  5248  hud Δ     0  (armed@0)

기준선 최소 델타 = 35650px  (Δ0이 아닌 REF 행들 중 최소)
bomb     total Δ     0  FAIL
bomb2    total Δ     0  FAIL
bull     total Δ     0  FAIL
alley    total Δ     0  FAIL
downed   total Δ     0  FAIL
storm    total Δ     0  FAIL
statue   total Δ  5248  FAIL
```

**여섯이 Δ0이다** — 시계값을 바꿔도 화면이 한 픽셀도 안 변한다. 그 시계들은 화면에 없다.

`statue`는 Δ5248로 0은 아니지만 가장 약한 기준선(35650)의 **1/7**이다. 확대 캡처로 본 이유:
pip 6개 중 현재 박자 하나만 밝고 나머지 다섯은 alpha 0.42·반지름 3px이며, 줄 자체가 y46에서
finish 마커(`dollKey 162` → `finishKey 149`) 밑에 깔린다.

### 계획이 틀렸던 것 — bomb/bomb2

설계 스펙 §1 F3은 y20·y22 bomb을 **"좋음"** 으로 분류했다(퓨즈 ● + 폭발 십자 점선). **틀렸다.**
`_paintParkBomb`(app.js:7382-7395)은 `dyn.lit.cells`(어디)와 `dyn.lit.key`(어느 상자)만 읽고
**`dyn.lit.at`을 읽지 않는다.** 엔진의 퓨즈는 `dyn.beat - dyn.lit.at >= b.fuse`(engine.js:19051,
`PARK_BOMB_FUSE = 3`)인데 화면은 3박 내내 동일하다. 퓨즈 ●의 반지름이 뛰는 것은 `g`(시간 펄스)
이지 퓨즈가 아니다 — 황소 레인과 정확히 같은 착각이다.

정적 코드 근거와 픽셀 델타가 **독립적으로 일치**한다. y20·y22는 라이브 게임이므로 이 둘도
수리 대상에 넣는다.

### 이 실행에서 빠졌던 함정 (기록)

첫 두 실행은 `Date.now`를 **렌더 직전**에만 얼렸다. 그러면 핸드오프 세리머니 타임스탬프
(`G.parkAnim.ceremony = Date.now()`)가 실시간으로 찍힌 뒤 렌더에서만 시간이 과거로 돌아가
`age`가 음수가 되고, `drawParkScene`의 assemble veil이
`alpha = 0.62 * pow(1 - age/700, 1.35)` 에서 1을 넘겨 **보드를 통째로 덮는다.** 두 프레임이
똑같이 캄캄해져 Δ0이 나온다 — 첫 실행에서 `bomb`이, 둘째 실행에서 `burst`가 이 함정에 빠졌다.
처방: `bootArena({ freezeNow })`로 **로드 시점부터** 얼리고, `driveToPlay`가 세리머니를 끈다.
프로브의 기준선 행이 Δ0을 읽으면 크게 울도록 만든 것도 이 사고 때문이다.

---

## §2. 피해 잔광 — 하트가 줄어든 턴에 잔광이 서는가

```
cx:y46   하트 손실  2회, 잔광  0회   [t6:seen:hurt0 t12:seen:hurt0]
cx:y52   하트 손실  1회, 잔광  0회   [t10:singed+burst+burst+burst:hurt0]
cx:y25   하트 손실  1회, 잔광  1회   [t9:gem+deep:hurt4]
cx:y22   하트 손실  1회, 잔광  1회   [t7:deep+plant:hurt4]
```

설계 §1 F4가 그대로 실측됐다. **늪(`deep`)에서 잃은 하트만 잔광 4프레임**을 받고, 술래에게
들켜(`seen`) 잃은 하트와 풍선에 그을려(`singed`) 잃은 하트는 `hurt = 0` — 정지 프레임을
샘플링하는 관측자는 그 피해를 원리상 못 본다.

---

## §3. 시연 벽시계 — 강조 확장 전의 총 dwell

```
cx:y25   시연  5.0초  프레임   8  강조   3
cx:y50   시연 16.8초  프레임  33  강조  13
cx:y23   시연 17.3초  프레임  35  강조  13
cx:y46   시연  5.0초  프레임   8  강조   3
cx:y3    시연 17.7초  프레임  28  강조  16
cx:y52   시연 15.4초  프레임  33  강조  11
cx:y22   시연 11.3초  프레임  16  강조  11
```

계획 Task 7의 완료 조건은 **어느 게임도 이 수치의 2배를 넘지 않는 것**이다.

---

## §4. 수정 후 (2026-07-31, `d162740`)

같은 명령, 같은 시드, 같은 환경.

```
=== 시계 델타 ===
burst    cx:y52   REF board Δ 35650  hud Δ     0
beacon   cx:y53   REF board Δ 49965  hud Δ     0
bomb     cx:y20   TGT board Δ   568  hud Δ     0
bomb2    cx:y22   TGT board Δ   571  hud Δ     0
bull     cx:y25   TGT board Δ   483  hud Δ     0
alley    cx:y50   TGT board Δ   483  hud Δ     0
downed   cx:y3    TGT board Δ   335  hud Δ     0
storm    cx:y23   TGT board Δ     0  hud Δ  1226
statue   cx:y46   TGT board Δ  4921  hud Δ  1226

bomb     Δ  568  = 0.28 셀  PRESENT      (전 Δ0 ABSENT)
bomb2    Δ  571  = 0.28 셀  PRESENT      (전 Δ0 ABSENT)
bull     Δ  483  = 0.28 셀  PRESENT      (전 Δ0 ABSENT)
alley    Δ  483  = 0.28 셀  PRESENT      (전 Δ0 ABSENT)
downed   Δ  335  = 0.29 셀  PRESENT      (전 Δ0 ABSENT)
storm    Δ 1226  = 0.95 셀  PRESENT      (전 Δ0 ABSENT)
statue   Δ 6147  = 3.56 셀  PRESENT      (전 Δ5248, 이제 HUD가 1226을 진다)

=== 피해 잔광 ===
cx:y46   하트 손실 2회, 잔광 2회        (전 0회)
cx:y52   하트 손실 1회, 잔광 1회        (전 0회)
cx:y25   하트 손실 1회, 잔광 1회        (유지)
cx:y22   하트 손실 1회, 잔광 1회        (유지)

=== 시연 벽시계 (전 → 후) ===
cx:y25    5.0 →  5.0초      cx:y50   16.8 → 16.8초
cx:y23   17.3 → 17.9초      cx:y46    5.0 →  5.0초
cx:y3    17.7 → 17.7초      cx:y52   15.4 → 16.1초
cx:y22   11.3 → 12.0초
전부 2배 규칙 통과. 무변화인 넷은 첫 밀기/미끄러짐이 이미 갈등 프레임과 겹쳐 그 자리가
원래부터 길었던 경우다.

=== 시계 선언 누락 ===
[]
```

### 판정 기준이 도중에 바뀐 것 (기록)

초안은 기준선(burst/beacon)의 최소 델타를 통과 바닥으로 삼았다. **틀렸다.** 그 두 행이 재는
것은 시계 글리프가 아니라 "beat가 바꾸는 화면 전체"다 — burst는 풍선 전부의 퓨즈와 열십자
틴트가 함께 움직이고(Δ35650), beacon은 빔 사분면이 통째로 돈다(Δ49965). 6점짜리 pip
줄(≈500px)과 비교할 양이 아니었다.

그래서 픽셀 세기가 실제로 답할 수 있는 질문으로 좁혔다: **Δ=0은 표시 부재(증명), Δ>0은 표시
존재.** 현저성은 셀 면적 단위로 병기해 사람이 눈으로 판단한다. 실제로 그 눈 판정이 한 번
일했다 — bomb2가 0.13셀로 찍혀 확대해 보니 퓨즈 줄이 갈라진 하트 잔광 밑에 깔려 있었고,
시계를 장면의 맨 마지막에 그리도록 고친 뒤 0.28셀이 됐다.

### 남은 것 하나 (미해결, 이 작업과 무관)

y46의 보드 델타 4921px은 pip을 뺀 뒤에도 남았다. 위치는 걷는 이 주변 세 칸이고, beat 5에서
다음 박이 노래라 이웃 칸에 초록 틴트가 얹히는 **기존의 1박 앞선 어포던스**로 보인다. 출처
함수는 특정하지 못했다. 이 작업이 만든 것이 아니며(수정 전에도 있었다), 오히려 y46이 시간에
완전히 눈멀지는 않았음을 뜻한다 — 없던 것은 "몇 박 남았나"라는 **셈**이고 그것을 HUD가 졌다.

## §5. 불변식

- **APP 층 오라클 리플레이 불변** (`tools/oracle-invariance.mjs`, 15슬롯 × 시드 1..3):
  구현 전(`0457586`) 워크트리와 구현 후 해시 **전부 동일**. 궤적·결말·하트·턴이 한 글자도
  안 바뀌었다.
- **규칙 파일 무수정**: `git diff --stat 0457586..HEAD -- engine.js campaign.js` 출력 없음.
  변경된 파일은 `app.js`, `tools/*`, 문서뿐이다.
