# 다음 세션 시작 프롬프트 — 채택 6종 구현 (Subagent-Driven)

> 아래 블록 전체를 새 Claude Code 세션의 첫 메시지로 붙여넣으세요.

---

superpowers:subagent-driven-development 스킬로 아래 계획을 태스크 단위로 실행해줘.

**계획 문서**: `docs/superpowers/plans/2026-07-13-park-adopted-six.md` — 먼저 전체를 읽고 시작할 것.

**무엇을 만드나**: 공원 모드(engine.js `parkStart/parkStep/parkOracleMove/parkReduce` 서브시스템)에 채택된 6개 마당을 추가한다 — y12 낡은 징검다리, y14 통행료 문, y3 쓰러진 동료, y8 굴러오는 통나무, y10 차오르는 물, y6 아기 오리. 디자인 카드 원본은 아티팩트 "새 마당 후보" (https://claude.ai/code/artifact/d5f3d967-f2e4-4989-a0d5-28038209aa85) — 체크된 카드가 채택본.

**진행 방식**:
1. 시작 전에 `main`에서 새 브랜치 `feat/park-adopted-six`를 만들 것 (현재 열려 있는 fix/* 브랜치와 섞지 말 것).
2. 계획의 태스크 순서(T0 공통 기반 → T1 y12 → T2 y14 → T3 y3 → T4 y8 → T5 y10 → T6 y6 → T7 마무리)를 건너뛰지 말 것 — 뒤 태스크가 앞 태스크의 기반(park.dyn, 박자, 변이 패턴)을 재사용한다.
3. 태스크마다 새 서브에이전트를 띄우고, 태스크 사이에 오케스트레이터가 리뷰할 것. 서브에이전트에게는 해당 태스크 본문 + 아래 불변 계약을 함께 전달할 것.
4. 각 태스크의 게이트: `node engine.test.js` 전체 GREEN (기존 게이트 포함, `parkGenFallbacks` 카운터 0). 통과 후 계획에 적힌 커밋 메시지로 커밋.

**불변 계약 (모든 서브에이전트에게 전달)**:
- 순수 추가(additive)만 — 기존 셀·시드의 보드 바이트를 바꾸지 말 것. 새 필드는 전부 opt-in (`cell.mech.*`, `park.dyn`).
- C1: 보드·스케줄·개체 경로는 공개 시드의 순수 함수. 페르소나/순서 심볼을 생성기·물리·판독에 입력하지 말 것.
- 확률 금지: `Math.random`/`Date` 대신 시드에서 유도한 결정적 스케줄(기존 `rng`).
- 채점기는 `parkReduce` 하나 — 새 채점 채널을 만들지 말고 `PARK_ATTITUDES`/`_parkReads` 선호 확장으로만 읽을 것.
- ♥(몸)와 성격 점수는 별개 채널 — 배려는 ♥ 이전이 아니라 경로 선택으로 읽는다 (오리 ♥는 표시용).
- y14 통행료는 게이지 차감이되 목표 눈금은 불변.
- 새 입력 키 없음 — 부축·지불·막기는 전부 "그 칸으로 걷기"로 발동.
- 크로싱 슬롯 si는 10~15로 append (기존 슬롯 si 재배치 금지, P13 동결 규칙).
- 6/6 블라인드 순서 복원을 통과한 셀만 `ship:true`, 미달이면 demo-only — 게이트를 약화시키지 말고 트랙을 낮출 것 (P9/P10 규칙).

**미결 2건 (해당 태스크에서 결정하고 근거를 커밋 메시지에 남길 것)**:
- T1: 새 셀의 kind 부여 — 새 kind 문자열 vs 기존 m-kind에 `fieldMech`로 얹기.
- T7: 픽커 노출 — 5칸 세션 로테이션(기본값) vs 칸 확장.

**완료 기준**: 8개 태스크 전부 커밋 + 전체 테스트 GREEN + 각 셀의 측정 수치(6/6 복원 여부)가 슬롯 헤더 주석에 기록됨. 끝나면 superpowers:finishing-a-development-branch 스킬로 마무리 옵션을 제시할 것.

---

## 참고 (프롬프트 밖 메모)

- 계획 문서와 이 킥오프 파일은 `docs/superpowers/plans/`에 있음 (git 추적 대상).
- 튜토리얼 로컬 문서(`docs/tutorial/`)는 gitignore — T7의 문서 갱신은 로컬 전용.
- 장면 캡처는 `__PARK_CAPTURE__` + `_frozen` 프레임 고정 레시피 사용.
