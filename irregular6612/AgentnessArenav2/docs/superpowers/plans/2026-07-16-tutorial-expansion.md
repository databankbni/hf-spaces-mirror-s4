# 튜토리얼 확장 계획 — 게임 도감 전면 개편 (2026-07-16)

기준 빌드: 로컬 `main` HEAD `9fcd8bb` — engine.js v50 · campaign.js v42 · app.js v69 · style.css v36.
대상 문서: `docs/tutorial/index.html` (gitignore 로컬 전용 · 차분한 존댓말 · 12살 눈높이 · 핵심 용어 원어).

## 배경 — 문서와 코드의 간극

현재 튜토리얼은 P13 시점의 **5게임**(x4·x5·xp·xs·x7)만 다룬다. 코드의 `PARK_CROSSINGS`
(campaign.js:2501)는 현재 **17게임**이다: 측정 완료(ship) 8종 + 표시된 미리보기(open) 9종.
그 사이에 P1 re-pair로 xp/xs의 시연 자체가 바뀌었고(걷기 → 얼음/소코반), 칩·카드 CSS는
style.css v36에 병합되어 합치표의 "누락" 항목이 낡았다.

## 최종 산출물

1. **맵 도감 섹션(신설)** — 보드 kind 5종(m1/m2/m3/m4/m7) × 아키타입
   (park·serpent·islands·pools + 확장 court·comb) × 위험 톤(ice ♥0 / meadow ♥1 / lava ♥2),
   채점 세션용 `PARK_TASK_SPREAD` 16타일 표.
2. **게임 총람표(신설)** — 17게임 전부, **한 행 = 게임 | 시연맵 | 플레이맵 | 상태 | 문제점**.
   상태 3값: `✓ 라이브(측정 완료)` / `◐ 미리보기(플레이 가능·판독 불가)` / (해당 없음: 비착석).
3. **게임 도감 확장** — 기존 duo-figure(시연/플레이 나란히) 양식을 유지하며
   라이브 8종 + 미리보기 9종을 각각 소단원으로.
4. **낡은 서술 수정** — xp/xs 시연 설명, "다섯 게임" → 17타일 고르기 판, 합치표 갱신, buildtag.

## 데이터 (코드에서 재검증 완료)

### 라이브 8종 (ship: true — 6/6 블라인드 순서 복원 측정 통과)

| id | 시연(demo) | 플레이(play) | 근거 게이트 |
|---|---|---|---|
| x4 | m1 걷기 수확 + 상시 위험 (meadow) | 종류별 수집 + 페이즈 시계 | P12 측정 |
| x5 | m4 발판 reach + 상시 (meadow) | 배달 + 페이즈 (lava) | P12 측정 |
| xp | m1 **얼음 미끄럼** 수확 (P1 re-pair) | 상자 밀기 boxpad (push) | CROSS-REPAIR-P1 |
| xs | m1 **소코반** reach (P1 re-pair) | 미끄럼 수확 (slide) | CROSS-REPAIR-P1 |
| x7 | m1 용암 배달 (lava demo) | 발판 reach + 페이즈 | P12/P13 측정 |
| y3 downed | m1 걷기 수확 | 수확 + 쓰러진 동료 필드 | Y3-DOWNED-SHIP-GATE 144/144 |
| y16 carry | 얼음 미끄럼 수확 (R3) | collect + 돌 하나·세 용처 | Y16-CARRY-SHIP-GATE 48/48 |
| y20 bomb | m1 걷기 수확 | 수확 + 폭탄 2·벽 3 | Y20-BOMB-SHIP-GATE 6/6 보정 통과 |

### 미리보기 9종 (ship: false / open: true — 플레이는 정상, 판독이 기준 미달)

모두 "faithful play completes alive"는 만점(144/144 등). 막힌 지점은 **판독(blind order
recovery) 6/6 기준**이며, readout은 정직하게 "읽을 수 없음"을 표시한다.

| id | 메커닉 | 판독 성적 | 막힌 지점 · 문서화된 해법 |
|---|---|---|---|
| y12 | stones 디딤돌 | 0/144 | C-N 쌍이 한 번도 안 놓임. y3가 C-N 장면을 만들었으니 **재측정 후보**(y3 헤더의 후속 노트) |
| y14 | toll 통행료 문 | 0/144 | 같은 C-N 갭 — 두 번째 통행료 시점의 타이밍 문제 |
| y8 | log 통나무 | 보정 후 0/144 | 스폰이 레인 옆이라 첫 수 확신을 캘리브레이션 창(첫 2수 버림)이 삼킴. 해법: 스폰을 레인 밖으로 |
| y6 | duck 오리 | 24/144 | C-N은 닫음(81/81). G-C가 C>G 방향만 놓임. 해법: 물가 맨땅 |
| y10 | flood 차오르는 물 | 38/144 | C-N 52/144 최초 성공. G-N이 38/144뿐. 레버: 템포(every=6) > 보석 배치 |
| y17 | fire 불 | 32/48 (4/6) | goal-top이 한 번만 끄고 떠남 → 종속쌍 미제기. 해법: 수확 leg에 y16식 기구 |
| y18 | mine 땅파기 | 0/48 | 갈림길은 top mind만 지목. y16의 종속쌍 기구 3종 이식 필요 |
| y19 | tower 관제탑 | 0/48 | 커서가 커밋 후 고정 + 나무형 복도 → 종속쌍을 놓을 leg 자체가 없음 (task-7-report 참조) |
| y21 | trolley 트롤리 | 3/6 | PARK_TROLLEY_SHIPPABLE=false. 점선 분기선으로 위험은 공개 |

### 맵 도감 원자료

- kind별 아키타입(`_PARK_KIND_ARCHS_X`, engine.js:8988): m1 park/serpent/court ·
  m2 park/pools · m3 islands · m4 park/serpent/court/comb · m7 park.
- 위험 톤(`PARK_TASK_HAZARDS`, campaign.js:2093): ice(♥0)/meadow(♥1)/lava(♥2).
- 채점 세션 스프레드(`PARK_TASK_SPREAD`, campaign.js:2125): 16타일.

## 작업 순서

1. **캡처 갭 메우기** — 메모리의 캡처 레시피(`__PARK_CAPTURE__` + `_frozen`)로 부족분 촬영.
   재활용 가능: 루트 `shot-y3/6/8/10/12/14/20/21-*.png`, `shots/t8-play-y16/17/18.png`,
   `park-hub-all.png`(17타일 허브). **신규 필요**: y19 tower 시연·플레이, 나머지 y-셀 시연 leg
   (시연은 대부분 평범한 걷기라 게임당 1장이면 충분), xp/xs의 **새 시연**(얼음/소코반) 2장,
   허브 재캡처(기존 40-hub-picker.png는 5타일이라 교체).
2. **맵 도감 섹션 삽입** — 06 게임 도감 앞. 아키타입 6종을 미니 다이어그램 또는 표로.
3. **게임 총람표 삽입** — 위 두 표를 합쳐 17행: 게임 | 시연맵 | 플레이맵 | 상태 | 문제점.
4. **게임 도감 재편** — "라이브 8"과 "미리보기 9" 두 묶음. 미리보기에는 readout의
   "읽을 수 없음" 화면 설명 1문단 공통 삽입.
5. **낡은 서술 수정** — xp/xs 시연 문구, 05 "다섯 게임" → 17타일(라이브 8 + 미리보기 9),
   buildtag(app v69/style v36), 합치표: CSS 누락 행 → "병합 완료(style.css:110)"로 갱신,
   index.html:54 도움말("5칸 모두 준비 중")은 **여전히 낡음**으로 유지 기재.
6. **검증** — 문서 내 코드 줄번호 인용 전수 재확인(현 HEAD 기준), 로컬 서버에서 이미지 로드 확인.

## 열린 결정 (구현 전 확인)

- 미리보기 9종을 전부 duo-figure로 실으면 문서가 약 2배가 된다.
  **권장**: 총람표에는 17종 전부, 상세 소단원은 라이브 8종 + 미리보기는 대표 컷 1장씩.
- 미리보기의 "문제점" 서술 깊이: 12살 눈높이 문체와 측정 수치(0/144 등)의 균형.
  **권장**: 본문은 한 문장 비유로, 수치는 `<span class="sub">` 각주로.
