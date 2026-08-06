// tools/capture-xscorecard.mjs — 크로싱 세션 성적표 화면 한 장.
// 두 자[尺]가 나란히 서되 합산되지 않는지를 눈으로 확인하는 용도.
import { bootArena } from './lib/aa-page.mjs';

const { page, close } = await bootArena({ freezeNow: 1750000000000 });
try {
  const info = await page.evaluate((seed) => {
    const G = window.__AA__, C = window.CAMPAIGN, E = window.ENGINE;
    G.campaign = C.createRun({ ...C.LIVE_OPTS, seed });
    window.parkHubEnter();
    C.startParkCrossingSession(G.campaign);
    G.parkXSession = true;                       // 뷰를 크로싱 원장으로
    let guard = 0;
    while (guard++ < 40) {
      const t = G.campaign.park.task;
      if (!t) break;
      const P = t.game.P;
      while (!P.over) C.parkTaskMove(G.campaign, E.parkOracleMove(P, t.persona));
      if (!C.parkCrossingSessionAdvance(G.campaign)) break;
    }
    G.screen = 'report';
    window.drawParkScorecard();
    window.drawParkScorecardPanel();
    const rep = C.parkCrossingSessionReport(G.campaign);
    return { played: rep.played, n: rep.n, crossing: rep.crossing };
  }, 7);
  console.log('크로싱 성적표', JSON.stringify(info));

  await page.evaluate(() => {
    let host = document.getElementById('__frame__');
    if (!host) {
      host = document.createElement('div'); host.id = '__frame__';
      host.style.cssText = 'position:fixed;left:0;top:0;z-index:99999;background:#0b0d10';
      document.body.appendChild(host);
    }
    host.innerHTML = '';
    const b = document.getElementById('board'), h = document.getElementById('hud');
    const c = document.createElement('canvas');
    c.width = b.width + h.width; c.height = b.height; host.appendChild(c);
    const x = c.getContext('2d');
    x.drawImage(b, 0, 0); x.drawImage(h, b.width, 0);
  });
  await page.locator('#__frame__ canvas').screenshot({ path: '/tmp/xscorecard.png' });
  console.log('찍음 /tmp/xscorecard.png');
} finally {
  await close();
}
