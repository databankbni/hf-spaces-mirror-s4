# llamafile-generator — Design & Plan

> Generate a llamafile on demand from a Hugging Face model reference, streamed
> directly to the user with **no disk and no durable storage**.

## 1. Goal

A public **web app** (first and foremost a simple web page, with an API as a
secondary interface) where a user fills in a small form — a Hugging Face model
reference and a few optional fields — and clicks a button to **download a
complete, runnable llamafile**, built on the fly and streamed directly to their
browser, never persisted. The service runs on a free Hugging Face Space, is
anonymous, and costs nothing to run or to use.

**Primary UX: a simple web page.** The user visits the Space URL, types/pastes
a model reference into a text field, optionally picks a llamafile version /
mode, and clicks **Download**. The browser then receives the `.llamafile` as a
file download (via `Content-Disposition: attachment`). The same endpoint is
also usable directly with `curl`/`wget` for power users — but the web form is
the intended interface, not an afterthought.

## 2. Background: what a llamafile is

A llamafile bundles three things into one self-contained, cross-platform
executable:

1. **The `llamafile` APE executable** (~320 MB, from
   `github.com/mozilla-ai/llamafile/releases`). The APE (Actually Portable
   Executable) format is a polyglot that runs on Linux/macOS/Windows via a
   shell-script fallback trick.
2. **GGUF model weight(s)** — one file (text-only), a main + `mmproj` pair
   (multimodal), or multiple `*-NNNNN-of-NNNNN.gguf` shards (split models,
   e.g. `unsloth/GLM-5.2-GGUF` UD-Q5_K_XL = 13 shards, 562 GB).
3. **A `.args` file** — one CLI argument per line; references to packaged files
   use the `/zip/` prefix; a literal `...` line is replaced by runtime CLI args.

These are packed with **`zipalign`** (`github.com/jart/zipalign`):

```
cp llamafile-0.10.3  MyModel.llamafile
zipalign-0.10.3 -j0  MyModel.llamafile  weights.gguf  [more.gguf ...]  .args
./MyModel.llamafile
```

### ZIP layout (from `zipalign.c` + `zip.h`)

A llamafile is an **APE executable with a page-aligned, uncompressed (stored)
ZIP appended**:

```
[ APE executable (already a ZIP with ~137 embedded source files) ]
[ zero padding to 65536-byte boundary ]
[ local file header ][ raw GGUF bytes            ]   <- entry 1
[ zero padding to 65536-byte boundary ]
[ local file header ][ raw GGUF bytes            ]   <- entry 2 (.args or mmproj)
...
[ central directory (merged: exec's entries + new entries) ]
[ ZIP64 EOCD ][ ZIP64 EOCD locator ][ classic EOCD ]
```

Key facts verified from the source and from inspecting the binary:
- **Alignment = 65536 bytes** (default; two-power). Padding goes *before* each
  local file header so the data payload lands page-aligned for GPU mmap.
- **All weights are stored uncompressed** (`-0`, the default and a hard
  requirement for mmap). GGUF bytes pass through verbatim.
- **ZIP64 throughout**: 64-bit size/offset extras; trailer is
  `ZIP64-EOCD(56) + locator(20) + classic-EOCD(22)`.
- **Deterministic timestamp** (`1700000000`) by default → reproducible output.
- **The APE executable is itself a ZIP** (`unzip -vl llamafile-0.10.3` lists
  ~137 embedded `llama.cpp/ggml-metal/*.m`, `*.cu` files compiled at runtime
  for GPU support). So a generator must **merge central directories**, not
  simply append a new ZIP.

### Three model shapes

| shape | files | `.args` |
|---|---|---|
| Single, text-only | one `.gguf` | `-m` / `/zip/<name>.gguf` `...` |
| Multimodal | `<main>.gguf` + `mmproj*.gguf` | `-m` `/zip/<main>.gguf` `--mmproj` `/zip/<mmproj>.gguf` `...` |
| Split / sharded | `*-00001-of-NNNNN.gguf` … `*-NNNNN-of-NNNNN.gguf` | embed **all** shards; `-m` points at shard `00001`; llama.cpp auto-loads siblings from `/zip/`. |

Per the user's decision, the generated `.args` is **minimal** — only `-m`
(+ `--mmproj` for multimodal) and a trailing `...`. No sampling/ctx/server
defaults. The README documents how to add more or supply a fully custom
`.args`.

## 3. Why stream instead of build on disk

The original plan built the `.llamafile` on the Space's 50 GB ephemeral disk and
served it. Since the layout is a deterministic, uncompressed, page-aligned ZIP
and all GGUF sizes are known up front from the HF API, the entire llamafile can
be **emitted byte-for-byte to the HTTP response without ever touching disk**:

- Stream the 320 MB APE executable (from GitHub releases) to the client.
- Stream each GGUF (from HF) to the client **once**, computing CRC on the fly
  via a tee, with a data descriptor after the data for the CRC.
- Emit the merged central directory + ZIP64 EOCD trailer.

**Consequence: the 50 GB disk limit disappears.** The Space becomes a pure
streaming proxy with only a few MB of buffers. Model size is then bounded by
download reliability and Space uptime, not disk. (GLM-5.2 at 562 GB is still
impractical, but 13B/30B/70B quants that were impossible on disk become
feasible.)

### The CRC32 catch

`zipalign` computes CRC32 *during* the data copy and writes it into the local
file header **before** the data (via `pwrite`, which works on disk but not on a
network stream). HF exposes only sha256, not CRC32, so we can't precompute it.

**Strategy: single-pass with data descriptors.** For each GGUF:
- Emit `[padding][local header with CRC=0, bit 3 set][raw data][data
descriptor with real CRC]` in a single pass, computing the CRC on the fly via
an `io.MultiWriter` tee.
- The real CRC goes in the **data descriptor** (after the data) and the
  **central directory entry** (at the end of the archive).

This works because (verified from the cosmopolitan source):
- The llamafile/cosmopolitan ZIP loader **never validates CRC** — zero
  CRC/checksum references in any `zipos/*.c` file. It reads file sizes from
  the local header's ZIP64 extra and finds data via the name/extra lengths.
- Standard ZIP tools (`unzip -t`, Python `zipfile.testzip()`) validate CRC
  against the **central directory** entry (or the data descriptor), not the
  local file header. With bit 3 set, `unzip -t` correctly takes the CRC from
  the data descriptor / central directory.
- The local header's ZIP64 extra keeps the real sizes (the cosmopolitan loader
  reads sizes from there, not the central directory), so `stat()`/`mmap()` work.

The `.args` entry is in memory, so its CRC is computed upfront and written in
the local header directly (no data descriptor needed).

**Verified:** `unzip -t` reports "No errors detected" and `zipfile.testzip()`
returns `None` on a real 535 MB streamed llamafile. The output is **not**
byte-equivalent to `zipalign` (zipalign writes CRC in the local header; we use
a data descriptor), but it is fully compatible with both the llamafile loader
and standard ZIP tools.

### Trade-offs to document

- **Not resumable in v1**: a dropped connection restarts from zero (HTTP
  response, no Range support on the virtual stream). Range support is addable
  later since the layout is fully deterministic.
- **Per-build wall-time**: ~1× model size at HF egress speed (single pass); a
  7 GB model is a few minutes of streaming plus the client's download.
  a few minutes of pre-flight CRC plus the client's download.

## 4. Hosting: free Hugging Face Space (Docker SDK)

Decisions (from the conversation):
- **Hosted entirely on Hugging Face** — the Space's own git repo is the source
  of truth; there is no GitHub repo and no GitHub Actions involved (GitHub free
  runners have only 14 GB disk and 500 MB artifact storage anyway — too small
  and billed for our use).
- **No Hugging Face Storage Bucket / repo for output** — free public storage is
  now "best-effort, a few GB" with abuse mitigations (recent pricing change);
  we don't want to rely on it or implement eviction.
- **Output is ephemeral** — generated on demand per download, never persisted.
  If the Space sleeps, in-flight streams are lost and the user retries. This is
  acceptable.

### Space spec (verified from `docs/hub/spaces-overview`)

| | free CPU Basic Space |
|---|---|
| CPU | 2 vCPU |
| RAM | 16 GB |
| Disk | 50 GB ephemeral (wiped on sleep/restart) — only used for buffers now |
| Price | FREE, public URL `https://<owner>-<space>.hf.space` |
| Sleep | sleeps after inactivity (~48h for CPU Spaces); wakes on a request |
| Egress | ports 80/443/8080 only — GitHub (443) and HF (443) both fine |

### Why Docker SDK (not Gradio)

- Full control of the image: we need a static Go binary and nothing else.
- No HF-managed venv constraints; we control the process and HTTP server.
- `app_port` configurable via README front-matter; single exposed port is all
  we need.
- README front-matter (`sdk: docker`, `app_port: 7860`, `title`) drives config;
  code lives in the Space's own git repo (see §4.1 — there is no separate
  GitHub repo).

## 5. Why Go + distroless

- **Go**: small, static, single binary; excellent streaming/`io.Reader`
  composition and concurrency primitives.
- **Distroless** (`gcr.io/distroless/static-debian12:nonroot`): the image is
  *just* our Go binary. No shell, no libc, no package manager → minimal attack
  surface, tiny image, fast cold starts.

The Space **only ever runs the Go binary** — it never executes the `llamafile`
or `zipalign` APE/cosmopolitan binaries (the ZIP stream is constructed entirely
in Go). So there is no APE-on-distroless concern and no need for the `ape`
loader or any cosmopolitan runtime inside the container. The generated
`.llamafile` is an APE binary, but it runs on the **user's** machine (which has
a shell), not in the Space.

## 5.1 Deploy: push to the HF Space git repo

A Space *is* a git repo on Hugging Face — that's the entire build/deploy
mechanism. There is no separate GitHub repo and no CI config to write.

1. Create the Space once: `huggingface-cli repo create <you>/llamafile-generator
   --type=space` (or via `huggingface.co/new-space`, choosing **Docker** as the
   SDK and **public** visibility).
2. Clone it: `git clone https://huggingface.co/<you>/llamafile-generator`.
3. Add the files from §6 (`Dockerfile`, `README.md` with front-matter, Go
   source), then `git add . && git commit -m "init" && git push`.
4. **HF auto-builds the Dockerfile and (re)starts the Space on every push.**
   Auth is the HF token in the remote URL (or `huggingface-cli login`).

The Space's source is publicly viewable on HF (history, commits, etc.), same
as a GitHub repo. Development is direct on `main` (HF Spaces have no PR/branch
preview).

## 6. Architecture

```
HF Space git repo  (<you>/llamafile-generator)  — single repo, no GitHub
├── Dockerfile                 # distroless/static-debian12:nonroot + just the Go binary
├── README.md                  # HF Space front-matter (sdk: docker, app_port) + user docs
├── go.mod
├── main.go                    # HTTP server: / (UI), /download?... (stream the llamafile)
├── internal/
│   ├── zip/                   # ZIP64 reader + streaming writer
│   │   ├── reader.go          # parse EOCD/central dir from the APE exec trailer (Range fetch)
│   │   ├── writer.go          # emit aligned local headers + merged central dir + EOCD64
│   │   └── format.go          # constants from zip.h
│   ├── hf/                    # Hugging Face API + resumable Range download
│   │   ├── api.go             # list files at model ref; detect single/split/multimodal; sizes
│   │   └── fetch.go           # stream a file from HF (Range), compute CRC32 on the fly
│   ├── llamafile/
│   │   ├── binaries.go        # fetch the APE executable from GitHub releases (Range)
│   │   └── version.go         # resolve "latest" → tag via GitHub releases API
│   ├── build/                 # the streaming pipeline
│   │   ├── plan.go            # precompute full layout (offsets, padding) from HF sizes
│   │   ├── stream.go          # single-pass streamer: exec + entries (data descriptor)
│   │   │                      #   + merged cdir + EOCD; CRC computed on the fly
│   │   └── args.go            # generate minimal .args (-m /zip/<main>.gguf, --mmproj, ...)
│   └── server/
│       ├── handler.go         # / (HTML form), /download (stream as file download),
│       │                      #   /api/validate (JSON preflight), error pages
│       └── ui.html            # the simple web form (server-rendered, no JS framework)
└── docs/
    └── LOCAL_BUILD.md         # for the > soft-guard case: run zipalign locally
```

### Request flow (anonymous, ephemeral, no storage)

The service is **a web page first**. The flow is a normal browser interaction,
not an API handshake:

1. `GET /` → a **simple HTML form** (server-rendered, no JS framework, tiny
   page) with these fields:
   - **Hugging Face model reference** (required, text input) — accepts
     `owner/repo`, `owner/repo:path/file.gguf`,
     `owner/repo:path/to/subdir`, or a full
     `https://huggingface.co/.../resolve/main/...gguf` URL.
   - **llamafile version** (optional, dropdown) — recent tags + `latest`
     (default `latest`).
   - **Mode** (dropdown: `auto` / `TUI` / `server (multimodal)` /
     `custom .args`).
   - **mmproj path** (optional, text input) — or auto-detect `mmproj*.gguf`.
   - **Extra args** (optional, textarea) — appended before `...`.
   - For `custom` mode: a textarea for the full `.args`.
   - A **Download** submit button.
2. The form submits to `GET /download?...` (so the URL is shareable / usable
   with `curl` too). On submit, the browser navigates to that URL and the
   server:
   - **Validates** via HF API: files exist, are `.gguf`, total size ≤ soft
     guard, detect shape (single/split/multimodal). On failure, returns a
     friendly HTML error page (same simple styling) explaining the problem and
     a link back to the form.
   - **Resolves** the llamafile version (`latest` → tag via GitHub API).
   - **Plans** the full ZIP layout (offsets, padding, merged central directory)
     from known sizes.
   - **Streams the llamafile as a browser file download**: headers are
     `Content-Type: application/octet-stream`,
     `Content-Disposition: attachment; filename="<Name>.llamafile"`,
     `Content-Length: <total>` (computable up front), then the two-pass
     pipeline (APE exec → each GGUF → trailer). No disk. The browser's normal
     download UI shows progress because `Content-Length` is set.
3. **API use (secondary):** the same `GET /download?...` endpoint works with
   `curl -L -O 'https://<space>.hf.space/download?model=...'` etc. There is
   also `GET /api/validate?...` (returns JSON: resolved version, detected
   shape, total size, planned filename, any errors) so callers can preflight
   before committing to a multi-GB stream.
4. A small footer/notice on the form and on error pages: *"⚠️ Ephemeral — the
   download is generated on demand and not stored; the link works only while
   the Space is awake."* plus the exact llamafile version that will be used and
   the `.args` that will be embedded (rendered read-only on the form page once
   the model is known, so the user knows what they're getting before they
   click Download).

### Filename convention

Derived from the GGUF name: strip `.gguf`, append `.llamafile` (e.g.
`Qwen3-0.6B-Q8_0.llamafile`). For split models, derive from shard `00001`.
Used for the `Content-Disposition: attachment; filename="..."` header so the
browser saves it with the right name.

### Binary acquisition (runtime, not baked in)

Per the user's decision, the APE executable is **downloaded at runtime**, not
baked into the distroless image (the image is just the Go binary). The Go app
fetches `llamafile-<ver>` from GitHub releases and caches it in memory (and
optionally in a tmpfs/`/tmp` while the Space is awake) for reuse across
downloads. `zipalign` is not needed at all in streaming mode (we write the ZIP
ourselves in Go), and no `ape` loader is needed anywhere (the Space never runs
an APE binary; the validation CI runs the generated llamafile on a
shell-equipped `ubuntu-latest` runner, where APE runs via the normal kernel
shell-fallback).

### Dedup / rate limiting (anonymous, in-memory)

- **In-memory build lock**: prevent the same `(model_ref, version)` from being
  streamed twice concurrently (just reuse / serialize).
- **Global concurrency cap**: limit simultaneous streams (e.g. 2–3) given 2
  vCPU / 16 GB. Queue or reject with a friendly "busy, retry" message.
- **Soft per-IP rate limit**: simple token bucket to discourage abuse.
- All state is in RAM and lost on Space sleep — fine for ephemeral.

## 7. Limits & guards (v1)

| limit | value | rationale |
|---|---|---|
| Max total model size | **50 GB** (soft, configurable) | bounded only by patience/reliability now that disk is not a factor; bigger → likely to hit Space sleep mid-stream |
| Concurrency | 2–3 simultaneous streams | 2 vCPU / 16 GB |
| Per-IP rate | token bucket (TBD, e.g. 5 builds/hour) | abuse mitigation for anonymous use |
| Output retention | none — regenerated per download | ephemeral by design |

Models above the guard are rejected with a friendly message and a link to
`docs/LOCAL_BUILD.md` (instructions to run `zipalign` locally).

## 8. Validation (manual, one-time)

There is **no automated CI** (per the HF-only decision). Because the Space
never executes llamafile and QEMU can't emulate cosmopolitan, the streamed
output can only be proven runnable on **real amd64**. So before declaring v1
done, run a **one-time manual smoke test** on any amd64 box (e.g. a throwaway
`ubuntu-latest` GitHub Actions run, an amd64 cloud VM, or an amd64 PC):

1. Start the Space (or build the Docker image locally) and request
   `/download?model=Qwen/Qwen3-0.6B-GGUF&...` for a tiny GGUF (Q8 ≈ 0.7 GB) →
   save to `out.llamafile`.
2. `chmod +x out.llamafile && ./out.llamafile --version` (and a 1-token
   generation) — confirm it loads and runs.
3. `unzip -vl out.llamafile` to confirm the ZIP structure parses and the
   expected entries are present.

Also verify the split-GGUF "llama.cpp auto-loads siblings from `/zip/`" path
once with a tiny split model. This is a launch gate, not an ongoing dependency.

## 9. Open items / decisions to confirm

1. **Soft size guard value**: suggested **50 GB** for v1. Confirm or set.
2. **CRC strategy**: **single-pass with data descriptors** (bit 3 set, CRC
   in data descriptor + central directory, computed on the fly). Verified
   compatible with the llamafile loader (never checks CRC) and standard tools
   (`unzip -t`, `zipfile.testzip()`). ✅ confirmed.
3. **HF Space owner/name**: confirm your HF username (or org) for the Space
   repo `<you>/llamafile-generator`.

## 10. File map / build order (once decisions confirmed)

1. `go.mod`, `internal/zip/*` (format constants, EOCD/central-dir reader,
   aligned streaming writer) — the core, testable in isolation.
2. `internal/hf/*` (API listing + Range fetch + CRC32 pass).
3. `internal/llamafile/*` (version resolution + executable fetch).
4. `internal/build/*` (plan + two-pass streamer + `.args` generation).
5. `internal/server/*` + `main.go` (HTTP handlers + UI).
6. `Dockerfile` (distroless, nonroot, just the Go binary).
7. `README.md` (HF Space front-matter + user docs) + `docs/LOCAL_BUILD.md`.
8. Push to the HF Space repo (§4.1) → HF auto-builds; run the one-time manual
   smoke test (§8).
