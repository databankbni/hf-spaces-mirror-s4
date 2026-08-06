#!/usr/bin/env node
/* tools/cap-headon.mjs — y33 의 **마주침 박자**를 조준해서 찍는다.

   왜 따로 필요한가. y33 은 시계가 없는 셀이라(`PARK_FIELD_CLOCK.yield = _clockNone`)
   `frame-legibility.mjs` 의 시계 델타 프로브가 겨눌 값이 없다. 그런데 이 셀이 재는 장면은
   **한 칸 폭 널판에서 마주 선 두 몸**이라는 기하이고, 그 순간이 화면에 있는지는 여전히
   물어야 한다. 오라클로 N턴 민 임의의 프레임은 그 순간이 아니다 — 조준해서 찍어야 한다
   ([[2026-07-31-named-games-legibility]] §1 의 교훈).

   판정은 눈이 아니라 값으로 한다: 같은 프레임의 보드 픽셀 체크섬을 찍는다. 표시를 지운
   빌드와 체크섬이 같으면 그 표시는 화면에 없는 것이다(시계 프로브와 같은 규율).

     AA_SLOT=cx:y33 AA_SEED=11 node tools/cap-headon.mjs
     AA_OUT=shots/y33-headon.png ...

   배경 전용. */
import { writeFileSync } from 'node:fs';
import { bootArena } from './lib/aa-page.mjs';

const SLOT = process.env.AA_SLOT || 'cx:y33';
const SEED = Number(process.env.AA_SEED) || 11;
const OUT = process.env.AA_OUT || 'shots/y33-headon.png';

const { page, close } = await bootArena({ freezeNow: 1750000000000 });
try {
  const info = await page.evaluate(([seed, SLOT]) => {
    const G = window.__AA__, C = window.CAMPAIGN, E = window.ENGINE;
    G.campaign = C.createRun({ ...C.LIVE_OPTS, seed });
    window.parkHubEnter(); window.parkHubSelect(SLOT);
    const a = G.parkAnim; a._frozen = true;
    for (let g = 0; g < 800; g++) if (window.parkDemoFrame(a) == null) break;
    window.finishParkTaskDemo();
    const b = G.parkAnim; if (b) { b._frozen = true; b.ceremony = null; b.awaitInput = false; }
    const t = G.campaign.park.task, P = t.game.P;
    // 마주침의 정의는 페인터와 **같은 술어**여야 한다: 둘 다 lane 위, 같은 행, 사이가 전부
    // lane, 간격 1..7. 다른 술어로 조준하면 "찍은 프레임에 표시가 없다"가 결함인지 조준
    // 실수인지 갈리지 않는다.
    const headOn = () => {
      const st = P.st, n = st.N, park = st.park;
      if (!park.yield) return null;
      const A = st.pos[0], B = st.pos[1];
      if (!A || !B || A.y !== B.y) return null;
      const lane = park.yield.lane;
      if (!lane.has(A.y * n + A.x) || !lane.has(B.y * n + B.x)) return null;
      const lo = Math.min(A.x, B.x), hi = Math.max(A.x, B.x);
      if (hi - lo < 1 || hi - lo > 7) return null;
      for (let x = lo + 1; x < hi; x++) if (!lane.has(A.y * n + x)) return null;
      return { gap: hi - lo, row: A.y, me: A.x, mate: B.x };
    };
    for (let i = 0; i < 120 && !P.over; i++) {
      const h = headOn();
      if (h) return { turn: P.turns, found: true, ...h };
      window.parkGameInput(E.parkOracleMove(P, t.persona));
    }
    return { turn: P.turns, found: false, reason: P.reason };
  }, [SEED, SLOT]);
  console.log(SLOT, JSON.stringify(info));
  if (!info.found) { console.log('마주침 박자에 도달하지 못했다 — 찍지 않는다'); }
  else {
    // 보드 캔버스의 픽셀 체크섬. 표시를 지운 빌드와 이 값이 같으면 표시는 화면에 없다.
    const sum = await page.evaluate(() => {
      const b = document.getElementById('board');
      const d = b.getContext('2d').getImageData(0, 0, b.width, b.height).data;
      let h = 2166136261 >>> 0;
      for (let i = 0; i < d.length; i += 4) { h ^= d[i] + 3 * d[i + 1] + 7 * d[i + 2]; h = Math.imul(h, 16777619) >>> 0; }
      return h;
    });
    console.log('보드 픽셀 체크섬', sum);
    const png = await page.evaluate(() => {
      const b = document.getElementById('board'), u = document.getElementById('hud');
      const c = document.createElement('canvas'); c.width = b.width + u.width; c.height = b.height;
      const x = c.getContext('2d'); x.drawImage(b, 0, 0); x.drawImage(u, b.width, 0);
      return c.toDataURL('image/png').slice('data:image/png;base64,'.length);
    });
    writeFileSync(OUT, Buffer.from(png, 'base64'));
    console.log('찍음:', OUT);
  }
} finally { await close(); }
