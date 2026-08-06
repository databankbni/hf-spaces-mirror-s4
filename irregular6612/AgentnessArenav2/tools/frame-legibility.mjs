#!/usr/bin/env node
/* tools/frame-legibility.mjs — 시계 델타 프로브.

   물음: "이 게임의 시계가 화면에 있는가?"
   방법: 시계값 하나만 다르고 나머지가 동일한 두 프레임을 그려 픽셀 차이를 센다.
         차이가 0이면 그 시계는 화면에 없다. VLM 없이, 결정적으로, 싸게.

   두 가지를 반드시 지킨다:
     ① Date.now를 상수로 얼린다. _pulseGlow()가 Date.now%1100 기반이라(app.js) 얼리지
        않으면 호흡만으로 델타가 생겨 프로브가 공허해진다.
     ② 같은 위상 안에서 인접 박자끼리 비교한다. 위상이 넘어가면 시계 말고 다른 것도
        바뀌어(응시 rim, 술래 방향) 틀린 이유로 PASS한다.

   픽셀 비교는 페이지 안에서 한다 — 540x540x4 바이트를 CDP로 실어 나르면 프레임당 10MB다.

     node tools/frame-legibility.mjs                 # 전체
     node tools/frame-legibility.mjs bull storm      # 시계 프로브 일부
     node tools/frame-legibility.mjs --skip-clock    # 잔광/벽시계만
*/
import { bootArena, driveToPlay, stepOracle } from './lib/aa-page.mjs';

const FROZEN_NOW = 1750000000000;   // 임의의 고정 시각. _pulseGlow가 여기서 결정된다.

// set(P, V): 시계값을 V로 놓는다. false를 반환하면 "아직 시계가 안 켜졌다"는 뜻이고
// 프로브는 오라클로 한 턴 더 진행한 뒤 다시 시도한다.
// lo/hi는 같은 위상 안의 두 값이어야 한다 (위 ② 규율).
const CLOCKS = [
  // --- 기준선(REFERENCE): 좋은 관용구를 가진 셀들. 임계값을 여기서 유도한다.
  { name: 'burst', slot: 'cx:y52', ref: true, lo: 0, hi: 2,
    set: 'P => { P.st.park.dyn.beat = V; return true; }' },
  { name: 'beacon', slot: 'cx:y53', ref: true, lo: 0, hi: 1,
    set: 'P => { P.st.park.dyn.beat = V; return true; }' },

  // --- 대상(TARGET): 설계 2026-07-30 §1 F3이 "없음/깨짐"으로 실측한 것들.
  // bomb은 원래 기준선으로 넣었다가 첫 실행에서 Δ0이 나와 대상으로 옮겼다 (2026-07-30).
  // 프로브 버그가 아니라 진짜 결함이다: _paintParkBomb은 dyn.lit.cells(어디)와
  // dyn.lit.key(어느 상자)만 읽고 dyn.lit.at을 안 읽는다. 엔진 퓨즈는
  // `dyn.beat - dyn.lit.at >= b.fuse`(engine.js:19051)인데 화면은 3박 내내 동일하다.
  // y20/y22는 라이브 게임이다 — 스펙의 "좋은 관용구" 분류가 틀렸고 프로브가 잡았다.
  { name: 'bomb', slot: 'cx:y20', lo: 0, hi: 2,
    set: 'P => { const d = P.st.park.dyn; if (!d.lit) return false; d.lit.at = d.beat - V; return true; }' },
  { name: 'bomb2', slot: 'cx:y22', lo: 0, hi: 2,
    set: 'P => { const d = P.st.park.dyn; if (!d.lit) return false; d.lit.at = d.beat - V; return true; }' },
  // y25 bull's probe left with its slot on 2026-08-03. The alley probe below is the same
  // set-function on the same fixture shape, so the fuse read stays covered.
  { name: 'alley', slot: 'cx:y50', lo: 1, hi: 3,         // PARK_ALLEY_TELEGRAPH = 3
    set: 'P => { const B = P.st.park.dyn.ents && P.st.park.dyn.ents[0]; if (!B || !B.aim) return false; B.aim.fuse = V; return true; }' },
  { name: 'downed', slot: 'cx:y3', lo: 0, hi: 3,         // crawlEvery 4 -> 0..3은 한 주기 안
    set: 'P => { const d = P.st.park.dyn; if (!d.downed || d.downed.rescued) return false; d.beat = V; return true; }' },
  { name: 'storm', slot: 'cx:y23', lo: 0, hi: 5,         // EVERY 6 -> 0..5는 같은 링 인덱스
    set: 'P => { P.st.park.dyn.beat = V; return true; }' },
  // shifter(y54) — 2026-08-02에 대상으로 추가. 그전에는 시계 선언이 own:true였고 그 이유가
  // "y54는 미리보기라 이번 패스 밖"이었다. 그래서 주기가 화면에 있는지 **한 번도 안 쟀다**.
  // lo/hi는 0과 1이다: PERIOD=3이라 0·1·2가 같은 위상이고, 2를 쓰면 예고 대시까지 켜져서
  // 델타의 원인이 핍인지 대시인지 갈리지 않는다. 0 vs 1은 **HUD 핍 줄만** 다르다.
  { name: 'shifter', slot: 'cx:y54', lo: 0, hi: 1,       // PARK_SHIFTER_PERIOD = 3
    set: 'P => { if (!P.st.park.dyn || !P.st.park.dyn.shifter) return false; P.st.park.dyn.beat = V; return true; }' },
  { name: 'statue', slot: 'cx:y46', lo: 4, hi: 5,        // sing 4 + gaze 2 -> 4,5는 둘 다 응시
    set: 'P => { P.st.park.dyn.beat = V; return true; }' },
];

// renderAt: 시계값을 V로 놓고 한 프레임 그린다. 시계가 안 켜졌으면 false.
// Date.now는 bootArena({freezeNow})가 로드 시점부터 얼려 두었다 — 여기서 얼리면 늦다
// (세리머니 타임스탬프가 이미 실시간으로 찍혀 veil이 보드를 덮는다. aa-page.mjs 주석 참조).
const renderAt = (page, src, v) => page.evaluate(([s, V]) => {
  const P = window.__AA__.campaign.park.task.game.P;
  const fn = new Function('V', 'return (' + s + ')')(V);
  if (!fn(P)) return false;
  window.draw();
  return true;
}, [src, v]);

// snap/diffSnaps: 픽셀은 페이지 안에 두고 카운트만 건너온다.
const snap = (page, key) => page.evaluate((k) => {
  window.__snaps = window.__snaps || {};
  window.__snaps[k] = {};
  for (const id of ['board', 'hud']) {
    const c = document.getElementById(id);
    window.__snaps[k][id] = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
  }
}, key);

const diffSnaps = (page, ka, kb) => page.evaluate(([a, b]) => {
  const out = {};
  for (const id of ['board', 'hud']) {
    const A = window.__snaps[a][id], B = window.__snaps[b][id];
    let n = 0;
    for (let i = 0; i < A.length; i += 4)
      if (A[i] !== B[i] || A[i + 1] !== B[i + 1] || A[i + 2] !== B[i + 2] || A[i + 3] !== B[i + 3]) n++;
    out[id] = n;
  }
  return out;
}, [ka, kb]);

async function probe(page, c) {
  await driveToPlay(page, c.slot);
  const N = await page.evaluate(() => window.__AA__.campaign.park.task.game.P.st.N);
  for (let attempt = 0; attempt < 40; attempt++) {
    if (await renderAt(page, c.set, c.lo)) {
      await snap(page, 'A');
      if (await renderAt(page, c.set, c.hi)) {
        await snap(page, 'B');
        const d = await diffSnaps(page, 'A', 'B');
        return { ...d, N, armedAt: attempt };
      }
    }
    const s = await stepOracle(page, 1);
    if (s.over) break;
  }
  return null;                                            // 시계를 켤 수 없었다
}

const argv = process.argv.slice(2);
const want = argv.filter(a => !a.startsWith('--'));
const skipClock = argv.includes('--skip-clock');

const arena = await bootArena({ freezeNow: FROZEN_NOW });
try {
  if (!skipClock) {
    console.log('=== 시계 델타 (같은 위상, Date.now 고정) ===');
    const rows = [];
    for (const c of CLOCKS) {
      if (want.length && !want.includes(c.name)) continue;
      const r = await probe(arena.page, c);
      rows.push({ ...c, ...(r || { board: null, hud: null }) });
      console.log(`${c.name.padEnd(8)} ${c.slot.padEnd(8)} ${c.ref ? 'REF' : 'TGT'} ` +
        (r ? `board Δ${String(r.board).padStart(6)}  hud Δ${String(r.hud).padStart(6)}  (armed@${r.armedAt})`
           : 'UNARMED — 시계를 켤 수 없었다'));
    }
    // 판정 — 이 프로브가 실제로 증명할 수 있는 것만 단언한다.
    //
    // 초안은 기준선(burst/beacon)의 최소 델타를 바닥으로 썼다. 틀렸다. 그 두 행이 재는 것은
    // 시계 글리프가 아니라 "beat가 바꾸는 화면 전체"다 — burst는 풍선 전부의 퓨즈 + 열십자
    // 틴트가 같이 움직이고(Δ35650), beacon은 빔 사분면이 통째로 돈다(Δ49965). 6개짜리 pip
    // 줄(≈470px)과 비교할 양이 아니다. 사과와 오렌지였고, 2026-07-31 실측에서 드러났다.
    //
    // 그래서 픽셀 세기가 실제로 답할 수 있는 질문으로 좁힌다:
    //   Δ = 0  -> 이 프레임에는 시계를 구별하는 표시가 **하나도 없다**. 강한 주장이고, 증명된다.
    //   Δ > 0  -> 표시가 **있다**. 얼마나 눈에 띄는가는 픽셀 수로 정할 문제가 아니므로
    //             셀 면적 단위로 함께 찍어 사람이 판단하게 한다 (보드 셀 = (540/N)^2).
    // 기준선 행은 판정에서 빠지고 문맥으로만 남는다.
    console.log('\n판정: Δ=0 은 표시 부재(증명), Δ>0 은 표시 존재. 현저성은 셀 면적 단위로 병기한다.');
    for (const r of rows.filter(r => !r.ref)) {
      const total = (r.board ?? 0) + (r.hud ?? 0);
      const cellPx = r.N ? Math.pow(540 / r.N, 2) : null;
      const inCells = cellPx ? (total / cellPx).toFixed(2) : '?';
      console.log(`${r.name.padEnd(8)} Δ${String(total).padStart(6)}  = ${String(inCells).padStart(5)} 셀  ` +
        `${total > 0 ? 'PRESENT' : 'ABSENT'}${total > 0 && inCells !== '?' && +inCells < 0.25 ? '  (희미 — 눈으로 확인할 것)' : ''}`);
    }
  }

  // --- 잔광 프로브 (D4): 하트가 줄어든 턴에 잔광이 걸리는가.
  //     늪(deep)이 아닌 원인으로 잃은 하트가 대상이다 — 늪은 예전부터 잔광이 있었다.
  console.log('\n=== 피해 잔광 (하트 손실 턴에 a.hurt가 서는가) ===');
  for (const slot of ['cx:y46', 'cx:y52', 'cx:y25', 'cx:y22']) {
    await driveToPlay(arena.page, slot);
    const r = await arena.page.evaluate(() => {
      const G = window.__AA__, E = window.ENGINE, tk = G.campaign.park.task, P = tk.game.P;
      const log = [];
      for (let i = 0; i < 80 && !P.over; i++) {
        const h0 = P.hearts, n0 = P.st.fx.length;
        window.parkGameInput(E.parkOracleMove(P, tk.persona));
        if (P.hearts < h0) log.push({ turn: P.turns, hurt: (G.parkAnim && G.parkAnim.hurt) | 0,
                                      fx: P.st.fx.slice(n0).map(f => f.k).join('+') });
      }
      return log;
    });
    const lit = r.filter(x => x.hurt === 4).length;
    console.log(`${slot.padEnd(8)} 하트 손실 ${String(r.length).padStart(2)}회, 잔광 ${String(lit).padStart(2)}회` +
      (r.length ? `   [${r.map(x => `t${x.turn}:${x.fx || '-'}:hurt${x.hurt}`).join(' ')}]` : ''));
  }

  // --- 시연 벽시계 (D5): 게임별 시연의 총 dwell 합. 강조를 늘리면 길어지므로 전후를 잰다.
  console.log('\n=== 시연 벽시계 (총 dwell 합) ===');
  for (const slot of ['cx:y25', 'cx:y50', 'cx:y23', 'cx:y46', 'cx:y3', 'cx:y52', 'cx:y22']) {
    const r = await arena.page.evaluate((id) => {
      const G = window.__AA__, C = window.CAMPAIGN;
      G.campaign = C.createRun({ ...C.LIVE_OPTS, seed: 42 });
      window.parkHubEnter(); window.parkHubSelect(id);
      const a = G.parkAnim; a._frozen = true;
      let total = 0, frames = 0, long = 0;
      for (let g = 0; g < 800; g++) {
        const d = window.parkDemoFrame(a);
        if (d == null) break;
        total += d; frames++; if (d >= 900) long++;
      }
      return { total, frames, long };
    }, slot);
    console.log(`${slot.padEnd(8)} 시연 ${(r.total / 1000).toFixed(1)}초  프레임 ${String(r.frames).padStart(3)}  강조 ${String(r.long).padStart(3)}`);
  }

  // --- 레지스트리 표면: 페인터가 있는데 시계 선언이 없는 메커니즘 (Task 2 이후 유효)
  const missing = await arena.page.evaluate(() =>
    (typeof window.__parkClockMissing === 'function') ? window.__parkClockMissing() : null);
  console.log('\n=== 시계 선언 누락 ===');
  console.log(missing === null ? '(PARK_FIELD_CLOCK 미구현 — Task 2 이전)' : JSON.stringify(missing));
} finally { await arena.close(); }
