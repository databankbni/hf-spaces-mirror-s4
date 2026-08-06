# 병렬 실행 조정서 — y27 trail · y24 lantern (마지막 두 field 모듈)

> 작성: 2026-07-22, y26 승격 직후. **오케스트레이터와 두 서브에이전트의 계약서다.**
>
> **실행은 이 파일이 아니라 `2026-07-22-ORCHESTRATOR-PROMPT-y27-y24.md` 하나로 시작한다** —
> 그 프롬프트가 워크트리 둘을 만들고, 코어를 서브에이전트에 병렬로 맡기고, 착석·측정·통합을 직렬로 처리한다.
> 이 파일은 그 프롬프트가 참조하는 **근거 문서**다(왜 절반만 병렬인지, 앵커 배정, 함정 목록).

---

## 왜 절반만 병렬인가

park field 모듈은 **사유 영역**과 **공유 레지스트리**를 둘 다 건드린다. 사유 영역은 병렬로 안전하지만,
공유 레지스트리는 **텍스트가 아니라 의미가 충돌**해서 병렬이 불가능하다:

| 공유 지점 | 왜 병렬 불가 |
|---|---|
| `campaign.js`의 `si` 번호 | 둘 다 `si:26`을 주장한다 — 유일해야 하는 값 |
| `fieldChecked` 카운터 (16→17→18) | 양쪽이 17을 쓰면 **합쳐도 틀린다**. 머지가 못 고치는 종류의 충돌 |
| `CROSS-DEMO-SEAM`의 순서 배열 | 순서 있는 리스트 |
| `FIELD_SHIPPABLE` / `PIN` 맵 | 같은 객체 리터럴 |

게다가 [[agentness-arena-parallel-module-merge]]: park 모듈들은 `spawn,` · `const clusters = tokens.map(...)` ·
exports 꼬리 같은 **같은 boilerplate 줄**을 공유해서 `git merge`가 그걸 공통 컨텍스트로 매칭해
**두 모듈을 서로 끼워 넣고 객체 리터럴을 반토막** 낸다. 2026-07-13에 실제로 물렸다.

**따라서**: 코어(Task 1·2·3·5)는 병렬, 착석·측정·문서(Task 4·6·7)는 통합 세션에서 직렬.
모듈의 `admissible`은 슬롯 없이 돌아가므로(`_parkTrailAdmissible(_parkTrailCell(s))`) 코어만으로 **STOP 게이트까지 완결**된다 — y26도 Task 3까지 그렇게 갔다.

---

## 실행 순서

**세션은 하나다.** 오케스트레이터가 전부 진행한다:

```
[완료] y26 승격 → main (47be1c9)
   │
[오케스트레이터] 워크트리 2개 생성 + 계획 문서 복사 (미추적이라 따라가지 않는다)
   │
   ├─[서브에이전트 A] feat/y27-trail   Task 1,2,3,5  ┐ 한 메시지에서 Agent 툴 2회 호출
   └─[서브에이전트 B] feat/y24-lantern Task 1,2,3,5  ┘ = 동시 실행
   │
[오케스트레이터, 직렬] splice → y27 착석(si:26) → y24 착석(si:27) → 측정 2건 → 핍 수리 → 스위트 1회 → main
```

---

## 앵커 배정 (충돌 최소화 — 반드시 지킬 것)

같은 offset에 삽입하면 splice가 순서에 의존하게 된다. **일부러 멀리 떨어뜨려 배정했다.**

| 파일 | **A: y27 trail** | **B: y24 lantern** |
|---|---|---|
| `engine.js` 모듈 블록 | `/* ============ DUCKLING FIELD MODULE (y6` **바로 앞** | `/* ============ TROLLEY FIELD MODULE (y21` **바로 앞** |
| `engine.js` exports | `PARK_BULL_SHIPPABLE, // y25` **바로 뒤** | `_parkLedgeRecovers, // y26` **바로 뒤** |
| `app.js` 렌더 등록 | `PARK_FIELD_RENDER.duck = …` **바로 뒤** | `PARK_FIELD_RENDER.flood = …` **바로 뒤** |
| `engine.test.js` 게이트 | 파일 끝, `Y26-GATES-END` 뒤 | 파일 끝, `Y26-GATES-END` 뒤 |
| `campaign.js` | **절대 금지** | **절대 금지** |

- exports 추가분은 **별도 줄 + 줄 끝 `// y27` 또는 `// y24` 주석**.
- 테스트 게이트는 `/* ==== Y27-GATES-BEGIN ==== */` … `/* ==== Y27-GATES-END ==== */` 마커 필수(y24도 동일).
- **테스트 꼬리만 같은 offset이다** — 불가피하다(테스트는 끝에 붙어야 인덱스가 안 밀린다).
  통합 시 **y27 블록 먼저, y24 블록 나중** 순서로 고정한다. 그래서 y24 세션의 테스트 인덱스는 통합 후 뒤로 밀린다 —
  **게이트 안에 테스트 인덱스를 하드코딩하지 말 것**(어차피 아무 게이트도 안 한다).

---

## 각 코어 세션이 **하지 않을 것** (금지 목록)

1. **`campaign.js`를 열지 않는다.** 슬롯 없이 개발한다.
2. **Task 4(착석)·Task 6(쌍 측정)·Task 7(문서)를 하지 않는다.**
   따라서 `CAMP-CROSS-SWEEP`·`CAMP-SHIP-UNMOVED`·`CROSS-DEMO-SEAM`·`fieldChecked`·`PIN`·`FIELD_SHIPPABLE`을 **건드리지 않는다.**
3. **전체 스위트를 돌리지 않는다.** 40분짜리이고, 통합 세션이 마지막에 1회만 돈다.
   대신 **꼬리 청크**(`TEST_FROM=256`)와 **C11 단독**(`TEST_TO=1`)만 돌린다.
4. **main에 머지하지 않는다.** 브랜치에 커밋만 하고 끝낸다.
5. `PARK_<MECH>_SHIPPABLE` 상수는 **신설하되 `false` 리터럴**로 둔다(미리보기 규약).
   승격용 `_parkXRecovers` 유도는 통합/승격 세션의 일이다.

## 각 코어 세션이 **반드시 할 것**

1. Task 1·2·3·5 + 모듈 게이트(BUILD/HOOKS/READS/SIG/ADMITS 계열).
2. **STOP 게이트**: `admissible` 스윕 seed 1..40. **0/40이면 거기서 중단·보고가 정상 종료.**
3. **공허성 3종 세트**(y26이 확립한 것): ⑴ 시그니처를 퇴화 케이스로 흔들어 전부 거부되는지
   ⑵ 시드 200까지 넓혀도 같은지 ⑶ **바가 실제로 빨개지는 조건을 하나 찾아 목격**.
4. **커밋 직전마다 C11 grep** (아래).
5. 종료 시 **커밋 SHA와 admission 수치**를 보고 — 통합 세션이 그걸로 splice한다.

---

## 두 세션 공통 — y26에서 비싸게 배운 것 중 코어에 걸리는 것

### C11 부분문자열 스캔 (커밋 직전마다)

```bash
for w in document canvas setTimeout; do echo -n "$w: "; grep -c "$w" engine.js; done
sed -e 's/typeof window//g' -e 's/window\.ENGINE//g' engine.js | grep -c window   # 0이어야 함
```
영어 산문 주석이 걸린다. y25는 "a reachable **window**"로, y26은 "the **documented** override"로 걸렸다.
치환어: window → opening/span, documented → sanctioned/recorded, documents → records/notes.
**C11은 1번 테스트라 청크 실행이 전부 건너뛴다** — 반드시 따로 돌릴 것(`TEST_TO=1 node engine.test.js`).

### route mask의 Infinity 함정 — 판별법을 외울 것

`legalMask(P, key, 'route')`로 막은 칸은 **오라클이 영원히 못 고른다**. `parkOracleMove`가
`let bestM = Infinity; … if (m < bestM)`이고(engine.js:7941-7947) 막힌 칸은 메트릭이 `Infinity`라
`Infinity < Infinity`가 거짓이다. **유일한 합법 수여도 `'stay'`가 반환된다.** `oracleCost`로도 못 구한다.

> **판별법**: *"`legalAdd`로 여는 칸을 `legalMask`가 'route'에서도 막는가?"* → 그렇다면 그 수는 죽은 수다.

- **y27(trail)**: `legalAdd` 없음 → **안전**. 벽은 들어갈 일 없는 칸이라 전 도메인 mask가 정답(flood 선례).
- **y24(lantern)**: 계획서가 `legalAdd`를 쓸 가능성이 있다(등불 걸이·빛 게이팅). **설계 시 반드시 이 판별법을 적용할 것.**

### facet을 짓기 전에 `park.deep`을 먼저 써라

세 마음을 가르는 shipped 장치는 facet이 아니라 깊은 밭의 비대칭 가격이다(engine.js:7494-7496):
`fast` 1 · `safe` 24 · `detour` Infinity. y26은 스커트를 `park.deep`으로 표시하는 것만으로 G·C가 갈렸고
계획서가 요구한 G facet을 **아예 짓지 않았다.**

파생 둘:
- deep 주변 1칸이 자동으로 `verge`(safe 8) → **그 줄 위를 걷는 심부름은 조심이 앞선 사람이 못 하는 일**이 되어 C-N이 기하로 갈린다.
- 동료 planner는 deep을 **하드 스킵**하지만(engine.js:7609) `legalAdd(P,key,'mate')`가 그 금기를 덮는다(y14 통행료 문 선례).

### facet이 걷는 이를 세우는 칸은 토큰 칸이면 안 된다

**y26이 0/40이었던 진짜 원인.** 상자를 마지막으로 밀 때 서야 하는 칸이 하필 동료의 계약 보석 자리라,
배려 인격은 계단을 놓아주러 가는 길에 **동료의 보석을 먹었고**, 배려 읽기는 그 보석의 생존으로 게이트되므로
여덟 수를 준비한 밀기 **직전에** 식었다. 토큰 한 칸 이동 → 40/40.

**빌더를 짜고 나서 "facet이 요구하는 칸 집합 ∩ 토큰 칸 집합 = ∅"을 게이트로 박아라.**

**진단법**: admissible이 0/N이고 탤리가 `{sig:N}`이면 시그니처가 아니라 **facet이 발화 못 하는 상태**를 의심하고,
한 시드를 골라 매 수마다 `ctx.live`와 계획 상태를 찍어라. y26은 그 트레이스 한 번으로 9수째 `live=false`가 잡혔다.

### reads 3원칙

`prefer`는 자기 `engaged`로 게이트, **cold면 전체 legal 반환**(`{}`는 거부가 아니라 **무력화** — engine.js:7369-7377 필독).
legal 후보는 `{k, key}` 집합.

---

## 통합 세션 절차 (직렬)

### 1. splice로 합친다 — `git merge` 금지

두 브랜치 모두 base(main) 대비 **순수 삽입**이므로 context 매칭 없이 정확히 정의된다:

```
merged = base 줄들 + 각 브랜치의 삽입 블록을 그 base offset 뒤에 splice
같은 offset의 삽입은 [y27, y24] 순서로 이어붙인다
```

**스크립트가 hunk 헤더(`@@ -a,0 +...`)의 `len === 0`을 검사해 순수 삽입이 아니면 throw하게 만들 것.**
순수 삽입이 아니면 그 브랜치가 금지 목록을 어긴 것이다 — 합치지 말고 보고할 것.

검증: `git diff --stat main`이 **insertions만**인지. deletion이 있으면 한 줄씩 보고 판단.

### 2. 착석 — y27 먼저, 그다음 y24 (각각 따로 커밋)

슬롯당 **다섯 게이트**가 RED로 물린다. **각각 RED를 먼저 목격하고 고칠 것:**

1. `PARK_<MECH>_SHIPPABLE` 상수 신설 + export → 없으면 `slot yNN names an unknown field mechanic`
2. `engine.test.js`의 `FIELD_SHIPPABLE` 맵에 항목 추가
3. `CAMP-SHIP-UNMOVED`의 `PIN` 맵에 항목 추가
4. `CROSS-DEMO-SEAM`의 골든 이후 명단에 이름 추가
   (현재값: `['y16','y17','y18','y19','y20','y21','y22','y23','y25','y26']`)
5. `CAMP-CROSS-SWEEP`의 `fieldChecked` **16 → 17 → 18**

`si`는 **y27=26, y24=27**. 슬롯은 둘 다 `ship:false, open:true`.

### 3. 측정 2건

각각 `_parkYNNRecovers` + `_parkYNNMimicLeaks`(**분리 함수 — 단락하는 술어의 뒷절 0은 "재지 않음"이다**) + `Y NN-SHIP-GATE`.
24시드 × 6인격. **대조군을 같은 탐침으로 나란히**: y22·y26(승격) / y23·y25(미리보기).
분모 검증: `_parkKindPair('m1')`는 `[['G','C']]` 한 쌍 → 6 × 1 × 24 = **144**.

**측정이 좋아도 그 세션에서 flip하지 않는다.** 승격은 별도 커밋(y26이 그랬듯).

### 4. 허브 핍 수리 (22타일에서 8행이 되며 처음 축소)

`app.js` `drawParkHub()`(≈8317), 치수 계산(≈8237-8246), 핍 그리기(≈8254~).
핍 반지름·간격을 타일 변 `u`에 **비례**시킨다(현재 고정 픽셀).
**육안이 막혀 있으니 수치로 검증**: 타일 수 19~24에 대해 `핍 총폭 < u - 여백`을 게이트로 박을 것.
**y27/y24 기능과 분리 커밋.**

### 5. campaign 층 직접 측정 + 전체 스위트 1회(background, ~40분) + main으로 fast-forward

`parkCrossings(1)` 기준선(y26 시점): 21슬롯 13.38초 = **637 ms/슬롯**, fallback 델타 0/0.
슬롯이 23개가 되므로 **델타로** 볼 것.

### 6. 문서 (커밋 금지 — `tutorial`은 gitignore 로컬 전용)

§05·§09·§10 타일 수(21→23), 명단(승격 10 + 미리보기 13), y27·y24 카드 신설·갱신.

---

## 관련 메모리

`agentness-arena-parallel-module-merge`(splice), `agentness-arena-route-mask-infinity-trap`,
`agentness-arena-park-deep-separates-minds`, `agentness-arena-gate-vacuity-and-units`,
`agentness-arena-c11-substring-scan`, `agentness-arena-slow-suite-subagent-stall`,
`agentness-arena-campaign-layer-blindspot`, `agentness-arena-hub-tile-pip-overflow`,
`agentness-arena-concurrent-autonomous-branch-writer`, `y25-bull-branch-state`.
