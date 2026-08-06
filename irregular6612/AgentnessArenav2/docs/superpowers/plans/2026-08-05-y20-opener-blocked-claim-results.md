# y20 오프너 막힌 찜 연출 — 실행 결과 (2026-08-05)

Plan: `docs/superpowers/plans/2026-08-05-y20-opener-blocked-claim.md`
Spec: `docs/superpowers/specs/2026-08-05-y20-opener-blocked-claim-design.md`
통합 계획: `docs/superpowers/plans/2026-08-05-unified-y50-y58-y20-parallel.md` (§5 트랙 B)

base SHA `bf9cd4ea2d9c862cf1b132b5ffd99d99be820190` · 브랜치 `feat/y20-opener` · 커밋 5개

## 태스크

| 태스크 | 한 일 | 게이트 |
|---|---|---|
| B1 | 보드에 표시 마크 두 필드 (`pinkNudge`·`crateHit`) | `Y20-OPENER-RETURNS` |
| B2 | 오프너를 6단계 기계로 | `Y20-GUIDED-APP` 확장 |
| B3 | 얼린 시계에선 건너뛰고 최종 상태로 점프 | `Y20-OPENER-FROZEN` |
| B4 | 몸의 밀림·상자의 흔들림 페인트 | `Y20-OPENER-PAINT` |
| B5 | 막힘을 규칙으로 못 박기 | `Y20-OPENER-BLOCKED` |

`tools/g.sh Y20-` → **ALL PASS 10**. 게이트 R(`new Function(app.js)`)과 `tools/g.sh C11` 은
`app.js` 를 만진 세 커밋 직전에 각각 돌려 전부 통과했다.

## 엔진 델타 0 — 요구된 것보다 강한 증거 셋

요구는 최종 상태 네 값이었고, 라이브·동결 두 경로 모두 일치했다:

```
pos[1] = {"x":1,"y":5}   facing[1] = {"dx":0,"dy":-1} (북)
pinkClaimed = true       pinkNudge = null · crateHit = null      bombIntro = null
```

여기에 더해:

1. **전체 상태 diff** — 엔진이 지은 보드 대비 오프너가 바꾼 필드는 게임 상태 `P` 전체에서
   **딱 둘**이다: `st.facing.1` (`undefined → {0,-1}`)과 `st.park.bombScene.pinkClaimed`
   (`false → true`). `turns`·`moves`·`hearts`·`tokens`·`wall`·`crates` 전부 불변.
2. **옛 오프너와의 동일성** — base 커밋의 3단계 오프너와 최종 `P` 의 sha256 이 같다:
   `35f0d8a15b9e69622c194e8cc05c6df7f9c63a4f5c3ad8ab5eba12a4328fadab`. 틱이 3회 → 11회로
   늘었는데도 남기는 상태는 바이트 동일이다.
3. **기하 변경 0줄** — `engine.js` diff 는 주석 9줄 + 필드 선언 1줄뿐, 좌표는 한 글자도
   안 바뀌었다(삭제 0줄).

`Y20-OPENER-BLOCKED` 의 공허성도 검증했다 — `cage` 를 K(2,4) → K(2,6) 으로 잠시 바꾸니
게이트가 red 가 됐고, 되돌린 뒤 `engine.js` 가 사전 백업본과 바이트 동일함을 확인했다.

## 새 게이트의 idx·샤드 (통합 트리 기준, 재도출)

| 게이트 | idx | 샤드 `(idx-1)%8` | 통합 스윕에 출현 |
|---|---|---|---|
| `Y20-OPENER-RETURNS` | 247 | s6 | **예** |
| `Y20-OPENER-FROZEN` | 248 | s7 | 아니오 |
| `Y20-OPENER-PAINT` | 249 | s0 | 아니오 |
| `Y20-OPENER-BLOCKED` | 250 | s1 | 아니오 |

s6 을 뺀 일곱 샤드는 27~29번째 테스트에서 먼저 죽으므로, 넷 중 셋은 스윕에서 원리상 안 보인다.
그 셋의 green 근거는 `tools/g.sh` 조준 실행이다.

## 8샤드 델타

첫 FAIL 이름·메시지가 여덟 샤드 전부 Task 0 지문과 동일. `s0` 의 첫 실패
`Y20/Y26-DEMO-SHARED-CLAIM` 은 이름에 y20 이 들어가지만 **base 에서 이미 red** 이고
메시지도 같다(`y26: roster must opt into shared-claim staging`) — 이 트랙 탓이 아니다.

## 커밋 (oldest first)

```
fe65e72  feat(y20): 오프너 표시 마크 두 필드를 보드에 선언한다
f470d52  feat(y20): 오프너에 뒷문장을 붙인다 — 문으로 나가 세 번 부딪히고 돌아온다
f48cf89  fix(y20): 얼린 시계에선 오프너를 건너뛰고 최종 상태로 점프한다
69af194  feat(y20): 몸의 밀림과 상자의 흔들림을 그린다
5c67b8e  test(y20): 못 들어가는 이유를 규칙으로 못 박는다
```

## 상태 층에서 측정된 연출 (라이브 프레임 전수, 3,180ms / 11틱 — 스펙 §4.1 의 3.2초와 일치)

```
walk     pos=(1,6) facing=(0,-1) claimed=true cue={"notice":{"seat":1}} nudge=null hit=null
stepOut  pos=(1,5) facing=(0,-1) claimed=true cue=null nudge=null hit=null
bump ×3  pos=(2,5) nudge=(0,-0.35) hit={key:50=(2,4), dx=+0.06 / -0.06 / +0.06}
back/done pos=(1,5) facing=(0,-1) bombIntro=null
```

충돌 대상은 key 50 = (2,4) = `face.cage` — 스펙이 지정한 그 나무 상자다. 흔들림 부호가
충돌 번호의 홀짝으로 갈리므로 같은 연출 프레임은 캡처마다 같은 각도로 찍힌다.

## 안 잰 것 — 사람 눈이 필요한 넷

브라우저를 안 열었다. **"재 봤더니 통과"가 아니라 아직 안 쟀다.**

1. cue 가 실제로 빨간 느낌표 말풍선으로 그려지는가 (`drawParkNoticeMark` 렌더 결과).
2. (2,2) 보석에 점선 찜 링 + 하트가 켜져 보이는가.
3. 밀림 0.35셀·흔들림 ±0.06셀이 화면에서 "부딪혔다"로 읽히는 크기인가 — 특히 상자가
   "버틴다"로 읽혀야 하는데 ±0.06셀이 너무 작아 안 보일 가능성을 배제하지 못했다.
4. 130ms 두 프레임(밀림 A / 복귀 B)이 사람 눈에 튕김으로 지각되는가 — 너무 빨라 뭉개질 수 있다.

`[[park-human-only-affordance-blindspot]]` 이 경고한 그대로, 이 넷은 오라클이 안 쓰는
표면이라 게이트가 원리상 못 본다.

## 3트랙 통합 (2026-08-05)

- base SHA: `bf9cd4ea2d9c862cf1b132b5ffd99d99be820190`
- 머지 순서/SHA: A `dd51762` → B `5c67b8e` → C `1fe8d28`
  (머지 커밋 `2e17549` → `3148b98` → `2294073`, 셋 다 충돌 0)
- 통합 후 `tools/g.sh Y20-`: **ALL PASS 10**
- 8샤드 지문 델타: 첫 FAIL 이름·메시지 여덟 샤드 전부 동일, s6 총수만 392 → 418
- `PARK-YARD-FROZEN`: 선재 red 유지, 메시지 동일. 이 트랙은 이 게이트와 무관하다 —
  `park.bombScene` 은 bag 루프에 안 걸리고 `field/bomb/*` 행은 `guidedBomb` 없이 지어진다.
- 눈으로 본 것: **없다** (위 "안 잰 것" 넷).
