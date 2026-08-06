# 다음 세션 킥오프 프롬프트 — plaza 광장 신호수 (y19 관제탑의 발전)

아래 블록을 통째로 복사해 새 세션의 첫 메시지로 붙여 넣으세요.

---

```text
docs/superpowers/plans/2026-08-03-plaza-plan.md 계획을
superpowers:subagent-driven-development 방식으로 실행해줘.

진행 규칙:

1. 시작 전에 계획 전체와 스펙
   (docs/superpowers/specs/2026-08-03-plaza-control-design.md)을 읽고 Global
   Constraints를 그대로 따를 것. 스위트는 포그라운드 완주 금지 —
   npm run test:fast(샤딩)를 쓰고, 단일 조준은 TEST_GREP='PLAZA' node
   engine.test.js. 계획 본문의 TEST_FROM/TEST_TO 청크 지시는 전부 이 조준으로
   대체해도 된다(런타임 인덱스를 grep으로 추정하는 것만 금지).

2. ★ 첫 확인 — 로스터가 계획 작성 이후에도 움직인다(작성 당일에만 HEAD가
   1588c06 → a1a86b6으로 전진했고 y58 road가 착석 중이다). 코드를 고치기 전에
   이 넷을 재도출해서 보고할 것:

   git log --oneline -1
   grep -o "si: [0-9]*" campaign.js | awk '{print $2}' | sort -n | tail -1
   grep -o "id: *'y[0-9]*'" campaign.js | sort -u | tr '\n' ' '
   node -e "const E=require('./engine.js');console.log(Object.keys(E.PARK_FIELD_MECHS).length)"

   계획 작성 시점(2026-08-03 23:0x) 값: si 최대 39 · y59 빈칸 · 메커닉 22종.
   y59가 쓰였으면 다음 빈 번호로 갈아끼우고(계획·스펙의 y59 표기 전부),
   si는 재도출값 +1. 병행 라이터가 상주하므로 커밋 직전마다
   git log --oneline -1로 HEAD를 재확인하고, git worktree list의 남의
   워크트리는 건드리지 말 것.

   그리고 베이스라인부터 판정할 것: npm run test:fast가 분기 커밋에서
   green인지 먼저 잰다. 2026-08-04 00시대 실측 — 0d09afb에서 shard 3 red,
   CAMP-SHIP-UNMOVED "14 !== 18" (engine.test.js:7912) — 병행 y58 세션의
   중간 커밋 상태다. red면: 최신 main이 고쳤는지 확인해 green 커밋에서
   재분기하거나, red가 plaza 무관(y58의 것)임을 기록하고 진행하되 Task 9
   판정에서 "내가 만들지 않은 red"를 델타로 구분할 것.

3. ★ 절대 규칙 둘 —
   (a) 엔진 본문 0줄. plaza는 PARK_FIELD_MECHS 등록만으로 엔진에 닿는다
       (export 블록에 이름 추가는 본문 수정이 아니다).
   (b) 클릭·드래그·원격 일괄 토글 편의 기능 절대 금지. 커서의 출퇴근이
       게임이다(스펙 §2-⑥) — "편의 개선"으로 이걸 지우면 판이 죽는다.

4. ★ 첫 STOP — Task 4 falsifier 판정. bots/doublebind 스윕을 돌리고 계획의
   판정표 어느 행에 해당하는지 수치와 함께 보고한 뒤 멈출 것. 특히:
   - patience(Task 5)는 판정이 "전부-닫기 봇이 greedy ≥"일 때만 짓는다.
     조건을 무시하고 미리 지으면 스펙 §5의 존재 이유가 사라진다.
   - double-bind < 3/10이면 기하 레버(벨트 gap 이동)를 당기기 전에 보고.
     6박 핀 자체는 상수다 — 핀을 낮춰 통과시키지 말 것.

5. ★ 두 번째 STOP — Task 6 admits. K(시드 1..40) = 0이면 착석 금지
   (y51 0/40 전례 — FIELD-REGISTRY-SURFACE가 거부한다). 0을 보고하기 전에
   skip 0으로 재측정. K ≥ 1이면 진행하되 실측 K/40을 슬롯 헤더 주석에 기록.

6. 태스크 순서 0→9 순차. Task 2(보수적 fixpoint 해소)가 이 계획의 심장이다 —
   PLAZA-RESOLVE 게이트 (a)행렬 (b)맞교환 (c)순환 (d)N중 충돌과 구현이
   어긋나면 게이트가 옳다(핀은 스펙 §4-4). Task 7(painter)만 Task 3 완료 후
   병렬 가능(app.js만 건드림) — 단 app.js는 단일 <script>라 문법 오류 하나면
   전 상호작용이 죽는다. 커밋 전 게이트 R 통과 확인.

7. 수치 보고 규칙: 모든 측정치에 단위+시드 범위. 새 게이트가 처음부터
   green이면 비공허성부터 재고("원래 green이었나"를 먼저 잰다). 카운터
   단언은 델타로. 추정 금지.

8. y19 은퇴(Task 8 Step 4)는 별도 커밋 + 커밋 메시지에 사유. tower 모듈
   자체는 기본 보존(불변성 베이스라인과 FIELD-REGISTRY 카운트가 움직이므로).
   타일 이름 "관제탑"의 원천은 하드코딩을 믿지 말고 재도출
   (grep -rn "관제탑" campaign.js app.js tutorial/).

9. 보고는 한국어 존댓말, 기술 식별자는 원어. 태스크 완료마다 한 단락
   중간 보고(실측 수치 포함), 마지막에 커밋 SHA 목록과 남은 리스크 요약.

10. 성공 조건은 "y59가 라이브가 된다"가 아니다. 정직한 미리보기(◐) 착석 +
    falsifier 수치가 기록되면 정상 종료다. 미달 바는 미달값 그대로 슬롯
    원장에 적을 것 — 바를 느슨하게 만들지 말 것.
```

---

## 이미 준비된 것 (2026-08-04, 설계 세션이 남긴 상태)

- **워크트리**: `.claude/worktrees/plaza` (브랜치 `feat/plaza`, 0d09afb에서 분기) — EnterWorktree의 `path`로 진입하면 된다. main이 그새 많이 전진했으면 지우고 최신 green 커밋에서 재분기해도 된다.
- **SDD 워크스페이스**: 워크트리 안 `.superpowers/sdd/2026-08-03-plaza-plan/` — 레저(`progress.md`, 완료 태스크 0건)와 `task-0-brief.md`가 있다.
- **베이스라인 실측**: 0d09afb에서 `npm run test:fast` **red** (위 2번 규칙의 수치). 구현 시작 전 재판정 필수.
- 코드는 0줄 — 어떤 태스크도 시작되지 않았다.

## 참고 (프롬프트에 안 넣어도 세션이 스스로 찾는 것들)

- 계획 본문: `docs/superpowers/plans/2026-08-03-plaza-plan.md` (Task 0~9, TDD 게이트 5개 코드 동봉)
- 설계 스펙: `docs/superpowers/specs/2026-08-03-plaza-control-design.md` (§1~§9 — 규칙의 단일 진실 원천, 계획과 어긋나면 스펙이 이긴다)
- 설계 세션 기록(승인본): `~/.gstack/projects/AgentnessArena/bagjuhyeon-main-design-20260803-230122.md`
- clone-source: tower 모듈 `engine.js:16846~17258` (커서 legalMask·stay-onEnter·dyn.ents·`_parkAdvanceDest`), y53 파이프라인 `docs/superpowers/plans/2026-07-27-y53-beacon.md`
- 오라클 불변성: `tools/oracle-invariance.mjs`가 있으면 그걸, 없으면 계획 Task 0 Step 2의 one-liner

## 이 세션에서 확정된 판단 (다시 논의하지 않아도 되는 것들)

| 판단 | 근거 |
|---|---|
| **긴장 질감 = 연속 웨이브 저글링** (라운드제 기각) | 사용자 직접 확정 — 이 판의 심장은 학습 계단이 아니라 접시돌리기 |
| **경로 B = 새 모듈 신설 + "관제탑" 이름 계승 + y19 은퇴** (제자리 증축·y50식 슬롯 이식 기각) | 사용자 직접 확정 — 측정 기록의 깨끗함(y50의 "타일 정체 ≠ 기록" 어색함 회피) |
| 저글링의 원천은 **커서 이동 시간**(신호기 간 6박 핀) | 랜덤 없는 트리아지. 난이도 다이얼은 편성표가 아니라 신호기 기하 |
| 충돌 = **사건당 ♥−1, 비터미널**(1박 기절) | 터미널이면 조심이 전부가 됨(y58 설계법 1과 동일 원리) |
| 순환 충돌은 **보수적 최소 고정점**("증명 안 되면 제자리") | 리뷰 3차의 이중해 지적 — PLAZA-RESOLVE (c)가 핀 |
| patience/platoon은 **조건부(v1.1)** — falsifier 판정 후 투입 | "전부 닫고 직렬 방류" 지배 전략의 존재가 확인될 때만 |
| 주민은 **자가 보행** — 컨베이어·차선·밀림 텍스처 금지 | y58 road와의 결 분리(경계 확정) |
| 출구는 **대각 배치**(동북 빨강 · 서남 파랑) | 절반의 교통만 벨트를 건너 교차 흐름이 생김 — 스펙 §3 좌표 확정 |
| reads는 **v1 한정 세 마음 공용 greedy** | 승격(마음 분화·쌍 측정)은 스펙 §9로 명시 이연 — 이 실행에서 열지 말 것 |

## 실행 세션이 알아야 할 함정

1. **C11 substring**: engine.js 주석에 `document`·`canvas`·`setTimeout`·`window` 금지 — 영어 주석의 "documents", "window of…"가 스위트를 죽인 전례. 청크 실행은 이 스캔(테스트 1..99)을 건너뛰므로 Task 9의 헤드 청크가 유일한 방어선.
2. **onEnter는 stay에도 발화한다** — 그게 토글 시임이다(tower :17234의 계약). 토글은 tower와 달리 `dyn.used` 잠금 없음(무제한 — 출퇴근이 비용).
3. **prefer()의 공집합은 거부가 아니라 침묵** — 그 마음이 결정에서 빠진다. `_parkPlazaSteer`는 좁힐 게 없으면 legal 전체를 반환할 것.
4. **커서가 하트를 안 무는 이유는 구조적이어야 한다** — v1 보드에 deep/water가 없어서다(tower의 선례). 빌더에 deep을 넣는 순간 전제가 깨진다. 넣지 말 것(스펙 §3에 없음).
5. **fixpoint 게이트와 구현이 어긋나면 게이트가 옳다** — (a)~(d)는 스펙 §4-4를 그대로 옮긴 핀이다. 구현을 게이트에 맞출 것, 역방향 금지.
6. **같은 앵커에 붙는 병행 모듈**(y58 road가 착석 중) — git merge가 끼워넣기로 망가뜨린 전례. 충돌 시 base-line splice(파일 꼬리 블록 단위 이어붙이기).

## 아직 안 잰 것 둘

1. **타일 표시 이름 "관제탑"의 원천** — campaign.js 슬롯 필드인지 tutorial/허브 별도 맵인지 미확인. Task 8 Step 2의 grep 재도출이 첫 작업.
2. **`parkStep`이 tick 이후 hearts 0을 언제 판정하는지** — 충돌 청구가 tick 안에서 일어나므로(beacon은 onLeave에서 청구) run 종료 타이밍이 한 박 밀릴 수 있다. Task 2 Step 4에서 PLAZA-DELIVER가 간접 검증하지만, 이상하면 beacon의 onLeave 청구와 비교할 것.