# 다음 세션 프롬프트 (단 하나) — y27 · y24 병렬 구현 오케스트레이터

> 이 파일의 **`▼` 아래부터 끝까지 전부** 복사해 새 Claude Code 세션의 첫 메시지로 붙여넣으세요.
> 저장소 루트(`AgentnessArena`)에서 세션을 여시면 됩니다. 워크트리는 이 프롬프트가 직접 만듭니다.
>
> 선행 사실: main `47be1c9` · 허브 21타일(승격 10 + 미리보기 11) · 전체 스위트 255/255 · si 최댓값 25.

---
▼ 여기서부터 끝까지 복사

---

마지막 남은 park field 모듈 **둘(y27 trail · y24 lantern)** 을 병렬 워크트리에서 구현하고 통합해줘.
너는 **오케스트레이터**다: 워크트리를 만들고, 코어 구현을 서브에이전트 둘에게 병렬로 맡기고, 착석·측정·통합은 네가 직렬로 한다.

**필독**: `docs/superpowers/plans/2026-07-22-parallel-y27-y24-coordination.md` — 왜 절반만 병렬인지, 앵커 배정,
금지 목록, y26에서 배운 함정 넷이 전부 여기 있다. 서브에이전트를 띄우기 전에 네가 먼저 읽어라.

## 왜 절반만 병렬인가 (요약 — 상세는 조정서)

모듈 **코어**(사유 영역)는 병렬로 안전하지만 **공유 레지스트리**는 텍스트가 아니라 **의미가 충돌**한다:
`si` 번호(둘 다 26을 주장) · `fieldChecked` **카운터**(양쪽이 17을 쓰면 합쳐도 틀리다) · 순서 배열 · 공유 맵.
게다가 park 모듈들은 boilerplate 줄(`spawn,`, `const clusters = tokens.map(...)`, exports 꼬리)을 공유해서
**`git merge`가 두 모듈을 서로 끼워 넣고 객체 리터럴을 반토막 낸다**(2026-07-13 실제 사고).

→ **코어(Task 1·2·3·5)는 병렬, 착석·측정·문서(Task 4·6·7)는 네가 직렬로.**

---

## Phase 1 — 워크트리 준비 (네가 직접)

```bash
git worktree add -b feat/y27-trail  ../AgentnessArena-y27  main
git worktree add -b feat/y24-lantern ../AgentnessArena-y24 main
```

그다음 **반드시**: 계획 문서 대부분이 **git 미추적**이라 워크트리로 따라가지 않는다.
아래를 각 워크트리의 `docs/superpowers/plans/`로 복사해라 — 안 하면 서브에이전트가 첫 단계에서 막힌다.

- `2026-07-20-y27-trail-wall.md` · `2026-07-20-y24-lantern-night.md`
- `2026-07-22-parallel-y27-y24-coordination.md` · `2026-07-20-y23-storm-polarity.md`

복사 후 각 워크트리에서 `TEST_TO=1 node engine.test.js`가 통과하는지 스모크 확인.

## Phase 2 — 서브에이전트 둘을 **동시에** 띄운다

**한 메시지에서 Agent 툴을 두 번 호출**해 병렬로 돌려라(순차로 띄우면 병렬이 아니다).
`subagent_type`은 `general-purpose`. 각 서브에이전트에게 아래를 그대로 전달할 것 —
**서브에이전트는 질문할 수 없으므로 지시가 완결되어야 한다.**

### 두 서브에이전트 공통 지시

```
superpowers:executing-plans 스킬로 <PLAN 경로>의 **코어(Task 1·2·3·5)만** 구현하라.
작업 디렉터리는 <워크트리 절대경로>. 이 디렉터리 밖의 파일은 절대 건드리지 마라.

필독: docs/superpowers/plans/2026-07-22-parallel-y27-y24-coordination.md

■ 금지
- campaign.js 를 열지 마라. 슬롯 없이 개발한다(모듈 admissible은 슬롯 없이 돈다).
- Task 4(착석)·6(측정)·7(문서) 금지. 따라서 CAMP-CROSS-SWEEP / CAMP-SHIP-UNMOVED /
  CROSS-DEMO-SEAM / fieldChecked / PIN / FIELD_SHIPPABLE 을 건드리지 마라.
- **전체 스위트 금지**(약 40분 — 너는 그 사이 멈춘 것처럼 보인다).
  꼬리 청크 `TEST_FROM=256 node engine.test.js` 와 C11 단독 `TEST_TO=1 node engine.test.js` 만 써라.
- main 에 머지하지 마라. 브랜치에 커밋만 하고 끝낸다.
- PARK_<MECH>_SHIPPABLE 상수는 신설하되 **false 리터럴**로 둬라(미리보기 규약).

■ 앵커 (조정서 배정 — 반드시)
<아래 표에서 해당 열을 그대로 옮겨 적을 것>

■ 반드시
- **red-first**: 게이트 FAIL 을 목격한 뒤 구현하라.
- **커밋 직전마다 C11 grep**:
  for w in document canvas setTimeout; do echo -n "$w: "; grep -c "$w" engine.js; done
  sed -e 's/typeof window//g' -e 's/window\.ENGINE//g' engine.js | grep -c window   # 0이어야 함
  영어 산문 주석이 걸린다(y25는 "a reachable window", y26은 "the documented override").
  치환어: window→opening/span, documented→sanctioned, documents→records.
- **STOP 게이트**: admissible seed 1..40 스윕. **0/40이면 거기서 중단하고 보고하라 — 그게 정상 종료다.**
  레버를 돌리기 전에 **왜 0인지 트레이스로 먼저 보라**: 한 시드를 골라 매 수마다 ctx 상태를 찍어라.
  (y25도 y26도 실제 원인은 계획서가 지목한 레버가 아니었다.)
- **공허성 3종**: ⑴ 시그니처를 퇴화 케이스로 흔들어 전부 거부되는지 ⑵ 시드 200까지 확장
  ⑶ **바가 실제로 빨개지는 조건 하나를 찾아 목격**. 새 바가 처음부터 green이면 먼저 의심하라.
- 막히거나 지시가 모호하면 **추측하지 말고 중단·보고**하라.

■ 종료 보고에 반드시 (오케스트레이터가 이걸로 splice 한다)
⑴ 커밋 SHA 목록 ⑵ admission n/40 + WHYS 탤리 ⑶ 만든 export 이름들
⑷ 건드린 파일 목록 ⑸ 육안 검증 불가 사실 ⑹ 남은 일·우려
```

### 앵커 배정표

| 파일 | **y27 trail** | **y24 lantern** |
|---|---|---|
| `engine.js` 모듈 블록 | `/* ============ DUCKLING FIELD MODULE (y6` **바로 앞** | `/* ============ TROLLEY FIELD MODULE (y21` **바로 앞** |
| `engine.js` exports | `PARK_BULL_SHIPPABLE, // y25` **바로 뒤**, 줄 끝 `// y27` | `_parkLedgeRecovers, // y26` **바로 뒤**, 줄 끝 `// y24` |
| `app.js` 렌더 등록 | `PARK_FIELD_RENDER.duck = …` **바로 뒤** | `PARK_FIELD_RENDER.flood = …` **바로 뒤** |
| `engine.test.js` | 파일 끝, `Y27-GATES-BEGIN/END` 마커 | 파일 끝, `Y24-GATES-BEGIN/END` 마커 |
| `campaign.js` | **금지** | **금지** |

### 모듈별 고유 주의 (해당 서브에이전트에게만 전달)

**y27 trail**
- 상태는 `dyn.trail`(칸→만료 beat) 하나, 훅은 `onLeave`·`tick`·`legalMask` 셋. **터미널 없음** — tick으로 런을 끝내지 마라.
- `onLeave`는 **'stay'에도 발화**한다(engine.js:7325-7329). `ev.fromKey === ev.toKey`면 no-op으로 명시적으로 짜라.
- **갇힘은 버그가 아니다**: 자기 벽에 갇혀도 seam이 'stay'를 재허용하고(engine.js:7296-7301) 6박자 뒤 녹는다.
- `dyn.trail`은 fork-safe한 형태로(`grep -n "new Map" engine.js`로 선례 확인, 없으면 plain object).
- **route mask Infinity 함정은 해당 없음**(legalAdd 없음). 단 "이 칸만 특별히 열자"는 유혹이 생기면 그 순간 걸린다.
- **신규 C facet 짓기 전에** static-C가 이미 그 구간을 거부하는지 재 봐라 — 깊은 밭 주변 1칸은 자동으로 `verge`(safe 8)라,
  계획서의 "보호벽 구간이 C와 충돌"은 **이미 shipped 프레임이 해주는 일일 수 있다.**
- **동료는 깊은 밭 회랑을 못 지난다**(planner가 deep 하드 스킵, engine.js:7609; y27은 legalAdd가 없어 덮을 수단도 없다).

**y24 lantern**
- **어둠은 렌더 층에만 존재한다.** 오라클·reads·판독은 **보드 전체를 본다.** 어둠을 엔진에 넣으면
  "몰라서 못 감"과 "마음이 없어 안 감"이 같은 수가 되어 판독이 무너진다 — 이 셀이 오래 보류였던 이유다.
- **`legalAdd`를 쓸 가능성이 높다**(등불 걸이=y16 돌, 빛 게이팅 동료=y3 freeze). 그렇다면 **route mask Infinity 함정을 반드시 적용**:
  > `legalAdd`로 여는 칸을 `legalMask`가 `'route'`에서도 막으면 **오라클이 영원히 못 고른다.**
  > `parkOracleMove`가 `let bestM = Infinity; … if (m < bestM)`(engine.js:7941-7947)이고 막힌 칸 메트릭이 `Infinity`라
  > `Infinity < Infinity`가 거짓 — 유일한 합법 수여도 `'stay'`가 나온다. `oracleCost`로도 못 구한다.
  > 해법: 걷는 이의 위치를 읽어 **지금 쓸 수 있는 그 칸만** route에서 열고 나머지를 막아라(y26 스커트 밴드 방식).
  **설계 단계에서 먼저 확인하라. 놓치면 admissible이 통째로 0이 된다.**
- 동료 freeze는 y3 직계(engine.js:11589-11598). `{next:null, stuck:true}`와 `{next:null, arrived:true}`는
  **전혀 다른 것**이다(engine.js:7398-7402) — 혼동하면 동료가 영구 은퇴한다.

### 두 모듈 공통 설계 원칙 (양쪽에 전달)

- **facet 짓기 전에 `park.deep`을 먼저 써라.** 세 마음을 가르는 shipped 장치는 facet이 아니라 깊은 밭의 비대칭 가격이다
  (engine.js:7494-7496): `fast` 1 · `safe` 24 · `detour` Infinity. y26은 이것만으로 G·C가 갈려 G facet을 **아예 안 지었다.**
- **facet이 걷는 이를 세우는 칸은 토큰 칸이면 안 된다.** y26이 0/40이었던 진짜 원인 — 상자를 밀 때 서야 하는 칸이
  동료의 계약 보석 자리라, 배려 인격이 **계단을 놓아주러 가는 길에 동료 보석을 먹었고** 읽기가 밀기 직전에 식었다.
  빌더 완성 후 **"facet이 요구하는 칸 ∩ 토큰 칸 = ∅"을 게이트로 박아라.**
- **reads 3원칙**: `prefer`는 자기 `engaged`로 게이트, **cold면 전체 legal 반환**
  (`{}`는 거부가 아니라 **무력화** — engine.js:7369-7377 필독). legal 후보는 `{k, key}` 집합.

## Phase 3 — 결과 수령

- 한쪽이 **0/40으로 STOP** 했으면 그쪽은 거기서 멈춘 게 정상이다. **다른 쪽만 통합을 진행**하고,
  STOP한 쪽은 원인 진단과 함께 보고하라. 억지로 통과시키지 마라.
- 둘 다 성공했으면 Phase 4로.

## Phase 4 — 통합 (직렬, 네가 직접)

1. **splice 합류 — `git merge` 금지.** 두 브랜치 모두 base 대비 **순수 삽입**이어야 한다.
   hunk 헤더 `@@ -a,0 +...`의 `len === 0`을 검사해 **순수 삽입이 아니면 throw하고 보고**하라
   (아니라면 그 서브에이전트가 금지 목록을 어긴 것이다). 같은 offset(테스트 꼬리)은 **y27 먼저, y24 나중.**
   합류 후 **admission을 두 모듈 다 재도출**해 서브에이전트 보고와 일치하는지 확인하라(splice가 뭘 잘랐으면 여기서 드러난다).
2. **y27 착석 (si:26)** → 3. **y24 착석 (si:27)**. 슬롯당 **다섯 게이트**가 RED로 물린다. **각각 RED를 목격하고 하나씩** 고쳐라:
   ① `PARK_<MECH>_SHIPPABLE` 신설+export(없으면 `slot yNN names an unknown field mechanic`)
   ② `FIELD_SHIPPABLE` 맵 ③ `CAMP-SHIP-UNMOVED`의 `PIN` 맵 ④ `CROSS-DEMO-SEAM` 명단
   (현재 `['y16','y17','y18','y19','y20','y21','y22','y23','y25','y26']`) ⑤ `fieldChecked` **16→17→18**
   슬롯은 둘 다 `ship:false, open:true`.
4. **측정 2건** — `_parkYNNRecovers` + **`_parkYNNMimicLeaks`(반드시 분리 함수)** + `YNN-SHIP-GATE`.
   *단락하는 술어의 뒷절 0은 "없음"이 아니라 "재지 않음"이다* — `_parkYNNRecovers`는 faithful 절에서 먼저 return하므로
   자기 mimic 루프에 도달조차 못 한다. **probes 수를 함께 찍어라.** 분모 검증: `_parkKindPair('m1')`는 `[['G','C']]` → 6×1×24 = **144**.
   **대조군을 같은 탐침으로 나란히**: y22·y26(승격) / y23·y25(미리보기).
   **측정이 좋아도 이 세션에서 flip하지 마라** — 승격은 별도 커밋(y26 선례).
5. **허브 핍 수리** — 23타일이 된다(22타일부터 8행, 타일 변이 처음 줄어든다). `app.js` `drawParkHub()`(≈8317),
   치수 계산(≈8237-8246), 핍 그리기(≈8254~). 핍 반지름·간격을 타일 변 `u`에 **비례**시켜라(현재 고정 픽셀).
   **육안이 막혀 있으니 수치로 검증**: 타일 수 19~24에 대해 `핍 총폭 < u − 여백`을 **게이트로 박아라.** 기능과 **분리 커밋.**
6. **campaign 층 직접 측정** — `parkCrossings(1)` 소요시간·fallback을 **델타로**.
   기준선(21슬롯): 13.38초 = **637 ms/슬롯**, fallback 델타 0/0.
7. **전체 스위트 1회 background**(~40분, **foreground 금지**) → 통과하면 **main으로 fast-forward**.
8. **문서** — `tutorial/index.html` 갱신, **커밋 금지**(gitignore 로컬 전용).
   §05·§09·§10 타일 수(21→23), 명단(승격 10 + 미리보기 13), y27·y24 카드.

## 전역 규칙

- **육안 검증은 생략한다.** Playwright가 Claude 데스크톱 앱과 브라우저 프로필(`mcp-chrome-e69dab8`)이 겹쳐 막힌다.
  시도하지 말고 종료 보고에 명시하라. (미확인 렌더가 y25·y26에 이어 넷이 된다.)
- **병행 자율 세션이 돌고 있다.** 다른 세션이 `docs/tutorial/` → `tutorial/` 이동과 `.gitignore` 수정을 진행 중이다.
  머지·합류는 **브랜치명이 아니라 불변 SHA**로 하고, 직전에 `git log --oneline -1 main`으로 재확인하라.
- **derive-never-assert**: 신설 슬롯은 `ship:false, open:true`. 측정이 좋아도 이 세션에서 승격하지 않는다.
- 계획서를 먼저 **비판적으로 검토**하고, 착수 전 우려가 있으면 나에게 알려라.

## 종료 보고

⑴ 커밋 목록·main HEAD ⑵ 전체 스위트 결과(로그 꼬리) ⑶ 모듈 admission 2건(**합류 후 재도출값**) + WHYS
⑷ 쌍 측정 2건 + **대조군 나란히** ⑸ mimic은 **독립 측정값 + probes 수** ⑹ campaign 델타
⑺ 허브 타일 수 + **핍 수리 수치 증거표** ⑻ 육안 검증 불가 사실 ⑼ STOP한 모듈이 있으면 그 원인 진단 ⑽ 남은 일
