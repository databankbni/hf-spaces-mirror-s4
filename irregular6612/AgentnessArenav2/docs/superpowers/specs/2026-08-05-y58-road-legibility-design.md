# y58 흐르는 도로 — 화면 판독성 + NPC 결함 수리 (L1+L2) Design Spec

**Date:** 2026-08-05
**Status:** APPROVED
**Source:** /Users/bagjuhyeon/.gstack/projects/iamseungpil-agentness-arena/bagjuhyeon-main-design-20260805-104115.md

## Problem Statement

사용자가 y58("흐르는 도로") 판을 플레이하고 아홉 가지를 지적했다: 도로가 짧다, 장애물이 안
움직인다, 자동차 그림이 어색하다, 빨간 블록이 뭔지 모르겠다, 신호등이 작동을 안 하는 것 같다,
5칸 중 3칸만 차선이다, 깜빡이가 없다, 실선이 없다, 위험 표시가 없다.
[출처: office-hours §Problem Statement]

이 아홉은 미관 요청 목록이 아니라 하나의 문제가 낸 아홉 개의 증상이다 — 화면이 엔진의 진실을
안 말한다. 그중 하나(장애물)는 화면 문제가 아니라 측정을 오염시키고 있는 실제 결함이다.
[출처: office-hours §Problem Statement]

세션 중 실측(2026-08-05, 읽기 전용 스윕 2회 + 캡처 2장)이 이를 뒷받침한다:
- NPC 동결 — 시드 1..24 순수 stay 40턴 표본(960 턴-스텝)에서 NPC는 24/24 시드 전부 정확히
  턴 5에 마지막으로 움직이고 이후 바닥 행에 얼어붙는다. 두 NPC가 같은 칸에 영구히 겹치는
  시드가 7/24(29.2%)다. [출처: office-hours §세션 중 실측 측정 1]
- 결함-탈락 상관 — 겹침 7개 시드는 `_parkRoadAdmissible` 탈락 10개 중 7개와 정확히 일치한다
  (겹침∩탈락=7, 겹침∩통과=0). 인과는 미확정이나 상관은 7/7이다. [출처: office-hours §측정 2]
- 화면 — 빨간 드럼 밴드가 핍 줄과 시각적으로 안 이어지고, 6점 핍은 보드 상단에 반쯤 잘려
  붙어 있으며, 갓길(x=0·6)에 도로 판인데 공원 벤치·나무가 그려져 있고, 첫 캡처의 차단
  박자에서 `pocket: null`(41.7% null의 실례)이 바로 나왔다. [출처: office-hours §측정 3]

## Non-Goals

- **L3(기하 개조)는 이제 이 spec의 범위 안이다** (2026-08-05 사용자 결정으로 이월 해제).
  보드 12×12, 5차선 연속 배치, 중앙분리대를 모서리 실선/파선으로 대체, 게임 중 실선 구간
  등장, xx 위험 액터, 포켓 후보 `[wi-2, wi+2]` 승격 — 여섯 전부 포함한다.
  이월을 풀 수 있게 된 근거는 **미결 6번이 닫혔기 때문이다**: 실선은 양쪽 도메인을
  구속하되, 차단 박자의 전방 폐쇄는 워커 전용으로 남는다(아래 `### L3` 참고).
  [출처: 사용자 결정 2026-08-05, office-hours §Open Questions 6 해소 블록]
- **층 순서는 그대로 유지한다.** L3를 범위에 넣는 것과 L1·L2보다 먼저 하는 것은 다른
  얘기다. L2가 재측정할 admits 값(14/24 → ?)이 L3 재측정의 기준선이므로 순서를 섞으면
  "무엇이 좋아졌고 무엇이 나빠졌는지 분리가 안 된다"(office-hours가 approach B를 기각한
  바로 그 이유). plan의 Task 순서가 이 제약을 강제한다.
  [출처: office-hours §Approaches Considered B의 Cons, §Recommended Approach]
- 갓길 열의 용도(대피 공간 vs 순수 벽)는 **순수 벽**으로 확정한다 — office-hours
  §Open Questions 3이 미결로 남겼으나, 포켓이 가운데 차선 칸으로 승격되면(L3-6) 갓길에
  대피 기능을 줄 이유가 사라진다. 선례로 flood(17×17)도 벽 비율이 높다.
  [출처: office-hours §Open Questions 3, `engine.js` `PARK_FLOOD_N`]
- office-hours §Open Questions 5(깜빡이가 사람 전용 어포던스가 될 위험)는 L1 범위이지만
  office-hours 문서가 이미 처방(전용 게이트)을 제시했으므로 여기서는 Open Question이 아니라
  아래 `## Testing Strategy`의 확정 항목(PARK-ROAD-BLINKER-HONEST)으로 흡수했다.
- 슬롯 2(같은 `road` 모듈을 kind `m2`로 두 번째 자리에 앉히는 일)는 범위 밖이다 — 슬롯 1(m4)이
  green 판정을 받은 뒤 별도 계획으로 진행한다. [출처: office-hours §Recommended Approach,
  기존 스펙 `2026-08-03-y58-road-design.md` §12]
- `moveMech: 'drive'` 동사화는 범위 밖이다 — 필드-동사 seam은 의도적으로 분리돼 있다.
  [출처: `2026-08-03-y58-road-design.md` §12]

## Motivation

Builder 모드 세션(연구/오픈소스, y58은 논문의 측정 장치)이다. [출처: office-hours 헤더]
이 작업이 단순 미관 이상인 이유 셋:

1. **신호등은 이미 거기 있다, 이름만 없었다.** 차단 박자(`_parkRoadGateBeat`)에는
   `_parkRoadLegalMask`가 워커 앞칸을 실제로 닫는다 — 그게 곧 빨간불이다. 지금의 6점 핍 줄은
   같은 정보를 가장 안 읽히는 방식으로 낸 것뿐이다. [출처: office-hours §What Makes This Cool 1]
2. **실선도 이미 거기 있다.** 중앙분리대는 홀수 행만 벽, 짝수 행은 틈이다 — "못 건너는 구간"이
   이미 규칙에 있다. 화면이 그걸 흰 실선이 아니라 노란 빗금 바(`#ffcf5c`)로 그려서 안 읽힐
   뿐이다. [출처: office-hours §What Makes This Cool 2, 확인: `app.js:8651-8668`]
3. **"5칸 모두 차선"이 포켓을 죽이는 게 아니라 고친다**(L3 전용이지만 L2의 근거이기도 하다) —
   포켓 공식이 이미 "두 차선의 중점"이라 동료를 한 칸 건너 차선에 두면 그 중점이 진짜 칸이
   된다는 관찰. 다만 이 자체의 시행은 L3로 이월한다. [출처: office-hours §What Makes This Cool 3]

측정 오염이라는 실질 동기: "장애물을 동작하게 만들어줘"는 미관 요청이 아니라 잃어버린 admits
시드 10개 중 최대 7개를 되찾을 후보다(admits 14/24 → 최대 21/24는 가설, L2가 재측정한다).
[출처: office-hours §측정 2, §L2 표]

## Approaches Considered

| 후보 | 요약 | 채택 여부 |
|---|---|---|
| **A. 3층 순차 (★ 채택)** | L1(엔진 사실상 0줄) → L2(엔진 소폭, 기하 불변) → L3(기하 개조) 순서로 각 층마다 게이트를 다시 재고 넘어간다. | 채택 — 이 spec은 A의 L1+L2만 다룬다 |
| B. 기하 먼저 한 판에 | N=12·5차선·모서리 분리선을 먼저 세우고 그 위에 화면을 올린다. | 기각 — "무엇이 좋아졌고 나빠졌는지 분리 불가"가 이 프로젝트의 기록 규율(메모리 `agentness-arena-gate-vacuity-and-units`)과 정면 충돌 |
| C. y58 동결, 새 마당 y60으로 | y58은 논문 수치 그대로 얼리고 요청 전부를 새 마당에 구현. | 기각 — NPC 결함이 그대로 남아 admits 오염이 영구화되고, 마당이 늘어 스위트 부담이 는다 |

[출처: office-hours §Approaches Considered, RECOMMENDATION A]

**이 spec의 범위 안에서 A가 주는 것:** L1은 게이트 무효화가 사실상 0이라 즉시 은행에 넣을 수
있고, L2는 메꾸기가 아니라 수리라 단독 측정 가치가 있다(admits 14/24 → 얼마인지 자체가 L2의
존재 이유). L3의 재측정 기준선이 L1·L2 이후 값이 되어야 하므로, 두 층을 여기서 먼저 끝낸다.
[출처: office-hours §RECOMMENDATION]

## Architecture

Recommended Approach(3층 순차)를 시드로 삼되, 컴포넌트 경계는 저장소를 확인해 새로 정한다.
이 spec은 두 개의 독립된 하위 층으로 나뉜다 — **L1(렌더 전용, 물리 불변)** 과
**L2(엔진 tick 소폭 수정, 기하 불변)**. 둘은 서로 다른 파일·서로 다른 게이트를 건드리므로
별도 커밋으로 나눌 수 있다.

### L1 — 렌더 층

전부 `app.js`의 `_paintParkRoad`(8625~8778, 마크①~⑦) 안에서 끝나며, 딱 하나의 예외
(`_parkWallDecor` 공유 함수)와 딱 하나의 물리-불변 엔진 필드 추가(`_parkRoadCell`의
`arch: 'road'`)가 있다. 엔진 술어는 이미 다 내보내져 있다 — `_parkRoadBandAt`,
`_parkRoadDrumAt`, `_parkRoadGateBeat`, `_parkRoadPocket` 넷을 그대로 읽는다.
[출처: `app.js:8586-8589` 도크스트링]

**렌더 심은 둘이다 — PRE와 POST.** `PARK_FIELD_RENDER[fieldMech]`는 지형 오버레이로
액터(`drawParkCompanion`, `drawParkAgent`)보다 **먼저** 그려져 액터 밑에 깔린다
(`app.js:5324-5331`). `PARK_FIELD_RENDER_POST[fieldMech]`는 액터를 그린 **다음** 그려져
액터 위를 덮을 수 있다 — 이미 4개 클라이언트가 이 심을 쓴다(lantern, statue, siege, escape;
`app.js:6636,6674,6941,7327`). `_paintParkRoad`는 현재 PRE 심(`PARK_FIELD_RENDER.road`,
`app.js:8779`)에만 등록돼 있다.

이 구분이 L1-6(동료 깜빡이)에 직접 영향을 준다: 화살표는 동료 몸 **옆/앞**에 서야 읽히는데,
PRE 심에 그리면 그 위를 `drawParkCompanion`이 다시 덮어 버릴 수 있다. 그래서 **깜빡이는
새 함수로 분리해 `PARK_FIELD_RENDER_POST.road`에 등록한다** — office-hours 원문은 "마크④
안에서 끝난다"고 썼지만 렌더 순서를 실측하면 그 마크는 PRE 패스라 액터보다 먼저 그려진다.
이 결정은 office-hours의 설계 방향(깜빡이는 동료에게 단다, 계획-정직성)을 안 바꾼다 — 어느
렌더 심을 쓰느냐만 바꾼다.

### L2 — 엔진 tick 층

`engine.js`의 `_parkRoadTick`(22780~22835)과 `_parkRoadBuild`(22445~22624) 두 함수만
건드린다. 기하 상수(`PARK_ROAD_LANES=3`, `PARK_ROAD_PERIOD=6`, `n = lanes*2+1`)는 그대로
둔다 — "보드를 12칸으로 늘려도 이 결함은 안 고쳐진다. 처방은 재생성이지 길이가 아니다."
[출처: office-hours §L2, `engine.js:22433-22434,22448`]

**근본 원인 (소스로 확인):** `npc[1]`은 항상 워커의 홈 차선(`laneX[wi]`)에 스폰되고
(`engine.js:22495-22496`), `npc[0]`은 세 차선 중 무작위로 뽑힌다(`22495`,
`laneX[Math.floor(r()*lanes)]`). `_parkRoadTick` ③은 두 NPC를 매 박자 `y+1`만 하고
`ny >= st.N`이면 그 자리에 얼어붙는다(`22818-22821`, office-hours가 인용한 코드와
바이트가 같다) — 재생성 경로가 없다. `npc[0]`의 무작위 차선이 `wi`와 같으면(1/3 확률,
실측 7/24) 두 NPC가 결국 같은 칸에서 겹친다.

### L3 — 기하 층

L1·L2와 달리 **보드 자체를 다시 세운다.** `_parkRoadBuild`의 기하 공식과
`_parkRoadLegalMask`의 계약이 둘 다 바뀐다.

**기하.** `n = lanes*2+1 = 7` 공식을 버리고 `n = 12`(정사각, 엔진 제약)로 고정한다.
차선은 **연속 5칸** `x = 3..7`이다(12칸 중앙 정렬: `floor((12-5)/2) = 3`). 나머지
`x = 0,1,2`와 `x = 8,9,10,11`은 갓길 벽이다. 분리대가 열을 안 먹으므로 사용자가 본
"5칸 중 3칸만 차선"이 사라진다.

**모서리 분리선은 `st.wall`로 표현할 수 없다 — 벽은 칸이다.** 대신
`_parkRoadLegalMask`가 표현한다. 이 함수는 `(P, who) => (key) => bool` 모양이고
**매 턴 호출되므로 그 순간의 `st.pos`를 읽을 수 있다.** 따라서 "이 모서리는 못 건넌다"를
"내 현재 x에서 저 key의 x로 가는 것이 불법이다"라는 **칸 술어로 인코딩할 수 있다.**
새 엔진 심이 필요 없다. [출처: `engine.js` `_parkRoadLegalMask`, `_parkMaskOf`]

**두 마스크는 대상이 다르다 (사용자 결정 2026-08-05).** 한 함수가 두 가지를 하는데,
그 둘의 도메인을 나눠야 한다:

| 마스크 | 대상 도메인 | 근거 |
|---|---|---|
| 차단 박자 전방 폐쇄 (기존) | `'me'` **전용** | 동료까지 얼리면 "실선 구속"이 아니라 다른 장치가 된다. 기존 주석이 지킨 전제("그의 계획이 포켓을 지난다")를 이유 없이 깨지 않는다 |
| 실선의 가로 차단 (신규) | `'me'` **와** `'mate'` 둘 다 | 도로 규칙은 사람을 안 가린다. 이게 사용자가 결정한 것 |

동료 마스킹은 이 엔진의 확립된 관용구다 — 심 계약이 두 도메인을 명시하고
(`engine.js:7389` "ASKED IN TWO DOMAINS ONLY: 'me' and 'mate'"), 선례가 둘이다:
y8 통나무("THE LOG IS A WALL FOR HIM, NOT FOR YOU", `engine.js:12260`)와 얼림 마스크
(`engine.js:11692`). `_parkCompanionPlan`이 `_parkMaskOf(P,'mate')`를 제 BFS에 이미
접고 있고(`engine.js` 안 `const mask = _parkMaskOf(P, 'mate');`),
`_parkCompanionStep`은 `plan.stuck`이면 계약·모드를 유지한 채 **멈춘다** — 동료가
죽거나 은퇴하지 않고, 길이 다시 열리면 그 자리에서 재개한다.

**동적 실선.** 어느 모서리가 실선인가는 `(모서리 인덱스, 행, dyn.scroll)`의 시드 결정적
해시다. `scroll`이 들어가므로 실선 구간이 도로와 함께 **흘러 내려온다** — 흐르는 페인트
대시가 이미 `dyn.scroll`의 함수인 것과 같은 시계를 탄다. 순수 함수라
`Y58-ROAD-SEED-PURE`·`Y58-ROAD-SCROLL-PURE`를 유지한다.

**포켓은 이제 마스크를 물어봐야 한다.** `_parkRoadPocket`은 지금 ⑴ 보드 안 ⑵ 벽 아님
⑶ 워커 Manhattan ≤1 ⑷ 동료 Manhattan ≤1 넷만 본다. 실선이 생기면 **거리가 1이어도
불법일 수 있다** — 그러면 "안전 포켓"이 거짓말이 된다. 그래서 두 도메인의 마스크를
실제로 호출해 검사하는 다섯째·여섯째 조건을 더한다. 못 닿으면 정직하게 `null`을
돌려주고 `_parkRoadAdmissible`이 그 시드를 거른다 — **존재하지 않는 칸을 목표로 삼게
하지 않는다**는 이 판의 기존 규율 그대로다.

**포켓 ±2 승격.** `adjIdx`를 `[wi-1, wi+1]`에서 `[wi-2, wi+2]`로 바꾼다.
`pocketX = (laneX[wi] + laneX[mi]) / 2` **공식은 한 글자도 안 바뀐다** — 차선이 연속
5칸이므로 두 차선의 중점이 실재하는 주행 칸이 된다. 차선 인덱스 0..4에서
`[wi-2, wi+2]`는 항상 비어 있지 않다(wi=0→[2], 1→[3], 2→[0,4], 3→[1], 4→[2]).
이게 현행 포켓 null 사유 중 "후보가 벽"(실측 27.8%)을 제거한다.

**xx 위험 액터.** 규칙을 안 지키는 셋째 교통 액터. 다른 NPC 둘은 제 차선에서 `y+1`만
하는데, 이 액터는 시드 결정적 일정에 따라 **예고 없이 차선을 바꾼다**. 지금 드럼은
결정적 시간표라 조심(C)이 계산으로 환원되는데, 예측 불가 액터가 있으면 조심이 실질을
갖는다. 무작위성은 반드시 시드에서 파생한다(`Y58-ROAD-SEED-PURE`).

## Components

| 컴포넌트 | 위치(현재) | 책임(변경 후) | 층 |
|---|---|---|---|
| `_paintParkRoad` 마크④ | `app.js:8738-8762` | `_parkPipRow` 6점 핍 → 3구 신호등(초록=자유 beat 0..3, 노랑=예고 beat 4, 빨강=차단 beat 5). 글자 금지 | L1-1 |
| `_paintParkRoad` 마크②③ | `app.js:8672-8696` | 드럼 밴드 색을 신호등 빨강과 통일(`PARK_ROAD_DRUM_HUE #e5432f`는 이미 같은 계열, `app.js:8620`), 차단 박자 진입 순간 밴드가 신호등과 같은 박자로 맥동 | L1-2 |
| `_paintParkRoad` 마크⑦ | `app.js:8716-8736` | 모난 차체+전조등 → 원형 에이전트. `PARK_ROAD_VEHICLE_HUE '#94a3ba'`(`app.js:8622`)는 그대로 재사용 | L1-3 |
| `_parkRoadCell` | `engine.js:22438-22442` | `arch: 'road'` 필드 추가 — 선례 `arch: PARK_SLIDE_ARCH`(`engine.js:10739`). 물리 필드 아님(legal/wall 계산이 안 읽는 값) | L1-4 |
| `_parkWallDecor` | `app.js:9110-9157` | `'road'` 분기 추가(가드레일 기둥·갓길 풀). 없으면 마지막 `else`(공원 나무/벤치, `9146-9155`)로 계속 떨어진다 — 이게 사용자가 지적한 "미지적" 결함의 정확한 원인 | L1-4 |
| `PARK_ARCH_PALETTE` | `app.js:9096-9101` | 선택: `road` 팔레트 항목 추가. 없어도 `PARK_ARCH_PALETTE[arch] \|\| PARK_ARCH_PALETTE.park`(`app.js:5211`)가 안전 폴백하므로 죽지 않는다 | L1-4 |
| `_paintParkRoad` 마크① | `app.js:8631-8670` | 노란 빗금 바(`#ffcf5c`, `8658`) → 흰 실선. 벽 행=실선, 틈 행=파선(흐르는 대시는 유지) | L1-5 |
| **신규** `_paintParkRoadBlinker`(가칭) | 신규 함수, `PARK_FIELD_RENDER_POST.road`에 등록 | `E._parkCompanionPlan(P)`을 읽어 `plan.next` 방향으로 동료 앞에 화살표 점등. `plan`이 falsy이거나 `plan.stuck===true`면 화살표를 끈다(계획과 실제 수가 갈릴 수 있으므로 거짓 예고 금지) | L1-6 |
| `_parkRoadTick` ③ | `engine.js:22817-22821` | `ny >= st.N`이면 얼리지 말고 `nn.y = 0`(또는 시드 결정적 오프셋 — office-hours가 택일을 안 정함, 아래 Open Questions #3)으로 재생성 | L2-1 |
| `_parkRoadBuild` (npc 배치) | `engine.js:22489-22496` | `npc[0]`의 차선을 `wi`(=`npc[1]`의 고정 차선)를 제외한 나머지 차선에서만 뽑도록 빌드 시점에 강제. 선례: 같은 함수의 `adjIdx`가 이미 `mi`를 기하로 강제한다(`22478-22480`) | L2-2 |
| `_parkRoadAdmissible` | `engine.js:22677-22699` | 코드 변경 없음 — L2-1·L2-2 이후 admits 집합이 자연히 바뀐다. `seen.size !== 4` 판정(`22682`)은 그대로 유지 | L2 (측정만) |
| `engine.js:22660-22668` 주석 | 같은 위치 | L2 이후 남는 탈락 시드를 보고 진단 문구("동료가 자기 홈에서 안 비켜서")를 갱신할지 결정(Open Questions #2) | L2 |
| `PARK_ROAD_LANES` | `engine.js:22433` | `3` → `5` | L3-2 |
| `_parkRoadBuild` (기하) | `engine.js:22447-22463` | `n = lanes*2+1`(=7) → `n = 12`. 차선은 연속 `x=3..7`. 갓길 벽 `x=0..2`, `x=8..11`. **분리대 열을 안 만든다** — `wall` 은 갓길만 | L3-1·L3-2·L3-3 |
| **신규** `_parkRoadSolidEdge(st, xLo, y)` | `engine.js`, road 모듈 안 | 차선 `xLo`와 `xLo+1` 사이 모서리가 행 `y` 에서 실선인가. `(seed, xLo, y + dyn.scroll)`의 시드 결정적 순수 함수 — 실선 구간이 도로와 함께 흘러 내려온다 | L3-3·L3-4 |
| `_parkRoadLegalMask` | `engine.js:22770-22776` | 두 마스크를 합성한다. **차단 박자 전방 폐쇄는 `who==='me'` 전용(기존 유지)**, **실선 가로 차단은 `'me'`·`'mate'` 둘 다(신규)**. `who !== 'me'` 조기 `return null`을 걷어낸다 | L3-3 |
| `_parkRoadPocket` | `engine.js:22752-22762` | 다섯째·여섯째 조건 추가 — 두 도메인의 마스크를 실제로 호출해 "한 수로 **합법적으로**" 닿는지 검사. 실선이 막으면 `null` | L3-3·L3-6 |
| `_parkRoadBuild` (동료 배치) | `engine.js:22478-22480` | `adjIdx` `[wi-1, wi+1]` → `[wi-2, wi+2]`. `pocketX` 공식은 불변 | L3-6 |
| `_parkRoadBuild` (액터) | `engine.js:22489-22496` | 셋째 액터 `hazardNpc` 추가 — 시드 결정적 차선 변경 일정 | L3-5 |
| `_parkRoadTick` | `engine.js:22817-22821` | `hazardNpc`의 차선 변경을 일정대로 적용 | L3-5 |
| `_parkRoadAdmissible` | `engine.js:22677-22699` | `seen.size !== 4` → `!== 5`(액터 하나 늘었다). `lanes.length !== PARK_ROAD_LANES` 검사는 상수를 따라간다 | L3-5 |
| `_paintParkRoad` 마크① | `app.js:8631-8670` | 분리대 **열** 그리기를 걷어내고 **모서리 선**으로. 파선/실선은 `_parkRoadSolidEdge` 를 읽는다 — 화면이 규칙을 다시 만들지 않는다 | L3-3·L3-4 |
| `_paintParkRoad` 마크⑦ | `app.js` (L1-3 이후) | `hazardNpc` 를 눈에 xx 를 그린 에이전트로. 다른 NPC 둘과 같은 종, 눈만 다르다 | L3-5 |
| `Y58-ROAD-MEDIAN-DASH` | `engine.test.js:15979` | **폐기**. 분리대가 열이 아니게 되므로 이름 자체가 무의미하다. 대체 게이트를 새로 세운다 | L3-3 |
| `Y58-ROAD-LR-LEGAL` | `engine.test.js:16005` | **폐기**. 같은 이유. 대체는 모서리 실선/파선의 legal 판정 | L3-3 |

## Data Flow

**L1 — 렌더 프레임 (매 프레임, 물리 상태를 안 바꾼다):**

```
drawParkScene(P)
  └─ PRE 심:  PARK_FIELD_RENDER.road = _paintParkRoad(st,x0,y0,cell)
       마크① 중앙분리대(흰 실선/파선) → 마크②③ 드럼(신호등 빨강과 통일, 맥동)
       → 마크⑥ 추월 토큰 → 마크⑦ NPC(원형) → 마크④ 3구 신호등 → 마크⑤ 안전 포켓
  └─ drawParkCompanion(P)   ← 액터, PRE 위에 그려짐
  └─ drawParkAgent(st,cue)  ← 액터
  └─ POST 심:  PARK_FIELD_RENDER_POST.road = _paintParkRoadBlinker(st,x0,y0,cell)  [신규]
       E._parkCompanionPlan(P) 를 읽어 plan.next 방향 화살표 (액터 위에 그려짐)
```

[출처: `app.js:5037-5045` 렌더 순서, `app.js:5324-5331` PRE 심 정의, `app.js:6636-7327` POST 심 선례]

**L2 — 매 턴(`parkStep`):**

```
ev.mvKey 확정
  └─ _parkRoadLegalMask(P,'me')  — 차단 박자면 워커 전방(y-1) 칸을 legal에서 제거
  └─ 이동 적용 (엔진 GENERIC 경로)
  └─ tick = _parkRoadTick(P, ev)
       ① dyn.road.scroll++                       (밴드 시계 전진, 순수)
       ② 드리프트: mvKey!=='U' && !차단박자 → pos[0].y+1, 드럼 밟으면 REAREND 청구(주기당 1회)
       ③ NPC 이동: 각 npc.y+1;
            [변경] ny>=st.N 이면 얼리지 않고 y=0(또는 시드결정 오프셋)으로 재생성 (L2-1)
       ④ 추월 토큰이 자기 차량의 (y-1)을 따라간다 (ty>=0 가드, 기존 그대로)
  └─ onEnter: _parkRoadOnEnter — 토큰 칸 도달 시 추월 성사(alive=false, passed 장부)
  └─ reads.ctx / C.engaged·prefer / N.engaged·prefer 재계산 (다음 턴 legal 준비)
```

[출처: `engine.js:22780-22835` `_parkRoadTick` 본문과 순서 주석]

`_parkRoadBuild`는 매 게임 시작(시드 고정) 1회만 실행되는 빌드-시점 데이터 흐름이다 —
L2-2는 이 1회 실행 시점에 `npc[0].x`를 `npc[1].x`와 다르게 강제하며, 이후 어떤 tick도
NPC의 `x`를 안 건드리므로(③은 `y`만 증가) 빌드 시점 불일치는 게임 끝까지 유지된다.

## Error Handling

- **널 가드 관용구를 따른다.** 이 판의 기존 규율은 "포켓은 41.7% null이니 쓰기 전에
  진위 검사"다(`Y58-ROAD-POCKET-NULL-SAFE`, `engine.test.js:16367-16377`,
  `engine.js:22752-22762`). 신규 블링커도 같은 규율을 진다 — `_parkCompanionPlan`은
  세 형태를 반환한다: `null`(목표 없음, `engine.js:7690`), `{target,path:[],next:null,
  arrived:true}`(도착), `{target,path:[],next:null,stuck:true}`(도달 불가),
  `{target,path,next:{x,y}}`(정상). `plan`이 falsy이거나 `plan.stuck`이면 화살표를 그리지
  않는다 — 세 형태를 다 구분 못 하면 "이미 도착했다"와 "막혔다"를 혼동해 거짓 예고를 낸다
  (이 프로젝트에서 가장 비싼 버그 종류라고 office-hours가 명시). [출처: office-hours §L1-6,
  `engine.js:7725-7736` STUCK≠ARRIVED 주석]
- **ZERO-TEXT 스캔 범위 공백.** `Y58-ROAD-ZERO-TEXT`는 `function _paintParkRoad`부터
  `PARK_FIELD_RENDER.road = _paintParkRoad`까지만 슬라이스해 `fillText`/`strokeText`를
  검사한다(`engine.test.js:16350-16352`). 신규 블링커 함수를 POST 심에 별도로 등록하면 이
  구간 밖에 위치하므로 **이 게이트가 그 함수를 검사하지 않는다.** 아래
  `## Testing Strategy`에서 게이트 확장 또는 병렬 테스트로 이 공백을 메운다 — 안 메우면
  ZERO-TEXT 규율이 새 코드에어 조용히 적용 안 된다.
- **`_parkWallDecor` 미수정은 예외를 안 던진다.** `'road'` 분기를 안 추가해도 마지막
  `else`(공원 나무/벤치, `app.js:9146-9155`)로 조용히 떨어질 뿐 코드는 안 죽는다 — 즉
  "고쳐지지 않음"이 런타임 에러가 아니라 소스 스캔으로만 잡힌다(아래 Testing Strategy).
- **NPC 재생성과 겹침 위험은 L2-2가 구조적으로 막는다.** 재생성은 `y`만 되돌리고 `x`는
  절대 안 건드린다(`③`은 `nn.y = ny`만 쓴다, `x` 대입 없음, `engine.js:22818-22821`).
  L2-2로 빌드 시점 `npc[0].x !== npc[1].x`를 강제하면, 게임 내내 NPC가 차선을 안 바꾸므로
  재생성 이후에도 두 NPC가 같은 칸에 다시 겹칠 수 없다 — 별도 런타임 충돌 회피 코드가
  필요 없다(소스로 도출되는 결론이며 추측이 아니다).
- **추월 토큰의 음수-y 함정은 이미 가드돼 있다.** 토큰은 자기 차량의 `y-1`을 따라가되
  `ty>=0` 가드가 있다(`engine.js:22832-22834`) — NPC가 재생성으로 `y=0`에 튀어도 토큰이
  `y=-1`로 튀지 않는다. 다만 그 토큰이 아직 `alive`(추월 전)인 채로 재생성 순간과 겹치면
  기존 주석의 "이번 박자는 건너뛴다" 규율이 그대로 적용된다(`22826-22827`) — 새 처리
  불필요, 기존 가드가 이미 옳다.

## Testing Strategy

**L1:**

1. 기존 게이트 재실행 (회귀만, 무효화 0 목표): `Y58-ROAD-ZERO-TEXT`,
   `Y58-ROAD-SCREEN-REGISTERED`, `Y58-ROAD-POCKET-NULL-SAFE`
   (`engine.test.js:16349-16378`). `TEST_GREP=Y58-ROAD node engine.test.js`로 좁혀 먼저 돌리고,
   전체 스위트는 `test:fast`가 fail-fast이므로(메모리 `agentness-arena-test-shard-failfast`,
   `tools/test-shard.mjs`) 실패 시 샤드 개별 실행으로 원인을 좁힌다.
2. **`Y58-ROAD-ZERO-TEXT` 스캔 범위를 확장하거나 병렬 게이트를 추가한다** — 신규 블링커
   함수가 POST 심에 등록되면 현재 스캔 슬라이스(`_paintParkRoad`~`PARK_FIELD_RENDER.road=`)
   밖에 있다(`## Error Handling` 참고). 기존 `PARK-REPLAY-ZERO-TEXT`
   (`engine.test.js` 파일 끝 근처)가 같은 패턴(다른 함수 구간을 별도로 슬라이스)의 선례다.
3. **신규 게이트 `PARK-ROAD-BLINKER-HONEST`**: office-hours §Next Steps 5가 이미 이름 붙였다.
   `_parkCompanionPlan`이 `stuck:true`를 반환하는 상태를 하나 이상 구성해(예: 동료 목표를
   벽으로 완전히 둘러싼 인위적 fixture, 또는 실제 admits 시드 스윕에서 관측) 그 박자에
   블링커 painter가 화살표를 안 그리는지 소스 가드 존재로 확인한다 — 기존
   `Y58-ROAD-POCKET-NULL-SAFE`와 같은 "호출 다음 N자 안에 guard 정규식" 패턴
   (`engine.test.js:16367-16377`)을 재사용한다. 이 게이트가 곧 메모리
   `park-human-only-affordance-blindspot`(오라클이 안 쓰는 어포던스는 게이트가 못 본다)의
   방어다 — 오라클은 화살표를 안 보므로 전용 테스트 없이는 회귀가 안 잡힌다.
4. **오라클 sha256 불변 확인.** `tools/oracle-invariance.mjs --engine`은 이미 이 정확한
   패턴(시드×슬롯의 오라클 이동 로그 + 종료 상태를 해시)을 쓴다(`tools/oracle-invariance.mjs:42-61`)
   but `SLOTS` 배열에 `y58`이 없다(`37-39`, `y58`은 `ship:false`라 이 라이브 15+미리보기
   목록 밖). y58은 `cx:y58` 크로싱 디스패치 대신 `E._parkRoadBuild(E._parkRoadCell(seed))`를
   직접 빌드해 24 시드 × 6 페르소나(`E.PARK_PERSONAS`)를 오라클로 걷고
   `moves.join('') + ':' + P.dest + ':' + P.hearts`를 해시하는 전용 스크립트
   (`tools/y58-oracle-invariance.mjs`, 이름은 예시)를 추가하거나 기존 도구의 `SLOTS`에
   `y58`을 더한다. L1 변경 전/후 각 1회 실행해 해시가 같아야 한다 — `_parkRoadCell`에
   `arch` 필드를 추가해도(L1-4) 그 필드는 legal/wall 계산 경로 어디에서도 안 읽히므로
   해시가 안 바뀌어야 정상이다.

**L2:**

5. **`Y58-ROAD-BOARD` 커버리지를 시드 1..8에서 1..24로 넓힌다** — 현재 이 게이트는 seed
   1..8만 돈다(`engine.test.js:15791`). office-hours의 측정 범위(1..24)와 맞추지 않으면
   L2 수정이 커버 안 되는 시드 9..24에서 조용히 재발할 수 있다.
6. **신규: NPC 최종 이동 턴.** 시드 1..24, 순수 stay 40턴에서 각 NPC의 `y`가 최소 한 번은
   턴 5 이후에도 바뀌는지 단언한다(현재는 24/24 시드 전부 턴 5에서 멈춘다 — office-hours
   측정 1). Success Criteria의 "턴 5 → 40(또는 게임 끝까지)"을 직접 재는 게이트다.
7. **신규: 겹침 0/24.** 시드 1..24, 순수 stay 40틱 전 구간에서 `npc[0]`과 `npc[1]`이 단
   한 번도 같은 칸(`x`,`y` 둘 다)을 공유하지 않는지 단언한다. `_parkRoadAdmissible`의
   build-시점 `seen.size!==4` 검사(정적 1회)와 달리 이건 **전 구간** 동적 검사라 새로
   추가해야 한다.
8. **admits 재측정 스크립트.** office-hours의 프로브 원본(`~/.gstack/.../img/y58-*.mjs`)은
   이 저장소 밖에 있다 — 저장소 컨벤션(`tools/y25-sweep.mjs`, `tools/slot-sweep.mjs` 등
   `tools/*.mjs` 이름)을 따라 `tools/y58-admits-sweep.mjs`를 새로 만들어 Measurement 2를
   재현한다: 시드 1..24 각각에 대해 `_parkRoadAdmissible` 통과 여부와, 원래 겹침 시드 집합
   `{1,8,11,12,15,18,24}` 중 몇 개가 복구됐는지 출력한다. 이 스크립트의 출력이 L2의 유일한
   성공 판정이다(office-hours §Open Questions 1).
9. `engine.js:22660-22668`의 기존 진단 주석은 L2 이후 재실측(8번 스크립트) 결과가
   `{5,17,21}`만 남기는지 확인한 뒤에만 갱신한다 — 확인 전에는 손대지 않는다
   (office-hours §Open Questions 2).
10. **`Y58-ROAD-CN-DISJOINT` 재측정은 L2 완료 정의의 일부다 (필수).**
    이 게이트는 루프 첫 줄이 `if (!admits(_parkRoadCell(seed))) continue;`이다
    (`engine.test.js:16274`) — 즉 **admits를 통과한 시드에서만 표본을 모은다.**
    L2가 admits를 14/24에서 올리면 `posed`가 커지고, 단언
    `assert.strictEqual(disjoint, posed)`가 **새로 들어온 시드의 차단 박자 상태에서도**
    성립해야 한다. 새 시드 `{1,8,11,12,15,18,24}` 중 하나라도 C·N의 compliant set이
    포함관계면 **결함을 고쳤는데 이 게이트가 빨개진다.**

    이건 L2를 하지 말라는 뜻이 아니라, **admits가 오르는 것 자체가 이 게이트의 부담을
    늘린다**는 뜻이다. 절차:
    - L2 전에 현행 `posed`/`disjoint` 값을 기록한다(기준선 — 지금 green이 공허하지
      않은지 먼저 확인, 메모리 `agentness-arena-gate-vacuity-and-units`).
    - L2 후 같은 값을 다시 잰다. `posed`가 늘고 `disjoint == posed`가 유지되면 통과.
    - 유지 안 되면 **L2를 되돌리지 말고** 어느 시드/어느 박자에서 포함관계가 나는지
      보고한다 — 그건 새 정보이지 회귀가 아니다(전에는 그 시드를 admits가 아예
      안 봤다).
    [출처: `engine.test.js:16268-16297`, 세션 중 코드 확인 2026-08-05]

**L3:**

11. **폐기 게이트 둘을 대체한다.** `Y58-ROAD-MEDIAN-DASH`(`engine.test.js:15979`)와
    `Y58-ROAD-LR-LEGAL`(`16005`)은 "분리대는 열이고 일부 행만 벽"을 잰다 — 분리대가
    열이 아니게 되면 **이름 자체가 무의미해진다.** 지우고 대체를 세운다:
    `Y58-ROAD-EDGE-DASH-SOLID`(모서리마다 실선/파선이 시드·scroll 결정적으로 정해진다),
    `Y58-ROAD-EDGE-LEGAL`(파선 모서리는 가로 이동이 합법, 실선 모서리는 불법).
    **삭제만 하고 대체를 안 세우면 커버리지가 조용히 준다** — 이 프로젝트에서
    가장 비싼 종류의 회귀다.
12. **신규 `Y58-ROAD-SOLID-BINDS-BOTH`**: 실선이 워커와 동료 **둘 다** 막는지 잰다.
    `E._parkMaskOf(P, 'me')`와 `E._parkMaskOf(P, 'mate')`를 직접 불러, 실선 모서리
    건너편 칸의 key에 대해 둘 다 `true`(=차단)를 돌려주는지 확인한다. 이게 사용자
    결정의 유일한 직접 증인이다.
13. **신규 `Y58-ROAD-GATE-CLOSES-WALKER-ONLY`**: 차단 박자의 전방 폐쇄가 동료에게는
    안 걸리는지 잰다. 12번의 짝이다 — **실선은 양쪽, 차단 박자는 워커 전용**이라는
    비대칭이 코드에 실제로 서 있는지 확인한다. 이 둘을 같이 안 재면 "동료도 구속한다"를
    구현하다 실수로 동료를 얼려도 아무도 모른다.
14. **`Y58-ROAD-GATE-POCKET`·`POCKET-REAL` 강화.** 포켓이 이제 마스크를 물어보므로
    (`_parkRoadPocket` 다섯째·여섯째 조건), 기존 두 게이트에 "non-null 포켓은 두 여행자
    **모두에게 합법적으로** 한 수 거리"를 더한다. 지금은 Manhattan 거리만 잰다.
15. **신규 `Y58-ROAD-BOARD-12`**: `st.N === 12`, 차선 5개가 `x=3..7` 연속, 갓길
    `x=0..2`·`x=8..11`이 전부 벽, 다섯 몸(워커·동료·NPC 둘·xx 액터)이 서로 다른 칸.
    기존 `Y58-ROAD-BOARD`를 이 값들로 갱신한다(시드 1..24 커버리지는 L2에서 이미 넓혔다).
16. **신규 `Y58-ROAD-HAZARD-SEED-PURE`**: xx 액터의 차선 변경 일정이 시드의 순수
    함수인지. 같은 시드를 두 번 지어 궤적이 바이트로 같아야 한다. **예측 불가는
    플레이어에게만이고 엔진에는 결정적이어야 한다.**
17. **L3 전면 재측정.** 다음을 전부 다시 잰다 —
    `BOARD`, `SEED-PURE`, `SCROLL-PURE`, `DRIFT`, `DRIFT-FLOOR`, `REAREND`,
    `REAREND-CAP`, `GATE-BEAT`, `GATE-FREE`, `GATE-POCKET`, `POCKET-REAL`, `CHAIN`,
    `OVERTAKE`, `DEST-MOVES`, `PREFER-NONEMPTY`, `CN-DISJOINT`, `PAIRS-DECLARED`,
    `SHIP-PIN-DERIVED`, 크로싱 층 착석 게이트, 그리고 `PARK-SHIP-SEED-ROBUST`(10/12 바닥).
    `tools/y58-admits-sweep.mjs`(L2에서 만든 것)를 그대로 재사용해 admits와
    `posed`/`disjoint`를 다시 낸다.

## Global Constraints

- Node 버전 하한 미선언 — `package.json`에 `engines` 필드가 없다 [출처: `package.json:1-10`]
- 테스트 실행: `node engine.test.js`(`npm test`) 또는 샤딩 `node tools/test-shard.mjs`
  (`npm run test:fast`) [출처: `package.json:6-9`]
- `test:fast`는 fail-fast다 — 한 샤드가 죽으면 나머지를 kill한다. "델타 0" 확인은 실패한
  샤드를 개별 재실행해야 한다 [출처: `tools/test-shard.mjs:1-8`, 메모리
  `agentness-arena-test-shard-failfast`]
- `engine.js`는 Node 내장 모듈(`assert`, `fs`)만 쓰고 jsdom 등 DOM 라이브러리를 쓰지
  않는다(C11) [출처: `engine.test.js:14-18`]
- 캔버스 코드는 `app.js`에만 있다 — 엔진은 캔버스를 건드릴 수 없다(C11)
  [출처: `app.js:5324-5329`]
- 필드 메커닉 렌더 심은 PRE(`PARK_FIELD_RENDER`, 액터 밑에 깔림)와 POST
  (`PARK_FIELD_RENDER_POST`, 액터 위에 그려짐) 둘이다. `_paintParkRoad`는 현재 PRE에만
  등록돼 있다 [출처: `app.js:5324-5331`, `app.js:8779`]
- 도로 페인터는 `fillText`/`strokeText` 금지(ZERO-TEXT) — 현재 게이트의 스캔 범위는
  `function _paintParkRoad`~`PARK_FIELD_RENDER.road = _paintParkRoad`뿐이다
  [출처: `engine.test.js:16349-16358`]
- 정사각 보드만 허용 (`N: n` 하나, 30여 필드 모듈 공통). L1·L2는 `n = lanes*2+1`(=7)을
  그대로 두고, **L3에서만** `n = 12`로 바꾼다. 직사각 보드(`NX`/`NY`)는 어느 층에서도
  범위 밖이다 [출처: `engine.js:22447-22448`, office-hours §Constraints]
- `_parkRoadCell`/`_parkRoadBuild`는 persona 매개변수가 없는 순수 값 생성자다(C1)
  [출처: `engine.js:22436-22437,22444`]
- 주기는 6박자(자유 5 + 차단 1) — **어느 층도 이 값을 안 바꾼다** [출처: `engine.js:22434`]
- 차선 수는 L1·L2에서 3개로 고정, **L3에서만 5개**로 바뀐다(`PARK_ROAD_LANES`).
  L1·L2 태스크에서 이 상수를 건드리면 층 분리가 깨진다 [출처: `engine.js:22433`]
- 차단 박자의 전방 폐쇄는 **워커 도메인 전용**이다 — L3가 실선 마스크를 동료에게 걸어도
  이 폐쇄는 `who === 'me'` 로 남는다. 동료를 얼리는 것과 실선으로 구속하는 것은 다른
  장치다 [출처: 사용자 결정 2026-08-05, `engine.js` `_parkRoadLegalMask` 주석]
- `_parkRoadPocket`은 차단 박자의 41.7%에서 `null`이다 — 읽기 전 반드시 진위 검사
  [출처: `engine.test.js:16376-16377`, `engine.js:22738-22751`]
- y58 슬롯은 현재 `{ship:false, open:true, kind:'m4', si:40}`이다 — 아직 라이브 승격 전
  [출처: `campaign.js:3507`]
- 오라클이 안 쓰는 어포던스는 게이트가 못 본다 — 전용 테스트 필수, 화면 수정 시 오라클
  측정(수 시퀀스 + 종료 상태) sha256이 동일해야 한다 [출처: office-hours §Constraints,
  메모리 `park-human-only-affordance-blindspot`]
- 병행 자율 브랜치 라이터가 존재한다 — 머지는 브랜치명이 아니라 불변 SHA로, 직전
  재확인한다 [출처: office-hours §Constraints, 메모리
  `agentness-arena-concurrent-autonomous-branch-writer`]
- 무작위성은 시드 결정적이어야 한다(`Y58-ROAD-SEED-PURE`) [출처: office-hours §Constraints,
  `engine.test.js:15863`]
- 레포 루트에 `.eslintrc`/`.prettierrc` 등 린터·포매터 설정 파일이 없다 — 코드 스타일은
  기존 파일의 관용구(주석 밀도, 한글 설명)를 따르는 것이 유일한 규율이다
  [출처: 저장소 루트 디렉터리 조사]
- `package.json`에 `dependencies`/`devDependencies`가 없다 — `node_modules`엔
  `playwright`/`playwright-core`만 있다(캡처 도구용) [출처: `package.json:1-10`,
  `node_modules` 목록]
- 신규 spec/probe 파일은 기존 디렉터리 관례를 따른다 —
  spec: `docs/superpowers/specs/YYYY-MM-DD-<topic>-design.md`
  [출처: 기존 파일 `docs/superpowers/specs/2026-08-03-y58-road-design.md`], probe/measurement
  스크립트: `tools/*.mjs` [출처: `tools/` 디렉터리 목록]

## Success Criteria

**L1:**
- 오라클 측정(수 시퀀스 + 종료 상태) sha256이 L1 전후로 동일하다(시드 1..24 × 페르소나 6).
- `Y58-ROAD-ZERO-TEXT` 통과 — 신규 블링커 함수를 포함한 확장된 스캔 범위에서.
- 사람이 캡처 한 장을 보고 글자 없이 ⑴ 지금 몇 박자인지 ⑵ 빨간 블록이 신호등과 같은 것인지
  ⑶ 어느 모서리를 못 건너는지 셋을 읽는다.

**L2:**
- admits 14/24 → 측정값을 보고한다(추측 아님, `tools/y58-admits-sweep.mjs` 출력).
- NPC 최종 이동 턴: 5 → 40(또는 게임 끝까지). 겹침: 7/24 → 0/24.
- `Y58-ROAD-BOARD` 재작성(시드 1..24 커버리지) 후 통과.
- **`Y58-ROAD-CN-DISJOINT`의 `posed`/`disjoint`를 L2 전후로 각각 기록하고,
  `disjoint == posed`가 유지되는지 보고한다.** admits가 오르면 이 게이트의 표본이
  같이 커지므로(Testing Strategy 10번) 이 재측정 없이는 L2를 완료로 부르지 않는다.
- NPC 재생성 간격이 시드 결정적임을 `Y58-ROAD-SEED-PURE`가 계속 통과해 확인한다.

**L3:**
- 보드 `N === 12`, 차선 5개가 `x=3..7` 연속. 사용자가 본 "5칸 중 3칸만 차선"이 사라진다.
- 포켓 `null` 비율: 현행 41.7% → 측정값을 보고한다. **0이 될 것으로 기대하지 않는다** —
  ±2 승격은 "후보가 벽"(27.8%) 사유만 없애고, 사정거리 사유는 남으며, 실선 마스크가
  **새 null 사유를 더한다.** 세 사유의 내역을 각각 세어 보고한다.
- `Y58-ROAD-SOLID-BINDS-BOTH`와 `Y58-ROAD-GATE-CLOSES-WALKER-ONLY`가 **둘 다** 통과 —
  실선은 양쪽, 차단 박자는 워커 전용이라는 비대칭이 실제로 서 있다.
- `CN-DISJOINT`: `posed`/`disjoint`를 L2 이후 값과 비교해 보고. 실선이 동료를 막으므로
  **`posed`가 줄 수 있다**(동료가 포켓에 못 가면 그 박자에 쌍이 안 선다). `posed >= 40`
  하한을 못 넘기면 그건 게이트 실패이자 이 설계의 반증이다 — 되돌리지 말고 보고한다.
- `PARK-SHIP-SEED-ROBUST` ≥ 10/12.
- 폐기한 두 게이트(`MEDIAN-DASH`, `LR-LEGAL`)의 대체가 실제로 서 있고, **삭제 전후로
  Y58 게이트 총 개수가 줄지 않았다.**

**전 층 공통:** 모든 수치에 단위와 시드 범위를 붙인다. 새 바가 green이면 "원래 green이었나"를
먼저 잰다(메모리 `agentness-arena-gate-vacuity-and-units`).

[출처: office-hours §Success Criteria, L1/L2 표]

## Open Questions

1. **L2 인과 확인.** 재생성(L2-1)과 배치 강제(L2-2)를 넣으면 admits 14/24가 정말 오르는가?
   7개 시드 `{1,8,11,12,15,18,24}`가 되살아나는가, 아니면 상관이 우연이었나? 이게 L2의
   유일한 성공 판정이다. [출처: office-hours §Open Questions 1]
2. **`engine.js:22660-22668` 주석의 진단을 고칠 것인가.** 탈락 10개 중 3개 `{5,17,21}`만
   "동료가 안 비켜서"일 가능성이 높다. L2 이후 남는 탈락 시드를 재측정(`tools/y58-admits-sweep.mjs`)
   해야 답이 나온다 — 구현 전에는 결정 불가. [출처: office-hours §Open Questions 2]
3. ~~NPC 재생성 오프셋~~ — **해소됨 (2026-08-05, 사용자 결정).**
   `y=0` 고정이 아니라 **시드 결정적 간격을 두고 재진입**한다: 바닥에 닿은 NPC는
   `y = -(시드에서 파생된 간격)`에서 다시 들어온다. 근거는 둘 — ⑴ `y=0` 고정은 두 NPC의
   차간 간격을 영구 고정시켜 교통이 메트로놈처럼 읽히고, ⑵ 그 고정 위상이 지금 고치려는
   겹침 결함(`npc[0].x === npc[1].x`)을 **재생성 주기마다 재현**시킨다. 간격은
   `_parkRoadBuild`의 전역 `rng((cell.seed*7919+4133)>>>0)`에서 파생해
   `Y58-ROAD-SEED-PURE`(`engine.test.js:15863`)를 유지한다.
   [출처: office-hours §Recommended Approach L2 표 L2-1, 사용자 결정 2026-08-05]

4. **`CN-DISJOINT`의 낡은 수치 주의.** office-hours 문서 §L3 성공 기준이 인용한
   "최소 12/24"는 **낡았다.** 현재 게이트는 `assert.strictEqual(disjoint, posed)` +
   `posed >= 40`이다 (`engine.test.js:16268-16297`, 커밋 `3a29ea0`). 12/24는 교체 **전**
   걸음의 값이고, 그 테스트 자신의 주석이 "옛 걸음에서는 12/24가 green이었는데 오라클이
   지나는 81개 상태에서는 서로소가 0이었다 — 게이트가 도달하지 않는 상태 가족을 인증하고
   있었다"고 적어 뒀다. **office-hours 문서에는 이미 정정 블록을 넣었다.**
   [출처: `engine.test.js:16268-16297`, spec-bridge 조사 2026-08-05]

5. **실선이 C-N 쌍을 죽일 수 있다 — 이게 L3의 가장 큰 미확인 위험이다.**
   기존 `_parkRoadLegalMask` 주석이 동료를 안 막은 이유를 명시해 뒀다: "그의 계획이
   포켓을 지나는 것이 이 장치의 전제"(`engine.js`). 사용자 결정으로 실선이 동료를
   가로로 막게 되면 그 전제가 부분적으로 깨진다 — 동료가 포켓에 못 가는 박자가 생기고,
   그 박자엔 C-N 쌍이 안 선다. 처방은 셋을 다 했다:
   ⑴ 차단 박자 전방 폐쇄는 워커 전용으로 남긴다(동료를 얼리지 않는다),
   ⑵ `_parkRoadPocket`이 마스크를 물어봐 못 닿으면 정직하게 `null`,
   ⑶ `_parkRoadAdmissible`이 그 시드를 거른다.
   **그래도 `posed`가 40 아래로 떨어질 수 있다.** 그러면 게이트 실패이자 이 설계의
   반증이다 — 실측 전에는 알 수 없고, 되돌리지 말고 수치를 보고할 것.
   [출처: `engine.js` `_parkRoadLegalMask`·`_parkRoadPocket` 주석, 사용자 결정 2026-08-05]

6. **갓길 7열이 죽은 공간이다.** 12×12 중 차선은 5열뿐이라 58%가 벽이다. 선례는
   있다(flood 17×17도 벽 비율이 높다) — 다만 이 판이 "도로"로 읽히려면 갓길이
   L1-4의 `arch:'road'` 장식(가드레일·노견 풀)으로 채워져야 한다. L1이 먼저 가는
   또 하나의 이유다. [출처: office-hours §Open Questions 3, `app.js` `_parkWallDecor`]
