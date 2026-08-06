# README 공원 스위트 현행화 — 설계 (2026-07-23)

## 문제

`README.md`는 **더 이상 존재하지 않는 빌드**를 설명한다:

- "온라인 2인 데모 … WebRTC/PeerJS P2P" — 현행 빌드는 **순수 싱글플레이 공원 스위트**다
  (`index.html:122-125` 주석이 명시: *"pure single-player bundle … No backend / no transport"*).
- `net.js` / `net.test.js` 로드·테스트 절차 — **두 파일 모두 워킹트리에 없다.**
  로드 체인은 `engine.js → campaign.js → app.js` (`index.html:126-128`).
- "규칙 = 페르소나(상시 deontic 금제 3종)" — park 스위트의 페르소나는
  **G/C/N 세 동기에 대한 숨은 우선순위 순서 6종**으로 진화했다
  (`engine.js` `_PARK_ORDERS`). deontic 금제는 레거시 모델.
- "방 만들기/코드 입장" 사용법 — 현행 흐름은 **▶ 지켜보기 → ⌨ 플레이 → 리포트**
  (`index.html:38`, `#howto`).

첫 방문자가 README만 읽으면 앱을 실행조차 못 한다(방 코드가 없다). 문서 표류가
신뢰 비용이 되기 전에 현행화한다.

## 원칙

1. **HF Space front-matter는 보존한다** (title/emoji/sdk 등 — 배포 계약).
2. **수치·목록은 코드에서 실측한 값만 적고 측정 기준일을 병기한다**
   (tutorial redesign 계획과 같은 규율). 게임 수는 `PARK_CROSSINGS`의
   `ship:true` / `open:true` 카운트에서 온다.
3. **논문 주장(모두 유지):** agentness = Discovery × Maintenance(승패와 직교),
   숨은 규칙 비고지·기억 귀납, C1(숨은 규칙은 관측 직렬화에 절대 미포함 —
   `agent_harness.js:10-31`).
4. **새로 설명해야 할 현행 개념:** 크로싱(demo 다리 ↔ play 다리, 메커니즘 전이
   anti-mimicry), 페르소나 = G/C/N 순서 6종, ship 게이트(측정 승격) 문화,
   외부 AI 에이전트용 `agent_harness.js`.
5. 레거시(P2P) 서술은 **삭제**하되, 진화 이력은 한 줄로 남긴다
   (`docs/superpowers/plans/`가 날짜순 진화 로그라는 포인터).

## 비목표

- index.html/코드 변경 없음. 문서만.
- tutorial/index.html(로컬 전용)과의 중복 설명 없음 — README는 저장소/Space의 얼굴,
  튜토리얼은 도감.
