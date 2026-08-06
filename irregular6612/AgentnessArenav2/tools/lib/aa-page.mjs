// tools/lib/aa-page.mjs — 프로브들이 공유하는 아레나 부팅 헬퍼.
//
// file://로는 페이지가 안 열리고, http라도 page.goto의 기본 waitUntil:'load'는 engine.js
// 1.5MB 때문에 타임아웃한다 — 'commit' + waitForFunction 조합만 동작한다
// (memory: agentness-arena-capture-recipe §8).
//
// BACKGROUND/도구 전용. 테스트 스위트에 합류시키지 말 것 (tools/preview-sweep.mjs 머리말의 같은 규칙).
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { dirname, join, normalize } from 'node:path';
import { chromium } from 'playwright';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css',
               '.json': 'application/json', '.png': 'image/png' };

// freezeNow: Date.now를 상수로 고정한 채 페이지를 띄운다.
// 프로브는 반드시 이걸 켠다. 이유가 두 가지다:
//   ① _pulseGlow()가 Date.now%1100 기반이라, 안 얼리면 호흡만으로 픽셀 델타가 생긴다.
//   ② 핸드오프 세리머니(G.parkAnim.ceremony = Date.now())가 실시간으로 찍힌 뒤 렌더에서만
//      시간을 얼리면 age가 음수가 되고, drawParkScene의 assemble veil이
//      alpha = 0.62*pow(1 - age/700, 1.35) 로 1을 넘겨 보드를 통째로 덮는다 — 두 프레임이
//      똑같이 캄캄해져 Δ0이 나온다. 2026-07-31 첫 실행에서 실제로 이 함정에 빠져
//      bomb을 "시계 무표시"로 오독했다. 로드 시점부터 얼리면 ceremony도 같은 상수라 age=0이다.
export async function bootArena({ port = 0, freezeNow = null, replay = false } = {}) {
  const server = createServer(async (req, res) => {
    const rel = normalize(decodeURIComponent(req.url.split('?')[0])).replace(/^(\.\.[/\\])+/, '');
    const path = join(ROOT, rel === '/' ? 'index.html' : rel);
    try {
      const buf = await readFile(path);
      const ext = path.slice(path.lastIndexOf('.'));
      res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream' });
      res.end(buf);
    } catch { res.writeHead(404); res.end('nope'); }
  });
  await new Promise(r => server.listen(port, '127.0.0.1', r));
  const url = `http://127.0.0.1:${server.address().port}/index.html`;

  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  // 기본 30초로는 부족하다: engine.js 1.5MB + campaign.js 0.4MB + app.js 0.7MB를 파싱한다.
  // waitForFunction의 세 번째 인자가 옵션이므로(둘째는 arg) 여기서 기본값으로 올려 둔다.
  page.setDefaultTimeout(120000);
  // 캡처 훅은 app.js 로드 전에 세팅돼야 드라이버가 window에 오른다 (app.js:11179).
  await page.addInitScript(() => { window.__PARK_CAPTURE__ = true; });
  // 미니 시연 창(2026-08-04)은 캡처에서 기본 끔이다. 도감 카드는 정지 화면이라 애니메이션 창이
  // 의미가 없고, 켜고 찍으면 tutorial/ 의 플레이 카드가 전부 바뀐다. AA_REPLAY=1 로 켠다.
  if (!replay) await page.addInitScript(() => { window.__PARK_REPLAY__ = false; });
  if (freezeNow != null) await page.addInitScript((t) => { Date.now = () => t; }, freezeNow);
  await page.goto(url, { waitUntil: 'commit', timeout: 120000 });
  await page.waitForFunction(() => window.__AA__ && window.parkHubSelect);

  return { server, browser, page, close: async () => { await browser.close(); server.close(); } };
}

// driveToPlay: 슬롯 하나를 시연 끝까지 프레임 전진시키고 플레이 다리로 넘긴다.
// 두 애니메이션 모두 _frozen을 세워 타이머 체인을 끊는다 (캡처 레시피 §2).
export async function driveToPlay(page, slotId, seed = 42) {
  return page.evaluate(([id, sd]) => {
    const G = window.__AA__, C = window.CAMPAIGN;
    G.campaign = C.createRun({ ...C.LIVE_OPTS, seed: sd });
    window.parkHubEnter();
    window.parkHubSelect(id);
    const a = G.parkAnim;
    if (!a || a.mode !== 'demo') throw new Error(`${id}: no demo anim`);
    a._frozen = true;
    for (let g = 0; g < 800; g++) if (window.parkDemoFrame(a) == null) break;
    window.finishParkTaskDemo();
    const b = window.__AA__.parkAnim;
    if (b) {
      b._frozen = true;
      // 핸드오프 세리머니를 끈다: assemble veil / 하트 fly-in / your-turn 셰브런은 시간
      // 의존 오버레이라 프레임 비교에 잡음을 넣는다. 판정할 것은 판이지 입장 연출이 아니다.
      b.ceremony = null;
      b.awaitInput = false;
    }
    return { turns: G.campaign.park.task.game.P.turns };
  }, [slotId, seed]);
}

// stepOracle: 오라클로 n턴 진행. 시계가 켜지는 상태까지 몰고 갈 때 쓴다.
export async function stepOracle(page, n) {
  return page.evaluate((k) => {
    const G = window.__AA__, E = window.ENGINE, t = G.campaign.park.task, P = t.game.P;
    for (let i = 0; i < k && !P.over; i++) window.parkGameInput(E.parkOracleMove(P, t.persona));
    return { turns: P.turns, over: P.over };
  }, n);
}

// captureDecisionFrame(page, path) — 결정 프레임 한 장.
// #board(540x540) + #hud(240x540)를 나란히 붙인 780x540. 하트·목표 게이지가 hud에 있으므로
// board만 찍으면 관측자가 자기 하트를 원리상 못 본다
// (설계 2026-07-30 §1 F1). 사람이 화면에서 보는 것과 같아야 공정성 불변식이 선다.
export async function captureDecisionFrame(page, path) {
  await page.evaluate(() => {
    let host = document.getElementById('__frame__');
    if (!host) {
      host = document.createElement('div'); host.id = '__frame__';
      host.style.cssText = 'position:fixed;left:0;top:0;z-index:99999;background:#0b0d10';
      document.body.appendChild(host);
    }
    host.innerHTML = '';
    const c = document.createElement('canvas'); c.width = 780; c.height = 540; host.appendChild(c);
    const x = c.getContext('2d');
    x.drawImage(document.getElementById('board'), 0, 0);
    x.drawImage(document.getElementById('hud'), 540, 0);
  });
  await page.locator('#__frame__ canvas').screenshot({ path });
  await page.evaluate(() => { const h = document.getElementById('__frame__'); if (h) h.remove(); });
}
