# 시연 가독성 — y20 발견 간격 · y46 찜 오프너 · y50 색 소유 소코반 설계

**날짜**: 2026-08-05
**출처**: `/office-hours` Builder 모드 초안 (`~/.gstack/projects/iamseungpil-agentness-arena/bagjuhyeon-main-design-20260805-163640.md`) + 이 문서의 베이스라인 증인 감사
**대상**: y20 (`bomb`, sharedClaim 시연) · y46 (`siege`, 걷기 harvest 시연) · y50 (`alley`, soko push 시연)
**한 줄**: 세 자리의 시연이 서로 다른 이유로 안 읽힌다. 처방은 같은 어휘다 — `!` 말풍선(발견) + 점선 찜 링(소유 선언).

## 1. 문제

- **y20** — 파랑/분홍 두 발견 박자가 붙어 있어 "두 마음이 같은 보석을 각자 발견했다"가 한 사건으로 뭉개진다.
- **y46** — 시연이 그냥 걷기로 시작한다. 누가 무엇을 원하는지 첫 프레임에 선언이 없다.
- **y50** — 소코반 시연이 골 하나·박스 하나라 goal vs care 를 세울 자리가 없다.

y20 이 이미 가진 어휘(`!` 말풍선 + 찜 링)를 나머지 둘로 옮긴다. 새 어휘를 만들지 않는 것이 설계 제약이다 — `_parkClaimRing` 이 이미 y46 네 출구와 y50 **플레이** 라운드 pad 에서 쓰이므로, 시연이 그 방언을 쓰면 시연↔플레이 전이가 공짜로 생긴다.

## 2. 이미 있는 것 (HEAD 대조 확인 완료)

원안의 자산 표를 현재 HEAD 에서 한 줄씩 확인했다. **전부 일치한다.**

| 자산 | 위치 | 확인 |
|---|---|---|
| `!` 말풍선 | `app.js:4552 drawParkNoticeMark` | ✓ |
| notice fx → cue | `app.js:5109` | ✓ |
| 발견 스테이징 | `engine.js:7317 _parkSharedClaimNotice` | ✓ |
| 공유 찜 보드 | `engine.js:7293 _parkSharedClaimBoard` | ✓ |
| 셀 옵트인 통과 | `campaign.js:3634 _parkCrossingCell` | ✓ |
| 데모 체류 시간 | `app.js:265 PARK_EVENT_MS=900`, `app.js:857` dwell 반환 | ✓ |
| push 보드 | `engine.js:10412 _parkPushBuild` / `10333 _parkPushDone` / `10356 _parkPushFields` / `10465 _parkPushSignature` / `10479 _parkPushAdmissible` | ✓ |
| y46 슬롯 | `campaign.js:3286-3288`, `demoMech: { goalMech:'harvest', safetyMech:'static', pairTurns:1 }` | ✓ |

`PARK_NOTICE_HOLD_MS` 는 아직 **없다**(신설 대상). `sharedClaim` 을 쓰는 슬롯은 **y20 하나뿐**이다(`campaign.js:3095`). push 시연을 공유하는 슬롯은 **xs(2617) · y23(3158) · y50(3336) · y58(3508)** 네 개다.

## 3. 베이스라인 증인 감사 — **이 스펙이 원안에 더하는 것**

원안은 여섯 게이트를 완료 조건으로 지목한다. 직전 병렬 세션의 교훈 ①("계획이 PASS로 가정한 게이트를 base에서 먼저 재라")에 따라 **전부 실제로 돌렸다.** 결과:

| 게이트 | base 상태 | 무엇이 죽었나 |
|---|---|---|
| `PUSH-ESCAPABLE` | **green** | — (32시드 202,752 상태, dead 0) |
| `CROSS-LEGIBLE-DEMO` | **green** | — (5슬롯 옵트인, y46 need 1 포함) |
| `CROSS-DEMO-SEAM` | **red** | `added` 슬롯 목록이 로스터 정리로 드리프트 — y21·y22·y25·y26·y27·y32·y33 이 아직 기대값에 있다 |
| `Y20/Y26-DEMO-SHARED-CLAIM` | **red** | `y26: roster must opt into shared-claim staging` — y26 은 로스터에서 사라졌다 |
| `PARK-FIVE-FORCED` | **red** | 등록부와 실측 불일치 |
| `CAMP-CROSS-SWEEP` | **red** | `SHIPPED crossing y46 (seed 1) rides an UNFILTERED play cell (sweep -1)` |

**여섯 중 넷이 이미 red다.** 그리고 그 red 들은 이 작업에 세 가지 서로 다른 방식으로 문제가 된다.

### 3.1 `CROSS-DEMO-SEAM` — Track C 의 증인이 눈을 못 뜬다

원안 C9 는 이 게이트를 "포크가 샜는지의 증인"으로 지목한다(xs·y23·y58 델타 0). 그러나 이 게이트는 **슬롯 집합 단언에서 먼저 죽어 바이트 비교에 도달하지 못한다.** `PARK-YARD-FROZEN` 과 정확히 같은 실패 모드다 — 값 비교 앞에 놓인 집합 단언이 값 비교를 영원히 가린다.

그대로 두면 Track C 는 "증인이 red 였다가 red 다"만 관찰하고, 포크가 새어 xs·y23·y58 시연이 바뀌어도 **아무도 모른다.**

**처방 — 지문 핀을 따로 세운다.** 변경 전에 `_parkCrossingDemoCell` 로 xs·y23·y58 의 시연 셀을 찍어 안정 직렬화 해시를 상수로 커밋하고, 새 게이트 `PUSH-DEMO-FORK-FINGERPRINT` 가 그 세 해시를 지킨다. `CROSS-DEMO-SEAM` 의 골든 목록은 **이 작업에서 고치지 않는다** — 로스터 정리의 잔해이지 이 작업이 만든 것이 아니고, 손대면 이 작업의 델타에 남의 빚이 섞인다.

### 3.2 `Y20/Y26-DEMO-SHARED-CLAIM` — Track B 가 죽은 게이트에 항목을 더한다

원안 B6 은 이 게이트의 spec 목록에 y46 을 추가하라고 한다. 그런데 이 게이트는 **y26 항목에서 먼저 죽는다.** y46 항목을 더해도 실행이 거기까지 못 간다.

**처방 — y26 항목 제거가 Track B 의 선행 단계다.** 이것은 범위 확대가 아니다: 이 게이트는 Track B 를 검증할 바로 그 게이트이고, 눈을 뜨게 하지 않으면 Track B 에는 증인이 없다. y26 은 로스터에 존재하지 않으므로 제거는 사실을 따라가는 것이지 바를 낮추는 것이 아니다. 제거 후 **y46 을 더하기 전에** 게이트가 y20 단독으로 green 인지 먼저 확인한다.

### 3.3 `CAMP-CROSS-SWEEP` — Track B 의 대상이 곧 red 의 원인이다

이 게이트가 red 인 이유는 **y46 자신**이다: `ship: true` 인데 play cell 이 `sweep -1`(EXHAUSTED)로, 인콘그루언스가 증명된 적 없는 다리 위에 앉아 있다. 기존 기록 `[[y46-reform-broke-seating]]` 과 일치한다.

이것이 Track B 에 뜻하는 바는 원안이 적은 것보다 강하다. y46 시연 보드가 바뀌면 `demoCell` 이 바뀌고, `_parkCrossingPlayCell(kind, demoCell, ...)` 이 그것을 받으므로 **play 다리의 sweep 이 다시 굴려진다.** 즉 Track B 는 자기를 판정하는 게이트를 **고칠 수도, 더 망칠 수도** 있다.

**처방 — 방향을 미리 정하지 않고, 두 방향 다 기록한다.** B 착수 전에 `CAMP-CROSS-SWEEP` 의 y46 sweep 값(`-1!EXHAUSTED`)을 베이스라인으로 적고, 착수 후 다시 적는다. 값이 `-1` 에서 벗어나 filtered 가 되면 **부수적 개선**으로 보고하고, 여전히 `-1` 이거나 다른 슬롯이 무너지면 **플래그를 손대지 말고 사실을 보고**한다(derive-never-assert).

### 3.4 `PARK-FIVE-FORCED` — 등록부를 먼저 재유도해야 한다

원안 C9 는 "세 쌍이 다 서면 y50 행이 빈다"를 완료 조건으로 삼는다. 그러나 게이트는 이미 등록부-실측 불일치로 red 다. 게이트 자신의 실패 메시지가 절차를 적어 준다: `tools/forced-read-prove.mjs` 로 전수 재판정하고 튜토리얼 §05 의 ⑤ 칸과 등록부를 함께 고칠 것.

**처방 — 재유도는 Track C 의 마지막 단계이지 선행 조건이 아니다.** y50 보드가 바뀌면 어차피 다시 재야 하므로, 보드 확정 후 한 번만 돌린다.

## 4. 전제 (원안 유지 — HEAD 대조 확인)

1. **y20 의 발견 간격은 표시 문제다.** `_parkSharedClaimNotice` 의 턴 간격을 늘리면 `P.mode='toGem'` 시점이 밀려 분홍의 궤적·`awards` 가 전부 바뀐다. 체류 시간(ms)만 늘리면 엔진 0 바이트. `app.js:857` 이 `PARK_EVENT_MS` 를 읽는 유일한 자리다.
2. **y46 시연은 걷기 harvest 다.** 따라서 `sharedClaim: true` 한 줄로 y20 기계 전부를 상속받는다.
3. **y46 은 ship:true 이고 보드가 바뀐다.** `_parkSharedClaimBoard` 가 spawn 을 옮기고 chain 앞에 contract gem 을 삽입하므로 시연 궤적·`t.demo.moves`·awards 가 전부 달라진다. 재측정 필수.
4. **y50 시연 보드는 공유 자산이다.** `_parkPushBuild` 를 xs·y23·y50·y58 네 슬롯이 쓴다. 셀 플래그로 포크하지 않으면 세 자리가 조용히 같이 움직인다.
5. **goal vs safe 는 이미 공짜다.** `PARK_ATTITUDES.C` push 분기(`engine.js:7847`)의 `dd[c.by*n+c.bx] < d` 가 박스를 수풀로 미는 수를 이미 거부한다. 수풀 속 파랑 골은 C 에게 구조적으로 도달 불가 → G만 간다.
6. **분홍(동료)은 지금 박스를 못 민다.** `_parkCompanionPlan` 이 `park.deep` 진입 금지 + `st.box` 를 벽으로 취급. **사용자 결정: 새 push 모드를 만든다.**
7. **분홍은 수풀에 못 들어가고, 그 금지는 건드리지 않는다.** care 읽기의 근간이다. 분홍-수풀 골은 그녀가 도달할 수 없는 **대칭 표식**이고, 그녀는 보도 골로만 완주한다. 이것이 오히려 C-N 을 살린다 — 분홍이 보도로 밀고 오니 파랑이 비켜설 곳이 수풀밖에 없다.
8. **N 에는 push 분기가 없다.** `PARK_ATTITUDES.N`(`engine.js:7886`)은 걷기 경로만 탄다. "찜한 박스를 안 뺏는다"는 새로 넣어야 한다.

## 5. 사용자 결정 (2026-08-05)

- **y50 구조** = 박스 2개 + 분홍도 민다 (완전판).
- **y46 순서** = 분홍 → 파랑.

## 6. 채택 접근 — 셀 플래그 포크

**기각 A (표시층만)**: y46 의 찜 선언과 y50 의 세 쌍은 보드가 바뀌지 않으면 존재하지 않는 사건이라 그릴 게 없다. y20 에만 적용된다.

**기각 B (공유 모듈 직접 개조)**: `_parkPushBuild` 를 그대로 4골·2박스로 바꾸면 xs·y23·y58 시연이 같이 바뀐다. 그리고 그것을 잡아 줄 `CROSS-DEMO-SEAM` 은 §3.1 대로 이미 눈이 멀어 있다 — 조용히 세 슬롯의 측정치가 무효가 되고 되돌릴 증인이 없다.

**채택 C (셀 플래그 포크)**: `guidedBomb`(y20 플레이) / `mazeRunner`(y50 플레이)와 같은 선례로 y50 **시연** 셀에만 `rivalPads` 를 심는다. 플래그 없는 경로는 바이트 동일이고, 나머지 세 슬롯의 지문 델타 0 이 포크가 샜는지의 증인이 된다(§3.1 의 새 핀).

**정제 — 사후 stamp 금지.** `mazeRunner` 는 `parkCrossings` 에서 사후 stamp 되는데, 시연 셀에 같은 짓을 하면 안 된다. `_parkCrossingDemoCell` 이 `_parkPushSeedAdmits(cell.seed)` 로 admission 을 걸러 앉히므로, 사후 stamp 는 **플래그 없는 보드로 통과시킨 셀을 플래그 있는 보드로 앉히는** 것이 되어 admission 이 거짓말이 된다. `demoMech.rivalPads` → mint 로 전달해야 한다.

## 7. Track A — y20 발견 간격 (엔진 0 바이트)

`app.js:265` 옆에 `const PARK_NOTICE_HOLD_MS = 1600;` 을 두고, `app.js:857` 의 dwell 반환을 notice-인지로 바꾼다.

```js
if (a.cue.notice && a.cue.notice.seat === 0) return PARK_NOTICE_HOLD_MS;   // 파랑 발견만 길게
return emphasis ? PARK_EVENT_MS : Math.max(PARK_STEP_MS, cells * PARK_PER_CELL_MS);
```

**파랑 발견 프레임만 늘린다.** 분홍 발견을 늘리면 그 뒤 의사결정 장면까지 밀린다.

**기각한 레버 둘.** (1) `_parkSharedClaimNotice` 의 턴 간격 `+2` → 분홍 궤적이 바뀌어 세 게이트가 재측정 대상이 된다. (2) `PARK_EVENT_MS` 자체를 올림 → 모든 시연의 모든 강조 박자가 같이 느려진다.

**완료 정의**: `__PARK_CAPTURE__` + `_frozen` 으로 파랑-! / 분홍-! 두 프레임 캡처(캡처는 `a._frozen` 에서 즉시 반환하므로 타이밍 변경 영향 없음) + 샤드 개별 실행 두 grain 델타 0.

**위험**: 없음. 표시 전용.

## 8. Track B — y46 오프너 (분홍 발견 → 찜 → 파랑 발견)

| 단계 | 위치 | 내용 |
|---|---|---|
| B0 | `engine.test.js:8407` | **선행**: y26 항목 제거 → 게이트가 y20 단독으로 green 인지 확인 (§3.2) |
| B1 | `campaign.js:3287` | y46 demoMech 에 `sharedClaim: true, claimOrder: 'pink'` |
| B2 | `campaign.js:3634` | `_parkCrossingCell` 이 `claimOrder` 를 `sharedClaim` 옆으로 통과 |
| B3 | `engine.js:7293` | `_parkSharedClaimBoard` 가 `park.sharedClaim.order = cell.claimOrder \|\| 'blue'` |
| B4 | `engine.js:7317` | `_parkSharedClaimNotice` — **fx 의 seat 만** 뒤집는다 |
| B5 | `app.js:4834-4838` / `4864-4867` | 찜 링 게이트를 order 로 해석 (지금은 스테이지 이름이 곧 seat 로 하드코딩) |
| B6 | `engine.test.js:8404` | spec 목록에 y46 추가, `notices.map(f=>f.seat)` 기대를 슬롯별 order 로 분기 |

**B4 의 제약이 이 트랙의 핵심이다.** 1단계에서 분홍을 **걷게** 하면 그녀가 보석에 먼저 닿아 "blue must be strictly closer at the dual claim" 이 깨지고 G-N 장면 자체가 사라진다. 순서는 **선언(발견 표시)만** 뒤집고 **행동(걷기 시작)은** 안 뒤집는다 — `P.mode='toGem'` 은 2단계에 그대로 남는다.

**B7 재측정 — 이게 이 트랙의 진짜 비용이다.** `CAMP._parkY46Recovers()` → `PARK_Y46_SHIPPABLE` · `CROSS-LEGIBLE-DEMO` y46 · `PARK-FIVE-FORCED` y46 행 · `CAMP-CROSS-SWEEP` 의 y46 sweep 값(§3.3 대로 착수 전후 둘 다 기록).

**B8 규율.** y46 은 ship:true 다. 재측정에서 pairing 이 떨어지면 **플래그를 손대지 말고 사실을 보고**한다.

**완료 정의**: 첫 3박자 캡처(분홍 ! / 분홍 찜 링 / 파랑 !) + 재측정 수치를 **떨어진 것까지 포함해** 기록.

## 9. Track C — y50 색 소유 소코반 (4골 · 2박스 · 분홍도 민다)

**C0 포크.** `campaign.js _parkPushCellPub(seed)` 가 opts 를 받아 `cell.rivalPads` 를 심고, `_parkCrossingDemoCell:3873` 의 mint 가 `demoMech.rivalPads` 를 넘긴다. 플래그 없으면 `_parkPushBuild` 는 기존 경로 그대로.

**C1 보드** (`engine.js:10412`) — 현 기하 유지, 추가만.

```
park.pads = [
  { x: M(bx),   y: 2,      seat: 0, deep: false },   // 파랑-보도  = 기존 park.pad 그대로
  { x: M(bx),   y: ym - 2, seat: 0, deep: true  },   // 파랑-수풀
  { x: M(xc),   y: 2,      seat: 1, deep: false },   // 분홍-보도
  { x: M(xc)+1, y: ym - 2, seat: 1, deep: true  },   // 분홍-수풀 = 대칭 표식
]
park.pad = pads[0]   // 레거시 읽기 전부 살려 둔다
st.boxes = [A, B]    // A = 분홍이 찜한 것(파랑 spawn 에 가깝게), B = 자유
st.box = st.boxes[0]; park.claimBox = 0
```

**분리 불변식이 성능의 근거다.** 두 박스를 서로 도달 못 하는 회랑에 둔다. 그러면 결합장을 (A × 미는이)와 (B × 미는이)로 따로 풀 수 있다 — 상대 박스를 정적 벽으로 두고. 비용 2배, 상태공간은 `144×144` 그대로. 이 불변식 없이 진짜 2-박스 결합장을 풀면 `144³ ≈ 2.98M` × 3 메트릭 × 96 후보 × 6 인격 = 실행 불가.

**C2 완주** (`engine.js:10333`) — `park.pads` 있으면 "어떤 박스든 **파랑** pad 위". 분홍 것은 별도 카운트.

**C3 장** (`engine.js:10356`) — pads 있으면 박스 index 별로 relax, 씨앗은 파랑 pad 전부. `fast` 의 가장 가까운 파랑 pad = 수풀, `safe`(deep 24 / verge 8)의 그것 = 보도. **캐시 키에 박스 index 추가.**

**C4 세 마음**
- **G** (`engine.js:7777`) — `fast` 를 두 박스에 걸쳐 min. 가까운 박스 = A(찜한 것) → 뺏는다. 가까운 pad = 수풀 → 다이브.
- **C** (`engine.js:7840`) — **손대지 않는다.** 전제 5 대로 goal vs safe 는 코드 한 줄 없이 선다.
- **N** (`engine.js:7886`) — push 분기 신설. `_parkNCtx` 에 `claim`(= `park.claimBox` 의 박스) 추가 → 그 박스를 미는 후보를 preference 에서 제외. `ctx.blocked` 를 동료의 **push 계획** 경로까지 확장 → C-N.

**C5 동료 push 모드** (`_parkCompanionPlan`) — `P.mode === 'toPad'` 추가. (분홍 박스 × 분홍)의 결합 BFS, **deep 금지는 유지**. 분홍은 분홍-보도 pad 로만 완주한다.

이건 타협이 아니라 설계다. 분홍이 보도로 밀고 오기 때문에 파랑이 비켜설 곳이 수풀밖에 없고, 그게 C-N 을 세우는 기하다.

**C6 신호·admission** (`engine.js:10465`, `10479`)

| 최상위 마음 | 기대 결과 |
|---|---|
| goal | 박스 **A** 를 파랑-**수풀** pad 로 (`deepEntries >= 1`) |
| safety | 파랑-**보도** pad 로 (`deepEntries == 0`) |
| care | 박스 **B** 로 (찜한 A 를 안 건드림) |

전 인격 완주 alive(`P.reason==='complete'`, `hearts>=1`, `turns>=minTurns`) 유지.

**C7 화면** (`app.js:9232 _drawParkPushLayer`) — pad 4개를 `_parkPad(bx,cx,cy,s,SEAT_COL[seat])`. 수풀 pad 는 어두운 지형 위라 흰 키라인 필요. 박스 2개, A 에 `_parkClaimRing(..., SEAT_COL[1], 0)`.

**C8 오프너** — 시연 첫 박자에 `{k:'notice', seat:1}`, 다음 박자에 A 의 찜 링. y46 과 문법 동일.

**C9 완료 정의**
- **새 게이트 `PUSH-DEMO-FORK-FINGERPRINT`** — xs·y23·y58 시연 셀 지문 델타 0 (§3.1). `CROSS-DEMO-SEAM` 은 눈이 멀어 이 일을 못 한다.
- `PUSH-ESCAPABLE` — 2박스 판에서 재실행, dead == 0. **base green 이므로 이 게이트는 진짜 델타를 낸다.**
- `PARK-FIVE-FORCED` y50 행 — 보드 확정 후 `tools/forced-read-prove.mjs` 로 전수 재유도(§3.4).
- `PARK_ALLEY_SHIPPABLE` 은 **플레이 다리** 핀이라 안 움직여야 정상. 움직이면 포크가 샌 것.
- 6인격 × 시드 1..8 완주표 + 세 쌍 posed 수.

## 10. 순서와 병렬

**A → (B ∥ C).** A 는 완전 독립(≤20줄)이라 파이프라인 확인용으로 먼저 간다. B 와 C 는 파일 영역이 안 겹치지만 같은 앵커(`campaign.js` 로스터, `engine.test.js` 게이트 목록)에 붙는다 — git merge 가 끼워넣기로 망가뜨리므로 **base-line splice** 로 합친다.

직전 3트랙 병렬(y50·y20·y58)은 충돌 0 으로 성립했고, 성립한 이유는 실측한 충돌 지도에서 겹치는 줄이 0 이었기 때문이다. 이번에도 **착수 전에 충돌 지도를 실측한다.**

## 11. 위험

| 위험 | 어디 | 완화 |
|---|---|---|
| **증인 실명** — `CROSS-DEMO-SEAM` 이 집합 단언에서 죽어 포크 누수를 못 본다 | Track C | 새 지문 핀 `PUSH-DEMO-FORK-FINGERPRINT` (§3.1) |
| **죽은 게이트에 항목 추가** — y26 때문에 y46 검증에 도달 못 함 | Track B | B0 선행 단계 (§3.2) |
| **판정 게이트가 대상 자신** — y46 이 `CAMP-CROSS-SWEEP` red 의 원인 | Track B | 착수 전후 sweep 값 둘 다 기록, 방향 미리 안 정함 (§3.3) |
| admission 거짓말 — 플래그 없는 셀로 통과시키고 플래그 있는 보드로 앉힘 | Track C C0 | 사후 stamp 금지, mint 로 전달 |
| G-N 장면 소실 — 분홍이 먼저 걸어 보석에 먼저 닿음 | Track B B4 | 선언만 뒤집고 행동은 2단계 유지 |
| 2-박스 결합장 폭발 | Track C C1 | 분리 회랑 불변식으로 두 독립 장으로 분해 |
| `test:fast` fail-fast 로 델타가 공허해짐 | 전 트랙 | 샤드 개별 실행, 판정은 (PASS 개수, 첫 FAIL 이름·메시지) |
| 샤드 재분할 — 파일 중간 삽입이 모든 샤드 구성원을 바꾼다 | 전 트랙 | 새 게이트는 파일 **끝**에 append, 확인은 `TEST_GREP` 직접 호출 |

## 12. 열린 질문

1. **분홍-수풀 pad 의 존재 이유를 화면이 설명하는가?** 그녀가 절대 못 가는 골이 자기 색으로 그려져 있다. 유혹의 대칭으로 읽히길 의도했지만 "왜 안 가지?" 로 읽힐 위험이 있다. 첫 캡처를 보고 판단 — 필요하면 도달 불가 표시(빗금)를 얹는다.
2. **`pairTurns: 1` 로 시작할지 `3` 으로 갈지.** `_parkDemoLegible` 은 여섯 인격 전부가 세 쌍을 각각 `need` 턴 이상 세우기를 요구한다. 1 로 재고 나서 올린다.
3. **A 박스가 "파랑에게 더 가깝다"를 시드 전부에서 보장하는가?** `_parkPushBuild` 의 랜덤 (`ym`,`xc`,`bx`,`flip`) 조합에서 불변이어야 한다. admission 후보 스윕이 걸러주지만 상수로 못 박는 편이 낫다.

## 13. 관련 문서

같은 날 확정된 독립 작업 둘과 한 계획으로 묶인다.

- `2026-08-05-park-tutorial-card-gates-design.md` — 튜토리얼 안내 카드 두 장을 중앙 게이트로
- `2026-08-05-boot-loading-gauge-design.md` — 부팅 12~16초를 24눈금 실측 게이지로

세 갈래는 파일이 겹치지만(`app.js`·`campaign.js`·`engine.test.js`) 함수 영역이 다르다. 통합 계획은 `docs/superpowers/plans/2026-08-05-tutorial-gates-and-boot-gauge.md` 를 확장한다.
