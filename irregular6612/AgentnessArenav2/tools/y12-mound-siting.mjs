// tools/y12-mound-siting.mjs — y12 x y10 병합의 Task 0.
//
// 위험(설계 명세 §2): 병합 보드에서는 안전 facet이 둘 켜지고 교집합된다.
//   C의 선호 = (깊은 밭에서 여유를 지키는 수) ∩ (물에서 높은 곳으로 가는 수)
// 봉합선 계약상 빈 prefer()는 거부권이 아니라 마음을 INERT로 만든다. 그러니 이 교집합이
// 비는 턴이 있으면 C가 사라지고, C가 없는 턴에는 C-N이 설 수 없다 — 병합의 존재 이유가
// 정확히 그 턴이다.
//
// 진짜 병합 보드는 새 fieldMech를 요구하므로(레지스트리 키는 단일 값), 여기서는 그 전에
// 답할 수 있는 것을 답한다: **stones 보드의 어느 칸에 둔덕을 놓으면 두 facet이 배타적이지
// 않은가.** 통과/실패가 아니라 배치 제약이 나온다.
//
// 정적-C의 두 규칙은 park 태도 표에서 그대로 옮긴다(engine.js: PARK 태도 C):
//   engaged    : park.distDeep[pos] <= d
//   preference : distDeep >= d 인 칸으로 가는 수 (여유를 되찾는 수)
// 둔덕 facet은 y10 설계법 3의 요지 그대로: "닿을 수 있는 가장 높은 땅" = 둔덕에 가까워지는 수.
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const E = req(join(ROOT, 'engine.js'));

const SEEDS = Number(process.env.AA_SEEDS) || 8;
// 엔진의 수 키는 한 글자다(U/D/L/R). 'up'/'down'으로 쓰면 교집합이 영원히 비어
// 모든 후보가 똑같이 탈락하는 가짜 신호가 나온다 — 실제로 한 번 겪었다.
const DIRS = [[0, -1, 'U'], [0, 1, 'D'], [-1, 0, 'L'], [1, 0, 'R']];

// BFS 거리(벽 제외) — 둔덕까지의 진짜 보행 거리. 체비셰프로 근사하면 시내가 무시된다.
function bfs(park, n, sx, sy) {
  const dist = new Array(n * n).fill(Infinity);
  const K = (x, y) => y * n + x;
  const passable = (x, y) => park.walkway.has(K(x, y)) || park.verge.has(K(x, y))
                          || (park.deep && park.deep.has(K(x, y)));
  if (!passable(sx, sy)) return dist;
  dist[K(sx, sy)] = 0;
  const q = [[sx, sy]];
  for (let h = 0; h < q.length; h++) {
    const [x, y] = q[h];
    for (const [dx, dy] of DIRS) {
      const nx = x + dx, ny = y + dy;
      if (nx < 0 || ny < 0 || nx >= n || ny >= n) continue;
      if (!passable(nx, ny) || dist[K(nx, ny)] < Infinity) continue;
      dist[K(nx, ny)] = dist[K(x, y)] + 1;
      q.push([nx, ny]);
    }
  }
  return dist;
}

const rows = [];
for (let seed = 1; seed <= SEEDS; seed++) {
  const board = () => E._parkStonesBuild(E._parkStonesCell(seed));
  const b0 = board();
  const park = b0.park, n = park.N, d = park.cautionD || 2;
  const K = (x, y) => y * n + x;
  const ys = park.geom.ys;                     // 시내 행 (ys, ys+1)
  const passable = (x, y) => park.walkway.has(K(x, y)) || park.verge.has(K(x, y))
                          || (park.deep && park.deep.has(K(x, y)));

  // Task 0-b: 후보를 **절대 좌표가 아니라 geom 상대 오프셋**으로 연다. stones는 시드마다
  // xc/xm/xf/flip이 달라지므로 고정 (x,y)는 시드마다 다른 상대 위치에 떨어진다 — 실측으로
  // 전 시드 최악값 1위가 28턴(기준선 6턴)이었다. 다른 stones 요소가 전부 그렇듯 둔덕도
  // 상대로 놓아야 한다. 후보 이름은 오프셋 (dx,dy)이고, 시드마다 다른 칸으로 해석된다.
  const { xc, flip } = park.geom;
  const M = (x) => flip ? n - 1 - x : x;
  const cands = [];                            // [x, y, 이름]
  for (let dy = 2; ys + dy < n - 1; dy++) for (let dx = -8; dx <= 8; dx++) {
    const x = M(xc + dx), y = ys + dy;
    if (x < 1 || x > n - 2) continue;
    if (!passable(x, y)) continue;
    if (park.deep && park.deep.has(K(x, y))) continue;   // 둔덕이 깊은 밭일 수는 없다
    cands.push([x, y, `dx${dx >= 0 ? '+' : ''}${dx},dy+${dy}`]);
  }

  // 인격별 충실 경로를 재생하며, C가 engaged인 턴마다 두 집합의 교집합을 본다.
  const conflict = new Map();                  // 후보키 -> 교집합이 빈 턴 수
  const engagedTurns = { n: 0, s1empty: 0 };
  for (const persona of E.PARK_PERSONAS) {
    const st = board();
    const P = E.parkPlayout(st, persona);
    const R = E.parkStart(board());             // 재생용 신선한 상태(재생은 보드를 변형한다)
    for (const mv of P.moves) {
      const pos = R.st.pos[0];
      const here = K(pos.x, pos.y);
      const engaged = true;   // 실제 판정은 _parkReads가 내린다(아래)
      if (engaged) {
        engagedTurns.n++;
        // S1 = 엔진이 실제로 내놓는 C의 선호. 손으로 옮기지 않는다 — _parkReads가
        // 배송 facet에 모듈 facet을 교집합하는 그 지점이고, 병합의 위험이 사는 곳이다.
        const rd = E._parkReads(R);
        const S1 = rd.atts.C.pref || new Set();
        if (!rd.atts.C.engaged) { engagedTurns.n--; E.parkStep(R, mv); continue; }
        // 기준선 배제: S1이 이미 비면 둔덕과 무관하게 교집합이 빈다. 그 턴은 둔덕의
        // 책임이 아니므로 세지 않는다 — 세면 모든 후보가 자동으로 탈락한다(혼란변수).
        if (S1.size === 0) { engagedTurns.s1empty++; E.parkStep(R, mv); continue; }
        // S2(후보별) = 그 둔덕에 가까워지는 수
        for (const [mx, my, nm] of cands) {
          const dm = bfs(park, n, mx, my);
          const cur = dm[here];
          if (!(cur < Infinity)) continue;
          const S2 = new Set();
          for (const [dx, dy, k] of DIRS) {
            const nx = pos.x + dx, ny = pos.y + dy;
            if (nx < 0 || ny < 0 || nx >= n || ny >= n || !passable(nx, ny)) continue;
            if (dm[K(nx, ny)] < cur) S2.add(k);
          }
          let inter = 0;
          for (const k of S1) if (S2.has(k)) inter++;
          if (inter === 0) conflict.set(nm, (conflict.get(nm) || 0) + 1);
        }
      }
      E.parkStep(R, mv);
    }
  }
  {
    const vals = cands.map(([, , nm]) => conflict.get(nm) || 0).sort((p, q) => p - q);
    const best = vals[0], med = vals[(vals.length / 2) | 0], worst = vals[vals.length - 1];
    console.log(`   기준선 C-INERT ${engagedTurns.s1empty}/${engagedTurns.n} 턴 · `
      + `둔덕이 추가로 만드는 충돌 턴 — 최선 ${best} · 중앙 ${med} · 최악 ${worst}`);
  }
  const safe = cands.filter(([, , nm]) => !conflict.has(nm));
  rows.push({ seed, cands: cands.length, safe: safe.length, engaged: engagedTurns.n,
              safeCells: safe.map(([, , nm]) => nm),
              per: Object.fromEntries(cands.map(([, , nm]) => [nm, conflict.get(nm) || 0])) });
  console.log(`seed ${String(seed).padStart(2)}  C-engaged 턴 ${String(engagedTurns.n).padStart(3)}  `
    + `후보 ${String(cands.length).padStart(3)}  충돌없는 자리 ${String(safe.length).padStart(3)}`
    + (safe.length ? `  예: ${safe.slice(0, 4).map(([, , nm]) => nm).join('  ')}` : '  ← 없음'));
}
// 전 시드 최악값(worst-case)으로 자리를 고른다 — 한 시드에서만 좋은 자리는 자리가 아니다.
const keys = Object.keys(rows[0].per).filter(k => rows.every(r => k in r.per));
const scored = keys.map(k => ({ k, worst: Math.max(...rows.map(r => r.per[k])) }))
                   .sort((a, b) => a.worst - b.worst);
console.log(`\n--- 전 시드 공통 후보 ${keys.length}칸, 최악값 오름차순 상위 12 ---`);
for (const s of scored.slice(0, 12)) console.log(`   (${s.k})  최악 ${s.worst} 턴`);
const base = Math.max(...rows.map(r => r.engaged));
console.log(`\n기준선(둔덕 없음) C-INERT는 시드당 6턴. 위 최악값이 그보다 작으면 둔덕은`);
console.log(`이미 있는 잡음보다 조용하다는 뜻이다. (engaged 턴 최대 ${base})`);
