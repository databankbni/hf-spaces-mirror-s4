// Package hf talks to the Hugging Face Hub: it parses a model reference,
// lists GGUF files in a repo (or subdirectory) via the tree API, and detects
// the model shape (single / split / multimodal).
package hf

import (
	"encoding/json"
	"fmt"
	"net/http"
	"net/url"
	"strings"
)

// File is a GGUF file discovered in a Hugging Face repo.
type File struct {
	// Path is the file path relative to the repo root, as returned by the
	// tree API (e.g. "BF16/Qwen3-32B-BF16-00001-of-00002.gguf"). Used in the
	// resolve URL.
	Path string
	// Name is the basename (e.g. "Qwen3-32B-BF16-00001-of-00002.gguf").
	// Used as the ZIP entry name (junk-paths, like zipalign -j).
	Name string
	// Size is the file size in bytes (the real LFS size, from the tree API).
	Size int64
}

// ResolveURL returns the canonical download URL for the file:
// https://huggingface.co/<owner>/<repo>/resolve/main/<path>
func (f File) ResolveURL(owner, repo string) string {
	return fmt.Sprintf("https://huggingface.co/%s/%s/resolve/main/%s", owner, repo, f.Path)
}

// ShapeKind classifies a model's file layout.
type ShapeKind string

const (
	ShapeSingle     ShapeKind = "single"
	ShapeSplit      ShapeKind = "split"
	ShapeMultimodal ShapeKind = "multimodal" // single main + mmproj
	// split + multimodal is represented as ShapeSplit with Mmproj != nil.
)

// Shape is the detected layout of a model reference.
type Shape struct {
	Kind    ShapeKind
	Main    *File   // the -m target (single file, or shard 00001 for splits)
	Shards  []*File // all shards, in order (only for ShapeSplit)
	Mmproj  *File   // the --mmproj target, if a mmproj gguf was found
	All     []*File // every file to embed (shards or main, plus mmproj)
	Total   int64   // sum of All sizes
}

// Label returns a human description of the shape.
func (s Shape) Label() string {
	switch {
	case s.Kind == ShapeSplit && s.Mmproj != nil:
		return "split + multimodal"
	case s.Kind == ShapeSplit:
		return fmt.Sprintf("split (%d shards)", len(s.Shards))
	case s.Mmproj != nil:
		return "multimodal"
	default:
		return "single"
	}
}

// FilenameBase returns the base name (without .gguf, and without a
// -00001-of-NNNNN shard suffix) used to derive the .llamafile filename.
func (s Shape) FilenameBase() string {
	base := strings.TrimSuffix(s.Main.Name, ".gguf")
	base = shardSuffixRe.ReplaceAllString(base, "")
	return base
}

// --- Model reference parsing ---

// Ref is a parsed Hugging Face model reference.
type Ref struct {
	Owner string
	Repo  string
	Path  string // may be "" (root), a subdirectory, or a single .gguf file
}

func (r Ref) String() string {
	if r.Path == "" {
		return r.Owner + "/" + r.Repo
	}
	return r.Owner + "/" + r.Repo + "/" + r.Path
}

// ParseRef accepts any of:
//
//	owner/repo
//	owner/repo:path/file.gguf
//	owner/repo/subdir
//	owner/repo/subdir/file.gguf
//	https://huggingface.co/<owner>/<repo>
//	https://huggingface.co/<owner>/<repo>/resolve/main/<path>
//	https://huggingface.co/<owner>/<repo>/tree/main/<path>
//	https://huggingface.co/<owner>/<repo>/blob/main/<path>
func ParseRef(s string) (Ref, error) {
	s = strings.TrimSpace(s)
	if s == "" {
		return Ref{}, fmt.Errorf("empty model reference")
	}
	// Strip scheme + host.
	if strings.HasPrefix(s, "http://") || strings.HasPrefix(s, "https://") {
		u, err := url.Parse(s)
		if err != nil || u.Host == "" {
			return Ref{}, fmt.Errorf("invalid URL: %q", s)
		}
		if u.Host != "huggingface.co" && u.Host != "hf.co" {
			return Ref{}, fmt.Errorf("not a huggingface.co URL: %q", s)
		}
		s = strings.TrimPrefix(u.EscapedPath(), "/")
	}

	// Replace :path separator with / for uniform handling (HF allows owner/repo:path).
	s = strings.ReplaceAll(s, ":", "/")

	// Strip the /resolve/main/, /tree/main/, /blob/main/ segment.
	for _, seg := range []string{"/resolve/main/", "/tree/main/", "/blob/main/"} {
		if i := strings.Index(s, seg); i >= 0 {
			s = s[:i] + "/" + s[i+len(seg):]
		}
	}

	parts := strings.Split(strings.Trim(s, "/"), "/")
	if len(parts) < 2 || parts[0] == "" || parts[1] == "" {
		return Ref{}, fmt.Errorf("cannot parse owner/repo from %q", s)
	}
	ref := Ref{Owner: parts[0], Repo: parts[1]}
	if len(parts) > 2 {
		ref.Path = strings.Join(parts[2:], "/")
	}
	return ref, nil
}

// --- Tree API ---

type treeEntry struct {
	Type string `json:"type"`
	Path string `json:"path"`
	Size int64  `json:"size"`
}

// ListGGUFs lists the .gguf files in the given directory of a repo (or at the
// repo root if dirPath is empty), non-recursively, via the HF tree API. The
// returned files carry the real LFS size.
func ListGGUFs(client *http.Client, owner, repo, dirPath string) ([]File, error) {
	all, err := ListAllFiles(client, owner, repo, dirPath)
	if err != nil {
		return nil, err
	}
	var ggufs []File
	for _, f := range all {
		if strings.HasSuffix(f.Name, ".gguf") {
			ggufs = append(ggufs, f)
		}
	}
	return ggufs, nil
}

// ListAllFiles lists ALL files in the given directory of a repo (or at the
// repo root if dirPath is empty), non-recursively, via the HF tree API. Used
// by DetectShape to give helpful error messages when no .gguf files are found
// (e.g. the user pointed at a safetensors repo instead of a -GGUF repo).
func ListAllFiles(client *http.Client, owner, repo, dirPath string) ([]File, error) {
	u := fmt.Sprintf("https://huggingface.co/api/models/%s/%s/tree/main", owner, repo)
	if dirPath != "" {
		u += "/" + dirPath
	}
	req, err := http.NewRequest("GET", u, nil)
	if err != nil {
		return nil, err
	}
	req.Header.Set("Accept", "application/json")
	resp, err := client.Do(req)
	if err != nil {
		return nil, fmt.Errorf("huggingface tree API: %w", err)
	}
	defer resp.Body.Close()
	if resp.StatusCode == 404 {
		return nil, fmt.Errorf("not found on Hugging Face: %s/%s", owner, repo)
	}
	if resp.StatusCode != 200 {
		return nil, fmt.Errorf("huggingface tree API returned %d for %s/%s", resp.StatusCode, owner, repo)
	}
	var entries []treeEntry
	if err := json.NewDecoder(resp.Body).Decode(&entries); err != nil {
		return nil, fmt.Errorf("decode tree API response: %w", err)
	}
	var files []File
	for _, e := range entries {
		if e.Type != "file" {
			continue
		}
		files = append(files, File{
			Path: e.Path,
			Name: baseName(e.Path),
			Size: e.Size,
		})
	}
	return files, nil
}

// IsSafetensors reports whether a filename is a .safetensors model weights file.
func IsSafetensors(name string) bool {
	return strings.HasSuffix(strings.ToLower(name), ".safetensors") ||
		strings.Contains(name, ".safetensors-")
}

// IsBinModel reports whether a filename looks like a PyTorch .bin model file.
func IsBinModel(name string) bool {
	return strings.HasSuffix(strings.ToLower(name), ".bin") &&
		(strings.Contains(strings.ToLower(name), "pytorch") ||
			strings.Contains(strings.ToLower(name), "model"))
}

func baseName(p string) string {
	if i := strings.LastIndex(p, "/"); i >= 0 {
		return p[i+1:]
	}
	return p
}
