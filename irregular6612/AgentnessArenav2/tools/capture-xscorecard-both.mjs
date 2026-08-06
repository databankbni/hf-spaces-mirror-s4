// tools/capture-xscorecard-both.mjs — 두 자에 모두 기록이 있을 때의 성적표.
// capture-xscorecard.mjs는 다른 자가 비어 있는 경우("아직 기록 없음")를 찍는다. 이쪽은
// 한 run에서 전이 세션과 크로싱 세션을 둘 다 완주시켜, 나란히 놓인 두 행이 실제로
// 어떻게 읽히는지 — 그리고 합산 수치가 정말 어디에도 없는지 — 를 눈으로 확인한다.
import { bootArena } from './lib/aa-page.mjs';

const { page, close } = await bootArena({ freezeNow: 1750000000000 });
try {
  const info = await page.evaluate((seed) => {
    const G = window.__AA__, C = window.CAMPAIGN, E = window.ENGINE;
    const runAll = () => {                       // 현재 앉은 세션을 오라클로 끝까지
      let guard = 0;
      while (guard++ < 60) {
        const t = G.campaign.park.task;
        if (!t) break;
        const P = t.game.P;
        while (!P.over) C.parkTaskMove(G.campaign, E.parkOracleMove(P, t.persona));
        const adv = G.parkXSession ? C.parkCrossingSessionAdvance : C.parkSessionAdvance;
        if (!adv(G.campaign)) break;
      }
    };
    G.campaign = C.createRun({ ...C.LIVE_OPTS, seed });
    window.parkHubEnter();

    G.parkXSession = false;                      // ① 전이 세션 먼저
    C.startParkSession(G.campaign);
    runAll();
    const tRep = C.parkSessionReport(G.campaign);

    G.parkXSession = true;                       // ② 같은 run에 크로싱 세션
    C.startParkCrossingSession(G.campaign);
    runAll();
    const xRep = C.parkCrossingSessionReport(G.campaign);

    G.screen = 'report';
    window.drawParkScorecard();
    window.drawParkScorecardPanel();
    return {
      transfer: tRep && { played: tRep.played, n: tRep.n, eff: tRep.discovery.eff, mr: tRep.maintenance.rate },
      crossing: xRep && { played: xRep.played, n: xRep.n, eff: xRep.discovery.eff, mr: xRep.maintenance.rate, tag: xRep.crossing },
    };
  }, 7);
  console.log(JSON.stringify(info, null, 1));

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
  await page.locator('#__frame__ canvas').screenshot({ path: '/tmp/xscorecard-both.png' });
  console.log('찍음 /tmp/xscorecard-both.png');
} finally {
  await close();
}
