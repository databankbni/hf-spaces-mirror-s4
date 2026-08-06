# 다음 세션 킥오프 프롬프트

아래 블록을 통째로 복사해 새 세션의 첫 메시지로 붙여 넣으세요.

---

```text
docs/superpowers/plans/2026-07-29-session-repair-and-separation-map.md 계획을
superpowers:subagent-driven-development 방식으로 실행해줘.

진행 규칙:

1. 시작 전에 계획 문서 전체를 읽고, Global Constraints를 그대로 따를 것.
   특히: 전체 스위트(node engine.test.js)는 301개 약 32분 실측이므로 포그라운드
   완주 금지(background + 로그 감시), 청크는 TEST_FROM/TEST_TO 사용.

2. 브랜치 확인부터: 체크아웃이 integrate/all-0729인지 git branch --show-current로
   확인하고, 다르면 멈추고 보고할 것. 커밋 전마다 HEAD가 내가 아는 SHA에서
   움직이지 않았는지 재확인(병행 자율 브랜치 라이터 전례).

3. 태스크 순서: Task 1(PARK-SESSION-SMOKE 게이트) → 결과에 따라 Task 2 또는
   Task 3 → Task 4(tools/separation-map.mjs) → Task 5(판정 메모).
   Part A와 Part B는 독립이므로, Task 3이 진단에서 길어지면 Task 4를 병렬
   서브에이전트로 먼저 돌려도 된다.

4. STOP 지점 두 곳을 반드시 지킬 것:
   - Task 2에서 헤드리스·브라우저 양쪽 다 재현 실패 시: 수정하지 말고
     "어떤 조작 경로에서 10판이 안 돌았는지" 나에게 물을 것.
   - Task 5 완료 시: 폐기·확정 실행 금지. 세 목록(폐기 후보 / 수리 후보 /
     커버리지 공백)만 보고하고 내 결정을 기다릴 것.

5. 수치 검증 습관: 새 게이트가 처음부터 green이면 비공허성부터 재고, 실측값을
   (단위·시드 범위 포함) 게이트 주석에 기록. 분리 지도 결과는 기존 실측
   (y22·y26·y8·y17 = 24/24 계열, y29 = 0/24, y54 = 11/24 부근)과 대조하고,
   어긋나면 도구 산식(undecided.byPair 해석)을 먼저 의심할 것.

6. 문자 공간 주의: 쌍 표기는 코드 공간(GC/GN/CN)을 쓴다. 코드 N = 논문 D(배려),
   코드 D = 논문 N(미측정 꼬리). 논문 문자와 섞지 말 것.

7. 보고는 한국어 존댓말, 기술 식별자는 원어. 각 태스크 완료마다 한 단락씩
   중간 보고, 마지막에 커밋 SHA 목록과 남은 리스크 요약.
```

---

## 참고 (프롬프트에 안 넣어도 세션이 스스로 찾는 것들)

- 계획 본문: `docs/superpowers/plans/2026-07-29-session-repair-and-separation-map.md`
- 배경 설명 문서: `tutorial/separation-battery.html` (분리 배터리 문답, 로컬 전용)
- 논문: `On_the_Measure_of_Agentness.pdf` (Σ* 정의는 3.2절·표 7, 검증은 표 2)
- LLM 하네스 후속 스펙: `docs/superpowers/specs/2026-07-28-llm-park-harness-design.md`
