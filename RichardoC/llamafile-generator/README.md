---
title: llamafile-generator
emoji: 🦙
colorFrom: indigo
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
license: apache-2.0
---

# 🦙 llamafile-generator

Turn any Hugging Face GGUF model into a single self-contained **`.llamafile`**
you can run on Linux, macOS, or Windows — generated on demand and **streamed
straight to your browser**, with no disk and no durable storage on the server.

A llamafile bundles the [llamafile](https://github.com/mozilla-ai/llamafile)
loader, your GGUF weights, and a `.args` file into one page-aligned, runnable
executable. This Space builds that bundle on the fly from a Hugging Face model
reference and sends it back as a file download.

## How to use

1. Open the Space URL in your browser. You'll see a small form.
2. Paste a **Hugging Face model reference** (see accepted formats below).
3. Pick a **llamafile version** (`latest` by default) and a **mode**.
4. Click **⬇ Download llamafile**. Your browser downloads the `.llamafile`
   (with a progress bar, since the server sends `Content-Length` up front).
5. Make it executable and run it:

   ```sh
   chmod +x MyModel.llamafile
   ./MyModel.llamafile
   # or, to chat in the browser UI:
   ./MyModel.llamafile --gui
   ```

> ⚠️ **Ephemeral:** the download is generated on demand and is **not stored
> anywhere**. If the Space is asleep the link won't work until a request wakes
> it. The first download after a cold start also fetches the ~320 MB llamafile
> loader from GitHub (a few extra seconds).

## Accepted model references

The model field accepts any of:

| Input | Meaning |
|---|---|
| `owner/repo` | root of the repo (if its GGUFs live at the root) |
| `owner/repo:Q8_0` | a subdirectory containing the quant you want |
| `owner/repo:Q8_0/model-00001-of-00005.gguf` | a specific shard |
| `owner/repo:path/name.gguf` | a specific GGUF file |
| `https://huggingface.co/owner/repo/resolve/main/path/name.gguf` | full URL |
| `https://huggingface.co/owner/repo/tree/main/Q8_0` | a tree (directory) URL |

If a directory contains several quantizations, point at a **specific file**
(or a subdirectory that contains only the one you want) — the generator won't
guess which quantization you want.

> **Common mistake:** the base model repo (e.g. `Qwen/Qwen3.5-0.8B`) contains
> `.safetensors` weights, **not** `.gguf` files. You need a **GGUF quantized
> repo** — typically `unsloth/<model>-GGUF` or `bartowski/<model>-GGUF`. The
> error message will tell you this if you forget.

## Model shapes

The generator auto-detects the shape from the files at the referenced path:

- **Single** — one `.gguf`. `.args` = `-m /zip/<name>.gguf` + `...`.
- **Multimodal** — a main `.gguf` plus a `mmproj*.gguf`. `.args` adds
  `--mmproj /zip/<mmproj>.gguf`.
- **Split / sharded** — `*-00001-of-NNNNN.gguf` … shards. All shards are
  embedded; `-m` points at shard `00001` and llama.cpp auto-loads the
  siblings from `/zip/`.

You can override the mmproj selection with the **mmproj path** field
(`none` / `-` clears it), and add **extra args** (one per line) that are
inserted before the trailing `...`.

## Modes

- **auto** — generate the minimal `.args` for the detected shape (just `-m`,
  `--mmproj` if needed, your extra args, and `...`). This is the default and
  is what most users want.
- **custom** — paste the full `.args` contents (one argument per line) into
  the "Custom .args" box. A trailing `...` is appended automatically if you
  omit it. Use this to add `--ctx-size`, `--gpu`, `--server`, sampling
  defaults, etc. Example:
  ```
  -m
  /zip/model.gguf
  --ctx-size
  4096
  --temp
  0.7
  ```

## Power-user / API usage

The form submits to `GET /download`, so the URL is shareable and works with
`curl` / `wget`:

```sh
curl -L -O 'https://<this-space>.hf.space/download?model=owner/repo:Q8_0'
```

Preflight with JSON (no bytes streamed):

```sh
curl 'https://<this-space>.hf.space/api/validate?model=owner/repo:Q8_0&version=0.10.3'
```

Example response:

```json
{
  "ok": true,
  "model": "Qwen/Qwen3-0.6B-GGUF",
  "version": "0.10.3",
  "shape": "single",
  "filename": "Qwen3-0.6B-Q8_0.llamafile",
  "total_size": 959593837,
  "total_size_human": "915.14 MiB",
  "args": "-m\n/zip/Qwen3-0.6B-Q8_0.gguf\n...\n",
  "entries": [{"name": "Qwen3-0.6B-Q8_0.gguf", "size": 639446688}, {"name": ".args", "size": 33}],
  "exec_size": 320068791
}
```

`HEAD /download?...` returns the same headers (`Content-Length`,
`Content-Disposition`) without streaming the body — useful for size preflight.

## Limits (v1)

| limit | default | env var |
|---|---|---|
| Max total model size | 50 GiB | `LLAMAFILE_GEN_MAX_MODEL_BYTES` |
| Concurrent downloads | 2 | `LLAMAFILE_GEN_MAX_CONCURRENT` |
| Per-IP builds / hour | 5 | `LLAMAFILE_GEN_PER_IP_PER_HOUR` |
| Per-request timeout | 30 min | `LLAMAFILE_GEN_REQUEST_TIMEOUT` |
| Listen address | `:7860` | `LLAMAFILE_GEN_ADDR` |
| Disk cache dir | _(off)_ | `LLAMAFILE_GEN_CACHE_DIR` |

Models over the size guard are rejected with a pointer to
[`docs/LOCAL_BUILD.md`](docs/LOCAL_BUILD.md) (build the llamafile yourself with
`zipalign`).

## How it works (short version)

The output is a deterministic, page-aligned, uncompressed (stored) ZIP64
archive, so every offset is known up front from the Hugging Face file sizes.
The Space streams it byte-for-byte to your browser without ever writing to
disk:

1. Stream the ~320 MB llamafile APE executable from GitHub releases.
2. For each GGUF: stream it **twice** from Hugging Face — once to compute the
   ZIP CRC32, once to emit the bytes (CRC can't be backfilled on a network
   stream, and HF only publishes SHA-256). This keeps the output
   byte-equivalent to `zipalign -j0`.
3. Emit the merged central directory (the exec's own ~137 embedded entries +
   your files) and the ZIP64 end-of-central-directory trailer.

The server only runs a Go binary — it never executes the llamafile or
`zipalign` itself. See [`DESIGN.md`](DESIGN.md) for the full design.

## Local build

See [`docs/LOCAL_BUILD.md`](docs/LOCAL_BUILD.md) to run the server locally or
to build a llamafile by hand with `zipalign` for models above the size guard.
