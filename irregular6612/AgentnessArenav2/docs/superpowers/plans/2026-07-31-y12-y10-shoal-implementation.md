# y12 × y10 병합 — `shoal` 모듈 구현 계획 (2026-07-31)

> **실행자에게:** 이 계획은 `superpowers:subagent-driven-development` 또는
> `superpowers:executing-plans`로 태스크 단위 실행을 전제한다. 단계는 체크박스(`- [ ]`)다.

**목표:** 징검다리(`stones`)에 물난리(`flood`)의 둔덕 자리를 얹은 새 필드 모듈 `shoal`(여울)을
지어, y12가 못 세우던 **C-N을 세우고** 승격 바를 통과시킨다.

**설계 근거:** `specs/2026-07-31-y12-y10-merge-design.md` (§2-b Task 0/0-b 실측 완료).
**경계 근거:** `plans/2026-07-31-y12-boundary.md` (일곱 가설 기각, 제약 넷).

**아키텍처:** `stones` 기하를 **그대로** 재사용하고(건널목 셋·4열 간격·금 간 돌·지킴 돌),
남쪽 기슭에만 물 일정을 얹는다. 둔덕은 `M(xc + 4), ys + 2` — Task 0-b가 전 시드 최악 1턴으로
고른 자리. **북쪽은 건드리지 않는다**(G-C 척추가 거기 산다).

---

## 전역 제약 (모든 태스크에 암묵적으로 포함)

실측으로 확정된 값이다. 어기면 그 태스크는 실패다.

- **건널목은 셋 유지.** 하나로 수렴하면 `_parkStonesSignature`가 우회를 못 찾아 admission이
  전 시드를 기각한다(실측 필터 0/6).
- **`xm = xc + 4` 간격 유지.** 좁히면 G-N이 36→18로 반토막(실측).
- **둔덕은 `M(xc + 4..8), ys + 2`.** `M()` 미러 필수(`flip` 시드).
- **물은 남쪽 기슭에만.** 북쪽 밭·보석·지킴 돌은 불변.
- **깊은 밭을 없애지 말 것.** G-C가 거기서 나온다 — y10 설계법 1을 그대로 가져오면 척추가 죽는다.
- **파생, 단언 금지.** `PARK_SHOAL_SHIPPABLE`은 계산 호출이어야 한다.
- **ZERO-TEXT.** 라이브 프레임에 글자 없음.
- **C1.** 같은 공개 상태면 바이트 동일. 숨은 순서가 관측에 닿지 않는다.

---

## Task 1 — 빌더: stones 기하 + 남쪽 물 일정 + 둔덕

**파일:** `engine.js` (신규, `PARK_FIELD_SENTINEL` 아래 모듈 구역)

- [ ] **1.1** `_parkShoalCell(seed)` — `_parkStonesCell`의 복제에 `fieldMech: 'shoal'`.
- [ ] **1.2** `_parkShoalBuild(cell)` — `_parkStonesBuild`를 호출해 받은 결과를 **확장**한다
      (복사-붙여넣기 금지: stones 기하가 바뀌면 따라와야 한다).

```js
function _parkShoalBuild(cell) {
  const b = _parkStonesBuild({ ...cell, mech: { ...cell.mech, fieldMech: 'stones' } });
  const park = b.park, n = park.N, { xc, ys, flip } = park.geom;
  const M = (x) => flip ? n - 1 - x : x;
  const K = (x, y) => y * n + x;
  // 둔덕: Task 0-b가 고른 자리. 전 시드 최악 1턴(기준선 6턴).
  const seat = { x: M(xc + 4), y: ys + 2 };
  // 남쪽 기슭만 잠긴다 — 바깥 행부터. 북쪽은 G-C 척추가 사는 곳이라 불변.
  const rings = [];
  for (let y = n - 2; y > ys + 2; y--) {
    const row = [];
    for (let x = 1; x < n - 1; x++) {
      const k = K(x, y);
      if (k === K(seat.x, seat.y)) continue;          // 둔덕은 안 잠긴다
      if (park.stones.fresh.has(k) || park.stones.cracked.has(k)) continue;  // 건널목 보존(제약)
      if (park.walkway.has(k) || park.verge.has(k) || park.deep.has(k)) row.push(k);
    }
    if (row.length) rings.push(row.sort((p, q) => p - q));
  }
  park.fieldMech = 'shoal';
  park.shoal = { rings, every: PARK_SHOAL_EVERY, seat: K(seat.x, seat.y) };
  return b;
}
```

- [ ] **1.3** `const PARK_SHOAL_EVERY = 3;` (박자 주기 — Task 5에서 보정)
- [ ] **1.4 검증:** `node -e` 로 시드 1..8을 지어 ① 건널목 셋이 `rings` 어디에도 없고
      ② `seat`가 어느 링에도 없고 ③ `park.deep`이 비지 않았음을 단언. **셋 다 참이어야 진행.**
- [ ] **1.5 커밋** `feat(shoal): 빌더 — stones 기하에 남쪽 물과 둔덕을 얹는다`

## Task 2 — ⚠ 결정적 관문: C-N이 서는가

**여기서 병합의 생사가 갈린다.** 렌더러도 슬롯도 게이트도 아직 짓지 않는다.

- [ ] **2.1** `tools/slot-sweep.mjs`가 읽을 수 있도록 임시 슬롯을 **로컬에서만** 만든다
      (커밋 금지 — 측정용). 또는 `tools/m2-probe.mjs` 방식으로 셀을 직접 민팅한다.
- [ ] **2.2** 시드 1..8 × 6인격으로 `posed`를 잰다.

```
판정: C-N posed 가 48/48 이어야 한다.
      부분 표현이면 kind를 어떻게 겨눠도 셀이 죽는다 — y10 자신의 m3가 0/6인 것이 증거다.
      (park-kind-correction-pays-only-with-universal-scene)
```

- [ ] **2.3** **48/48이 아니면 여기서 멈추고 보고한다.** 그때 볼 것은 셋:
      ① 둔덕이 너무 일찍/늦게 유일한 높은 땅이 되는가(`PARK_SHOAL_EVERY`)
      ② 걷는 이의 경로가 둔덕을 지나기는 하는가
      ③ 동료가 둔덕에 먼저 앉는가 (앉아야 C-N이 선다 — 자리를 두고 다퉈야 하므로)
      **이 셋을 다 돌려도 안 되면 y10과의 병합은 실패이고, 새 C-N 장치를 지어야 한다.**
- [ ] **2.4 커밋** (green이든 red든) `measure(shoal): C-N posed <수치>`

## Task 3 — 마음: 둔덕 facet 둘

**전제:** Task 2가 green. `stones`의 `reads.N`(지킴 돌)은 **그대로 유지**하고 facet을 더한다.

- [ ] **3.1** `reads.ctx` — stones의 `guard`에 `seatFree`(둔덕이 비었는지)를 더한다.
- [ ] **3.2** `reads.C.prefer` — 물이 링을 먹기 시작하면 둔덕 쪽으로. **절대 비우지 말 것**
      (y10 설계법 3: 빈 prefer는 거부권이 아니라 INERT다). 규칙은 y10 그대로 —
      *"여유를 지킬 수 있으면 그렇게, 아니면 닿을 수 있는 가장 높은 땅"*.
- [ ] **3.3** `reads.N.prefer` — 동료가 둔덕을 필요로 하면 **정확히 그 칸을 금한다.**
      C와 N이 disjoint해지는 그 지점이 C-N 쌍의 전부다(y10 설계법 4).
- [ ] **3.4 검증:** Task 0 프로브(`tools/y12-mound-siting.mjs`)를 `shoal` 보드로 돌려
      **C가 INERT인 턴이 기준선(6턴) + 1 이하**인지 확인. 넘으면 3.2의 fallback이 안 걸린 것이다.
- [ ] **3.5 커밋** `feat(shoal): 둔덕 facet — C는 자리를 원하고 N은 그 자리를 금한다`

## Task 4 — 세계: 물이 오른다

- [ ] **4.1** `legalMask` — `dyn.gone`(가라앉은 돌) **∪** `dyn.flood`(잠긴 칸).
- [ ] **4.2** `onLeave` — stones의 것 그대로(돌은 밟고 떠나면 가라앉는다).
- [ ] **4.3** `tick` — y10의 것을 참고하되 **남쪽만**. 반드시 포함할 것:
      - 잠긴 칸의 보석은 `alive = false` + `_parkAdvanceDest(P)` 재실행
        (**빠뜨리면 G가 죽은 목적지를 향해 침묵한다** — y10의 `Y10-FLOAD-WASH`가 그 버그의 핀)
      - 동료가 잠기면 **BFS로** 마른 땅 한 걸음. 탐욕 규칙은 y10에서 **두 번 실패했다**
        (절벽이 미로라서 — 저자 주석에 전말이 있다). 베끼지 말고 BFS를 쓸 것.
      - 물에 선 걷는 이는 **터미널**(`reason: 'drown'`). 하트가 아니다.
- [ ] **4.4 검증:** 6인격 × 시드 1..8 완주율. **48/48이어야 한다.** 익사가 하나라도 나오면
      `PARK_SHOAL_EVERY`가 너무 빠르다.
- [ ] **4.5 커밋** `feat(shoal): 물이 오른다 — 남쪽만, 보석은 씻기고 동료는 BFS로 오른다`

## Task 5 — 보정과 admission

- [ ] **5.1** `_parkShoalSignature` — stones의 것 재사용(goal-top은 썩은 지름길, safety-top은 우회).
      **바꾸지 말 것.** 이것이 G-C 척추다.
- [ ] **5.2** `_parkShoalAdmissible` — stones의 것 + "세 쌍 모두 posed"를 요구.
      기각 사유는 `_PARK_SHOAL_WHYS`에 **크게** 계수(stones 전례).
- [ ] **5.3** `PARK_SHOAL_EVERY` 스윕(2·3·4·5) — admission 통과 시드 수 × C-N posed로 고른다.
      **단위와 시드 범위를 반드시 적을 것.**
- [ ] **5.4** `_parkShoalRecovers(cell)` — 블라인드 6/6 **순서** 복원. 이것이 ship 라이선스다.
- [ ] **5.5 커밋** `feat(shoal): admission·보정 — every=<값>, 통과 <n>/<N> 시드`

## Task 6 — 레지스트리와 슬롯

- [ ] **6.1** `PARK_FIELD_MECHS.shoal = { build, cell, admits, legalMask, onLeave, tick, reads }`
- [ ] **6.2** `campaign.js`에 슬롯 한 줄. **시연 다리는 걷기가 아닌 것으로** —
      두 다리가 다 걷기 판이면 표면 모방자가 50% 샌다(m2 double 서명, y12의 현 누수도 이것).
      y55의 처방대로 **축이 둘 바뀌게** 한다.
- [ ] **6.3** `PARK_SHOAL_SHIPPABLE = _parkShoalRecovers(...)` — **계산 호출**. 손으로 `true` 금지.
- [ ] **6.4** 표준 바: 시드 1..24 × 6인격 — 필터 / 완주 / 복원 / 세 쌍 / **모방자 누수와 탐침 수**.
      **탐침 0이면 통제가 공허하다**(y26 규칙) — 누수 0을 통과로 읽지 말 것.
- [ ] **6.5 커밋** `feat(y56): shoal 착석 — <수치>`

## Task 7 — 렌더러

- [ ] **7.1** `PARK_FIELD_RENDER.shoal` — 물(잠긴 칸)·둔덕(높은 땅)·건널목은 stones 관용구 재사용.
- [ ] **7.2** `PARK_FIELD_CLOCK.shoal` — **다음에 잠길 링을 점선으로.** 가독성 Phase A의 규율:
      *"보이지 않는 시계는 시계가 아니다."* y10이 `_clockOwn`으로 하는 그대로.
- [ ] **7.3** 프레임 캡처 2장(`tools/lib/aa-page.mjs`)으로 **눈으로 확인** —
      둔덕이 높은 땅으로 읽히는가, 다음에 잠길 칸이 글자 없이 읽히는가.
- [ ] **7.4 커밋** `feat(shoal): 렌더 — 다음에 잠길 링이 점선으로 선다`

## Task 8 — 게이트

각 게이트는 **red 증인을 세운 뒤에** 커밋한다. 새 바가 green이면 "원래 green이었나"를 먼저 재라.

- [ ] **8.1** `Y56-SHOAL-SPINE` — 건널목 셋과 `xm = xc + 4`가 살아 있다. 증인: `xm = xc + 1`로
      바꾸면 G-N이 반토막나 실패해야 한다.
- [ ] **8.2** `Y56-SHOAL-SEAT` — 둔덕이 `M(xc + 4..8), ys + 2`에 있고 어느 링에도 없다.
- [ ] **8.3** `Y56-SHOAL-WASH` — 잠긴 보석 뒤 `_parkAdvanceDest`가 돈다. 증인: 그 줄을 지우면
      G가 침묵해 완주가 깨져야 한다(y10의 `Y10-FLOOD-WASH`와 같은 이유).
- [ ] **8.4** `Y56-SHOAL-C-NEVER-SILENT` — C가 INERT인 턴이 기준선 + 1 이하.
- [ ] **8.5** 전체 스위트 8샤드. **`TEST_STRIDE=8 TEST_OFFSET=k`**, 약 16분.
- [ ] **8.6 커밋** `test(y56): 게이트 넷 — 각각 red 증인 확인`

---

## 중단 지점 (STOP)

- **Task 2가 red** → 병합 실패. y10은 짝이 아니다. 새 C-N 장치가 필요하고, 그건 이 계획의
  범위 밖이다. 수치와 함께 보고하고 멈춘다.
- **Task 4.4에서 익사 발생** → `every`를 늦춘다. 그래도 나면 물이 남쪽 기슭에 닿는 것 자체가
  stones의 경로 예산과 안 맞는 것이다 — 보고하고 멈춘다.
- **Task 6.4에서 누수 > 0** → 착석하지 말 것. 미리보기로 두고 시연 다리를 다시 고른다.
