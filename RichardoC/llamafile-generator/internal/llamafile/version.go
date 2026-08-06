// Package llamafile resolves a llamafile release tag and fetches the APE
// executable from GitHub releases. Only the executable's trailer + central
// directory are held in memory permanently (a few hundred KB); the ~320 MB
// body is streamed from GitHub on each download.
package llamafile

import (
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"strings"
	"sync"
	"time"
)

// DefaultRepo is the GitHub repo hosting llamafile releases.
const DefaultRepo = "mozilla-ai/llamafile"

// Release describes a llamafile GitHub release.
type Release struct {
	Tag    string
	Assets []Asset
}

// Asset is a single release asset.
type Asset struct {
	Name string
	Size int64
	URL  string // browser_download_url
}

// ExecAsset returns the "llamafile-<tag>" APE executable asset (the ~320 MB
// one), distinguishing it from the "-thin" and ".zip" variants.
func (r Release) ExecAsset() (Asset, error) {
	want := "llamafile-" + r.Tag
	for _, a := range r.Assets {
		if a.Name == want {
			return a, nil
		}
	}
	return Asset{}, fmt.Errorf("no %q asset in release %s (assets: %s)", want, r.Tag, assetNames(r.Assets))
}

func assetNames(as []Asset) string {
	var s []string
	for _, a := range as {
		s = append(s, a.Name)
	}
	return strings.Join(s, ", ")
}

// Resolver answers release queries, with a short in-memory cache to stay
// under GitHub's 60 req/hour anonymous rate limit. The cache key is the tag
// (or "latest").
type Resolver struct {
	Repo   string
	Client *http.Client

	mu    sync.Mutex
	cache map[string]cacheEntry
}

type cacheEntry struct {
	at  time.Time
	rel Release
}

// NewResolver returns a Resolver for DefaultRepo using the given HTTP client.
func NewResolver(client *http.Client) *Resolver {
	if client == nil {
		client = http.DefaultClient
	}
	return &Resolver{Repo: DefaultRepo, Client: client, cache: map[string]cacheEntry{}}
}

// Get returns the release for the given tag, or the latest release if tag is
// "" or "latest". Results are cached for 1 hour.
func (res *Resolver) Get(ctx context.Context, tag string) (Release, error) {
	key := strings.TrimSpace(tag)
	if key == "" {
		key = "latest"
	}
	res.mu.Lock()
	if e, ok := res.cache[key]; ok && time.Since(e.at) < time.Hour {
		res.mu.Unlock()
		return e.rel, nil
	}
	res.mu.Unlock()

	url := fmt.Sprintf("https://api.github.com/repos/%s/releases", res.Repo)
	if key != "latest" {
		url += "/tags/" + key
	} else {
		url += "/latest"
	}
	req, err := http.NewRequestWithContext(ctx, "GET", url, nil)
	if err != nil {
		return Release{}, err
	}
	req.Header.Set("Accept", "application/vnd.github+json")
	resp, err := res.Client.Do(req)
	if err != nil {
		return Release{}, fmt.Errorf("github releases API: %w", err)
	}
	defer resp.Body.Close()
	if resp.StatusCode != 200 {
		return Release{}, fmt.Errorf("github releases API returned %d for tag %q", resp.StatusCode, key)
	}
	var raw struct {
		TagName string  `json:"tag_name"`
		Assets  []ghAst `json:"assets"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&raw); err != nil {
		return Release{}, fmt.Errorf("decode github release: %w", err)
	}
	rel := Release{Tag: raw.TagName}
	for _, a := range raw.Assets {
		rel.Assets = append(rel.Assets, Asset{Name: a.Name, Size: a.Size, URL: a.BrowserDownloadURL})
	}

	res.mu.Lock()
	res.cache[key] = cacheEntry{at: time.Now(), rel: rel}
	// Also cache under the resolved tag name so a later explicit lookup is free.
	res.cache[rel.Tag] = cacheEntry{at: time.Now(), rel: rel}
	res.mu.Unlock()
	return rel, nil
}

type ghAst struct {
	Name               string `json:"name"`
	Size               int64  `json:"size"`
	BrowserDownloadURL string `json:"browser_download_url"`
}

// ListRecent returns up to n recent release tags (newest first), for the
// version dropdown in the UI. Errors are tolerated by the caller.
func (res *Resolver) ListRecent(ctx context.Context, n int) ([]string, error) {
	url := fmt.Sprintf("https://api.github.com/repos/%s/releases?per_page=%d", res.Repo, n)
	req, err := http.NewRequestWithContext(ctx, "GET", url, nil)
	if err != nil {
		return nil, err
	}
	req.Header.Set("Accept", "application/vnd.github+json")
	resp, err := res.Client.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()
	if resp.StatusCode != 200 {
		return nil, fmt.Errorf("github releases API returned %d", resp.StatusCode)
	}
	var raw []struct {
		TagName string `json:"tag_name"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&raw); err != nil {
		return nil, err
	}
	tags := make([]string, 0, len(raw))
	for _, r := range raw {
		tags = append(tags, r.TagName)
	}
	return tags, nil
}
