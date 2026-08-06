# y51 escape 측정 결과 (2026-07-27, Task 6)

계획서: `2026-07-27-y51-escape-two-dolls.md` · 브랜치 `feat/y51-escape` · 착수 SHA `7c47a7a`

**결과 한 줄: admission은 0/40이고, 계획서의 레버 사다리로는 한 칸도 움직이지 않는다. 벽은 셋인데
그중 상수로 된 것은 하나뿐이고, 그 하나조차 3→4로는 부족하다(필요치 5). 나머지 둘은 기하 문제이며
사용자 결정 사항이다.**

별도 표기가 없으면 모든 수치는 **시드 1..40 × 페르소나 6종 = 240 충실 플레이아웃**, **hearts 3(엔진
기본값)** 기준이다. 반사실(hearts 4/5/6/8, 레버 사본)에서 나온 표에는 **표마다 그 출처를 적었다.**
측정 지점이 "결정 지점"인 수치는 매 `parkStep` **직전** 상태를 1회씩 표본한 것으로, 사람 손이 클릭할
수 있는 바로 그 순간이다(hearts 3에서 2811 표본, hearts 5에서 3228 표본).

## 재현 방법 — 모든 수치에 실행 명령이 붙어 있다

측정 하네스는 저장소에 있다: **`docs/superpowers/plans/2026-07-27-y51-measure.js`**
(테스트가 아니라 읽기 전용 도구이고, `engine.test.js`에 배선되어 있지 않다). 인자 없이 실행하면
모드 목록이 나온다. 아래 각 절 머리에 그 절의 수치를 그대로 찍는 명령을 달아 두었으므로, 다음 독자는
산문에서 스크립트를 복원할 필요가 없다.

```bash
node docs/superpowers/plans/2026-07-27-y51-measure.js            # 모드 목록
```

hearts 반사실은 `parkStart`가 하트를 하드코딩하고 보드측 오버라이드가 없어서, `_parkEscapePlay`와
`_parkEscapeAdmissible`을 **복제**한 뒤 시작 하트 하나만 주입해 잰다. 이 복제본은 자기검증형이다 —
`hearts` 모드의 첫 행이 출하 수치 **0/40 `{dead:40}`을 그대로 재현**해야 하고, 재현한다.

---

## 0. 이 문서의 0들을 읽는 법

이 문서에는 0이 많다. **"재서 0"과 "루프가 안 돌아서 0"은 다른 것**이므로 매번 구분해 적었다.

| 표기 | 뜻 |
|---|---|
| 재서 0 (n=N) | 분모 N만큼 실제로 돌았고 결과가 0 |
| 미실행 0 | 루프의 진입 조건이 거짓이라 한 번도 돌지 않음 — 아무것도 주장하지 않는 0 |

---

## 1. admission 기준선 — 0/40

> 재현: `node docs/superpowers/plans/2026-07-27-y51-measure.js admission`
> · 아래 결말 표: `… playouts`

```
admission 0/40   (통과 시드: 없음)
reject 히스토그램(델타) {complete:0, dead:40, matelost:0, sig:0, nocn:0, norec:0, noflood:0}
```

* **포화(40/40)는 없었으므로 y25·y50이 겪은 "빌더가 매 시드 장면을 만들어버리는" 착시는 해당 없음.**
* 그 반대편 착시도 확인했다: `_parkEscapeBuild`의 리시드 소진(`park.escape.fallback`)은 **0/40 셀**.
  즉 40개 시드 전부 `_parkEscapeLayoutOk`를 통과한 진짜 레이아웃이며, 0/40은 빌더 아티팩트가 아니다.

### 240 플레이아웃의 실제 결말

| 항목 | 값 (hearts 3) |
|---|---|
| 결말 | **complete 120/240** / death 120 / 기타 0 |
| 죽는 페르소나 | goal-top 2종 전부 + care-top 1종(`caregoalsafety`) = 시드당 3종, 40시드 모두 동일 |
| 죽는 시점 | **turns 6** (사후 `dyn.beat` 6), **치명적 걸음 자체의 beat는 5**, caught 3 — 120런 전부 동일 |
| 살아남는 런 | turns 16..19 (평균 17.43), caught 0, 종료 hearts 3, rowsGone 5..6 |
| swept / mateSwept / escorts | **재서 0** (n=240 플레이아웃, 전부 0) |

**박자 표기 규약(이 문서 전체).** 사망은 두 숫자로 적을 수 있다 — `P.turns`(= tick 이후 읽은
`dyn.beat`)와 **치명적 걸음이 실제로 청구된 박자**. 둘은 항상 1 차이다. 혼동을 막기 위해 이 문서는
**앞의 것(turns)을 기본 표기로 쓰고**, 뒤의 것은 "치명적 걸음의 beat"라고 명시할 때만 쓴다.

---

## 2. 벽 ① — 하트 예산. 3→4로는 안 되고, 5가 필요하다

> 재현: `node docs/superpowers/plans/2026-07-27-y51-measure.js hearts` (사다리)
> · `… playouts` (몸별 완주 분할)

6박자 프레임 중 **3박자(2, 4, 5)가 과금 박자**다(게이트 314 ③절이 `billing === 3`으로 못 박아 둠).
`stay`를 고르지 않는 마음은 프레임마다 3하트를 쓰고 turn 6에 죽는다 — 13..19턴짜리 심부름의 절반도
못 간 지점이다. 이것이 spec §7이 예고한 그대로다.

### 몸을 늘려 본 반사실 (엔진은 건드리지 않고, `_parkEscapePlay`/`_parkEscapeAdmissible`을 그대로
복제한 측정 스크립트에 시작 하트만 주입. 복제본은 hearts=3에서 출하 수치 0/40 {dead:40}을 그대로
재현하는 것으로 검증했다.)

| 시작 하트 | admission | reject 히스토그램 | 완주 | 사망 시점 | 완주 시 최소 잔여 하트 |
|---|---|---|---|---|---|
| 3 (현행) | 0/40 | `{dead:40}` | **120/240** | turns 6 (치명 걸음 beat 5) | 3 |
| **4 (레버 ①)** | **0/40** | **`{dead:40}`** | **120/240** | turns 9 (치명 걸음 beat 8) | 4 |
| **5** | 0/40 | `{sig:40}` | **240/240** | — | **1** |
| 6 | 0/40 | `{sig:40}` | 240/240 | — | 2 |
| 8 | 0/40 | `{sig:40}` | 240/240 | — | 4 |

* **5가 정확히 바닥이다.** hearts 4에서는 완주가 **120/240에 그대로 머물고**(한 런도 더 살리지
  못한다 — 죽는 시점만 turns 6 → 9로 밀린다), hearts 5에서 **240/240**이 되며 그때 **완주 런의
  최소 잔여 하트가 정확히 1**이다. 즉 4는 "조금 모자란" 값이 아니라 **아무것도 사지 못하는** 값이고,
  5는 여유가 아니라 딱 맞는 값이다.
* 무한 몸으로 재면 **완주 1런당 과금 걸음 최대 4, 평균 2.00** (n=240). 완주 후 `hearts >= 1`까지
  요구하므로 **필요 하트 = 4 + 1 = 5** — 위의 잔여 하트 1과 같은 이야기를 반대편에서 센 것이다.
* 따라서 **레버 ①(3→4)은 admission을 한 시드도 못 움직인다.** 40시드 전부 여전히 `dead`.
* hearts 5에서 벽 ①은 사라지지만 histogram이 통째로 `sig`로 옮겨간다 — 그게 벽 ②·③이다.

### 레버 ①의 구현 가능성 — **좁은 선례는 없다**

* `parkStart`(engine.js:7214)가 `hearts: 3, heartsMax: 3`을 **하드코딩**한다. 보드에서 하트를
  읽는 경로는 엔진 어디에도 없다.
* `PARK_ESCAPE_HEARTS`를 읽는 곳은 보드 스탬프(`park.escape.hearts`)와 렌더뿐이며, 엔진 본체는
  이 이름을 모른다. 상수만 바꾸면 화면과 청구가 어긋난다.
* 유사해 보이는 선례는 전부 다른 물건이다: `_PARK_DUCK_HEARTS`는 **오리 NPC 자신의 체력**이고,
  `PARK_LOG_HEART_FLOOR` / `PARK_BULL_HEART_FLOOR` / `PARK_ALLEY_HEART_FLOOR`는 마음이
  `P.hearts`를 **읽는 문턱**이지 몸을 바꾸는 장치가 아니다. `root.hearts = root.heartsMax`
  (engine.js:8817)는 탐색 루트 리셋이다.
* 그러므로 레버 ①은 **엔진 본체에 보드별 하트 오버라이드를 새로 만드는 일**이다
  (`hearts: (st.park && st.park.hearts) || 3` 같은 형태). 출하된 셀 전부가 `hearts: 3`으로 살고
  있으므로 blast radius가 y51 밖으로 나간다. **당기지 않았고, 여기까지만 보고한다.**
  덧붙여 위 표대로 **그 작업을 해도 4로는 아무 일도 일어나지 않는다** — 최소 5가 필요하다.

---

## 3. 벽 ② — N(돌봄) facet이 한 번도 켜지지 않는다

> 재현: `node docs/superpowers/plans/2026-07-27-y51-measure.js walls`(hearts 3) ·
> `… walls 5` · `… gaps 3` / `… gaps 5` · `… pairs 5`

```
engagedN  재서 0 / 2811 동반자-박자 (hearts 3)
engagedN  재서 0 / 3228 동반자-박자 (hearts 5 반사실)
engagedC  1314 / 2811 (hearts 3) — 대조군: C는 정상적으로 켜진다
```

이유는 **두 개가 독립적으로** 있다. 둘 다 무너져야 `escorts >= 1`이 가능하다.

### ②-a 동반자가 "다음에 잠길 줄"에 서는 일이 없다

`gap = (동반자가 선 줄의 인덱스) - rowsGone`, `gap 0`이 곧 `sinking`이다.

| gap | 2 | 3 | 4 | 5 | dry(구조적 제외) |
|---|---|---|---|---|---|
| 표본 수 (n=2811) | 459 | 825 | 327 | 69 | **1131 (40.2%)** |

* **하한 2줄.** 박자별로 봐도 b1..b10 전 구간에서 min이 2 밑으로 내려가지 않는다.
* 1131표본(40.2%)은 **심부름 hold-out 셀**(station / 계약 보석 / retire) 위다. 이 셀들은 빌더가
  구조적으로 마르게 유지하므로 **N은 원리상 켜질 수 없다**. 이건 버그가 아니라 메커니즘 ②
  (errand hold-out)의 직접적 귀결이며, **N의 판독 조건과 정면으로 충돌한다** — 4할의 박자 동안
  이 셀의 돌봄 판독은 정의상 침묵한다.
* 필요치: **전선이 지금보다 2줄 앞에서 시작해야** 그의 gap 하한이 0이 된다. 다만 그가 서 있는
  시간의 40.2%는 어떤 전선 위치로도 닿을 수 없다.

### ②-b 걷는 이가 그의 어깨에 서는 일이 없다

`tick`의 escort 고백은 `_parkEscapeNear(st) <= 1`을 요구한다.

| 걷는이↔동반자 Chebyshev | 2 | 3 | 4 |
|---|---|---|---|
| 결정 지점 표본 (n=2811) | 1239 | 1452 | 120 |

* **하한 2. 1 이하가 한 번도 없다.** 즉 ②-a가 풀려도 escort 고백은 여전히 못 켜진다.
* 두 몸은 Chebyshev 2..4에 갇혀 있고, 하한 2는 정확히 `PARK_ESCAPE_REACH`와 같다.

### ②의 하류 효과 — `nocn`은 `sig` 뒤에서 따로 기다린다

signature를 우회하고(hearts 5) 쌍 단계까지 강제로 밀어 넣어 재면:

| 쌍 | 표현된 플레이아웃 (n=240) | 그중 복원 |
|---|---|---|
| G-C | **240** | **240** |
| G-N | 재서 0 | — |
| C-N | 재서 0 | — |

* C-N posed **0/40 시드** (`posed >= 2` 요구). 즉 하트를 고쳐도 `nocn`이 별도로 막는다.
* `norec` 바는 공허하지 않다: G-C가 240/240 표현되고 240/240 복원된다 — 실제로 무언가를 재고 있다.

---

## 4. 벽 ③ — 물이 충실한 몸을 한 번도 건드리지 않는다

> 재현: `node docs/superpowers/plans/2026-07-27-y51-measure.js gaps 3` / `… gaps 5` · `… sig 5`

```
swept      재서 0 / 240 플레이아웃
mateSwept  재서 0 / 240 플레이아웃
→ signature의 비공허 절 `wet >= 1`이 40/40 시드에서 실패 (hearts 5 반사실에서 확인)
```

걷는 이의 줄 간격(gap)을 박자별로 (min..max). **두 몸 다 실었다 — 꼬리는 몸(hearts)에 따라
달라지지만 하한은 달라지지 않으며, 벽 ③의 논거는 하한이다.**

```
hearts 3 (기본): b0:[1..1] b1:[1..2] b2:[2..3] b3:[1..3] b4:[2..4] b5:[2..5] b6:[1..2] b7:[2..3] b8:[3..4] …  → 하한 1
hearts 5 (반사실): b0:[1..1] b1:[1..2] b2:[2..3] b3:[1..3] b4:[2..4] b5:[2..5] b6:[1..5] b7:[2..6] b8:[3..7] …  → 하한 1
```

(hearts 3에서는 goal·care 런이 b6 언저리에서 죽어 표본에서 빠지므로 b6 이후의 **max**가 낮게
찍힌다. 최소값 계열 `b0/b1/b3/b6 = 1`은 두 몸에서 동일하다.)

* **하한 1줄.** 단조 증가가 아니라 물이 한 줄 먹을 때마다(b0/b1/b3/b6) 1까지 내려왔다가 다시
  벌어진다. 즉 부족분은 **정확히 1줄**이고, 그건 0이 아닌 최소 부족분이다.
* 산술: 물은 6박자에 2줄, 걷는 이는 최대 3줄(safety조차 과금 박자 3개만 `stay`하므로 3줄)을 간다.
  프레임당 1줄씩 벌어지고, 시작부터 1줄 앞서 있다.
* **전선을 더 빠르게 만들 수는 없다.** `PARK_ESCAPE_EVERY`는 정렬 불변식상
  "`PARK_ESCAPE_PERIOD`(6)를 나누고 `PARK_ESCAPE_PERIOD_B`(3)의 배수"여야 하므로 **{3, 6}만
  합법**이고, 이미 가장 빠른 3이다. 2로 내리면 물이 과금 박자에 땅을 죽여 게이트 314 ①절이
  무너진다(강제 하트 손실 = 함정).
* 필요치: **물이 걷는 이에게 1줄을 더 벌어야 한다.** 기하 변경(스폰을 한 줄 뒤로, 또는 전선의
  첫 줄을 스폰 줄에 맞춤)이며 이 계획서의 범위 밖 — **사용자 결정 사항.**

### 두 바를 약화하지 않은 이유

`_parkEscapeSignature`의 `escorts >= 1`과 `wet >= 1`은 **손대지 않았다.** Task 1 구현자의 판단을
그대로 유지한다: 실패할 수 없는 바가 이 프로젝트가 기록한 최악이고, 통과할 수 없는 바는 적어도
이 셀에 관한 참인 사실을 말한다. 두 절 모두 원리상 틀리지 않았다 — 셀의 기하가 아직 그 장면을
세우지 못할 뿐이다.

---

## 5. 레버 ② — 당길 수 없다(측정으로 기각)

> 재현: `node docs/superpowers/plans/2026-07-27-y51-measure.js walls` (거절 귀속) ·
> `… patch <dir>` 로 사본을 만든 뒤 `… lever <dir>/engine-L2.js`

### 당기기 거절 귀속 (결정 지점 2811 표본, 첫 사유 = `parkEscapePull`의 자체 순서)

| 사유 | 표본 | 비율 |
|---|---|---|
| 허용됨 | 1239 | 44.1% |
| **reach (사거리)** | **1572** | **55.9%** |
| stun (얼어붙음) | **재서 0** | 0% |
| destination (착지 칸) | **재서 0** | 0% |
| over (끝난 판) | 재서 0 | 0% |

절별 독립 집계도 동일하다: `{stun: 0, reach: 1572, dest: 0}`. 허용된 1239표본은 **전부 Chebyshev
정확히 2** — 사거리 하한이 곧 `PARK_ESCAPE_REACH`라서, 당기기는 "닿는 그 순간에만" 가능하다.
Task 5의 실플레이 관찰(사거리가 구속 조건이다)과 일치한다.

### 그리고 상수를 실제로 1로 내려 재봤다 (engine.js 사본 패치, 저장소는 무변경)

| 설정 | admission | 히스토그램 | 과금 걸음 max/mean |
|---|---|---|---|
| 기준선 (STUN 2) | 0/40 | `{dead:40}` | 3 / 3.00 |
| **레버 ② (STUN 1)** | **0/40** | **`{dead:40}`** | **3 / 3.00** |

**한 숫자도 움직이지 않는다.** 구조적 이유가 있다: `mateStun`은 (a) 사람의 당기기 또는 (b) 동반자
sweep으로만 세워지는데, 오라클은 당기지 않고 `mateSwept`는 240런 전부 0이다. 따라서
`PARK_ESCAPE_STUN`은 **충실 플레이 중 한 번도 읽히지 않는다** — admission에 영향이 있을 수가 없다.
**당기지 않았다.**

---

## 6. 레버 ③ — 재기만 하고 당기지 않았다(사용자 결정 사항)

> 재현: `… patch <dir>` 후 `node docs/superpowers/plans/2026-07-27-y51-measure.js lever
> <dir>/engine-L3.js` (그리고 `… lever <dir>/engine-L3.js 4`)

`_parkEscapeGazeA`를 `=== PARK_ESCAPE_PERIOD - 1`로 바꾼 사본으로 측정:

| 설정 | admission | 히스토그램 | 과금 걸음 max | 사망 시점 |
|---|---|---|---|---|
| (기준) 무레버 hearts 3 | 0/40 | `{dead:40}` | 3 | turns 6 (치명 걸음 beat 5) |
| 레버 ③ (hearts 3) | 0/40 | `{dead:40}` | 3 | **turns 9** (치명 걸음 beat 8) |
| 레버 ③ + hearts 4 | 0/40 | `{sig:40}` | 3 | — |
| 레버 ③ + hearts 5 | 0/40 | `{sig:40}` | 3 | — |
| (대조) 무레버 + hearts 5 | 0/40 | `{sig:40}` | 4 | — |

* 과금 박자가 3/6 → **2/6**({2,5})이 되어, **완주 1런당 과금 걸음이 정확히 1개 줄어든다**
  (4 → 3). 즉 **레버 ③의 가치는 정확히 하트 1개**이고, 레버 ①과 합쳐야 겨우 벽 ①을 넘는다.
  같은 이야기가 사망 시점에서도 보인다: 레버 ③(hearts 3)의 `turns 9`는 **무레버 hearts 4의
  `turns 9`와 정확히 같다.**
* 그래도 admission은 0/40 — 벽 ②·③이 그대로 남는다.
* **게이트 314를 두 군데서 붉힌다(설계상 의도된 충돌):** ②절이 beat 4를 과금 박자로 단언하고
  (`_parkEscapeBills(st) === true` at b=4), ③절이 `billing === 3`을 단언한다. 레버 ③은 둘 다
  깨뜨린다. 당긴다면 이 게이트를 같은 커밋에서 함께 고쳐야 한다.

---

## 7. 표면 모방자 — probes / expressed / leaks

> 재현: `node docs/superpowers/plans/2026-07-27-y51-measure.js mimic` (양쪽 층 + y46 대조군) ·
> `… pairs 5` (충실 오라클 쪽)

Task 1 리뷰가 지적한 위험: y51의 N 판독은 **거리 좁히기**이고, y46 siege는 자기 소스 주석
(engine.js ~21026)에 "평범한 거리 좁히기 판독이 surface-mimic expressed를 0 → 66, clean seed를
12/12 → 4/12로 만들었다"고 기록해 두었다.

### 7-a 크로싱 층 (`CAMP._parkY51MimicLeaks`) — **미실행 0**

```
ship seed 11 : probes 0 / expressed 0 / leaks 0
seeds 1..40  : probes 0 / expressed 0 / leaks 0   (probes>0인 시드 0/40)
```

이건 배선 고장이 아니라 **루프가 안 돈 0**이다: `_parkYBatchMimicLeaks`는 `play.filtered === true`
일 때만 probe를 세는데, y51은 강제-출하 시뮬레이션에서 128 후보를 전부 소진(`sweep: -1`)한다.
admission이 0/40이므로 당연한 귀결이다.

* **kind `m3`의 probes 상한은 정확히 6** (`_parkKindPair('m3')` = `[['C','N']]` 1쌍 × 페르소나 6종).
  y46 대조군은 같은 팩토리로 `probes 6`을 돌려준다. 따라서 이 수치가 살아나는 날 **`probes > 0`이
  아니라 `probes === 6`으로 단언해야 한다.**

### 7-b 모듈 층 (필터 없는 demo→play 쌍) — **재서 0**

크로싱 층이 못 도니, 같은 세 카운터를 y51 자신의 **필터 없는** demo/play 쌍 위에서 직접 돌렸다.

| 시드 | filtered | probes | expressed | leaks |
|---|---|---|---|---|
| 1 | false (sweep -1) | 6 | 0 | 0 |
| 11 | false (sweep -1) | 6 | 0 | 0 |
| 23 | false (sweep -1) | 6 | 0 | 0 |
| 합 | — | **18** | **0** | **0** |

* probes 18은 실제로 돈 수치다. **모방자는 C-N을 한 번도 표현하지 못했다.**
* **다만 이 깨끗함을 과대평가하면 안 된다.** 같은 셀에서 **충실 오라클도** C-N을 0번 세운다(§3).
  즉 게이트가 좁아서 깨끗한 게 아니라 **장면 자체가 아직 아무에게도 안 세워져서** 깨끗하다.
  벽 ②가 무너져 C-N이 실제로 서는 날, 이 세 숫자는 **처음부터 다시** 재야 한다.

---

## 8. 자리(seat) 층 — 자기 모듈이 거부하는 보드에 앉은 슬롯

> 재현: `node docs/superpowers/plans/2026-07-27-y51-measure.js seat` ·
> 게이트 자체는 `TEST_FROM=323 TEST_TO=323 node engine.test.js`

`parkCrossFallbacks`는 `ship:false` 슬롯에 대해 **구조적으로 0에 고정**된다
(campaign.js:3672, `if (found < 0 && ship)`). 그래서 이 사실을 말할 수 있는 카운터가 없었다.

시드 [1, 11, 23] × 필드 메커닉을 지명한 24개 슬롯 = **72 seating**:

```
admits(playCell) === true : 69/72
실패: y51 (escape) — 세 시드 전부. 나머지 23개 슬롯은 세 시드 전부 true.
비공허: 미리보기 seating 45개가 통과, 출하 seating 24개 검사됨.
```

**실패할 수 있는 검사를 새로 세웠다: 게이트 `CAMP-SEAT-ADMITS` (engine.test.js 끝, 런타임 index
323).** 단언 대상은 "실패 집합 == 기록된 집합 `['y51']`"이라 **양방향으로 깨진다** — 다른 슬롯이
추가돼도 붉어지고, **y51이 admission을 얻어도 붉어진다**(그때는 항목을 지우고 승격 후보로
재측정하면 된다). 이름으로 면제하는 형태를 피한 이유는 그것이 곧 "실패할 수 없는 바"이기 때문이다.
게이트가 실제로 붉어지는지 `RECORDED = []`로 뒤집어 확인한 뒤 원복했다(파일 sha 동일 확인).

**비용(Task 7이 알아야 할 것): 이 게이트 하나가 약 66초**로, ~32분짜리 전체 스위트의 약 +3.4%다.
24개 모듈의 `admits()`를 시드 3개에 대해 직접 부르는 값이고, 캠페인 내부 캐시를 거치지 않아 줄지
않는다. 시드를 줄이면 비례해 싸지지만(시드 1개 ≈ 23초), 형제 게이트 `CAMP-CROSS-SWEEP`의 시드
관례 [1, 11, 23]을 따르는 쪽을 택했다. 또 하나: 이 게이트는 런타임 index **323**인데
`engine.test.js:11433`이 그보다 앞에서 `ALL PASS 268`을 찍는다(선재 quirk). 실패는 여전히
`process.exit(1)`이라 묵살되지 않지만, **"index 323"과 "of 268 total"은 감사하는 사람에게 모순으로
읽힌다** — 이 두 숫자를 나란히 보면 그건 이 quirk이지 이 게이트의 문제가 아니다.

---

## 9. 모듈 바 파생 — `PARK_ESCAPE_SHIPPABLE`

> 재현: `node -e "console.log(require('./engine.js').PARK_ESCAPE_SHIPPABLE)"`

리터럴 `false`를 **y46 방식의 파생**으로 교체했다(engine.js, escape 등록 직후):

```js
const PARK_ESCAPE_SHIP_SEED = 1;
function _parkEscapeRecovers(cell) { /* 6종 완주 + PARK_CAL_TURNS 보정 blind order 복원 6/6 */ }
const PARK_ESCAPE_SHIPPABLE = _parkEscapeRecovers(_parkEscapeCell(PARK_ESCAPE_SHIP_SEED));
```

* 값은 **`false`** — 미리보기의 정직한 답. `true`를 못 박은 자리는 없다.
* 로드 비용은 사실상 0이다: 첫 페르소나가 `reason !== 'complete'`로 즉시 거절된다
  (`parkRecoverOrder`까지 가지도 않는다).
* `PARK-SHIP-BAR-CALIBRATED`(index 216)의 `MODS` 목록에는 escape가 없으므로 기대치 변경은 없었다.
  `engine.test.js`의 `FIELD_SHIPPABLE` 맵은 값을 그대로 읽으므로 주석만 갱신했다.

---

## 10. 측정 불변성 — 기존 셀은 한 톨도 안 움직였다

> 재현: `node docs/superpowers/plans/2026-07-27-y51-measure.js invariance .` (작업 트리) ·
> `git show 7c47a7a:engine.js > <dir>/engine.js; git show 7c47a7a:campaign.js > <dir>/campaign.js`
> 후 `… invariance <dir>` (기준선)

기준 SHA는 **`7c47a7a`**(착수 직전; `HEAD~n`은 커밋 수가 계속 바뀌어 쓰지 않았다).

```
old (git show 7c47a7a:{engine,campaign}.js) : 589c459f58664164da67d9fdb0b4f10afba5a888a33013b4ac0183b1d2a94901
new (작업 트리)                              : 589c459f58664164da67d9fdb0b4f10afba5a888a33013b4ac0183b1d2a94901
서명 재료: rows=894, playouts=828, totalMoves=22424, ERR=0, emptyMoveRuns=0
```

서명 대상: y51을 제외한 모든 필드 모듈의 충실 플레이아웃(모듈 23종 × 시드 1..6 × 페르소나 6종),
엔진 측 `PARK_*_SHIPPABLE` 핀 전부, 캠페인 측 `PARK_Y*_SHIPPABLE` 핀 전부, 슬롯 로스터 전체,
시드 [1,11,23]의 seated crossing 전체.

### 앞선 서명 둘 중 **하나**는 공허했다 — 그리고 그건 Task 4가 아니라 Task 5다

이 문서의 초판은 이 결함을 **Task 4에 잘못 돌렸다.** 두 스크립트를 각각 다시 돌려 바로잡는다.

| 앞선 서명 | 스크립트 | 인용 위치 | 재실행 결과 | 판정 |
|---|---|---|---|---|
| `e8b3ed48…` | `scratchpad/y51-invariance/measure.js` (**Task 4**) | `task-4-report.md:203-204` | old/new 모두 `e8b3ed48…` 재현. 플레이아웃 **504행, 13,549 moves, 빈 런 0, 전부 `reason=complete`** | **비공허 — 건전하다** |
| `1a27e27a…` | `scratchpad/inv/measure.js` (**Task 5**) | `task-5-report.md:238-239` | 894 레코드 중 플레이아웃 **828행이 전부 `ERR\|E.parkOracle is not a function`** | **공허 — 서명의 92.6%가 한 개의 에러 문자열** |

* 없는 이름을 부른 쪽은 Task 5의 스크립트다: `E.parkOracle`은 엔진 export에 없다(실제 이름은
  `parkOracleMove`). 게다가 그 호출이 `try/catch` 안에 있어서 **실패가 조용히 행으로 기록됐다.**
  나머지 66개 레코드(핀·로스터·crossing)만 신호를 날랐으므로, **모든 충실 궤적이 바뀌었어도 그
  해시는 일치했을 것이다.**
* Task 4의 스크립트는 `E.parkPlayout(E.makeParkTask(c.kind, c.cell), persona)`를 부르고
  `try/catch`가 아예 없다. 삼킬 것이 없다.
* **Task 5의 결론은 그래도 산다 — 해시보다 강한 근거로.** Task 5의 네 커밋
  (`0f94cb7`, `ad1a842`, `ad94963`, `47ea16a`)은 `app.js`와 `engine.test.js`만 건드리고
  `engine.js`·`campaign.js`는 **한 줄도 건드리지 않는다**(`git show --stat`으로 확인). 측정 불변성은
  diff 자체가 구조적으로 보장한다. 공허했던 것은 증거이지 주장이 아니다.
* 이번 판(`… invariance`)은 오라클을 제대로 부르고, **ERR이 하나라도 있거나 플레이아웃이 0이면
  해시를 아예 출력하지 않는다** — 이 실패 양식에 대한 구조적 수리는 "제대로 부르기"가 아니라
  "재지 못했으면 서명을 내주지 않기"다. 판별력도 확인했다: `parkStart`의 `hearts: 3`을 사본에서
  `4`로 바꾸면 해시가 `9ac13097…`로, moves가 22,515로 움직인다.

---

## 11. 무엇이 무너져야 하는가 — 한 줄씩

| 벽 | 지금 | 무너지려면 |
|---|---|---|
| ① 하트 예산 | 프레임당 과금 3박자, **완주 120/240**, 나머지는 turns 6에 사망, admission `{dead:40}` | 시작 하트 **5**(4는 완주를 120/240에 그대로 두므로 아무것도 못 산다). hearts 5에서 **240/240**, 그때 최소 잔여 하트 1 — 정확히 바닥. 엔진 본체에 보드별 하트 오버라이드가 필요(선례 없음, blast radius가 y51 밖). 레버 ③을 함께 쓰면 4로 낮출 수 있으나 게이트 314가 붉어짐 |
| ② N facet | `engagedN` 0/2811, 그의 gap 하한 2줄, 그의 박자 40.2%는 구조적 dry, 걷는이↔동반자 Chebyshev 하한 2 | 전선이 **2줄 더 앞**에서 시작해야 하고(그의 gap 0), **동시에** 두 몸이 Chebyshev **1**까지 붙어야 한다. 게다가 hold-out과 정면 충돌하므로 심부름 배치까지 다시 그려야 함 |
| ③ 물이 무는 것 | `swept`/`mateSwept` 0/240, 걷는이 gap 하한 1줄 | 물이 걷는 이에게 **1줄**을 더 벌어야 한다. `PARK_ESCAPE_EVERY`는 정렬 불변식상 {3,6}뿐이라 전선을 빠르게 할 수는 없고, **스폰/전선 시작 위치의 기하 변경**뿐 |

세 벽 중 상수로 해결되는 것은 ①뿐이고, ②와 ③은 전부 기하다. **계획서의 레버 사다리는 ①만
겨냥하고 있었고, 그 ①조차 겨냥한 값(4)이 틀렸다.**

---

## 12. 당긴 것과 당기지 않은 것

| 레버 | 당겼나 | 전 | 후 | 이유 |
|---|---|---|---|---|
| ① `PARK_ESCAPE_HEARTS` 3→4 | **아니오** | 0/40 `{dead:40}` | (반사실) 0/40 `{dead:40}` | 상수 편집으로 구현 불가(선례 없음) + 반사실상 효과 0 |
| ② `PARK_ESCAPE_STUN` 2→1 | **아니오** | 0/40 `{dead:40}` | (사본 실측) 0/40 `{dead:40}` | 충실 플레이 중 이 상수는 한 번도 읽히지 않음. 거절 1572건 전부 reach |
| ③ A의 고개 돌림 무료화 | **아니오** | 0/40 `{dead:40}` (turns 6 사망) | (사본 실측) 0/40 `{dead:40}` (turns 9 사망) | 사용자 결정 사항. 가치는 하트 1개, 게이트 314를 두 군데서 붉힘 |
| — `PARK_ESCAPE_SHIPPABLE` 파생 | **예** | 리터럴 `false` | 파생 `false` | Step 3 |
| — `CAMP-SEAT-ADMITS` 게이트 | **예** | 검사 없음 | index 323, 69/72 | Step: "실패할 수 있는 검사" |

---

## 13. 종결 (2026-07-28, Task 7) — **타일은 내려갔고, 모듈은 남는다**

> 이 절 하나만 읽어도 "왜 y51이 보드에 없는가"와 "무엇을 하면 다시 앉는가"를 알 수 있게 쓴다.

### 13-1. 무슨 일이 있었나

Task 4가 y51을 `PARK_CROSSINGS`에 앉혔고, Task 1~6은 전부 **청크 실행**으로만 검증했다. 청크가
건너뛴 자리에 이 게이트가 있었다:

| | |
|---|---|
| 게이트 | **`FIELD-REGISTRY-SURFACE`** (engine.test.js:13006, **런타임 인덱스 306**) |
| 요구 | 슬롯이 이름을 부르는 모든 필드 mechanic은 `admits`가 **시드 1..40 중 최소 한 개**를 받아야 한다 |
| y51 | admission **0/40** (§1) → **FAIL** |

```
FAIL: FIELD-REGISTRY-SURFACE: every field mechanic a crossing slot names exposes cell+admits, …
  AssertionError: escape.admits accepted none of its own cells over seeds 1..40 — the registry
  surface is wired but dead, which the crossing sweep cannot tell apart from missing
```

이 게이트는 y32 사건 뒤에 쓰였고, 헤더가 규칙을 그대로 적어 두었다 — *"An `admits` wired to a
predicate that is false everywhere fails exactly like a missing one."* 그리고 **preview와 shipped를
구분하지 않는다.** 즉 admission 0인 셀은 "정직한 preview"로도 **앉을 수 없다.** §8이 만든
`CAMP-SEAT-ADMITS`(인덱스 323)는 이 사실을 *기록*할 수 있었지만, 306은 그 사실을 *금지*한다.

**사람의 결정(2026-07-28): 타일을 내리고, 모듈은 남긴다.** 인덱스 306은 이제 PASS(23 mechanics).

### 13-2. 지금 저장소의 상태 — 남은 것과 사라진 것

| 남는다 (한 줄도 안 건드림) | 사라졌다 (슬롯과 함께) |
|---|---|
| `engine.js`의 escape 모듈 전체 — `PARK_FIELD_MECHS.escape`, 상수, `_parkEscapeAdmissible`, `_parkEscapeSignature`, `parkEscapePull`, `PARK_ESCAPE_SHIPPABLE` | `campaign.js` `PARK_CROSSINGS`의 y51 슬롯 행 |
| y51 전용 게이트 9종(런타임 **314~322**) + 빌더 필터 — 전부 모듈을 직접 재므로 타일 없이도 **PASS**(실측, 가정 아님) | `PARK_Y51_SHIP_SEED` / `_parkY51Cells` / `_parkY51Recovers` / `_parkY51MimicLeaks` / `PARK_Y51_SHIPPABLE` + 5개 export |
| `app.js`의 `PARK_FIELD_RENDER.escape` / `…_POST.escape` / 당기기 클릭 경로 | `CAMP-CROSS-SWEEP`의 `FIELD_SHIPPABLE.escape` 행 + `fieldChecked` 24→**23** |
| 이 문서와 하네스 `2026-07-27-y51-measure.js` | `CAMP-SHIP-UNMOVED`의 `PIN.y51` |
| | `CROSS-DEMO-SEAM` 골든 추가 목록의 `'y51'` |
| | `CAMP-SEAT-ADMITS`의 `RECORDED` → **`[]`** |
| | `HUB-BADGE-FIT` 상한 19..29 → 19..**28** |

허브 타일 수: **29 → 28.**

**`_parkY51*` 배치 팩토리는 선택이 아니라 필연이었다.** `_parkYBatchCells`는
`PARK_CROSSINGS.find(c => c.id === id)`로 시작해 곧바로 `cx.kind`를 읽는다. 슬롯이 없으면 세 wrapper가
전부 TypeError를 던지고, `PARK_Y51_SHIPPABLE`은 모듈 로드 시점에 평가되므로 그 예외는 게이트 하나가
아니라 **`require('./campaign.js')` 자체**를 무너뜨린다.

### 13-3. 다시 앉히려면 — 필요한 숫자는 **하나**다

> **시드 1..40 중 `escape.admits`가 받는 시드가 단 하나만 생기면 된다. 게이트는 하나를 요구하지,
> 마흔을 요구하지 않는다.** (`admits` 자체를 느슨하게 만드는 것은 답이 아니다 — 그건 바를 깎는
> 것이고, §4의 "두 바를 약화하지 않은 이유"가 이미 거절한 길이다.)

지금 admission은 0/40이고 거절 사유는 **전부 `dead`**(§1) — 즉 충실한 몸이 완주를 못 한다. 시드 하나를
사는 데 필요한 것은 §11의 세 벽 중 **①**뿐이다. ②·③은 그 다음(pairing/facet) 문제이고, 306을 넘기는
데는 필요 없다.

| 벽 | 지금 | 하나의 시드를 사려면 | 성격 |
|---|---|---|---|
| **① 하트 예산** | 프레임당 과금 3박자, 완주 **120/240**, 나머지는 turns 6에 사망, `{dead:40}` | 시작 하트 **5** → **240/240**(그때 최소 잔여 하트 1, 정확히 바닥). **4로는 안 된다** — 완주가 120/240 그대로다. 엔진에 **보드별 하트 오버라이드**가 필요하고 선례가 없다(blast radius가 y51 밖) | 상수+배선 |
| **② N(돌봄) facet** | `engagedN` 0/2811, 그의 gap 하한 2줄, 걷는이↔동반자 Chebyshev 하한 2 | 전선이 **2줄 앞**에서 시작(그의 gap 0)하고 **동시에** 두 몸이 Chebyshev **1**까지 붙어야 함. hold-out과 정면 충돌 → 심부름 배치 재설계 | 기하 |
| **③ 물이 무는 것** | `swept`/`mateSwept` 0/240, 걷는이 gap 하한 1줄 | 물이 걷는 이에게 **1줄**을 더 벌어야 함. `PARK_ESCAPE_EVERY`는 정렬 불변식상 {3,6}뿐이라 전선을 빠르게 할 수 없음 → **스폰/전선 시작 위치의 기하 변경**뿐 | 기하 |

**다시 앉히는 절차**(하나라도 빠지면 예상 못 한 자리에서 스위트가 깨진다 — 정확히 306이 여섯 태스크를
살아남은 방식이다): 13-2 오른쪽 열은 **일곱 자리**다. 그중 `CAMP-SEAT-ADMITS`의 `RECORDED`를 뺀
**여섯 자리를 전부 되돌린 뒤** `node engine.test.js`를 **전체**로 돌린다. 청크로는 306도 323도 못 본다.
`RECORDED`는 손대지 않고 **`[]`로 그대로 둔다** — 다시 앉히는 일 자체가 `admits`가 시드 하나를 받아들여야
성립하므로, 그 시점에는 기록할 실패가 아예 없다. `RECORDED`에 `'y51'`을 먼저 적어 두는 것은 이름으로
바를 면제하는 것과 같고, `engine.test.js`의 `CAMP-SEAT-ADMITS` 헤더가 "이 프로젝트가 두 번 대가를 치렀다"고 경고하는
그 실패 못 하는 바를 다시 만드는 일이다. 되돌릴 자리 목록은 `campaign.js`의 `PARK_CROSSINGS` 말미
주석에도 같은 내용으로 남겨 두었다 — 그 주석이 "다섯 개의 형제 레지스트리"만 꼽고 `CAMP-SEAT-ADMITS`를
빼놓은 것은 실수가 아니라 바로 이 이유다.

### 13-4. 빈 골든은 여전히 이빨이 있는가 — 실측으로 확인했다

`CAMP-SEAT-ADMITS`의 `RECORDED`가 `[]`가 되면서 "실패할 수 없는 바"가 되었는지 물어야 한다. **아니다.**

* 비공허 가드 셋이 전부 그대로 물린다: `inspected === fieldSlots.length * SEEDS.length`
  (**69 = 23 × 3**), `shippedSeen`=**24** > 0, `previewsAdmitted`=**45** > 0.
* 그리고 **실패시켜 봤다.** 슬롯을 임시로 도로 앉힌 뒤(`RECORDED`는 `[]` 그대로) 인덱스 323을 돌리면
  세 시드 모두에서 붉어진다:
  ```
  [CAMP-SEAT-ADMITS] 24 field slots x 3 seeds = 72 seatings; admits(playCell) true on 69/72 …
    seed 1: [y51]  seed 11: [y51]  seed 23: [y51]
  FAIL: … REJECTS are [y51], but the recorded set is []
  ```
  (실험 뒤 `campaign.js`는 sha256 대조로 원상 복구했다.)
* 빈 골든이 잃는 것은 **반대 방향 하나**뿐이다 — 기록된 id가 없으니 "줄어들었다"를 축하할 대상도 없다.
  그 방향은 기록이 비어 있는 한 무의미하다. 집합-동등 형태 자체는 남겨 두었다: 다음에 알려진 실패를
  기록해야 할 때, RED로 커밋하지도 이름으로 면제하지도 않을 길이 그것뿐이다.

### 13-5. 이 판단이 **재지 못한** 것

* **모듈이 옳은지 아닌지는 이 결정과 무관하다.** 내려간 것은 타일이지 판정이 아니다. 314~322는 전부
  녹색이고, 사람은 여전히 손으로 이 보드를 만들 수 있다(seat triage, spec 2026-07-22).
* **admission을 고치려는 시도는 하지 않았다.** §12의 레버 셋은 전부 "당기지 않음"으로 남아 있고,
  이 태스크는 거기에 아무것도 더하지 않았다. 13-3의 표는 §11의 재서술이지 새 측정이 아니다.
* **측정 불변성은 다시 확인했다**(하네스 `invariance` 모드, 기준 SHA `7c47a7a`):
  ```
  old (7c47a7a)    : 589c459f58664164da67d9fdb0b4f10afba5a888a33013b4ac0183b1d2a94901
  new (unseated)   : 589c459f58664164da67d9fdb0b4f10afba5a888a33013b4ac0183b1d2a94901
  서명 재료: rows=894, playouts=828, totalMoves=22424, ERR=0, emptyMoveRuns=0
  ```
  §10의 값과 **동일**하다 — 앉혔다 내리는 동안 다른 셀은 한 톨도 움직이지 않았다.
