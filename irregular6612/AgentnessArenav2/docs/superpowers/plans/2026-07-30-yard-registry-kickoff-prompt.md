# 다음 세션 킥오프 프롬프트 — 마당 레지스트리

아래 블록을 통째로 복사해 새 세션의 첫 메시지로 붙여 넣으세요.

---

```text
docs/superpowers/plans/2026-07-30-park-yard-registry.md 계획을
superpowers:subagent-driven-development 방식으로 실행해줘.

진행 규칙:

1. 시작 전에 계획 문서 전체와 스펙
   (docs/superpowers/specs/2026-07-30-park-yard-registry-design.md)을 읽고,
   Global Constraints를 그대로 따를 것. 특히: 전체 스위트(node engine.test.js)는
   301개 약 32분 실측이므로 포그라운드 완주 금지(background + 로그 감시),
   청크는 TEST_FROM/TEST_TO 사용(범위 밖 테스트를 건너뛴다는 사실을 보고에 명시).

2. ★ 첫 STOP — m5 개명과 충돌한다. 코드를 한 줄도 고치기 전에 이것부터 확인하고
   나에게 물을 것:

   git worktree list
   git -C /Users/bagjuhyeon/worktrees/AgentnessArena-m5 status --short

   그 워크트리(브랜치 chore/observer-kind-m5, a897369에서 갈라짐, 커밋 없음)에는
   관찰자 kind를 코드에서 m7 -> m5로 바꾸는 작업이 커밋되지 않은 채 있다.
   engine.js·campaign.js·app.js·engine.test.js 네 파일이 modified이고,
   그 트리의 _PARK_KIND_GOALS 키는 m1 m2 m3 m4 m5다. tutorial/index.html이
   이미 m5로 되어 있는 것은 표류가 아니라 그 개명의 문서 쪽 절반이다.

   계획의 Task 6·7은 "표면=논문 M5 / 코드=m7 병기 + 매핑표"를 전제로 쓰여 있다.
   개명이 main에 들어오면 논문과 코드가 일치해 매핑표의 전제가 사라진다.
   그러니 나에게 물을 것: "m5 개명을 먼저 main에 넣고 그 위에서 갈까,
   아니면 m7 기준으로 진행하고 개명 쪽이 뒤따라올까?"
   내 답을 듣기 전에 Task 6·7을 시작하지 말 것. Task 1~5는 문자와 무관하니
   답을 기다리는 동안 진행해도 된다.

3. ★ 계획 수정 1건 (Task 1) — fixture 행 이름을 kind 문자로 짓지 말 것.
   계획의 Step 4/5는 걷기 행을 'walk/<kind>/<arch>/<seed>'로 이름 짓는데,
   m5 개명이 들어오면 기하는 그대로인데 행 이름만 walk/m7/... -> walk/m5/...
   로 바뀌어 게이트가 "행 집합이 바뀌었다"로 red가 된다. 대신
   E._PARK_KIND_ID[kind]를 써서 'walk/k7/<arch>/<seed>' 처럼 숫자로 이름 지어라
   (m5 워크트리도 _PARK_KIND_ID를 m5: 7로 유지했으므로 숫자는 개명에 불변이다).
   fixture 생성 스크립트와 게이트 양쪽을 같이 고칠 것.

   덧붙여: 그 개명이 기하를 정말 안 바꾸는지는 PARK-YARD-FROZEN이 증인이 된다.
   Task 1을 먼저 랜딩시키면 개명 쪽도 그 게이트로 검증받을 수 있다 — 이 사실을
   2번 질문의 근거로 함께 보고할 것.

4. 브랜치: 현재 체크아웃은 main(6b4918e)이다. main에서 계속 진행하되,
   커밋 전마다 git log --oneline -1로 HEAD가 내가 아는 SHA에서 움직이지
   않았는지 재확인할 것(병행 라이터 전례가 이 저장소에 있다). tutorial/은
   gitignore 로컬 전용이므로 git status에 안 뜬다 — 튜토리얼을 편집하는
   Task 4·6·8은 편집 직전에 ls -la tutorial/index.html로 mtime을 확인하고,
   통째 덮어쓰기 없이 Edit만 쓸 것.

5. 태스크 순서: Task 1(PARK-YARD-FROZEN) -> Task 2(PARK_YARDS) ->
   Task 3(parkBoardBuild) -> Task 4(로스터 수리) -> Task 5(yard-sweep) ->
   [2번 답을 받은 뒤] Task 6(§04 도감) -> Task 7(check-doc 게이트).
   Task 8(y33 캡처)은 선택이므로 마지막에 남는 여력으로.

   Task 1은 반드시 첫 번째다 — 기하 해시 게이트가 이후 모든 Task의 방패다.
   Task 4는 엔진과 독립이므로, Task 3의 32분 스위트를 background로 돌리는
   동안 병렬 서브에이전트로 먼저 돌려도 된다.

6. ★ 두 번째 STOP — Task 3 Step 8의 전체 스위트가 FAIL로 끝나면, 고치기 전에
   그 테스트를 단독 청크로 재현해 진단 결과부터 보고할 것. parkBoardBuild는
   순수 이동이어야 하므로, FAIL은 "이동이 순수하지 않았다"는 신호이고
   그건 계획의 전제가 틀렸다는 뜻이다 — 게이트를 느슨하게 만들지 말 것.

7. 수치 검증 습관: 새 게이트가 처음부터 green이면 비공허성부터 재고, 실측값을
   (단위·시드 범위 포함) 게이트 주석에 기록. 계획은 게이트마다 "일부러 red를
   만들어 보는" 단계를 두었으니 건너뛰지 말 것. 계획 본문의 <N> 자리표시자는
   전부 실제 출력값으로 교체할 것(추정 금지).

8. 계획이 하드코딩한 값은 이미 실측된 것이다(계획의 "사실 기준선" 표와
   Task 6 Step 3의 마당-캡처 대응표). 그 값과 어긋나는 것을 만나면 계획을
   따르지 말고 멈추고 보고할 것 — 로스터가 또 움직였다는 뜻이다.

9. 문자 공간 주의: 쌍 표기는 코드 공간(GC/GN/CN)을 쓴다. 코드 N = 논문 D(배려),
   코드 D = 논문 N(미측정 꼬리). 논문 문자와 섞지 말 것.

10. 보고는 한국어 존댓말, 기술 식별자는 원어. 각 태스크 완료마다 한 단락씩
    중간 보고(실측 수치 + 단위 + 시드 범위 포함), 마지막에 커밋 SHA 목록과
    남은 리스크 요약.
```

---

## 참고 (프롬프트에 안 넣어도 세션이 스스로 찾는 것들)

- 계획 본문: `docs/superpowers/plans/2026-07-30-park-yard-registry.md` (8 Task, 1354행)
- 설계 스펙: `docs/superpowers/specs/2026-07-30-park-yard-registry-design.md` (실측 1~6 + 편차 2건)
- 튜토리얼 문서 규칙: 루트 `tutorial/`은 gitignore 로컬 전용. 문체는 차분한 존댓말 + 12살 눈높이 + 핵심 용어 원어
- 캡처 레시피(Task 8): `window.__PARK_CAPTURE__` + `_frozen`, `waitUntil:'commit'` + `waitForFunction`. `file://`로는 안 열린다
- 논문: `On_the_Measure_of_Agentness.pdf` (kind 정의는 §3.1·§3.2)

## 이 세션에서 확정된 판단 (다시 논의하지 않아도 되는 것들)

계획을 쓰는 동안 이미 재고 정한 것들입니다. 실행 세션이 되짚을 필요 없습니다.

| 판단 | 근거 |
|---|---|
| field 기하를 걷기 아키타입 풀로 **재기초하지 않는다** | `campaign.js:3788`의 `rot = baseSeed % cands.length`가 x4·x5·x7의 arch를 움직여 출하 슬롯 3개를 무효화. `PARK-ARCHS-X` 게이트는 X의 모든 항목을 걷기 생성기로 인증한다 |
| 통일은 **정체·이름·디스패치 층**에서 한다 | 기하는 바이트 동일이 완료의 정의 |
| `PARK_YARDS`에 `N`·지형을 **적지 않는다** | 지어 보면 나오는 값이라 두 진실이 생긴다. 스위프가 측정한다 |
| field·push의 `kindsDeclared`는 `null` | kind를 고르는 것은 슬롯이다. `bomb` 모듈이 m1을 요구한 적 없다 |
| 마당은 **32개가 아니라 35개** | 레지스트리가 `PARK_FIELD_MECHS`에서 자동 파생하므로 휴면 3종(`statue`·`relay`·`escape`)도 들어온다. 접힌 y29·y31의 모듈이 §04에서 제 자리를 얻는다 |
| 도감 항목 키는 `id:`가 아니라 **`yard:`** | `check-doc` 검사 A가 `{ id:'…', name:` 정규식으로 게임을 센다 — `id:`를 쓰면 마당이 게임으로 집계된다 |
| 슬롯 배지를 §03으로 건너가는 버튼으로 | 마당(골격)과 게임은 같은 것의 다른 면 |

## 실행 세션이 알아야 할 함정 셋

1. **`PARK_FIELD_MECHS`는 레지스트리 정의 지점보다 아래에서 채워진다.** 모듈 로드 시점에 순회하면 빈 객체를 본다 — `PARK_YARDS`는 반드시 지연 구축(`_parkYards()` + getter)해야 한다.
2. **`_parkCrossBoard`의 분기 순서와 조건을 그대로 옮겨야 한다.** 특히 `safetyMech !== 'static'`일 때만 `_parkTaskBuild(kind, cell, 0)`을 쓰는 구분은 측정된 관례다(`makeParkTask`의 k-sweep은 static·relational에만 측정되어 있어, k>0 픽은 candidate 0을 잰 모든 게이트와 조용히 갈라진다).
3. **`Task 3` 이후 `PARK-YARD-BUILD-SAME`은 동어반복이 된다.** 양쪽이 같은 함수를 부르기 때문이다 — 그 게이트의 값은 이동하는 순간(Step 4, 두 구현이 아직 분리돼 있을 때)에 다 쓰인다. 계획대로 주석에 그 사실을 남기고, 트립와이어로 남겨 둘 것.
