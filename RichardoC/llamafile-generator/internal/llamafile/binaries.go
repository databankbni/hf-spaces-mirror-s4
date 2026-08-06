package llamafile

import (
	"context"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
	"path/filepath"
	"sync"

	"llamafile-generator/internal/zip"
)

// ExecMeta is the cached, parseable metadata for an APE executable: its size
// and the verbatim central-directory blob to merge into the output. The
// ~320 MB body is NOT cached; it is streamed from GitHub per download.
type ExecMeta struct {
	Tag        string
	Size       int64 // total exec size in bytes
	AssetURL   string
	CdirOffset int64
	CdirSize   int64
	Records    int64
	CdirBlob   []byte
}

// Cache holds ExecMeta keyed by tag, populated on first use. If CacheDir is
// non-empty, the full APE executable body (~320 MB) is also cached on disk at
// <CacheDir>/llamafile-<tag> so repeated local-development requests don't
// re-download from GitHub.
type Cache struct {
	Resolver *Resolver
	Client   *http.Client
	CacheDir string // if non-empty, cache exec body on disk (dev-only, default off)

	mu       sync.Mutex
	meta     map[string]*ExecMeta
	pending  map[string]*sync.Once // guards one meta fetch per tag
}

// NewCache returns a Cache using the given resolver and HTTP client.
func NewCache(resolver *Resolver, client *http.Client) *Cache {
	if client == nil {
		client = http.DefaultClient
	}
	return &Cache{
		Resolver: resolver,
		Client:   client,
		meta:     map[string]*ExecMeta{},
		pending:  map[string]*sync.Once{},
	}
}

// EnsureMeta returns the cached ExecMeta for the tag (resolving "latest"),
// fetching the exec trailer + central directory from GitHub if needed. Only
// a few hundred KB are transferred and held in memory.
func (c *Cache) EnsureMeta(ctx context.Context, tag string) (*ExecMeta, error) {
	rel, err := c.Resolver.Get(ctx, tag)
	if err != nil {
		return nil, err
	}
	asset, err := rel.ExecAsset()
	if err != nil {
		return nil, err
	}
	key := rel.Tag

	c.mu.Lock()
	if m, ok := c.meta[key]; ok {
		c.mu.Unlock()
		return m, nil
	}
	once, ok := c.pending[key]
	if !ok {
		once = &sync.Once{}
		c.pending[key] = once
	}
	c.mu.Unlock()

	var ferr error
	once.Do(func() {
		log.Printf("exec_meta: fetching from GitHub (tag=%s, url=%s)", key, asset.URL)
		m, err := fetchMeta(ctx, c.Client, key, asset)
		if err != nil {
			ferr = err
			return
		}
		log.Printf("exec_meta: cached in memory (tag=%s, size=%d, records=%d)", key, m.Size, m.Records)
		c.mu.Lock()
		c.meta[key] = m
		c.mu.Unlock()
	})
	if ferr != nil {
		return nil, ferr
	}
	c.mu.Lock()
	defer c.mu.Unlock()
	return c.meta[key], nil
}

func fetchMeta(ctx context.Context, client *http.Client, tag string, asset Asset) (*ExecMeta, error) {
	size := asset.Size
	if size <= 0 {
		// Fall back to a HEAD to discover the size.
		req, err := http.NewRequestWithContext(ctx, "HEAD", asset.URL, nil)
		if err != nil {
			return nil, err
		}
		resp, err := client.Do(req)
		if err != nil {
			return nil, fmt.Errorf("HEAD exec asset: %w", err)
		}
		resp.Body.Close()
		if resp.ContentLength <= 0 {
			return nil, fmt.Errorf("could not determine exec size for %s", asset.URL)
		}
		size = resp.ContentLength
	}

	// Fetch the last 64KB (or the whole file if smaller) for EOCD parsing.
	trailerLen := int64(65536)
	if size < trailerLen {
		trailerLen = size
	}
	trailer, err := rangeFetch(ctx, client, asset.URL, size-trailerLen, size)
	if err != nil {
		return nil, fmt.Errorf("fetch exec trailer: %w", err)
	}
	cdir, err := zip.ParseExecTrailer(trailer, size-trailerLen, size)
	if err != nil {
		return nil, fmt.Errorf("parse exec trailer: %w", err)
	}
	// Fetch the central-directory blob.
	blob, err := rangeFetch(ctx, client, asset.URL, cdir.Offset, cdir.Offset+cdir.Size)
	if err != nil {
		return nil, fmt.Errorf("fetch exec central directory: %w", err)
	}
	if int64(len(blob)) != cdir.Size {
		return nil, fmt.Errorf("exec cdir short read: got %d want %d", len(blob), cdir.Size)
	}
	cdir.Blob = blob
	return &ExecMeta{
		Tag:        tag,
		Size:       size,
		AssetURL:   asset.URL,
		CdirOffset: cdir.Offset,
		CdirSize:   cdir.Size,
		Records:    cdir.Records,
		CdirBlob:   blob,
	}, nil
}

// rangeFetch returns bytes [start, end) of url as a full slice. end must be <= size.
func rangeFetch(ctx context.Context, client *http.Client, url string, start, end int64) ([]byte, error) {
	req, err := http.NewRequestWithContext(ctx, "GET", url, nil)
	if err != nil {
		return nil, err
	}
	req.Header.Set("Range", fmt.Sprintf("bytes=%d-%d", start, end-1))
	req.Header.Set("Accept-Encoding", "identity")
	resp, err := client.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusPartialContent {
		return nil, fmt.Errorf("range fetch %s: expected 206, got %d", url, resp.StatusCode)
	}
	out := make([]byte, 0, end-start)
	buf := make([]byte, 32*1024)
	for {
		n, err := resp.Body.Read(buf)
		if n > 0 {
			out = append(out, buf[:n]...)
		}
		if err == io.EOF {
			break
		}
		if err != nil {
			return nil, err
		}
	}
	return out, nil
}

// OpenBody opens a stream over the full APE executable body for streaming to
// a client. The caller must close the returned ReadCloser.
//
// If CacheDir is set, a cache hit reads from disk instead of GitHub, and a
// cache miss downloads the full body to <CacheDir>/llamafile-<tag> first, then
// opens that file. This adds a one-time download-to-disk delay on the first
// request for each version; subsequent requests are instant.
func (c *Cache) OpenBody(ctx context.Context, tag string) (io.ReadCloser, int64, error) {
	m, err := c.EnsureMeta(ctx, tag)
	if err != nil {
		return nil, 0, err
	}

	if c.CacheDir != "" {
		path := filepath.Join(c.CacheDir, "llamafile-"+m.Tag)
		if fi, err := os.Stat(path); err == nil && fi.Size() == m.Size {
			log.Printf("exec_body: cache HIT (tag=%s, %d bytes from %s)", m.Tag, m.Size, path)
			f, err := os.Open(path)
			if err == nil {
				return f, m.Size, nil
			}
		}
		log.Printf("exec_body: cache MISS (tag=%s, downloading %d bytes from GitHub)", m.Tag, m.Size)
		if err := c.downloadBodyToCache(ctx, m, path); err != nil {
			return nil, 0, fmt.Errorf("cache exec body: %w", err)
		}
		log.Printf("exec_body: cache STORED (tag=%s, %d bytes → %s)", m.Tag, m.Size, path)
		f, err := os.Open(path)
		if err != nil {
			return nil, 0, err
		}
		return f, m.Size, nil
	}

	log.Printf("exec_body: streaming from GitHub (tag=%s, %d bytes, no cache)", m.Tag, m.Size)
	req, err := http.NewRequestWithContext(ctx, "GET", m.AssetURL, nil)
	if err != nil {
		return nil, 0, err
	}
	req.Header.Set("Accept-Encoding", "identity")
	resp, err := c.Client.Do(req)
	if err != nil {
		return nil, 0, fmt.Errorf("fetch exec body: %w", err)
	}
	if resp.StatusCode != http.StatusOK {
		resp.Body.Close()
		return nil, 0, fmt.Errorf("fetch exec body: expected 200, got %d", resp.StatusCode)
	}
	return resp.Body, m.Size, nil
}

// downloadBodyToCache downloads the full APE executable body to cachePath
// (via a .tmp file + atomic rename).
func (c *Cache) downloadBodyToCache(ctx context.Context, m *ExecMeta, cachePath string) error {
	if err := os.MkdirAll(filepath.Dir(cachePath), 0o755); err != nil {
		return err
	}
	tmp := cachePath + ".tmp"
	out, err := os.Create(tmp)
	if err != nil {
		return err
	}
	diskDone := false
	defer func() {
		if !diskDone {
			out.Close()
			os.Remove(tmp)
		}
	}()

	req, err := http.NewRequestWithContext(ctx, "GET", m.AssetURL, nil)
	if err != nil {
		return err
	}
	req.Header.Set("Accept-Encoding", "identity")
	resp, err := c.Client.Do(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return fmt.Errorf("expected 200, got %d", resp.StatusCode)
	}
	if _, err := io.CopyBuffer(out, resp.Body, make([]byte, 1<<20)); err != nil {
		return err
	}
	if err := out.Close(); err != nil {
		return err
	}
	diskDone = true
	if err := os.Rename(tmp, cachePath); err != nil {
		os.Remove(tmp)
	}
	return nil
}
