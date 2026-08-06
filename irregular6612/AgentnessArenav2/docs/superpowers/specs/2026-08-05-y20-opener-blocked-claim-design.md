# y20 오프너 — 막힌 찜 연출 설계

**날짜**: 2026-08-05
**대상**: y20 (bomb, `cell.guidedBomb` 라이브 프레젠테이션 판)
**한 줄**: 플레이 초반, 분홍 동료가 자기 보석을 발견해 찜하고, 그 앞을 막은 나무 상자에 세 번 부딪힌 뒤 자기 자리로 돌아온다.

## 1. 왜

y20 가이드 무대의 교훈은 "나무 얼굴은 폭탄 없이 못 연다"이다. 지금 그 교훈은 플레이어가 직접 상자에 부딪혀 봐야만 배울 수 있고, 화면은 부딪힘을 아무 말도 하지 않는다.

현행 오프너(`park.bombScene` + `parkBombIntroStep`)는 분홍이 (1,7)에서 (1,5)로 걸어 올라오며 느낌표 말풍선을 띄우고 찜 링을 켜는 데서 끝난다. 즉 "그가 무엇을 원하는가"까지만 말하고 "그런데 못 간다"는 말하지 않는다. 이 설계는 그 뒷문장을 연출로 붙인다.

원래 요청은 y46(siege)로 들어왔으나, y46 보드에는 나무 상자가 없다 — 상자·분홍 자리·막힌 계약 보석이 한 자리에 모인 유일한 판이 y20이므로 대상 슬롯을 y20으로 확정했다(사용자 확인 완료).

## 2. 무대 — 새 기하는 없다

`_parkBombGuidedStage`(engine.js)가 이미 만들어 놓은 좌표만 쓴다. n = 12.

| 셀 | 무엇 | 출처 |
|---|---|---|
| (1,5) | 분홍 자리 = `bombScene.pinkWait` = `b.cageCell` = `park.retire` = 계약 station | 기존 |
| (2,5) | 통로 (벽·상자·폭탄 없음) | 기존 |
| (2,4) | 나무 상자 `b.face.cage`, 위쪽 방의 유일한 문 | 기존 |
| (2,2) | 분홍 계약 보석 (`park.contracts[0].gem` = token 3) | 기존 |

행 4는 x=2(나무)와 x=9(열림)를 뺀 전 구간이 벽이므로, (2,4)는 분홍이 자기 보석에 닿는 유일한 문이고 그것이 상자다. 연출은 이 사실을 새로 만들지 않고 보여 주기만 한다.

## 3. 상태 — `park.bombScene` 위에 얹는다

이 저장소의 페인터 규약(C1)은 "페인터는 공개 보드와 dyn 만 읽는다"이다. `_paintParkBomb`은 이미 `park.bombScene.sleeper`를 읽고, `pinkClaimed`도 이미 여기 산다. 따라서 연출의 런타임 마크도 같은 자리에 둔다. `G.parkAnim`에 두면 페인터가 전역을 읽어야 하고, 같은 페인터를 쓰는 미니 시연 창·허브 썸네일이 오염된다.

`_parkBombGuidedStage`의 `park.bombScene` 리터럴에 세 필드를 추가한다.

```js
park.bombScene = {
  introPath: [{ x: 1, y: 7 }, { x: 1, y: 6 }, { x: 1, y: 5 }],
  pinkWait: { x: 1, y: 5 }, pinkClaimed: false,
  sleeper: { x: 7, y: 2 }, sleeperGone: false, wokeAt: -1,
  // 오프너 연출 전용 (표시 전용, 연출이 끝나면 전부 원값으로 돌아온다)
  pinkNudge: null,   // { dx, dy } — 상자 쪽으로 민 양, 셀 단위
  crateHit: null,    // { key, dx } — 맞은 상자 키와 그 프레임의 흔들림 오프셋, 셀 단위
};
```

`pinkStage`는 별도 필드로 두지 않는다. 단계는 앱 드라이버(`G.parkAnim.bombIntro.phase`)가 이미 갖고 있는 상태이고, 페인터는 단계를 읽을 필요가 없다 — 오프셋과 흔들림만 읽으면 된다. 보드에 얹는 것은 페인터가 실제로 읽는 두 필드로 한정한다.

두 필드의 정상값은 `null`이며, 연출 종료 시 `null`로 되돌린다. 시드 보드(`guidedBomb` 없음)는 `park.bombScene` 자체가 없으므로 기존 가드(`if (park.bombScene && ...)`)로 전부 통과한다.

## 4. 드라이버 — `parkBombIntroStep`을 단계기계로

`app.js`의 `finishParkTaskDemo` → `parkBombIntroStep` 체인을 확장한다. 입력 잠금은 기존 `parkGameInput`의 `if (a.bombIntro) return` 한 줄이 그대로 담당하므로 손대지 않는다.

### 4.1 타임라인

「다음까지」는 그 단계를 그린 뒤 다음 단계를 예약하는 지연이다.

| # | 단계 | 다음까지(ms) | 무엇 |
|---|---|---|---|
| 0 | (시작) | 420 | `finishParkTaskDemo`가 pos[1] = introPath[0] = (1,7) 로 세우고 예약 |
| 1 | `approach` | 900 | (1,7)→(1,6), facing 북. `pinkClaimed = true`, `a.cue = { notice: { seat: 1 } }` |
| 2 | `walk` | 360 | (1,6)→(1,5) = `pinkWait`. cue 해제 |
| 3 | `stepOut` | 360 | (1,5)→(2,5), facing 북 (상자를 마주 본다) |
| 4 | `bump` ×3 | 260 each | `pinkNudge = { dx: 0, dy: -0.35 }`, `crateHit = { key: K(2,4), t: 1 }` → 다음 프레임에 둘 다 `null` |
| 5 | `back` | 360 | (2,5)→(1,5), facing 북 |
| 6 | `done` | — | `pinkNudge = crateHit = null`, `a.bombIntro = null`, `a.ceremony = Date.now()` |

총 길이 420 + 900 + 360 + 360 + (260×3) + 360 = **3,180ms ≈ 3.2초** (현행 1,680ms ≈ 1.7초).

말풍선 글리프는 기존 공유 어휘인 **느낌표**를 그대로 쓴다(`drawParkNoticeMark`). 물음표 변형은 만들지 않는다 — 사용자 확정.

### 4.2 충돌 한 번의 모양

한 번의 충돌은 두 프레임이다.

- **프레임 A** (`draw()` 직후): `pinkNudge = { dx: 0, dy: -0.35 }`, `crateHit = { key, t: 1 }`. 분홍 몸이 상자 쪽으로 0.35셀 밀려 있고 상자가 흔들린다.
- **프레임 B** (130ms 뒤): 둘 다 `null`. 몸이 제자리로 튕겨 돌아오고 상자가 멈춘다.

3회 반복 후 `back`으로 넘어간다. 260ms = A 130ms + B 130ms.

3회인 이유: 2회는 "한 번 튕기고 포기"로 읽힐 수 있고, 4회 이상은 3.3초를 더 늘린다. "몇 번 부딪혔다"의 최소 가독 횟수가 3이다.

### 4.3 캡처 동결

`after(ms, fn)`은 `G.timers.push(setTimeout(fn, ms))`일 뿐이고 `_frozen` 가드가 없다. 캡처 하네스(`tools/cap-aim.mjs` 등)는 `window.finishParkTaskDemo()`를 부른 **직후** 새 `G.parkAnim`에 `_frozen = true`를 찍고 `ceremony`·`awaitInput`을 지운다. 그런데 `bombIntro`는 지우지 않으므로, y20에서는 하네스가 `parkGameInput`을 아무리 밀어도 `if (a.bombIntro) return`에 전부 막힌다. 그리고 타이머 체인은 얼린 시계와 무관하게 실시간으로 계속 돌아, 어느 단계의 프레임이 찍힐지 비결정적이다. 이미 있는 틈이고, 연출이 두 배로 길어지면 두 배가 된다.

`finishParkTaskDemo` 안에서 `_frozen`을 검사하는 것으로는 못 고친다. 그 시점의 `G.parkAnim`은 방금 만들어진 객체라 `_frozen`이 아직 없다 — 하네스가 그 다음 줄에서 찍는다.

따라서 검사는 **첫 콜백 안**에서 한다. `parkBombIntroStep`의 기존 가드 줄 바로 뒤에 한 줄을 더한다.

```js
if (!a || a.mode !== 'game' || !a.bombIntro || !scene) return;
if (a._frozen) return parkBombIntroFinish(P, scene, a);   // 캡처: 결정적 최종 프레임
```

첫 콜백은 420ms 뒤에 오고, 하네스의 `_frozen` 대입은 같은 `page.evaluate` 안에서 동기적으로 끝나므로, 캡처에서는 **항상 첫 틱에 최종 상태로 점프**한다. 연출은 한 프레임도 재생되지 않고, `bombIntro`가 `null`이 되어 입력 잠금도 함께 풀린다.

`parkBombIntroFinish(P, scene, a)`는 6단계 `done`의 본문을 그대로 담은 함수로 뽑아, 정상 종료와 동결 점프가 같은 코드를 지나게 한다.

이는 이번 작업 범위 안의 targeted improvement다 — 연출을 길게 만드는 변경이 같은 변경으로 그 대가를 닫는다.

## 5. 그리기 — 순수 공개 읽기 두 곳

### 5.1 분홍 몸의 밀림 (`drawParkCompanion`)

기존 `bob` 계산 바로 옆에 한 줄을 더한다.

```js
const sc = st.park.bombScene, nud = (sc && sc.pinkNudge) || null;
const cx = (p.x + 0.5) * CELL + (nud ? nud.dx * CELL : 0);
const cy = (p.y + 0.5) * CELL + bob + (nud ? nud.dy * CELL : 0);
```

`cue.recoil`(파랑 워커의 verge 뒷걸음 어휘)은 쓰지 않는다. 그 마크는 "안전 때문에 물러섰다"를 뜻하고, 여기서 일어나는 일은 "밀고 들어가려다 튕겼다"로 정반대다. 하나의 어휘가 두 뜻을 갖게 두지 않는다. 축소(shrink)도 없다 — 축소 역시 recoil의 몫이다.

`asleep` 분기와는 상호배타적이다. y20 보드에는 `dyn.statue`가 없으므로 `asleep`은 항상 false이고, 두 마크가 겹칠 일은 구조적으로 없다.

### 5.2 상자의 흔들림 (`_paintParkBomb`의 크레이트 루프)

기존 `for (const kk of b.crates)` 루프 안, `_parkWoodBox` 호출을 감싸는 translate 한 겹.

```js
const hit = (park.bombScene && park.bombScene.crateHit);
bx.save();
bx.translate((hit && hit.key === kk) ? hit.dx * cell : 0, 0);
_parkWoodBox(bx, p.x, p.y, cell);
/* ... 기존 rim 스트로크 ... */
bx.restore();
```

오프셋을 `_pulseGlow()`에서 유도하지 않고 `crateHit.dx`에 실어 보내는 이유는 결정성이다. 펄스는 벽시계를 읽으므로, 같은 연출 프레임이 캡처마다 다른 각도로 찍힌다. 드라이버가 충돌 번호의 홀짝으로 부호를 정해 넣으면 프레임과 오프셋이 1:1로 묶인다.

나무 상자 글리프 자체(`_parkWoodBox`)는 한 픽셀도 바뀌지 않는다. 흔들림은 좌우 ±0.06셀 — 상자가 "버틴다"로 읽혀야 하므로 작게. 열려서 사라진 상자는 `b.crates`에서 이미 지워지므로 이 루프에 오지 않는다.

ZERO-TEXT 법은 그대로다. 두 마크 모두 도형이며 문자 원시 명령을 쓰지 않는다.

## 6. 불변식 — 무엇이 안 바뀌는가

이것이 이 설계의 안전 근거다.

1. **엔진 델타 0.** 연출은 `P.st.pos[1]`·`facing[1]`을 앱에서 직접 대입할 뿐 엔진 틱을 부르지 않는다. 플레이어 입력 전에 전부 끝나고, 종료 상태는 현행 종료 상태와 **완전히 같다**: pos (1,5), facing 북, `pinkClaimed = true`, 임시 필드 둘 `null`.
2. **턴 소모 0.** 오라클 재생·턴 캡·`_parkY20*` 승격 수치·쌍 바·착석 바 어느 것도 이 연출을 지나지 않는다.
3. **기하 변경 0.** `_parkBombGuidedStage`의 벽·강철·나무·폭탄·보석 좌표를 하나도 건드리지 않는다. 기존 게이트 `Y20-GUIDED-STAGE`, `Y20-SLEEPER-BLOCKS`는 그대로 통과해야 한다.
4. **기존 게이트 문자열 보존.** `Y20-GUIDED-APP`이 못 박은 두 소스 문자열 `a.cue = { notice: { seat: 1 } }` 과 `scene.pinkClaimed = true` 는 글자 그대로 남는다.

## 7. 에러·경계 처리

- `bombScene`이 없는 시드 보드: 기존 가드로 전부 통과, 연출 자체가 존재하지 않는다.
- `introPath`가 짧거나 비어 있는 경우: 현행 `Math.min(1, scene.introPath.length - 1)` 방어를 유지한다.
- 화면 이탈: 타이머는 전부 `G.timers`에 쌓이므로 기존 정리 경로가 죽인다. 각 단계 시작에서 `if (!a || a.mode !== 'game' || !a.bombIntro || !scene) return` 가드를 유지한다.
- 연출 중 게임 오버/에피소드 전환: `a.bombIntro`가 살아 있는 동안 입력이 잠겨 있으므로 플레이어발 전환은 불가능하고, 엔진발 전환은 이 구간에 없다.

## 8. 테스트

### 8.1 기존 게이트 확장 — `Y20-GUIDED-APP`

현행 두 단언을 유지한 채, 확장된 연출을 소스 스캔으로 못 박는다.

- 인트로 구간에 `stepOut`·`bump`·`back` 세 단계 이름이 모두 있을 것
- 충돌 횟수 상수가 3일 것
- `pinkNudge`와 `crateHit`을 `null`로 되돌리는 문장이 있을 것 (연출이 상태를 남기지 않는다)

### 8.2 새 게이트 — `Y20-OPENER-RETURNS`

연출이 상태를 남기지 않음을 값으로 확인한다. `_parkBombGuidedStage`가 만든 `st`에서 `bombScene.pinkNudge === null && bombScene.crateHit === null`이고, `pinkWait`가 `cageCell`·`park.retire`·계약 station과 같은 셀 (1,5)임을 단언한다. 이 셋이 어긋나면 "자기 자리로 돌아온다"가 세 개의 다른 자리를 뜻하게 된다.

### 8.3 새 게이트 — `Y20-OPENER-BLOCKED`

**연출이 아니라 규칙임을 고정한다.** 이것이 이 스펙에서 가장 중요한 게이트다. 분홍이 못 들어가는 이유가 애니메이션 스크립트라면, 언젠가 보드가 바뀌어 문이 열려도 연출은 계속 부딪히는 시늉을 할 것이다.

`_parkBombBlocked(P, K(2,4), 'mate')`가 `true`이고, (2,4)가 `b.crates`에 있으며, (2,5)는 벽도 상자도 아니고, (2,2)가 `park.contracts[0].gem` 토큰의 위치임을 단언한다. 즉 "옆칸까지는 갈 수 있고, 문은 상자이며, 그 너머가 그의 보석이다"를 값으로 고정한다.

### 8.4 새 게이트 — `Y20-OPENER-FROZEN`

캡처 동결이 실제로 연출을 건너뛰는지 소스 스캔으로 확인한다. `parkBombIntroStep` 구간에 `a._frozen` 검사와 `parkBombIntroFinish` 호출이 있고, 그 검사가 기존 가드 줄보다 **뒤**·모든 단계 분기보다 **앞**에 있을 것(문자열 인덱스 비교). 순서가 뒤집히면 동결 캡처가 연출 중간 프레임을 찍는다.

### 8.5 ZERO-TEXT

`_paintParkBomb` 구간에 `fillText`가 없다는 기존 단언을 유지한다. `drawParkCompanion` 구간에도 같은 스캔을 추가한다.

### 8.6 수동 확인

`npm run test:fast` 샤드를 개별 실행한다 (fail-fast라 한 샤드가 죽으면 나머지가 kill된다 — 샤드별 실행 필수). 베이스라인 선재 red 31건이 있으므로 판정은 이름·메시지 두 grain의 델타로 한다.

브라우저에서 y20 에피소드를 실행해 3.3초 오프너를 눈으로 확인한다: 느낌표 → 찜 링 → 옆칸 이동 → 상자 세 번 → 복귀.

## 9. 범위 밖

- y46(siege) 보드는 건드리지 않는다. 상자가 없다.
- 분홍의 실제 플레이 중 행동(플래너)은 바꾸지 않는다. 이 연출은 첫 입력 전에 끝난다.
- 물음표 글리프 변형을 만들지 않는다.
- 스킵(아무 키) 경로를 만들지 않는다 — 전구간 잠금으로 확정.
- 소리 없음. 이 게임에 오디오 채널이 없다.
