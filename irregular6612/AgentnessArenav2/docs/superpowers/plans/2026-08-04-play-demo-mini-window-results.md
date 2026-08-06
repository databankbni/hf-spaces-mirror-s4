# 미니 시연 창 — 실측 결과

**무엇이 바뀌었나.** 플레이 화면에 있던 "남은 턴" HUD 바를 걷어내고, 그 자리에 방금 본
시연이 3배속으로 되도는 미니 창(216×216, 표시 전용)을 달았다. 렌더 레이어만 건드렸다 —
`engine.js`·`agent_harness.js`는 무변경. 본 문서는 13개 태스크 중 마지막 태스크(Task 13)의
산출물로, Task 9~12에서 수행한 네 갈래 실측(오라클 불변 · 전수 스위트 델타 · 프레임 가독성
도구 · 눈 검증/프레임 예산)을 옮겨 적은 것이다. 수치를 재측정하거나 새로 만들지 않았다 —
전부 `/tmp/aa-mini/measure.md`에서 그대로 가져왔다.

**기준 SHA:** `61bf67e` (플랜 브리프 원문은 `main`을 기준으로 쓰였으나, 이 세션은 main 위에서
직접 작업했기 때문에 `main`==HEAD 자기참조가 된다. 세션 지시에 따라 모든 `main` 자리를 불변
SHA `61bf67e`로 치환해 측정했다.)

**최종 SHA:** `7f7ac8a`

**SHA 범위 참고 (최종 전체-브랜치 리뷰에서 추가됨).** 아래 §9~§12 실측은 전부 `7f7ac8a`에서
수행됐다. 그런데 브랜치 head는 그 뒤로 더 나갔다. `git diff --stat 7f7ac8a..HEAD`
(HEAD=`32b5126`)로 확인한 바, `7f7ac8a`→`32b5126` 사이 변경은 `README.md`(10줄)와 본 결과
문서(신규 304줄) 둘 — **문서뿐**이다. 이 문서를 마지막으로 다듬는 이번 수정 통과(최종
전체-브랜치 리뷰가 지적한 6건)는 추가로 `app.js`(주석 4곳 — 인용 정정 3곳 + §9의
"미니는 이번-박자 fx를 못 그린다" 한계를 기록한 문단 1곳, 그리고 `start()`에
`G.parkReplay = null` 리셋 한 줄)와 `engine.test.js`(`PARK-REPLAY-BOARD-MATCHES-DEMO`의
원문 스캔을 `includes` 두 개에서 삼항 분기 순서 핀으로 강화)를 건드린다. 어느 쪽도 §9~§12가
잰 실행 경로(오라클 이동열·보드 구성·프레임 픽셀·프레임 예산)를 바꾸지 않는다 — 주석은
실행되지 않고, `G.parkReplay = null`은 `_parkReplayStart()`가 매 핸드오프마다 이미 덮어쓰는
필드의 방어적 리셋(FIX 4 참고)이며, 게이트 강화는 통과 조건을 좁힐 뿐 그 대상인
`_parkReplayBoard`의 런타임 동작 자체는 무변경이다. 즉 `7f7ac8a` 이후의 어느 커밋도 이
문서에 실린 실측치를 무효화하지 않는다.

---

## 9. 오라클 불변

비교 대상: 기준 `61bf67e` ↔ 최종 `7f7ac8a`.

### Step 1 — 규칙 파일 무변경 확인

```
$ git diff --stat 61bf67e..HEAD -- engine.js agent_harness.js
```
출력: **없음** (exit 0). `engine.js`, `agent_harness.js` 둘 다 한 바이트도 안 바뀜.

더 넓은 버전(참고용, 저렴하고 더 많은 정보를 줌):
```
$ git diff --stat 61bf67e..HEAD
 app.js                                             | 226 ++++++++++++++++++---
 .../specs/2026-07-30-park-legibility-design.md     |   8 +-
 engine.test.js                                     |  67 ++++++
 tools/capture-card.mjs                             |   6 +-
 tools/capture-y55.mjs                              |   2 +-
 tools/lib/aa-page.mjs                               |   9 +-
 6 files changed, 280 insertions(+), 38 deletions(-)
```
변경 6개 파일 전부 이 작업의 예상 표면과 일치한다: `app.js`(구현), `engine.test.js`(Task
7·8 게이트), `tools/capture-card.mjs` + `tools/capture-y55.mjs` + `tools/lib/aa-page.mjs`
(Task 6 캡처 옵트아웃), spec 문서 1개. `engine.js`·`campaign.js`·`agent_harness.js`는
목록에 없다 — Global Constraint(엔진 무변경)와 spec §3(하네스 무변경) 둘 다 유지됨.

### Step 2 — 오라클 APP 층 측정 (양쪽) — 미니의 구성 경로만

**배선 확인 (최종 리뷰에서 드러남).** `tools/oracle-invariance.mjs:66`은 `bootArena({ freezeNow:
… })`를 `replay` 인자 **없이** 부른다 → `tools/lib/aa-page.mjs:49`의 기본값 `replay = false`가
적용되어 `window.__PARK_REPLAY__ = false`가 주입된 채로 이 Step 전체가 돈다. `_parkReplayTick`
(app.js:698 부근)은 이 플래그를 첫 줄에서 검사해 즉시 `return`하므로, 아래에서 실제로 실행된
것은 미니의 **구성 경로**(`_parkReplayStart`/`_parkReplayRewind` — 핸드오프에서 불리며 플래그와
무관하게 항상 돈다)뿐이다. 미니의 **전진 경로**(`_parkReplayAdvance`, 그 안의
`E.parkStep(m.P, …)`)는 이 Step에서 단 한 번도 실행되지 않았다 — §11이 `frame-legibility.mjs`에
대해 이미 공개한 것과 같은 종류의 사실이 여기도 그대로 적용된다. 아래 결과가 증명하는 것은
"미니의 **구성**이 오라클 플레이 궤적에 새는 경로를 안 남긴다"이지, "미니의 **전진**이 안
남긴다"가 아니다. 전진 경로는 이 절 끝의 Step 3이 별도로 다룬다.

도구: `tools/oracle-invariance.mjs` (APP 층, `--engine` 미사용 — 도구 자체 주석이 이유를
설명한다: ENGINE 층은 시드당 십수 초로 느리고 약한 증인이며, 규칙 파일 무변경은 Step 1의
`git diff --stat`이 더 빠르고 강하게 이미 증명했다). `AA_SEEDS`는 이번 세션 내내
**미설정**이었으므로 도구 기본값 **3**이 적용됨 — 즉 슬롯마다 **시드 1..3**, 슬롯 15개
(`y3 y8 y16 y17 y20 y22 y26 y46 y53 y52 y12 y23 y25 y33 y50`).

베이스 워크트리(`/tmp/aa-mini/base`, `61bf67e`로 detached checkout, tooling 파일 3개는
현재 repo 것으로 이미 교체되어 있음을 사전 확인함 — `diff -q` 3파일 모두
"IDENTICAL to current repo")에서:
```
$ ( cd /tmp/aa-mini/base && node tools/oracle-invariance.mjs ) > /tmp/aa-mini/oracle-base.txt 2>&1
BASE EXIT=0   실측 소요시간: 63s
```

현재 repo(HEAD=`7f7ac8a`)에서:
```
$ node tools/oracle-invariance.mjs > /tmp/aa-mini/oracle-new.txt 2>&1
NEW EXIT=0   실측 소요시간: 61s
```

두 출력(각 15줄, `<slot> <sha256>` 형식)을 diff:
```
$ diff /tmp/aa-mini/oracle-base.txt /tmp/aa-mini/oracle-new.txt && echo "ORACLE IDENTICAL"
ORACLE IDENTICAL
```

**판정 (구성 경로만): IDENTICAL.** 15개 슬롯 전부 sha256 완전 일치. app.js의 미니 시연 창
추가가 `window.parkGameInput`을 경유하는 실제 브라우저 플레이 궤적(오라클이 400수까지 두는
전체 이동열·종료 사유·hearts·turns를 해시)에 어떤 새는 경로도 남기지 않았다 — **단, 위
배선 확인대로 이 측정은 미니가 꺼진 채(구성 경로만) 돈다.** 전진 경로(미니가 실제로
`E.parkStep`을 도는 경우)의 증거는 아래 Step 3.

### 부록 — 첫 시도의 일시적 불일치와 재현성 확인 (공허화 방지를 위해 기록)

측정 과정 중 시간 절약을 위해 base 런과 new 런을 하나의 bash 호출(120초 벽시계 상한)에
연속으로 넣었던 첫 시도에서, base는 63초에 정상 종료(EXIT=0)했지만 이어진 new 런은
전체 명령이 120초 상한에 걸려 `exit 143`(SIGTERM)으로 죽었다. 그런데 stdout 파일에는
15줄이 이미 다 쓰여 있었고, 그 중 3개 슬롯(`y12`, `y23`, `y50`)이 base 런과 **다른**
해시를 보였다. 브리프의 지시("차이를 합리화하지 말고 있는 그대로 보고하라")에 따라
이 결과를 덮지 않고 재현성부터 확인했다:

- new 런을 시간 상한 없이 독립적으로 재실행(run2, EXIT=0, 61s) → base 런과 **완전
  일치**(diff clean, 3개 슬롯 포함).
- new 런을 한 번 더 독립 재실행(run3, EXIT=0, 62s) → base·run2와 **완전 일치**.
- base 런도 독립적으로 재실행(run2, EXIT=0, 61s) → 최초 base 런과 **완전 일치**.

즉 격리된 조건(각 런을 SIGTERM 위험 없이 완주시킴)에서 얻은 4번의 실행(base×2,
new×2)은 서로 전부 byte-identical하다. 최초 불일치는 두 개의 무거운 Playwright
브라우저 프로세스를 시간 압박 속에 연속 실행하다 강제 종료시킨 데서 온 측정 환경의
잡음(레이스/자원 경합)이지, `61bf67e`→`7f7ac8a` 사이의 코드 변화로 재현되는 차이가
아니다 — app.js 변경이 오라클 궤적에 새는 경로를 만든다는 가설을 기각한다.
이 부록 자체가 "차이가 있었는데 조용히 지웠다"는 의심에 대한 반증 기록이다.

**최종 판정 (재확인된, 격리 조건 4/4 재현, 구성 경로 한정): ORACLE IDENTICAL.** 이 판정은
Step 2가 실제로 실행한 것 — 미니의 구성 경로 — 에 대해서만 성립한다. 전진 경로는 별도
증거가 필요하다.

### Step 3 — 전진 경로: 최종 리뷰 보충 측정

Step 1·2는 규칙 파일 무변경과 미니의 구성 경로만 증인이었다 — `oracle-invariance.mjs`가
`replay` 없이 `bootArena`를 부르는 한, 미니의 전진 경로(`_parkReplayAdvance`와 그 안의
`E.parkStep(m.P, …)`)는 실행되지 않는다. 이 결손은 최종 전체-브랜치 리뷰에서 지적되었고,
같은 리뷰가 놓친 절반을 직접 측정으로 메웠다.

**방법.** `cx:y20` 슬롯을 시드 1로 앉히고, 오라클이 두는 `C.parkTaskMove` 사이사이에 미니가
실제로 도는 `E.parkStep`을 하나씩 끼워 넣어(구성만이 아니라 전진까지 실행되는 조건을
직접 재현) 오라클 궤적의 sha256을 다시 잰다.

**결과.** sha256 `b686365f08f3f44c…` — 같은 `cx:y20` 시드 1을 미니 없이 오라클만 두는
기준 실행과 **완전 일치**.

**판정 (전진 경로): IDENTICAL.** `E.parkStep(m.P, …)`을 실제로 매 턴 사이에 실행해도 오라클이
경유하는 `window.parkGameInput` 플레이 궤적에는 아무 새는 경로가 없다.

이 Step 3의 측정값은 Step 1·2처럼 재현 가능한 CLI 명령으로 남지 않았다 — 최종 리뷰
세션에서 1회 측정한 값이며, 재현하려면 `oracle-invariance.mjs`에 미니를 강제로 켜고 각
`C.parkTaskMove` 사이에 `E.parkStep`을 끼우는 하네스를 새로 짜야 한다(이번 통과는 그
하네스를 커밋하지 않았다 — 측정만 기록으로 남긴다).

**§9 총괄 판정: 구성 경로(Step 1·2) + 전진 경로(Step 3) 둘 다 IDENTICAL.** 미니 시연 창은
오라클이 실제로 두는 플레이 궤적 어디에도 새는 경로를 남기지 않는다 — 이제 두 경로 모두
실측으로 덮인다.

---

## 10. 전수 스위트 — 델타 판정

**방법.** `npm run test:fast`(= `tools/test-shard.mjs`)는 fail-fast라 한 샤드가 죽으면
나머지를 kill한다. 그래서 전수 실행 대신 **8개 샤드를 양쪽에서 개별 실행**해
샤드별 첫 실패의 (이름 · AssertionError 메시지) 집합을 비교했다.
`node engine.test.js` 자체도 첫 FAIL에서 죽으므로 샤드당 최대 1건이 나온다.

**파티션 안정성.** 새 게이트 2개는 `engine.test.js` 맨 끝에 붙어 인덱스 390·391을 받는다.
`TEST_STRIDE=8`은 `i % 8`로 나누므로 뒤에 붙이는 것은 앞선 테스트의 배정을 안 바꾼다 —
델타 비교가 성립하는 전제다.

**FAIL 줄 형식(실측) — 플랜 텍스트 오류 ①.** `[s3] FAIL: <이름>` — 샤드 접두사가 붙는다.
계획이 지시한 `grep -E '^(FAIL|SHARDED)'`는 **한 줄도 못 잡는다**(실측 0건, 줄 앞에 항상
`[sN] `가 붙어 있어서 `^` 앵커가 안 걸린다). 앵커를 그대로 썼다면 "실패 0건"이라는 거짓
판독이 남았을 것이다.

**결과.**

| 측정 | 베이스라인 `61bf67e` | 새 코드 `7f7ac8a` |
|---|---|---|
| 실패한 샤드 | 7 / 8 | 7 / 8 |
| 통과한 샤드 | shard6 — `ALL PASS 48 (of 389 total)` | shard6 — `ALL PASS 49 (of 391 total)` |
| 실패 집합 (이름+메시지) | 7건 | 7건 — **완전 동일** |

**DELTA = 0.** 실패 테스트의 이름과 AssertionError 메시지가 7건 모두 양쪽에서 일치한다.
유일한 차이는 shard6의 통과 수 48 → 49, 총계 389 → 391.

선재 실패 7건 (전부 이 작업과 무관, 베이스라인에 이미 있던 것):

| 샤드 | 테스트 |
|---|---|
| s0 | `Y20/Y26-DEMO-SHARED-CLAIM` — y26: roster must opt into shared-claim staging |
| s1 | `CAMP-CROSS-SWEEP` — SHIPPED crossing y46 (seed 1) rides an UNFILTERED play cell (sweep -1) |
| s2 | `CROSS-REPAIR-P1-SWEEP` — a play-leg sweep EXHAUSTED across base seeds 19..24 (6 !== 0) |
| s3 | `CAMP-SHIP-UNMOVED` — the shipped lineup changed size (14 !== 18) |
| s4 | `PARK-SHIP-BAR-CALIBRATED` — NON-VACUOUS: no shipped module has an award inside the calibration span |
| s5 | `PARK-FIVE-FORCED` — 조건 ⑤의 등록부와 실측이 다르다 |
| s7 | `CROSS-DEMO-SEAM` — slots added since the pre-P1 golden are [...] |

**⚠ 새 게이트의 샤드 도달 — 플랜 텍스트 오류 ②.**
총계는 +2인데 shard6의 통과는 +1이다. 이유를 실측했다:

- `PARK-REPLAY-ZERO-TEXT` (391번) → **shard6에 배정, 실행됨** (+1 PASS)
- `PARK-REPLAY-BOARD-MATCHES-DEMO` (390번) → **shard5에 배정. shard5는 선재 실패
  `PARK-FIVE-FORCED`에서 먼저 죽어 거기까지 도달하지 못했다** — 8개 샤드 전체에서 출현 0건.

즉 샤딩 결과만 봤다면 새 게이트가 돌았다는 근거가 절반만 성립한다(계획이 세운
확인 절차 자체가 뚫는 게이트 하나를 놓치는 셈). 조준 실행으로 확인했다:

```
TEST_GREP='PARK-REPLAY' node engine.test.js
PASS 390 PARK-REPLAY-BOARD-MATCHES-DEMO: 미니가 다시 지은 보드는 시연이 밟은 그 보드다
PASS 391 PARK-REPLAY-ZERO-TEXT: 미니 시연 창 페인터는 글자를 안 그린다
ALL PASS 2 (of 391 total; chunked run)   EXIT=0
```

베이스라인 샤드 8개 전부에서 `PARK-REPLAY` 출현 0건 — 두 게이트가 정말 새것임을 확인.

**판정: 회귀 없음.** 새로 깨진 테스트 0건, 사라진 실패 0건, 새 게이트 2개 PASS.

---

## 11. 프레임 가독성 도구 — 거짓양성 확인

**왜 재나.** `tools/frame-legibility.mjs`는 **시계값만 바꾼 두 프레임의 픽셀**을 비교한다.
미니 창이 프레임마다 다르게 그려지면 두 프레임이 엉뚱한 이유로 달라지고 가독성 판정 전체가
오염된다. 이론상 안전하지만(미니는 얼린 `Date.now`에서 인덱스를 유도한다) 실측으로 확인한다.

**배선 확인.** `tools/frame-legibility.mjs:117`이 `bootArena({ freezeNow: FROZEN_NOW })`를
`replay` 없이 부른다 → Task 6이 심은 기본값 `replay = false`가 적용돼 미니는 애초에 꺼진 채
돈다. 계획이 말한 대로 이 태스크는 **그 사실의 확인이지 수정이 아니다.**

**방법.** 도구를 그냥 돌리면 4번째 메커니즘 `bomb2`(cx:y22)에서 예외로 죽어 9종 중 3종만
재고 끝난다 — 그리고 이 크래시는 **베이스라인에도 똑같이 있다**(베이스라인 자체 도구로
재실행해 동일 지점·동일 출력 확인). 그래서 도구의 인자 필터로 **9종을 하나씩 격리 실행**해
양쪽에서 전부 측정했다.

**결과 — 9/9 동일.**

| 메커니즘 | 슬롯 | 베이스 `61bf67e` = 새 코드 `7f7ac8a` | 종류 |
|---|---|---|---|
| burst | cx:y52 | board Δ 35616 · **hud Δ 0** (armed@0) | 측정됨 |
| beacon | cx:y53 | board Δ 49965 · **hud Δ 0** (armed@0) | 측정됨 |
| bomb | cx:y20 | UNARMED — 시계를 켤 수 없었다 / Δ 0 ABSENT | 못 잼(동일) |
| bomb2 | cx:y22 | `Error: cx:y22: no demo anim` | 못 잼(동일) |
| alley | cx:y50 | board Δ 4904 · **hud Δ 0** (armed@8) = 3.78 셀 PRESENT | 측정됨 |
| downed | cx:y3 | `Error: cx:y3: no demo anim` | 못 잼(동일) |
| storm | cx:y23 | board Δ 0 · **hud Δ 0** (armed@0) = 0.00 셀 ABSENT | 측정됨 |
| shifter | cx:y54 | `Error: cx:y54: no demo anim` | 못 잼(동일) |
| statue | cx:y46 | board Δ 6597 · **hud Δ 0** (armed@0) = 3.82 셀 PRESENT | 측정됨 |

**판정: LEGIBILITY IDENTICAL.** Δ가 커진 메커니즘이 하나도 없다 — 미니 창은 잡음을 안 넣었다.

**결정적 수치는 `hud Δ 0`이다.** 미니 창은 HUD에 그려지는데, 두 시계 위상 프레임 사이에서
HUD가 픽셀 하나도 안 바뀐다 — 양쪽 다. `bootArena` 기본 끔이 실제로 먹었다는 직접 증거다.

**정직한 구분 — 5종 vs 4종은 다른 결과다.** 9종 중 **5종(burst·beacon·alley·storm·statue)은
실제로 재서 같은 값(byte-identical Δ)을 얻었다** — "측정됨". 나머지 **4종(`bomb2`·`downed`·
`shifter`는 예외로 죽고, `bomb`은 UNARMED로 시계 자체를 못 켰다)은 도구가 그 메커니즘의
가독성을 애초에 측정하지 못했고, 그 못-잰 방식(같은 예외, 같은 UNARMED 사유)이 양쪽에서
동일했다** — "못 잼(동일)". 전자는 "재서 같았다"는 적극적 증거이고 후자는 "못 쟀는데 못 잰
방식마저 같았다"는 소극적 증거다 — 이 둘을 뭉뚱그려 "9/9 동일"이라고만 쓰면 실제로는 재지
않은 4종에 대해서도 가독성을 쟀다는 착각을 준다. 후자 4종은 이 작업이 회귀를 안 넣었다는
근거는 되지만, 그 메커니즘의 가독성 자체를 잰 것은 아니다. (선재 문제 — `cx:y22`·`cx:y3`·
`cx:y54`가 데모 애니메이션을 못 세우는 것은 베이스라인의 것이다.)

**스택트레이스 경로 차이는 무시했다.** 두 출력의 유일한 텍스트 차이는 파일 절대경로와
`aa-page.mjs`의 줄 번호(57 → 60, Task 6이 3줄 추가)였고 측정값은 바이트 동일이다.

---

## 12. 눈 검증 · 프레임 예산

### 12.1 프레임 예산 (STOP 조건 — PASS)

`draw()` 한 번의 소요를 **재생 켬·끔 두 조건**에서 쟀다. 하나만 재면 "80ms 안에 든다"는
말할 수 있어도 "미니가 얼마를 먹는다"는 못 말한다. `freezeNow`는 쓰지 않았다 — 시간을
얼리면 미니가 한 프레임에 멈춰 전진 비용이 안 잡힌다.

측정 조건: `draw()` 120회 + 워밍업 20회, 브라우저 `performance.now()`, 단위 ms.

| 슬롯 · 시드 | replay | p50 | p95 | max | mean |
|---|---|---|---|---|---|
| y20 seed 42 | OFF | 0.20 | 0.30 | 0.50 | 0.21 |
| y20 seed 42 | **ON** | **1.40** | **1.70** | 1.90 | 1.42 |
| y46 seed 42 | OFF | 0.20 | 0.30 | 0.40 | 0.23 |
| y46 seed 42 | **ON** | **1.40** | **1.70** | 2.00 | 1.44 |
| y20 seed 11 | OFF | 0.20 | 0.30 | 0.40 | 0.20 |
| y20 seed 11 | **ON** | **1.40** | **1.80** | 2.90 | 1.46 |

**미니 창의 값 = p50 +1.20ms · p95 +1.40~1.50ms**(세 조건 — y20 seed 42 · y46 seed 42 ·
y20 seed 11 — 모두 동일한 폭).

**판정: PASS.** 예산은 80ms(= `pulseLoop` 리드로 주기)이고 실측 p95는 세 조건에서
1.70~1.80ms — 예산의 약 **2%**. 스펙 §5의 216×216 비트맵 N장 사전 렌더(플립북 전환)는
필요 없다.

**⚠ 계획이 지정한 배선 증인이 공허했다 — 플랜 텍스트 오류 ③.** 계획은 *"`replayLive`가
false로 나오면 아무것도 안 재고 있다"*를 확인 조건으로 삼았는데, 실측하니 **켬·끔 양쪽 다
`true`**다. 이유: `_parkReplayStart()`는 `__PARK_REPLAY__` 플래그와 무관하게 `G.parkReplay`를
세우고, 플래그는 `_parkReplayTick()`만 막는다. 그래서 `!!G.parkReplay`는 꺼도 참이다 —
이 값을 증인으로 썼다면 OFF 조건에서도 "재생 중"이라는 거짓 판정이 나왔을 것이다.

진짜 증인은 **인덱스가 전진했는가**다:

| 조건 | `replayIdx` (140회 draw 뒤) |
|---|---|
| replay=OFF | **0** — 한 걸음도 안 갔다 |
| replay=ON | **3** — 실제로 돌았다 |

이 필드가 없었다면 "1.2ms 차이"가 무엇의 값인지 말할 수 없었다.

### 12.2 눈 검증

`AA_REPLAY=1`로 y20·y46의 플레이 프레임(780×540, seed 11), 그리고 대조군으로
미니를 끈 y20을 찍었다.

| 판정 | 결과 | 근거 |
|---|---|---|
| ① 읽히나 (216px, 셀 14.4px) | **통과** | 지형(녹/황갈)·보석(노란 마름모)·주민(파랑)·경쟁자(보라)·목표(별)·벽이 전부 구분된다 |
| ② 본판을 안 뺏나 | **통과** | 본판 540px 대 미니 216px, 미니는 `globalAlpha 0.92`. 눈이 먼저 가는 것은 여전히 본판 |
| ③ 저쪽 공원으로 읽히나 | **통과** | 테두리 + ▶ 칩. 더해서 시연 판과 플레이 판의 지형 팔레트가 달라 "다른 곳"이 즉시 읽힌다 |

**스펙 §2.6의 224px 승급은 적용하지 않았다** — ①이 216px에서 통과했다.

**대조군이 확인해 준 것 둘.** 미니를 끈 프레임에서 (a) 목표 게이지 아래가 **완전히 비어
있다** — Task 1의 남은 턴 바 철거가 실제 화면에서 확인됐다. (b) 켬/끔의 유일한 차이가
미니 창이다 — 본판은 동일하다. (바이트로도: play 52,308B → 64,763B, demo는 48,245B로
바이트 동일. 미니가 play에서만 도는 배선과 일치한다.)

### 12.3 움직임 검증 (정지 화면과 구분해서)

캡처는 `freezeNow`로 `Date.now`를 로드 시점부터 얼린다(이걸 렌더 직전에 얼리면 assemble
veil이 보드를 덮는다 — 2026-07-31 실제 사고). 얼린 시계에서 `_parkReplayAdvance`는 첫
호출에 한 걸음 가고 그 뒤 `now < nextAt`에 걸린다. **그러니 12.2의 그림이 판정한 것은
정지 화면의 가독성이지 움직임이 아니다.**

움직임은 따로 쟀다. Task 5가 노출한 `window._parkReplayAdvance` 훅으로 손으로 밀었다:

```
밀기 전: { i: 1, moves: 32 }
20회 민 뒤: { i: 16, turns: 16, hearts: 3, over: false,
             conflicts: [4,6,7,10,12,21,22,23,25] }
```

중반 프레임(`/tmp/aa-mini/eye/y20-mini-mid.png`)에서 **갈림길 스포트라이트 링이 실제로
그려진 것**을 확인했다 — 계획이 살리기로 한 갈림길 박자가 미니에서도 산다.

**⚠ 계획의 밀기 루프에 오류가 있었다 — 플랜 텍스트 오류 ④.** 계획 본문은 `for (...) {
m.nextAt = 0; m.paused = false; window._parkReplayAdvance(); }`를 준다. `m.paused`는
*"이 갈림길에서 이미 쉬었다"*는 기억이고 갈림길 분기는 `conflicts.has(i+1) && !paused`로
걸린다 — 매 반복 그 기억을 지우면 같은 갈림길에서 영원히 다시 멈춘다. 실측: 12회를 밀어
**3수**밖에 못 갔다. `nextAt`만 열고 `paused`를 건드리지 않으니 20회에 16수로 정상
전진했다.

---

## 판정

**PASS.** 오라클 궤적 15/15 슬롯 sha256 동일(미니의 구성 경로 — Step 2, 기본 실행 조건) +
`cx:y20` 시드 1의 sha256 동일(미니의 전진 경로 — Step 3, 최종 리뷰가 보충한 조건 1건),
전수 스위트 델타 0(선재 실패 7건 불변, 새 게이트 2건 PASS), 프레임 가독성 도구 9/9
메커니즘에서 회귀 없음(5종 실측 동일 · 4종 선재 미측정 동일 — 이쪽도 미니 구성 경로만
켜진 조건에서 잰 것, §11 참고), 프레임 예산 p95 1.70~1.80ms(80ms 예산의 약 2%) — 미니
시연 창은 규칙·판정·가독성 중 어느 것도 건드리지 않았고, spec §5의 플립북 전환은
필요 없다.
