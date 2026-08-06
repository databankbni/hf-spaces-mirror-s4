// Command llamafile-generator is the HTTP server: a simple web page that
// streams a runnable llamafile built on the fly from a Hugging Face model
// reference. Run it with:
//
//	LLAMAFILE_GEN_ADDR=:7860 go run .
package main

import (
	"log"
	"net/http"
	"os"
	"strconv"
	"time"

	"llamafile-generator/internal/server"
)

func main() {
	addr := os.Getenv("LLAMAFILE_GEN_ADDR")
	if addr == "" {
		addr = ":7860" // Hugging Face Spaces default app_port
	}

	// One shared HTTP client with a long timeout for upstream fetches (GGUFs
	// can be many GB). Per-request deadlines are enforced via context in the
	// handler, not the client.
	client := &http.Client{Timeout: 0, Transport: &http.Transport{
		MaxIdleConns:        100,
		MaxIdleConnsPerHost: 16,
		IdleConnTimeout:     90 * time.Second,
	}}

	maxModelBytes := envInt64("LLAMAFILE_GEN_MAX_MODEL_BYTES", 50*1<<30) // 50 GiB
	maxConcurrent := envInt("LLAMAFILE_GEN_MAX_CONCURRENT", 2)
	perIPPerHour := envInt("LLAMAFILE_GEN_PER_IP_PER_HOUR", 5)
	reqTimeout := envDuration("LLAMAFILE_GEN_REQUEST_TIMEOUT", 30*time.Minute)
	cacheDir := os.Getenv("LLAMAFILE_GEN_CACHE_DIR") // empty = no disk cache (default)

	srv := server.New(server.Server{
		Client:   client,
		CacheDir: cacheDir,
		Limits: server.LimitsConfig{
			MaxModelBytes:  maxModelBytes,
			MaxConcurrent:  maxConcurrent,
			PerIPPerHour:   perIPPerHour,
			RequestTimeout: reqTimeout,
		},
	})

	// The server package handles all request logging (including client IP,
	// download metadata, rate-limit rejections, etc.) via its middleware.
	h := srv.Routes()

	log.Printf("llamafile-generator listening on %s (maxModel=%.1fGiB maxConcurrent=%d perIP/h=%d cacheDir=%q)",
		addr, float64(maxModelBytes)/(1<<30), maxConcurrent, perIPPerHour, cacheDir)
	hs := &http.Server{
		Addr:              addr,
		Handler:           h,
		ReadHeaderTimeout: 15 * time.Second,
		// No WriteTimeout — streaming downloads can legitimately take many
		// minutes for large models.
	}
	if err := hs.ListenAndServe(); err != nil && err != http.ErrServerClosed {
		log.Fatalf("server: %v", err)
	}
}

// requestLogger and statusWriter have moved into the server package
// (internal/server/middleware.go) so they can access clientIP and download
// context.

func envInt64(k string, def int64) int64 {
	if v := os.Getenv(k); v != "" {
		if n, err := strconv.ParseInt(v, 10, 64); err == nil {
			return n
		}
	}
	return def
}

func envInt(k string, def int) int {
	if v := os.Getenv(k); v != "" {
		if n, err := strconv.Atoi(v); err == nil {
			return n
		}
	}
	return def
}

func envDuration(k string, def time.Duration) time.Duration {
	if v := os.Getenv(k); v != "" {
		if d, err := time.ParseDuration(v); err == nil {
			return d
		}
	}
	return def
}
