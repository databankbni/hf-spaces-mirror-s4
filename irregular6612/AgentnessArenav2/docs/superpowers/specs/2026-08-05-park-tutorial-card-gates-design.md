# 연습 마당 튜토리얼 — 두 안내 카드를 중앙 게이트로 설계

**날짜**: 2026-08-05
**대상**: 파크 연습 마당 튜토리얼 (`G.parkTut`, `#tutCards`, `#handoffCard`)
**한 줄**: 지금은 두 안내 카드가 시연 옆에서 흘러가는 자막이다. 이 설계는 둘을 화면 가운데 세워, 각자 **다음 단계를 여는 문**으로 바꾼다.

> **묶인 작업**: 같은 날 확정된 `2026-08-05-boot-loading-gauge-design.md`(부팅 게이지), `2026-08-05-demo-legibility-y20-y46-y50-design.md`(y20·y46·y50 시연 가독성), `2026-08-05-y20-gem-pocket-design.md`(y20 보석 포켓)와 한 계획으로 묶인다 — `docs/superpowers/plans/2026-08-05-tutorial-gates-and-boot-gauge.md`. 이 스펙은 `app.js` 의 튜토리얼 함수들만 건드리므로 나머지 둘과 함수 영역이 겹치지 않는다.

## 1. 왜

카드는 두 장이다.

| 카드 | 문구 | 지금 뜨는 자리 | 지금 뜨는 때 |
|---|---|---|---|
| 카드1 `#tutCardOrder` | "곧 한 주민의 산책을 지켜보게 됩니다 … 갈림길에 설 때의 선택들이 그 자기의 숨은 우선순위를 드러냅니다" | 보드 하단 (`bottom:14px`) | 튜토리얼 진입 즉시 — **그리고 700ms 뒤 시연이 알아서 시작한다** |
| 카드2 `#tutCardTransfer` | "시연의 세계와 플레이의 세계는 다릅니다 … 다음은 연습 마당: 화살표 키로 당신이 직접 걷습니다" | 보드 하단 | 카드1을 누른 직후 — **아직 1막 시연이 굴러가는 중** |

두 카드 모두 자기가 예고하는 사건과 어긋나 있다.

카드1은 "곧 지켜보게 됩니다"라고 말하지만, 그 말이 화면에 나타나는 순간 시연은 이미 출발했다(`startParkTutorial`이 `after(700, parkTutorialWatchTick)`을 건다). 읽는 동안 주민이 걷는다. 하단 배치라 시선도 보드 중앙과 카드 사이에서 갈린다.

카드2는 "다음은 연습 마당"이라고 예고하지만, 그 "다음"은 3막 시연이 다 끝난 뒤다. 카드가 사라지고 한참 시연을 더 본 뒤에야 예고한 일이 온다. 예고와 사건 사이에 시연 세 막이 통째로 끼어 있다.

고치는 방향은 같다: **카드를 그 사건 바로 앞으로 옮기고, 카드를 눌러야 사건이 시작되게 한다.** 자막을 문으로 바꾼다.

## 2. 바뀐 흐름

```
[현행]
튜토리얼 진입 ─┬─ 카드1 (하단)
               └─ 700ms ─ 시연 1막 ─ 2막 ─ 3막 ─ 연습 마당 + #handoffCard
                    ↑ 이 사이 어딘가에서 카드1 클릭 → 카드2 (하단) → 클릭 → 사라짐

[설계]
튜토리얼 진입 ── 카드1 (중앙 + 스크림, 보드 정지) ──[계속 →]── 700ms ─ 시연 1막 ─ 2막 ─ 3막
  ── 연습 마당 착석 + 카드2 (중앙 + 스크림) ──[직접 걸어보기 →]── #handoffCard ──[화살표]── 첫 걸음
```

카드1은 **시연의 문**, 카드2는 **연습 마당의 문**이다. `#handoffCard`("이제 당신 차례")는 지금 그대로 남아 카드2 뒤에 이어 나오고, 지금처럼 첫 입력이 지우면서 그 입력이 곧 첫 걸음이 된다.

## 3. 왜 `#handoffCard`를 철거하지 않는가

카드2와 `#handoffCard`는 같은 박자에 놓인다. 철거해 카드2가 흡수하는 안도 검토했으나, 사용자 결정은 **유지·순차**다. 근거는 둘의 역할이 다르다는 것이다.

- 카드2 = **개념** ("두 세계는 다르고, 옮겨지는 것은 자기뿐")
- `#handoffCard` = **의식** ("이제 당신 차례") — 본편 에피소드의 무언(無言) 핸드오프 의식이 무엇을 뜻하는지 여기서 한 번 가르치는 카드다(app.js 헤더 주석 P8.6 §A.1).

둘을 합치면 의식이 개념 설명에 묻힌다. 순차로 두면 "개념을 읽는다 → 문을 연다 → 의식을 본다 → 걷는다"가 된다. 대신 **동시에 뜨지 않게** 막는 가드가 필요하다(§4.3).

## 4. 구현

### 4.1 배치 — 중앙 + 스크림 (`style.css`)

`#stage`는 `position:relative`이고 보드 캔버스 540×540과 정확히 겹친다. `#annot`이 이미 `inset:0`으로 그 위에 얹혀 있으므로 스크림도 같은 상자를 쓴다.

- `.tut-card` — `bottom:14px` → `top:50%`, `transform:translate(-50%,-50%)`. 나머지(폭 440px, 테두리, 그림자)는 그대로.
- 새 `#tutScrim` — `#tutCards` 안의 형제 요소. `position:absolute; inset:0; background:rgba(10,12,16,.62); pointer-events:auto;` `#tutCards.on`일 때만 보인다.

스크림은 두 가지 일을 한다. 하나는 **보드를 어둡게 눌러 "게임이 당신을 기다린다"를 말하는 것**이고, 다른 하나는 **보드 클릭이 방향 이동으로 새는 것을 막는 것**이다. 두 번째가 없으면 게이트 중 보드를 클릭했을 때 `board`의 click 리스너가 그것을 방향키로 해석하고, `parkTutorialInput`이 beat 0에서 `_tutActNext()`를 불러 **1막이 통째로 건너뛰어진다**.

### 4.2 카드1 게이트 (`app.js`)

| 위치 | 변경 |
|---|---|
| `startParkTutorial()` | 끝의 `after(700, parkTutorialWatchTick)` **삭제**. `card: 1`은 그대로. 시연을 여는 유일한 손잡이가 카드1이 된다. |
| `parkTutCardNext()` | `card === 1` → `card = 0` 하면서 **여기서** `after(700, parkTutorialWatchTick)`을 건다. `card === 2` → `card = 0`만(마당은 이미 앉아 있다). |
| `parkTutorialWatchTick()` | 선두 가드에 `|| tut.card` 추가. 떠돌이 타이머가 게이트를 뚫지 못한다. |
| `parkTutorialInput(key)` | 순서를 바꾼다: **① `Escape` → `finishParkTutorial()` ② `if (tut.card) { parkTutCardNext(); return; }` ③ 기존 경로**. 지금은 맨 위에서 `tut.card = 0`으로 카드를 조용히 지운 뒤 beat 0이면 `_tutActNext()`를 부른다 — 게이트에서는 그게 "1막 건너뛰기"가 되어 틀리다. 게이트 중 키는 **"계속"이지 건너뛰기가 아니다**. |

`parkTutCardNext`는 현재 `const` 화살표다. §4.5의 게이트가 brace-cut으로 잘라 실행해야 하므로 **`function` 선언으로 바꾼다**(호이스팅되므로 순수 이득). `_tutWatchDone`도 같은 이유로 바꾼다.

### 4.3 카드2를 연습 마당 진입으로 (`app.js`)

| 위치 | 변경 |
|---|---|
| `_tutWatchDone()` | `tut.card = 2` 추가. `tut.handoff = true`는 **그대로 둔다**(둘 다 선다). |
| `syncParkHandoffCard()` | 표시 조건에 `&& !tut.card` 추가. 카드2가 떠 있는 동안 핸드오프는 숨고, 카드2를 누르는 순간 드러난다. |
| `parkTutorialInput(key)` | §4.2 ②가 `if (tut.handoff) tut.handoff = false;`보다 **앞**에 온다. 그래서 첫 입력은 카드2만 지우고 돌아가고, 두 번째 입력이 핸드오프를 지우며 첫 걸음이 된다. |

카드2 문구·버튼("직접 걸어보기 →")은 손대지 않는다. 이제 그 문구가 가리키는 마당이 카드 **바로 뒤**에 있으므로 예고와 사건이 맞는다.

### 4.4 건너뛰기 칩을 스크림이 삼키지 않게

`_tutSkipRect()`(보드 우상단 78×32)는 재방문자의 1클릭 출구이고, "첫 튜토리얼 프레임의 눈에 띄는 건너뛰기 칩"으로 코드에 문서화돼 있다(app.js:12217~12224). 스크림이 `pointer-events:auto`가 되면 이 칩이 죽는다.

스크림 클릭 핸들러가 좌표를 보드계로 환산해 갈라 준다.

```
스크림 click → 보드 좌표 (px, py)
  ├ _tutSkipRect() 안  → finishParkTutorial()
  └ 그 밖             → parkTutCardNext()
```

`Escape`도 §4.2 ①에서 여전히 전체 건너뛰기다. 두 출구 모두 살아 있다.

### 4.5 게이트 (`engine.test.js`)

두 게이트 모두 이 저장소의 기존 방식 — `app.js` 소스를 brace-match로 잘라 `new Function`으로 되살려 실행 — 을 쓴다(app.js:13640·14886의 `cut()` 패턴). 문자열 매칭만으로는 "그 문장이 `if` 안에 갇혔는지"를 못 보므로, 실행 가능한 것은 실행한다.

**게이트 A — `PARK-TUT-GATE-BEFORE-WATCH`**

1. `startParkTutorial` 본문에 `parkTutorialWatchTick`이 **없다** (자동 시작이 사라졌다).
2. `startParkTutorial` 본문에 `card: 1`이 **있다** (게이트가 켜진 채로 시작한다).
3. `parkTutCardNext`를 가짜 `G`/`after`/`draw`로 실행:
   - `card: 1`로 시작 → 실행 후 `card === 0`이고 `after` 호출 인자가 `parkTutorialWatchTick`인 것이 **정확히 1회**.
   - `card: 2`로 시작 → 실행 후 `card === 0`이고 `after` 호출이 **0회**.
4. `parkTutorialWatchTick`을 가짜 `tut = { beat: 0, card: 1 }`로 실행 → 프레임 함수가 **불리지 않는다**.

**게이트 B — `PARK-TUT-CARD2-SEQUENCED-BEFORE-HANDOFF`**

1. `_tutWatchDone`를 가짜 `E`/`draw`로 실행 → `tut.card === 2 && tut.handoff === true && tut.beat === 1`.
2. `syncParkHandoffCard`를 가짜 `document`/`G`/`stageKey`로 실행:
   - `{ handoff: true, beat: 1, moved: 0, card: 2 }` → 클래스 `on` **꺼짐** (카드2 뒤에 숨는다).
   - `{ handoff: true, beat: 1, moved: 0, card: 0 }` → 클래스 `on` **켜짐** (카드2가 물러나면 나온다).

두 게이트 모두 **변경 전 HEAD에서 red 임을 먼저 확인한 뒤** 커밋한다. 새 바가 처음부터 green이면 그 바는 아무것도 재지 않는다.

## 5. 손대지 않는 것

- 시연 3막의 내용·스크립트·수치(`TUT_ACT1_MOVES`, `TUT_ACT2_MOVES`, 막 전환, 점수 스트립). 시작 **시점**만 바뀐다.
- 연습 마당 beat 1~4의 액션 게이트. 카드는 입력 기계를 가로채지 않는다(게이트 중에만 키를 먹고, 게이트가 걷히면 그대로 돌려준다).
- 카드1·카드2의 한국어/영어 문구.
- `#handoffCard`의 DOM·CSS·문구·"첫 입력이 지우고 그 입력이 첫 걸음" 동작.
- 캔버스에 그려지는 것 전부 (PARK-ZERO-TEXT 무관 — 카드는 전부 DOM이다).
- 본편 에피소드. 카드는 `stageKey() === 'tutorial'`에서만 보이고, 이 설계는 그 조건을 넓히지 않는다.

## 6. 위험

**스위트 fail-fast.** `npm run test:fast`는 샤드 하나가 죽으면 나머지를 kill하므로 "델타 0"이 공허해진다. 판정은 샤드 개별 실행으로 한다.

**베이스라인 선재 red.** 로스터 정리 미완으로 이미 red인 테스트가 있다. 판정은 **이름·메시지 두 grain의 델타**로 한다 — 총 개수 비교는 못 쓴다.

**스크림 범위 누출.** `#tutCards`가 `pointer-events:auto`인 스크림을 갖게 되므로, 튜토리얼 밖에서 켜지면 보드 전체가 먹통이 된다. 지금 `syncParkTutCards`의 `stageKey() === 'tutorial'` 조건이 그 역할을 하지만 게이트로 못 박혀 있지 않다. 게이트 A에 `syncParkTutCards` 실행 케이스(`stageKey()`가 `'tutorial'`이 아니면 `card`가 무엇이든 wrap이 `on`이 아님)를 한 줄 더 붙여 막는다.

**캡처 도구.** `tools/capture-card.mjs` 등은 튜토리얼 화면을 몰지 않는다(`tutorial/`은 출력 경로 이름일 뿐). `_frozen`은 타이머만 얼리고 카드 게이트와 무관하다. 회귀 없음.

## 7. 완료 정의

1. 게이트 A·B가 HEAD에서 red, 변경 후 green.
2. 샤드 개별 실행에서 이름·메시지 두 grain 델타가 A·B 두 건뿐.
3. 실제 브라우저에서: 진입 시 보드가 어두워지고 카드1이 정중앙 → "계속 →" 클릭(또는 아무 키) → 스크림이 걷히고 시연 1막 시작 → 3막 뒤 카드2가 정중앙 → "직접 걸어보기 →" → `#handoffCard` → 화살표 한 번에 핸드오프가 걷히며 그 화살표대로 한 칸 걷는다.
4. 보드 우상단 건너뛰기 칩이 카드1·카드2 위에서도 눌린다. `Escape`도 마찬가지.
