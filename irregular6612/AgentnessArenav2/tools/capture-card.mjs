#!/usr/bin/env node
// tools/capture-card.mjs — 도감 카드 그림(시연 1장 · 플레이 1장)을 아무 크로싱에서나 찍는다.
// tools/capture-y55.mjs 의 슬롯 일반화판이다. 전용본은 시연 40프레임 · 오라클 6수 · 출력 경로
// pv-y55-* 가 코드에 박혀 있어서, 다른 마당을 찍으려면 매번 파일을 고쳐 놓고 되돌려야 했다.
// 여기서는 그 넷이 전부 환경변수다 — 그래서 "어떻게 찍었나"가 명령줄에 남는다.
//
// 라이브 카드 관례: 보드 + HUD 를 나란히 붙인 780x540 (보드 540 + HUD 240).
// HUD 가 들어가야 관측자가 자기 하트·목표 게이지를 원리상 볼 수 있다 — 사람이 화면에서
// 보는 것과 같아야 공정성 불변식이 선다(가독성 설계 2026-07-30 §1 F1).
// AA_HUD=0 은 보드만 찍어 미리보기 규격을 남겨 둔다.
//
// 조준:
//   AA_SLOT=y55 node tools/capture-card.mjs                          # 기본값 = 전용본과 동일
//   AA_SLOT=y20 AA_DEMO_FRAMES=52 AA_PLAY_MOVES=9 node tools/capture-card.mjs
//   AA_SLOT=y16 AA_OUT_DEMO=tutorial/img/92-y16-demo.png ...         # 카드가 가리키는 파일명으로
//   AA_SLOT=y53 AA_DUMP=1 node tools/capture-card.mjs > /tmp/y53-frames.txt
//   AA_SLOT=y20 AA_REPLAY=1 node tools/capture-card.mjs                # 미니 시연 창을 켜고 찍는다
//
// AA_DUMP 이 왜 있나. "무엇을 하는 판인지가 보이는 박자"를 눈으로 고르면 다음 사람이 재현하지
// 못한다. 매 프레임의 park.dyn 을 프레임 번호와 함께 찍어 두면, 박자를 상태로 짚을 수 있다 —
// "y53 시연은 dyn.burst.fuse 가 1 로 떨어지는 프레임"처럼. 덤프는 상태를 읽기만 하므로 켜도
// 그림은 한 바이트도 안 달라진다.
//
// 함정 둘은 tools/lib/aa-page.mjs 가 이미 푼다. 다시 짜지 말 것:
//   ① Date.now 는 **로드 시점부터** 얼려야 한다(freezeNow). 렌더 직전에 얼리면 핸드오프
//      세리머니의 age 가 음수가 되어 drawParkScene 의 assemble veil 이 보드를 통째로 덮는다 —
//      두 프레임이 똑같이 캄캄하게 나오고 "차이 없음"이라는 거짓 판독이 남는다 (2026-07-31 실제 사고).
//   ② file:// 로는 페이지가 안 열리고, http 라도 waitUntil:'load' 는 engine.js 1.5MB 때문에
//      타임아웃한다. 'commit' + waitForFunction 조합만 동작한다.
//
// BACKGROUND/도구 전용. 테스트 스위트에 합류시키지 말 것 (tools/preview-sweep.mjs 머리말의 같은 규칙).
import { bootArena } from './lib/aa-page.mjs';

const num = (v, d) => (v == null || v === '' || Number.isNaN(Number(v)) ? d : Number(v));
const SLOT        = process.env.AA_SLOT || 'y55';
const SEED        = num(process.env.AA_SEED, 11);
const DEMO_FRAMES = num(process.env.AA_DEMO_FRAMES, 40);
const PLAY_MOVES  = num(process.env.AA_PLAY_MOVES, 6);
const OUT_DEMO    = process.env.AA_OUT_DEMO || `tutorial/img/pv-${SLOT}-demo.png`;
const OUT_PLAY    = process.env.AA_OUT_PLAY || `tutorial/img/pv-${SLOT}-play.png`;
const DUMP        = !!process.env.AA_DUMP && process.env.AA_DUMP !== '0';
const HUD         = num(process.env.AA_HUD, 1) !== 0;
const REPLAY      = num(process.env.AA_REPLAY, 0) !== 0;   // 미니 시연 창을 켜고 찍는다 (기본 끔)

// 프레임 합성: 라이브 카드 치수에 board(+hud)를 실제 DOM 크기대로 얹는다.
// HUD 를 끄면 보드 폭만 쓴다 — 미리보기 카드 규격.
async function shoot(page, path, hud) {
  const dims = await page.evaluate(() => {
    const b = document.getElementById('board'), h = document.getElementById('hud');
    return { bw: b.width, bh: b.height, hw: h.width, hh: h.height };
  });
  await page.evaluate(({ bw, bh, hw, hud }) => {
    let host = document.getElementById('__frame__');
    if (!host) {
      host = document.createElement('div'); host.id = '__frame__';
      host.style.cssText = 'position:fixed;left:0;top:0;z-index:99999;background:#0b0d10';
      document.body.appendChild(host);
    }
    host.innerHTML = '';
    const c = document.createElement('canvas');
    c.width = hud ? bw + hw : bw; c.height = bh; host.appendChild(c);
    const x = c.getContext('2d');
    x.drawImage(document.getElementById('board'), 0, 0);
    if (hud) x.drawImage(document.getElementById('hud'), bw, 0);
  }, { ...dims, hud });
  await page.locator('#__frame__ canvas').screenshot({ path });
  await page.evaluate(() => document.getElementById('__frame__')?.remove());
  return { ...dims, w: hud ? dims.bw + dims.hw : dims.bw, h: dims.bh };
}

// dyn 은 Set 을 품는다(gone/flood). JSON 으로 옮길 때 이름을 붙여 두지 않으면 {} 로 납작해져
// "왜 이 박자인가"의 근거가 사라진다. 브라우저 문맥 안에서 쓸 소스라 문자열로 넘긴다.
const DYN_SER = `(v) => JSON.stringify(v, (k, x) =>
  x instanceof Set ? { '#set': [...x] } : (x instanceof Map ? { '#map': [...x] } : x))`;

function emit(leg, rows) {
  for (const r of rows)
    console.log(`DUMP ${leg} f=${String(r.f).padStart(3)} turn=${String(r.turn).padStart(3)}` +
                ` ♥${r.hearts} ${r.over ? 'over ' : ''}${r.dyn}`);
}

const { page, close } = await bootArena({ freezeNow: 1750000000000, replay: REPLAY });
try {
  // ── demo 다리: 시연을 도중까지만 밀어 "무엇을 하는 판인지"가 보이는 프레임에서 멈춘다.
  const demo = await page.evaluate(([slot, seed, frames, dump, serSrc]) => {
    const G = window.__AA__, C = window.CAMPAIGN;
    const ser = eval(serSrc);
    G.campaign = C.createRun({ ...C.LIVE_OPTS, seed });
    window.parkHubEnter();
    window.parkHubSelect(slot);
    const a = G.parkAnim;
    if (!a || a.mode !== 'demo') throw new Error(slot + ": demo anim 없음");
    a._frozen = true;
    const rows = [];
    const row = (f) => ({ f, turn: a.P.turns, hearts: a.P.hearts, over: a.P.over,
                          dyn: ser(a.P.st.park.dyn ?? null) });
    if (dump) rows.push(row(0));
    let g = 0;
    for (; g < frames; g++) {                                   // 도중까지만
      if (window.parkDemoFrame(a) == null) break;
      if (dump) rows.push(row(g + 1));
    }
    return { frames: g, mode: a.mode, rows };
  }, [SLOT, SEED, DEMO_FRAMES, DUMP, DYN_SER]);
  if (DUMP) emit('demo', demo.rows);
  const d1 = await shoot(page, OUT_DEMO, HUD);
  console.log(`demo ${SLOT} seed=${SEED} frames=${demo.frames}/${DEMO_FRAMES} -> ${OUT_DEMO} ${d1.w}x${d1.h}`);

  // ── play 다리: 시연을 끝내고 넘어간 뒤 오라클로 몇 박자 밀어, 그 마당의 장치가 실제로
  //    켜진 장면을 잡는다. 남은 시연 프레임도 AA_DUMP 이 켜져 있으면 이어서 찍는다 — 그래야
  //    AA_DEMO_FRAMES 를 뒤로 미룰 때 어느 박자를 고를지 같은 표에서 읽을 수 있다.
  const rest = await page.evaluate(([dump, base, serSrc]) => {
    const G = window.__AA__;
    const ser = eval(serSrc);
    const a = G.parkAnim;
    const rows = [];
    for (let g = 0; g < 800; g++) {
      if (window.parkDemoFrame(a) == null) break;
      if (dump) rows.push({ f: base + g + 1, turn: a.P.turns, hearts: a.P.hearts, over: a.P.over,
                            dyn: ser(a.P.st.park.dyn ?? null) });
    }
    window.finishParkTaskDemo();
    const b = G.parkAnim;
    // 핸드오프 세리머니를 끈다: assemble veil / 하트 fly-in / your-turn 셰브런은 시간 의존
    // 오버레이라 카드 그림에 잡음을 넣는다. 찍을 것은 판이지 입장 연출이 아니다.
    if (b) { b._frozen = true; b.ceremony = null; b.awaitInput = false; }
    return rows;
  }, [DUMP, demo.frames, DYN_SER]);
  if (DUMP) emit('demo', rest);

  // ── 입장 컷신 대기. y20 의 bombIntro 처럼 무대를 쥐는 연출이 걸려 있으면 parkGameInput 이
  //    통째로 무시되고(app.js:799) 플레이 다리가 turns=0 으로 얼어붙는다. 이 사슬은 setTimeout
  //    이라 _frozen 으로는 못 끊으므로 그냥 끝날 때까지 기다린다. 끝난 뒤 세리머니를 **다시**
  //    꺼야 한다 — 컷신 마지막 줄이 a.ceremony = Date.now() 를 새로 찍는데, 시각이 얼려 있어
  //    age=0 이 되고 assemble veil 이 alpha 0.62 로 보드를 덮는다(같은 veil 함정의 재발).
  if (await page.evaluate(() => !!(window.__AA__.parkAnim && window.__AA__.parkAnim.bombIntro))) {
    await page.waitForFunction(() => !(window.__AA__.parkAnim && window.__AA__.parkAnim.bombIntro));
    await page.evaluate(() => {
      const b = window.__AA__.parkAnim;
      if (b) { b._frozen = true; b.ceremony = null; b.awaitInput = false; b.cue = null; }
    });
    console.log(`intro ${SLOT}: 입장 컷신이 끝날 때까지 기다렸다 (bombIntro)`);
  }

  const play = await page.evaluate(([k, dump, serSrc]) => {
    const G = window.__AA__, E = window.ENGINE, t = G.campaign.park.task, P = t.game.P;
    const ser = eval(serSrc);
    const rows = [];
    const row = (f) => ({ f, turn: P.turns, hearts: P.hearts, over: P.over,
                          dyn: ser(P.st.park.dyn ?? null) });
    if (dump) rows.push(row(0));
    for (let i = 0; i < k && !P.over; i++) {
      window.parkGameInput(E.parkOracleMove(P, t.persona));
      if (dump) rows.push(row(i + 1));
    }
    return { turns: P.turns, over: P.over, hearts: P.hearts, persona: t.persona, rows };
  }, [PLAY_MOVES, DUMP, DYN_SER]);
  if (DUMP) emit('play', play.rows);
  const d2 = await shoot(page, OUT_PLAY, HUD);
  console.log(`play ${SLOT} seed=${SEED} moves=${PLAY_MOVES} turns=${play.turns} ♥${play.hearts}` +
              ` 인격 ${(play.persona || []).join('>')} -> ${OUT_PLAY} ${d2.w}x${d2.h}`);
} finally {
  await close();
}
