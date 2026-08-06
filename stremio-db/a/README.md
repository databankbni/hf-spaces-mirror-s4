---
title: OpenPosterDB
emoji: 🎬
colorFrom: blue
colorTo: purple
sdk: docker
app_port: 3000
pinned: false
---

Self-hosted OpenPosterDB instance.

## Changelog

### v1.6
Full documentation cleanup pass: merged `sub-gatherer` in as an integral part of the project rather than a flagged "separate" one; removed all RealDebrid and Vercel-fork references (fully obsolete); compressed the Neon→Supabase migration writeup to essentials; removed stack-overview filler ("no arr stack..."); corrected Orionoid's status (account exists, not integrated — previously misdescribed as an active 4th preset); removed minor closed-and-forgotten items (Dancer-emoji/Lat language-code limitation, "confirmed working fine" non-issue qualifiers, historical/retired catalog-count figures, an already-fixed episode-thumbnail root-cause writeup); shortened the Upstream Tracking Policy to a two-line summary.

### v1.5
Diagnosed and fixed Supabase `EMAXCONNSESSION` pool exhaustion (pool size raised 15→25 in Supabase dashboard). Began investigating `resolve_ms`-dominated slow poster requests — confirmed the four rating-provider fetches run in parallel (not sequential), found the fine-grained "slow ratings fetch" log never fires because its threshold matches the outer threshold, and found a discrepancy between the pooler/direct connection strings that hasn't yet been confirmed against what's actually deployed.

### v1.4
Root-caused a Metacritic-badge regression to MDBList (not OMDB) being the actual data source for that rating — confirmed via direct A/B/A testing. Root-caused episode-level ratings never appearing to a simple admin-panel toggle being OFF — fixed, confirmed live. Diagnosed and fixed OPDB admin panel's image previews 404ing universally under `EXTERNAL_CACHE_ONLY=true` (added a live-generation fallback plus id_value suffix-stripping for logos/backdrops). Completed an upstream OPDB/RPDB feature-parity research pass (query-param customization, Trakt/Fanart as additional providers, upstream's own logo-tier handling) feeding the current backlog.

### v1.3
Tuned `LOGO_AREA_HEIGHT` 260→150 after inspecting Stremio's actual fixed-height display box in its own source, improving on-screen badge proportion from ~42% to ~50% of canvas. Cinemeta reordered to last in Stremio's addon list (kept as fallback, not uninstalled — preserves `newEpisodeNotifications`/Calendar). Resolved a false "Gravity logo/poster corrupted" investigation — titles genuinely have no TMDB art, not a bug. Cleaned up 8 throwaway HF diagnostic Spaces and assorted dead local folders. Migrated the database from Neon to Supabase after a Neon keepalive-ping design flaw caused runaway compute-hour billing (Supabase's free tier pauses on inactivity-days rather than metering compute-hours; requires session-mode pooler on port 5432, not transaction-mode 6543, for SeaORM/sqlx compatibility). Neon project fully deleted.

### v1.2
Root-caused and fixed inconsistent rating-badge sizing on logo images across titles (`LOGO_AREA_HEIGHT` fixed-box compositing fix in `generate.rs`). Set up local Rust/MSVC toolchain for the first time (rustup, VS2026 Community w/ Desktop C++ workload) enabling local `cargo test` validation.

### v1.1
Built and deployed the standalone Sci-Fi Discover Cloudflare Worker addon (genre-locked catalogs, rating thresholds, paced cache-warming to mitigate MDBList's daily cap). Diagnosed and confirmed AIOMetadata's Custom Manifest Integration doesn't honor a `default` extra field — not pursued further, addon runs standalone instead.

### v1.0
Initial stack setup: HF Spaces deployment of OPDB fork, Postgres migration (SQLite→Postgres for FUSE-filesystem compatibility), AIOStreams/AIOMetadata configuration, Cloudflare Worker CDN layer, initial security pass (token rotation, Credential Manager migration, fork detached + made private, git history scanned clean). RealDebrid removed as a debrid option (TorBox made sole debrid). Vercel-hosted OPDB fork (project, repo, storage) fully removed. Oracle Cloud path evaluated and abandoned/not maintained.
