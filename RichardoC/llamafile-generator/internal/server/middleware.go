package server

import (
	"fmt"
	"log"
	"net/http"
	"sort"
	"strings"
	"sync"
	"time"
)

// statusWriter wraps http.ResponseWriter to capture the status code and the
// number of bytes written to the body. This is used by the request logger to
// report download sizes and by the download handler to detect short writes.
type statusWriter struct {
	http.ResponseWriter
	status    int
	bytes     int64
	hijacked  bool
}

func (s *statusWriter) WriteHeader(code int) {
	if s.status == 0 {
		s.status = code
	}
	s.ResponseWriter.WriteHeader(code)
}

func (s *statusWriter) Write(p []byte) (int, error) {
	if s.status == 0 {
		s.status = 200
	}
	n, err := s.ResponseWriter.Write(p)
	s.bytes += int64(n)
	return n, err
}

// requestLogEntry holds structured data about a request, used for logging.
type requestLogEntry struct {
	ip       string
	method   string
	path     string
	status   int
	bytes    int64
	duration time.Duration
	// download-specific (set by handleDownload via context):
	model    string
	version  string
	shape    string
	total    int64
	filename string
}

// ipCounter tracks per-IP request counts for the periodic top-callers summary.
type ipCounter struct {
	mu      sync.Mutex
	counts  map[string]int
	started time.Time
}

func newIPCounter() *ipCounter {
	return &ipCounter{counts: map[string]int{}, started: time.Now()}
}

func (c *ipCounter) inc(ip string) {
	c.mu.Lock()
	c.counts[ip]++
	c.mu.Unlock()
}

// summary logs and resets the top callers since the last summary.
func (c *ipCounter) summary() {
	c.mu.Lock()
	if len(c.counts) == 0 {
		c.mu.Unlock()
		return
	}
	type kv struct {
		ip    string
		count int
	}
	var entries []kv
	total := 0
	for ip, n := range c.counts {
		entries = append(entries, kv{ip, n})
		total += n
	}
	c.counts = map[string]int{}
	c.mu.Unlock()

	sort.Slice(entries, func(i, j int) bool { return entries[i].count > entries[j].count })
	top := entries
	if len(top) > 10 {
		top = top[:10]
	}
	elapsed := time.Since(c.started)
	var parts []string
	for _, e := range top {
		parts = append(parts, fmt.Sprintf("%s=%d", e.ip, e.count))
	}
	log.Printf("top_callers %d requests in %s: %s", total, elapsed.Round(time.Second), strings.Join(parts, " "))
	c.started = time.Now()
}

// withLogging wraps the handler with structured request logging, per-IP
// request counting, and a periodic top-callers summary. Every log line
// includes the client IP so you can grep for bulk senders.
//
// Download requests (/download) are logged in detail by handleDownload
// itself (model, version, shape, size, bytes sent, completion status). This
// middleware handles the general request log for all other paths, plus the
// per-IP counter and periodic summary for ALL requests (including downloads).
func (s *Server) withLogging(h http.Handler) http.Handler {
	counter := newIPCounter()

	// Periodic top-callers summary every 10 minutes.
	go func() {
		t := time.NewTicker(10 * time.Minute)
		defer t.Stop()
		for range t.C {
			counter.summary()
		}
	}()

	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		t0 := time.Now()
		ip := clientIP(r)
		counter.inc(ip)

		sw := &statusWriter{ResponseWriter: w, status: 0}
		h.ServeHTTP(sw, r)

		// Don't log healthz — it's noisy and useless.
		if r.URL.Path == "/healthz" {
			return
		}

		// Downloads are logged in detail by handleDownload. Skip the generic
		// log line to avoid double-logging.
		if r.URL.Path == "/download" {
			return
		}

		dur := time.Since(t0)
		status := sw.status
		if status == 0 {
			status = 200
		}

		log.Printf("%-8s  ip=%s %s %d %dB %s",
			r.Method, ip, r.URL.Path, status, sw.bytes, dur)
	})
}

// (Downloads are logged in detail by handleDownload itself.)
