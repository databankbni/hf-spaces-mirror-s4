# 마당 레지스트리 — 모든 맵에 이름을 주고, 튜토리얼이 전수를 반영한다

**날짜:** 2026-07-30
**상태:** 설계 승인 (구현 계획 대기)

## 목표

park의 **모든 보드**가 "이 맵은 무엇인가"라는 질문에 한 곳에서 답하게 만든다. 그 위에서
튜토리얼 §04가 **32개 마당 전수**를 균일한 도감으로 반영하고, 카드마다 논문 kind 분류를 배지로 싣는다.

지금은 그 질문에 답하는 곳이 **한 군데도 없다**:

- `_parkCrossBoard`(campaign.js:3570)는 캠페인 층에 흩어진 4갈래 switch다.
- `_PARK_KIND_ARCHS_X`(engine.js:9004)는 **걷기 아키타입 6종만** 안다.
- field 마당 25종은 **이름조차 없다** — `arch-facts.json`에서 `(none)`으로 떨어진다.

## 측정 근거

모든 수치는 실측이다. 추정치는 이 문서에 없다.

### 실측 1. 골격은 네 계보에서 온다

`_parkCrossBoard`의 분기가 곧 계보다. `parkCrossings(1)` 전수 해결 — **시드 1, 30슬롯, 19.2초**:

| 계보 | 다리 수 | `cell.arch` | 골격 출처 |
|---|---|---|---|
| 걷기 아키타입 풀 | demo 16 · play 3 | 있음(시드가 뽑음) | `park`·`serpent`·`court`·`comb` |
| SLIDE 모듈 | demo 5 · play 1 | `court`로 못박힘 | `PARK_SLIDE_ARCH` |
| PUSH 모듈 | demo 9 · play 1 | **없음** | `makeParkPushTask` 자체 기하 |
| FIELD 모듈 | play **25** | **없음** | mechanic 25종이 각자 제 마당 |

`arch-facts.json`의 `(none)`은 정확히 **PUSH 다리 + FIELD 다리**였다. SLIDE는 이미 `court` 카드로 덮여 있다.

### 실측 2. field 마당 25종은 슬롯과 1:1이고, 골격 가족으로 묶이지 않는다

지형 서명 실측(시드 1, 칸 수). 발췌:

| id | N | walk | verge | deep | wall |
|---|---|---|---|---|---|
| `bomb` | 12 | 75 | 8 | 3 | 54 |
| `siege` | 13 | 121 | 0 | 0 | 48 |
| `shifter` | 13 | 121 | 0 | 0 | 48 |
| `fire` | 15 | 48 | 0 | 0 | 165 |
| `downed` | 16 | 52 | 44 | 100 | 60 |
| `log` | 17 | 75 | 84 | 24 | 106 |

N이 12~17로 흩어지고 deep은 0~100이다. **묶일 가족이 없다.** 그리고 `siege`와 `shifter`는
지형만 보면 **똑같은 빈 11×11**이다 — 마당의 정체는 지형이 아니라 `park.<id>`에 담긴
**entity 배치**에 있다.

따라서: mechanic마다 *지형 골격* 산문 카드를 쓰면 가장 새롭고 흥미로운 셀에서 정확히 텅 빈다.
카드가 실어야 하는 것은 지형이 아니라 **정체(identity) + entity 인벤토리 + kind 배지**다.

### 실측 3. entity 주머니는 규칙적이라 일반 열거가 가능하다

field 마당은 예외 없이 `park.<fieldMech>`에 제 것을 담는다(추가로 `park.dyn`, 일부 `park.geom`/`park.water`).
mechanic 이름을 모르는 코드도 주머니를 찾을 수 있다. 다만 주머니 안은 균질하지 않다 —
`stones.fresh`는 `Set(4)`(기하)이고 `burst.period`는 `6`(튜닝 상수)이다. 그래서 **구조 사실은
측정으로, 산문은 저작으로** 나눈다. 기존 6장 아키타입 카드가 이미 그 형태다(`look`/`note`는 저작,
`demo`/`play`/`spread`는 측정).

### 실측 4. field 기하를 걷기 아키타입 풀로 재기초하는 것은 불가능하다

세 군데가 막는다:

- **`campaign.js:3788`** — 걷기 셀의 스윕 풀이 `_PARK_KIND_ARCHS_X[kind]`이고
  `rot = baseSeed % cands.length`다. 항목을 더하면 `cands.length`가 바뀌어 **x4·x5·x7이 앉는
  arch가 바뀐다** → 출하된 세 슬롯의 측정이 무효가 된다.
- **`engine.js:9123`** — `archIdx`가 skel rng 시드에 들어간다(`archIdx * 389`).
- **`engine.test.js:4783` `PARK-ARCHS-X`** — X의 **모든** 항목을 걷기 생성기로 인증한다
  (gengrid·signature·form-demo·topology·phase, 0 fallback). field 마당은 걷기 생성기로 지어지지
  않으므로 hard fail이다.

선례도 같은 방향을 가리킨다: y8은 전용 기하(벽으로 감싼 중립 진입 복도, k=2)로만 승격됐고,
y29는 기하를 바꾸자 admission이 dead/sig로 붕괴했다(두 스파이크 infeasible). 저 풀은 정리되지 않은
잔재가 아니라 **걷기 생성기의 파라미터 공간**이다.

**결론:** 통일은 기하 층이 아니라 **정체·이름·디스패치 층**에서 한다. 기하는 한 바이트도 바뀌지 않는다.

### 실측 5. kind 문자가 코드와 문서에서 어긋나 있고, 게이트가 없다

- 코드의 kind는 `m1 m2 m3 m4 m7`이다(`_PARK_KIND_ARCHS`/`_PARK_KIND_GOALS` 키 실측).
  `m5`·`m6`은 engine.js·campaign.js에 **0회** 등장한다.
- `tutorial/index.html`은 2026-07-30 09:48 시점에 `m7` → `m5`로 개명되어 있다(m5 4회, m7 0회).
  ARCHS 배열의 `kinds:` 항목까지 일관되게 바뀌었다.
- `check-doc.mjs`에는 **kind 문자 검사가 없어** 이 개명이 조용히 통과했다.

**결정:** 표면 문자는 **논문 문자(M1~M5)**로 못박고, 모든 카드·표에 **코드 문자를 병기**하고,
매핑표를 §04·§10에 싣고 **게이트로 지킨다**. 매핑은 kind에서 끝나지 않는다 — 배려 축도
**논문 D = 코드 N**이고, 코드의 `D`는 미측정 꼬리(논문 N)다.

### 실측 6. 로스터가 이미 red이다

```
$ node tutorial/check-doc.mjs
FAIL
  A. 도감 카드 집합 != 크로싱 집합
    도감 31장 vs PARK_CROSSINGS 30개. 없는 것: y33 / 중복: (없음) / 모르는 것: y29 y31
```

`8e14e62`에서 y29 `statue`·y31 `relay`의 **슬롯**이 드롭되고(모듈은 남음) y33 `yield`가 들어왔다.
현재 로스터는 **30슬롯 · 라이브 15 · 미리보기 15**다(`ship` 실측 카운트).

## 아키텍처

세 부분. Part 1·2는 엔진, Part 4는 문서. **Part 3(지형 프리미티브 이관)은 이 스펙의 범위 밖**이다.

### Part 1 — `PARK_YARDS` 레지스트리 (engine.js, 순수 추가)

park의 모든 마당을 담는 단일 표. **32항목** = 걷기 6 + PUSH 1 + FIELD 25.
(SLIDE는 새 항목이 아니라 `court` 항목에 계보 표시로 붙는다 — `PARK_SLIDE_ARCH`가 그리로 못박기 때문.)

항목 하나의 모양:

```
{ id,                 // 마당 이름 — 걷기는 arch 이름, field는 mechanic id, push는 'push'
  lineage,            // 'walk' | 'push' | 'slide' | 'field'
  kindsDeclared,      // 이 마당이 살 수 있다고 선언된 kind — 걷기는 _PARK_KIND_ARCHS_X 역인덱스
  build }             // 이 마당을 짓는 함수의 참조
```

**field 항목은 `PARK_FIELD_MECHS`에서 자동 파생한다** — mechanic을 하나 더 지어도 레지스트리에
줄이 늘지 않는다. `_parkCrossBoard`가 mechanic 이름을 하나도 안 부르는 기존 약속과 같은 규율이다.

`N`과 지형 구성은 레지스트리에 **적지 않는다** — 지어 보면 나오는 값이라, 적어 두면 두 진실이
생긴다. 스위프가 측정해서 `yard-facts.json`에 싣는다.

### Part 2 — `parkYardOf` + `parkBoardBuild`

```
parkYardOf(kind, cell)    -> yard id            // 아무 보드에나 마당 이름을 답한다
parkBoardBuild(kind, cell) -> board             // 단일 빌드 진입점
```

`parkYardOf`가 "맵만 보고 종류를 판단한다"를 코드에서 참으로 만드는 함수다. `parkBoardBuild`는
`_parkCrossBoard`의 4갈래 switch를 흡수해, campaign.js 쪽은 호출 한 줄로 접힌다.

**불변 조건 — 바이트 동일.** 30슬롯 × 2다리 × 시드 범위에 대해, 지형(walkway/verge/deep/wall)과
entity 주머니를 해시해서 변경 전 기준선과 **동일**해야 한다. 다르면 게이트가 red다.
기하를 바꾸지 않는 것이 이 작업의 전부이므로, 이 게이트가 작업의 정의다.

### Part 4 — 스위프와 튜토리얼

**`tools/yard-sweep.mjs`** (`tutorial/arch-sweep.mjs` 확장·개명) — 모든 다리가 마당 id를 가지므로
`(none)`이 사라진다. 마당마다 두 가지를 따로 낸다:

- **선언 kind** — 레지스트리가 말하는 것
- **실측 kind** — 시드 스윕에서 실제로 관찰된 것 (**시드 범위 명기**)

이 둘은 어긋나며, 어긋남 자체가 실측 결과다. 예: `court`는 m3의 선언 풀(`['islands']`)에 없는데
y46·y53의 SLIDE 시연으로 **m3에서 관찰된다** — SLIDE가 kind와 무관하게 arch를 못박기 때문이다.

출력: `tutorial/yard-facts.json`. 32마당 × (계보 · 선언 kind · 실측 kind · N · 지형 구성 · 쓰는 슬롯).

**튜토리얼 §04 — 32카드 균일 도감.** 카드마다: 마당 이름 · 계보 · **kind 배지(논문 문자 + 코드 병기)** ·
N · 지형 구성 · 쓰는 슬롯 · entity 인벤토리 · 저작 산문 한두 줄. 실측 배지 예:

- `siege`·`beacon`·`burst`·`shifter` → **M3**
- 나머지 field 21종 → **M1**
- `push` 마당 → **M1·M3 둘 다** (y52·y54가 M3인데 PUSH 시연을 쓴다)

**§04 매핑표** — 문자가 어긋나는 곳을 한 표에 못박는다:

| 논문 | M1 | M2 | M3 | M4 | M5 |
|---|---|---|---|---|---|
| **코드** | `m1` | `m2` | `m3` | `m4` | **`m7`** |

`m5`·`m6`은 코드에 존재한 적이 없다. 배려 축은 논문 `D` = 코드 `N`.

**§05·§03 로스터 수리** (실측 6이 red이므로 선행):

- y29·y31 행 제거 → §05 말미 **"접힌 슬롯 둘"** 기록 절. 슬롯을 접은 이유를 남긴다
  (y29는 하트 예산 0 마진, y31은 결합 쌍 바가 원리상 0 고정). 모듈은 살아 있고 y46·y53이 계승한다.
- y33 `yield` 외나무다리 행 신설. 아이디어 보드의 y33 서치라이트(`beam`)와 **번호가 충돌**하므로
  두 곳 모두에 경고를 남긴다.
- 수치 갱신: 31 → **30타일**, 라이브 **15**, 미리보기 **15**.

**새 게이트 2개** (`check-doc.mjs`):

1. **kind 문자 합치** — 도감이 쓰는 kind 문자 집합이 선언된 매핑을 통해 코드의 kind 키와 맞는지.
   `m7`을 `m5`로 조용히 개명하는 일이 다시 일어나면 red가 된다.
2. **마당 전수 커버** — 도감 카드 집합 == `PARK_YARDS` 전수. 새 field mechanic을 지으면
   튜토리얼이 red가 되어 카드를 요구한다.

## 검증

| 무엇 | 어떻게 |
|---|---|
| 기하 불변 | 30슬롯 × 2다리 지형+entity 해시가 기준선과 바이트 동일 |
| 레지스트리 전수 | `PARK_YARDS` == 걷기 6 + push 1 + `PARK_FIELD_MECHS` 사용분 25 |
| `parkYardOf` 전역성 | 30슬롯 × 2다리 어느 셀에도 `null`을 반환하지 않음 |
| 문서 합치 | `check-doc.mjs` green (검사 A + 새 게이트 2개) |
| 회귀 | `node engine.test.js` 전체 — **실측 약 32분, 301개**. background 전용 |

**비공허성:** 새 게이트는 처음부터 green일 수 있다. 각 게이트에 "원래 green이었나"를 재서
실측 수치(단위·시드 범위)를 주석에 남긴다. 기하 해시 게이트는 일부러 마당 하나를 흔들어
red가 되는 것을 확인한 뒤 되돌린다.

## 위험

- **병행 라이터** — `tutorial/index.html`이 이 세션 중에(09:48) 바뀌었다. 튜토리얼 편집 직전에
  파일을 다시 읽고, mtime을 확인한다. 덮어쓰기 금지.
- **소스 게이트는 부분문자열 스캔** — engine.js에 `document`/`canvas`/`setTimeout` 문자열 추가 금지.
  새로 쓰는 영어 주석에도 넣지 않는다(과거에 주석의 `documents`·`window`가 게이트를 깼다).
- **스위프는 10분을 넘을 수 있다** — background 전용, 테스트 스위트 합류 금지.
- **경로에 공백** — 모든 셸 명령에서 경로를 따옴표로 감싼다.

## 범위 밖

- **Part 3 · 지형 프리미티브 이관** — `ring`·`bare`·`band`·`lane`을 추출해 field 빌더 25개를
  하나씩 이관하는 작업. 매 이관을 같은 해시 게이트로 증명한다. 다음 세션.
- **field 기하를 걷기 아키타입 풀로 재기초** — 실측 4가 불가능함을 보였다. 원한다면
  셀 단위 실험으로만, 승격 바 재측정을 각오하고.
