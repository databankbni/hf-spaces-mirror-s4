import { bootArena } from './lib/aa-page.mjs';
const SLOT = process.env.AA_SLOT || 'y25';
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
    // 예고(aim)가 뜰 때까지 오라클로 민다
    const t = G.campaign.park.task, P = t.game.P;
    for (let i = 0; i < 60 && !P.over; i++) {
      const dyn = P.st.park.dyn;
      const B = dyn && dyn.ents && dyn.ents[0];
      if (B && B.aim) return { turn: P.turns, aim: true, lane: (B.aim.lane||[]).length, fuse: B.aim.fuse };
      if (dyn && dyn.lit && dyn.lit.cells && dyn.lit.cells.length) return { turn: P.turns, aim: true, lit: dyn.lit.cells.length, at: dyn.lit.at, beat: dyn.beat };
      window.parkGameInput(E.parkOracleMove(P, t.persona));
    }
    return { turn: P.turns, aim: false };
  }, [11, SLOT]);
  console.log(SLOT, JSON.stringify(info));
  await page.evaluate(() => {
    let h = document.getElementById('__f__'); if (!h) { h = document.createElement('div'); h.id='__f__';
      h.style.cssText='position:fixed;left:0;top:0;z-index:99999;background:#0b0d10'; document.body.appendChild(h); }
    h.innerHTML=''; const b=document.getElementById('board'), u=document.getElementById('hud');
    const c=document.createElement('canvas'); c.width=b.width+u.width; c.height=b.height; h.appendChild(c);
    const x=c.getContext('2d'); x.drawImage(b,0,0); x.drawImage(u,b.width,0);
  });
  await page.locator('#__f__ canvas').screenshot({ path: `/tmp/${SLOT}-aim.png` });
  console.log('찍음 /tmp/' + SLOT + '-aim.png');
} finally { await close(); }
