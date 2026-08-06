#!/usr/bin/env node
/* tools/y50-flare-sites.mjs — 조명탄이 값을 붙일 수 있는 자리의 상한을 센다.
   황소가 **동료를** 겨누는 박자에만 발사가 뜻을 가진다(나를 이미 겨누는 중이면 no-op).
   live 셀과 ship 셀을 둘 다 낸다 — 사람이 만지는 판은 live 다.
     node tools/y50-flare-sites.mjs
     AA_SEEDS=8 node tools/y50-flare-sites.mjs
   배경 전용. 이 수는 어떤 승격 바에도 안 들어간다 — 전제 조건 확인이다.

   2026-08-04 정정 (리뷰): parkCrossings()가 y50 셀을 seat 할 때
   `{ ...play.cell, mazeRunner: true }`(campaign.js:4124)를 **무조건** 찍는다.
   앱이 실제로 태우는 판은 언제나 이 러너 판이다. 그런데 러너 판의 tick
   (engine.js:20429 `_parkAlleyBuild`의 `runner` 분기 → `_parkAlleyRunnerTick`,
   그 aim 대입은 engine.js:20918 `B.aim = { dirIdx, lane, fuse }`)은
   `targetWho` 필드를 아예 안 만든다. `targetWho`가 있는 쪽(engine.js:21356
   `B.aim = { lane, dirIdx, targetWho, fuse }`)은 러너가 아닌 옛 tick이다 —
   `_parkCrossingPlayCell`을 직접 불러 만든, mazeRunner 스탬프가 없는 셀만 그
   경로를 탄다. 이전 버전의 `cellFor()`가 바로 그 스탬프 없는 셀을 만들어서
   `aim.targetWho === 'mate'`를 48번 봤다 — 앱이 절대 태우지 않는 판을 잰
   것이다. 이 버전은 parkCrossings()와 동일한 스탬프를 양쪽 스캔(live·ship)
   모두에 적용해서 실제로 seat 되는 판을 잰다.

   그래서 `targetWho`만으로는 러너 판의 "겨눔"을 하나도 못 읽는다. 게이트
   자체가 읽는 필드는 여전히 `aim.targetWho`(아래 `aimMate`)이지만, 헤더가
   말하는 기하 — "황소가 동료를 겨누는 박자" — 는 `aim.lane`이 동료 칸을
   지나는지로 러너 판에서도 살아남는다(아래 `aimLaneMate`). 둘 다 낸다.

   Task 1.A1의 픽스처(`E._parkAlleyBuild(E._parkAlleyCell(seed))`)도 같은
   사각지대를 진다 — `_parkAlleyCell`은 `mazeRunner`를 안 찍으므로 그 위에서
   초록이 나와도 실제 seat 되는 판에 대해서는 아무것도 증명하지 않는다.

   2026-08-04 2차 정정 (재리뷰): 셋째 신호가 있었다. `engine.js:20832-20833`
   — 러너 tick 안에서 `ent.aim`과는 별개로, `ent` 자신(엔티티 최상위, `.aim`의
   형제)이 `targetWho`를 들고 있다: `const target = _parkAlleyRunnerTarget(P);
   if (target) { D.targetWho = target.who; B.targetWho = target.who; }`.
   이 필드는 `engine.js:20537`에서 `ent.targetWho: null`로 초기화되고, 거의 매
   비수면 박자마다 갱신된다(텔레그래프 없음, 화면에 안 그려짐) — `aim.targetWho`
   (텔레그래프된 확정 사거리, 이 tick 경로에선 필드 자체가 없음)와는 다른
   개념이다. 셋을 한 표에: `aim.targetWho==='mate'`(게이트 술어, 이 경로에서
   키 자체가 없음) / `aim.lane`이 동료 칸을 지남(텔레그래프된 사거리 기하) /
   `ent.targetWho==='mate'`(매 tick 갱신되는 사냥감 선호, 텔레그래프 없음).
   셋 다 낸다 — 그리고 raw JSON만 보고도 "그 필드가 이 경로엔 아예 없다"와
   "있는데 한 번도 'mate'가 아니다"를 구별할 수 있게 aimStates /
   aimHasTargetWhoKey 를 함께 낸다. */
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const C = req(join(ROOT, 'campaign.js'));
const E = req(join(ROOT, 'engine.js'));

const SEEDS = Number(process.env.AA_SEEDS) || 8;
const PERSONAS = E.PARK_PERSONAS.length;         // hardcode 아님 — 소스에서 읽는다
const SKIP = E.PARK_CAL_TURNS;                   // hardcode 아님 — PARK_CAL_TURNS 자체
const slot = C.PARK_CROSSINGS.find(c => c.id === 'y50');
if (!slot) { console.error('y50 슬롯이 없다 — 로스터가 움직였다'); process.exit(2); }

// 셀은 시드마다 다르다. 시드 하나로 만든 셀을 여러 시드에 재사용하면 안 된다.
function cellFor(seed, filtered) {
  const s = seed >>> 0;
  const dSeed = (s * 61 + 11 + slot.si * 197) >>> 0;
  const pSeed = (s * 89 + 23 + slot.si * 211) >>> 0;
  const demo = C._parkCrossingDemoCell(slot.kind, slot.demoMech, dSeed, slot.demoHaz);
  const play = C._parkCrossingPlayCell(slot.kind, demo, slot.playMech, pSeed, slot.playHaz, undefined, filtered);
  // campaign.js:4124의 스탬프를 그대로 재현한다 — parkCrossings()가 y50에 거는 조건은
  // `cx.id === 'y50'` 하나뿐이고(ship/filtered와 무관하게 무조건), 그 밖의 조건은 없다.
  if (play && play.cell) play.cell = { ...play.cell, mazeRunner: true };
  return play;
}

// 정합성 자가점검: parkCrossings(seed)가 실제로 태우는 y50 셀과, 위 cellFor(seed,false)가
// 만든 셀이 seed·mazeRunner에서 일치하는지 seed=1에서 한 번 확인한다. y50의 로스터 행은
// `ship:false`라 parkCrossings()는 항상 필터링 안 된(filtered=false) 셀을 태운다 — 그러므로
// live(=filtered:false) 줄만 이 대조 대상이다. 어긋나면 조용히 넘어가지 않고 표준에러로 소리친다
// (게이트는 아니다 — exit 하지 않는다. 배경 전용 도구가 스스로를 죽이면 안 된다).
(function selfCheck() {
  const seated = C.parkCrossings(1).find(row => row.slot === 'y50');
  const mine = cellFor(1, false);
  const ok = seated && mine && seated.cell && mine.cell
    && seated.cell.seed === mine.cell.seed
    && seated.cell.mazeRunner === true && mine.cell.mazeRunner === true;
  if (!ok) {
    console.error('!! 자가점검 실패 — cellFor(1,false)가 parkCrossings(1)의 y50 셀과 어긋난다.');
    console.error('   seated:', JSON.stringify(seated && seated.cell));
    console.error('   mine  :', JSON.stringify(mine && mine.cell));
  }
})();

function scan(filtered, label) {
  const t = {
    runs: 0, states: 0,
    aimMate: 0, aimMe: 0, stayOnAimMate: 0,           // gate's own predicate: aim.targetWho
    aimLaneMate: 0,                                    // geometry: companion's cell is in aim.lane
    entTargetWhoMate: 0, entTargetWhoMe: 0,             // top-level ent.targetWho (no telegraph)
    aimStates: 0, aimHasTargetWhoKey: 0,                // self-describing: is the KEY even present?
    seedsWithCell: 0,
  };
  for (let seed = 1; seed <= SEEDS; seed++) {
    const play = cellFor(seed, filtered);
    if (!play || !play.cell) continue;
    t.seedsWithCell++;
    const boardOf = () => C._parkCrossBoard(slot.kind, play.cell);
    for (const persona of E.PARK_PERSONAS) {
      t.runs++;
      const P0 = E.parkPlayout(boardOf(), persona);
      const P = E.parkStart(boardOf()); P._lean = true;
      for (const mv of P0.moves) {
        if (P.over) break;
        if (P.turns <= SKIP) { E.parkStep(P, mv); continue; }   // PARK_CAL_TURNS
        t.states++;
        const ent = P.st.park.dyn.ents && P.st.park.dyn.ents[0];
        const aim = ent && ent.aim;
        // 자기서술: aim 객체가 있는 상태가 몇 개고, 그중 targetWho를 own property로 들고
        // 있는(= 이 tick 경로에서 그 키 자체가 존재하는) 상태가 몇 개인가. 이 둘을 안 내면
        // raw JSON만 보고 "이 경로엔 키가 아예 없다"와 "키는 있는데 한 번도 'mate'가 아니다"를
        // 구별할 수 없다 — 그 구별이 이번 발견의 전부다.
        if (aim) {
          t.aimStates++;
          if (Object.prototype.hasOwnProperty.call(aim, 'targetWho')) t.aimHasTargetWhoKey++;
        }
        // 게이트 자체의 술어: aim.targetWho === 'mate'. 러너 tick의 aim 객체는 이 필드를
        // 아예 만들지 않으므로(engine.js:20918), 이 값은 러너 판에서 구조적으로 0일 수 있다.
        if (aim && aim.targetWho === 'mate') { t.aimMate++; if (mv === 'stay') t.stayOnAimMate++; }
        else if (aim && aim.targetWho === 'me') t.aimMe++;
        // 기하로 재구성한 같은 의도: 동료의 현재 칸이 aim.lane 위에 있는가. targetWho가 없어도
        // 살아남는다 — 러너 tick도 aim.lane은 채운다(engine.js:20918).
        if (aim && aim.lane) {
          const mateKey = E._parkKey(P.st, P.st.pos[1]);
          if (aim.lane.indexOf(mateKey) !== -1) t.aimLaneMate++;
        }
        // 셋째 신호: ent 최상위의 targetWho — .aim의 형제, 매 비수면 박자 갱신, 텔레그래프
        // 없음(engine.js:20832-20833 `_parkAlleyRunnerTarget` → `B.targetWho = target.who`).
        // 같은 state 스냅샷에서, parkStep 전에 읽는다 — 다른 셋과 동일한 pre-step 상태.
        if (ent && ent.targetWho === 'mate') t.entTargetWhoMate++;
        else if (ent && ent.targetWho === 'me') t.entTargetWhoMe++;
        E.parkStep(P, mv);
      }
    }
  }
  console.log(`${label} (시드 1..${SEEDS} × ${PERSONAS}인격 = ${t.runs}런, skip ${SKIP}): ${JSON.stringify(t)}`);
  return t;
}

const live = scan(false, 'live');
scan(true, 'ship');
if (live.aimMate === 0) {
  console.log('\n!! live 셀(=앱이 실제로 seat 하는 mazeRunner 판)에 aim.targetWho==="mate" 박자가 하나도 없다.');
  console.log(`   (aimStates=${live.aimStates}, 그중 targetWho 키를 가진 상태=${live.aimHasTargetWhoKey} — 0이면 이 tick 경로에 그 키 자체가 없다는 뜻.)`);
  console.log('   조명탄이 값을 붙일 자리가 없다 — 레인 A 를 중단하고 골목 기하부터 볼 것.');
  console.log(`   (기하로 재구성한 aimLaneMate = ${live.aimLaneMate} — targetWho 없이도 살아남는 신호, 참고용.)`);
  console.log(`   (참고: ent.targetWho — 텔레그래프 없는 매 박자 사냥감 선호 — entTargetWhoMate=${live.entTargetWhoMate}, entTargetWhoMe=${live.entTargetWhoMe}. 다른 개념, 화면에 안 그려짐.)`);
  process.exit(3);
}
