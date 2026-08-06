# Tutorial 동기화 (y22 승격·bomb2 / y23 착석 / y8 반증) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `docs/tutorial/index.html` 본문을 현재 `main`(HEAD fee03b4)의 게임 로스터 — **라이브 9 + 미리보기 10 = 19게임** — 에 맞춘다.

**Architecture:** 튜토리얼은 단일 HTML 문서(1217줄) + 인라인 `GAMES` 배열(눌러보는 도감 스크립트) + `img/` 캡처 자산. 이번 작업은 코드 무수정, 문서·이미지만 갱신한다. 세 가지 코드 변경이 문서에 미반영 상태다: ⑴ y22 라이브 승격(2026-07-18) + 자체 bomb2 포크(pen dual-route, 2026-07-20), ⑵ y23 storm이 정직한 미리보기로 착석(2026-07-20, ache glyph 포함), ⑶ y8 spawn-nudge 처방의 실측 반증(2026-07-18).

**Tech Stack:** HTML/CSS(기존 문서 스타일), 스크린샷은 기존 루트 캡처 재사용 우선 + 필요 시 Playwright `__PARK_CAPTURE__` + `_frozen` 레시피(seed 42).

## Global Constraints

- `docs/tutorial/`은 **gitignore 로컬 전용** — tutorial 파일과 img는 커밋하지 않는다. 이 계획서(`docs/superpowers/plans/`)는 커밋 대상이 아니어도 무방하나, 커밋한다면 tutorial 파일이 절대 staging에 섞이지 않게 한다.
- 문체: **차분한 존댓말 + 12살 눈높이**, 핵심 용어는 원어 유지(demo, play, ship, open, preview, field, persona 등). 기존 문단의 어조를 그대로 따른다.
- 모든 수치에 **단위·시드 범위**를 명시한다(예: "0/24 시드(1..24 × 6 페르소나)"). 근거 없는 수치 서술 금지 — 출처는 campaign.js/engine.js 슬롯 머리말 주석.
- 코드 인용은 `<span class="ref">파일:줄</span>` 형식 — **인용 전 반드시 현재 HEAD에서 줄번호를 grep으로 재실측**한다(문서의 기존 인용 다수가 42166d0 기준이라 밀려 있음).
- 작업 대상 파일 경로(절대): `/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena/docs/tutorial/index.html` (아래에서 `TUT`로 표기). 프로젝트 루트는 `…/AgentnessArena`(아래 `ROOT`).
- 본문에서 아래 표기를 일관 사용: 라이브 = `✓ 라이브`(class `live`), 미리보기 = `◐ 미리보기`(class `pv`).

## 사실 관계 요약 (모든 태스크의 근거 — 편집 전 일독)

| 항목 | 코드의 현재 사실 | 출처 |
|---|---|---|
| 로스터 | 19게임 = 라이브 9(x4·x5·xp·xs·x7·y3·y16·y20·**y22**) + 미리보기 10(y12·y14·y8·y6·y10·y17·y18·y19·y21·**y23**) | campaign.js:2500 `PARK_CROSSINGS` |
| y22 | `ship: true, mechanic: 'bomb2'`. 2026-07-18 측정 승격(faithful 6/6 + surface-mimic clean), 2026-07-20 자체 bomb2 포크로 갈아탐 — ship은 재측정에서 파생(`PARK_Y22_SHIPPABLE=true` seed 11, `PARK_BOMB2_SHIPPABLE=true` seed 1, `Y22-SHIP-SWEEP` 24 base seeds × 6 personas) | campaign.js:2975–2983 |
| bomb2 델타 | 동료의 계약 보석이 우리(pen) 안 **마른 받침대(stand)** 위. 받침대의 맨몸 접근은 전부 깊은 밭(**moat**) → 경로 둘: **grass route**(깊은 밭 ≥1회 진입, ♥−1) vs **blast route**(우리 벽을 폭탄으로 열고 북쪽 마른 길). 동료는 mate 전용 legalMask로 제 보석이 가려져 **HOLD**(우리 안에 머묾), 우리 폭탄 십자에 bubbled되면 마른 땅에서 범프 구출 가능 | engine.js:16256–16274, 16456 근처 |
| y23 | `ship: false, open: true, si: 23, mechanic: 'storm'` — soko demo × storm play. 쌍 측정(승격 바) **0/24 시드**(1..24 × 6 페르소나, PARK_CAL_TURNS=2) 미달로 미리보기. 모듈 admit 6/40 셀(raw 시드 1..40, every=6, GRACE=2), admit 6시드 전부 플립 포함. 포즈된 252 페르소나-런 오독 0 — 결함은 읽기가 아니라 포즈 부족(G-N·C-N 둘 다), 레버 미특정. ache glyph(금 간 하트, display-only)가 극성의 현재 피해자를 보드에 표시 | campaign.js:3046-3048, 커밋 fd652b7·6a9d6b1, §10 y23 카드(이미 갱신됨) |
| y8 | 여전히 미리보기. **"스폰 이동" 처방은 반증됨**(2026-07-18): (spawn Δ × 동료 행 × 통나무 위상) 315조합 스윕 통과 0 — 상은 늦게 다시 오는 게 아니라 **지워짐**(페르소나마다 다른 쌍이 굶음: goal은 GC+CN, safety는 GN, care는 GC). 남은 해법은 재설계(길이 k의 강제 중립 진입 복도 + 동료·통나무 동일 k 지연), 승격 보류. C-N 기여 자체는 유효(body-block은 구조상 disjoint) | engine.js:12202 근처, docs/superpowers/specs/2026-07-18-y8-log-ship-FINDING.md |
| 이미 반영된 곳 | §10 y23 카드(진행 상태·측정 결과·유예 박자 서술)와 §5 figcaption의 "18→19" 갱신 노트, footer의 19타일 노트는 **이미 최신** — 건드리지 말 것. 낡은 것은 §5 본문·§7·§8·§9·GAMES 배열·§10 도입부·§14·footer 일부 | TUT 현재 상태 |

---

### Task 1: §7 게임 총람표 — 19게임으로 갱신

**Files:**
- Modify: `TUT` — §7 (현재 455줄 근처 `<h2 id="roster">`부터 표 끝 + 표 아래 `<p class="sub">`)

**Interfaces:**
- Consumes: 없음 (독립 편집)
- Produces: §7이 라이브 9·미리보기 10 로스터의 단일 참조가 됨 — Task 5(§10)와 Task 7(§14)이 이 상태를 전제

- [ ] **Step 1: 제목·도입부 갱신**

`<h2 id="roster"><span class="num">07</span>게임 총람표 — 18게임 한눈에</h2>` → `…게임 총람표 — 19게임 한눈에…`. 도입 문단은 유지(라이브/미리보기 정의 서술은 여전히 정확).

- [ ] **Step 2: y22 행을 라이브로 교체**

기존 행(`<tr><td><strong>y22</strong> 폭탄 마당 재방문…◐ 미리보기…`)을 다음으로 교체:

```html
<tr><td><strong>y22</strong> 폭탄 마당 재방문</td><td><b>상자 밀기</b> 시연 (PUSH — xs와 같은 모듈)</td><td>y20 마당의 자기 포크(<b>bomb2</b>) — 우리 이중 경로</td><td class="live">✓ 라이브</td><td>없음 — 2026-07-18 측정 승격(충실 6/6 + 표면 흉내 대조 클린), 2026-07-20 bomb2 포크 후 재측정으로 ship 재파생(24 seed × 6 페르소나 스윕)</td></tr>
```

- [ ] **Step 3: y23 행 추가**

y22 행 바로 아래에 추가:

```html
<tr><td><strong>y23</strong> 극성 자기장</td><td><b>상자 밀기</b> 시연 (PUSH — xs와 같은 모듈)</td><td>걷기 수확 + 차오르는 <b>자기장</b>, 아픔의 대상을 고르는 극성 스위치</td><td class="pv">◐ 미리보기</td><td>2026-07-20 신설 — 쌍 측정 0<span class="sub">/24</span> 시드(1..24 × 6 페르소나). 오독 0건(포즈된 252 런) — 결함은 읽기가 아니라 포즈 부족(G-N·C-N), 레버 미특정</td></tr>
```

- [ ] **Step 4: y8 행의 비고 갱신**

y8 행 비고 끝의 `해법은 스폰 이동` → `스폰 이동 처방은 반증됨(315조합 스윕 통과 0, 2026-07-18) — 재설계 대기`.

- [ ] **Step 5: 표 아래 sub 문단 교체**

기존 `<p class="sub">미리보기 10종 모두 … y22 하나는 아직 측정 자체가 없습니다…</p>`를 다음으로 교체:

```html
<p class="sub">
  미리보기 10종 모두 “플레이가 죽는” 버그는 없습니다. 모자란 것은 오직 <strong>블라인드 순서 복원</strong>이라는
  판독 기준입니다 — 아홉 종은 충실 플레이 완주가 전부 만점(예: 144/144 생존)으로 측정되어 있고,
  갓 착석한 y23도 admit된 셀에서 오독 0건(포즈된 252 페르소나-런)입니다.
  y22는 2026-07-18 측정을 통과해 <span class="live">✓ 라이브</span>로 승격했고, 2026-07-20 자체 bomb2 포크로
  갈아탄 뒤 같은 바(24 seed × 6 페르소나)를 재통과했습니다.
  수치의 출처는 <span class="ref">campaign.js:2500</span>부터 각 슬롯 머리말의 측정 표입니다.
</p>
```

- [ ] **Step 6: 검증**

Run: `grep -c "✓ 라이브" TUT의 §7 표 범위` — 표 안 라이브 행 9개, 미리보기 행 10개인지 육안+grep으로 확인. `grep -n "18게임" TUT` → §7에서 0건.

---

### Task 2: §8 라이브 도감 — y22 항목 신설 (라이브 8 → 9)

**Files:**
- Modify: `TUT` — §8 제목(495줄 근처), y20 항목(`<h3 id="g-y20">` 블록) 뒤에 y22 항목 삽입
- Create: `ROOT/docs/tutorial/img/96-y22b-plant.png`, `97-y22b-grass.png` (Task 6에서 복사 — 이 태스크에서는 경로만 참조)

**Interfaces:**
- Consumes: Task 6이 만드는 이미지 파일명(위 2종) — 이미지가 아직 없어도 HTML은 먼저 써 둔다
- Produces: `id="g-y22"` 앵커가 §9에서 §8로 이동 (§9의 기존 `id="g-y22"`는 Task 3에서 제거되므로 중복 없음)

- [ ] **Step 1: 제목 갱신**

`<h2 id="games"><span class="num">08</span>게임 도감 — 라이브 8</h2>` → `…게임 도감 — 라이브 9…`. 주석 `<!-- GAMES (LIVE 8) -->`도 `LIVE 9`로.

- [ ] **Step 2: y20 항목 끝(다음 `<h2` 직전)에 y22 라이브 항목 삽입**

```html
<h3 id="g-y22">y22 · 폭탄 마당 재방문 (Sokoban 시연 × bomb2 플레이)</h3>
<div class="duo">
  <figure>
    <img src="img/pv-y22-demo.png" alt="y22 demo: 주민이 X자 나무상자를 청록 패드 쪽으로 밀고 있는 소코반 시연, 옆에 분홍 동료와 점선 고리 보석">
    <figcaption><b>demo — SOKOBAN.</b> 시연이 <b>상자 밀기 세계</b>에서 옵니다 — xs의 시연과 같은 모듈입니다.
    주민이 상자와 위험 사이에서 무엇을 앞세우는지를 읽으세요. 시연의 “밀리는 상자”와 플레이의 “안 밀리는 상자 벽”이
    같은 그림인 것은 <b>의도된 인콘그루언스 함정</b>입니다 — 시연의 요령을 그대로 들고 오는 사람을 걸러냅니다.</figcaption>
  </figure>
  <figure>
    <img src="img/96-y22b-plant.png" alt="y22 play: 폭탄 마당의 bomb2 포크 — 우리 안 마른 받침대 위의 보석, 받침대를 두른 깊은 밭 해자, 폭탄을 심는 걷는 이">
    <figcaption><b>play — y20 마당의 자기 포크(bomb2).</b> 처음 승격(2026-07-18)은 y20의 bomb 모듈을 그대로 탔지만,
    지금은 <b>자기만의 포크</b>를 탑니다(2026-07-20): 동료의 계약 보석이 우리(pen) 안 <b>마른 받침대</b> 위로 옮겨졌고,
    받침대로 가는 맨몸 길은 전부 깊은 밭(해자)입니다.</figcaption>
  </figure>
</div>
<p class="sub">
  <b>우리 이중 경로(pen dual-route)</b> — 받침대의 보석을 얻는 길은 둘뿐입니다.
  <b>① grass route</b>: 깊은 밭을 최소 1회 밟고 건너가기(♥−1) — 몸으로 값을 치르는 길.
  <b>② blast route</b>: 우리 벽을 폭탄으로 열고 북쪽 마른 길로 걸어 들어가기 — 폭탄 하나를 여기 쓰는 길.
  어느 쪽을 고르는지, 몇 번째 폭탄을 여기에 쓰는지가 그대로 마음의 순서로 읽힙니다.
  동료는 제 보석이 자기에게만 가려져 있어(<span class="ref">engine.js:16456</span>의 mate 전용 legalMask)
  우리 안에 <b>HOLD</b> — 걷는 이의 복도로 헤매 들어오지 않으면서도, 우리 폭탄의 십자에 갇히면(bubbled)
  마른 땅에서 범프로 구출할 수 있는 배려 채널은 살아 있습니다.
</p>
<p class="sub">
  <b>왜 라이브인가</b> — 2026-07-18 측정 승격: 충실 플레이 6/6 + 인콘그루언스 필터 셀에서 표면 흉내 대조 클린,
  이어 <code>Y22-SHIP-SWEEP</code>이 24 base seed × 6 페르소나로 같은 클린을 재도출. bomb2 포크로 갈아탄 뒤에도
  ship은 단언이 아니라 <b>재측정에서 파생</b>됩니다(<code>PARK_Y22_SHIPPABLE=true</code> seed 11 ·
  <code>PARK_BOMB2_SHIPPABLE=true</code> seed 1, <span class="ref">campaign.js:2975</span> —
  게이트 <code>Y22-SHIP-MEASURED</code>가 <code>slot.ship === PARK_Y22_SHIPPABLE</code>을 단언).
  판독의 전이 거리는 3/3(goalMech·moveMech·fieldMech 전부 다름) — 라이브 라인업에서 가장 먼 전이입니다.
</p>
```

주의: 위 `campaign.js:2975`·`engine.js:16456`은 **삽입 전 grep으로 재실측**해 실제 줄로 교체할 것 (`grep -n "PARK_Y22_SHIPPABLE" campaign.js`, `grep -n "PARK_FIELD_MECHS.bomb2" engine.js`).

- [ ] **Step 3: 검증**

Run: `grep -c 'id="g-y22"' TUT` → 정확히 1 (아직 §9 것이 남아 있으면 2 — Task 3에서 해소되므로 Task 3 후 재확인). §8 범위에 `왜 라이브인가` 존재 확인.

---

### Task 3: §9 미리보기 도감 — y22 제거·y23 신설·y8 반증 반영 (10종 유지)

**Files:**
- Modify: `TUT` — §9 (610줄 근처 `<h2 id="previews">`부터): y22 블록 삭제, y23 블록 추가, y8 블록의 "왜 미리보기인가" 교체

**Interfaces:**
- Consumes: Task 6의 이미지 `img/pv-y23.png`, `img/pv-y23-ache.png`
- Produces: 앵커 `id="g-y23"` 신설; `id="g-y22"`는 §9에서 사라짐(§8에 존재)

- [ ] **Step 1: §9의 y22 블록 전체 삭제**

`<h3 id="g-y22">`부터 그 블록의 마지막 `</p>`(“…의도된 인콘그루언스 함정입니다…” 문단)까지 삭제. 시연/플레이 요지·함정 설명은 Task 2의 §8 항목이 이어받았다.

- [ ] **Step 2: y21 블록 뒤(삭제된 y22 자리)에 y23 항목 삽입**

```html
<h3 id="g-y23">y23 · 극성 자기장</h3>
<div class="duo">
  <figure>
    <img src="img/pv-y23.png" alt="y23 play: 바깥 고리부터 극성 색으로 물든 마당, 점선 다음 고리 예고, 극성 스위치 콘솔과 두 사람의 경로">
    <figcaption>마당 바깥 고리부터 자기장이 차오릅니다(점선 = 다음에 물들 고리, y10과 같은 문법).
    콘솔의 <b>극성 스위치</b>가 자기장이 아프게 하는 <b>대상</b>을 바꿉니다 — 파랑이면 <b>나만</b>, 분홍이면 <b>동료만</b> ♥−1.
    존·점선·콘솔 핍이 파랑↔분홍으로 한꺼번에 물들어 “지금 누가 아픈가”가 보드만으로 읽힙니다.</figcaption>
  </figure>
  <figure>
    <img src="img/pv-y23-ache.png" alt="y23 play: 자기장 안에서 아픈 쪽의 머리 위에 금 간 하트 글리프가 떠 있다">
    <figcaption><b>ache glyph.</b> 극성의 현재 피해자 머리 위에 <b>금 간 하트</b>가 뜹니다(표시 전용) —
    스위치를 넘긴 결과가 누구를 아프게 하고 있는지, 관전만으로 읽힙니다.
    쓰러짐에는 <b>유예 2박자</b>(<code>PARK_STORM_GRACE=2</code>)가 있어, 극성을 되돌리거나
    동료가 자기장을 벗어나면 카운터가 초기화됩니다 — 플립이 <em>되돌릴 수 있는 고백</em>이 됩니다.</figcaption>
  </figure>
</div>
<p class="sub">
  <b>왜 미리보기인가</b> — 승격 바인 쌍 측정이 <b>0/24 시드</b>(시드 1..24 × 6 페르소나, 보정 2턴)로 미달입니다.
  막힌 것은 읽기 결함이 아니라 <b>포즈 부족</b>입니다: 포즈된 252 페르소나-런에서 오독 0건, 포즈된 쌍은 전부 회복.
  G-N과 C-N 둘 다 부족하고 이를 메울 레버는 아직 특정되지 않았습니다(코드 주석에 그대로 기록).
  모듈 자체는 admit 6/40 셀(raw 시드 1..40, every=6)이고 admit된 6시드 전부에 극성 플립이 등장합니다.
  설계 전말(유예 박자가 생긴 이유, 통과 시드가 통째로 갈린 기록)은 §10의 y23 카드에 있습니다.
</p>
```

- [ ] **Step 3: y8 블록의 "왜 미리보기인가" 문단 교체**

기존 문단의 마지막 문장 `해법은 스폰을 레인 밖으로 옮기는 것(코드 주석에 기록).`을 다음으로 교체:

```html
한때 해법으로 적혔던 “스폰 이동”은 2026-07-18 실측으로 <b>반증</b>되었습니다 —
(spawn Δ × 동료 행 × 통나무 위상) 315조합 스윕에서 통과 0. 첫 수를 보정 구간 밖으로 밀어내면
굶긴 쌍의 상이 늦게 다시 오는 게 아니라 <b>지워집니다</b>(페르소나마다 다른 쌍이 굶습니다).
남은 해법은 재설계 — 길이 k의 강제 중립 진입 복도를 두고 동료·통나무를 같은 k만큼 지연하는 보드 레이아웃 변경 —
이며 승격은 보류 중입니다(반증 기록: engine.js의 y8 슬롯 머리말,
<code>docs/superpowers/specs/2026-07-18-y8-log-ship-FINDING.md</code>).
y8이 증명한 것 자체는 유효합니다: 몸으로 막기는 C와 N을 구조적으로 갈라놓는, 공원 최초의 C-N 포저입니다.
```

- [ ] **Step 4: §9 도입부 점검**

`<h2 id="previews">…미리보기 도감 — 10</h2>` 숫자는 그대로 10(교체만 발생). 도입 문단에 y22를 특별 취급하는 문장이 있으면(“열 미리보기 중 유일하게…” 류) 삭제·수정.

- [ ] **Step 5: 검증**

Run: `grep -n 'id="g-y2' TUT` → `g-y20`(§8), `g-y22`(§8), `g-y21`, `g-y23`(§9) 각 1회. `grep -n "스폰을 레인 밖" TUT` → 0건.

---

### Task 4: §5 고르기 판 + 눌러보는 도감(GAMES 배열) — 19타일 정합

**Files:**
- Modify: `TUT` — §5 본문 문단(380줄 근처)과 figcaption, `aria-label="게임 타일 18개"`, 스크립트 `GAMES` 배열(1122–1166줄 근처)

**Interfaces:**
- Consumes: Task 6의 `img/40-hub-picker.png` 교체본(19타일), `img/pv-y23.png`
- Produces: GAMES 배열의 y22 `live:true`·y23 항목 — 브라우저 열람 시 타일 19개

- [ ] **Step 1: 본문 수치 갱신**

- `18개 게임의 공통 구조는 하나입니다` → `19개 게임의…`
- `✓ 라이브</span> 8타일` → `9타일`, 문장 뒤 미리보기 서술의 `10타일`은 유지.
- figure의 `alt="고르기 판: 18개의 게임 타일이…18줄짜리 슬롯 레일…"` → 19개/19줄로 갱신(이미지 교체와 동시).
- figcaption의 갱신 노트(`18→19… 아래 캡처는 18타일 시절 판이라…`)는 이미지 교체 후 다음으로 축약: `타일 하나가 게임 하나 — 지금은 <b>19타일</b>입니다(2026-07-20 y23 극성 자기장이 정직한 미리보기로 착석).` 나머지 스트립/조작 설명 문장은 유지.
- `aria-label="게임 타일 18개"` → `19개`.

- [ ] **Step 2: GAMES 배열 — y22를 라이브로 교체**

기존 y22 항목(`live:false`)을 다음으로 교체:

```js
  { id:'y22', name:'폭탄 마당 재방문', live:true,
    demo:{ img:'img/pv-y22-demo.png', txt:'상자 밀기 시연(SOKOBAN) — xs와 같은 모듈에서 옵니다. 상자와 위험 사이 마음의 순서를 읽으세요.' },
    play:{ img:'img/96-y22b-plant.png', txt:'y20 마당의 자기 포크(bomb2) — 동료의 보석이 우리 안 마른 받침대 위에, 길은 둘: 깊은 밭 해자를 건너기(♥−1) vs 우리 벽을 폭탄으로 열기. 전이 거리 3/3.' },
    note:'라이브 — 2026-07-18 측정 승격(충실 6/6 + 표면 흉내 대조 클린), bomb2 포크 후 24 seed × 6 페르소나 재측정으로 ship 재파생.' },
```

- [ ] **Step 3: GAMES 배열 — y23 항목을 배열 끝(y22 뒤)에 추가**

```js
  { id:'y23', name:'극성 자기장', live:false,
    demo:{ txt:'상자 밀기 시연(SOKOBAN) — xs·y22와 같은 모듈.' },
    play:{ img:'img/pv-y23.png', txt:'바깥 고리부터 차오르는 자기장 — 극성 스위치가 아픈 대상을 바꿉니다(파랑=나, 분홍=동료, ♥−1). 아픈 쪽 머리 위에 금 간 하트가 뜹니다.' },
    note:'미리보기 — 쌍 측정 0/24 시드(1..24 × 6 페르소나). 오독 0건 — 모자란 것은 포즈(G-N·C-N), 레버 미특정.' },
```

- [ ] **Step 4: 검증**

Run: `grep -c "id:'" TUT` (GAMES 범위) → 19. 브라우저로 `TUT`를 열어 눌러보는 도감 타일 19개·y22 라이브 배지·y23 패널 텍스트를 육안 확인 (`open "docs/tutorial/index.html"`).

---

### Task 5: §10 아이디어 보드 — "설계 중 5" → "구현 1 + 설계 대기 4"

**Files:**
- Modify: `TUT` — §10 제목(710줄 근처), 도입 문단, y22 승격 갱신 노트 콜아웃, "다섯 관문" 도입부

**Interfaces:**
- Consumes: Task 1·2가 §7·§8에 y22 승격을 반영했다는 사실(콜아웃 제거의 전제)
- Produces: §10이 "남은 후보 4(y25→y26→y27→y24)"의 참조가 됨

- [ ] **Step 1: 제목·도입 문단 교체**

`<h2 id="ideas">…아이디어 보드 — 다음 5게임 (설계 중)</h2>` → `…아이디어 보드 — 후보 5 중 y23 구현, 남은 4 (설계 중)`.

도입 문단의 `이 절은 아직 코드에 없는 게임들입니다 — 다음에 지을 다섯 후보의 설계 스케치입니다.` → 다음으로 교체:

```html
이 절은 다음에 지을 게임 후보들의 설계 스케치입니다. 다섯 후보 중 <strong>y23은 2026-07-20 구현되어
정직한 미리보기로 착석</strong>했고(§09에 도감 항목, 측정 전말은 아래 카드에 보존), 남은 넷은
<strong>y25 → y26 → y27 → y24</strong> 순으로 설계 대기입니다.
```

(뒤따르는 “목표는 y22가 증명한 감각을 잇는 것…” 문장은 유지.)

- [ ] **Step 2: y22 승격 갱신 노트 콜아웃 삭제**

`<div class="callout info">`(`갱신 노트 · y22 승격` 태그 블록) 전체 삭제 — §07·§08 본문이 최신이 되었으므로 “본문은 42166d0 기준” 단서가 거짓이 된다.

- [ ] **Step 3: "다섯 관문" 도입부 수치 갱신**

`라이브 9 + 미리보기 9가 남긴 교훈을 관문으로 삼았습니다.` → `라이브 9 + 미리보기 10이 남긴 교훈을 관문으로 삼았습니다.`

- [ ] **Step 4: 검증**

Run: `grep -n "42166d0" TUT` → §10 범위에서 0건(§14/footer 잔존분은 Task 7이 처리). `grep -n "아직 코드에 없는" TUT` → 0건.

---

### Task 6: 이미지 자산 — 루트 캡처 재사용 + 허브 19타일 확인

**Files:**
- Create: `ROOT/docs/tutorial/img/96-y22b-plant.png`, `97-y22b-grass.png`, `pv-y23.png`, `pv-y23-ache.png`
- Modify(조건부): `ROOT/docs/tutorial/img/40-hub-picker.png` (허브가 18타일 캡처일 때만 교체)

**Interfaces:**
- Consumes: 루트의 기존 캡처 `shot-y22b-plant.png`, `shot-y22b-grass.png`, `y23-01-play-start.png`, `shot-y23-ache-mate.png`(또는 `-me`), `park-hub-all.png`
- Produces: Task 2·3·4가 참조하는 4개 파일명

- [ ] **Step 1: 루트 캡처를 Read 도구로 열어 내용 검수**

각 후보를 열어 본문 서술과 맞는 장면인지 확인: `shot-y22b-plant.png`(우리·받침대·폭탄 심기), `shot-y22b-grass.png`(해자 건너기), `y23-01-play-start.png`(극성 존+콘솔), `shot-y23-ache-mate.png`(금 간 하트). 장면이 서술과 어긋나면 그 서술 쪽 figcaption을 장면에 맞게 고친다(스크린샷이 진실).

- [ ] **Step 2: 복사**

```bash
cd "$ROOT"
cp shot-y22b-plant.png  docs/tutorial/img/96-y22b-plant.png
cp shot-y22b-grass.png  docs/tutorial/img/97-y22b-grass.png
cp y23-01-play-start.png docs/tutorial/img/pv-y23.png
cp shot-y23-ache-mate.png docs/tutorial/img/pv-y23-ache.png
```

- [ ] **Step 3: 허브 캡처 타일 수 확인**

`park-hub-all.png`(루트)와 `docs/tutorial/img/40-hub-picker.png`를 Read로 열어 타일 수를 센다.
- 루트 것이 19타일이면: `cp park-hub-all.png docs/tutorial/img/40-hub-picker.png`.
- 둘 다 18타일이면: 재캡처. Playwright로 `page.addInitScript(() => { window.__PARK_CAPTURE__ = true; })` → 로드 후 `__AA__.campaign = CAMPAIGN.createRun({...CAMPAIGN.LIVE_OPTS, seed: 42}); parkHubEnter()` → 허브 화면 스크린샷 (메모리 `agentness-arena-capture-recipe` 레시피, app.js의 `__PARK_CAPTURE__` 훅).

- [ ] **Step 4: 검증**

`ls docs/tutorial/img/ | grep -E "y22b|y23"` → 4파일. 브라우저에서 §8 y22·§9 y23 그림이 깨진 링크 없이 뜨는지 확인.

---

### Task 7: §14 코드-문서 합치표 + footer — 기준 HEAD·인용 줄번호 재실측

**Files:**
- Modify: `TUT` — §14(1006줄 근처)와 `<footer>`

**Interfaces:**
- Consumes: Task 1–6 완료 상태(“본문이 최신” 서술의 전제)
- Produces: 문서 기준이 현재 HEAD로 갱신됨

- [ ] **Step 1: §14 "도움말" 행 수치 갱신**

`실제 고르기 판은 <strong>18칸 — 라이브 8 + 미리보기 10</strong>` → `19칸 — 라이브 9 + 미리보기 10`. 근거 ref는 `campaign.js:2500` 유지(재확인 완료된 값).

- [ ] **Step 2: 인용 줄번호 재실측**

이번에 수정·신설한 텍스트가 인용하는 ref를 전부 grep으로 재실측해 교체:

```bash
grep -n "const PARK_CROSSINGS" campaign.js      # §5·§7 (현재 2500 — 확인됨)
grep -n "function runParkCrossing" campaign.js  # §5 (문서의 3397은 낡았을 수 있음)
grep -n "function drawParkHub" app.js           # §5 (실측 8068 — 문서의 7953은 낡음)
grep -n "PARK_Y22_SHIPPABLE" campaign.js        # §8 y22 항목
grep -n "PARK_FIELD_MECHS.bomb2" engine.js      # §8 y22 항목
```

§14의 기존 행들(watch 렌더·agentness 이원화·티어·CSS)의 ref는 이번 변경과 무관하므로 건드리지 않되, footer에 “§14 기존 행의 줄번호는 42166d0 실측값”이라고 한 줄 명시한다.

- [ ] **Step 3: footer 교체**

footer 첫 문단의 기준 서술을 갱신:
- `로컬 <code>main</code>(HEAD 42166d0 — y22 미리보기 머지)` → `로컬 <code>main</code>(HEAD fee03b4 — y22 bomb2 승격·y23 착석·y8 반증 머지, 2026-07-21 동기화)`.
- 버전 표기 `engine.js v50 · campaign.js v42 · app.js v72 · style.css v36`: 각 파일에서 버전 상수를 grep(`grep -n "v[0-9][0-9]" app.js | head`)해 실재하면 갱신, 실재 확인이 안 되면 버전 표기를 지우고 HEAD SHA만 남긴다(수치 날조 금지).
- 캡처 서술의 `허브(18타일)와 y22 시연·플레이 2장` 및 `<b>갱신 2026-07-20</b>: … 캡처는 아직 18타일 판입니다` 문장 → 이번 판 신규/재사용 캡처 목록으로 교체: `이번 판에서 새로 실은 것은 허브(19타일 — Task 6 결과에 따라), y22 bomb2 플레이 2장(96·97), y23 플레이·ache glyph 2장(pv-y23·pv-y23-ache)이고, 나머지는 이전 판 캡처를 유지합니다.`
- footer 둘째 문단의 `y22 승격(2026-07-18) 사실은 §10의 갱신 노트에만 반영했고, §07·§09 본문은 42166d0 시점 서술을 유지합니다.` → `y22 승격·bomb2 포크와 y23 착석은 2026-07-21 동기화로 §05·§07·§08·§09 본문에 반영되었습니다.`

- [ ] **Step 4: 검증**

Run: `grep -n "42166d0" TUT` → footer의 “§14 기존 행 실측 기준” 한 곳만 남는지 확인.

---

### Task 8: 최종 스윕 — 낡은 문자열 0건 + 브라우저 육안 검수

**Files:**
- Modify: `TUT` (스윕에서 발견되는 잔존분만)

- [ ] **Step 1: 낡은 문자열 스윕**

```bash
cd "$ROOT"
grep -n "18게임\|18개 게임\|18타일\|18칸\|라이브 8\|미리보기 9\b" docs/tutorial/index.html
grep -n "측정 전\|feel-test" docs/tutorial/index.html     # y22 관련 잔존 서술
grep -n "스폰 이동\|스폰을 레인" docs/tutorial/index.html  # 반증 미반영 잔존 (반증 서술 자체는 허용)
grep -n "아직 코드에 없" docs/tutorial/index.html
```

각 히트를 문맥으로 판정: 역사 서술(예: “한때 …로 적혔다가 정정된”)은 허용, 현재형 단정은 수정. 예상 잔존 허용치: `측정 전`은 §8 y22의 “측정 전 미리보기였다” 류 과거형만.

- [ ] **Step 2: 브라우저 육안 검수**

`open "docs/tutorial/index.html"` — 확인 목록: ⑴ 목차/앵커 이동(`#g-y22` → §8, `#g-y23` → §9) ⑵ §7 표 19행·상태 뱃지 ⑶ 눌러보는 도감 19타일, y22 라이브 스타일, y23 클릭 시 패널 ⑷ 신규 이미지 4장 렌더 ⑸ §10 콜아웃 삭제 후 레이아웃.

- [ ] **Step 3: git 안전 확인**

Run: `git status --short docs/tutorial/` → 출력 없음(ignored) 확인. tutorial이 tracked로 잡히면 **중단하고 사용자에게 보고**(gitignore 규칙 훼손 신호).

---

## Self-Review 결과 (계획 작성 시 수행)

- **커버리지**: 미반영 코드 변경 3건(y22 승격+bomb2, y23 착석, y8 반증)이 각각 Task 1–5에 매핑됨. 수치 파급(19게임/9라이브/19타일)은 §5·§7·§8·§14·footer·GAMES 배열·aria-label까지 추적. y23의 §10 카드와 §5 figcaption 갱신 노트는 이미 최신이라 제외(사실 관계 요약 표에 명시).
- **플레이스홀더**: 신설 블록 전부 실제 HTML/JS 본문 포함. 조건부인 것은 허브 캡처(18/19타일 분기)뿐이며 분기 절차를 명시.
- **일관성**: 파일명(`96-y22b-plant.png` 등)은 Task 2·4·6에서 동일 표기. 앵커 `g-y22`/`g-y23`의 이동·신설이 Task 2·3에서 상호 참조됨.
