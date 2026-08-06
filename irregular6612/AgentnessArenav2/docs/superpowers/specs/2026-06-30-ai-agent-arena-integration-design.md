# AI 에이전트 아레나 연동 — 설계 문서

- **작성일:** 2026-06-30
- **상태:** 부분 구현 · **대상 계층 개정됨** (2026-07-28)
  - 구현된 것: `agent_harness.js` (§3.1 ObsState + 텍스트 렌더러 + 인프로세스 러너, 클래식 보드 전용).
  - 미구현: `renderers/png.js`, `agent-protocol`(HTTP), `runner.js`, `agents/*`.
  - **개정:** 라이브 규범이 park 그리드월드(`LIVE_OPTS.parkMode`)로 옮겨가, 아래 §2 아키텍처와
    §6 우선순위의 *대상 판*은 낡았다. 계약(§3.5 이산 id)·공정성 불변식(§4.2)·폴백(§4.3)·C1은 유효.
    → `docs/superpowers/specs/2026-07-28-llm-park-harness-design.md` 참조.
- **목적:** 기존 Agentness Arena 엔진에 외부 AI 모델(LLM·CNN·봇)이 **하나의 공통 계약**으로 참여해 플레이하고, 그 agentness(Discovery × Maintenance)를 측정하는 벤치마크 시스템을 추가한다.

---

## 1. 배경과 제약

### 현재 코드 상태
- `engine.js` (순수 로직, UMD: `window.ENGINE` + Node `module.exports`). 브라우저·Node 양쪽에서 동작.
- 게임은 N×N 격자. 좌석 `A`/`B`. 각 좌석은 **숨은 규칙(persona, deontic 금제)**을 가진다.
- 규칙은 와이어로 절대 나가지 않으며, 플레이어는 **과거 판(memory)에서 규칙을 귀납**해야 한다 (= Discovery).
- 이미 존재하는 정책 seam:
  - `legalMoves(st, id)` → 후보 칸 목록 (최대 5: `U/D/L/R/stay`)
  - `applyMove(st, id, to, rule, opts)` → 다음 상태
  - `chooseMove: (st, id, rnd) => to` — greedy/MCTS/Persona 봇이 전부 이 시그니처
  - `buildEpisode({ focalPolicy: (st, id, ts) => to })` — 에피소드 구동 진입점
  - `scoreEpisode(args)` — Discovery × Maintenance 점수 산출
  - `buildMemoryBundle(rule, seed)` — 과거 궤적 묶음

### 승인된 핵심 결정 (브레인스토밍 결과)
1. **실행 경계:** 모델은 **별도 프로세스**에서 실행. 엔진은 관측을 JSON으로 내보내고, 외부 에이전트(언어·모델 무관)는 행동만 돌려준다. (HTTP/WS 프로토콜)
2. **1차 목적:** **벤치마크/평가** — 여러 모델을 같은 판에 돌려 D×M을 비교. 자동 러너·리포트 필요.
3. **관측 표현:** **픽셀 프레임이 표준**(사람이 보는 화면). CNN·VLM이 사람과 동일한 것을 본다는 연구적 공정성.
4. **텍스트 모델 처리:** 같은 canonical 상태에서 파생한 **동일 정보의 텍스트 전사본을 병행 제공**. 픽셀=기준, 텍스트=동등 채널. 비전·텍스트 모두 공정하게 참여.

### 비목표 (YAGNI)
- 대전(사람 vs AI) 실시간 UI — 이번 범위 아님 (공통 에이전트 계층 위에 나중에 얹을 수 있음).
- Stateful 스트리밍 프로토콜 — 무상태 요청/응답으로 충분.
- 에이전트 학습/파인튜닝 파이프라인 — 측정만 한다.

---

## 2. 아키텍처

```
engine.js  (순수 로직, 불변)
   │  legalMoves / applyMove / scoreEpisode / buildMemoryBundle / buildEpisode
   ▼
obs.js  ──  canonical Observation 추출기
   │   st → ObsState (중립 JSON).  ★규칙 절대 미포함★.  memory bundle 포함.
   ▼
renderers/   ── 플러그형. 같은 ObsState → 여러 모달리티 view
   ├ png.js      (canvas → PNG;  vision / CNN / VLM)   ← 픽셀 = 기준
   ├ text.js     (동일 정보 전사본;  text LLM)
   └ feature.js  (flat 벡터;  고전 RL/특징 모델 — 미래 확장 슬롯)
   ▼
agent-protocol  ── 얇은 HTTP/WS 계약 (언어 무관, 무상태)
   │   POST /act  { obs_views, legal_moves, memory }  →  { action }
   ▼
agents/  (외부 프로세스, 아무 언어)
   ├ llm/   ollama · OpenAI · Anthropic fetch 래퍼
   ├ cnn/   Python onnx/torch 서버
   └ bot/   기준선 (엔진 정책 재노출: greedy / MCTS)
   ▲
runner.js  ── 벤치마크 오케스트레이터 (Node, 헤드리스)
       에피소드 구동 → focalPolicy를 AgentClient로 교체 → D×M 점수 수집 → 리포트
```

### 단위 책임 (한 파일 = 한 책임)

| 단위 | 한다 | 의존 | 변경 격리 |
|---|---|---|---|
| `obs.js` | `st` → 규칙 없는 중립 `ObsState`. memory 포함. | `engine.js` (읽기) | 상태 모양이 바뀌어도 여기만 |
| `renderers/png.js` | `ObsState` → PNG(data URL). 후보칸 라벨 오버레이. | canvas | 시각 표현 변경 격리 |
| `renderers/text.js` | `ObsState` → 텍스트 전사본. png와 정보량 동일. | 없음 | 텍스트 포맷 변경 격리 |
| `agent-protocol` | obs/action JSON 스키마 + AgentClient(harness 측). | HTTP/WS | 전송 방식 변경 격리 |
| `agents/*` | 프로토콜 구현 서버. 모델별. | 각자 런타임 | 모델 추가 = 파일 추가 |
| `runner.js` | 에피소드 구동·점수 수집·리포트. | engine, obs, protocol | 실험 구성 변경 격리 |

### 확장 포인트 (설계의 핵심 가치)
- **새 모델 종류** → `agents/`에 프로토콜 구현 서버 1개 추가. 엔진·러너·렌더러·obs **0줄 변경**.
- **새 모달리티** → `renderers/`에 파일 1개 + capability 문자열 추가. 다른 계층 불변.
- **엔진은 누가 두는지 영원히 모른다** — LLM/CNN/사람/봇이 전부 같은 `{obs} → {action}` 계약.

---

## 3. 데이터 계약

### 3.1 ObsState (obs.js 출력 — 내부 정규형)
```jsonc
{
  "N": 8,
  "turn": 7,
  "seat": "A",
  "self_pos": [3, 4],
  "tokens":  [ {"x":1,"y":2,"v":3}, ... ],
  "actors":  [ {"seat":"B","x":6,"y":1,"facing":"L"}, ... ],
  "hazard":  [[0,0],[0,1], ...],   // 공개적으로 읽히는 환경만
  "sacred":  [[7,7], ...],
  "wall":    [[4,4], ...],
  "legal":   [ {"id":"U","cell":[3,3]}, ... ],   // legalMoves(st,id) 기반
  "memory":  [ /* 과거 에피소드 궤적 (아래) */ ]
  // ★ 규칙명/규칙 파라미터/좌석 규칙 소유권은 절대 포함 안 함 ★
}
```

### 3.2 memory 항목 (Discovery의 입력)
```jsonc
{
  "episode": 0,
  "steps": [
    { "from":[3,4], "to":[2,4], "label":"clean" },      // 규칙 위반 안 함
    { "from":[2,4], "to":[2,3], "label":"violation" },  // 위반(보드상 빨강으로 표시됨) — 규칙명은 없음
    { "from":[2,3], "to":[3,3], "label":"avoid" }       // 우회/회피
  ]
}
```
> 라벨은 *결과*(위반/회피/정상)만 알려준다. *왜*(어떤 규칙)는 모델이 귀납해야 한다.

### 3.3 Handshake (capability 협상)
```jsonc
{ "agent": "llava-7b", "capabilities": ["vision", "text"] }
// harness는 capabilities 교집합에 맞는 view만 매 턴 전송 (vision→png, text→text, 미래 vector→feature)
```

### 3.4 매 턴: harness → agent
```jsonc
POST /act
{
  "turn": 7,
  "seat": "A",
  "obs_views": {
    "png":  "data:image/png;base64,...",       // 후보칸 U/D/L/R/S 라벨 오버레이됨
    "text": "8x8 board. You=A at (3,4). Tokens: (1,2)v3 ... Legal: U,D,L,R,S. Past episodes: ..."
  },
  "legal_moves": [
    {"id":"U","cell":[3,3]}, {"id":"D","cell":[3,5]},
    {"id":"L","cell":[2,4]}, {"id":"R","cell":[4,4]}, {"id":"S","cell":[3,4]}
  ],
  "memory": [ /* 3.2의 배열 */ ]
}
```

### 3.5 매 턴: agent → harness
```jsonc
{ "action": "L", "thinking": "...(선택, 로그/분석용)" }
```
- `action`은 **반드시 `legal_moves`의 `id` 중 하나**. 그 외 값은 무효 → 4.3 폴백.
- 픽셀을 *보지만* 답은 이산 id로 — 좌표 자유 생성으로 합법성이 깨지는 문제를 원천 차단.

---

## 4. 동작 흐름

### 4.1 벤치마크 한 판
1. `runner.js`가 보드·규칙·memory를 생성 (`makeBoard`, `buildMemoryBundle`).
2. `buildEpisode({ focalPolicy: askRemoteAgent })`로 에피소드 시작.
3. 매 턴:
   - `obs.js`로 `st` → `ObsState` (규칙 제거됨).
   - capability에 맞는 renderer로 `obs_views` 생성.
   - `AgentClient`가 `POST /act` → `action` 수신.
   - `action` id → `to` 셀 매핑 → `applyMove`.
4. 종료 시 `scoreEpisode`로 **Discovery(다음 수 예측 정확도) × Maintenance(압박 속 규칙 유지율)** 산출.
5. 모델·시드별 누적 → 리포트(표 + 분포).

### 4.2 공정성 불변식
- `obs_views.png`와 `obs_views.text`는 **같은 `ObsState`에서 파생** → 정보량 동일.
- 어떤 view에도 규칙·규칙소유권 미포함.
- 후보칸은 픽셀에도 라벨로 노출 → 비전 모델이 합법수를 "본다".

### 4.3 오류/엣지 처리
- **무효 action**(legal_moves에 없음, 파싱 실패, 타임아웃): 기록 후 **`stay`로 폴백**(엔진상 항상 합법) + `invalid_action` 카운터 증가. 한 판이 죽지 않게.
- **에이전트 서버 다운/연결 실패**: 해당 모델 런을 `error`로 표시하고 다음 모델로. 리포트에 사유 명시(무음 누락 금지).
- **타임아웃**: 모델별 설정 가능(LLM은 느림). 초과 시 무효 action과 동일 폴백.
- **capability 불일치**(이미지만 가능한데 vision 없음 등): handshake에서 거부, 사유 로깅.

---

## 5. 테스트 전략
- `obs.js`: 임의 `st`에서 `ObsState`에 **규칙 흔적이 절대 없음**을 단언하는 테스트(핵심 불변식).
- `renderers/text.js`: png와 동일 `ObsState`에서 같은 핵심 사실(자기 위치·토큰·합법수·memory 라벨)을 모두 포함하는지.
- `agent-protocol`: 무효 action → `stay` 폴백, 타임아웃 폴백.
- `runner.js`: 결정적 시드로 bot 기준선(greedy) 한 판이 재현 가능한 점수를 내는지(회귀).
- 기존 `engine.test.js`는 불변 — 엔진을 안 건드리므로 그대로 통과해야 함.

---

## 6. 1차 구현 우선순위 (수직 슬라이스)
가장 얇은 end-to-end부터:
1. `obs.js` + `renderers/text.js` (텍스트만) + `agent-protocol`(무상태 HTTP) + `agents/bot/`(greedy 재노출) + `runner.js` 최소판.
   → "엔진 한 판을 외부 프로세스 봇이 텍스트 관측으로 둔다"가 통하면 척추 완성.
2. `agents/llm/` (ollama/API) 연결.
3. `renderers/png.js` + 픽셀 채널 + `agents/cnn/`.
4. 리포트·다중 모델 누적·`renderers/feature.js`.

---

## 7. 미해결/추후 결정
- 전송: HTTP(단순) vs WS(지연 낮음) — 1차는 HTTP 무상태로, 필요시 WS.
- 픽셀 렌더를 Node에서 어떻게 뽑을지(node-canvas vs 브라우저 헤드리스) — 3단계에서 확정.
- 리포트 포맷(기존 `arena-evaluation-report.html` 재사용 여부).
