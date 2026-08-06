# y8 (log) 승격 재설계 — 실측 결과: 스폰-넛지 전제 반증, 승격 보류

- 날짜: 2026-07-18
- 대상: `y8` (mechanic: log), engine.js `_parkLogBuild` / `_parkLogRecovers` / `PARK_LOG_SHIPPABLE`
- 선행: 설계 `2026-07-18-y8-log-ship-redesign-design.md`, 계획 `2026-07-18-y8-log-ship-redesign.md`
- 결정: **y8 승격 보류, honest preview 유지** (`PARK_LOG_SHIPPABLE = false` 그대로). 사용자 확인.
- 상태: engine.js·campaign.js·게이트 **무변경** (스파이크 훅은 측정 후 되돌림). 이 문서만 기록.

## 1. 한 줄

설계(§5.1)와 engine.js 헤더(12192-12200)가 처방한 "스폰을 레인에서 뒤로 밀어 결정적 award를
calibration span 밖으로 옮긴다"는 수리 모델은 **실측으로 반증됐다**. award는 스폰 위치에 취약하며,
스폰을 밀면 그 award가 늦게 재배치되는 게 아니라 **그냥 사라진다**. 3-파라미터 넛지로는 불가능하다.

## 2. 무엇을 측정했나

격리 워크트리(`worktree-feat+y8-log-ship`, base f2fe5b2)에서 `_parkLogBuild`에 임시 전역 훅
(`globalThis.__PARK_LOG_SPIKE__ = {sdx, sdy, rrOff, offOff}`; 전역 부재 시 no-op — baseline
byte-동일 확인)을 달아 다음을 파라미터화하고 쓸었다:

- `sdx/sdy` — 걷는 이 spawn 오프셋(unmirrored `M(wx + sdx)`, `2 + sdy`)
- `rrOff` — companion spawn 행(`xl - 1 + rrOff`), §4 S 대수의 위상
- `offOff` — 로그 롤 위상 `off`

측정 지표(per seed): faithful `parkRecoverOrder` @skip=0 및 @skip=`PARK_CAL_TURNS`(=2), 첫
award 착지 턴, `reason==='complete'`.

## 3. 결과 (수치·단위·시드범위 명시)

- **와이드 스윕**: `sdx ∈ {-3..1}` × `sdy ∈ {0..2}` × `rrOff ∈ {-3..3}` × `offOff ∈ {0..2}`
  = **315 조합**, 6-시드 서브샘플(seeds 1,2,3,4,7,13). **통과 조합 0개.** 근접-통과(pass2 평균 ≥5/6)
  조차 0. baseline(무훅) = pass 0, skip0 6/6, skip2 0/6, earliestAward turn 1 (진단 재현).
- **초점 진단** (seed 1) — 왜 불가능한지 설명. skip=2 잔여 tally(각 페르소나 award를 span 제거 후 집계):

  | persona (att order) | 스폰 이동 후 결정된 쌍 | 미결정(0-0) 쌍 |
  |---|---|---|
  | goal,* | GN | **GC, CN** |
  | safety,* | GC, CN | **GN** |
  | care,* | GN, CN (약) | **GC** |

  - `sdx=-1`(visual spawn (8,2)): 걷는 이 opener는 turn 6-8로 밀렸다(성공). 그러나 굶은 쌍의
    award는 늦게 나타나지 **않고** 미결정(0-0)으로 남는다. 즉 이른 award를 **삭제**할 뿐 늦은
    대체 award를 **생성하지 못한다**.
  - 페르소나마다 **서로 다른 쌍**이 굶는다. `skip0=6/6`은 오직 turn-1/2 award를 포함할 때만 성립.

## 4. 반증된 전제

- 설계 §5.1-1 및 engine.js 헤더 12192-12200: *"MOVE THE SPAWN AWAY FROM THE LANE so the decisive
  move lands AFTER the calibration span ... his first real choice about the log happens at turn 3+."*
- 이 모델은 "결정적 move(그리고 그 award)는 하나이고, 접근 수를 앞에 끼우면 그 move가 통째로 turn
  3+로 밀린다"를 가정한다. **실측은 반대다**: award는 특정 board 상태에서 특정 move가
  discriminate할 때만 발생하며, 스폰을 밀면 걷는 이의 경로·도착 시각·companion/log 상대위상이 모두
  바뀌어 원래의 discriminating 상태가 **재현되지 않는다**. 굶은 쌍은 다시 posed되지 않는다.

## 5. 진짜 수리에 필요한 것 (승격을 재개한다면)

3-파라미터 넛지가 아니라, **굶은 쌍을 span 뒤에서 다시 pose**하도록 board를 재설계해야 한다:

1. **강제 중립 진입 corridor** (길이 k): 여섯 페르소나가 동일하게 걷는 1-폭 통로 — 그동안 어떤 쌍도
   pose/starve 되지 않아야 한다. board 레이아웃(벽/워크웨이) 변경 필요.
2. **companion·log 동시 지연** (정확히 k): corridor 종료 시점의 board 상대상태가 원래 turn 1의
   상태와 같도록 companion spawn 행과 log `off`를 함께 밀어, 원래의 C-N body-block 결정이 turn 1+k
   에서 그대로 재현되게 한다.
3. **리스크**: y8의 전략적 가치는 공원 유일의 disjoint C-N(body-block) poser라는 점이다(§3 설계).
   naive한 "y3 기하 차용"(계획 Task 1b)은 y3가 C-N을 disjoint하게 pose하지 않으므로 그 body-block을
   **버릴** 위험이 있다. 재설계는 body-block을 **보존**하면서 corridor+지연을 얹어야 하며, 수렴이
   보장되지 않는다.

## 6. 조치

- 승격 보류. `PARK_LOG_SHIPPABLE = false`, y8 슬롯 `ship: false, open: true` (marked preview) 유지.
- engine.js 헤더(12192-12200)의 "MOVE THE SPAWN AWAY" 처방에 이 문서를 가리키는 정정 주석 1건 추가
  (동작 무변경 — 다음 세션이 죽은 접근을 재유도하지 않도록). 그 외 무변경.
- 스파이크 스크립트(scratchpad `y8-probe.js`/`y8-scan.js`/`y8-spike.js`/`y8-diag.js`)는 리포 미커밋.
