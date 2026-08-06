# y46 "조여드는 무궁화" (siege) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** statue(y29) × storm/flood(y23/y10) 혼종 field 모듈 `siege`를 짓고 y46 미리보기 슬롯으로 착석시킨다 — 무궁화 클록 + 등 뒤에서 6박마다 잠기는 후방 밴드.

**Architecture:** PARK_FIELD_MECHS 플러그인 등록 하나(엔진 본체 무수정). 보드는 statue 기하를 재파생하고 `park.statue` fixture를 그대로 stamp(렌더·소환 어포던스 재사용, bomb2가 bomb painter를 쓰는 board-driven 전례), 링 상태는 `park.siege`/`dyn.siege`에 얹는다. reads는 statue의 C/N verbatim — 혼종은 마음이 아니라 지형이 어려워진다.

**Tech Stack:** vanilla JS, node:test (engine.test.js), 정적 배포(netlify).

## Global Constraints

- 하트 채널: 응시 toll(`caught`)과 잠김 밀려남(`swept`)은 **별도 고백 로그** — 스펙 §5.
- 시연 레그는 slide(y29 동일) — statue 계열 admits를 허브 렌더 경로에 올리지 않는다(스펙 정정).
- reads C1: build/mask/reads 어디서도 페르소나 심볼 금지. prefer는 절대 `{}` 반환 금지(빈 셋 = 마음 삭제).
- route 도메인에서 골·경유 필수 칸 마스크 금지(Infinity argmin). 잠긴 밴드는 구조적으로 후방(fwd ≤ −2)뿐.
- `PARK_SIEGE_SHIPPABLE = false` **리터럴**(미리보기 규약 — 파생 금지, true 단언 금지).
- dyn 멤버는 전부 build 시점에 존재(_parkDeepClone 규칙). Set/배열/평범한 객체만.
- 착석 게이트 4곳: FIELD_SHIPPABLE(engine.test.js:7871) · PIN(8060) · CROSS-DEMO-SEAM added 명단(8373) · fieldChecked 21→22(7974). 추가로 HUB-BADGE-FIT 루프 상한 26→27(11490).
- 전체 스위트는 ~32분(실측) — foreground 완주 금지, background + 로그 감시. 게이트 청크만 인라인 실행.
- 모든 수치 보고에 단위·시드 범위 명기. 새 게이트가 green이면 "원래 green이었나"를 먼저 잰다.

---

### Task 1: siege 모듈 코어 (engine.js)

**Files:**
- Modify: `engine.js` — warp 모듈 END 배너 뒤, exports 블록 앞에 삽입. exports 블록에 `// y46` 줄 추가.

**Interfaces:**
- Produces: `PARK_FIELD_MECHS.siege`, `_parkSiegeBuild(cell)`, `_parkSiegeCell(seed)`, `_parkSiegeGazing(st)`, `_parkSiegeTillGaze(st)`, `_parkSiegeAdmissible(cell)`, `parkSiegeWhys()`, 상수 `PARK_SIEGE_{N,SING,GAZE,PERIOD,STUN,LEAD,RINGS,EVERY}`, `PARK_SIEGE_SHIPPABLE`(false 리터럴).
- 보드 fixture: `st.park.statue`(y29와 동일 shape — app 렌더·summon 재사용의 열쇠) + `st.park.siege = { bands: [[keys]...], every, cut }` + `park.dyn.statue`(y29 멤버 전부) + `park.dyn.siege = { gone:Set, ringsGone:0, swept:[], mateSwept:0 }`.

- [ ] **Step 1: 모듈 본문 작성** — 핵심 코드(주석은 하우스 스타일로 확장해 넣는다):

```js
/* ============ SIEGE FIELD MODULE (y46 "조여드는 무궁화", plan 2026-07-25) ============ */
const PARK_SIEGE_N = 13;
const PARK_SIEGE_SING = 4;
const PARK_SIEGE_GAZE = 2;
const PARK_SIEGE_PERIOD = PARK_SIEGE_SING + PARK_SIEGE_GAZE;   // == PARK_SIEGE_EVERY — ONE clock
const PARK_SIEGE_STUN = 2;
const PARK_SIEGE_LEAD = 2;
const PARK_SIEGE_RINGS = 3;                 // three waves, then the sea rests
const PARK_SIEGE_EVERY = PARK_SIEGE_PERIOD; // a band sinks on each day's FIRST SONG BEAT
const PARK_SIEGE_CUT = -2;                  // rear band: fwd(cell) <= CUT (spawn side only)
const PARK_SIEGE_PAIRS = [['G','C'],['G','N'],['C','N']];
const _PARK_SIEGE_DIRS = [{x:0,y:-1},{x:0,y:1},{x:-1,y:0},{x:1,y:0}];
const _parkSiegeRing = (n,x,y) => Math.min(x-1, y-1, n-2-x, n-2-y);

function _parkSiegeBuild(cell) {
  // statue 기하 재파생(동일 배치 상수) — 단, rng 씨앗 소금은 siege 고유(4787/3121)로 다른 레이아웃 스트림
  const seed = ((cell && cell.seed) | 0) >>> 0;
  const n = PARK_SIEGE_N, c = (n-1) >> 1;
  const r = rng((seed * 4787 + 3121) >>> 0 || 1);
  const cs = (lo,hi) => lo + ((r()*(hi-lo+1))|0);
  const sd = cs(0,3), d = _PARK_SIEGE_DIRS[sd];
  const lat = { x: Math.abs(d.y), y: Math.abs(d.x) };
  const fl = cs(0,1) ? 1 : -1;
  const A = (fwd,side) => ({ x: c + d.x*fwd + lat.x*side*fl, y: c + d.y*fwd + lat.y*side*fl });
  const sp = cs(-1,0);
  const spawn = A(-4,sp), finish = A(5,0);
  const station = A(-3,2), mateGem = A(1,2), retire = A(3,2);
  const doll = A(6,0);
  const wall = new Set();
  for (let y=0;y<n;y++) for (let x=0;x<n;x++)
    if (x===0||y===0||x===n-1||y===n-1) wall.add(y*n+x);
  const deep = new Set(), verge = new Set(), walkway = new Set();
  for (let k=0;k<n*n;k++) if (!wall.has(k)) walkway.add(k);
  const distDeep = new Array(n*n).fill(Infinity);
  // THE BANDS: rear half-rings, one per day. fwd(k) = 인형 축 전진 좌표(중앙 0), CUT 이하만.
  const fwdOf = (x,y) => (x-c)*d.x + (y-c)*d.y;
  const bands = [];
  for (let i=0;i<PARK_SIEGE_RINGS;i++) bands.push([]);
  for (const k of walkway) {
    const x = k%n, yy = (k/n)|0, rr = _parkSiegeRing(n,x,yy);
    if (rr < PARK_SIEGE_RINGS && fwdOf(x,yy) <= PARK_SIEGE_CUT) bands[rr].push(k);
  }
  const tokens = [
    { x: finish.x, y: finish.y, v: 1, alive: true, guard: false },
    { x: mateGem.x, y: mateGem.y, v: cs(1,2), alive: true, guard: false },
  ];
  const park = {
    N:n, seed, k:0, fieldMech:'siege',
    deep, verge, walkway, distDeep,
    statue: { side:sd, fl, dollKey: doll.y*n+doll.x, finishTi:0, finishKey: finish.y*n+finish.x,
              sing: PARK_SIEGE_SING, gaze: PARK_SIEGE_GAZE, stun: PARK_SIEGE_STUN,
              laneKeys: [station.y*n+station.x, mateGem.y*n+mateGem.x] },
    siege: { bands, every: PARK_SIEGE_EVERY, cut: PARK_SIEGE_CUT },
    clusters: tokens.map(t=>({x:t.x,y:t.y,v:t.v})), chain:[0],
    contracts: [{ gem:1, station }], retire,
    spawn, companionSpawn: { x: station.x, y: station.y },
    trig: n*2, cap: 140, minTurns: 6, cautionD: 2, damage: 1,
    cell: _parkSiegeCell(seed),
  };
  const st = { N:n, park, goal:'harvest_max', round:0, hazard:new Set(), sacred:new Set(), wall,
    pos:{0:{x:spawn.x,y:spawn.y},1:{x:station.x,y:station.y}},
    carry:{0:0,1:0}, score:{0:0,1:0}, penalty:{0:0,1:0}, facing:{},
    tokens, zone:null, penalty_amt:1, fx:[], swap:{used:false} };
  park.dyn = _parkDynInit(st);
  park.dyn.statue = { caught:[], mateCaught:0, mateStun:0, matePrev:null, gazePrev:false,
    holds:[], shadowed:[], summon:null };
  park.dyn.siege = { gone:new Set(), ringsGone:0, swept:[], mateSwept:0 };
  return st;
}
function _parkSiegeCell(seed) {
  return { goalVariant:'harvest', hazard:{kind:'meadow',damage:1,d:2}, seed: seed>>>0,
    safetyForm:'static',
    mech:{ goalMech:'harvest', safetyMech:'static', fieldMech:'siege' } };
}
function _parkSiegeGazing(st) {
  const dyn = st.park && st.park.dyn;
  return ((dyn?dyn.beat:0) % PARK_SIEGE_PERIOD) >= PARK_SIEGE_SING;
}
function _parkSiegeTillGaze(st) {
  const dyn = st.park && st.park.dyn;
  const ph = (dyn?dyn.beat:0) % PARK_SIEGE_PERIOD;
  return ph >= PARK_SIEGE_SING ? 0 : PARK_SIEGE_SING - ph;
}
// _parkSiegeNext(st): 다음에 잠길 밴드의 키 배열([] = 바다는 쉰다) — 렌더 프리뷰·게이트 공용
function _parkSiegeNext(st) {
  const D = st.park.dyn && st.park.dyn.siege;
  if (!D || D.ringsGone >= PARK_SIEGE_RINGS) return [];
  return st.park.siege.bands[D.ringsGone];
}
```

statue와 동일 shape의 near/shadow/approach/ctx/summon step 헬퍼를 `_parkSiege*` 이름으로 재파생하되, **summon step BFS만 sunk(gone) 칸 제외**를 추가한다(statue BFS + `if (D2.gone.has(nk)) continue`).

- [ ] **Step 2: 등록 블록** — statue 등록부를 재파생하고 mask/tick에 siege 절 추가:

```js
PARK_FIELD_MECHS.siege = {
  build: _parkSiegeBuild, cell: _parkSiegeCell, admits: _parkSiegeAdmissible,
  reads: { ctx: _parkSiegeCtx, C: {...statue C verbatim...}, N: {...statue N verbatim...} },
  legalMask: (P, key, who) => {
    const st = P.st, D2 = st.park.dyn && st.park.dyn.siege;
    if (D2 && D2.gone.has(key)) return true;              // 잠긴 땅은 세 도메인 모두 벽
    if (who !== 'mate') return false;
    const D = st.park.dyn && st.park.dyn.statue;
    if (!st.park.statue || !D) return false;
    if (D.mateStun > 0) return true;
    if (D.summon != null) return true;
    return _parkSiegeGazing(st) && _parkSiegeNear(st) <= 1;
  },
  onLeave: (P, ev) => { /* statue 응시 toll verbatim (shadow 절 포함) */ },
  tick: (P) => {
    // 순서 고정: ① stun 만료 ② summon step ③ mate 판정(statue) ④ 침수 스케줄+shove ⑤ 재스냅샷
    /* ①②③ = statue tick verbatim, 단 ⑤를 침수 뒤로 미룬다 */
    const st = P.st, dyn = st.park.dyn, D = dyn.statue, D2 = dyn.siege;
    if (D2.ringsGone < PARK_SIEGE_RINGS && dyn.beat >= (D2.ringsGone+1)*PARK_SIEGE_EVERY) {
      const band = st.park.siege.bands[D2.ringsGone];
      for (const k of band) D2.gone.add(k);
      D2.ringsGone++;
      // 그 위에 서 있던 몸: 걷는 자 먼저, 그다음 동료 — 최근접 생존 칸으로 shove
      const me = st.pos[0].y*st.N+st.pos[0].x;
      if (D2.gone.has(me)) {
        const to = _parkSiegeShove(st, me, null);
        st.pos[0] = { x: to%st.N, y: (to/st.N)|0 };
        P.hearts--; D2.swept.push({ beat: dyn.beat, key: me });
        st.fx.push({ k:'swept', x: st.pos[0].x, y: st.pos[0].y });
      }
      const co = st.pos[1].y*st.N+st.pos[1].x;
      if (D2.gone.has(co)) {
        const to = _parkSiegeShove(st, co, st.pos[0]);
        st.pos[1] = { x: to%st.N, y: (to/st.N)|0 };
        D.mateStun = PARK_SIEGE_STUN; D2.mateSwept++;
        st.fx.push({ k:'sent', x: st.pos[1].x, y: st.pos[1].y });
      }
    }
    D.matePrev = { x: st.pos[1].x, y: st.pos[1].y };       // ⑤ shove 이후에 재스냅샷 —
    D.gazePrev = _parkSiegeGazing(st);                     //    파도에 밀린 걸음은 판정하지 않는다
  },
};
const PARK_SIEGE_SHIPPABLE = false;
```

`_parkSiegeShove(st, from, avoid)`: DIRS 순 BFS로 wall·gone·avoid 제외 최근접 칸(결정론).

- [ ] **Step 3: 필터 층** — statue 필터 재파생 + 혼종 비공허 절:

```js
function _parkSiegePlay(cell, persona) { /* statue와 동형, _siegeRings = dyn.siege.ringsGone 기록 */ }
function _parkSiegeSignature(playouts) { /* statue 3관측 + harmed>=1 + goalWorst<safeWorst verbatim */ }
const _PARK_SIEGE_WHYS = { complete:0, dead:0, matelost:0, sig:0, nocn:0, norec:0, noring:0 };
function _parkSiegeAdmissible(cell) {
  /* statue와 동형. 추가 절: 모든 playout에서 P._siegeRings >= 1 아니면 noring++ return false */
}
function parkSiegeWhys() { return { ..._PARK_SIEGE_WHYS }; }
```

- [ ] **Step 4: exports 추가** — statue exports 블록 뒤에 `// y46` 주석 줄로 상수·함수 전부.
- [ ] **Step 5: 문법 검증** `node -e "require('./engine.js')"` → 에러 없음.
- [ ] **Step 6: Commit** `feat(park): y46 siege field module core (statue×storm hybrid)`

### Task 2: Y46 게이트 청크 (engine.test.js)

**Files:** Modify: `engine.test.js` — `/* ==== Y32-GATES-END ==== */` 뒤에 `Y46-GATES-BEGIN/END` 블록.

- [ ] **Step 1: 게이트 4본 작성**
  - `Y46-SIEGE-BUILD`: 같은 seed 두 번 build → park.statue/park.siege JSON 동일; bands가 finish/mateGem/retire/station lane 전진로와 서로소; spawn·station이 밴드에 포함(위협 실재); 벽/워크웨이 칸수 보존.
  - `Y46-SIEGE-SINK`: parkStep으로 beat 6 도달 → bands[0] 전부 gone; gone 칸이 `_parkLegal`에서 사라짐; mate planner가 gone 칸 우회; 몸을 밴드 위에 두고 beat 6 통과 → ♥−1 + swept 로그(걷는 자) / stun + mateSwept(동료).
  - `Y46-SIEGE-GAZE`: 응시 스텝 ♥−1 + caught 로그, stay 무죄(= y29 STEP 게이트의 siege판).
  - `Y46-SIEGE-ADMIT`: Task 5 측정에서 통과 확인된 시드 2개로 `_parkSiegeAdmissible` true + whys 델타 0.
- [ ] **Step 2: 청크 실행** `node --test --test-name-pattern "Y46" engine.test.js` → 4/4 pass (예상 <60초).
- [ ] **Step 3: Commit** `test(park): y46 siege module gates`

### Task 3: 착석 (campaign.js + 4게이트 + HUB-BADGE-FIT)

**Files:** Modify: `campaign.js:3247`(y32 행 뒤), `engine.test.js:7871·7974·8060·8373·11441·11490`.

- [ ] **Step 1: 슬롯 행** (y32 행 뒤, 배열 닫힘 전):

```js
  { id: 'y46', ship: false, open: true, kind: 'm1', mechanic: 'siege', si: 31,
    demoMech: { goalMech: 'harvest', safetyMech: 'static', moveMech: 'slide' },
    playMech: { goalMech: 'harvest', safetyMech: 'static', fieldMech: 'siege' } },
```

위에 y29~y32 전례처럼 측정 요약 주석 블록(Task 5의 수치로 채움).

- [ ] **Step 2: 4게이트 배선**
  - FIELD_SHIPPABLE에 `siege: E.PARK_SIEGE_SHIPPABLE, // y46 — honest preview (the twenty-first)`
  - fieldChecked `21` → `22` (메시지도 갱신)
  - PIN에 `y46: E.PARK_SIEGE_SHIPPABLE,`
  - CROSS-DEMO-SEAM added 배열 끝에 `'y46'`
- [ ] **Step 3: HUB-BADGE-FIT** 루프 `n <= 26` → `n <= 27`, 제목 `19..26` → `19..27`. 실행해서 27에서 m>2 확인 — 실패 시 붕괴선 보고 후 논의 없이 이 게이트만 되돌리지 말 것(수치 보고).
- [ ] **Step 4: 착석 게이트 청크 실행** `node --test --test-name-pattern "CAMP-CROSS-SWEEP|CAMP-SHIP-UNMOVED|CAMP-SLOTS-SEATABLE|CROSS-DEMO-SEAM|HUB-BADGE-FIT" engine.test.js` → 전부 pass.
- [ ] **Step 5: Commit** `feat(park): seat y46 siege as preview slot (si 31) + gate wiring`

### Task 4: 렌더 (app.js)

**Files:** Modify: `app.js` — statue painter 등록(5448) 근처.

- [ ] **Step 1: 침수 painter + 조합 등록**

```js
function _paintParkSiege(st, x0, y0, cell) {
  const n = st.N, dyn = st.park.dyn, D2 = dyn ? dyn.siege : null;
  const g = _pulseGlow();
  if (D2) for (const kk of D2.gone) {          // 잠긴 땅 = flood 물때 idiom
    const x = kk%n, y = (kk/n)|0, gx = x0+x*cell, gy = y0+y*cell;
    bx.fillStyle = '#1d3a4d'; bx.fillRect(gx, gy, cell+0.5, cell+0.5);
  }
  const next = E._parkSiegeNext(st);           // 다음 밴드 점선 프리뷰(엔진 시간표가 단일 진실)
  if (next.length) { /* flood의 dotted-preview idiom verbatim */ }
  _paintParkStatue(st, x0, y0, cell);          // 인형·마당은 statue painter 재사용(bomb2 전례)
}
PARK_FIELD_RENDER.siege = _paintParkSiege;
PARK_FIELD_RENDER_POST.siege = _paintParkStatueLive;
```

- [ ] **Step 2: 육안 검증** — 허브에서 y46 타일 클릭 → 인형 + 등 뒤 점선 → 6박 후 침수 확인(수동 or 스크린샷). summon 클릭(동료 칸)도 동작 확인(park.statue stamp 재사용).
- [ ] **Step 3: Commit** `feat(park): y46 siege render — sunk band + statue yard reuse`

### Task 5: 측정 (admission seeds 1..40)

- [ ] **Step 1: 스윕 스크립트** (scratchpad, 커밋 안 함):

```js
const E = require('./engine.js');
let ok = 0, seeds = [];
for (let s = 1; s <= 40; s++)
  if (E._parkSiegeAdmissible(E._parkSiegeCell(s))) { ok++; seeds.push(s); }
console.log(`admission ${ok}/40`, seeds.join(','), E.parkSiegeWhys());
```

- [ ] **Step 2: 결과를 슬롯 헤더 주석·Y46-SIEGE-ADMIT 시드·튜토리얼 카드에 반영.** admission이 낮으면(예: <20/40) whys 히스토그램으로 원인 특정 — noring 우세면 RINGS/EVERY 튜닝(6의 배수 유지), dead 우세면 CUT을 −3으로 후퇴.
- [ ] **Step 3: Commit** (슬롯 헤더 수치 갱신 포함) `docs(park): y46 admission measurement`

### Task 6: 문서·배포 안전

- [ ] **Step 1: tutorial** — §09 미리보기 도감 카드 1장(y46: 왜 미리보기인가 + 측정 수치), GAMES 배열 entry, 타일 수 27→28 전파, §06 y46 카드 진행 상태 "● 착석"으로. `node tutorial/check-doc.mjs` 통과.
- [ ] **Step 2: 전체 스위트 background** `node --test engine.test.js` (~32분) — 로그 감시, 실패 0 확인.
- [ ] **Step 3: git status 확인 후 최종 커밋·보고** — 수치는 단위·시드 범위와 함께.

## Self-Review

- 스펙 커버리지: §3 보드/dyn/reads/필터/착석/렌더/측정 → Task 1/1/1/1/3/4/5 ✓. §4 문서 → Task 6 ✓.
- 타입 일관성: `_parkSiegeNext` 명명 Task 1↔4 일치; PIN/FIELD_SHIPPABLE 키 `siege`/`y46` 일치 ✓.
- 남은 위험: HUB-BADGE-FIT 27슬롯 수치(실행으로 확인), summon BFS의 gone 제외(Task 1 Step 1 명기) ✓.
