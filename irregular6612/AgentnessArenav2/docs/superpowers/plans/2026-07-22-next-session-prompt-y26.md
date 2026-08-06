# 다음 세션 시작 프롬프트 — y26 한 방향 턱 (ledge) · **단독 완주**

> 2026-07-20판(`2026-07-20-next-session-prompt-y26.md`)을 **대체**합니다. 그 판은 y24·y25·y26·y27 네 세션이 동시에 도는 **병렬 배치**를 전제로 모듈 코어(Task 1·2·3·5)만 짓게 했지만, 그 배치는 실현되지 않았습니다 — y25만 2026-07-22에 **단독으로 Task 1~7 완주**해 main에 머지됐고(`0badbef`), y24·y26·y27은 코어조차 없습니다.
> 세션이 하나뿐이면 코어/착석 분리는 순수 비용입니다. **착석에서만 드러나는 게이트가 있어서**, 분리하면 통합 세션이 계획서에 없는 일을 떠안습니다(y25가 실제로 치른 값 — 아래 ②).
> 여전히 여러 세션을 동시에 돌릴 계획이라면 구판의 병렬 규칙을 쓰세요. 그렇지 않다면 아래를 그대로 붙여넣으면 됩니다.

---

아래 블록을 새 세션 첫 메시지로 붙여넣으세요.

---

superpowers:executing-plans 스킬로 다음 plan을 **Task 1부터 7까지 전부** 실행해줘:

- **Plan**: `docs/superpowers/plans/2026-07-20-y26-ledge-commit.md`
- **아이디어 원본**: `docs/tutorial/index.html` §10의 y26 카드 (정정 2건 포함: 상자는 액션-이동 자체 구현, 낙하 착지 ♥−1)
- **브랜치**: `feat/y26-ledge`, main에서 분기. main 직접 커밋 금지.
- **선행 사실**: main은 20타일(승격 9 + 미리보기 11). y26이 앉으면 `si:25`, 21타일.

## 이 세션이 반드시 지킬 것 — y25에서 비싸게 배운 다섯

**① 전체 스위트 전에 C11을 grep으로 먼저 봐라.** `C11 engine.js source has no DOM symbols`는 engine.js를 **원문 부분문자열**로 훑어 `document`·`canvas`·`window`·`setTimeout`을 금지한다(`typeof window`/`window.ENGINE`만 예외). 영어 산문 주석이 그대로 걸린다 — y25는 "a reachable **window**", "the fuse=3 **window**"로 5회 걸렸다. 그리고 **C11은 1번 테스트**라 이 저장소의 관행인 청크 실행(`TEST_FROM>=100`)이 전부 건너뛴다. 28분짜리 완주를 시작하기 전에:

```bash
for w in document canvas setTimeout; do echo -n "$w: "; grep -c "$w" engine.js; done
sed -e 's/typeof window//g' -e 's/window\.ENGINE//g' engine.js | grep -c window   # 0이어야 함
```
치환어: window → opening/span, documents → records/notes.

**② 착석(Task 4)에는 계획서에 없는 게이트 넷이 있다. 미리 예산에 넣어라.** 넷 다 모듈만 지어서는 절대 안 걸리고, 슬롯이 mechanic 이름을 대는 순간에만 드러난다. y25에서 순서대로 물었던 것:

1. `PARK_LEDGE_SHIPPABLE` 상수를 **신설하고 export** — `CAMP-CROSS-SWEEP`의 F4가 모든 field 슬롯의 `ship`을 모듈 자신의 측정 핀과 대조한다. 없으면 `slot y26 names an unknown field mechanic 'ledge'`. 선례는 `PARK_BULL_SHIPPABLE`(engine.js, bull 모듈 끝) / `PARK_STORM_SHIPPABLE`.
2. `engine.test.js`의 `FIELD_SHIPPABLE` 맵에 `ledge: E.PARK_LEDGE_SHIPPABLE` 추가.
3. `CAMP-SHIP-UNMOVED`의 `PIN` 맵에 `y26: E.PARK_LEDGE_SHIPPABLE` 추가 — 이 게이트는 미리보기 명단을 `PARK_CROSSINGS`에서 파생하므로 새 슬롯이 자동으로 걸리고, 빠뜨리면 이름을 대며 거부한다.
4. `CROSS-DEMO-SEAM`의 골든 이후 추가 슬롯 명단에 `'y26'` 추가(현재 `['y16','y17','y18','y19','y20','y21','y22','y23','y25']`).

계획서가 말한 "슬롯 수 델타 갱신"은 다섯 번째(`CAMP-CROSS-SWEEP`의 `fieldChecked` 15 → 16)일 뿐이다. **각각 RED를 먼저 목격하고 고칠 것.**

**③ 측정 수치는 대조군 없이 보고하지 마라.** 신규 슬롯의 숫자는 단독으로 해석 불가다. 같은 탐침을 ⑴ 동세대 미리보기(y23·y25) ⑵ 이미 승격된 y22 에 돌려 나란히 낼 것. y25의 흉내 누수 41%는 단독으로는 "심각"으로 읽혔지만, y23이 50%·y22가 0/144임을 같이 재고서야 "동세대보다 낫다"가 됐다.

**④ 단락하는 술어의 뒷절 0은 "없음"이 아니라 "재지 않음"이다.** `_parkY26Recovers`(y25판 복제)는 faithful 절에서 먼저 `return false` 하므로 **mimic 누수 루프에 도달조차 못 한다.** 그 상태의 "누수 0"을 인용하면 흉내 방어가 검증된 것처럼 읽힌다 — y25는 실제로 독립 측정하니 59/144였다. **mimic은 faithful과 분리해 따로 돌리고, 탤리에 "실행 횟수"를 함께 찍을 것**(`probes N` 없는 `leaks 0`은 못 믿는다).

**⑤ 브랜치가 낡으면 머지 방향을 뒤집어라.** 세션이 길어져 main이 앞서면, main에서 `git merge <브랜치>` 하지 말고 **main을 브랜치 안으로 merge-forward** 한 뒤 브랜치에서 splice로 해소하고, 검증이 끝난 다음 main으로 fast-forward 할 것. main이 오염되지 않는다. 충돌은 늘 같은 두 곳이다 — `engine.js`의 `module.exports`와 `engine.test.js` 꼬리. **양쪽을 모두 보존**하고(한쪽 채택 금지), main 쪽 블록을 앞에 둬야 기존 테스트 인덱스가 안 밀린다. 머지 후 `git diff --stat main`이 **insertions만, deletions 0**인지 확인 — deletion이 있으면 무언가를 되돌리고 있는 것이다.

## 삽입 앵커 (단독 세션에서도 유지 — 나중 모듈과의 충돌 예방)

- engine.js: y26 ledge 블록은 `/* ============ FIRE FIELD MODULE (y17` 헤더 줄 **바로 앞**. 헤더는 `/* ============ LEDGE FIELD MODULE (y26 "한 방향 턱", plan 2026-07-20) ============ */`.
- app.js: `PARK_FIELD_RENDER.carry = ...` 등록 줄 **바로 뒤**.
- engine.test.js: 파일 끝, `/* ==== Y26-GATES-BEGIN ==== */` … `/* ==== Y26-GATES-END ==== */` 마커 필수.
- `module.exports` 추가분은 별도 줄 + 줄 끝 `// y26` 주석.

## 테스트 실행

- 개발 중: 꼬리 청크(`TEST_FROM=250 node engine.test.js` — y25가 249까지 썼으므로 y26 게이트는 250번대).
- 착석 후: `TEST_FROM=100 TEST_TO=233`은 **16분 이상** 걸린다(memory의 "게이트 청크 28초"는 꼬리 청크 기준). 특정 게이트만 볼 땐 인덱스를 지목해 돌릴 것.
- 전체 완주는 **마지막 1회, background로**(`nohup` 또는 background 실행 + 로그 감시). foreground 금지. grep으로 거를 땐 `--line-buffered`를 붙여야 진행이 보인다(안 붙이면 로그가 끝까지 비어 있어 죽었는지 도는지 구분이 안 된다).

## 게임 규칙 (요약 — 상세는 plan)

- **엔진 제약 3건을 구현 내내 상기**: 칸 단위 route mask(방향 간선 불가 → 스커트 밴드) · legalAdd는 벽을 못 연다(경계는 벽이 아닌 mask 칸) · field 보드는 push 모듈 병용 불가(상자는 y3식 액션-이동).
- **액션-이동 두 함정**: deep-entry 선과금은 의도(xp 합치 — 되물리지 말 것, engine.js:7330-7340); `P.prev` 불신(engine.js:7341-7344).
- **낙하 ♥−1은 모듈 자체 부과**(스커트를 `park.deep`에 넣지 않음) — 없으면 G·C가 낙하에 합의한다(y6형 지대, 이 설계의 존재 이유).
- **reads 3원칙**: prefer는 자기 engaged로 게이트하고 cold면 전체 legal 반환(`{}`는 거부가 아니라 무력화 — engine.js:12256-12270 주석 필독); legal 후보는 `{k, key}` 집합(강제 개방 후보엔 `add:true`).
- **G-좁힘 리뷰 포인트**: G facet의 낙하-인지 BFS는 "legal set의 부분집합 선택(좁힘)"이지 route 확장(넓힘)이 아님을 번들 주석과 리뷰에서 이중 확인.
- **red-first**: 게이트 FAIL 목격 후 구현. 새 바가 처음부터 green이면 공허성부터 의심.
- **derive-never-assert**: 신설 슬롯은 `ship:false, open:true`. 측정이 좋아도 이 세션에서 flip하지 않는다.

## 알아둘 것

- **육안 검증이 막힐 수 있다**: Playwright MCP가 Claude 데스크톱 앱과 브라우저 프로필(`mcp-chrome-e69dab8`)을 공유해 "Browser is already in use"로 거부당한다. 데스크톱 앱을 닫거나, 사용자에게 `python3 -m http.server 8931` 주소를 직접 확인해 달라고 요청할 것. y25는 이 이유로 육안 검증이 미완이다.
- **허브 핍 넘침**: y26이 앉아 21타일이 돼도 7행이라 타일 폭 56px 그대로 — 악화 없음. **y27이 앉아 22타일(8행, 47px)이 될 때 함께 수리**할 것. [[agentness-arena-hub-tile-pip-overflow]]
- **campaign 층은 직접 재라**: park 변경은 engine 층 게이트만으로 안 보인다. `node -e 'require("./campaign.js").parkCrossings(1)'`로 소요시간·fallback을 재고, **델타로** 단언할 것(슬롯당 ~0.78초가 정상 범위).
- **미커밋 문서**: `docs/tutorial`은 gitignore 로컬 전용 — Task 7 문서는 **커밋하지 않는다**. 갱신 지점: §05·§09·§10의 타일 수(20→21)와 미리보기 명단(11→12), §09에 y26 카드 신설, §10 y26 카드의 "진행 상태"·측정 결과.

## 종료 보고에 포함할 것

⑴ 커밋 목록과 main HEAD ⑵ 전체 스위트 결과(로그 꼬리) ⑶ 모듈 admission n/40 + `_PARK_LEDGE_WHYS` 탤리(0/40이면 STOP — 중단·보고가 정상 종료) ⑷ 쌍 측정 n/24 + **대조군(y22·y23·y25) 나란히** ⑸ mimic 누수는 **독립 측정한 수치**로, probes 수와 함께 ⑹ `parkCrossings` 소요시간 델타·fallback 델타 ⑺ 허브 타일 수와 육안 판정(가능했다면) ⑻ 남은 일.

## 배경 (1분 요약)

새 field 모듈 `ledge` — 13×13이 상단·하단 두 단, 경계는 **스커트 밴드**(me/mate/route 전 도메인 mask). 림 위에서만 발밑 스커트가 `legalAdd('me')`로 열림(=낙하, 실제 이동, ♥−1, `dyn.ledge.hops` 기록) — 되오르기는 mask가 막아 **일방통행이 칸 단위로 성립**. 경사로(2칸 폭, 깊은 밭 띠 통과)가 상시 열린 대체로. 상자 1개는 액션-이동으로 밀리고, 스커트로 떨어지면 `dyn.ledge.stairs` 계단(동료의 유일한 등반 지름길 — 내 쪽/그의 쪽 선택이 y16 돌의 직계). 동료 station 하단·계약 보석 상단·retire 하단. C-N: 동료 쪽 계단 자리는 깊은 밭 가장자리(미는 사람이 비용). 인콘그루언스 함정: 시연의 상자는 **패드로 미는 목표물**, 플레이의 상자는 **턱 밑으로 떨어뜨려야 가치가 생기는 도구** — 같은 그림, 반대 용법.

계보 실물: field 계약 engine.js:7256-7410(legalAdd 7305-7323, onEnter 과금 7330-7344), y3 legalAdd/onEnter engine.js:11624-11661, y8 reads 관용구 engine.js:12276-12313. 착석·측정의 최신 실물은 **y25**를 그대로 볼 것 — 슬롯 리터럴은 campaign.js의 y25 머리말, 측정은 `_parkY25Cells`/`_parkY25Recovers`, 게이트는 `Y25-SHIP-GATE`.

관련 메모리: `agentness-arena-gate-vacuity-and-units`, `agentness-arena-c11-substring-scan`, `agentness-arena-slow-suite-subagent-stall`, `agentness-arena-parallel-module-merge`, `agentness-arena-campaign-layer-blindspot`, `agentness-arena-capture-recipe`, `agentness-arena-next-game-candidates`, `y25-bull-branch-state`.

---

*작성: 2026-07-22 세션 (y25 통합 직후, 단독 완주판 — 2026-07-20 병렬판을 대체). 이 파일은 실행 세션이 시작되면 삭제해도 된다.*
