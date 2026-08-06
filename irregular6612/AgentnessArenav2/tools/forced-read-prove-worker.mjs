#!/usr/bin/env node
/* tools/forced-read-prove-worker.mjs — 풀이 흘려보내는 (슬롯, 시드) 작업 하나를 판정한다.
   stdout 은 JSON 한 줄 전용(풀의 프로토콜). 사람이 읽을 것은 stderr 로. */
import { serveWorker } from './lib/pool.mjs';
import { C, proveSlotSeed } from './lib/forced-read.mjs';

serveWorker((job) => {
  const slot = C.PARK_CROSSINGS.find(c => c.id === job.slotId);
  if (!slot) throw new Error(`unknown slot ${job.slotId}`);
  const t0 = Date.now();
  const r = proveSlotSeed(slot, job.seed, { cap: job.cap, ms: job.ms });
  return { ...r, slotId: job.slotId, seed: job.seed, wall: Date.now() - t0 };
});
