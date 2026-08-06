# 부팅 로딩 게이지 — 보드 상단의 실측 24눈금 바 설계

**날짜**: 2026-08-05
**대상**: `start()` (app.js), `parkCrossings`/`_beginParkRun` (campaign.js), 새 `#bootbar` (index.html/style.css)
**한 줄**: 부팅이 실제로 12~16초 멈추는데 화면은 아무 말도 안 한다. 그 멈춤을 24조각으로 쪼개고, 보드 상단 바가 조각 수를 센다.

> **묶인 작업**: 같은 날 확정된 `2026-08-05-park-tutorial-card-gates-design.md`(튜토리얼 카드), `2026-08-05-demo-legibility-y20-y46-y50-design.md`(y20·y46·y50 시연 가독성), `2026-08-05-y20-gem-pocket-design.md`(y20 보석 포켓)와 한 계획으로 묶인다 — `docs/superpowers/plans/2026-08-05-tutorial-gates-and-boot-gauge.md`.
>
> **시연 가독성 작업과의 접점 하나**: 그 작업의 Track C 는 `_parkCrossingDemoCell` 이 앉히는 y50 시연 셀을 바꾼다. 이 스펙의 스테퍼는 그 함수를 **호출만** 하고 결과를 해석하지 않으므로 서로 독립이다. 다만 두 작업이 같은 커밋 범위에 있으면 `parkCrossings` 결과 변화의 원인이 둘이 되므로, **Track C 는 스테퍼 도입(계획 Task 3) 이후에 착수**한다.

## 1. 측정 — 로딩은 실재하고, 한 곳에 몰려 있다

node에서 `C.createRun({ ...C.LIVE_OPTS, seed })` 를 잰 결과다.

| seed | 시간 |
|---|---|
| 12345 | 12,739 ms |
| 777 | 11,526 ms |
| 40001 | 11,545 ms |

`start()`는 최대 120회 시드 스캔을 돌리지만(app.js:12210), 세 시드 모두 **첫 후보가 곧바로 `_isOrderingCycle`을 만족**해 실제 반복은 1회다. 즉 부팅 비용 ≈ `createRun` 1회 ≈ 12초.

그 12초의 내역(seed 12345):

| 단계 | 시간 | 비중 |
|---|---|---|
| `createRun` 본체 (parkMode off) | 6 ms | ~0% |
| `makeParkBoard`(시연) + `parkPlayout` | 191 ms | 1.5% |
| `parkStart`(게임 보드) | 929 ms | 7% |
| `parkTasks(seed)` | 0 ms | 0% |
| **`parkCrossings(seed)`** | **16,294 ms** | **~92%** |

(합이 12초를 넘는 것은 측정 회차 간 JIT·GC 편차다. 비중의 결론은 안 흔들린다.)

`parkCrossings`는 `PARK_CROSSINGS.map(...)` — **23칸짜리 루프**다.

```
x4 x5 xp xs x7 y12 y14 y8 y10 y16 y56 y17 y55 y18 y20 y23 y24 y46 y50 y53 y52 y58 y59
```

게이지의 눈금은 새로 발명할 필요가 없다. **이미 23개가 거기 있다.**

## 2. 왜 "바를 그리는 일"이 아닌가

이 12초는 **단일 동기 호출**이다. 자바스크립트가 메인 스레드를 12초 쥐고 있는 동안 브라우저는 한 프레임도 못 그린다. 바를 지금 자리에 얹으면 0%에서 얼어붙은 채 12초 있다가 곧바로 사라진다 — 바가 없는 것보다 나쁘다.

따라서 이 작업의 본체는 **부팅을 쪼개는 것**이고, 바는 그 조각을 세는 눈이다.

시간 기반 CSS 애니메이션(컴포지터 스레드에서 도는 `transform`)은 메인 스레드가 막혀도 움직인다는 점에서 유혹적이지만, 그것은 칸 수가 아니라 시계를 본다. 느린 기기에선 100%에서 버티고 빠른 기기에선 중간에 끝난다. 이 저장소는 판독 화면에서 "모르는 것을 아는 척하지 않기 위해" ✓도 ✗도 안 붙이는 규칙을 이미 지키고 있다. 로딩 바만 예외일 이유가 없다. **실측으로 간다** (사용자 확정).

## 3. 눈금 24개

| 틱 | 무엇 |
|---|---|
| 1 | `createRun` (크로싱 제외) — 시연 보드 + 플레이 보드 + 태스크. 실측 ~1.1초 |
| 2~24 | `parkCrossings`의 23칸, 한 칸에 한 틱 |

23이 아니라 24인 이유: 크로싱을 미뤄도 `createRun`은 여전히 ~1.1초 걸린다. 그것을 틱 0으로 두면 바가 0/24에서 1.1초 멈춰 있는 것으로 보인다. 자기 틱을 주면 그 1.1초가 "첫 칸이 차는 중"이 된다.

## 4. 구현

### 4.1 campaign.js — 크로싱을 미루고, 한 칸씩 굴린다

**`createRun`에 opt-in 플래그 하나.** `config.deferCrossings`가 참이면 `_beginParkRun`이 `crossings: []`를 담고 돌아온다(필드는 존재하되 비어 있다 — `null`이 아니라 빈 배열이어야 소비처의 `.map`/`.find`가 안 터진다).

**⚠ `deferCrossings`를 `LIVE_OPTS`에 넣지 않는다.** `LIVE_OPTS`는 `agent_harness.js:232`와 `engine.test.js:14738·15395`가 공유한다. 거기 넣으면 헤드리스 프로브와 게이트가 크로싱 없는 런을 받는다. **`start()`의 두 호출 지점(app.js:12211, 12214)에서만 인라인으로 붙인다.**

**새 export `parkCrossingsStepper(seed)`** — 기존 `parkCrossings`의 몸통을 그대로 쓰되 한 칸씩 뱉는다.

```
parkCrossingsStepper(seed) → { total, done, step(), result }
  total  = PARK_CROSSINGS.length (23)
  step() = 다음 한 칸을 계산해 result 에 밀어 넣고 done 을 1 올린다. 남은 칸이 없으면 false.
  result = 지금까지 완성된 배열
```

`picks`(P13.1 sibling arch de-collision)는 **칸 사이에 이어지는 상태**다. 스테퍼는 이 객체를 자기 클로저에 들고 순서대로 굴려야 한다. 순서나 공유를 깨면 `avoidArchOf`가 다른 arch를 고르고 **보드가 달라진다** — 이것이 §4.4 게이트가 지키는 바로 그 불변이다.

`parkCrossings(seed)`는 그대로 남기고, 몸통을 스테퍼로 재구현한 뒤 `parkCrossings = seed => { const s = parkCrossingsStepper(seed); while (s.step()); return s.result; }` 로 만든다. 한 진실 원천, 두 표면.

### 4.2 app.js — `start()`를 프레임에 걸쳐 편다

```
start()
  ├ 상태 초기화 (지금 그대로)
  ├ bootGaugeShow(24)            바를 0/24로 그린다
  ├ rAF ──▶ 틱 1: createRun({...LIVE_OPTS, deferCrossings:true}) + 시드 스캔
  │           bootGaugeTick()
  ├ rAF ──▶ 틱 2..24: stepper.step() 한 칸 + bootGaugeTick()   (칸당 한 프레임)
  ├ run.park.crossings = stepper.result
  ├ bootGaugeHide()
  └ setHint / draw / after(400, parkBootRoute)      (지금 그대로)
```

한 프레임에 한 칸이므로 칸마다 브라우저가 그릴 틈을 얻는다. 총 벽시계 시간은 지금과 같거나 프레임 예약만큼 아주 약간 길다 — **빨라지는 작업이 아니라 보이게 하는 작업**이다.

시드 스캔 루프(최대 120회)는 틱 1 안에 그대로 둔다. 측정상 반복은 1회고, `deferCrossings` 아래 한 후보가 ~1.1초이므로 최악의 경우에도 스캔은 게이지 밖 정지가 아니라 틱 1이 길어지는 것으로 나타난다.

### 4.3 바 자체 — 보드 상단 DOM (index.html / style.css)

`#stage`는 `position:relative`이고 보드 캔버스 540×540과 정확히 겹친다. `#annot`·`#tutCards`가 이미 그 상자에 얹혀 있다. 바도 같은 층에 둔다 — 캔버스 배선이 필요 없고, 보드가 비어 있는 부팅 중에도 그려진다.

```
#bootbar        position:absolute; top:0; left:0; right:0; height:6px;
                background:rgba(255,255,255,.08); border-radius:3px 3px 0 0;
                display:none;   (.on 일 때 block)
#bootbar > i    display:block; height:100%; width:0;
                background:#2a6df4; border-radius:3px 0 0 0;
                transition:width .12s linear;
```

`width`를 `done/total × 100%`로 준다. 텍스트는 없다 — 게이지 자체가 읽힌다. `pointer-events:none`(부팅 중 클릭은 어차피 `!G.campaign` 분기가 `start()`로 삼킨다).

### 4.4 게이트 (`engine.test.js`)

**게이트 C — `CAMP-CROSSINGS-STEPPER-IDENTITY`**

스테퍼를 끝까지 굴린 결과가 기존 `parkCrossings(seed)`와 **완전히 같아야 한다**. `assert.deepStrictEqual`은 Node에서 `Set`/`Map`을 구조로 비교하므로 크로싱 셀이 들고 있는 `deep`/`wall` 같은 집합까지 그대로 잡힌다.

```
const ref  = C.parkCrossings(SEED);
const s    = C.parkCrossingsStepper(SEED);
while (s.step());
assert.strictEqual(s.total, ref.length);
assert.strictEqual(s.done,  ref.length);
assert.deepStrictEqual(s.result, ref);
```

`picks` 상태가 칸 사이에 안 이어지면 `avoidArchOf`를 쓰는 슬롯에서 이 단언이 깨진다 — 게이트가 노리는 실패다.

**게이트 D — `CAMP-DEFER-CROSSINGS-IS-OPT-IN`**

1. `C.LIVE_OPTS`에 `deferCrossings` 키가 **없다** (헤드리스 프로브·기존 게이트 오염 방지).
2. `createRun({...LIVE_OPTS, seed})` → `run.park.crossings.length === 23`.
3. `createRun({...LIVE_OPTS, seed, deferCrossings:true})` → `run.park.crossings.length === 0`이고, `park`의 나머지 필드(`persona`·`demo`·`game`·`tasks`)는 (1)과 **같다**.

**게이트 E — `BOOT-GAUGE-COUNTS-REAL-WORK`**

`start()` 소스에 `deferCrossings`와 스테퍼 구동이 있고, 게이지 총량이 상수 24가 아니라 `stepper.total + 1`에서 유도됨을 확인한다. 로스터가 23칸에서 24칸이 되는 날 바가 조용히 거짓말하지 않게. 실행 가능한 형태로: 게이지 총량을 내는 헬퍼(`_bootGaugeTotal(stepper)`)를 잘라 `{ total: 5 }`를 먹이면 `6`이 나와야 한다.

세 게이트 모두 **변경 전 HEAD에서 red 임을 먼저 확인**한 뒤 커밋한다.

## 5. 손대지 않는 것

- `parkCrossings(seed)`의 **결과**. 시그니처도 그대로 남는다(스테퍼 위의 얇은 껍질이 된다).
- `PARK_CROSSINGS` 로스터, 슬롯 순서, 시드 유도(`dSeed`/`pSeed`), 페르소나 스트림.
- `LIVE_OPTS`. 한 글자도.
- `agent_harness.js`, 모든 기존 게이트의 `createRun` 호출.
- 부팅 총 소요 시간. 이 작업은 12초를 줄이지 않는다 — 보이게 한다. (줄이는 것은 별건이다. §7 참고.)

## 6. 위험

**게이트 C가 샤드를 넘길 수 있다.** 참조 1회 + 스테퍼 1회 = 약 32초. 샤드 상한은 180초이고 현재 최장 샤드가 160.5초다. **게이트 C를 붙이기 전에 대상 샤드의 현재 벽시계를 먼저 재고**, 32초 여유가 있는 샤드에 넣는다. 어느 샤드에도 여유가 없으면 게이트 C는 자기 샤드를 가진다.

**fail-fast.** `npm run test:fast`는 샤드 하나가 죽으면 나머지를 kill한다. 판정은 샤드 개별 실행 + 이름·메시지 두 grain 델타로 한다. 총 개수 비교는 선재 red 31건 때문에 못 쓴다.

**빈 배열 소비처 — `||` 폴백이 안 걸린다.** `deferCrossings` 아래 잠깐 `crossings: []`인 런이 존재한다. 소비처는 네 곳이다.

| 위치 | 형태 | `[]`일 때 |
|---|---|---|
| `app.js:11339` `_pickerTiles` | `[...(G.campaign.park.crossings \|\| [])]` | 타일 0개 |
| `campaign.js:4600` | `pk.crossings \|\| parkCrossings(run.seed)` | **폴백 안 걸림** — 빈 배열은 truthy |
| `campaign.js:5051` | `run.park.crossings ? run.park.crossings : parkCrossings(run.seed)` | **폴백 안 걸림** — 같은 이유 |

뒤의 두 곳은 "없으면 다시 계산한다"는 뜻으로 쓰였는데, `[]`는 truthy라 그 뜻대로 안 움직인다. 이것이 이 저장소가 이미 아는 함정이다 — 레지스트리 표면 누락은 탐침 0회로 **조용히** 끝난다.

그렇다고 `null`을 담으면 안 된다. 그때는 폴백이 걸려 **숨은 16초 동기 재계산**이 그 자리에서 터진다. 게이지를 만들려다 게이지 뒤에 정지를 하나 더 심는 꼴이다.

따라서 `[]`를 유지하되, 창을 없애는 것으로 막는다: `start()`는 `after(400, parkBootRoute)`를 **크로싱 부착 뒤에** 걸고, 부착 전에는 `parkBootRoute`·`parkHubEnter`·`parkSessionBegin` 어느 것도 도달하지 못한다. 게이트 D에 이 창을 직접 재는 케이스를 붙인다: `deferCrossings` 런에서 `campaign.js:4600`/`:5051`의 두 함수를 부르면 **빈 결과가 나온다**는 것을 단언해, 이 사실이 우연이 아니라 기록된 성질이 되게 한다.

**`_beginParkRun` 필드 존재 규약.** 코드 주석이 "off-path 런은 필드가 *부재*여야 하고 present-but-null이면 안 된다"고 못 박고 있다(campaign.js:555~557). `deferCrossings`는 park 안에서만 사는 플래그이므로 그 규약과 무관하지만, 빈 배열이지 `null`이 아니어야 한다는 §4.1 규정은 이 문화에서 나온다.

## 7. 범위 밖 (기록만)

`parkCrossings`가 12초를 쓰는 것 자체가 정상인지는 이 설계가 묻지 않는다. 23칸 × 약 700ms이고, 칸마다 보드 생성 + 인콘그루언스 스윕이 돈다. 캐시(같은 시드면 같은 결과이므로 `localStorage`/`IndexedDB` 후보)나 지연 로딩(허브를 열 때 그 칸만)이 진짜 해법일 수 있다. 이 스펙은 **정직하게 보여 주는 것까지**만 한다. 캐시는 별도 건이다.

## 8. 완료 정의

1. 게이트 C·D·E가 HEAD에서 red, 변경 후 green.
2. 샤드 개별 실행에서 이름·메시지 두 grain 델타가 C·D·E 세 건뿐.
3. 실제 브라우저에서: 페이지를 열면 보드 상단에 파란 바가 즉시 보이고, **끊기지 않고** 24칸을 차오른 뒤 사라지며 어트랙트/튜토리얼로 넘어간다.
4. 게이지가 100%에 닿는 순간과 보드가 살아나는 순간의 간격이 400ms(기존 `after(400, parkBootRoute)`) 안이다 — 즉 바가 다 찬 뒤 숨은 정지가 없다.
