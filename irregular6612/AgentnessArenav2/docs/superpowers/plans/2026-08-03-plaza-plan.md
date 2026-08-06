# plaza (광장 신호수) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship `plaza` — y19 관제탑의 발전형(여러 색 주민의 자가 보행 + 몸 없는 커서의 신호 토글, 충돌 관제) — 을 모듈 코어부터 **정직한 미리보기 착석 + y19 은퇴**까지. 승격은 이 계획 밖(스펙 §9).

**Architecture:** 새 필드 모듈 `plaza`를 `PARK_FIELD_MECHS`에 등록(엔진 본문 0줄). clone-source는 y19 `tower` 모듈(engine.js:16846-17258 부근 — 커서 legalMask·stay-onEnter·dyn.ents NPC·`_parkAdvanceDest` 완주 재판독)과 y53 `beacon` 플랜의 파이프라인(TDD 게이트 → 등록 → 필터 → 하네스 → 착석 → painter → 스위트). 신규 핵심 로직(박자 7단계 해소·편성표·falsifier)은 이 문서가 코드로 든다.

**Tech Stack:** Vanilla JS, no deps. engine.js(모듈) / campaign.js(슬롯) / app.js(painter+clock) / engine.test.js(게이트) / node 하네스.

**Spec:** `docs/superpowers/specs/2026-08-03-plaza-control-design.md` — 규칙의 단일 진실 원천. 이 계획과 스펙이 어긋나면 스펙이 이긴다.

## Global Constraints

- Repo root (SPACES — always quote): `/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena`
- Heart budget 3 (`parkStart`), hard. 충돌은 사건당 ♥−1, 비터미널(주민 1박 기절 후 재개).
- 입력은 5키(이동 4 + `stay`=토글)뿐. 클릭·드래그·원격 일괄 조작 금지 (스펙 §2-①·⑥).
- C1: build/legalMask/reads는 페르소나를 보지 않는다. 레이아웃·편성표 rng는 plaza-own salt.
- C11 substring scan: engine.js 소스(주석 포함)에 `document`, `canvas`, `setTimeout`, `window`(단 `typeof window`/`window.ENGINE` 예외) 금지. 영어 주석의 "documents", "window of…"가 스위트를 죽인 전례 있음.
- 모듈 본문은 `PARK_FIELD_SENTINEL`(engine.js:10798) 아래, 마지막 모듈 END 배너 뒤, exports 블록(≈22425) 앞.
- Full suite ≈ 32-35분 — background 전용, 로그는 scratchpad로, tail 파이프 금지. 청크: `TEST_FROM=<i> TEST_TO=<j> node engine.test.js` (런타임 인덱스 — **grep으로 추정 금지**, 청크를 돌려 이름으로 확인).
- derive-never-assert: `PARK_PLAZA_SHIPPABLE`은 미리보기 동안 리터럴 `false` + 관례 주석 (y32/warp 문구, engine.js:20589 부근이 템플릿).
- 모든 수치는 단위 + 시드 범위와 함께 기록. 0/N은 skip 0으로 재측정 후 보고.
- **수치는 움직인다**: 라인 번호·카운트·si·y번호는 참조용 스냅샷(2026-08-03 23:0x) — 각 태스크가 재도출한다. y번호 후보 y59.
- y58 결 분리: 주민은 스스로 걷는다. 컨베이어·차선·밀림 텍스처 금지.

---

### Task 0: 재도출 + 오라클 불변성 베이스라인 (코드 0줄)

**Files:** 없음 (읽기·기록만, scratchpad에 `plaza-baseline.txt`).

**Interfaces:**
- Produces: `plaza-baseline.txt`(불변성 sha256 한 줄), 확정된 y번호·si, tower 모듈의 시임 앵커 목록(후속 태스크 전부가 clone-source로 사용).

- [ ] **Step 1: 로스터 재도출**

```bash
cd "<repo>" && node -e "const E=require('./engine.js');console.log('mechs', Object.keys(E.PARK_FIELD_MECHS).length, Object.keys(E.PARK_FIELD_MECHS).sort().join(','))"
grep -o "id: *'y[0-9]*'" campaign.js | sort -u | tr '\n' ' '; echo
grep -o "si: *[0-9]*" campaign.js | sort -t: -k2 -n | tail -3
```
기록: 등록 메커닉 수, 사용 중 y번호(비면 y59 확정), 최대 si(+1이 새 슬롯 si). 2026-08-03 스냅샷: 22종·y59 빈칸·max si 39 — 병행 프로세스가 움직이므로 **믿지 말고 재도출**.

- [ ] **Step 2: 오라클 불변성 베이스라인 캡처** (y53 Task 0 Step 4의 one-liner 그대로)

```bash
cd "<repo>" && node -e "
const E=require('./engine.js'),crypto=require('crypto');const h=crypto.createHash('sha256');
const ids=Object.keys(E.PARK_FIELD_MECHS).sort();let runs=0,moves=0;
for(const id of ids){const m=E.PARK_FIELD_MECHS[id];if(!m.cell||!m.build)continue;
 for(let s=1;s<=6;s++){for(const p of E.PARK_PERSONAS){
  const P=E.parkPlayout(m.build(m.cell(s)),p);runs++;moves+=P.moves.length;
  h.update(id+'|'+s+'|'+p.join()+'|'+P.reason+'|'+P.turns+'|'+P.hearts+'|'+P.moves.map(v=>v.k||v).join(','));}}}
console.log('modules',ids.length,'runs',runs,'moves',moves,'sha256',h.digest('hex'));" > <scratchpad>/plaza-baseline.txt
cat <scratchpad>/plaza-baseline.txt
```
Task 9에서 `if(id==='plaza')continue;`를 넣고 재실행해 **타 모듈 불변**을 대조한다.

- [ ] **Step 3: clone-source 앵커 확인** — 아래 넷을 열어 실재만 확인(수정 금지):
tower 모듈 헤더 `/* ============ TOWER FIELD MODULE` (engine.js:16846 부근), 등록부 `PARK_FIELD_MECHS.tower = {` (:17213 부근, legalMask의 `'route'/'mate'/'me'` 도메인·stay-onEnter·tick 시임), `_parkTowerNpcStep` (:17055 부근, BFS+`_parkAdvanceDest` 완주 재판독), y19 슬롯 행 (campaign.js:3057 부근, 미리보기 슬롯의 필드 구성). 위치가 다르면 이 파일의 참조를 갱신해 두기.

---

### Task 1: 상수 + 보드 빌더 + 편성표 + cell (TDD)

**Files:**
- Modify: `engine.js` — 마지막 모듈 END 배너 뒤에 새 블록 삽입 + exports 추가.
- Modify: `engine.test.js` — 꼬리에 게이트 2개 append.

**Interfaces:**
- Produces (후속 태스크 전부가 소비):
  - `PARK_PLAZA_N=12, PARK_PLAZA_SPAWN_GAP=4, PARK_PLAZA_COUNT=10, PARK_PLAZA_TELEGRAPH=2, PARK_PLAZA_STUN=1, PARK_PLAZA_TAIL=20, PARK_PLAZA_PIPS=3`
  - `_parkPlazaBuild(cell) -> st` — `park.fieldMech='plaza'`, `park.plaza={entrN,entrS,exitR,exitB,doorKeys:[k0,k1,k2],sigKeys:[s0,s1,s2]}`, `park.dyn.plaza={signals:[true,true,true],sched,next:0,crashes:[],delivered:0,remainR,remainB,lastSpawnBeat:-1}`, 주민은 `park.dyn.ents`(tower 시임).
  - `_parkPlazaCell(seed) -> cell` (`mech.fieldMech:'plaza'`)
  - `sched` 원소: `{beat, color:'R'|'B', entr:'N'|'S'}` — 시드-순수.

- [ ] **Step 1: 실패하는 게이트 2개 작성** (engine.test.js 꼬리, 기존 `test('NAME', () => {...})` 래퍼 스타일)

```js
test('PLAZA-LAYOUT: seed-pure board, three signalled doorways, the 6-beat pin, anchors reachable', () => {
  for (const seed of [1, 7, 23]) {
    const a = E._parkPlazaBuild(E._parkPlazaCell(seed));
    const b = E._parkPlazaBuild(E._parkPlazaCell(seed));
    assert.equal(JSON.stringify(a.park.plaza), JSON.stringify(b.park.plaza));   // C1 determinism
    const n = a.N, Z = a.park.plaza;
    // three doorway gaps in the belt wall, each with its own signal cell on walkway
    assert.equal(Z.doorKeys.length, 3); assert.equal(Z.sigKeys.length, 3);
    for (const k of Z.doorKeys) assert.ok(!a.wall.has(k), 'doorway is open ground');
    for (const k of Z.sigKeys) assert.ok(!a.wall.has(k), 'signal stands on walkway');
    // THE 6-BEAT PIN: farthest two signals are 6 cursor steps apart (walls-only BFS)
    const bfs = (src) => { const d = new Array(n * n).fill(Infinity); d[src] = 0; const q = [src];
      for (let h = 0; h < q.length; h++) { const kk = q[h], x = kk % n, y = (kk / n) | 0;
        for (const dd of [{x:0,y:-1},{x:1,y:0},{x:0,y:1},{x:-1,y:0}]) {
          const nx = x + dd.x, ny = y + dd.y; if (nx < 0 || ny < 0 || nx >= n || ny >= n) continue;
          const nk = ny * n + nx; if (a.wall.has(nk) || d[nk] <= d[kk] + 1) continue;
          d[nk] = d[kk] + 1; q.push(nk); } } return d; };
    let far = 0;
    for (let i = 0; i < 3; i++) { const d = bfs(Z.sigKeys[i]);
      for (let j = 0; j < 3; j++) far = Math.max(far, d[Z.sigKeys[j]]); }
    assert.equal(far, 6, 'farthest signal pair is exactly 6 cursor beats');
    // both exits reachable from both entrances (all signals green = belt gaps open)
    const dN = bfs(Z.entrN), dS = bfs(Z.entrS);
    for (const ex of [Z.exitR, Z.exitB]) { assert.ok(isFinite(dN[ex])); assert.ok(isFinite(dS[ex])); }
    // the belt separates: with ALL doorways walled shut, N cannot reach the south-half exit
    const w2 = new Set(a.wall); for (const k of Z.doorKeys) w2.add(k);
    const bfs2 = (src) => { const d = new Array(n * n).fill(Infinity); d[src] = 0; const q = [src];
      for (let h = 0; h < q.length; h++) { const kk = q[h], x = kk % n, y = (kk / n) | 0;
        for (const dd of [{x:0,y:-1},{x:1,y:0},{x:0,y:1},{x:-1,y:0}]) {
          const nx = x + dd.x, ny = y + dd.y; if (nx < 0 || ny < 0 || nx >= n || ny >= n) continue;
          const nk = ny * n + nx; if (w2.has(nk) || d[nk] <= d[kk] + 1) continue;
          d[nk] = d[kk] + 1; q.push(nk); } } return d; };
    assert.ok(!isFinite(bfs2(Z.entrN)[Z.exitB]), 'doorways are the ONLY belt passages');
  }
});

test('PLAZA-TIMETABLE: 10 residents, 4-beat gaps, colour totals, round-robin entrances, seed variation', () => {
  const counts = new Set();
  for (const seed of [1, 2, 3, 7, 23]) {
    const st = E._parkPlazaBuild(E._parkPlazaCell(seed));
    const S = st.park.dyn.plaza.sched;
    assert.equal(S.length, 10);
    for (let i = 0; i < 10; i++) {
      assert.equal(S[i].beat, 2 + i * 4, 'spawn beats are 2,6,..,38');
      assert.ok(S[i].color === 'R' || S[i].color === 'B');
      assert.ok(S[i].entr === 'N' || S[i].entr === 'S');
      if (i > 0) assert.notEqual(S[i].entr, S[i - 1].entr, 'entrances round-robin');
    }
    const r = S.filter(e => e.color === 'R').length;
    assert.ok(r >= 3 && r <= 7, 'colour totals stay mixed after seed flips');
    counts.add(S.map(e => e.color + e.entr).join(''));
  }
  assert.ok(counts.size >= 3, 'seeds vary the timetable');
});
```

- [ ] **Step 2: FAIL 확인** — 새 게이트의 런타임 인덱스를 청크로 찾은 뒤 실행. Expected: `E._parkPlazaCell is not a function`.

- [ ] **Step 3: 모듈 코어 구현** — 마지막 모듈 END 배너 뒤에 삽입. 헤더는 tower 헤더(:16846)의 산문 스타일로: 관점 반전 계승·커서 출퇴근 경제·"하트를 쓴다, 죽이지 않는다"·5키 계약을 선언. 이어서:

```js
const PARK_PLAZA_N = 12;
const PARK_PLAZA_SPAWN_GAP = 4;
const PARK_PLAZA_COUNT = 10;
const PARK_PLAZA_TELEGRAPH = 2;   // spawn blinks this many beats ahead
const PARK_PLAZA_STUN = 1;
const PARK_PLAZA_TAIL = 20;       // beat cap = last ACTUAL spawn beat + TAIL (spec §3-7)
const PARK_PLAZA_PIPS = 3;        // v1.1 patience (Task 5 wires it; the constant is pinned now)
const _PARK_PLAZA_DIRS = [{ x: 0, y: -1 }, { x: 1, y: 0 }, { x: 0, y: 1 }, { x: -1, y: 0 }]; // 상>우>하>좌 (BFS tie-break, spec §3-5)
```

보드(스펙 §3의 좌표 확정판 — 12×12, 테두리 벽, **벨트 벽 row y=6** span x=1..10, 문간(gap) x=3·6·9):

```
x:            0 1 2 3 4 5 6 7 8 9 10 11
y= 1                N(6,1) 입구
y= 3   exitR(10,3) 빨강 출구 (동·북반)
y= 5        sig0(3,5)  sig1?  sig2(9,5)
y= 6   ####  door(3,6)  door(6,6)  door(9,6)  ####   <- 벨트 벽
y= 7             sig1(6,7)
y= 9   exitB(1,9) 파랑 출구 (서·남반)
y=10                S(6,10) 입구
```

- `wall`: 테두리 전체 + row 6의 x=1..10 중 {3,6,9} 제외. 키오스크 없음(v1 — 벨트가 유일한 분리대).
- 앵커: `entrN=K(6,1)`, `entrS=K(6,10)`, `exitR=K(10,3)`, `exitB=K(1,9)`, `sigKeys=[K(3,5),K(6,7),K(9,5)]`, `doorKeys=[K(3,6),K(6,6),K(9,6)]` — sig1을 y=7에 두는 이유: sig0↔sig2가 정확히 6박(레이아웃 게이트의 핀), sig1은 반대편 접근이라 커서 동선이 십자형이 된다.
- 대각 출구 배치의 함의(스펙 §3 확정): N 스폰의 파랑과 S 스폰의 빨강만 벨트를 건넌다 — 교차 흐름이 문간과 광장 한복판 양쪽에서 만난다.
- rng: `rng((seed * 7433 + 2897) >>> 0 || 1)` (plaza-own salt). 시드 소비: 시작 색(R/B), 시작 입구(N/S), 그리고 색 뒤집기 인덱스 2개 `j1,j2 = cs(2,8)` — `sched[j1].color`/`sched[j2].color`를 반전(같으면 한 번만). 입구는 라운드로빈 고정.
- 완주 문법(tower의 "NPC가 보석을 먹는" 시임 재사용): `exitR`/`exitB` 칸에 chain 보석 1개씩(v=0). 배달마다 `score[0] += 1`; 그 색의 남은 배달(`remainR`/`remainB`)이 0이 되는 배달에서 그 출구 보석을 `alive=false` + `_parkAdvanceDest(P)` — 둘 다 죽으면 chain 소진 = complete (tower :17092-17094의 관용구 그대로).
- `park.dyn = _parkDynInit(st)` 뒤 `park.dyn.plaza = {...}` 채우고, 주민은 `park.dyn.ents = []`(스폰이 push).
- `_parkPlazaCell(seed)`: tower의 `_parkTowerCell`(:17026)을 복제, `fieldMech:'plaza'`·`minTurns`는 편성표 상한(= 38 + PARK_PLAZA_TAIL) 반영해 조정.

- [ ] **Step 4: PASS 확인** — Step 2와 같은 청크. 6박 핀이 어긋나면 sig 좌표를 움직이지 말고 **벨트의 gap 좌표**를 먼저 의심(핀은 상수, 기하가 종속).

- [ ] **Step 5: exports + 커밋**

exports 블록에 `PARK_PLAZA_N, PARK_PLAZA_SPAWN_GAP, PARK_PLAZA_COUNT, PARK_PLAZA_TELEGRAPH, PARK_PLAZA_STUN, PARK_PLAZA_TAIL, PARK_PLAZA_PIPS, _parkPlazaCell, _parkPlazaBuild` 추가.

```bash
cd "<repo>" && for w in document canvas setTimeout; do echo "$w:$(grep -c "$w" engine.js)"; done && sed -e 's/typeof window//g' -e 's/window\.ENGINE//g' engine.js | grep -c window
git add engine.js engine.test.js && git commit -m "feat(park): plaza core — the belt wall, three signalled doorways, the seed-pure timetable"
```
Expected: grep 카운트가 편집 전과 동일(비교: `git show HEAD~1:engine.js | grep -c …`), window 잔여 0.

---

### Task 2: 주민 세계 — BFS 보행 + 박자 해소 (신호·커서 상호작용 없이) (TDD)

**Files:**
- Modify: `engine.js` — plaza 블록 계속: `_parkPlazaResidentIntent`, `_parkPlazaResolve`, `_parkPlazaSpawnTick`, 임시 등록(`build/cell/tick`만).
- Modify: `engine.test.js` — `PLAZA-RESOLVE`, `PLAZA-DELIVER` 게이트.

**Interfaces:**
- Consumes: Task 1의 빌더·편성표.
- Produces:
  - `_parkPlazaResidentIntent(st, ent) -> key` — 열린-신호 그래프 BFS 다음 칸(기절이면 자기 칸). 순수, C1.
  - `_parkPlazaResolve(P, intents) -> void` — 스펙 §4-4의 fixpoint 해소(행렬 물리·순환 보수 핀·충돌 ①②·기절·♥ 청구·confession `dyn.plaza.crashes.push({beat,key,members})`).
  - `_parkPlazaSpawnTick(P) -> void` — §4-7 (점유 시 1박 지연, `lastSpawnBeat` 갱신).
  - ent 형태: `{ x, y, color, exitKey, stun, pips, spawnIdx, done }`.

- [ ] **Step 1: 실패하는 게이트 작성**

```js
test('PLAZA-RESOLVE: queue physics, swap, rotation cycle, n-way — the fixpoint pins', () => {
  const st = E._parkPlazaBuild(E._parkPlazaCell(7));
  const P = E.parkStart(st);
  const D = st.park.dyn, mk = (x, y, ex) => ({ x, y, color: 'R', exitKey: ex, stun: 0, pips: 3, spawnIdx: D.ents.length, done: false });
  const n = st.N, Z = st.park.plaza;
  // (a) QUEUE, NOT A CRASH: A stays, B intends A's cell -> B stays too, zero hearts, zero crashes
  D.ents.push(mk(6, 3, Z.exitB)); D.ents.push(mk(6, 2, Z.exitB));
  D.ents[0].stun = 1;                                     // force A still this beat
  const h0 = P.hearts;
  E._parkPlazaResolve(P, [D.ents[0].y * n + D.ents[0].x, D.ents[0].y * n + D.ents[0].x]); // both "arrive at" A's cell
  assert.equal(P.hearts, h0); assert.equal(D.plaza.crashes.length, 0);
  assert.equal(D.ents[1].x, 6); assert.equal(D.ents[1].y, 2, 'follower held in queue');
  // (b) SWAP: both keep their cells, one heart, both stunned
  D.ents.length = 0; D.ents.push(mk(4, 2, 99)); D.ents.push(mk(5, 2, 99));
  E._parkPlazaResolve(P, [2 * n + 5, 2 * n + 4]);
  assert.equal(P.hearts, h0 - 1); assert.equal(D.plaza.crashes.length, 1);
  assert.ok(D.ents[0].x === 4 && D.ents[1].x === 5, 'swap: both keep cells');
  assert.ok(D.ents[0].stun === E.PARK_PLAZA_STUN && D.ents[1].stun === E.PARK_PLAZA_STUN);
  // (c) ROTATION CYCLE (3-ring) resolves CONSERVATIVE: all stay, no hearts (spec §4-4 pin)
  D.ents.length = 0; D.plaza.crashes.length = 0;
  D.ents.push(mk(2, 2, 99)); D.ents.push(mk(3, 2, 99)); D.ents.push(mk(3, 3, 99));
  const h1 = P.hearts;
  E._parkPlazaResolve(P, [2 * n + 3, 3 * n + 3, 2 * n + 2]);  // 2,2->3,2 ; 3,2->3,3 ; 3,3->2,2
  assert.equal(P.hearts, h1); assert.equal(D.plaza.crashes.length, 0);
  assert.ok(D.ents.every((e, i) => e.x === [2, 3, 3][i] && e.y === [2, 2, 3][i]), 'cycle: all stay');
  // (d) N-WAY into one empty cell: ONE heart, lowest spawnIdx occupies, rest bounce
  D.ents.length = 0;
  D.ents.push(mk(5, 4, 99)); D.ents.push(mk(7, 4, 99)); D.ents.push(mk(6, 3, 99));
  E._parkPlazaResolve(P, [4 * n + 6, 4 * n + 6, 4 * n + 6]);
  assert.equal(P.hearts, h1 - 1); 
  assert.ok(D.ents[0].x === 6 && D.ents[0].y === 4, 'lowest spawnIdx occupies');
  assert.ok(D.ents[1].x === 7 && D.ents[2].y === 3, 'others bounce to origin');
});

test('PLAZA-DELIVER: spawn delay on occupied entrance, delivery scores, completion, beat cap', () => {
  const st = E._parkPlazaBuild(E._parkPlazaCell(3));
  const P = E.parkStart(st);
  const D = st.park.dyn;
  // drive real beats with parkStep('stay') — cursor idles, the world runs
  let sawDelay = false, beats = 0;
  const capOf = () => D.plaza.lastSpawnBeat + E.PARK_PLAZA_TAIL;
  while (!P.over && beats < 200) { E.parkStep(P, 'stay'); beats++;
    if (D.plaza.delayed > 0) sawDelay = sawDelay || true; }
  assert.ok(P.over, 'run ends');
  assert.ok(D.plaza.delivered >= 0 && D.plaza.delivered <= 10);
  assert.equal(st.score[0], D.plaza.delivered, 'score mirrors deliveries');
  assert.ok(D.beat <= capOf() + 1, 'beat cap = last ACTUAL spawn + TAIL holds');
  // every crash carries its confession shape
  assert.ok(D.plaza.crashes.every(c => typeof c.beat === 'number' && Array.isArray(c.members)));
});
```

- [ ] **Step 2: FAIL 확인** — 청크. Expected: `_parkPlazaResolve is not a function`.

- [ ] **Step 3: 구현** — 스펙 §4를 코드로. 뼈대:

```js
// spec §4-3: BFS over the open-signal graph. Red doorway = blocked cell for residents ONLY.
function _parkPlazaDoorShut(st, key) {
  const Z = st.park.plaza, D = st.park.dyn.plaza;
  const i = Z.doorKeys.indexOf(key);
  return i >= 0 && !D.signals[i];
}
function _parkPlazaResidentIntent(st, ent) {
  const n = st.N;
  if (ent.stun > 0 || ent.done) return ent.y * n + ent.x;
  const src = ent.y * n + ent.x;
  const dist = new Array(n * n).fill(Infinity), parent = new Array(n * n).fill(-1);
  dist[src] = 0; const q = [src];
  for (let h = 0; h < q.length; h++) {
    const kk = q[h], x = kk % n, y = (kk / n) | 0;
    for (const d of _PARK_PLAZA_DIRS) {                    // 상>우>하>좌 = the tie-break (spec §3-5)
      const nx = x + d.x, ny = y + d.y;
      if (nx < 0 || ny < 0 || nx >= n || ny >= n) continue;
      const nk = ny * n + nx;
      if (dist[nk] < Infinity) continue;
      if (st.wall.has(nk)) continue;
      if (_parkPlazaDoorShut(st, nk)) continue;
      // ^ Task 5가 platoon용으로 이 줄만 교체한다: if (_parkPlazaDoorShut(st, nk) && nk !== ent.platoonDoor) continue;
      dist[nk] = dist[kk] + 1; parent[nk] = kk; q.push(nk);
    }
  }
  if (!isFinite(dist[ent.exitKey])) return src;            // no-path -> stay (spec §3-5)
  let cur = ent.exitKey; while (parent[cur] !== src && parent[cur] >= 0) cur = parent[cur];
  return parent[cur] === src ? cur : src;
}
// spec §4-4: the fixpoint. CONSERVATIVE: nothing moves until its target is PROVEN free this beat.
function _parkPlazaResolve(P, intents) {
  const st = P.st, n = st.N, D = st.park.dyn, ents = D.ents, Z = D.plaza;
  const stay = ents.map((e, i) => intents[i] === e.y * n + e.x);
  // pass 1 — swaps: both keep cells, one heart per event, both stunned
  for (let i = 0; i < ents.length; i++) for (let j = i + 1; j < ents.length; j++) {
    if (stay[i] || stay[j]) continue;
    const ki = ents[i].y * n + ents[i].x, kj = ents[j].y * n + ents[j].x;
    if (intents[i] === kj && intents[j] === ki) {
      stay[i] = stay[j] = true; ents[i].stun = ents[j].stun = PARK_PLAZA_STUN;
      P.hearts--; Z.crashes.push({ beat: D.beat, key: kj, members: [i, j] });
      st.fx.push({ k: 'crash', x: ents[j].x, y: ents[j].y });
    }
  }
  // pass 2 — conservative fixpoint: a mover is RELEASED only when its target cell is empty,
  // or its occupant is itself a released mover this beat. Cycles never release (spec §4-4 pin).
  const occupied = new Map(); ents.forEach((e, i) => { if (!e.done) occupied.set(e.y * n + e.x, i); });
  const released = new Array(ents.length).fill(false);
  let changed = true;
  while (changed) { changed = false;
    for (let i = 0; i < ents.length; i++) {
      if (stay[i] || released[i] || ents[i].done) continue;
      const occ = occupied.get(intents[i]);
      if (occ === undefined || (released[occ] && intents[occ] !== ents[i].y * n + ents[i].x)) {
        released[i] = true; changed = true;
      }
    }
  }
  // pass 3 — among released movers, contested targets are crashes (①): lowest spawnIdx wins
  const byTarget = new Map();
  for (let i = 0; i < ents.length; i++) if (released[i]) {
    if (!byTarget.has(intents[i])) byTarget.set(intents[i], []);
    byTarget.get(intents[i]).push(i);
  }
  for (const [key, group] of byTarget) {
    group.sort((a, b) => ents[a].spawnIdx - ents[b].spawnIdx);
    const winner = group[0];
    ents[winner].x = key % n; ents[winner].y = (key / n) | 0;
    if (group.length > 1) {
      P.hearts--; Z.crashes.push({ beat: D.beat, key, members: group.slice() });
      st.fx.push({ k: 'crash', x: key % n, y: (key / n) | 0 });
      for (const l of group) ents[l].stun = PARK_PLAZA_STUN;   // winner included: the pile-up
    }
  }
}
```
(pass 2의 released 조건은 게이트 (a)(c)가 핀 — (a) 정지 점유자의 칸은 released가 못 되고, (c) 순환은 서로가 서로를 기다려 영원히 released 안 됨 = 전원 제자리. 구현이 게이트와 어긋나면 **게이트가 옳다**.)

`tick` 임시 등록(§4의 2·5는 Task 5, 3·4·6·7만): 기절 감쇠 → intent 수집 → `_parkPlazaResolve` → 배달(출구 도달 ent `done=true`, `delivered++`, `score[0]+=1`, remain 색 카운트 0이면 출구 보석 `alive=false` + `_parkAdvanceDest(P)`) → `_parkPlazaSpawnTick`. `PARK_FIELD_MECHS.plaza = { build, cell, tick }` 최소 등록(admits는 Task 6, reads도 Task 6 — 등록 전까지 REGISTRY 게이트가 붉으면 Task 6까지 등록을 미루고 로컬 함수로만 게이트를 세워도 된다; 어느 쪽이든 **전체 스위트는 Task 9에서만** 판정).

- [ ] **Step 4: PASS 확인** — 두 게이트 청크. (b)의 hearts 대조가 어긋나면 사건당 1회 원칙(3자 = 한 번)을 먼저 의심.

- [ ] **Step 5: 커밋** — `feat(park): plaza residents — the conservative fixpoint, the queue that never bills, the crash that does`

---

### Task 3: 커서 + 신호 (TDD)

**Files:**
- Modify: `engine.js` — plaza 등록에 `legalMask`, `onEnter` 추가; `_parkPlazaResidentIntent`의 red-doorway 차단이 실전 발화.
- Modify: `engine.test.js` — `PLAZA-TOGGLE` 게이트.

**Interfaces:**
- Consumes: Task 1-2 전부.
- Produces: `legalMask(P,key,who)` — `'me'`(커서)는 벽만 차단(광장 전역 주행), `'mate'`/`'route'`는 tower 시임을 따르되 v1 보드에 deep/water가 없어 사실상 무마스크. `onEnter(P,ev)` — `ev.mvKey==='stay' && Z.sigKeys.includes(ev.toKey)`면 해당 신호 반전(+`fx {k:'toggle'}`), **dyn.used 잠금 없음**(tower와 달리 토글은 무제한 — 커서 출퇴근이 비용이다).

- [ ] **Step 1: 실패하는 게이트**

```js
test('PLAZA-TOGGLE: stay flips per beat, red doorway queues residents, green releases them', () => {
  const st = E._parkPlazaBuild(E._parkPlazaCell(7));
  const P = E.parkStart(st);
  const D = st.park.dyn, Z = st.park.plaza, n = st.N;
  // teleport-free: walk the cursor onto signal 1 by legal steps is slow — pin the cursor there
  st.pos[0].x = Z.sigKeys[1] % n; st.pos[0].y = (Z.sigKeys[1] / n) | 0;
  assert.equal(D.plaza.signals[1], true);
  E.parkStep(P, 'stay');
  assert.equal(D.plaza.signals[1], false, 'stay toggled red');
  E.parkStep(P, 'stay');
  assert.equal(D.plaza.signals[1], true, 'second stay toggled green (1 per beat)');
  E.parkStep(P, 'stay');                                     // red again for the queue probe
  // plant a resident one step north of door 1; red door must hold it for 3 beats
  D.ents.push({ x: Z.doorKeys[1] % n, y: (Z.doorKeys[1] / n | 0) - 1, color: 'B', exitKey: Z.exitB, stun: 0, pips: 3, spawnIdx: 90, done: false });
  const before = { x: D.ents[D.ents.length - 1].x, y: D.ents[D.ents.length - 1].y };
  for (let g = 0; g < 3; g++) E.parkStep(P, 'left');         // cursor walks away; door stays red
  const held = D.ents[D.ents.length - 1];
  assert.ok(held.x === before.x && held.y === before.y, 'red doorway holds the resident');
  assert.equal(P.hearts, 3, 'queueing at a red door never bills');
});
```

- [ ] **Step 2: FAIL 확인.** Expected: signals[1]이 안 뒤집히거나 주민이 문간을 통과.

- [ ] **Step 3: 구현** — 등록부에 추가 (tower :17220-17243이 clone-source, 델타: 커서는 광장 전역·토글 무제한·게이트 대신 신호 배열):

```js
legalMask: (P, key, who) => {
  if (who === 'route') return false;
  if (who === 'mate') return P.st.wall.has(key);
  return P.st.wall.has(key);                     // 'me': walls only — the whole plaza is the tower now
},
onEnter: (P, ev) => {
  const st = P.st, D = st.park.dyn;
  if (ev.mvKey !== 'stay') return;               // only a HOLD toggles (the seam fires onEnter on stay)
  const i = st.park.plaza.sigKeys.indexOf(ev.toKey);
  if (i < 0) return;
  D.plaza.signals[i] = !D.plaza.signals[i];      // unlimited toggles — the commute is the cost
  st.fx.push({ k: 'toggle', x: ev.to.x, y: ev.to.y });
},
```
주의: 커서가 deep-entry 과금을 만나지 않는 이유는 tower처럼 **구조적**이어야 한다 — v1 보드에는 deep/water가 없다. 빌더에 deep을 넣게 되는 순간 이 전제가 깨지므로, 넣지 말 것(스펙 §3에 없음).

- [ ] **Step 4: PASS 확인** — 청크.
- [ ] **Step 5: 커밋** — `feat(park): plaza signals — the stay toggle, the red doorway, the queue that waits`

---

### Task 4: falsifier 하네스 + 투입 판정 (코드는 하네스만)

**Files:**
- Create: `docs/superpowers/plans/2026-08-03-plaza-measure.js` (mode-dispatch, y51/y53 하네스 형태: 헤더 + modes + no-args usage).

**Interfaces:**
- Consumes: Tasks 1-3 (등록된 build/cell/tick/onEnter/legalMask).
- Produces: 기록된 수치(하네스 헤더 + 이 플랜 Results 절) — `bots` 모드(전부-닫기/전부-무시/greedy 기준선, 시드 1..10 점수·심장·crash 수), `doublebind` 모드(스펙 §6-2 술어, 시드 1..10 성립 수), 그리고 **patience 투입 판정**.

- [ ] **Step 1: 하네스 작성** — 봇은 오라클/reads를 거치지 않고 `parkStep`을 직접 모는 커서 정책 함수다(페르소나 아님 — falsifier는 게이트 밖 도구). 모드:
  - `bots`: 세 정책 각각 시드 1..10 × 1런. **전부-닫기 봇**: 개장 즉시 세 신호로 순회하며 전부 빨강, 이후 가장 오래 기다린 행렬의 신호만 1박 개방 후 재폐쇄(스펙 §6 표). **전부-무시 봇**: 매 박 'stay'가 아닌 고정 순찰(토글 0회 — 신호기 칸에 서지 않는 루프). **greedy 기준선**: 다음 H=6박의 의도를 신호 동결 가정으로 전개해 가장 임박한 충돌의 관할 신호로 BFS 이동, 도착하면 토글. 출력: `bot, seed, delivered, hearts, crashes, reason` 표 + 평균.
  - `doublebind`: greedy 런의 매 박마다 스펙 §6-2 술어(`dist+1 ≤ k` 두 개 ∧ 순차 불가) 평가, 시드별 성립 박 수. 술어의 "현 신호 상태 유지 가정"은 하네스 주석으로 명시(스펙 §6의 주의).
  - `admission`: Task 6 이후 재사용(시드 1..40 admits 스윕 + whys 델타).

- [ ] **Step 2: 스윕 실행 + 판정 기록**

```bash
node docs/superpowers/plans/2026-08-03-plaza-measure.js bots
node docs/superpowers/plans/2026-08-03-plaza-measure.js doublebind
```
판정표 (스펙 §6):
| 결과 | 처방 |
|---|---|
| 전부-닫기 봇이 greedy ≥ | **Task 5 진행** (patience 투입) |
| 전부-무시 봇이 greedy ≥ | 편성표 밀도 상향(간격 4→3) 후 재스윕 — 상수 하나, counterfactual 수치를 하네스 헤더에 |
| double-bind < 3/10 | 신호기 기하 재조정(6박 핀은 유지, 벨트 gap 좌표 이동) 후 재스윕 |
| 둘 다 greedy 미만 ∧ double-bind ≥ 3/10 | **Task 5 건너뜀** (v1.1 보류 — 스펙 §5는 조건부) |

- [ ] **Step 3: 커밋** — `measure(park): plaza falsifiers — the two degenerate bots, the double-bind census, verdicts recorded`

---

### Task 5: patience 핍 + jaywalk platoon (Task 4 판정이 "투입"일 때만) (TDD)

**Files:**
- Modify: `engine.js` — tick에 §4-2(트리거)·§4-5(소모) 배선, `_parkPlazaResidentIntent`에 platoon 문간 예외.
- Modify: `engine.test.js` — `PLAZA-PLATOON` 게이트.

**Interfaces:**
- Consumes: Tasks 1-3. ent에 이미 있는 `pips` 필드 + `platoonDoor`(무시 중인 문간 key, 평시 `null`).
- Produces: 스펙 §5의 전부 — 0이 된 **다음 박** 발효, 그 신호 하나만 무시, 성원별 해제(통과 또는 경로 제외), 신규 도착자 비편입(핍 3 신규), 재부여.

- [ ] **Step 1: 실패하는 게이트**

```js
test('PLAZA-PLATOON: pips decay only while held, fire NEXT beat, ignore ONE door, release per member', () => {
  const st = E._parkPlazaBuild(E._parkPlazaCell(7));
  const P = E.parkStart(st);
  const D = st.park.dyn, Z = st.park.plaza, n = st.N;
  D.plaza.signals[1] = false;                                 // door 1 red
  const dx = Z.doorKeys[1] % n, dy = (Z.doorKeys[1] / n) | 0;
  D.ents.push({ x: dx, y: dy - 1, color: 'B', exitKey: Z.exitB, stun: 0, pips: 3, spawnIdx: 90, done: false, platoonDoor: null });
  st.pos[0].x = 1; st.pos[0].y = 1;                           // cursor far away
  for (let g = 0; g < 3; g++) E.parkStep(P, 'stay');          // three held beats burn three pips
  assert.equal(D.ents[D.ents.length - 1].pips, 0);
  const e = D.ents[D.ents.length - 1];
  assert.ok(e.x === dx && e.y === dy - 1, 'pip 0 beat: not through yet (fires NEXT beat)');
  E.parkStep(P, 'stay');
  assert.equal(e.platoonDoor, Z.doorKeys[1], 'platoon state on');
  assert.ok(e.y >= dy, 'walked through the red door');
  E.parkStep(P, 'stay');
  // release: once past (or rerouted off) the door, state drops and future red doors get fresh pips
  assert.ok(e.platoonDoor === null || e.y > dy, 'release per member after passage');
});
```

- [ ] **Step 2: FAIL 확인.**
- [ ] **Step 3: 구현** — intent의 차단 검사에서 `nk === ent.platoonDoor`면 통과 허용; tick §4-5에서 "빨강 문간에 막혀 이번 박 못 움직인" 판정은 (의도==자기 칸) ∧ (BFS가 문간 앞에서 끊김)으로: 문간 인접 + 후미 행렬은 **직전 resolve에서 stay로 판정된 사슬**을 따라 전파. 트리거는 §4-2(전 박 소모로 0이 된 성원 → `platoonDoor = 그 문간`). 해제: 성원의 `(x,y)`가 문간을 지나면(문간 key가 자기 뒤), 또는 이번 박 BFS 최단로가 그 문간을 포함하지 않으면 `platoonDoor = null` + 이후 새로 막히면 `pips = PARK_PLAZA_PIPS` 재부여.
- [ ] **Step 4: PASS + Task 4 `bots` 재스윕** — 전부-닫기 봇이 이제 지는지(직렬 방류가 platoon crash를 유발) 수치로 확인, 하네스 헤더에 before/after 기록.
- [ ] **Step 5: 커밋** — `feat(park): plaza patience — the promise a red light makes, the platoon that keeps it`

---

### Task 6: reads + admits + 미리보기 핀 (TDD)

**Files:**
- Modify: `engine.js` — `_parkPlazaSteer`(greedy 트리아지 — Task 4 봇과 같은 예측기 공유), `reads`(세 마음 공용 v1), `_parkPlazaAdmissible` + `_PARK_PLAZA_WHYS` + `parkPlazaWhys`, `PARK_PLAZA_SHIPPABLE = false` 리터럴 + 관례 주석, exports.
- Modify: `engine.test.js` — `PLAZA-ADMIT` 게이트, 등록에 `admits` 배선.

**Interfaces:**
- Consumes: Tasks 1-5.
- Produces: `admits: _parkPlazaAdmissible`, `parkPlazaWhys() -> {complete:0,dead:0,few:0}`, `PARK_PLAZA_SHIPPABLE`(리터럴 false). reads: `G/C/N` 전부 `{ engaged: (P,ctx)=>ctx.live, prefer: (P,legal,ctx)=>_parkPlazaSteer(P,legal,ctx) }` — **v1 한정 공용**(승격 세션이 분화; 스펙 §9). prefer는 좁히기만, 빈 집합이면 전체 반환(시임 계약).

- [ ] **Step 1: 실패하는 게이트** (y53 `Y53-BEACON-ADMIT` 형태 — 대표 시드 2개 + 제로-델타 규율)

```js
test('PLAZA-ADMIT: sample seeds admit with an all-zero reject delta', () => {
  const before = E.parkPlazaWhys();
  for (const seed of [7, 21]) {
    assert.equal(E._parkPlazaAdmissible(E._parkPlazaCell(seed)), true, 'seed ' + seed + ' admits');
  }
  const after = E.parkPlazaWhys();
  for (const k of Object.keys(after)) assert.equal(after[k] - before[k], 0, 'reject ' + k + ' clean on admitted seeds');
});
```
(7/21이 실제로 admit 안 되면 Task 4 `admission` 모드의 스윕에서 admit되는 시드 둘로 재핀 + 게이트 주석에 사유 — y53 관례.)

- [ ] **Step 2: FAIL 확인.** Expected: `parkPlazaWhys is not a function`.
- [ ] **Step 3: 구현** — `_parkPlazaAdmissible(cell)`: 6 페르소나 playout 전부 `reason==='complete'`(아니면 `dead++` 또는 `complete++` — 미완주 사유별), `delivered >= 8`(아니면 `few++`). y53 필터(:20874 부근이 아닌 beacon 블록의 admissible)를 형태 참조. `PARK_PLAZA_SHIPPABLE = false` 리터럴에 warp 관례 주석. exports에 `_parkPlazaAdmissible, parkPlazaWhys, PARK_PLAZA_SHIPPABLE` 추가.
- [ ] **Step 4: PASS + 스윕**

```bash
node docs/superpowers/plans/2026-08-03-plaza-measure.js admission   # 시드 1..40, K/40 + whys 델타
```
**K ≥ 1이 착석 최소선**(스펙 §2-③ — y51 0/40 전례). K가 0이면 착석 금지: greedy steer의 예측 지평 H(6→8) → 편성표 간격(4→5) 순으로 레버 하나씩, counterfactual 기록.
- [ ] **Step 5: 커밋** — `feat(park): plaza filter — the shared triage read, the honest whys, the preview pin`

---

### Task 7: painter + clock + 판독 범례

**Files:**
- Modify: `app.js` — `_paintParkPlaza` + `PARK_FIELD_RENDER.plaza = _paintParkPlaza;` (마지막 모듈 painter 블록 뒤), `PARK_FIELD_CLOCK.plaza`(clock 레지스트리, :5228 부근 블록), #readguide 범례 항목.

**Interfaces:**
- Consumes: `E._parkPlazaBuild`의 fixture(`park.plaza`), `dyn.plaza`, 공유 프리미티브 `_parkActor`, `_alpha`, `drawHeartCrack`.
- Produces: 허브 썸네일·라이브 플레이 양쪽에서 읽히는 plaza 보드.

- [ ] **Step 1: painter 작성** — 마크 목록(헤더 주석에 각 마크 + 이유, 모듈 관례):
  1. **관제-어스름 톤**: tower의 cool slate wash(app.js:7850 부근, `_paintParkTower`) 계승 — 같은 계열 팔레트.
  2. **주민**: `_parkActor` 축소형 + 출구 색 테두리(빨강/파랑). 기절은 statue 'sent' 유사 표시. 앵커 글리프(보석·동반자·♥)는 공용 그대로.
  3. **신호등**: sigKeys 칸에 2색 등(초록/빨강), 관할 doorKey 칸에 같은 색 얇은 차단선 — "틴트가 곧 판정"(beacon 관용구).
  4. **스폰 예고**: 편성표상 `PARK_PLAZA_TELEGRAPH`박 내 스폰의 입구 칸을 점멸 dash + 색 미리보기(beacon의 breathing-dash 관용구).
  5. **patience 핍**(v1.1 배선 시): 대기 주민 발치에 pips 잔량 점 3개(statue pip 관용구).
  6. **배달 핍 + 편성표 잔량**: 출구 곁에 배달 수 pips, 다음 스폰까지 남은 박 pip 행 — `PARK_FIELD_CLOCK.plaza = _clockOwn(['crash','toggle'], '<다음 스폰 예고 dash + patience 핍 — 이 판의 시간축>')`. **시계는 장면 맨 마지막에** 그린다(레지스트리 관례).
  7. fx: `crash` → `drawHeartCrack`(사건 칸), `toggle` → tower의 toggle 표시 재사용.
  가드 첫 줄: `if (!st.park || !st.park.plaza || !st.park.dyn || !st.park.dyn.plaza) return;` 전 좌표 `x0,y0,cell` 산술, 선폭 `Math.max(1, cell*k)`.
- [ ] **Step 2: 캡처 스모크** — Playwright MCP: `window.__PARK_CAPTURE__ = true`를 **로드 전** 주입(Date.now 동결은 로드 시점부터 — assemble veil 함정), y59 셀 진입 → 박 0·4·8 프레임 캡처(`parkGameInput('stay')`로 전진). Expected: 신호 토글 전후 문간 차단선 변화, 스폰 점멸, 행렬이 보임. `browser_console_messages` 무오류. **픽셀을 안 보고 "됐다"고 하지 않는다.**
- [ ] **Step 3: #readguide 범례 항목 추가** — READOUT-LEGEND-COVERS 게이트가 새 마크를 요구하면 그 게이트의 등록부에 plaza 항목을 더한다(게이트가 이름을 대준다).
- [ ] **Step 4: 커밋** — `feat(park): plaza painter — the dusk tone, the two-colour crowd, the doorway light that rules`

---

### Task 8: 착석 + y19 은퇴 (TDD-ish: 게이트 맵 먼저)

**Files:**
- Modify: `campaign.js` — 슬롯 행 append(PARK_CROSSINGS 꼬리), Y-batch 래퍼, `PARK_Y59_SHIPPABLE`(TDZ 블록), exports (y53 Task 5가 정확한 절차 원형 — campaign.js:3346의 y53 행이 아니라 **y19 행(:3057)의 미리보기 형태**를 복제).
- Modify: `engine.test.js` — 게이트 맵 5곳: FIELD_SHIPPABLE(+`plaza: E.PARK_PLAZA_SHIPPABLE`), fieldChecked 카운트 +1, PIN 맵(+`y59: E.PARK_PLAZA_SHIPPABLE`), CROSS-DEMO-SEAM added 목록(+'y59'), HUB-BADGE-FIT 타일 수 +1 — **전부 awk로 현재 값을 재도출 후 편집**(라인 번호 신뢰 금지).

- [ ] **Step 1: 게이트 맵 먼저 편집 → RED 확인** — y53의 red-first 규율: 맵을 먼저 고치고 CAMP-CROSS-SWEEP·CAMP-SHIP-UNMOVED 청크가 "y59 슬롯 없음"을 이름으로 붉히는 걸 본다.
- [ ] **Step 2: 슬롯 착석** — `{ id: 'y59', ship: false, open: true, kind: 'm1', mechanic: 'plaza', si: <Task 0 재도출값>, demoMech: <y19 행의 시연 다리 그대로 — 관점-반전 서사(걷는 자를 보다가 조종하게 됨)를 계승>, playMech: { goalMech: 'harvest', safetyMech: 'static', fieldMech: 'plaza' } }` + 헤더 주석에 Task 4·6의 실측 수치(y51 정직성 관례). **타일 표시 이름 "관제탑" 계승**: 이름의 원천을 재도출(`grep -rn "관제탑\|tileName\|name:" campaign.js app.js | grep -i "y19\|tower"`)해 y59로 옮긴다 — 이름이 튜토리얼에만 있으면 이 단계는 튜토리얼 갱신으로 대체.
- [ ] **Step 3: 착석 청크 GREEN** — CAMP-CROSS-SWEEP, CAMP-SHIP-UNMOVED, CROSS-DEMO-SEAM, CAMP-SEAT-ADMITS, HUB-BADGE-FIT (인덱스는 청크 실행으로 확인). CAMP-SEAT-ADMITS: y59의 시드 셀이 self-admit해야 — 안 되면 Task 6 회귀로 취급, RECORDED 목록 연장 금지.
- [ ] **Step 4: y19 은퇴 (별도 커밋)** — 먼저 tower 모듈이 다른 슬롯의 시연 다리인지 재도출: `grep -n "tower" campaign.js | grep -v y19`. 시연 다리면 **슬롯만 삭제·모듈 보존**(y3 관례), 아니면 슬롯 삭제 + 모듈 보존 여부를 커밋 메시지에 사유와 함께 기록(모듈 삭제는 FIELD-REGISTRY-SURFACE의 카운트와 불변성 베이스라인을 움직이므로 이 계획에서는 **보존**을 기본값으로 한다). 슬롯 삭제 시 게이트 맵 5곳 카운트 −1 재조정 + 관련 청크 GREEN.
- [ ] **Step 5: 커밋 2개** — `feat(park): seat y59 plaza as an honest preview — the control tower, grown up` / `chore(y19): 슬롯만 삭제 — tower 모듈은 남는다(사유 기록)`

---

### Task 9: 스위트 규율 + 기록

**Files:** 없음 (실행·기록만; Results는 이 파일에 추기).

- [ ] **Step 1: C11 헤드 청크** — `TEST_FROM=1 TEST_TO=99 node engine.test.js` (substring 스캔은 청크 실행 시 1..99를 건너뛰므로 **이 청크가 유일한 방어선**). Expected: ALL PASS.
- [ ] **Step 2: 오라클 불변성 재대조** — Task 0 one-liner에 `if(id==='plaza')continue;` 넣고 재실행, `plaza-baseline.txt`와 sha256 동일 확인. 다르면 plaza 커밋들을 bisect — 형제 모듈을 건드린 것.
- [ ] **Step 3: 전체 스위트 background** — `node engine.test.js > <scratchpad>/suite-plaza.log 2>&1` 백그라운드, 로그 파일 폴링(tail 파이프 금지), ~32-35분. Expected: FAIL 0.
- [ ] **Step 4: Results 추기 + 커밋** — 이 파일 끝에 `## Results` 절: admission K/40(시드 1..40, 6 페르소나), bots 표(3봇 × 시드 1..10), double-bind n/10, patience 투입 여부와 근거, 스위트 소요. 전 수치에 단위·시드 범위. `docs(park): plaza results — numbers with units and seed ranges`

---

## Self-review (writing-plans 체크리스트)

- **스펙 커버리지**: §2 계약(Global Constraints + Task 3 주의), §3 보드·편성표·설계법 1-7(Task 1-3), §4 박자 7단계(Task 2-3·5 — 1은 parkStep 자체, 2·5는 Task 5, 3·4·6·7은 Task 2), §5 patience(Task 5, 조건부 게이트는 Task 4 판정표), §6 falsifier·double-bind(Task 4, 술어는 스펙 그대로), §7 화면(Task 7), §8 착석·은퇴(Task 8), §9 이연(reads 공용 v1 주석 + 계획 범위 밖 명시). 잔여: 스펙 Reviewer Concerns 5건 중 1(순환 fixpoint)은 PLAZA-RESOLVE (c)가, 2·3(platoon 해제·신규 도착)은 PLAZA-PLATOON이, 4(봇 개방 박 수)는 Task 4 Step 1이, 5(술어 가정 주석)는 Task 4 doublebind 모드가 커버.
- **타입 일관성**: ent `{x,y,color,exitKey,stun,pips,spawnIdx,done,platoonDoor}` — Task 2 게이트·Task 3 게이트·Task 5 전부 동일. `dyn.plaza` 키(`signals,sched,next,crashes,delivered,remainR,remainB,lastSpawnBeat,delayed`) — Task 1 정의, 2·3·4·7 소비. `_parkPlazaResolve(P, intents)` 시그니처 게이트·구현 일치.
- **플레이스홀더 스캔**: "TBD"/"similar to" 없음. Task 2 Step 3의 intent 함수 내 platoon 분기 주석은 v1 단순형을 명시했고 Task 5가 재배선을 든다. 모든 클론 지시는 앵커(파일:라인 부근)+델타 목록을 동반.
- **Task 5의 유일한 intent 변경점은 차단 검사 한 줄 교체다** (Task 2 코드의 주석에 교체형이 그대로 적혀 있다) — 두 태스크가 같은 함수를 다르게 기억하는 사고를 막기 위해 여기 재확인.

---

## Results

**측정 시점: `562f325` (브랜치 `feat/plaza`, 2026-08-04).** 모든 수치에 단위와 시드 범위가 붙어 있다.
출처를 항목마다 적었다 — "Task 9 실측"은 이 절을 쓰면서 직접 잰 것이고, 나머지는 해당 태스크
리포트(`.superpowers/sdd/2026-08-03-plaza-plan/`)의 실측을 옮긴 것이다. **추정치는 없다.
안 잰 것은 "안 쟀다"고 적는다.**

> ### 한 줄 판정 — v1 은 제 falsifier 를 통과하지 못했다
>
> **double-bind = 0/10 (시드 1..10). 스펙 §6 의 바는 3/10. 미달이다.**
> 이 절은 합격 통지서가 아니라 미달을 값 그대로 남긴 원장이다. y59 는 그 미달을 슬롯 헤더에
> 적은 채 **미리보기(`ship:false`, `open:true`)** 로 앉았다. 바는 한 칸도 느슨해지지 않았고,
> 처방(기하 재조정)이 도달 불가임을 증명한 뒤에도 수치를 고쳐 적지 않았다.

### 1. admission — 착석 필터

| 항목 | 값 | 단위 · 범위 | 출처 |
|---|---|---|---|
| **K (본 스윕)** | **40/40** | 셀, 시드 1..40 · 셀당 6 인격 = 240 playouts | Task 6 §5 · **Task 9 재도출** |
| whys 거절 델타 | `{complete:0, dead:0, few:0}` | 이 스윕 동안의 델타 | 〃 |
| **확대 검사** | **50/50** | 셀, 시드 41..90 = 300 playouts | Task 8 §5 · **Task 9 재도출** |
| 확대 검사 델타 | `{complete:0, dead:0, few:0}` | 〃 | 〃 |

착석 최소선은 스펙 §2-③ 의 `K >= 1` 이다(y51 의 0/40 전례). 40배로 넘긴다.

**정직한 단서 둘 — 이 술어의 세 절 중 실제로 사는 것은 하나뿐이다.**

1. **`few` 절(`delivered >= 8`)은 구조적으로 도달 불가다.** 이 판에서 `complete` 는 출구 보석
   둘이 다 꺼졌다는 뜻이고 보석은 그 색의 마지막 배달에서만 꺼지므로 `complete ⟺ delivered === 10`
   이다. 실측(시드 1..40 × 인격 6 = 240 런): `complete` 240, 그중 `delivered !== 10` 인 런 **0**
   (Task 6 §5). 그러니 `few` 는 첫째 절에 포함되고 스윕 델타의 `few` 는 언제나 0 이다.
   브리프가 못 박은 절이라 남겼고, 완주 문법이 바뀌는 날 물기 시작한다.
2. **그렇다면 `dead` 는 사는가 — 산다. Task 9 가 처음으로 쟀다.** 등록부의 `reads` 를
   **메모리에서만** 떼고(디스크의 `engine.js` 는 무변경) 같은 술어를 다시 돌렸다:

   | 구성 | admits | whys 델타 |
   |---|---|---|
   | 현행 | 10/10 (시드 1..10) · 40/40 (시드 1..40) | `{complete:0, dead:0, few:0}` |
   | **`reads` 제거** | **0/10** (시드 1..10) | **`{complete:0, dead:10, few:0}`** |
   | **`reads` 제거** | **2/40** (시드 1..40 — 통과 시드는 15·28 둘뿐) | **`{complete:0, dead:38, few:0}`** |
   | 되돌린 뒤 | 10/10 (시드 1..10) | `{complete:0, dead:0, few:0}` |

   `dead` 가지는 공허하지 않다. **이 표는 Task 8 §5 가 "브리핑의 `0/10 · dead:10` 은 어느
   리포트에도 그 형태로 없다"고 정직하게 표시해 둔 자리를 닫는다** — 이제 있다, 그리고
   시드 1..40 으로 넓히면 무인 커서로도 풀리는 셀이 40 중 **2 개** 남아 있다는 사실까지 나온다.

### 2. falsifier 봇 넷 (스펙 §6)

`node docs/superpowers/plans/2026-08-03-plaza-measure.js bots` — **시드 1..10, 봇당 10 런,
런당 주민 10 명, ♥3. 단위 = 런당 평균 배달(만점 10).** (Task 4b §4 · **Task 9 가 HEAD 에서 재실행**)

| 봇 | 평균 배달 (편성표 수정 **전**) | **평균 배달 (현행)** | 총 배달 | 사고 | 토글/10런 | death | complete |
|---|---|---|---|---|---|---|---|
| 전부-닫기 `allclose` | 7.40 | **5.80** | 58/100 | 27 | 211 | 9 | 1 |
| 전부-무시 `allignore` | 7.50 | **3.60** | 36/100 | 30 | 0 | 10 | 0 |
| greedy (1-ply 트리아지, 기준선) | 10.00 | **10.00** | 100/100 | 0 | 10 | 0 | 10 |
| `shut1` (한 번 닫고 떠나기) | 10.00 | **10.00** | 100/100 | 0 | 10 | 0 | 10 |

| 출퇴근 경제 | 전 | **현행** |
|---|---|---|
| **토글 0회로 이미 만점인 시드** | **7/10** | **0/10** |
| greedy 가 실제로 쓴 토글 | 3회 / 10런 | 10회 / 10런 (시드마다 정확히 1) |
| 신호기 칸 `stay` 박 비율 | 0.67% | 2.03% |

**무엇이 이 열을 움직였나 — `20282aa`(Task 4b).** 편성표의 색이 입구와 **같은 패리티**를 타서
"벨트를 건너느냐"가 시드당 동전던지기 한 번이었다. 색 주기를 4 로 바꾸고 교환을 입구 조 안에
가두었다. 결과: 횡단 **32/100 → 50/100, 매 시드 정확히 5명** — 도달 가능 파라미터 **144 조합
전수**에서 `crossers = {5}` 로 **구조적 불변**임을 리뷰어가 증명했다(v1 은 `{1,2,8,9}` 로 5 가
불가능했다). 시드 1..3000 실측도 `{5: 3000}`.

**판정표 행 1·2 는 꺼진다**: 58 < 100, 36 < 100. 두 퇴화 봇이 기준선을 못 이기므로 **스펙 §6
통과 기준 1 은 충족**이다. 5키 합법성은 네 봇 전부 `noise 0 · jump 0 · badToggle 0`.

### 3. double-bind — **미달. 0/10 대 바 3/10.**

`node docs/superpowers/plans/2026-08-03-plaza-measure.js doublebind` — **창 W = 12박, 시드 1..10**
(Task 4 · Task 4b §5 · **Task 9 가 HEAD 에서 재실행**)

| 런 | raw | verified | strict(문간 칸) | maxDoors | 라이브 박 | 라이브 사고 |
|---|---|---|---|---|---|---|
| [기준] greedy | **0/10** | 0/10 | 0/10 | 1 | 493 | 0 |
| [통제A] 전부-무시 | **0/10** | 0/10 | 0/10 | 1 | 274 | 30 |
| [통제B] 전부-닫기 | **0/10** | 0/10 | 0/10 | 1 | 429 | 27 |

**술어의 첫 절이 한 번도 서지 않는다** — 세 런 라이브 박 1,196 박 전부에서 `maxDoors = 1`.
한 박에 두 문간이 동시에 뜨거워지는 순간이 없다.

**창이 가둔 것이 아니다 (W 민감도, 기준 greedy 런, 시드 1..10):**

| W (박) | 6 | 12 | 16 | 20 | 24 | 30 | 40 | 60 |
|---|---|---|---|---|---|---|---|---|
| raw | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 |
| maxDoors | 1 | 1 | 1 | 1 | 1 | 1 | **3** | **3** |

W=40·60 에서 `maxDoors` 가 3 으로 오르는데 raw 는 0 에 머문다 → **술어 코드는 "문간 셋이
뜨겁다"를 실제로 보고할 능력이 있다. 막는 것은 창도 코드도 아니라 보드다.**

**기하 레버는 전수로 소진됐다.** 자유변수 = 벨트 gap x좌표 삼중항 `C(10,3) = 120` × 신호기
남/북 배치 `2³ = 8` = **960 구성**. 핀 계산은 `PLAZA-LAYOUT` 과 같은 walls-only BFS 최대 쌍거리다.

**(a) 6박 핀 생존 — 960 중 156** (단위 = 보드 구성)

| 최대 쌍거리(박) | 2 | 3 | 4 | 5 | **6** | 7 | 8 | 9 | 10 | 11 |
|---|---|---|---|---|---|---|---|---|---|---|
| 구성 수 | 16 | 44 | 108 | 140 | **156** | 156 | 140 | 108 | 60 | 32 |

6박 생존 156개 = **gap 삼중항 48종**(각 2~4개 변 배치). v1 의 `[3,6,9]/NSN` 도 그중 하나다.

**(b) 핀별 술어 성립 — 가설이 예측한 tradeoff 가 그대로 보인다** (greedy, W=12박, 시드 1..10)

| 핀(박) | 구성 수 | maxDoors 최대 | maxDoors ≥ 2 인 구성 | raw 최대 |
|---|---|---|---|---|
| 2 | 16 | 2 | 2 | **0** |
| 3 | 44 | 2 | 1 | **0** |
| 4 | 108 | 2 | 5 | **0** |
| 5 | 140 | 2 | 2 | **0** |
| **6 (핀)** | **156** | **1** | **0** | **0** |
| 7~11 | 496 | 1 | 0 | **0** |

술어의 첫 절이 서는 구성은 **핀 2~5 에만 10개** 있고 전부 `[6,7,8]`·`[7,8,9]`·`[8,9,10]` 같은
**붙은 삼중항**이다 — 문간을 모으면 뜨거워지지만 **6박 핀이 무너진다.** 핀 6 에서는 0개.

**(c) 커서 무관 상한 — 정책을 넘어선 전수.** 전부-무시 런은 토글 0회라 주민 세계가 커서와
**완전히 독립**이다. 그래서 매 박 **모든 보행칸(≈100칸)** 을 커서 자리로 놓고 술어를 시험했다 —
무토글 정책 **전체**에 대한 상한이다. 전체 960 구성 · W=30박 · 라이브 박 406,704 ·
시험한 **(박, 칸) 쌍 669,600**:

| 핀(박) | 술어가 설 수 있는 구성 수 | 성립 시드 |
|---|---|---|
| **2 ~ 7** | **0** | — |
| 8 | 6 | {1, 6} |
| 9 | 16 | {1, 6} |
| 10 | 8 | {1, 6} |
| 11 | 4 | {1, 6} |

**핀 ≤ 7 에서는 어떤 커서 자리로도 술어가 서지 않는다.** 서는 **34개**는 전부 핀 8~11 이고
전부 `[·,6,·]` 형태(가운데 gap 하나 + 양 끝 gap 하나)이며, 성립 시드는 늘 {1, 6} 둘 = **2/10**.

**(d) 창 민감도(핀6 생존 156개)** — `maxDoors` 는 W 와 함께 오르는데 `raw` 는 안 오른다:

| W (박) | greedy: maxDoors최대 / (≥2 구성) / raw>0 | 전부-무시: maxDoors최대 / (≥2 구성) / raw>0 |
|---|---|---|
| 12 | 1 / 0 / **0** | 2 / 14 / **0** |
| 20 | 2 / 14 / **0** | 3 / 52 / **0** |
| 30 | 3 / 52 / **0** | 3 / 52 / **0** |

**(e) 결론.** 960 구성 전부 `0/10`(봇 셋 전부, W ∈ {12, 20, 30, 60}). 6박 핀을 **아예 버려도**
실현 최고치가 raw **2/10**(`[1,6,9]/SSN`, 핀 10 — verified 0/10). **바 3/10 에 도달 불가.**
이 처방은 소진되었다.

> 위 다섯 표는 `geometry-search-report.md`(§2·§3·§4·§10)의 핵심을 **이 문서 안으로 옮긴 것**이다.
> 그 리포트는 `.superpowers/` 아래 있어 **머지되면 사라진다** — 미달을 뒷받침하는 유일한 증거가
> 저장소 밖 파일을 가리키면 안 되기 때문이다. 재현 명령(`node sweep.js pin` 등)과 나머지 부록은
> 그 리포트에만 있다.

**진짜 병목은 기하가 아니라 편성표의 패리티 결합이었다. 그건 고쳤다(§2). 그래도 0/10 이다.**
왜인지도 쟀다 — 무토글 진단(하트 무한, 시드 1..10)의 **문간별 주민-박 부하**:

| | 문간0 (3,6) | 문간1 (6,6) | 문간2 (9,6) |
|---|---|---|---|
| 편성표 수정 전 | 4 | **56** | 7 |
| 수정 후 | 8 | **56** | 6 |

**횡단이 두 배가 됐는데 가운데 문간의 부하는 한 자리도 안 움직였다.** (이 세 수의 정직한
지위는 §7 에 적었다 — 하네스가 안 찍는 손계산 산문이다.)

`verified` 팔은 **공허하게 통과한다**(`raw = 0` 이라 뒤집을 첫 토글이 없다). 동결 가정의 오차는
0 이 아니라 **측정 불가**다. 배선은 살아 있으므로 `raw > 0` 이 되는 순간 자동으로 측정된다.

### 4. patience (Task 5) — **건너뜀. 코드 0줄.**

스펙 §5 의 투입 조건은 판정표 **행 1**(전부-닫기 봇이 greedy 이상)이다. **두 번 쟀고 두 번 다
꺼졌으며, 두 번째가 더 세게 꺼졌다:**

| 행 | 조건 | 편성표 수정 전 | **수정 후** | 켜지는가 |
|---|---|---|---|---|
| 1 | 전부-닫기 ≥ greedy | 74 < 100 (26점 차) | **58 < 100 (42점 차)** | **아니오 — 더 크게 꺼짐** |
| 2 | 전부-무시 ≥ greedy | 75 < 100 | **36 < 100** | **아니오 — 더 크게 꺼짐** |
| 3 | double-bind < 3/10 | 0/10 | **0/10** | **예 — 유일하게 켜진 행** |
| 4 | 행1·2 둘 다 꺼짐 ∧ db ≥ 3/10 | db 0/10 | **db 0/10** | 아니오 (db 로 확정) |

행 1 이 켜지지 않는 이유도 실측으로 안다 — 횡단 트래픽이 늘자 "전부 닫고 직렬 방류"는 무경로
주민이 입구를 막아 스폰이 밀리고 하트가 먼저 마른다(death 5 → 9). 그러므로 patience/platoon 은
**꺼서 안 잰 것이 아니라 투입 조건이 안 켜져서 짓지 않은 것**이고, 이 판에서 **미측정**이다.

### 5. 오라클 조종 — 그리고 K 가 무엇을 인증하는가

같은 계측기, 같은 범위(**시드 1..12 × 인격 6 = 72 런**), `parkOracleMove` → `parkStep` 직접 구동.

| | `reads` 배선 **전** | **후 (현행)** |
|---|---|---|
| 신호 토글 합계 | **0회** | **72회** (런당 정확히 1회) |
| 배달 | 234 / 720 | **720 / 720** |
| reason | `death` 72 | `complete` 72 |
| 라이브 박 | 1,872 | 3,558 |
| 시드별 토글 | `[0]×12` | `[6]×12` |

5키 규율은 오라클에서도 지켜진다 — **시드 1..40 × 인격 6 = 240 런**에서
`noise 0 · jump 0 · badToggle 0`.

**그러나 K = 40/40 이 인증하는 것은 "여섯 마음이 갈린다"가 아니다.**

- 여섯 인격의 궤적이 **72/72 런에서 서로 바이트 동일**하다(Task 8 직접 측정).
- 원인 둘: (a) 세 마음이 read 하나(`_parkPlazaSteer`)를 공유한다 — 스펙 §9 가 마음 분화를
  명시적으로 이연했다; (b) 이 보드엔 `deep` 이 한 칸도 없어 route 계량의 `safe == fast` 라
  타이브레이크마저 인격 무관이다.
- **Task 9 실측** (같은 72 런, `prefer` 호출을 감싸 계수): 호출 **21,348회 중 20,916회
  = 98.0% 가 싱글턴**, 나머지 432회는 4원소 집합. `legal` 전체를 돌려준(= 침묵) 호출 **0회**.
  즉 v1 에서 오라클의 수는 사실상 steer 의 수이고, **`K = 40/40` 은 "steer 정책이 완주한다"를
  여섯 번 잰 것**이다.
- 그리고 **출퇴근 경제는 오라클 층에서도 서지 않는다**: 오라클은 하네스가 찾은 지배 전략
  `shut1`(가운데 문간 하나를 닫고 떠나기)을 스스로 재발견하고, 런당 필요 토글은 **1회**이며
  신호기 사이 최장 **6박 왕복은 한 번도 청구되지 않는다.** 스펙 §1·§3-1 의 "커서의 이동 시간이
  곧 난이도"는 v1 에서 아직 참이 아니다. 필요 조건이 **0회 → 1회**로 오른 것이 성과의 전부다.

### 6. 스위트 규율 (Task 9)

#### Step 1 — C11 헤드 청크

```
$ TEST_FROM=1 TEST_TO=99 node engine.test.js
ALL PASS 99 (of 357 total; chunked run)            # exit 0
```

그 안에 C11 4건 전부 PASS(#1 소스 부분문자열 스캔 · #2 MCTS 결정성 · #3 runCube · #4 스코어러).
**샤딩·청크 실행은 인덱스 1..99 를 건너뛰므로 이 청크가 부분문자열 스캔의 유일한 방어선이다.**

#### Step 2 — 오라클 불변성 재대조

제외 목록 = **{`road`, `plaza`}**. `road` 를 빼는 것은 Task 0 베이스라인과 같은 제외다 —
병행 y58 세션의 Task-1 골격이 지형 집합 다섯을 만들지 않아 `parkPlayout` 이 `engine.js:7593`
에서 크래시한다.

```
베이스라인 (Task 0, 7f3f343):  modules 21 runs 756 moves 24671 sha256 f7d16826c29d5ee3775fd0c5a62c058af8debfe98374a36144223fdc5a089422
Task 9   (562f325):            modules 21 runs 756 moves 24671 sha256 f7d16826c29d5ee3775fd0c5a62c058af8debfe98374a36144223fdc5a089422
```

**한 글자도 다르지 않다.** 형제 모듈 21종 × 시드 1..6 × 6 인격 = 756 playout, 24,671 수가
전부 불변 — plaza 는 엔진 본문을 한 줄도 건드리지 않았다.

#### Step 3 — 전체 스위트 델타

**계획의 "FAIL 0" 은 달성 불가이고, 쫓지 않았다.** 이 저장소는 plaza 가 시작되기 **전부터**
31 건이 붉다. 뿌리는 하나 — 2026-08-03 로스터 정리 세션이 크로싱 슬롯 11개(y3·y6·y21·y22·
y25·y26·y27·y32·y33·y54·y57)를 지우고 **그것을 세거나 이름 부르는 게이트를 안 고쳤다.**
전수는 `.superpowers/sdd/2026-08-03-plaza-plan/BASELINE-RED.txt`. **이 31 건은 plaza 의 것이
아니다.** 판정은 델타로만 한다.

**계측 방법.** 러너는 첫 FAIL 에서 `process.exit(1)` 한다(`engine.test.js:41`) — 한 프로세스는
red 를 하나만 본다. 그래서 베이스라인과 **같은 스크립트·같은 stride(12)**로 샤드를 병렬 실행하고
각 샤드 안에서 `TEST_FROM = 실패 인덱스 + 1` 로 재시작해 끝까지 훑었다.

- **HEAD(`562f325`) 인구조사**: 357 테스트 중 **PASS 326 / FAIL 31**. 벽시계 약 10분
  (12샤드 병렬 인구조사이지 순차 실행이 아니다 — 순차 소요는 이 태스크가 재지 않았다).
- **베이스라인 인구조사**: `git archive 7f3f343` 로 plaza 이전 트리를 통째로 내보내
  (`git hash-object` 로 `engine.js` 블롭 일치 확인) **같은 스크립트로 다시 스윕**했다.
  346 테스트 중 FAIL **31**, 이름 다중집합이 `BASELINE-RED.txt` 를 **정확히 재현**한다.
  이 재현이 아래 델타 판정의 신뢰 근거다.

**(a) 이름 단위 델타 = 0.**

```
$ diff <(sort BASELINE-RED.txt) <(sort <HEAD 인구조사의 실패 이름>)
IDENTICAL          # 31 = 31
```

`CROSS-REPAIR-P1-SWEEP`×4 · `FIELD-REGISTRY-SURFACE`×2 의 중복까지 포함해 완전 일치.
**새로 붉어진 이름 0 · 우연히 초록이 된 이름 0.** plaza 게이트 11개(#347~#357)는 전수 실행에서도
전부 PASS.

**(b) 메시지 단위 델타 = 4건, 전부 설명된다.** — 이름 단위 판정은 "같은 게이트가 **더 많은
것에 대해** 운다"를 구조적으로 못 본다(Task 8 이 정확히 그 구멍으로 제 손으로 red 를 하나
만들었다가 `562f325` 로 고쳤다). 그래서 **브랜치 전체**(`7f3f343` → `562f325`)에 대해 실패
캡처의 불평 본문(`FAIL:` 다음부터 첫 스택 프레임 전까지 — AssertionError 줄, `+`/`-` diff 행,
그리고 `22 !== 28` 같은 **피연산자 줄**까지)을 **테스트 이름으로 키를 잡아** 대조했다.
지금까지 어느 태스크도 브랜치 전체를 메시지 단위로 재지 않았다(Task 8 은 `1c03eb3` 대비만 쟀다).

| # | 게이트 | 변화 | 판정 |
|---|---|---|---|
| 1 | `CROSS-DEMO-SEAM` | AssertionError 산문이 **실측 로스터를 되읽는다**: `y19` 가 빠지고 `y59` 가 들어옴. `- 'y57'` → `- 'y57',` (뒤에 y59 **일치 행**이 붙어 생긴 쉼표) | **의도한 것.** Task 8 이 한 일 그 자체. 불평 **이름 집합은 아홉으로 불변**(y21 y22 y25 y26 y27 y32 y33 y54 y57), `+`/`-` 줄에 `y59` 등장 **0건** |
| 2 | `PARK-FIVE-FORCED` | `y59: [ 'CN','GC','GN' ]` 행이 **접두 기호 없이** 추가 | **불평이 아니다** — 등록부와 실측이 일치하는 행. y57 착석 때의 관례대로 미달을 기록한 것 |
| 3 | `PARK-YARD-FROZEN` | **`+ field/plaza/1..4` 네 줄 추가** (진짜 `+` 불평) | **plaza 가 더한 것이 맞다.** 이 게이트는 `PARK_FIELD_MECHS` 전 키 × 시드 1..4 의 행 **집합**을 냉동 fixture 와 비교하므로 새 필드 모듈은 필연적으로 4행을 더한다. 같은 캡처에 **`+ field/road/1..4`**(병행 y58 세션)와 로스터 정리가 지운 6모듈의 `-` 블록(bomb2·bull·duck·shifter·trail·trolley)이 **이미** 있다 — 선례·같은 모양. 행-집합 단언이 먼저 죽으므로 이 게이트의 **기하 드리프트 단언은 애초에 도달하지 않는다**. 해소는 fixture 의 의도적 재베이스라인(헤더가 2026-08-01 alley 절차를 기록해 둠)이고 그것은 **마당 레지스트리 세션의 몫**이다. Task 2 가 progress.md 에 예상 시프트로 미리 적어 두었다 |
| 4 | `PARK-YARD-REGISTRY` | `22 !== 28` → **`23 !== 28`** | **plaza 가 더한 것이 맞다** — 등록 필드 메커닉 수가 정확히 +1. 리터럴 28 은 로스터 정리가 남긴 선재 불일치다. Task 2 가 progress.md 에 예상 시프트로 미리 적어 두었다 |

**설명되지 않는 변화는 없다.** 26/30 이름의 불평 본문은 **바이트 동일**이다.

#### ★ 그리고 델타가 **원리상** 못 보는 것 — `PLAZA-DELIVER` 가 조용히 무뎌졌다

**Task 4b 는 게이트를 둘이 아니라 셋 움직였다. 셋째는 붉힌 게 아니라 무디게 했다.**
(브랜치 최종 리뷰가 발견, Task 9 가 재도출·수정)

편성표 패리티 해소(`20282aa`)가 판을 어렵게 만들면서 `PLAZA-DELIVER` 의 장면(시드 3, **유휴**
커서)이 무너졌다:

| 시드 3, 유휴 커서 | 편성표 수정 **전** | 수정 **후 (발견 시점)** |
|---|---|---|
| 결과 | 44박 `complete` · 배달 **10** | **13박 `death` · 배달 0** |
| `score[0] === delivered` | 10 === 10 | **`0 === 0` — 아무것도 안 문다** |
| 제목이 약속한 "completion" | 도달 | **한 번도 도달 안 함** |
| `D.beat <= capOf()+1` | 44 ≤ 59 | 13 ≤ 31 (더 멀어짐) |

**게이트는 내내 초록이었다.** 이름 단위 델타도, 메시지 단위 델타도 이런 변화를 **구조적으로**
못 본다 — 둘 다 *실패*를 비교하는데 이건 *성공이 공허해진* 사건이기 때문이다. 이 프로젝트의
"새 바가 green 이면 원래 green 이었나를 먼저 재라" 규율의 **쌍둥이 사례**이고, 규율을 이렇게
확장해야 한다: **바가 계속 green 이어도, 그 바가 재는 대상이 움직였는지를 재라.**

고침은 **장면만** 바꾸었다(단언 네 줄 바이트 동일) — 유휴 커서를 탑재 오라클로 교체:

```
시드 3, 인격 0 = ['goal','safety','care']
  유휴   13박 death     배달 0  ♥0  사고 3   cap 30   -> 단언 셋이 공허
  오라클 51박 complete  배달 10 ♥3  사고 0   cap 58   -> 배달·score·완주가 실제로 문다
```

**비공허성 증명(가장 날카로운 형태)** — `engine.js` 에 같은 파괴 하나(`st.score[0] += 1` → `+= 2`)를
넣고 두 장면에서 돌렸다:

```
파괴 A / 새 장면(오라클) : FAIL  AssertionError: score mirrors deliveries
파괴 A / 옛 장면(유휴)   : PASS  ALL PASS 1        <- 옛 장면엔 이빨이 없었다
파괴 B / 새 장면(오라클) : FAIL  (delivered 20 > 10 — 범위 절)
engine.js 복원 sha256 65e049c64c7d2321c96380f3457a77d34b30aa006bc0f746a8a6464051446ccb (파괴 전과 동일)
```

**정직한 대가 하나:** 오라클 구동에서는 시드 1..40 전부 `complete`·사고 **0** 이라 마지막 줄의
사고 모양 단언이 이 장면에서 **공허해진다**. 그 줄의 진짜 커버리지는 `PLAZA-RESOLVE` 와
`PLAZA-CAP-YIELDS` (2) 의 `crashes.length === 2` 가 진다. 공허한 줄을 공허하지 않은 척하지 않는다.

같은 뿌리로 `PLAZA-CAP-YIELDS` 의 **존재 이유 주석도 낡아 있었다**(“시드 3 은 44박 완주, 상한
59, 15박 여유”). 수치만 재도출해 **51박 / 상한 59 / 8박 여유**로 갱신했다 — 게이트의 정당성
(어느 게이트도 cap 분기를 안 겪는다)은 여전히 참이다.

**부기 — 이 계측 자신의 사각지대 하나를 이 태스크가 찾았다.** 첫 판(그리고 Task 8 §리뷰후속이
쓴 필터 `grep -E "^  AssertionError|^[+-]"`)은 **`22 !== 28` 같은 assert 피연산자 줄을 놓친다** —
접두 기호도 `AssertionError` 라벨도 없기 때문이다. 그 필터로 재면 위 표의 4번이 **안 보인다**.
메시지 단위 판정을 하는 다음 사람은 **불평 본문 전체**(첫 스택 프레임 전까지)를 쓸 것.

### 7. 아직 한 번도 안 당긴 레버 — 입구·출구 배치

입구 둘이 `(6,1)`·`(6,10)` 으로 **x=6 열**에 있고 가운데 문간도 `(6,6)` 이다. 그래서 북에서 온
파랑도 남에서 온 빨강도 **같은 칸으로 빨려 들어간다** — 문 부하 **8 / 56 / 6**. 사고가
`(6,8)`·`(6,3)` 두 칸에 몰리는 것이 같은 사실의 다른 얼굴이다(둘 다 x=6, 둘 다 문간 1 관할).
§3 의 960 구성 스윕은 **gap 의 x 좌표만** 흔들었고 입구 `(6,1)/(6,10)` 과 출구 `(10,3)/(1,9)` 는
그 스윕의 **고정 목록**에 있었다. 그러니 이 레버는 **한 번도 시험된 적이 없다.**

> **먼저 할 일 — 이 레버를 당기기 전에 하네스에 `doorload` 모드를 붙일 것.**
> **`8 / 56 / 6` 은 어떤 하네스 모드도 찍지 않는 손계산 산문이다.** 이 레버의 **유일한 증거**가
> 재도출 불가능한 산문이면, 레버를 당기고 나서 무엇이 좋아졌는지 잴 수 없다. (Task 4b 가 남긴
> 권고이고, Task 8 이 슬롯 헤더에서 같은 단서를 달았고, Task 9 가 여기 다시 적는다 —
> 세 번 적힌 이유는 이것이 다음 라운드의 첫 걸음이기 때문이다.)

대가도 미리 적는다: 입구를 옮기면 `PLAZA-STUNNED-BLOCKS` · `PLAZA-TOGGLE-BITES` 의 **손으로
세운 장면이 깨진다**(`geometry-search-report.md` §8 의 스캔).

### 8. 이 절이 재지 않은 것

- **승격(쌍·회복·모방자)** — 스펙 §9 가 별도 세션으로 이연. `PARK_PLAZA_SHIPPABLE` 은 리터럴
  `false` 이고 파생인 척하지 않는다(derive-never-assert 는 양쪽으로 문다).
- **마음 분화** — `posed 0`. 여섯 인격이 한 궤적을 걷는 판이라 어떤 쌍도 서지 않는다(§5).
  `PARK-FIVE-FORCED` 가 `y59: ['CN','GC','GN']` 로 그 공백을 이름 부르고 있다.
- **반-모방자 통제** — 미리보기라 지금은 요구되지 않는다. 승격 세션의 첫 숙제.
- **patience / platoon** — 투입 조건이 안 켜져서 짓지 않았다(§4).
- **문간 부하의 하네스 계측** — `doorload` 모드 없음(§7).
- **`verified` 팔의 동결 가정 오차** — `raw = 0` 이라 **측정 불가**이지 0 이 아니다(§3).
- **전체 스위트 순차 소요** — 12샤드 병렬 인구조사만 쟀다(§6 Step 3).
- **예지기 근사** — `_parkPlazaForecast` 는 하트 소진도 박자 상한도 모델링하지 않는다.
  후보 넷이 같은 비현실을 공유해 순위는 보존되지만, **하트를 건드리는 다음 변경은 이 근사부터
  고쳐야 한다.**
