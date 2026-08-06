# y25 bull 승격 — 잘못된 쌍을 재고 있었다 (설계, 2026-07-31)

- **상태:** 설계 (구현 대기, Phase A 종료 후)
- **선행:** `2026-07-30-park-legibility-design.md` (Phase A). y25의 퓨즈가 화면에 없던 문제는
  거기서 해결됐다 — 이 스펙은 **측정 층**만 다룬다.
- **범위:** `engine.js`(bull 모듈) · `campaign.js`(y25 슬롯) · `engine.test.js`(게이트).
- **비-목표:** y23+y50 병합, y12+y33 병합, m2 보드 신설. 각각 별도 스펙.

---

## 0. 현황 (실측, 재확인 2026-07-31)

| | 값 | 출처 |
|---|---|---|
| 슬롯 | `ship: false, open: true, kind: 'm1'` | campaign.js:3077 |
| 모듈 바 | `PARK_BULL_SHIPPABLE = false` — **손으로 쓴 리터럴** | engine.js:13176 |
| 쌍 바 | `PARK_Y25_SHIPPABLE = _parkY25Recovers()` → false | campaign.js:5035 |
| 쌍 복원 | **0/24 시드** | campaign.js:3059 |
| 충실 복원 | 48/144 완전 · 96 미결정 · **0 오독** | campaign.js:3060-3062 |
| 모듈 admission | 40/40 (시드 1..40), 넓힌 탐침 200/200 | engine.js:13154-13169 |
| 표면 모방자 누수 | **59/144 = 41%** (대조군: y23 50%, y22 **0/144**) | campaign.js:3068-3076 |

> admission 40/40을 셀 공간이 풍부하다는 뜻으로 읽으면 안 된다. 모듈 헤더가 직접 경고한다 —
> 빌더가 분리자를 **구성**하므로 100%는 빌더의 불변식이 비쳐 보이는 것이다(engine.js:13154-13169).
> storm의 6/40과 비교 대상이 아니다.

---

## 1. 진단 — 못 읽는 게 아니라 장면이 안 선다

**0 오독**이 결정적인 사실이다. 판독기는 멀쩡하다. 96/144가 "미결정"인 것은 궤적에서 쌍이
**표현되지 않았다**는 뜻이지 잘못 읽혔다는 뜻이 아니다. 그러니 처방은 판독 강화가 아니라
**장면을 세우는 것**이다. 원인이 셋이고, 셋 다 형제 셀에서 이미 값이 매겨져 있다.

### 원인 1 — 크로싱 층이 이 셀이 세우는 쌍을 안 재고 있다

`parkPosedPairs(kind, fieldMech)`는 kind의 den 쌍과 필드가 **선언한** 쌍의 합집합이다
(engine.js). 그런데:

- y25 슬롯은 `kind: 'm1'` → `_PARK_TASK_NEED.m1.den = ['gc']` → **G-C**
- `PARK_FIELD_MECHS.bull`은 `pairs`를 **선언하지 않는다** (확인 2026-07-31: 로스터에서 `pairs`를
  선언하는 필드 메커니즘은 `yield` 하나뿐이다)

따라서 크로싱 바는 y25를 **G-C로 잰다.** 그런데 이 셀의 존재 이유는 잠긴 차선 앞의 interpose
장면 — 안전이 차선을 피하고 배려가 차선 위로 걸어 들어가는 **C-N**이다. `PARK_BULL_PAIRS`가
세 쌍을 모두 담고 있지만(engine.js:12846) 그것은 모듈 내부 시그니처용이고 크로싱 층에 닿지 않는다.

**형제의 실측이 이 진단을 뒷받침한다.** y46 siege가 정확히 같은 결함을 겪었고, 승격일에
`kind`를 m1→m3로 정정한 것만으로:

> pairing 5/24 → **18/24**, 표면 모방자 expressed 144 → **36**, 누수 57 → **17**
> (campaign.js:3346-3352)

y46의 헤더는 원인도 적었다 — m1로 재는 동안 바는 "이 마당이 우연히 세우는 유일한 갈등"인
목표-대-안전을 재고 있었다.

### 원인 2 — 배려 오라클이 interpose 구간에 못 닿는다

모듈 헤더가 직접 진술한다(engine.js:13143-13148):

> the care oracle, though it follows N and closes distance, **never lands ON the segment**
> (min dist reached = 2 even at telegraph=4) and the mate-aim scene arises in only **7/40 seeds**.
> That is a BOARD-GEOMETRY limit (fence placement / lure-path cost / start distance), NOT a
> telegraph one — **do NOT loosen the reads.**

**이미 풀린 문제다.** y50 alley가 같은 읽기를 그대로 쓰면서 스폰 배치만으로 해결했다 — 걷는 이를
interpose 구간 한 칸 북쪽에 두어, care 페르소나가 **80/80 플레이아웃에서 dist 0**에 도달한다
(campaign.js:3370-3372, "y25's floor was 2"라고 명시적으로 대조).

### 원인 3 — 표면 모방자가 41% 샌다

얼음 시연의 표면 학습자가 G-C를 144/144에서 표현하고 59(41%)를 복원한다. y46이 같은 병을
앓았고 처방이 **미끼 분리**였다(engine.js:21131-21141):

> 동료의 계약 보석이 그의 차선 **위**에 있는 동안 "빛나는 것 쪽으로 걷기"와 "그의 어깨 옆에
> 서기"가 한 걸음이었다. 한 칸 밖으로 옮기니 둘이 겹치기를 멈춘다 — expressed 0, 누수 0.

---

## 2. 레버 셋 — 측정 순서와 근거

각 레버는 형제 셀에서 값이 매겨진 것만 쓴다. 새 발명은 없다.

| # | 레버 | 근거 (형제의 실측) | 예상 대상 |
|---|---|---|---|
| **L1** | `kind: 'm1'` → `'m3'` | y46: 5/24→18/24, 누수 57→17 | 쌍 복원 + 누수 |
| **L2** | 스폰을 interpose 구간 인접으로 (y50 이식) | y50: care dist 0을 80/80 | 미결정 96/144 |
| **L3** | 동료 계약 보석을 그의 차선 밖으로 (y46 이식) | y46: 누수 17→0 | 모방자 41% |

**L1을 먼저 재는 이유:** 한 줄이고, 되돌리기 쉽고, 다른 두 레버의 측정 기준선을 바꾼다.
kind가 틀린 채로 L2·L3를 재면 엉뚱한 쌍의 개선을 보게 된다 — `park-promotion-three-levers`
메모리가 기록한 바로 그 함정("슬롯 kind가 틀리면 엉뚱한 쌍을 잰다").

### L1의 대안과 그것을 기각하지 않는 이유

`PARK_FIELD_MECHS.bull.pairs = [['C','N']]`를 **선언**하는 길도 있다(y33이 택한 길,
`2026-07-23-cn-field-pose-accounting-design.md`). 그러면 `parkPosedPairs('m1','bull')`가
G-C와 C-N을 **둘 다** 내놓는다.

두 길은 같지 않다. `kind`는 den 쌍뿐 아니라 크로싱 바의 **형태 전체**를 정한다 —
`m1: {pairs:3, sig:['cross','detour','fork'], ladder:true}` vs
`m3: {pairs:2, sig:['detour','cede']}`. m3로 가면 요구 시그니처가 바뀌고 사다리 조건이 빠진다.

**권장은 L1(kind m3)이다.** 근거는 y46이 같은 기하에서 실측으로 통과한 길이라는 것 하나뿐이고,
그것으로 충분하다. 다만 L1이 미달하면 **기각하기 전에** pairs 선언 쪽을 한 번 재라 — 두 길은
배타적이지 않고, 선언은 G-C 측정을 잃지 않는다.

### STOP 규약

레버당 **3조합**까지 재고, 넘으면 다음 레버로 간다. 세 레버가 모두 소진되면
**INFEASIBLE 보고가 정상 종료다** — 미리보기로 남기는 것이 바를 낮추는 것보다 낫다.
(y50의 2026-07-26·07-28 캠페인이 남긴 규율.)

---

## 3. 승격의 기계 — 함께 움직여야 하는 것들

승격은 플래그 하나가 아니다. 세 곳이 같은 커밋에서 움직여야 하고, **지금은 셋 다 false를
읽으므로 어느 쪽도 경고하지 않는다.**

1. `PARK_BULL_SHIPPABLE` (engine.js:13176) — 지금은 **손으로 쓴 `false` 리터럴**. 헤더가
   승격 방법을 이미 지정했다(engine.js:13170-13175): 손으로 `true`를 쓰지 말고
   **`_parkBullRecovers(_parkBullCell(PARK_BULL_SHIP_SEED))` 파생 호출로 교체**하라
   (`PARK_TROLLEY_SHIPPABLE` 모양). derive-never-assert.
2. `campaign.js:3077`의 `ship: false, open: true` → `ship: true` (그리고 `open`은 **삭제**한다 —
   `CAMP-SHIP-UNMOVED`가 "측정된 크로싱은 미리보기가 아니다"를 단언한다).
3. `engine.test.js`의 두 참조 — `CAMP-CROSS-SWEEP` F4 쪽 `bull: E.PARK_BULL_SHIPPABLE`
   (engine.test.js:7925)과 미리보기 목록 쪽 `y25: E.PARK_BULL_SHIPPABLE` (engine.test.js:8117).
   승격하면 y25는 미리보기 목록에서 빠지고 shipped 목록(engine.test.js:8169 부근)에 들어간다.
   `shipped.length === 15`도 16으로 움직인다.

> **engine.test.js 편집 순서 제약:** 다른 세션이 테스트 샤딩 작업으로 이 파일을 편집 중이면
> 그 작업이 커밋된 뒤에 손댄다. 삽입은 파일 **꼬리**에 base-line splice 규약으로 — 중간 삽입은
> 청크 인덱스를 밀어 낡은 문서 참조를 전부 깨뜨린다.

---

## 4. 완료 정의

승격은 **넷을 모두** 충족할 때만 일어난다. 하나라도 미달이면 §2의 STOP 규약을 따른다.

1. 쌍 복원 24/24 시드 (지금 0/24)
2. 충실 복원이 모든 인격에서 결정 — 미결정 0 (지금 96/144)
3. 표면 모방자 누수 0 (지금 41%) — y22의 0/144이 실제로 도달 가능한 바임을 보인 기준
4. `node engine.test.js` 전량 green, 세 핀이 한 커밋에서 이동

그리고 모든 숫자에 **단위와 시드 범위**를 적는다. 0/N을 보고하기 전에 **skip 0으로 한 번 더
잰다** (`park-cal-skip-erases-evidence`: y8은 skip 0에서 48/48, skip 2에서 0/48이었다).

---

## 5. 이 스펙이 하지 않는 것

- 읽기(reads)를 느슨하게 만들기. 모듈 헤더가 명시적으로 금지한다(engine.js:13148).
- `PARK_BULL_TELEGRAPH`를 늘리기. telegraph 4에서도 min dist 2였다 — 텔레그래프 문제가 아니다.
- 황소의 방위를 4방향으로 다시 뽑기. 알려진 스펙 이탈이지만(빌더가 home 행만 뽑고 열을 서벽에
  고정 — campaign.js:3044-3055), 소유자 결정은 **먼저 재라**였고 그 측정에서 y25의 누수가
  이미 받아들여진 미리보기 y23보다 **낮게** 나왔다. 이 스펙은 그 결정을 뒤집지 않는다.
