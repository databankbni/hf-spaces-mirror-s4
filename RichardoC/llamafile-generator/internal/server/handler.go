package server

import (
	"context"
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"strings"
	"sync"
	"time"

	"llamafile-generator/internal/build"
	"llamafile-generator/internal/hf"
	"llamafile-generator/internal/llamafile"
	zipzip "llamafile-generator/internal/zip"
)

// LimitsConfig holds the v1 soft guards.
type LimitsConfig struct {
	MaxModelBytes  int64         // reject models larger than this (0 = unlimited)
	MaxConcurrent  int           // simultaneous streams (0 = unlimited)
	PerIPPerHour   int           // per-IP token bucket refills (0 = unlimited)
	RequestTimeout time.Duration // per-stream ctx timeout (0 = none)
}

// Server wires the HTTP handlers to the hf/llamafile/build packages.
type Server struct {
	Limits   LimitsConfig
	Client   *http.Client
	CacheDir string // if non-empty, cache exec + GGUFs on disk (dev-only, default off)
	Resolver *llamafile.Resolver
	Cache    *llamafile.Cache
	Fetcher  *hf.Fetcher

	sem chan struct{}
}

// New returns a Server with sensible defaults filled in.
func New(s Server) *Server {
	if s.Client == nil {
		s.Client = &http.Client{Timeout: 0}
	}
	if s.Resolver == nil {
		s.Resolver = llamafile.NewResolver(s.Client)
	}
	if s.Cache == nil {
		s.Cache = llamafile.NewCache(s.Resolver, s.Client)
		s.Cache.CacheDir = s.CacheDir
	}
	if s.Fetcher == nil {
		s.Fetcher = hf.NewFetcher(s.Client)
		s.Fetcher.CacheDir = s.CacheDir
	}
	if s.Limits.MaxConcurrent > 0 {
		s.sem = make(chan struct{}, s.Limits.MaxConcurrent)
	}
	return &s
}

// Routes returns the HTTP handler for the Space. The middleware stack is:
// withLogging (outer: request logging, per-IP counting) → withMiddleware
// (inner: rate limiting, panic recovery) → mux.
func (s *Server) Routes() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("/", s.handleIndex)
	mux.HandleFunc("/download", s.handleDownload)
	mux.HandleFunc("/api/validate", s.handleValidate)
	mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusOK)
		w.Write([]byte("ok"))
	})
	return s.withLogging(s.withMiddleware(mux))
}

// --- form values ---

type formValues struct {
	Model   string
	Version string
	Mode    string
	Mmproj  string
	Extra   string
	Custom  string
}

func readForm(r *http.Request) formValues {
	q := r.URL.Query()
	return formValues{
		Model:   strings.TrimSpace(q.Get("model")),
		Version: strings.TrimSpace(q.Get("version")),
		Mode:    strings.TrimSpace(q.Get("mode")),
		Mmproj:  strings.TrimSpace(q.Get("mmproj")),
		Extra:   q.Get("extra"),
		Custom:  q.Get("custom"),
	}
}

// --- shared planning ---

type planResult struct {
	Ref    hf.Ref
	Shape  hf.Shape
	Args   []byte
	Plan   build.Plan
	Meta   *llamafile.ExecMeta
}

// plan resolves the model + llamafile version and computes the full layout.
// It performs no streaming, so /api/validate uses it directly and /download
// uses it before committing bytes to the response.
func (s *Server) plan(ctx context.Context, f formValues) (*planResult, error) {
	if f.Model == "" {
		return nil, fmt.Errorf("no model reference provided")
	}
	r, files, err := hf.ResolveFiles(s.Client, f.Model)
	if err != nil {
		return nil, err
	}
	// Restrict to the explicit file (+ shard siblings) if the user gave one,
	// then apply the mmproj override.
	files, err = hf.RestrictToExplicit(files, hf.ExplicitFileName(r))
	if err != nil {
		return nil, err
	}
	shape, err := hf.DetectShape(files)
	if err != nil {
		return nil, err
	}
	shape, err = s.applyMmprojOverride(r, files, shape, f.Mmproj)
	if err != nil {
		return nil, err
	}
	if shape.Main == nil || shape.Main.Name == "" {
		return nil, fmt.Errorf("no main model .gguf resolved")
	}
	if s.Limits.MaxModelBytes > 0 && shape.Total > s.Limits.MaxModelBytes {
		return nil, fmt.Errorf("model is %.1f GiB, exceeds the v1 soft guard of %.1f GiB; see docs/LOCAL_BUILD.md to build locally",
			float64(shape.Total)/(1<<30), float64(s.Limits.MaxModelBytes)/(1<<30))
	}

	meta, err := s.Cache.EnsureMeta(ctx, f.Version)
	if err != nil {
		return nil, err
	}

	mode := build.ModeAuto
	if f.Mode == "custom" {
		mode = build.ModeCustom
	}
	spec := build.ArgsSpec{
		Mode:       mode,
		CustomArgs: f.Custom,
		ExtraArgs:  build.ParseExtraArgs(f.Extra),
	}
	args := build.BuildArgs(shape, spec)

	plan := build.PlanLayout(build.PlanInput{
		Exec: zipzip.ExecCentralDir{
			Size:    meta.CdirSize,
			Offset:  meta.CdirOffset,
			Records: meta.Records,
			Blob:    meta.CdirBlob,
		},
		ExecSize: meta.Size,
		Shape:    shape,
		Args:     args,
		Version:  meta.Tag,
	})
	return &planResult{Ref: r, Shape: shape, Args: args, Plan: plan, Meta: meta}, nil
}

// applyMmprojOverride adjusts shape.Mmproj based on the user's mmproj field:
//   - "" or "auto": keep the auto-detected mmproj (if any).
//   - "none" or "-": clear the mmproj.
//   - otherwise: a filename or path; look it up in the listed files and set it.
func (s *Server) applyMmprojOverride(r hf.Ref, files []hf.File, shape hf.Shape, mmproj string) (hf.Shape, error) {
	if mmproj == "" || mmproj == "auto" {
		return shape, nil
	}
	if mmproj == "none" || mmproj == "-" {
		shape.Mmproj = nil
		// Rebuild All without the mmproj, and recompute total.
		shape.All = shape.All[:0]
		if len(shape.Shards) > 0 {
			for i := range shape.Shards {
				shape.All = append(shape.All, shape.Shards[i])
			}
		} else if shape.Main != nil {
			shape.All = append(shape.All, shape.Main)
		}
		shape.Total = 0
		for _, f := range shape.All {
			shape.Total += f.Size
		}
		return shape, nil
	}
	// Find a matching file by basename (exact, then contains).
	want := mmproj
	if i := strings.LastIndex(want, "/"); i >= 0 {
		want = want[i+1:]
	}
	want = strings.ToLower(want)
	var found *hf.File
	for i := range files {
		if !hf.IsMmproj(files[i].Name) {
			continue
		}
		if strings.ToLower(files[i].Name) == want {
			f := files[i]
			found = &f
			break
		}
	}
	if found == nil {
		for i := range files {
			if hf.IsMmproj(files[i].Name) && strings.Contains(strings.ToLower(files[i].Name), want) {
				f := files[i]
				found = &f
				break
			}
		}
	}
	if found == nil {
		return shape, fmt.Errorf("no mmproj .gguf matching %q found at that path", mmproj)
	}
	shape.Mmproj = found
	// Rebuild All: main/shards first, then mmproj.
	shape.All = shape.All[:0]
	if len(shape.Shards) > 0 {
		for i := range shape.Shards {
			shape.All = append(shape.All, shape.Shards[i])
		}
	} else if shape.Main != nil {
		shape.All = append(shape.All, shape.Main)
	}
	shape.All = append(shape.All, shape.Mmproj)
	shape.Total = 0
	for _, f := range shape.All {
		shape.Total += f.Size
	}
	if shape.Kind == hf.ShapeSplit {
		// keep split kind (split + multimodal)
	} else {
		shape.Kind = hf.ShapeMultimodal
	}
	return shape, nil
}

// --- handlers ---

func (s *Server) handleIndex(w http.ResponseWriter, r *http.Request) {
	if r.URL.Path != "/" {
		http.NotFound(w, r)
		return
	}
	f := readForm(r)
	if f.Version == "" {
		f.Version = "latest"
	}
	if f.Mode == "" {
		f.Mode = "auto"
	}
	tags, _ := s.Resolver.ListRecent(r.Context(), 10)
	data := struct {
		Model, Version, Mode, Mmproj, Extra, Custom string
		Tags                                        []string
	}{
		Model: f.Model, Version: f.Version, Mode: f.Mode, Mmproj: f.Mmproj,
		Extra: f.Extra, Custom: f.Custom, Tags: tags,
	}
	w.Header().Set("Content-Type", "text/html; charset=utf-8")
	if err := uiHTML.Execute(w, data); err != nil {
		http.Error(w, "render error", http.StatusInternalServerError)
	}
}

func (s *Server) handleValidate(w http.ResponseWriter, r *http.Request) {
	f := readForm(r)
	res, err := s.plan(r.Context(), f)
	w.Header().Set("Content-Type", "application/json")
	out := map[string]any{
		"ok":    err == nil,
		"model": f.Model,
	}
	if err != nil {
		out["error"] = err.Error()
		// still emit 200 so callers can parse the body; use ok=false.
		_ = json.NewEncoder(w).Encode(out)
		return
	}
	out["version"] = res.Plan.Version
	out["shape"] = res.Shape.Label()
	out["filename"] = res.Plan.Filename
	out["total_size"] = res.Plan.TotalSize
	out["total_size_human"] = humanBytes(res.Plan.TotalSize)
	out["args"] = string(res.Args)
	files := []map[string]any{}
	for _, e := range res.Plan.Entries {
		files = append(files, map[string]any{"name": e.Name, "size": e.Size})
	}
	out["entries"] = files
	out["exec_size"] = res.Plan.ExecSize
	_ = json.NewEncoder(w).Encode(out)
}

func (s *Server) handleDownload(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet && r.Method != http.MethodHead {
		w.Header().Set("Allow", "GET, HEAD")
		http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
		return
	}
	f := readForm(r)
	ip := clientIP(r)

	ctx := r.Context()
	if s.Limits.RequestTimeout > 0 {
		var cancel context.CancelFunc
		ctx, cancel = context.WithTimeout(ctx, s.Limits.RequestTimeout)
		defer cancel()
	}

	res, err := s.plan(ctx, f)
	if err != nil {
		log.Printf("DOWNLOAD  ip=%s model=%q REJECTED error=%q", ip, f.Model, err)
		renderError(w, err)
		return
	}

	// Headers: stream as a browser file download with a known length so the
	// browser's download UI shows progress.
	w.Header().Set("Content-Type", "application/octet-stream")
	w.Header().Set("Content-Disposition", fmt.Sprintf(`attachment; filename="%s"`, res.Plan.Filename))
	w.Header().Set("Content-Length", fmt.Sprintf("%d", res.Plan.TotalSize))
	w.Header().Set("X-Content-Type-Options", "nosniff")
	w.Header().Set("Cache-Control", "no-store")

	// HEAD returns the headers only (instant preflight, no body streamed).
	if r.Method == http.MethodHead {
		log.Printf("HEAD      ip=%s model=%q version=%s shape=%s total=%d filename=%q",
			ip, f.Model, res.Plan.Version, res.Shape.Label(), res.Plan.TotalSize, res.Plan.Filename)
		w.WriteHeader(http.StatusOK)
		return
	}

	// Concurrency cap.
	if s.sem != nil {
		select {
		case s.sem <- struct{}{}:
			defer func() { <-s.sem }()
		default:
			log.Printf("DOWNLOAD  ip=%s model=%q BUSY (concurrency cap=%d)", ip, f.Model, s.Limits.MaxConcurrent)
			renderError(w, fmt.Errorf("server is busy with %d concurrent downloads; please retry shortly", s.Limits.MaxConcurrent))
			return
		}
	}

	log.Printf("DOWNLOAD  ip=%s model=%q version=%s shape=%s total=%d (%.2f GiB) filename=%q — streaming...",
		ip, f.Model, res.Plan.Version, res.Shape.Label(), res.Plan.TotalSize, float64(res.Plan.TotalSize)/(1<<30), res.Plan.Filename)

	streamStart := time.Now()
	st := &build.Streamer{
		Fetcher:      s.Fetcher,
		OpenExecBody: s.Cache.OpenBody,
		Owner:        res.Ref.Owner,
		Repo:         res.Ref.Repo,
	}
	if err := st.Stream(ctx, w, &res.Plan); err != nil {
		// Best effort: the headers (and many bytes) are already sent; we can
		// only log. The client will see a truncated download.
		log.Printf("DOWNLOAD  ip=%s model=%q STREAM_ERROR: %v", ip, f.Model, err)
	} else {
		log.Printf("DOWNLOAD  ip=%s model=%q COMPLETE total=%d duration=%s",
			ip, f.Model, res.Plan.TotalSize, time.Since(streamStart).Round(time.Millisecond))
	}
}

// --- helpers ---

func renderError(w http.ResponseWriter, err error) {
	w.Header().Set("Content-Type", "text/html; charset=utf-8")
	w.WriteHeader(http.StatusBadRequest)
	_ = errorHTML.Execute(w, map[string]string{"Message": err.Error()})
}

func humanBytes(n int64) string {
	switch {
	case n >= 1<<30:
		return fmt.Sprintf("%.2f GiB", float64(n)/(1<<30))
	case n >= 1<<20:
		return fmt.Sprintf("%.2f MiB", float64(n)/(1<<20))
	case n >= 1<<10:
		return fmt.Sprintf("%.2f KiB", float64(n)/(1<<10))
	default:
		return fmt.Sprintf("%d B", n)
	}
}

// withMiddleware adds a per-IP rate limiter and a recovery panic handler.
func (s *Server) withMiddleware(h http.Handler) http.Handler {
	var ipMu sync.Mutex
	ipBuckets := map[string]*ipBucket{}
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		defer func() {
			if rec := recover(); rec != nil {
				http.Error(w, "internal error", http.StatusInternalServerError)
			}
		}()
		if s.Limits.PerIPPerHour > 0 && strings.HasPrefix(r.URL.Path, "/download") {
			ip := clientIP(r)
			ipMu.Lock()
			b := ipBuckets[ip]
			if b == nil {
				b = &ipBucket{tokens: float64(s.Limits.PerIPPerHour), capacity: float64(s.Limits.PerIPPerHour)}
				ipBuckets[ip] = b
			}
			refill := float64(s.Limits.PerIPPerHour) * time.Since(b.last).Hours()
			b.tokens = min(b.capacity, b.tokens+refill)
			b.last = time.Now()
			allowed := b.tokens >= 1
			if allowed {
				b.tokens--
			}
			ipMu.Unlock()
			if !allowed {
				log.Printf("DOWNLOAD  ip=%s RATE_LIMITED (per-IP cap=%d/h)", ip, s.Limits.PerIPPerHour)
				renderError(w, fmt.Errorf("per-IP rate limit reached; please wait and retry"))
				return
			}
		}
		h.ServeHTTP(w, r)
	})
}

type ipBucket struct {
	tokens, capacity float64
	last             time.Time
}

func clientIP(r *http.Request) string {
	if h := r.Header.Get("X-Forwarded-For"); h != "" {
		if i := strings.Index(h, ","); i >= 0 {
			return strings.TrimSpace(h[:i])
		}
		return strings.TrimSpace(h)
	}
	// strip port
	host := r.RemoteAddr
	if i := strings.LastIndex(host, ":"); i >= 0 {
		host = host[:i]
	}
	return host
}

func min(a, b float64) float64 {
	if a < b {
		return a
	}
	return b
}
