# y58 흐르는 도로 가독성 개조 — 구현 hand-off

**작성:** 2026-08-05 / code-writer 파이프라인
**상태:** plan 완료, 구현 미착수

## 다음 세션에서 이 블록을 붙여넣으세요

```
아래 계획을 superpowers:subagent-driven-development로 실행해줘.

plan: /Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena/docs/superpowers/plans/2026-08-05-y58-road-legibility.md
spec: /Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena/docs/superpowers/specs/2026-08-05-y58-road-legibility-design.md

모델 배분:
- 구현 서브에이전트: sonnet (plan에 코드가 다 있어 전사 작업에 가깝다)
- 최종 whole-branch 리뷰: opus (SDD Model Selection이 요구하는 최고 체급)
- fix 라운드 4-5: 막힌 구현자보다 한 체급 위

시작 전에 git worktree로 격리하고, master/main에서 바로 구현하지 마.

이 계획 고유의 실행 규칙 다섯:
1. Task 0(기준선)을 절대 건너뛰지 마. /tmp/y58-baseline-*.txt 세 파일이 Task 7·10·14의
   비교 대상이다. 없으면 "고쳤다"를 증명할 수 없다.
2. Task 7(오라클 sha256)이 FAIL이면 Task 8로 넘어가지 마. L1은 물리를 안 건드리는
   것이 완료 정의다.
3. Task 10이 통과하기 전에 Task 11로 넘어가지 마. L2의 admits 수치가 L3 재측정의
   기준선이다. 섞으면 무엇이 좋아졌고 무엇이 나빠졌는지 분리가 안 된다.
4. Task 10에서 CN-DISJOINT가 red가 되면 되돌리지 마. admits가 오르면 그 게이트의
   표본이 같이 커지므로, red는 회귀가 아니라 새 정보다 — 계획의 판정표를 따르고
   그대로 보고해.
5. Task 12에서 "non-null 포켓을 한 번도 못 봤다"가 나오면 실선이 포켓을 전부 죽인
   것이다. 되돌리지 말고 _parkRoadSolidEdge 의 실선 비율(현재 40%)을 낮춰 재측정하고,
   어느 비율에서 포켓이 살아나는지 보고해.
```

## 배경 문서

| 문서 | 경로 |
|---|---|
| office-hours 설계문서 | `/Users/bagjuhyeon/.gstack/projects/iamseungpil-agentness-arena/bagjuhyeon-main-design-20260805-104115.md` |
| 캡처·프로브 (설계 근거) | `/Users/bagjuhyeon/.gstack/projects/iamseungpil-agentness-arena/img/` |
| spec (브릿지 산출) | `/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena/docs/superpowers/specs/2026-08-05-y58-road-legibility-design.md` |
| plan | `/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena/docs/superpowers/plans/2026-08-05-y58-road-legibility.md` |

**주의:** 같은 저장소에 `2026-08-03-y58-road-design.md` / `2026-08-03-y58-road.md`가 있다.
그건 **다른 주제**다 — y58을 처음 만든 문서다. 이번 건은 그 판의 개조다. 섞지 말 것.

## 확정된 Global Constraints

- Node 버전 하한 미선언 — `package.json`에 `engines` 필드가 없다.
- 의존성 0개 — `package.json`에 `dependencies`/`devDependencies`가 없다. `node_modules`엔 `playwright`/`playwright-core`만 있다(캡처 도구 전용). **새 npm 패키지를 추가하지 않는다.**
- `engine.js`는 Node 내장 모듈(`assert`, `fs`)만 쓰고 jsdom 등 DOM 라이브러리를 쓰지 않는다 (C11).
- 캔버스 코드는 `app.js`에만 있다 — 엔진은 캔버스를 건드릴 수 없다 (C11).
- 도로 페인터는 `fillText`/`strokeText` 금지 (ZERO-TEXT).
- 정사각 보드만 허용 (`N: n` 하나, 30여 필드 모듈 공통). L1·L2는 `n = lanes*2+1`(=7)을 그대로 두고, **Task 11(L3)에서만** `n = 12`로 바꾼다. 직사각 보드(`NX`/`NY`)는 어느 층에서도 범위 밖이다.
- `_parkRoadCell`/`_parkRoadBuild`는 persona 매개변수가 없는 순수 값 생성자다 (C1).
- 주기는 6박자(자유 5 + 차단 1) — **어느 층도 이 값을 안 바꾼다.**
- 차선 수는 L1·L2에서 3개로 고정, **Task 11(L3)에서만 5개**로 바뀐다(`PARK_ROAD_LANES`). **Task 1~10에서 이 상수를 건드리면 층 분리가 깨진다.**
- 차단 박자의 전방 폐쇄는 **워커 도메인 전용**이다 — L3가 실선 마스크를 동료에게 걸어도 이 폐쇄는 `who === 'me'`로 남는다. 동료를 얼리는 것과 실선으로 구속하는 것은 다른 장치다.
- `_parkRoadPocket`은 차단 박자의 41.7%에서 `null`이다 — 읽기 전 반드시 진위 검사. **L3는 여기에 null 사유를 하나 더한다(실선 차단).**
- 무작위성은 시드 결정적이어야 한다 (`Y58-ROAD-SEED-PURE`).
- 오라클이 안 쓰는 어포던스는 게이트가 못 본다 — 전용 테스트 필수. 화면 수정 시 오라클 측정(수 시퀀스 + 종료 상태) sha256이 동일해야 한다.
- `TEST_GREP`은 정규식이 아니라 **부분문자열**이다. 파이프(`|`)를 쓰면 안 된다.
- `test:fast`는 fail-fast다 — 한 샤드가 죽으면 나머지를 kill한다. "델타 0" 확인은 실패한 샤드를 개별 재실행해야 한다.
- 린터·포매터 설정 파일이 없다 — 코드 스타일은 기존 파일의 관용구(높은 주석 밀도, 한글 설명)를 따르는 것이 유일한 규율이다.
- 병행 자율 브랜치 라이터가 존재한다 — 머지는 브랜치명이 아니라 불변 SHA로, 직전 재확인한다.
- 새 테스트는 **파일 끝이 아니라 기존 Y58 테스트 블록 근처**(`engine.test.js:15788~16400`)에 넣는다. 파일 끝에 넣으면 앞 샤드가 먼저 죽었을 때 영영 안 돌 수 있다.

이 목록은 SDD가 **모든 task 리뷰어에게 verbatim으로 전달**한다.
값을 바꾸면 리뷰 기준이 바뀐다는 뜻이므로, 수정 시 plan 원본도 같이 고칠 것.

## 미해결 리스크

### spec `## Open Questions`의 잔여 항목

1. **L2 인과가 아직 미증명이다.** office-hours가 본 것은 상관 7/7이지, 인과가 아니다.
   겹침 시드 `{1,8,11,12,15,18,24}`가 admits 탈락 10개에 100% 포함되고 겹치고 통과한
   시드가 0개였지만, 재생성을 넣으면 정말 admits가 오르는지는 **Task 10을 돌려야 안다.**
   admits가 14/24 그대로일 가능성도 실재한다 — 그러면 상관이 우연이었다는 뜻이고,
   그것도 결과다.

2. **`engine.js:22660-22668`의 진단 주석을 고칠지 미정.** 그 주석은 탈락 10개를
   "동료가 자기 홈에서 안 비켜서"로만 설명하는데, 그중 7개는 NPC 동일 차선 시드다.
   Task 10 이후 남는 탈락 시드가 `{5,17,21}`만인지 보고 결정한다. **확인 전에는
   손대지 않는다.**

3. **NPC 재생성 오프셋** — 해소됨(2026-08-05 사용자 결정): `y=0` 고정이 아니라
   시드 결정적 간격(`recycleGap`). 이유는 `y=0`이면 차간 간격이 영구 고정돼 교통이
   메트로놈처럼 읽히고, 그 고정 위상이 지금 고치려는 겹침 결함을 재생성 주기마다
   재현시키기 때문.

7. **L3의 가장 큰 미확인 위험 — 실선이 C-N 쌍을 죽일 수 있다.** 기존
   `_parkRoadLegalMask` 주석이 동료를 안 막은 이유를 명시해 뒀다: "그의 계획이 포켓을
   지나는 것이 이 장치의 전제". 실선이 동료를 가로로 막으면 그가 포켓에 못 가는 박자가
   생기고, 그 박자엔 C-N 쌍이 안 선다. 처방은 셋을 다 넣었다 —
   ⑴ 차단 박자 폐쇄는 워커 전용으로 남긴다, ⑵ `_parkRoadPocket`이 마스크를 물어봐
   못 닿으면 `null`, ⑶ `_parkRoadAdmissible`이 그 시드를 거른다.
   **그래도 `posed`가 게이트 하한 40 아래로 떨어질 수 있다.** 그러면 게이트 실패이자
   이 설계의 반증이다 — 실측 전에는 알 수 없다. **되돌리지 말고 수치를 보고할 것.**

8. **실선 비율 40%는 임의값이다.** `_parkRoadSolidEdge`의 `((h >>> 8) % 5) < 2`가
   그 값이다. 너무 높으면 포켓이 죽고 너무 낮으면 실선/파선 구분이 공허해진다
   (`Y58-ROAD-EDGE-DASH-SOLID`가 전부/전무를 잡는다). Task 12에서 포켓이 전멸하면
   이 값부터 낮춰 재측정한다.

9. **갓길 7열이 죽은 공간이다.** 12×12 중 차선은 5열뿐이라 58%가 벽이다. 선례는
   있다(flood 17×17). 이 판이 "도로"로 읽히려면 갓길이 Task 5의 `arch:'road'`
   장식(가드레일·노견 풀)으로 채워져야 한다 — **L1이 L3보다 먼저 가는 또 하나의 이유다.**

### 계획 수립 중 새로 드러난 리스크

4. **admits가 오르면 `Y58-ROAD-CN-DISJOINT`의 부담이 같이 는다.** 이 게이트는 루프
   첫 줄이 `if (!admits(cell)) continue;`(`engine.test.js:16274`)라 admits 통과 시드에서만
   표본을 모은다. L2가 성공하면 `posed`가 커지고 `assert.strictEqual(disjoint, posed)`가
   **새로 들어온 시드에서도** 성립해야 한다. 새 시드 중 하나라도 C·N이 포함관계면
   **결함을 고쳤는데 게이트가 빨개진다.** 이건 회귀가 아니라 새 정보다 — 전에는 그
   시드를 게이트가 아예 안 봤다. Task 0이 기준선을 박아 두는 이유가 이것이다.

5. **POST 심 공유 호출부를 건드린다.** Task 6 Step 3b가 `app.js:5045`의
   `PARK_FIELD_RENDER_POST[...](st, 0, 0, CELL)`에 `P`를 5번째 인자로 더한다. 기존
   클라이언트 넷(lantern, statue ×2, escape)은 4-매개변수라 무시하는 게 정상이지만,
   Task 6 Step 5가 그 셋을 실제로 재게 되어 있다. **이 계획에서 다른 판에 닿는
   유일한 지점이다.**

6. **오라클 sha256 도구가 새로 만들어진다.** 기존 `tools/oracle-invariance.mjs`는
   `SLOTS`가 라이브+미리보기 목록이라 `ship:false`인 y58이 없다. Task 7이
   `tools/y58-oracle-invariance.mjs`를 새로 쓴다 — 기존 도구와 해시 방식이 다를 수
   있으므로 **두 도구의 값을 서로 비교하지 말 것.** y58 전용 도구의 전/후만 비교한다.

### 게이트 보강 내역 (이 세션에서 문서에 직접 반영한 것)

- **spec `## Testing Strategy` 10번 추가** — CN-DISJOINT 재측정을 L2 완료 정의에 넣었다
  (위 리스크 4). 브릿지 원본에는 없었다.
- **spec `## Success Criteria` L2에 2줄 추가** — CN-DISJOINT 전후 기록, `recycleGap`
  시드 순수성.
- **spec `## Open Questions` 4번 추가** — L3 이월분의 낡은 수치 경고(아래).
- **office-hours 설계문서에 정정 블록 추가** — §L3 성공 기준이 인용한 `CN-DISJOINT`
  "최소 12/24"가 낡았다. 현행은 `assert.strictEqual(disjoint, posed)` + `posed >= 40`이다
  (`engine.test.js:16268-16297`, 커밋 `3a29ea0`). 12/24는 걸음을 인격 오라클로 바꾸기
  **전**의 값이고, 그 테스트 주석 자신이 "옛 걸음에서는 12/24가 green이었는데 오라클이
  지나는 81개 상태에서는 서로소가 0이었다 — 게이트가 도달하지 않는 상태 가족을 인증하고
  있었다"고 적어 뒀다.
- **plan self-review에서 Task 6 시그니처 결함 수정** — POST 심이 `P`를 안 넘긴다는 걸
  초안이 놓쳤다(위 리스크 5).

### 범위 — 요청 열 가지가 전부 들어 있다 (이월 없음)

| 사용자 요청 | Task |
|---|---|
| 도로 상하 12칸 | 11 |
| 장애물이 동작하게 | 8 |
| 자동차 지우고 다른 색 에이전트로 | 3 |
| 도로 진행 중 중간중간 나오게 | 8 (트레드밀 재생성) |
| 빨간 블록이 뭔지 모르겠다 | 2 |
| 신호등처럼 보이게 | 1 |
| 5칸 모두 차선으로 | 11 (+ 5: 갓길이 공원 벤치로 안 떨어지게) |
| 깜빡이 화살표 | 6 |
| 게임 중 실선이 나오게 | 4 (L1 화면) → 11 (모서리 + 동적) |
| 눈에 xx 한 위험 에이전트 | 13 |

### 실선이 동료도 구속한다 — 확정 (2026-08-05 사용자 결정)

**구속하는 것과 얼리는 것을 나눴다:**

| 마스크 | 대상 | 근거 |
|---|---|---|
| 차단 박자 전방 폐쇄 (기존) | `'me'` **전용** | 동료까지 얼리면 "실선 구속"이 아니라 다른 장치다. 기존 주석이 지킨 전제("그의 계획이 포켓을 지난다")를 이유 없이 깨지 않는다 |
| 실선의 가로 차단 (신규) | `'me'` **와** `'mate'` | 도로 규칙은 사람을 안 가린다 |

배선은 이미 있다 — 심 계약이 두 도메인을 명시하고(`engine.js:7389` "ASKED IN TWO
DOMAINS ONLY: 'me' and 'mate'"), 선례가 둘이다: y8 통나무("THE LOG IS A WALL FOR HIM,
NOT FOR YOU", `engine.js:12260`)와 얼림 마스크(`engine.js:11692`).
`_parkCompanionStep`은 `plan.stuck`이면 계약·모드를 유지한 채 멈춘다 — **동료가 죽거나
은퇴하지 않고**, 길이 다시 열리면 그 자리에서 재개한다.

Task 11이 이 비대칭을 두 게이트로 못 박는다: `Y58-ROAD-SOLID-BINDS-BOTH`(실선은 양쪽)와
`Y58-ROAD-GATE-CLOSES-WALKER-ONLY`(차단 박자는 워커 전용). **둘을 같이 안 재면
"동료도 구속한다"를 구현하다 실수로 동료를 얼려도 아무도 모른다.**

## 검증 상태

- GATE 1 (office-hours 산출물 계약) 통과
- GATE 2 (브릿지 spec 5개 블록 + 출처 표기) 통과
- GATE 3 (plan의 SDD 파싱 가능성) 통과

게이트를 다시 돌리려면:

```bash
bash ~/.claude/skills/code-writer/scripts/gate.sh 3 "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena/docs/superpowers/plans/2026-08-05-y58-road-legibility.md"
```
