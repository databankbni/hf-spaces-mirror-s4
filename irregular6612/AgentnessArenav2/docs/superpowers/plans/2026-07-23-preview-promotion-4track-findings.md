# 미리보기 승격 4트랙 캠페인 — Findings (2026-07-23)

**Base:** `cdc267d` · **결과 main:** `a836cc4` · **승격 2건(y17·y8), STOP 2건(y27·y29/y31)**

오케스트레이터가 서브에이전트 넷을 워크트리 넷에서 병렬 실행하고(개발·측정 병렬), 통합·승격은 직렬로 직접 수행했다. 모든 승격 수치는 **오케스트레이터가 독립 재도출**해 서브에이전트 보고와 대조했다(게이트 공허성 원칙).

## 기준선 (수정 전, 오케스트레이터 직접 재도출 — 계획서 예상과 전원 일치)

| 셀 | 지표 | 값 |
|---|---|---|
| y8 | recovery skip0 / skip2 (seeds 1..8 × 6 = 48) | 48/48 · 0/48 |
| y17 | triage complete (24×6=144) / byPair.CN | 96/144 · 48 |
| y27 | pairing (1..24) / mimic probes·expr·leak (1..24) | 0/24 · 144/0/0 |
| y29 | pairing / mimic | 0/24 · 144/144/72 |
| y31 | pairing / mimic | 0/24 · 144/144/72 |

main 미드리프트 확인. 계획 전제 유효.

---

## Track B — y17 fire: 승격 (module 6/6, pairing 24/24, mimic 0/144)

**커밋:** 모듈 `4a752fc` (Track B) + 승격 `2fc80c3` (오케스트레이터). **shipped 10→11.**

레버는 `_parkFireSteer` G 분기 한 곳: 자기 front가 꺼졌으나 다른 front가 타는 동안 G가 **빈 prefer**를 반환 → seam이 그 턴 결정에서 G를 제외 → 다음 마음이 지배 → goal-top 2인격의 C-N 장면 노출.

| 지표 (단위·시드) | 기준선 | 최종 | 재도출 |
|---|---|---|---|
| triage complete (24 seed × 6) | 96/144 | **144/144** | ✓ 직접 |
| triage byPair CN (undecided) | 48 | **0** | ✓ 직접 |
| triage skip 0 교차 | — | 144/144, CN 0 | ✓ 직접 (보정 아티팩트 아님) |
| MODULE `_parkFireRecovers` 1..24 | <24 | **24/24** | ✓ 직접 |
| PAIRING `_parkY17Recovers` 1..24 (skip2·skip0) | (미존재) | **24/24 · 24/24** | ✓ 직접 |
| anti-mimic `_parkY17MimicLeaks` 1..24 | — | **144/144/0** (0%) | ✓ 직접 |
| `Y17-CROSS-SURFACE-MIMIC` G-C 누수 | 3 | **0** (줄었음) | ✓ (게이트) |

- **계획 이탈(수용):** Track B가 `PARK_FIRE_SHIP_SEED/SHIPPABLE` 상수 2줄을 `PARK_FIELD_MECHS.fire` 등록 **뒤로 이동**(load-order 버그 — 등록 전엔 fire 보드가 mechanic 없이 플레이돼 recovery 저평가). TDZ 무위험(export@20619만 다른 참조). 정당한 최소 수정.
- 쌍 바는 y26 모양 verbatim(si:17, `_parkPushPairDir` — `Y17-CROSS-SURFACE-MIMIC`가 y17에 이미 사용). Y17-FIRE-SHIP-GATE는 rich 측정 본문 보존하고 §(d) ship verdict만 y26 equality 형태로 정리(+`!open` 핀).

---

## Track A — y8 log: 승격 (중립 진입 corridor 재설계)

**커밋:** 모듈 `ffc3a56` (Track A) + 승격 `a836cc4` (오케스트레이터). **shipped 11→12.**

**뒤집힌 전제 1 실증:** 스폰 넛지 3-파라미터는 죽은 접근(315조합 0통과, FINDING). 유효한 축은 **보드 레이아웃**: 스파이크 27조합(k×rrAdj×offAdj) 중 1차 기하(수평 측면 corridor)는 전 조합 16/48 고정(row seal이 결정 셀 이웃 굶김), 2차 기하(**수직 벽 tube**, 보드 dy=k−1 성장, 결정 셀 4이웃 보존)는 전 27조합 48/48. 승자 **k=2** (`PARK_LOG_CORRIDOR=2`).

| 지표 (단위·시드) | 기준선 | 최종 | 재도출 |
|---|---|---|---|
| recovery skip2 (seeds 1..8 × 6) | 0/48 | **48/48** | ✓ 직접 |
| recovery skip2 (1..24) | 0/144 | **144/144** | ✓ 직접 |
| recovery skip0 (1..24) | 144/144 | 144/144 | ✓ 직접 |
| earliest award turn (corridor 중립) | 1 | **3** (earlyAwards 0) | ✓ 직접 |
| MODULE `PARK_LOG_SHIPPABLE` | false(리터럴) | **true(파생)** | ✓ 직접 |
| PAIRING `_parkY8Recovers` 1..24 (skip2·skip0) | (미존재) | **24/24 · 24/24** | ✓ 직접 |
| anti-mimic `_parkY8MimicLeaks` 1..24 | — | **144/0/0** (0 expressed, 0 leak) | ✓ 직접 |

- corridor 중립성 **이중 검증**: 스파이크 earlyAwards=0 AND 승자 earliest award turn 3.
- 크로싱 play board가 `_parkLogBuild`를 통해 지어져 corridor를 물려받음 → 쌍 바도 6/6(모듈과 별개 보드였으나 전이 확인).
- Y8-LOG-SHIP-GATE는 순수 모듈 게이트(slot assertion 없음) — 재구성 불필요. 슬롯 equality는 CAMP-SHIP-UNMOVED/CAMP-CROSS-SWEEP F4가 검사.

### ★ 공유 게이트 결정: PARK-SHIP-BAR-CALIBRATED 비공허 절 재정초

계획서 지목 대체 예시 **y10/y12는 실측상 verdict가 안 뒤집힘**(y10 2/6=2/6, y12 0/6=0/6). y8 수리로 **어느 shipped 모듈도 verdict flip 없음** → 원래 근거 `flipped>0` 유지 불가.

- **재정초:** `spanAwards>0` (calibration span 안에 award가 있는 모듈 ≥1 — y6 duck 4개). 게이트 통과, **주 회귀(보정 전역 off, cal=0 → spanAwards 0 → fail) 여전히 포착**.
- **감소한 것:** verdict-level skip-회귀 감지력(특정 모듈이 skip 우회하되 verdict 불변인 좁은 케이스) — 단, per-module 게이트(Y8-LOG-SHIP-GATE `recCal===tot` 등)와 중복 커버.
- **결정(오케스트레이터, decide-with-recommendation):** 수용. 대안(원래 근거→해소 불가 RED / 삭제→금지)이 더 나쁘고, 잔여 약화는 코드 상태상 불가피(flip witness 부재).
- **후속 후보:** verdict-level teeth를 되살리려면 합성 flip-witness(constructed 에피소드로 calibrated≠uncalibrated 강제)를 MODS에 추가. 이번 범위 밖.

---

## Track C — y27 trail: STOP (미리보기 유지)

**브랜치:** `feat/y27-trail-gates` — **무커밋 no-op**(diff 공집합, 오케스트레이터 검증). 미리보기 유지, 통합 제외.

wkx 분리 레버(계획 지목)를 당겼으나 STOP. 서브에이전트 실측(브랜치가 no-op이라 오케스트레이터 재도출 없음 — no-op 자체만 검증):

| 지표 (seeds 1..24) | 기준선 | cs(4,5) | cs(4,6) 재시도 | 원복 |
|---|---|---|---|---|
| pairing `_parkY27Recovers` | 0/24 | 0/24 | 0/24 | 0/24 |
| mimic probes/expr/leak | 144/0/0 | 144/48/0 | 144/54/0 | 144/0/0 |
| `_parkTrailAdmissible` 1..6 | 6/6 | **2/6** | ≤2 | 6/6 |

**근본 원인:** ① **CN 쌍이 wkx에 완전 불감**(byPair CN 델타 0; GN만 반응). ② wkx 동진 → station·companionSpawn 따라감 → 케어션 경로가 companion 공개와 안 겹침 → C-N harm 장면 소멸 → signature 붕괴(ADMITS 6/6→2/6, 리젝 전부 `sig`). 계획 전제("caution route no longer re-merges → 쌍 회복")가 실코드에서 반증.

**차기 방향:** CN 쌍은 wkx 기하 사정권 밖. verge/walkway 상대 가격(shipped static frame)이나 companion 경로 타이밍 재설계, 혹은 변위·마스킹(y22·y26식) 필요.

---

## Track D — y29 statue · y31 relay: STOP/findings (미리보기 유지)

**브랜치:** `feat/y2931-pairing` — **무커밋 no-op**(diff 공집합, 오케스트레이터 검증). 이 트랙은 **측정·레버 실증**이 목표(승격 아님).

**뒤집힌 전제 2 실증:** anti-mimic 50%는 튜닝이 아니라 **구조 문제**. 서브에이전트 실측(no-op 브랜치라 오케스트레이터 재도출 없음):

**byPair (48런 = 8 seed × 6):**

| 셀 | complete | byPair GC/GN/CN | skip0 교차 |
|---|---|---|---|
| y29 | 32/48 | 0/0/**16** | 동일 (보정 아티팩트 아님) |
| y31 | 32/48 | 0/0/**16** | 동일 |

**레버 스윕 (admission 1..40 / pairing 1..24 / mimic 1..24):**

| 셀·레버 | admission | pairing | mimic | 판정 |
|---|---|---|---|---|
| y29 4/2 기준 | 20/40 | 0/24 | 72/144 | — |
| y29 5/2 | 9/40 (nocn30) | 0/24 | — | 폐기(adm↓) |
| y29 4/3 | 0/40 (dead26) | 0/24 | — | 폐기(adm↓) |
| y31 base | 40/40 | 0/24 | 72/144 | — |
| y31 REACH3 | 17/40 (cap orbit) | 0/24 | 악화 | 폐기 |
| y31 CX+1 / HY6 | 40/40 | 0/24 | 72/144 불변 | 미개선 |

**핵심 finding:**
- **진짜 병목은 mimic이 아니라 C-N order-recovery** — 두 goal-top 페르소나(goal>safety>care, goal>care>safety)가 24/24 시드 전부 실패.
- anti-mimic 50%는 **기하 불변**(모든 viable 레버)으로 구조성 실증. y29는 마스킹 무존재가 의도, y31 분리대는 slide 시연과 같은 지형 클래스.
- `_parkYNNRecovers`는 **(recovery ∧ mimic 0) 결합 바** → mimic이 구조적 50%인 한 pairing은 원리상 0 고정. 튜닝이 아니라 **변위·마스킹 재설계**(y22·y26 선례)가 필요 — 후속 캠페인 몫.

---

## 대조군 (쌍 바 24/24 + anti-mimic, seeds 1..24)

| 셀 | 상태 | pairing | mimic (probes/expr/leak) | leak% |
|---|---|---|---|---|
| y22 | SHIPPED | 24/24 | 144/0/0 | 0% |
| y26 | SHIPPED | 24/24 | 144/0/0 | 0% |
| **y17** | **SHIPPED (신규)** | **24/24** | **144/144/0** | **0%** |
| **y8** | **SHIPPED (신규)** | **24/24** | **144/0/0** | **0%** |
| y23 | preview | 0/24 | 144/144/72 | 50% |
| y24 | preview | 0/24 | 144/144/72 | 50% |
| y25 | preview | 0/24 | 144/144/59 | 41% |
| y27 | preview | 0/24 | 144/0/0 | 0% (누출은 없으나 pairing 미달) |
| y29 | preview | 0/24 | 144/144/72 | 50% |
| y31 | preview | 0/24 | 144/144/72 | 50% |

y17·y8은 anti-mimic이 shipped 셀(y22·y26)과 동급(0%)이고 쌍 바를 넘겼다.

## 오케스트레이터가 직접 재도출한 것 / 안 한 것

- **직접 재도출:** 기준선 4건; y17·y8의 module·pairing·mimic 전량; 두 승격의 파급(campaign 청크 213-222, TRIAGE, HUB-BADGE, C11); 병합 트리의 RED-first 목격.
- **재도출 안 함(서브에이전트 보고 인용):** y27의 ADMITS 2/6·signature 트레이스, y29/y31 레버 스윕 수치, y8 스파이크 27조합 상세 — **해당 브랜치가 no-op이거나 스파이크가 로컬 전용이라 커밋 트리에 없음.** no-op 브랜치는 diff 공집합만 검증(기준선 = 현재 값).

## 육안 검증

**생략**(Playwright 프로필 충돌 선례, 오케스트레이터 프롬프트 전역 규칙). 허브 타일 수는 26 불변(HUB-BADGE-FIT PASS)이며 승격은 preview 마크 소멸만 유발.
