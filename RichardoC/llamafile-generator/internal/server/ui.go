// Package server serves the web UI and the streaming download endpoint.
// The primary interface is a simple server-rendered HTML form at GET /; the
// form submits to GET /download?... which streams the llamafile as a browser
// file download. GET /api/validate?... returns the same plan as JSON for
// power users / preflight.
package server

import (
	"embed"
	"html/template"
)

//go:embed ui.html
var uiFS embed.FS

// uiHTML is the parsed form template.
var uiHTML = template.Must(template.ParseFS(uiFS, "ui.html"))

// errorHTML is the parsed error-page template.
var errorHTML = template.Must(template.New("error").Parse(errorPageHTML))

// errorPageHTML is a minimal styled page for validation/download errors, with
// a link back to the form. It matches the form's styling.
const errorPageHTML = `<!DOCTYPE html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>llamafile-generator — error</title>
<style>
  :root { color-scheme: light dark; }
  body { font: 16px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
         max-width: 720px; margin: 2rem auto; padding: 0 1rem; color: #222; }
  h1 { font-size: 1.3rem; }
  .box { padding: 1rem 1.25rem; border-radius: 8px; background: #fef2f2;
         border: 1px solid #fecaca; color: #991b1b; }
  pre { white-space: pre-wrap; word-break: break-word; margin: .5rem 0 0; }
  a { color: #2563eb; }
  @media (prefers-color-scheme: dark) {
    body { color: #e5e7eb; }
    .box { background: #450a0a; border-color: #7f1d1d; color: #fecaca; }
  }
</style></head><body>
  <h1>🦙 llamafile-generator</h1>
  <div class="box">
    <strong>Couldn’t build that llamafile.</strong>
    <pre>{{.Message}}</pre>
  </div>
  <p>← <a href="/">Back to the form</a></p>
  <p class="help">⚠️ Downloads are generated on demand and are not stored.</p>
</body></html>`
