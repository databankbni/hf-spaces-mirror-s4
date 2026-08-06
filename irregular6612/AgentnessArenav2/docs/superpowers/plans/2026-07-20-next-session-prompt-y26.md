> ⚠️ **SUPERSEDED (2026-07-22)** — 세션을 하나만 돌린다면 `2026-07-22-next-session-prompt-y26.md`(단독 완주판)를 쓰세요.
> 이 판은 y24·y25·y26·y27 **네 세션이 동시에 도는 병렬 배치** 전용이며, 그 배치는 실현되지 않았습니다(y25만 단독 완주해 머지됨).
> 여러 세션을 정말 동시에 돌릴 때만 이 파일을 쓰세요.

# 다음 세션 시작 프롬프트 — y26 한 방향 턱 (ledge) · 병렬 모드 (모듈 코어만)

아래 블록을 그대로 새 세션 첫 메시지로 붙여넣으세요.
**병렬 배치**: y24·y25·y26·y27 네 세션이 동시에 돌 수 있다. 이 세션은 **모듈 코어만** 짓고, 착석·측정·문서는 통합 세션(`2026-07-20-next-session-prompt-y2x-integration.md`)이 직렬로 처리한다.

---

superpowers:subagent-driven-development 스킬로 다음 plan을 실행해줘 — 단, **Task 1·2·3·5만** (Task 4 착석·Task 6 측정·Task 7 문서는 통합 세션 몫. 이 세션에서 절대 하지 말 것):

- **Plan**: `docs/superpowers/plans/2026-07-20-y26-ledge-commit.md`
- **아이디어 원본**: `docs/tutorial/index.html` §10의 y26 카드 (정정 2건 포함: 상자는 액션-이동 자체 구현, 낙하 착지 ♥−1)
- **브랜치**: `feat/y26-ledge` — y23이 main에 머지되어 있으면 그 main에서, 아니면 현재 main에서 분기. main 직접 커밋 금지. **이 세션은 머지하지 않는다** — 종료 시 브랜치 HEAD SHA만 보고.

## 병렬 모드 규칙 (일반 규칙보다 우선)

1. **공유 경합 지점 접근 금지**: ⑴ `campaign.js`는 어떤 커밋에도 포함 금지(임시 슬롯은 원복 후 `git diff --stat` 확인) ⑵ F-게이트 기대값(engine.test.js 100-233) 수정 금지 ⑶ **전체 스위트 실행 금지** — 꼬리 청크(`TEST_FROM=234 node engine.test.js`)만(4세션 CPU 공유).
2. **삽입 앵커**:
   - engine.js: y26 ledge 블록은 **`/* ============ FIRE FIELD MODULE (y17` 헤더 줄 바로 앞**(계보인 carry/y16 모듈 뒤). 헤더는 `/* ============ LEDGE FIELD MODULE (y26 "한 방향 턱", plan 2026-07-20) ============ */`.
   - app.js: `PARK_FIELD_RENDER.carry = ...` 등록 줄 **바로 뒤**.
   - engine.test.js: 파일 끝, `/* ==== Y26-GATES-BEGIN ==== */` … `/* ==== Y26-GATES-END ==== */` 마커 필수.
   - `module.exports` 추가분은 별도 줄 + `// y26` 주석.
3. **육안 검증 (Task 5)**: campaign.js에 y26 슬롯 한 줄 **임시** 추가(si 아무 큰 수) → 브라우저에서 확인 → **원복**. 확인 항목: 시연 상자(→패드)와 플레이 상자(→턱)가 **같은 그림**인지(함정의 시각 성립), 낙하 후 되오르기 불가, 상자를 턱으로 밀면 계단 생성 + 동료 등반.
4. **종료 보고**: ⑴ Y26 게이트 3종(BUILD/MOVES/READS) green ⑵ 스모크 스윕 admissible n/40 + `_PARK_LEDGE_WHYS` 탤리(0/40이면 STOP — 중단·보고가 정상 종료) ⑶ 임시 슬롯 육안 결과 ⑷ campaign.js 미변경 증빙 ⑸ **브랜치 HEAD SHA** ⑹ **G-좁힘 facet 리뷰 결과**(아래) 명시.

## plan 실행 시 유지되는 게임 규칙 (요약 — 상세는 plan)

- **엔진 제약 3건을 모든 서브에이전트에게 반복 전달**: 칸 단위 route mask(방향 간선 불가 → 스커트 밴드) · legalAdd는 벽을 못 연다(경계는 벽이 아닌 mask 칸) · field 보드는 push 모듈 병용 불가(상자는 y3식 액션-이동). 모르는 구현자는 잘못된 지름길로 빠진다.
- **액션-이동 두 함정**: deep-entry 선과금은 의도(xp 합치 — 되물리지 말 것, engine.js:7330-7340); P.prev 불신(engine.js:7341-7344).
- **낙하 ♥−1은 모듈 자체 부과**(스커트를 park.deep에 넣지 않음) — 이게 없으면 G·C가 낙하에 합의한다(y6형 지대, 이 설계의 존재 이유).
- **reads 3원칙** + **G-좁힘 리뷰 포인트**: G facet의 낙하-인지 BFS는 "legal set의 부분집합 선택(좁힘)이지 route 확장(넓힘)이 아님"을 번들 주석과 리뷰에서 이중 확인 — 낙하 수는 legalAdd로 legal에 이미 있다(add:true).
- **red-first**: 게이트 FAIL 목격 후 구현.

## 배경 (1분 요약)

새 field 모듈 `ledge` — 13×13이 상단·하단 두 단, 경계는 **스커트 밴드**(me/mate/route 전 도메인 mask). 림 위에서만 발밑 스커트가 legalAdd('me')로 열림(=낙하, 실제 이동, ♥−1, `dyn.ledge.hops` 기록) — 되오르기는 mask가 막아 **일방통행이 칸 단위로 성립**. 경사로(2칸 폭, 깊은 밭 띠 통과)가 상시 열린 대체로. 상자 1개는 액션-이동으로 밀리고, 스커트로 떨어지면 `dyn.ledge.stairs` 계단(동료의 유일한 등반 지름길 — 내 쪽/그의 쪽 선택이 y16 돌의 직계). 동료 station 하단·계약 보석 상단·retire 하단. C-N: 동료 쪽 계단 자리는 깊은 밭 가장자리(미는 사람이 비용). 계보 실물: field 계약 engine.js:7256-7410(legalAdd 7305-7323, onEnter 과금 7330-7344), y3 legalAdd/onEnter engine.js:11624-11661, y8 reads 관용구 engine.js:12276-12313. 관련 메모리: `agentness-arena-gate-vacuity-and-units`, `agentness-arena-slow-suite-subagent-stall`, `agentness-arena-capture-recipe`, `agentness-arena-parallel-module-merge`, `agentness-arena-next-game-candidates`.

---

*작성: 2026-07-20 세션 (병렬 모드 개정판 — 원판의 단독 실행 규칙을 대체). 이 파일은 실행 세션이 시작되면 삭제해도 된다.*
