# 다음 세션 킥오프 프롬프트 — 4갈래 통합 구현

이 파일 **아래 `---` 사이의 블록 전체**를 복사해 새 세션 첫 메시지로 붙여넣으세요.

---

AgentnessArena 저장소에서 4갈래 통합 구현 계획을 실행합니다.

**계획**: `docs/superpowers/plans/2026-08-05-tutorial-gates-and-boot-gauge.md` (25 태스크, 6 단계)

**스펙 4건** (계획이 이 넷을 구현합니다):
- `docs/superpowers/specs/2026-08-05-park-tutorial-card-gates-design.md` — 튜토리얼 안내 카드 두 장을 화면 가운데 게이트로
- `docs/superpowers/specs/2026-08-05-boot-loading-gauge-design.md` — 부팅 12~16초 정지를 24눈금 실측 게이지로
- `docs/superpowers/specs/2026-08-05-demo-legibility-y20-y46-y50-design.md` — y20·y46·y50 **시연** 가독성 (3트랙)
- `docs/superpowers/specs/2026-08-05-y20-gem-pocket-design.md` — y20 **플레이** 판 보석 포켓

먼저 계획 문서를 읽고, `superpowers:subagent-driven-development` 스킬로 태스크별 실행하세요.

## 시작 전에 반드시 알아야 할 것

### 1. "전부 green"은 완료 기준이 아니다

이 저장소는 베이스라인에 선재 red 가 다수 있습니다(로스터 정리 미완). `npm run test:fast` 는 **fail-fast** 라 샤드 하나가 죽으면 나머지를 kill 합니다. 그래서 총 PASS 개수 비교는 공허합니다.

**판정은 항상 샤드별 (PASS 개수, 첫 FAIL 이름·메시지) 델타로 하세요.** 작업 시작 전에 베이스라인을 먼저 뜨십시오:

```bash
for k in $(seq 0 9); do TEST_STRIDE=10 TEST_OFFSET=$k node engine.test.js 2>&1 | grep '^FAIL:'; done | sort > /tmp/before.txt
wc -l /tmp/before.txt
```

이 `/tmp/before.txt` 를 Task 6·12·19·25 가 대조합니다.

### 2. 새 게이트는 파일 끝에 append 하고 `TEST_GREP` 으로 직접 확인한다

파일 **중간** 삽입은 stride 샤딩(`(idx-1)%STRIDE===OFFSET`)의 모든 샤드 구성원을 재분할해, 샤드별 PASS 증감을 특정 게이트에 귀속시킬 수 없게 만듭니다. 그리고 파일 끝 테스트는 앞 샤드가 먼저 죽으면 **영영 안 돌 수 있으니**, 스윕을 새 게이트의 증거로 쓰지 마세요.

### 3. 새 게이트는 변경 전에 red 여야 한다 (예외 둘)

먼저 쓰고, red 를 눈으로 확인하고, 그 다음 구현합니다. 처음부터 green 인 바는 아무것도 재지 않습니다.

**예외**: `PUSH-DEMO-FORK-FINGERPRINT`(Task 7)와 `Y20-SEED-BOARD-FROZEN`(Task 21)은 **요구가 아니라 사진**이라 base 에서 green 이 정상입니다. 대신 지문 한 글자를 일부러 바꿔 red 가 나는지 확인해 이빨을 증명하고 되돌리세요.

### 4. `app.js` 는 단일 `<script>` 묶음이다

문법 오류 하나가 전 상호작용을 죽입니다. `app.js` 를 건드린 태스크 끝마다:

```bash
node -e "new Function(require('fs').readFileSync('app.js','utf8'))" && echo "app.js parses"
```

### 5. derive-never-assert

승격 플래그(`ship: true`, `PARK_BOMB_SHIPPABLE` 등)는 측정 결과에 맞춰 손대지 않습니다. 떨어지면 **사실을 그대로 보고**하세요. 특히 y46(Task 12)과 y20 시드 보드(Task 21)에서 그렇습니다.

## 단계 지도와 선행 관계

| Phase | 태스크 | 무엇 | 선행 | 독립? |
|---|---|---|---|---|
| 1 | 1–2 | 튜토리얼 카드 게이트 | — | ✔ |
| 2 | 3–6 | 부팅 로딩 게이지 | — | ✔ |
| 3 | 7–9 | 증인 복구 + y20 **시연** 간격 | — | ✔ |
| 4 | 10–12 | y46 찜 오프너 | Task 8 | |
| 5 | 13–19 | y50 색 소유 소코반 | Task 5·7·**13** | |
| 6 | 20–25 | y20 **플레이** 보석 포켓 | **Task 20** | ✔ |

Phase 1·2·3·6 은 서로 독립이라 병렬 가능합니다. Phase 4·5 는 같은 앵커(`campaign.js` 로스터, `engine.test.js` 끝)에 붙으므로 **git merge 가 아니라 base-line splice** 로 합치세요 — merge 는 같은 앵커에 붙는 모듈을 끼워넣기로 망가뜨립니다.

**y20 이 Phase 3 과 6 양쪽에 나오지만 다른 다리입니다.** Task 9 는 y20 **시연**(`app.js` notice dwell), Phase 6 은 y20 **플레이**(`_parkBombGuidedStage`). 로스터 줄은 어느 쪽도 안 고치고, 유일한 접점은 `tutorial/index.html` 이며 행이 다릅니다.

## 두 개의 STOP — 여기서 멈추고 사용자에게 보고

**STOP 1 — Task 13 (분리 회랑 불변식).** Phase 5 전체의 성능 논증이 "두 박스가 서로 도달 못 하는 회랑에 있다"에 얹혀 있는데, `curb` 는 둘레 링만 막고 내부는 하나로 뚫려 있어 그 회랑의 존재가 **확인된 적이 없습니다**. 프로브가 반증하면(전 후보 단일 성분) 결합장이 `144³ ≈ 2.98M` 로 폭발해 Phase 5 는 실행 불가입니다. 두 선택지(`curb` 에 분리 열 추가 / 2박스 포기) 모두 사용자 결정이 필요합니다.

**STOP 2 — Task 20 (오라클 반증).** y20 가이드 판은 지금 6인격 전부 160턴 내내 한 걸음도 안 걷습니다. 처방 후에도 `nonStay` 가 전부 0 이면 Phase 6 을 §1·§2(Task 22·23, 맵·몸 제거)만으로 축소하고 "쌍 복구 실패"를 사실대로 보고하세요. `Y20-PAIR-POSES`(Task 25 Step 5)는 **작성하지 않습니다** — 공허하게 green 인 바를 남기지 않습니다.

## 이미 실측해 둔 값 (다시 잴 필요 없음, 다르면 base 가 움직인 것)

**부팅 비용** — `createRun` 1회 ≈ 12.7초(seed 12345). 내역: `parkCrossings` 16.3초(**92%**) · `parkStart` 929ms · `parkPlayout` 191ms · `parkTasks` 0ms · `createRun` 본체(parkMode off) 6ms. `PARK_CROSSINGS` 는 23칸.

**크로싱 칸 비용** — 410ms ~ 5,761ms (14배). 상위: y56 5,761 · y52 5,754 · y16 5,439 · y53 4,689. **`avoidArchOf` 를 쓰는 슬롯은 `x7` 하나이고 그것이 `x4` 를 읽습니다** — 스테퍼의 `picks` 체이닝이 지켜야 할 유일한 순서 제약입니다.

**y20 가이드 판 오라클** — 6인격 전부 `turns 160, nonStay 0, dest 0, awards 0, reason cap`. 같은 함수를 `guidedBomb` 없이 부르면 persona 0 이 `31턴 complete, awards 3`.

**y20 시드 보드 지문** (Task 21 게이트 재료):
```
seed 3  → 1c933f91edb9c863
seed 7  → cce44f31142deef8
seed 11 → b97277d8674642b2
PARK_BOMB_SHIPPABLE = true
```

**base 게이트 상태**:
- green: `PUSH-ESCAPABLE`, `CROSS-LEGIBLE-DEMO`, `Y20-SLEEPER-BLOCKS`, `Y20-GUIDED-STAGE`, `Y20-STEEL-VS-WOOD`, `Y20-GUIDED-APP`, `Y20-GUIDED-COMPLETES`
- red: `CROSS-DEMO-SEAM`(슬롯 집합 드리프트), `Y20/Y26-DEMO-SHARED-CLAIM`(사라진 y26), `PARK-FIVE-FORCED`(등록부 불일치), `CAMP-CROSS-SWEEP`(y46 sweep -1)

## 권장 시작점

Phase 1 → 2 순으로 가면 게이트 다섯이 붙고 브라우저 확인(Task 6)까지 한 묶음이 끝나, 파이프라인이 검증됩니다. 그 뒤 Phase 3·6 을 병렬로 돌리고, Phase 4·5 는 각각의 STOP 을 지나서 진행하세요.

보고는 한국어(존댓말)로, 기술 식별자는 원어 그대로 부탁합니다.

---
