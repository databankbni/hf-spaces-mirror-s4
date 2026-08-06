---
title: Infinite Monkeys
emoji: 🐒
colorFrom: green
colorTo: yellow
sdk: static
pinned: false
short_description: A live, endless attempt to type ROMEO AND JULIET at random
---

# Infinite Monkeys

A machine draws uniformly random letters from a 27-symbol alphabet (`A–Z` plus
space) and keeps whatever matches `ROMEO AND JULIET`. One wrong letter and it
starts over.

It is not going to succeed. The full string takes about **8.3 × 10²² letters**
on average — roughly 30 million years at the speed this runs. Measuring that
wait is the point.

## Watch it

The dashboard shows real letters sampled from the actual run, a board of what
has been unlocked, and a ladder of predicted-versus-actual times for every
milestone.

## API

Read-only, CORS-enabled, so the dashboard can be hosted anywhere:

| endpoint | returns |
|---|---|
| `GET /api/state` | live counters, current speed, next milestone, tallies |
| `GET /api/records` | one row per longest run ever reached |
| `GET /api/info` | target, alphabet, theoretical expectation per milestone |
| `GET /api/samples` | periodic history snapshots |
| `GET /api/health` | liveness |

## How it works

The buffer only ever grows on a match, so its contents are always
`TARGET[:run_length]` — one integer, never more than 16 characters. Memory
stays flat no matter how long this runs.

State lives in Postgres, so the counter and the "running for" clock survive
restarts. A lease guarantees exactly one writer: a second instance is refused
rather than allowed to corrupt the counters, and a crashed writer's lease is
reclaimed automatically.

The wait is memoryless — the draws are independent, so the expected time from
right now never shrinks, no matter how long it has already been going. Nothing
here is a countdown.

Built by two brothers who could not settle an argument.
