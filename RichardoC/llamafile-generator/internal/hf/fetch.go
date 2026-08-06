package hf

import (
	"context"
	"fmt"
	"hash/crc32"
	"io"
	"log"
	"net/http"
	"os"
	"path/filepath"
	"strings"
)

// Fetcher streams byte ranges of Hugging Face files over HTTP, following the
// resolve-URL redirect to the CDN. It is stateless; each OpenRange call is an
// independent HTTP request.
//
// If CacheDir is non-empty, CopyTo caches downloaded GGUF files on disk at
// <CacheDir>/hf/<owner>/<repo>/<path> so repeated local-development requests
// don't re-download from Hugging Face.
type Fetcher struct {
	Client   *http.Client
	CacheDir string // if non-empty, cache GGUF files here (dev-only, default off)
}

// NewFetcher returns a Fetcher using the given client (or http.DefaultClient
// if nil).
func NewFetcher(client *http.Client) *Fetcher {
	if client == nil {
		client = http.DefaultClient
	}
	return &Fetcher{Client: client}
}

// OpenRange opens a stream over [start, end) of the file at resolveURL
// (inclusive-exclusive; end must be <= size). It issues a Range request and
// returns the response body for the resulting 206.
func (f *Fetcher) OpenRange(ctx context.Context, resolveURL string, start, end int64) (io.ReadCloser, error) {
	if end <= start {
		return nil, fmt.Errorf("invalid range [%d,%d)", start, end)
	}
	req, err := http.NewRequestWithContext(ctx, "GET", resolveURL, nil)
	if err != nil {
		return nil, err
	}
	// HTTP Range is inclusive on both ends; [start, end) maps to bytes=start-(end-1).
	req.Header.Set("Range", fmt.Sprintf("bytes=%d-%d", start, end-1))
	req.Header.Set("Accept-Encoding", "identity") // no gzip on a Range body
	resp, err := f.Client.Do(req)
	if err != nil {
		return nil, fmt.Errorf("fetch %s: %w", resolveURL, err)
	}
	if resp.StatusCode != http.StatusPartialContent {
		resp.Body.Close()
		return nil, fmt.Errorf("fetch %s: expected 206, got %d", resolveURL, resp.StatusCode)
	}
	return resp.Body, nil
}

// CRC32 streams the whole file once from Hugging Face and returns its CRC32
// (IEEE) without buffering the bytes. Not used by the single-pass streamer
// (which computes CRC on the fly via a tee), but kept as a utility for tests
// or future preflight use.
func (f *Fetcher) CRC32(ctx context.Context, resolveURL string, size int64) (uint32, error) {
	body, err := f.OpenRange(ctx, resolveURL, 0, size)
	if err != nil {
		return 0, err
	}
	defer body.Close()
	h := crc32.NewIEEE()
	if _, err := io.CopyBuffer(h, body, make([]byte, 1<<20)); err != nil {
		return 0, fmt.Errorf("crc read: %w", err)
	}
	return h.Sum32(), nil
}

// CopyTo streams the whole file from Hugging Face to w. This is the single
// data pass: the bytes are emitted to the HTTP response verbatim, and the
// caller wraps w in an io.MultiWriter tee to compute CRC on the fly.
//
// If CacheDir is set, a cache hit reads from disk instead of Hugging Face,
// and a cache miss downloads from HF while simultaneously writing to disk
// for future use.
func (f *Fetcher) CopyTo(ctx context.Context, resolveURL string, size int64, w io.Writer) error {
	if f.CacheDir != "" {
		if rel, ok := cacheKeyFromURL(resolveURL); ok {
			return f.copyWithCache(ctx, resolveURL, rel, size, w)
		}
	}
	return f.copyFromHF(ctx, resolveURL, size, w)
}

// copyFromHF streams the full file from Hugging Face to w (no disk cache).
func (f *Fetcher) copyFromHF(ctx context.Context, resolveURL string, size int64, w io.Writer) error {
	body, err := f.OpenRange(ctx, resolveURL, 0, size)
	if err != nil {
		return err
	}
	defer body.Close()
	if _, err := io.CopyBuffer(w, body, make([]byte, 1<<20)); err != nil {
		return fmt.Errorf("data copy: %w", err)
	}
	return nil
}

// copyWithCache checks the disk cache first; on a hit it reads from disk, on
// a miss it downloads from HF and tees to a cache file.
func (f *Fetcher) copyWithCache(ctx context.Context, resolveURL, cacheRel string, size int64, w io.Writer) error {
	cacheFile := filepath.Join(f.CacheDir, "hf", cacheRel)

	// Cache hit?
	if fi, err := os.Stat(cacheFile); err == nil && fi.Size() == size {
		log.Printf("hf_cache: HIT %s (%d bytes)", cacheRel, size)
		file, err := os.Open(cacheFile)
		if err == nil {
			defer file.Close()
			if _, err := io.CopyBuffer(w, file, make([]byte, 1<<20)); err != nil {
				return fmt.Errorf("cache read: %w", err)
			}
			return nil
		}
		// fall through to download if open failed
	}

	log.Printf("hf_cache: MISS %s (%d bytes → %s)", cacheRel, size, cacheFile)

	// Cache miss: download from HF, tee to disk.
	if err := os.MkdirAll(filepath.Dir(cacheFile), 0o755); err != nil {
		// Can't create cache dir — stream without caching.
		return f.copyFromHF(ctx, resolveURL, size, w)
	}
	tmp := cacheFile + ".tmp"
	disk, err := os.Create(tmp)
	if err != nil {
		return f.copyFromHF(ctx, resolveURL, size, w)
	}
	diskDone := false
	defer func() {
		if !diskDone {
			disk.Close()
			os.Remove(tmp)
		}
	}()

	body, err := f.OpenRange(ctx, resolveURL, 0, size)
	if err != nil {
		return err
	}
	defer body.Close()

	tee := io.MultiWriter(w, disk)
	if _, err := io.CopyBuffer(tee, body, make([]byte, 1<<20)); err != nil {
		return fmt.Errorf("data copy (caching): %w", err)
	}

	// Close the disk file, then atomically rename to the final cache path.
	if err := disk.Close(); err != nil {
		return fmt.Errorf("cache close: %w", err)
	}
	diskDone = true
	if err := os.Rename(tmp, cacheFile); err != nil {
		// Rename failed (e.g. concurrent request won the race). Remove our
		// tmp file and move on — the data was already streamed to the client.
		os.Remove(tmp)
	}
	return nil
}

// cacheKeyFromURL extracts the relative cache path (<owner>/<repo>/<path>)
// from a Hugging Face resolve URL:
//
//	https://huggingface.co/<owner>/<repo>/resolve/main/<path>
func cacheKeyFromURL(resolveURL string) (string, bool) {
	const prefix = "https://huggingface.co/"
	if !strings.HasPrefix(resolveURL, prefix) {
		return "", false
	}
	rest := resolveURL[len(prefix):]
	idx := strings.Index(rest, "/resolve/main/")
	if idx < 0 {
		return "", false
	}
	ownerRepo := rest[:idx] // <owner>/<repo>
	filePath := rest[idx+len("/resolve/main/"):]
	if ownerRepo == "" || filePath == "" {
		return "", false
	}
	return filepath.Join(filepath.FromSlash(ownerRepo), filepath.FromSlash(filePath)), true
}
