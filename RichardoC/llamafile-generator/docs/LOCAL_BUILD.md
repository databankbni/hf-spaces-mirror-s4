# Local build & alternatives

The hosted Space is the easiest way to get a llamafile, but it has a soft size
guard (50 GiB by default) and is ephemeral. For models above the guard, or to
run the generator yourself, use one of these.

## Option A — run the generator locally

This repo is a plain Go program with no external dependencies.

```sh
git clone https://huggingface.co/<you>/llamafile-generator
cd llamafile-generator
go run .                     # listens on :7860
# or build a static binary:
CGO_ENABLED=0 go build -o llamafile-generator .
./llamafile-generator
```

Then open <http://localhost:7860> and use the form, or:

```sh
curl -L -O 'http://localhost:7860/download?model=owner/repo:Q8_0'
```

Tune the limits with environment variables (see the main README). Set
`LLAMAFILE_GEN_CACHE_DIR` to a local directory to cache the ~320 MB llamafile
executable and downloaded GGUF files on disk — this makes repeated local
testing dramatically faster (first download populates the cache, subsequent
downloads of the same model/version are near-instant). Default is off.

You can also build and run the Docker image locally:

```sh
docker build -t llamafile-generator .
docker run --rm -p 7860:7860 llamafile-generator
```

## Option B — build a llamafile by hand with `zipalign`

For models larger than the guard, or when you want full control, build the
llamafile locally with the official `zipalign` tool. This is exactly what the
Space does, just on your own disk.

1. Download the llamafile loader and `zipalign` for the version you want from
   <https://github.com/mozilla-ai/llamafile/releases> (e.g. `0.10.3`):

   ```sh
   curl -L -o llamafile-0.10.3 \
     https://github.com/mozilla-ai/llamafile/releases/download/0.10.3/llamafile-0.10.3
   curl -L -o zipalign \
     https://github.com/mozilla-ai/llamafile/releases/download/0.10.3/zipalign-0.10.3
   chmod +x llamafile-0.10.3 zipalign
   ```

2. Download the GGUF(s) from Hugging Face. For a split model, grab **all**
   shards.

   ```sh
   curl -L -o model.gguf \
     https://huggingface.co/owner/repo/resolve/main/path/model.gguf
   ```

3. Write a `.args` file (one argument per line; `...` is replaced by CLI args
   at runtime):

   ```sh
   cat > .args <<'EOF'
   -m
   /zip/model.gguf
   ...
   EOF
   ```

   For multimodal, add `--mmproj` / `/zip/mmproj.gguf`. For split models,
   point `-m` at shard `00001`; llama.cpp auto-loads the siblings from
   `/zip/`.

4. Copy the loader and pack everything with `zipalign -j0` (junk paths, no
   compression — required for mmap):

   ```sh
   cp llamafile-0.10.3 MyModel.llamafile
   ./zipalign -j0 MyModel.llamafile model.gguf .args
   chmod +x MyModel.llamafile
   ./MyModel.llamafile
   ```

   Add more `.gguf` files (shards, mmproj) as extra arguments to `zipalign`.

## Notes

- The loader and `zipalign` are APE/cosmopolitan binaries; they run on
  Linux/macOS/Windows via the kernel's shell fallback. On a shell-less system
  use the `ape` loader: `ape ./MyModel.llamafile …`.
- `zipalign -j0` produces the same byte layout the hosted Space streams, so a
  locally-built llamafile is equivalent to one from the Space.
