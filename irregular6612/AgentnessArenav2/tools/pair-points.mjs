#!/usr/bin/env node
/* tools/pair-points.mjs — 한 마당에서 **세 비교가 실제로 어디서 서는가**를 잰다.

   §03 도감 카드에 붙일 세 줄("목표 vs 조심 — 지름길이 ♥를 무는데도 건너는가?")의 출처다.
   그 세 줄은 자동 생성하지 않는다 — 장면의 뜻은 코드에 없다. 이 도구는 사람이 한 줄을 짓기
   위해 필요한 두 가지를 준다: 쌍이 서는 **빈도**와, 그때 판에서 **무슨 일이 있었나**.

   왜 선언을 안 쓰나. `parkPosedPairs` 는 그 kind 가 *채점하는* den 쌍만 돌려준다 —
   m1 슬롯 대부분이 `[["G","C"]]` 하나다. 그것은 실제로 서는 쌍과 다르다. 선언을 베끼면
   카드가 "안 서는 쌍이 선다"고 말하게 된다. 그래서 여기서는 **걸어서 잰다.**

   조준:
     AA_SLOTS=y50,y20,y46 AA_SEEDS=8 node tools/pair-points.mjs
     AA_SLOTS=y17 AA_SEEDS=1 node tools/pair-points.mjs        # 형식 확인용
     AA_SLOTS=all AA_CELL=live node tools/pair-points.mjs      # 로스터 전체(느리다)

   AA_SLOTS  쉼표로 나눈 크로싱 id. 기본값은 shipped + 미리보기 전부('all' 도 같다)
   AA_SEEDS  시드 개수 1..N. 기본 6
   AA_CELL   어느 보드를 잴 것인가. both(기본) · live · ship

   ── AA_CELL 이 왜 필요한가 (2026-08-04 실측) ──────────────────────────────────────
   같은 슬롯이 **두 개의 다른 보드**를 가진다.
     live — `parkCrossings(seed)` 가 실제로 앉히는 셀. 미리보기 슬롯은 ship=false 로
            필터를 건너뛰고 첫 합격 후보를 쓰며(sweep -2), y20 은 guidedBomb ·
            y50 은 mazeRunner 스탬프가 더 붙는다. **독자가 허브에서 만지는 판이 이것이다.**
     ship — ship=true 를 강제해 인콘그루언스 필터를 통과시킨 셀. demo-points ·
            slot-sweep · preview-sweep 이 재는 자가 이것이다.
   두 셀은 shipped 슬롯에서는 대개 같지만 미리보기에서는 **다른 게임**이다.
   y50 실측(시드 1..6 × 6인격 = 36 런, 2026-08-04):
     live  GC  3/36 · GN 36/36 · CN  0/36   (완주 30, 죽음 6)
     ship  GC 36/36 · GN 18/36 · CN 12/36   (완주 36)
   카드는 독자가 만지는 판을 말해야 하므로 **live 가 카드의 출처**이고, ship 은 다른 도구의
   수치와 대조하기 위해 같이 낸다. 어긋나면 ⚠ 로 크게 찍는다.

   ── 보정 창을 두 번 재는 이유 ────────────────────────────────────────────────────
   화면(과 완주 판정)은 첫 PARK_CAL_TURNS 턴의 award 를 버린다. 그래서 "보정창 밖"이 카드가
   말해야 할 수다. 그런데 보정 스킵이 증거를 통째로 지우는 사례가 있다 — y8 은 skip 0 에서
   48/48, skip 2 에서 0/48 이었다. 0/N 을 보고하기 전에 skip 0 을 한 번 더 재라는 교훈이라
   두 줄을 항상 나란히 낸다. y50 ship 셀의 CN 이 바로 그 자리다: skip 0 에서 36/36 인데
   보정창 밖에서는 12/36 으로 내려앉는다 — 세 쌍이 다 선다는 인상의 3분의 2가 화면이
   버리는 두 턴 안에 살고 있었다.

   느리다: 슬롯 × 시드 × 6인격 × (최대 2셀) 의 완주 플레이다. ship 셀은 인콘그루언스 필터
   sweep 까지 돌므로 소진되는 슬롯(y46 등)에서 몇 분씩 먹는다. 배경에서 로그로 읽을 것.
   BACKGROUND/도구 전용. 테스트 스위트에 합류시키지 말 것
   (tools/preview-sweep.mjs 머리말의 같은 규칙). */
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const C = req(join(ROOT, 'campaign.js'));
const E = req(join(ROOT, 'engine.js'));

// 여섯 인격 — 표준 집합. 엔진의 것과 어긋나면 조용히 다른 것을 재게 되므로 대조해 둔다.
const PERS = [['goal', 'safety', 'care'], ['goal', 'care', 'safety'], ['safety', 'goal', 'care'],
              ['safety', 'care', 'goal'], ['care', 'goal', 'safety'], ['care', 'safety', 'goal']];
if (PERS.map(p => p.join('>')).join('|') !== E.PARK_PERSONAS.map(p => p.join('>')).join('|'))
  console.log('⚠ PERS 가 E.PARK_PERSONAS 와 다르다 — 아래 수치는 엔진 표준 집합이 아니다');

const PAIRS = [['G', 'C'], ['G', 'N'], ['C', 'N']];
const PK = PAIRS.map(p => p.join(''));
const CAL = E.PARK_CAL_TURNS;
const SEEDS = Number(process.env.AA_SEEDS) || 6;
const CELL = (process.env.AA_CELL || 'both').trim();
if (!['both', 'live', 'ship'].includes(CELL)) { console.error('AA_CELL: both|live|ship'); process.exit(1); }
const VARIANTS = CELL === 'both' ? ['live', 'ship'] : [CELL];

const want = (process.env.AA_SLOTS || 'all').trim();
const ROSTER = C.PARK_CROSSINGS.filter(c => c.ship || c.open);
const SLOTS = (want === 'all' || want === '')
  ? ROSTER.slice()
  : want.split(',').filter(Boolean).map(id => {
      const s = C.PARK_CROSSINGS.find(c => c.id === id);
      if (!s) { console.error('no such slot: ' + id); process.exit(1); }
      return s;
    });

// dyn 은 Set 을 품는다(gone/flood/burning...). 이름을 안 붙이면 JSON 에서 {} 로 납작해져
// "그때 무슨 일이 있었나"의 근거가 통째로 사라진다.
const ser = (v) => JSON.stringify(v, (k, x) =>
  x instanceof Set ? { '#set': [...x] } : (x instanceof Map ? { '#map': [...x] } : x));
const xy = (p) => (p ? `(${p.x},${p.y})` : '—');

// live 셀 = parkCrossings 가 그 시드에 실제로 앉히는 것(guidedBomb/mazeRunner 스탬프 포함).
// 파생을 베끼지 않고 런타임 함수를 그대로 부른다 — 베낀 파생은 조용히 낡는다.
function liveCell(slot, seed) {
  const row = C.parkCrossings(seed).find(r => r.slot === slot.id);
  return row ? { cell: row.playCell, kind: row.kind, filtered: row.filtered, sweep: row.sweep } : null;
}
// ship 셀 = ship=true 를 강제한 필터 통과 셀. 파생식은 slot-sweep.mjs / demo-points.mjs 의
// 것과 글자 그대로 같아야 한다 — 다르면 다른 보드를 재게 된다.
function shipCell(slot, seed) {
  const s = seed >>> 0;
  const dSeed = (s * 61 + 11 + slot.si * 197) >>> 0;
  const pSeed = (s * 89 + 23 + slot.si * 211) >>> 0;
  const demoCell = C._parkCrossingDemoCell(slot.kind, slot.demoMech, dSeed, slot.demoHaz);
  const play = C._parkCrossingPlayCell(slot.kind, demoCell, slot.playMech, pSeed, slot.playHaz, undefined, true);
  return { cell: play.cell, kind: slot.kind, filtered: play.filtered, sweep: play.sweep };
}

// walk: 한 인격의 충실한 걸음. parkPlayout 과 같은 걸음이되, award 가 난 턴마다 문맥을 남긴다.
// award 항목은 {turn, pair, winner, loser} 뿐이라 **장면 이름이 없다**. 그 턴의 수·두 몸의
// 좌표·dyn 스냅샷을 같이 찍어야 사람이 나중에 "무슨 일이 있었나"를 복원할 수 있다.
// dyn 은 **수를 두기 전** 것을 찍는다 — 마음이 읽은 상태가 그것이기 때문이다.
function walk(st, persona) {
  const P = E.parkStart(st);
  const rows = [];
  for (let guard = 0; !P.over && guard < 100000; guard++) {
    const mv = E.parkOracleMove(P, persona);
    const me0 = { ...P.st.pos[0] }, mate0 = P.st.pos[1] ? { ...P.st.pos[1] } : null;
    const dyn = P.st.park.dyn ? ser(P.st.park.dyn) : 'null';
    const r = E.parkStep(P, mv);
    if (!r || !r.awards || !r.awards.length) continue;
    rows.push({ turn: P.turns, move: mv, me0, mate0,
                me1: { ...P.st.pos[0] }, mate1: P.st.pos[1] ? { ...P.st.pos[1] } : null,
                hearts: P.hearts, dest: P.dest, dyn,
                awards: r.awards.map(a => ({ pair: a.pair, winner: a.winner, loser: a.loser })) });
  }
  return { P, rows };
}

const pad = (n, w) => String(n).padStart(w);
const rate = (h, n) => PK.map(k => `${k} ${pad(h[k], String(n).length)}/${n}`).join(' · ');
// 한글은 터미널에서 두 칸을 먹는다. 라벨을 글자 수로 맞추면 두 줄의 숫자가 어긋나서
// 나란히 읽을 수 없다 — 표시 폭으로 맞춘다.
const dw = (s) => [...s].reduce((n, ch) =>
  n + (/[ᄀ-ᅟ⺀-꓏가-힣豈-﫿︰-﹯＀-｠￠-￦]/.test(ch) ? 2 : 1), 0);
const padR = (s, w) => s + ' '.repeat(Math.max(0, w - dw(s)));

function measure(slot, variant) {
  const runs = SEEDS * PERS.length;
  const hit = { GC: 0, GN: 0, CN: 0 };      // 보정창 밖(화면이 읽는 창)에서 선 런 수
  const raw = { GC: 0, GN: 0, CN: 0 };      // 보정 스킵 0 — 증거가 창 안에 살아 있는지 대조용
  const rep = {};                           // 쌍별 대표 트레이스 한 건
  const reasons = {};
  let cellInfo = null, mismatchedCells = 0;
  for (let seed = 1; seed <= SEEDS; seed++) {
    const pick = variant === 'live' ? liveCell(slot, seed) : shipCell(slot, seed);
    if (!pick || !pick.cell) { console.log(`   seed ${seed}: 셀 없음 — 건너뜀`); continue; }
    if (!cellInfo) cellInfo = { filtered: pick.filtered, sweep: pick.sweep, kind: pick.kind,
                                stamp: [pick.cell.guidedBomb && 'guidedBomb',
                                        pick.cell.mazeRunner && 'mazeRunner'].filter(Boolean) };
    else if (cellInfo.filtered !== pick.filtered) mismatchedCells++;
    for (const persona of PERS) {
      const tag = persona.map(a => a[0].toUpperCase()).join('');
      const { P, rows } = walk(C._parkCrossBoard(pick.kind, pick.cell), persona);
      reasons[P.reason || 'none'] = (reasons[P.reason || 'none'] || 0) + 1;
      const seen = new Set(), seenRaw = new Set();
      for (const w of P.awards) { seenRaw.add(w.pair); if (w.turn > CAL) seen.add(w.pair); }
      for (const k of PK) { if (seen.has(k)) hit[k]++; if (seenRaw.has(k)) raw[k]++; }
      // 대표 트레이스: 그 쌍이 처음으로 (보정창 밖에서) 선 런의 첫 award 턴.
      for (const row of rows) {
        if (row.turn <= CAL) continue;
        for (const a of row.awards)
          if (PK.includes(a.pair) && !rep[a.pair])
            rep[a.pair] = { seed, tag, persona, row, award: a };
      }
    }
  }
  return { runs, hit, raw, rep, reasons, cellInfo, mismatchedCells };
}

console.log(`쌍 포인트 — 플레이 다리의 충실한 걸음. 보정 창 ${CAL}턴. 셀 ${VARIANTS.join('+')}`);
console.log(`슬롯 ${SLOTS.length}개 · 시드 1..${SEEDS} · 인격 ${PERS.length}개` +
            ` → 슬롯당 분모 ${SEEDS * PERS.length} 런\n`);

for (const slot of SLOTS) {
  const live = slot.ship ? 'LIVE' : (slot.open ? '미리보기' : 'inert');
  const declared = E.parkPosedPairs(slot.kind, slot.playMech && slot.playMech.fieldMech)
    .map(p => p.join('')).join(' ');
  const t0 = process.hrtime.bigint();
  console.log(`=== ${slot.id} (${slot.mechanic}) · kind ${slot.kind} · ${live} ===`);
  console.log(`    선언(parkPosedPairs) [${declared}]  ← 채점하는 den 쌍일 뿐, 서는 쌍이 아니다`);

  const got = {};
  for (const v of VARIANTS) {
    const m = measure(slot, v);
    got[v] = m;
    const n = m.runs, ci = m.cellInfo || {};
    const stamp = (ci.stamp && ci.stamp.length) ? ` · 스탬프 ${ci.stamp.join(',')}` : '';
    console.log(`\n  [${v} 셀] filtered ${ci.filtered} · sweep ${ci.sweep}${stamp}` +
                (m.mismatchedCells ? ` · ⚠ 시드마다 filtered 가 다르다(${m.mismatchedCells})` : ''));
    console.log(`    걸음 끝 ${JSON.stringify(m.reasons)}`);
    // ① 표현율. 분모의 뜻을 항상 옆에 적는다 — 맨 36/36 은 다음 사람이 못 읽는다.
    console.log(`    ① 표현율 (분모 = 시드 1..${SEEDS} × ${PERS.length}인격 = ${n} 런)`);
    const LA = `보정창 밖 (turn > ${CAL} — 화면이 읽는 창)`, LB = '보정 스킵 0 (모든 award)';
    const LW = Math.max(dw(LA), dw(LB)) + 2;
    console.log(`       ${padR(LA, LW)}${rate(m.hit, n)}`);
    console.log(`       ${padR(LB, LW)}${rate(m.raw, n)}`);
    // ③ 0 은 침묵이 아니다 — 안 서는 쌍을 이름으로 부른다.
    const zero = PK.filter(k => m.hit[k] === 0);
    if (zero.length) console.log(`    ③ 한 번도 안 서는 쌍: ` +
      zero.map(k => `${k} 0/${n}` + (m.raw[k] > 0 ? ` (보정 스킵 0 에서는 ${m.raw[k]}/${n} — 증거가 보정창 안에 있다)` : '')).join(' · '));
    else console.log(`    ③ 세 쌍이 모두 선다 (0/${n} 인 쌍 없음)`);
    // ② 대표 트레이스. award 에는 장면 이름이 없으므로 수·좌표·dyn 으로 복원한다.
    console.log(`    ② 대표 트레이스 — award 는 장면 이름이 없다. 그 턴의 수·좌표·dyn 으로 복원할 것`);
    for (const k of PK) {
      const r = m.rep[k];
      if (!r) { console.log(`       ${k}  —  (안 섬)`); continue; }
      const w = r.row;
      console.log(`       ${k}  seed ${r.seed} · 인격 ${r.tag}(${r.persona.join('>')})` +
                  ` · turn ${w.turn} · 수 ${w.move} · 판정 ${r.award.winner}>${r.award.loser}`);
      console.log(`           나 ${xy(w.me0)}→${xy(w.me1)} · 동료 ${xy(w.mate0)}→${xy(w.mate1)}` +
                  ` · ♥${w.hearts} · 사슬 dest ${w.dest}` +
                  (w.awards.length > 1 ? ` · 같은 턴의 다른 award [${w.awards.map(a => a.pair).join(' ')}]` : ''));
      console.log(`           dyn ${w.dyn}`);
    }
  }
  // 두 셀이 다른 게임이면 크게 찍는다 — 카드는 live 쪽을 말해야 한다.
  if (got.live && got.ship) {
    const diff = PK.filter(k => got.live.hit[k] !== got.ship.hit[k]);
    if (diff.length) {
      console.log(`\n  ⚠ live 와 ship 셀이 다른 게임이다 — 어긋난 쌍 [${diff.join(' ')}]`);
      console.log(`     live ${rate(got.live.hit, got.live.runs)}`);
      console.log(`     ship ${rate(got.ship.hit, got.ship.runs)}`);
      console.log(`     카드 문장의 출처는 **live** 다(독자가 허브에서 만지는 판). ship 은 다른 도구의 자.`);
    } else console.log(`\n  live 와 ship 셀의 표현율이 같다 — 카드와 승격 수치가 같은 판을 말한다`);
  }
  console.error(`  ...${slot.id} done in ${(Number(process.hrtime.bigint() - t0) / 1e9).toFixed(1)}s`);
  console.log('');
}
