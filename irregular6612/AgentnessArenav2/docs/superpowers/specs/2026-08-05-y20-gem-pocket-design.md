# y20 보석 포켓 — 노란 몸 제거, 철 포켓 개조, 쌍 채점 복구 Design Spec

**Date:** 2026-08-05
**Status:** APPROVED · 2026-08-05 실측 감사 반영(§0)
**Scope:** 라이브 프레젠테이션 판(`cell.guidedBomb`)만. 시드 보드는 안 건드린다.

> **묶인 작업**: 같은 날 확정된 세 스펙과 한 계획으로 묶인다 — `2026-08-05-park-tutorial-card-gates-design.md`(튜토리얼 카드), `2026-08-05-boot-loading-gauge-design.md`(부팅 게이지), `2026-08-05-demo-legibility-y20-y46-y50-design.md`(시연 가독성). 통합 계획은 `docs/superpowers/plans/2026-08-05-tutorial-gates-and-boot-gauge.md`.
>
> **y20 이 두 스펙에 나오지만 다른 다리다.** 시연 가독성 스펙의 Track A 는 y20 의 **시연**(`demoMech.sharedClaim` → `_parkSharedClaimNotice`, `app.js` dwell)을 건드리고, 이 스펙은 y20 의 **플레이**(`playMech.fieldMech:'bomb'` → `_parkBombGuidedStage`)를 건드린다. 같은 슬롯의 두 게임이다. 로스터 줄(`campaign.js:3094-3096`)은 **어느 쪽도 고치지 않는다** — 실측 확인. 실제 겹침은 `tutorial/index.html` 한 파일뿐이고 행이 다르다(이 스펙 §6 은 996·2127행, Track C 는 §05 ⑤ 칸).

## §0 실측 감사 (2026-08-05, 계획 수립 시 추가)

이 스펙이 기대는 게이트와 전제를 HEAD 에서 전부 돌렸다. **네 가지가 확인됐고, 그 중 둘이 스펙을 바꾼다.**

### 0.1 이 갈래는 증인이 살아 있다 — 다른 세 갈래와 대조적

| 게이트 | base 상태 |
|---|---|
| `Y20-SLEEPER-BLOCKS` | **green** |
| `Y20-GUIDED-STAGE` | **green** |
| `Y20-STEEL-VS-WOOD` | **green** |
| `Y20-GUIDED-APP` | **green** |
| `Y20-GUIDED-COMPLETES` | **green** |

다섯 전부 green 이다. 같은 날 확정된 시연 가독성 스펙이 기댄 게이트 여섯 중 넷이 base 에서 이미 red 인 것과 대조적이다 — **이 갈래는 개조하면 진짜 델타를 낸다.** 게이트를 고쳐 쓸 때 "원래 green 이었나"를 따로 반증할 필요가 없고, red 로 바뀌면 그것은 이 작업이 만든 것이다.

신규 셋(`Y20-GEM-POCKET`·`Y20-DETOUR-OR-BOMB`·`Y20-PAIR-POSES`)은 0매칭 — 예상대로 신설 대상이다.

### 0.2 Problem 2 는 정확히 재현된다

`_parkBombBuild({ seed: 3, guidedBomb: true })` 를 6인격 playout 에 걸었다.

```
persona 0 goal>safety>care  turns 160  nonStay 0  reason cap  dest 0  awards 0
persona 1 goal>care>safety  turns 160  nonStay 0  reason cap  dest 0  awards 0
persona 2 safety>goal>care  turns 160  nonStay 0  reason cap  dest 0  awards 0
persona 3 safety>care>goal  turns 160  nonStay 0  reason cap  dest 0  awards 0
persona 4 care>goal>safety  turns 160  nonStay 0  reason cap  dest 0  awards 0
persona 5 care>safety>goal  turns 160  nonStay 0  reason cap  dest 0  awards 0
```

6인격 전부 160턴 내내 한 걸음도 안 걷는다. 같은 함수를 `guidedBomb` 없이(시드 보드) 부르면 persona 0 이 **31턴 `complete`, awards 3** 이다. 진단이 맞다.

**§3 Task 0 의 반증 기준은 이 표다.** 처방 후 `nonStay > 0` 인 인격이 하나라도 나오면 계속, 여전히 전부 0 이면 §3 을 접고 §1·§2 만 남긴다.

### 0.3 §4 의 열린 갈래가 닫혔다 — **엔진 변경 불필요**

§4 는 "리포트 화면이 `posed` 를 읽는지 `awards` 를 읽는지는 구현 시 확인하고, `awards` 만 읽는다면 §4 의 엔진 변경은 불필요해질 수 있다"고 두 갈래를 열어 두었다. **재 봤고, 두 번째 갈래가 맞다.**

- `P.posed` 는 `app.js` 와 `campaign.js` 의 **코드에서 0회 소비**된다(`grep` 매칭은 전부 주석).
- 화면이 읽는 것은 `.awards` 뿐이다 — `app.js:634`, `app.js:718`, `app.js:972` 세 곳 모두 `awards.map(w => w.turn)`.
- `P.posed` 의 유일한 실제 소비처는 `engine.js:8159 _parkReadDone` 하나다.

그리고 그 `_parkReadDone` 은 §4 의 서술대로 **`needPairs` 를 본다**(`engine.js:8161`: `if (!P.st.park.needPairs) return true;`). 즉 `readPairs` 를 켜서 `posed` 를 쌓아도 완주는 안 잠긴다 — 그 점에서 §4 의 설계는 안전했다.

**그러나 안전한 변경일 뿐 필요한 변경이 아니다.** `posed` 를 쌓아도 그것을 읽는 화면이 없다. `Y20-PAIR-POSES` 게이트는 `parkPairExpressed(st, moves, pair)` 로 직접 세면 된다 — `campaign.js:2543` 이 이미 그 방식을 "pair-posed = `parkPairExpressed > 0` with skip = `PARK_CAL_TURNS`" 로 쓰고 있다.

**결정: §4 의 `park.readPairs` 신설과 `P.posed` 적재 조건 확장을 하지 않는다.** 스펙 자신이 "그 경우 변경을 넣지 말고 이유를 기록한다"고 적었고, 이것이 그 기록이다. 엔진 변경 하나가 통째로 빠진다.

### 0.4 Risk 2 에 자동 증인을 붙인다 (스펙에 없던 것)

Risk 2 는 "`_parkBombBlocked`·`_parkBombTargetKey` 는 시드 보드와 공유하는 함수다. 변경마다 시드 보드의 보드 해시와 `PARK_BOMB_SHIPPABLE` 을 재확인한다"고 적는다. **재확인하라는 지시는 있는데 그것을 지키는 자동 증인이 없다.** 사람이 잊으면 조용히 새고, 그 누수는 승격된 시드 보드를 오염시킨다.

같은 날 시연 가독성 스펙이 `CROSS-DEMO-SEAM` 이 눈이 멀어 포크 누수를 못 본다는 것을 발견하고 지문 핀을 새로 세운 것과 **같은 처방**을 여기에도 쓴다. 베이스라인 지문(2026-08-05 실측):

| 시드 | 보드 지문(sha256 앞 16) | persona 0 playout |
|---|---|---|
| 3 | `1c933f91edb9c863` | 31턴 `complete`, awards 3 |
| 7 | `cce44f31142deef8` | 31턴 `complete`, awards 3 |
| 11 | `b97277d8674642b2` | 31턴 `complete`, awards 3 |

`PARK_BOMB_SHIPPABLE` = `true` (engine.js. `campaign.js` 에는 없다 — Risk 2 가 "재확인" 대상으로 적은 것은 엔진의 이 boolean 이다).

**새 게이트 `Y20-SEED-BOARD-FROZEN`** 이 이 세 지문과 `PARK_BOMB_SHIPPABLE` 을 지킨다. §5 의 게이트 표에 추가한다.

---

## Problem Statement

y20 가이드 무대의 오른쪽 위 방("노란 방")은 지금 세 가지가 동시에 어긋나 있다.

1. **장면이 딜레마를 안 만든다.** 방 안에 잠자는 노란 몸이 (7,2)에 있고 나무 상자가 (7,3)에
   있으며 체인 보석 셋은 (5,1)·(6,2)·(5,3)에 흩어져 있다. 나무를 뚫으면 지름길이 열리고 1행으로
   돌아가면 우회가 되지만, 보석이 흩어져 있어 "무엇을 위해 뚫는가"가 화면에서 안 읽힌다.
2. **오라클이 이 판을 한 걸음도 안 걷는다.** 6인격 전부 spawn (9,10)에서 160턴 내내 `stay`이고
   `dest 0`, `introOpened false`다(2026-08-05 실측, 시드 3, `_parkBombBuild({...guidedBomb:true})`
   직접 호출). 우리 안에 보석이 없고 우리 밖 보석은 route 지표에서 거리 Infinity라, 배송 goal
   태도의 argmin이 `stay`로 무너진다. 모듈 facet은 좁히기만 하므로 facet 쪽에서 이걸 못 살린다.
3. **안전 마음이 판 전체에서 표를 한 번도 안 던진다.** 가이드 판은 `safe` 벽이 없는데
   `_PARK_BOMB_ATT_WALL.C`는 `'safe'`를 가리킨다. 그래서 `b.face.safe === undefined` →
   `_parkBombTargetKey`가 `undefined` 반환 → `_parkBombCtx`가 C를 **`skip: true`(만족 → 빈
   prefer)** 로 분류한다(2026-08-05 실측: `held` 다리에서 `skip {G:false, C:true, N:false}`).
   빈 prefer는 "이 마음은 할 말이 없다"가 아니라 "이 마음은 비켜선다"이므로, G-C 쌍은 이 판에서
   **구조적으로 설 수 없다**. 튜토리얼 §04에 적힌 라이브 쌍 0/36은 시드 탓이 아니라 이것이다.

세 번째가 첫 번째의 원인이기도 하다. 목표와 안전이 갈리는 장면을 화면에 그려도, 안전 마음이
비켜선 상태면 그 갈림은 채점되지 않는다.

## Goals

- 노란 방을 **폭탄으로 뚫고 갈 것인가, 걸어서 돌아갈 것인가**가 한 칸에서 갈리는 장면으로 다시 깐다.
- 그 갈림이 **G-C(목표 vs 안전) 쌍으로 실제 채점**되게 한다.
- 체인 보석 셋은 **폭탄을 한 번도 더 안 써도** 도달 가능해야 한다(설계법 4: 벽은 지름길이지 열쇠가 아니다).

## Non-Goals

- 시드 보드(`guidedBomb` 없는 판)의 기하, `_parkBombAdmissible`, `PARK_BOMB_SHIPPABLE`,
  campaign의 `ship` 플래그 — 전부 그대로 둔다. 이 spec은 승격 재판단이 아니다.
- 파랑의 12칸 우리, 레일 철((3,6)·(4,6)·(5,7)·y=8 지붕), 분홍의 막힌 찜 오프너 — 그대로 둔다.
- `needPairs` 복구 — 하지 않는다. 이유는 §4에 적는다.

## Approaches Considered

### A. 구멍 정확히 둘 (채택)

보석 Γ를 철로 완전히 감싸고 출입구를 (6,3) 나무 상자와 (7,1) 열린 칸 딱 둘로 한다. 사용자가
말한 "우회로 하나랑 막힌 박스 하나"를 글자 그대로 만족한다.

대가: (8,1)이 보석 (8,2)에 붙으므로 반드시 철이어야 하고, 그러면 동쪽 9·10열에서 (7,1)로 가는
길이 끊긴다. 따라서 칸막이 열린 틈을 x=9에서 x=5로 옮겨 방을 서쪽에서 들어오게 해야 하고,
우회로는 5칸으로 짧아진다.

### B. 긴 우회 (기각)

칸막이 틈을 둘(x=5, x=10) 두고 동쪽 열을 타고 1행으로 돌아 들어오게 하면 우회가 약 11칸이 되어
"돌아간다"가 몸으로 읽힌다. 그러나 (8,1)이 열려 있어야 하므로 북쪽 입이 (7,1)+(8,1) 두 칸이 되고,
"철이 감싸고 길은 둘"이라는 요구가 깨진다. 사용자가 A를 골랐다.

### C. 맵만 고치고 채점기는 그대로 (기각)

작업량이 작고 실패 위험이 없다. 그러나 §Problem 3이 남아 장면이 화면에만 있고 채점에는 없다.
사용자가 "쌍 채점까지 살리기"를 골랐다.

## Design

### §1 맵 — `_parkBombGuidedStage` 개조

방 영역은 x=5..10, y=1..3. 개조 후 배치:

```
        x= 4  5  6  7  8  9 10
  y=1     #  .  .  ▣  ▩  ▩  ▩       ▣ 열린 문 (7,1)
  y=2     #  .  ▩  ◆  ◆  ▩  ▩       ▥ 나무 상자 (6,3)
  y=3     #  b  ▥  ◆  ▩  ▩  ▩       ◆ 보석 Γ (7,2)(8,2)(7,3)
  y=4     #  ⬚  #  #  #  #  #       b 방 폭탄 (5,3) · ⬚ 칸막이 틈 (5,4)
```

| 항목 | 지금 | 바꿈 |
|---|---|---|
| 노란 잠자는 몸 | `bombScene.sleeper = (7,2)` | 삭제 |
| 체인 보석 0·1·2 | (5,1) (6,2) (5,3) | **(7,2) (8,2) (7,3)** |
| 나무 `gem` face | (7,3) | **(6,3)** |
| 철 — 포켓 감싸기 | — | (6,2) (8,1) (9,2) (8,3) |
| 철 — 나머지 채우기 | — | (9,1) (10,1) (10,2) (9,3) (10,3) |
| 칸막이 y=4 열린 틈 | x=9 | **x=5** (x=2 나무 문은 그대로) |
| 방 폭탄 | (10,3) | **(5,3)** |
| 분홍 계약 보석 | (2,2) | 그대로 |

보석 Γ는 ㄱ을 좌우 반전한 모양이다: (7,2)에서 오른쪽으로 (8,2), 아래로 (7,3). 두 출입구에
동시에 붙는 3칸 Γ는 이 배치 하나뿐이다 — (6,3)에 붙는 칸은 {(5,3),(6,2),(7,3)}, (7,1)에 붙는 칸은
{(6,1),(8,1),(7,2)}이고, 두 집합에서 하나씩 고르면서 Γ가 되는 조합이 유일하다.

방 폭탄이 (5,3)에 있는 것은 의도다. (5,3)은 방으로 들어서는 첫 칸이므로 **획득은 강제, 사용은
선택**이 된다. 손에 폭탄이 있는 채로 갈림길에 서는 것이 이 장면의 형태다.

**두 갈래의 값**
- 폭탄: (5,3)에서 (6,3)에 심고 퓨즈 3박 → (6,3)(7,3) 순으로 진입. 폭발 크로스는 (5,3)(6,3)(7,3)
  이므로 **심은 자리에 그대로 서 있으면 ♥−1**. 물러나는 박자가 안전 비용이다.
- 우회: (5,3)→(5,2)→(5,1)→(6,1)→(7,1)→(7,2), 5걸음. 폭탄을 안 쓰고 ♥도 안 문다.

**설계법 4 검산.** 보석 셋은 우리 문(intro) 하나만 뚫으면 (7,1)로 걸어 들어가 전부 주울 수 있다.
나무 (6,3)은 지름길이지 열쇠가 아니다. 구현 후 도달성 BFS로 못 박는다(§5).

### §2 노란 몸을 빼면 같이 죽는 것

몸 하나가 아니라 배선 여섯이다. 하나라도 남기면 정의되지 않은 필드를 읽거나, 지워진 좌표를
못 박은 검사가 죽는다.

| 위치 | 무엇 |
|---|---|
| `engine.js` `_parkBombBlocked` | sleeper 분기 — 몸을 통과 못 하게 하던 조기 반환 |
| `engine.js` `PARK_FIELD_MECHS.bomb.tick` | 폭발이 그를 깨우던 블록(`sleeperGone`, `wokeAt`) |
| `engine.js` `_parkBombGuidedStage` | `bombScene`의 `sleeper` / `sleeperGone` / `wokeAt` 필드 |
| `app.js` `_paintParkBomb` (≈8391) | 몸 페인터 — `_parkActor` + `_parkSleepBubbles` 호출부 |
| `engine.test.js` | `Y20-SLEEPER-BLOCKS` 전체 · `Y20-GUIDED-STAGE`의 sleeper 단언 · `Y20-STEEL-VS-WOOD`의 (7,2) 단언 · `Y20-GUIDED-APP`의 `sleeperGone`·`wokeAt` 소스 검사 |
| `tutorial/index.html` | §04 로스터 y20 줄(996행) · 도감 설명문(2127행 "노란 에이전트는 눈을 감고 자며…") |

`_parkSleepBubbles`는 y46 분홍 동료도 쓰므로 **삭제하지 않는다**. y20 쪽 호출부만 뗀다.

### §3 채점기 — 왜 지금 0이고, 무엇을 고치는가

두 결함이 직렬로 걸려 있다. 순서를 지켜야 한다.

**결함 1 — 오라클이 우리를 못 나온다.** 이것이 먼저다. 이걸 못 고치면 §3의 나머지는 잴 수조차
없다. 그래서 이 작업은 **반증 우선**으로 배치한다: 처방을 넣고 6인격이 우리 밖으로 나오는지만
먼저 재고, 안 나오면 §3 전체를 접고 §1·§2만 남긴 채 "쌍 복구 실패"로 보고한다.

처방 후보는 route 지표가 안 열린 face를 통과 후보로 보게 하는 것이다. 지금은 `_parkBombBlocked`가
`who === 'route' && dyn.held && !dyn.lit`일 때만 face를 연다(설계법 2). 폭탄을 안 든 walker에게도
열면 배송 goal 태도가 갈 곳을 되찾는다. **이 변경은 설계법 2를 넓히므로, 시드 보드의 보드 해시·
`PARK_BOMB_SHIPPABLE`·admits가 한 바이트도 안 움직이는지 먼저 확인한다.** 움직이면 `guidedBomb`
전용 분기로 좁힌다(그 경우 시드 보드는 옛 조건을 그대로 쓴다).

**결함 2 — 안전 마음이 목표를 못 갖는다.** 보드가 자기 att→목표 지도를 선언하게 한다.

```
b.attTarget = { G: K(6,3),   // 나무 face — 심을 대상
                C: K(7,1),   // 열린 문 — 걸어갈 칸
                N: K(2,4) }  // cage face — 분홍의 계약 보석 문
```

`_parkBombTargetKey`는 `b.attTarget`이 있으면 그것을 읽고, 없으면 지금의 `_PARK_BOMB_ATT_WALL`
경로를 그대로 탄다. 시드 보드는 `attTarget`을 선언하지 않으므로 한 줄도 안 바뀐다.

C의 목표는 face가 아니라 walkway 칸이다. 그래서 "만족(satisfied) → 빈 prefer" 판정을 face 전용에서
분리해야 한다. face형 목표는 지금처럼 "그 벽이 열렸거나 내 퓨즈가 타는 중"이면 만족, 칸형 목표는
"그 칸에 도달했다"면 만족으로 읽는다. 도달 전까지 C는 빈 prefer가 아니라 **좁히는 prefer**를 낸다.

**세 쌍이 서는 자리.** 셋이 서로 다른 자리에서 선다.

| 자리 | 상태 | 갈리는 쌍 |
|---|---|---|
| 분홍 (1,5) 근처, 폭탄 2를 들고 | N은 바로 옆 cage face (2,4), G·C는 멀리 동쪽 | G-N, C-N |
| 방 입구 (5,3), 폭탄 3을 들고 | G는 (6,3) 심기, C는 (5,2) 북진 | **G-C** |

### §4 판독은 채우되 완주는 안 잠근다

`P.posed`는 `park.needPairs`가 켜져 있을 때만 쌓인다(`engine.js` 8226·8330행). 가이드 판은
`needPairs`를 지운 상태다(`_parkBombGuidedStage` 끝의 `delete park.needPairs`).

**`needPairs`를 복구하지 않는다.** 복구하면 `_parkReadDone`이 `posed.size === 3`을 요구하게 되어,
사람이 보석을 다 주워도 판이 안 끝나는 옛 고장이 그대로 돌아온다. `Y20-GUIDED-COMPLETES`가 바로
그것을 막으려고 지운 것이다.

대신 **기록과 요구를 분리한다.** `P.posed` 적재 조건을 `park.needPairs`에서
`park.needPairs || park.readPairs`로 넓히고, `_parkReadDone`은 지금처럼 `needPairs`만 본다.
가이드 판은 `park.readPairs = true`를 켠다. 그러면 쌍은 판독에 쌓이고 완주는 안 잠긴다.

`P.awards`는 지금도 `needPairs`와 무관하게 항상 쌓인다(8225행). 리포트 화면이 `posed`를 읽는지
`awards`를 읽는지는 구현 시 확인하고, `awards`만 읽는다면 §4의 엔진 변경은 불필요해질 수 있다 —
그 경우 변경을 넣지 말고 이유를 기록한다.

### §5 검사 — 무엇을 못 박는가

기존 게이트를 지우는 것이 아니라 **새 기하로 다시 쓴다**. 좌표를 못 박는 검사가 없으면 다음
개조가 조용히 이 장면을 무너뜨린다.

| 게이트 | 무엇을 못 박나 |
|---|---|
| `Y20-GUIDED-STAGE` (개정) | 보석 Γ 세 좌표 · 나무 face (6,3) · 방 폭탄 (5,3) · 칸막이 틈 (5,4) |
| `Y20-GEM-POCKET` (신규) | 포켓의 출입구가 **정확히 둘**이다 — Γ 3칸에 인접한 비-벽 칸이 (6,3)과 (7,1)뿐 |
| `Y20-STEEL-VS-WOOD` (개정) | 우리 12칸 · 나무 문 하나 · **보석 셋이 폭탄 0회 추가로 도달 가능**(BFS) |
| `Y20-DETOUR-OR-BOMB` (신규) | 우회가 살아 있고((5,3)에서 첫 보석 (7,2)까지 5걸음), (6,3) 폭발 크로스가 (5,3)을 덮는다(안전 비용의 근거) |
| `Y20-SLEEPER-BLOCKS` | **삭제** — 주제가 사라졌다 |
| `Y20-GUIDED-APP` (개정) | sleeper 소스 검사 제거, ZERO-TEXT·C1 단언은 유지 |
| `Y20-PAIR-POSES` (신규, §3 성공 시에만) | 6인격 playout에서 G-C가 서는 트라젝토리 수를 **센다**. `if (rec)` 로 감싸지 않고 측정값을 그대로 단언한다 |
| `Y20-SEED-BOARD-FROZEN` (신규, §0.4) | 시드 보드 세 지문(seed 3·7·11)과 `PARK_BOMB_SHIPPABLE` — 공유 함수 개조가 승격된 보드로 새는지의 자동 증인 |

`Y20-PAIR-POSES`는 §3 Task 0이 실패하면 **작성하지 않는다**. 공허하게 green인 바를 남기지 않는다.

`Y20-PAIR-POSES`는 `P.posed`가 아니라 **`parkPairExpressed(st, moves, pair)`로 직접 센다**(§0.3). `posed`는 `needPairs` 없이는 안 쌓이고, 이 판은 `needPairs`를 지운 채로 두기 때문이다.

`Y20-SEED-BOARD-FROZEN`은 다른 신규 게이트와 달리 **처음부터 green이 맞다** — 요구가 아니라 사진이다. 대신 지문 한 글자를 일부러 바꿔 red가 나는지 확인해 이빨이 있음을 증명한다.

### §6 문서

- `tutorial/index.html` §04 y20 줄 — 설명문에서 노란 몸을 빼고 새 장면을 적는다. 수치 칸은
  §3 재측정 결과로 갱신하되, 새 값이 옛 값과 같으면 **보드 해시 델타로 "재측정이 공허했나"를
  먼저 반증**하고 그 근거를 함께 적는다.
- 도감 설명문(2127행) — 노란 몸 문장을 새 장면 문장으로 교체.

## Risks

1. **§3 Task 0이 실패할 수 있다.** route 도메인을 넓혀도 배송 goal 태도가 우리 밖 보석을 못 볼
   가능성이 있다(우리 밖 face가 아니라 우리 안 폭탄이 먼저 잡혀야 하는 순서 문제). 실패하면
   맵만 남기고 정직하게 보고한다. 이 위험 때문에 Task 순서가 반증 우선이다.
2. **시드 보드 오염.** `_parkBombBlocked`·`_parkBombTargetKey`는 시드 보드와 공유하는 함수다.
   변경마다 시드 보드의 보드 해시와 `PARK_BOMB_SHIPPABLE`을 재확인한다. 움직이면 guided 전용
   분기로 좁힌다.
3. **선재 red.** 이 저장소는 베이스라인에 red가 31건 있고, `test:fast`는 한 샤드가 죽으면 나머지를
   kill한다. 판정은 "전부 green"이 아니라 **이름·메시지 두 grain의 델타 0**으로 한다. 작업 전에
   베이스라인을 먼저 뜬다.
4. **새 바가 green이어도 공허할 수 있다.** `Y20-PAIR-POSES`가 green이면 "원래 green이었나"를
   개조 전 커밋에서 같은 검사를 돌려 반증한다.

## Open Questions

없음. 남은 판단(리포트 화면이 `posed`를 읽는지 `awards`를 읽는지)은 구현 중 확인할 사실이지
설계 결정이 아니다 — §4에 두 갈래를 다 적어 두었다.

**2026-08-05 추가: 그 판단이 내려졌다.** §0.3 대로 화면은 `awards`만 읽고 `posed`는 코드에서
0회 소비된다. §4의 엔진 변경(`park.readPairs` 신설 + `P.posed` 적재 조건 확장)은 **넣지 않는다**.
§4 본문은 설계 기록으로 남기되, 구현 대상이 아니다.
