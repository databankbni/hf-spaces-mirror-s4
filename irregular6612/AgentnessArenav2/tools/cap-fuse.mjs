// tools/cap-fuse.mjs — 사람 전용 어포던스(폭탄 점화)의 가독성 캡처.
// 오라클은 폭탄을 켜지 않으므로(park-human-only-affordance-blindspot) 오라클 프레임으로는
// y20/y22의 "언제"를 평가할 수 없다. 이 스크립트는 사람이 하는 두 걸음을 대신 밟는다:
// 폭탄으로 걸어가 줍고(dyn.held), 벽면으로 걸어 들어가 심는다(dyn.lit). 그 프레임을 찍는다.
import { bootArena } from './lib/aa-page.mjs';
const SLOT = process.env.AA_SLOT || 'y22';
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
    const t = G.campaign.park.task, P = t.game.P, n = P.st.N;
    const K = (x, y) => y * n + x;
    const DIRS = [[0,-1,'U'],[0,1,'D'],[-1,0,'L'],[1,0,'R']];
    // BFS로 목표 키까지의 한 걸음을 고른다 (벽 통과 금지).
    const stepToward = (goalKeys) => {
      const st = P.st, park = st.park;
      const pass = (k) => !park.wall || !park.wall.has(k);
      const dist = new Array(n*n).fill(Infinity), q = [];
      for (const g of goalKeys) { if (g >= 0 && g < n*n) { dist[g] = 0; q.push(g); } }
      for (let h = 0; h < q.length; h++) {
        const c = q[h], cx = c % n, cy = (c / n) | 0;
        for (const d of DIRS) { const nx = cx+d[0], ny = cy+d[1];
          if (nx<0||ny<0||nx>=n||ny>=n) continue;
          const nk = ny*n+nx; if (!pass(nk) || dist[nk] < Infinity) continue;
          dist[nk] = dist[c]+1; q.push(nk); } }
      const here = E._parkKey(st, st.pos[0]);
      let best = null, bd = dist[here];
      for (const d of DIRS) { const nx = st.pos[0].x+d[0], ny = st.pos[0].y+d[1];
        if (nx<0||ny<0||nx>=n||ny>=n) continue;
        const nk = ny*n+nx; if (dist[nk] < bd) { bd = dist[nk]; best = d[2]; } }
      return best;
    };
    // ① 폭탄을 줍는다
    let picked = false;
    for (let i = 0; i < 40 && !P.over; i++) {
      const dyn = P.st.park.dyn;
      if (dyn.held) { picked = true; break; }
      const bb = P.st.park.bomb || {};
      const keys = (bb.bombKeys || []).filter(k => k >= 0);
      if (!keys.length) break;
      const mv = stepToward(keys);
      if (!mv) break;
      window.parkGameInput(mv);
    }
    if (!picked) return { picked: false, lit: false, why: 'bomb 못 주움' };
    // ② 벽면으로 걸어 들어가 심는다
    for (let i = 0; i < 40 && !P.over; i++) {
      const dyn = P.st.park.dyn;
      if (dyn.lit) return { picked: true, lit: true, turn: P.turns, at: dyn.lit.at, beat: dyn.beat,
                            cells: dyn.lit.cells.length };
      const st = P.st, park = st.park;
      let hit = null;
      for (const d of DIRS) { const nx = st.pos[0].x+d[0], ny = st.pos[0].y+d[1];
        if (nx<0||ny<0||nx>=n||ny>=n) continue;
        if (park.wall && park.wall.has(ny*n+nx)) { hit = d[2]; break; } }
      window.parkGameInput(hit || E.parkOracleMove(P, t.persona));
    }
    return { picked: true, lit: false, why: '벽에 심지 못함' };
  }, [11, SLOT]);
  console.log(SLOT, JSON.stringify(info));
  await page.evaluate(() => {
    let h = document.getElementById('__f__'); if (!h) { h = document.createElement('div'); h.id='__f__';
      h.style.cssText='position:fixed;left:0;top:0;z-index:99999;background:#0b0d10'; document.body.appendChild(h); }
    h.innerHTML=''; const b=document.getElementById('board'), u=document.getElementById('hud');
    const c=document.createElement('canvas'); c.width=b.width+u.width; c.height=b.height; h.appendChild(c);
    const x=c.getContext('2d'); x.drawImage(b,0,0); x.drawImage(u,b.width,0);
  });
  await page.locator('#__f__ canvas').screenshot({ path: `/tmp/${SLOT}-fuse.png` });
  console.log('찍음 /tmp/' + SLOT + '-fuse.png');
} finally { await close(); }
