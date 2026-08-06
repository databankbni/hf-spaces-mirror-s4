// tools/capture-y55.mjs — y55(fire 마당의 m2 자리) 도감 캡처 2장.
// 라이브 카드 관례를 따른다: 보드 + HUD를 나란히 붙인 792x541 (미리보기 카드는 보드만 540x541).
// HUD가 들어가야 관측자가 자기 하트·목표 게이지를 원리상 볼 수 있다 — 사람이 화면에서
// 보는 것과 같아야 공정성 불변식이 선다(가독성 설계 2026-07-30 §1 F1).
import { bootArena } from './lib/aa-page.mjs';

const OUT = 'tutorial/img';
const SLOT = process.env.AA_SLOT || 'y55';   // 어느 크로싱을 찍을지

// 프레임 합성: 라이브 카드 치수(792x541)에 board와 hud를 실제 DOM 크기대로 얹는다.
async function shoot(page, path) {
  const dims = await page.evaluate(() => {
    const b = document.getElementById('board'), h = document.getElementById('hud');
    return { bw: b.width, bh: b.height, hw: h.width, hh: h.height };
  });
  await page.evaluate(({ bw, bh, hw }) => {
    let host = document.getElementById('__frame__');
    if (!host) {
      host = document.createElement('div'); host.id = '__frame__';
      host.style.cssText = 'position:fixed;left:0;top:0;z-index:99999;background:#0b0d10';
      document.body.appendChild(host);
    }
    host.innerHTML = '';
    const c = document.createElement('canvas');
    c.width = bw + hw; c.height = bh; host.appendChild(c);
    const x = c.getContext('2d');
    x.drawImage(document.getElementById('board'), 0, 0);
    x.drawImage(document.getElementById('hud'), bw, 0);
  }, dims);
  await page.locator('#__frame__ canvas').screenshot({ path });
  await page.evaluate(() => document.getElementById('__frame__')?.remove());
  return dims;
}

const { page, close } = await bootArena({ freezeNow: 1750000000000 });
try {
  // ── demo 다리: 걷기 배달. 시연을 도중까지만 밀어 "무엇을 하는 판인지"가 보이는 프레임에서 멈춘다.
  const demo = await page.evaluate(([seed, SLOT]) => {
    const G = window.__AA__, C = window.CAMPAIGN;
    G.campaign = C.createRun({ ...C.LIVE_OPTS, seed });
    window.parkHubEnter();
    window.parkHubSelect(SLOT);
    const a = G.parkAnim;
    if (!a || a.mode !== 'demo') throw new Error(SLOT + ": demo anim 없음");
    a._frozen = true;
    let g = 0;
    for (; g < 40; g++) if (window.parkDemoFrame(a) == null) break;   // 도중까지만
    return { frames: g, mode: a.mode };
  }, [11, SLOT]);
  const d1 = await shoot(page, `${OUT}/pv-${SLOT}-demo.png`);
  console.log('demo', JSON.stringify(demo), JSON.stringify(d1));

  // ── play 다리: harvest + fire. 시연을 끝내고 넘어간 뒤 오라클로 몇 박자 밀어
  //    불(fire)이 실제로 켜진 장면을 잡는다 — 이 마당의 반-모방 장치가 바로 그 불이다.
  await page.evaluate(() => {
    const G = window.__AA__;
    const a = G.parkAnim;
    for (let g = 0; g < 800; g++) if (window.parkDemoFrame(a) == null) break;
    window.finishParkTaskDemo();
    const b = G.parkAnim;
    if (b) { b._frozen = true; b.ceremony = null; b.awaitInput = false; }
  });
  const play = await page.evaluate((k) => {
    const G = window.__AA__, E = window.ENGINE, t = G.campaign.park.task, P = t.game.P;
    for (let i = 0; i < k && !P.over; i++) window.parkGameInput(E.parkOracleMove(P, t.persona));
    return { turns: P.turns, over: P.over, hearts: P.hearts };
  }, 6);
  const d2 = await shoot(page, `${OUT}/pv-${SLOT}-play.png`);
  console.log('play', JSON.stringify(play), JSON.stringify(d2));
} finally {
  await close();
}
