#!/usr/bin/env node
/* tools/oracle-invariance.mjs — 표시 변경이 규칙을 건드리지 않았음을 증명한다.

   두 층을 각각 잰다.

   1) APP 층 (기본) — 브라우저에서 window.parkGameInput을 통해 오라클 수를 두는 리플레이.
      이쪽이 진짜 증인이다. 표시 코드가 게임에 새는 경로(큐 계산이 상태를 만지거나,
      잔광 판정이 하트를 읽다가 쓰거나)는 여기서만 잡힌다.

   2) ENGINE 층 (--engine) — engine.js + campaign.js만 부르는 오라클 궤적.
      가독성 작업은 app.js에만 있으므로 자명하게 같고, 자명한 만큼 약한 증인이다.
      게다가 느리다(runParkCrossing 실측 ≈ 시드당 십수 초). 규칙 파일이 정말 안 바뀌었는지는
      `git diff --stat <SHA>..HEAD -- engine.js campaign.js`가 더 빠르고 더 강하게 증명한다.
      이 층은 규칙 파일을 실제로 손대는 후속 작업에서만 켜라.

     node tools/oracle-invariance.mjs             # APP 층
     node tools/oracle-invariance.mjs --engine    # ENGINE 층만 (느림)
     AA_SEEDS=4 node tools/oracle-invariance.mjs  # 시드 수 조절

   쓰는 법: 변경 전 커밋의 워크트리에서 한 번, 현재에서 한 번 돌려 diff 한다.
     git worktree add /tmp/aa-before <SHA>
     cp tools/oracle-invariance.mjs tools/lib/aa-page.mjs /tmp/aa-before/tools/   # lib은 mkdir 먼저
     (cd /tmp/aa-before && node tools/oracle-invariance.mjs) > /tmp/inv-before.txt
     node tools/oracle-invariance.mjs > /tmp/inv-after.txt
     diff /tmp/inv-before.txt /tmp/inv-after.txt
*/
import { createRequire } from 'node:module';
import { createHash } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const C = req(join(ROOT, 'campaign.js'));
const E = req(join(ROOT, 'engine.js'));

// 라이브 15 + 이번 작업이 손댄 미리보기들.
const SLOTS = ['y3', 'y8', 'y16', 'y17', 'y20', 'y22', 'y26', 'y46', 'y53', 'y52',
               'y12', 'y23', 'y25', 'y33', 'y50'];
const SEEDS = Number(process.env.AA_SEEDS) || 3;

if (process.argv.includes('--engine')) {
  console.log(`=== ENGINE 층 (engine.js + campaign.js), 시드 1..${SEEDS} ===`);
  for (const id of SLOTS) {
    const h = createHash('sha256');
    for (let seed = 1; seed <= SEEDS; seed++) {
      const run = C.createRun({ ...C.LIVE_OPTS, seed }); // LIVE_OPTS가 parkMode를 켜고 run.park를 만든다
      const task = C.runParkCrossing(run, 'cx:' + id);   // 둘째 인자는 타일이 아니라 'cx:yNN' 문자열
      if (!task) { h.update(`${id}:${seed}:unseated\n`); continue; }
      const P = task.game.P, moves = [];
      for (let i = 0; i < 400 && !P.over; i++) {
        const mv = E.parkOracleMove(P, task.persona);
        moves.push(mv);
        E.parkStep(P, mv);
      }
      h.update(`${id}:${seed}:${moves.join('')}:${P.reason}:${P.hearts}:${P.turns}\n`);
    }
    console.log(`${id.padEnd(5)} ${h.digest('hex')}`);
  }
  process.exit(0);
}

// --- APP 층: 같은 수를 브라우저의 표시 경로(window.parkGameInput)로 둔다.
const { bootArena, driveToPlay } = await import('./lib/aa-page.mjs');
console.log(`=== APP 층 (브라우저 parkGameInput 경유), 시드 1..${SEEDS} ===`);
const arena = await bootArena({ freezeNow: 1750000000000 });
try {
  for (const id of SLOTS) {
    const h = createHash('sha256');
    for (let seed = 1; seed <= SEEDS; seed++) {
      let line;
      try {
        await driveToPlay(arena.page, 'cx:' + id, seed);
        line = await arena.page.evaluate(() => {
          const G = window.__AA__, E = window.ENGINE, t = G.campaign.park.task, P = t.game.P;
          const moves = [];
          for (let i = 0; i < 400 && !P.over; i++) {
            const mv = E.parkOracleMove(P, t.persona);
            moves.push(mv);
            window.parkGameInput(mv);
          }
          return `${moves.join('')}:${P.reason}:${P.hearts}:${P.turns}`;
        });
      } catch (e) { line = 'unseated'; }
      h.update(`${id}:${seed}:${line}\n`);
    }
    console.log(`${id.padEnd(5)} ${h.digest('hex')}`);
  }
} finally { await arena.close(); }
