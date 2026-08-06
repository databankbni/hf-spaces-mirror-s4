# README 공원 스위트 현행화 — 구현 계획 (2026-07-23)

**설계:** `docs/superpowers/specs/2026-07-23-readme-park-refresh-design.md`
**파일:** `README.md`만 수정.

## Task 1: 실측

- [ ] `PARK_CROSSINGS`에서 `ship: true` / `ship: false, open: true` 수를 grep으로 센다
      (손으로 쓰지 않는다). y33 슬롯이 먼저 들어가면 그 이후 값을 쓴다.
- [ ] 로드 체인·빌드 없음·백엔드 없음을 `index.html:122-128`에서 재확인.
- [ ] 테스트 명령이 `node engine.test.js` 하나뿐임을 확인 (`net.test.js` 부재).

## Task 2: 본문 교체

- [ ] front-matter(1~9줄) 유지.
- [ ] 제목/부제: "온라인 2인 데모" → 싱글플레이 공원 스위트.
- [ ] "어떻게 노나": 방 코드 절차 삭제 → ▶ 지켜보기 → ⌨ 플레이 → 리포트 3단계
      (`index.html:38` 문구와 정합).
- [ ] "핵심 설계": C1 유지(문구는 agent_harness 기준으로 갱신) ·
      페르소나 = G/C/N 순서 6종 · 크로싱/anti-mimicry · ship 게이트 문화 ·
      agentness = D×M 직교(유지).
- [ ] "구조/테스트": engine → campaign → app 체인, `agent_harness.js`,
      `node engine.test.js`.
- [ ] 진화 한 줄 + `docs/superpowers/plans/` 포인터.

## Task 3: 검증

- [ ] README에 적힌 모든 파일명이 워킹트리에 실재하는지 `ls`로 확인.
- [ ] README에 적힌 게임 수 = grep 카운트와 일치 확인.
- [ ] `node engine.test.js` 여전히 통과(문서 변경이므로 형식적 확인).
