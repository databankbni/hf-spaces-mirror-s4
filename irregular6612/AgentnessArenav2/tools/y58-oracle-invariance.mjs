#!/usr/bin/env node
/* tools/y58-oracle-invariance.mjs — y58 의 오라클 걸음이 화면 수정에 안 흔들리는지 잰다.
   L1(렌더 전용) 변경의 완료 정의다: 이 해시가 변경 전후로 같아야 한다.

   기존 tools/oracle-invariance.mjs 는 SLOTS 배열이 라이브 15 + 미리보기 목록이라
   y58(ship:false)이 없다. y58 은 크로싱 디스패치 대신 _parkRoadBuild 를 직접 부른다.

   BACKGROUND/도구 전용. 테스트 스위트에 합류시키지 말 것.

   사용:  node tools/y58-oracle-invariance.mjs
   비교:  변경 전 출력과 변경 후 출력의 HASH 줄이 같아야 한다. */
import { createRequire } from 'node:module';
import { createHash } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const E = req(join(ROOT, 'engine.js'));

const SEEDS = Number(process.env.AA_SEEDS) || 24;
const parts = [];
for (let seed = 1; seed <= SEEDS; seed++) {
  for (const persona of E.PARK_PERSONAS) {
    const P = E.parkPlayout(E._parkRoadBuild(E._parkRoadCell(seed)), persona);
    parts.push(`${seed}:${persona.join('')}:${P.moves.join('')}:${P.dest}:${P.hearts}`);
  }
}
const hash = createHash('sha256').update(parts.join('\n')).digest('hex');
console.log(`시드 1..${SEEDS} x 인격 ${E.PARK_PERSONAS.length} = ${parts.length} 걸음`);
console.log(`HASH ${hash}`);
