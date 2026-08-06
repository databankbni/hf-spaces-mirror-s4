const http = require("node:http");
const fs = require("node:fs/promises");
const path = require("node:path");

const host = process.env.HOST || "127.0.0.1";
const port = Number(process.env.PORT || 9999);
const root = __dirname;

const mimeTypes = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".svg": "image/svg+xml",
  ".ico": "image/x-icon",
};

function send(res, status, body, type = "text/plain; charset=utf-8") {
  res.writeHead(status, {
    "Content-Type": type,
    "Cache-Control": "no-store",
  });
  res.end(body);
}

function safeTarget(pathname) {
  const requested = pathname === "/" ? "/index.html" : pathname;
  const target = path.resolve(root, `.${decodeURIComponent(requested)}`);
  const insideRoot = target === root || target.startsWith(`${root}${path.sep}`);
  return insideRoot ? target : null;
}

const server = http.createServer(async (req, res) => {
  try {
    const url = new URL(req.url || "/", `http://${req.headers.host}`);
    const target = safeTarget(url.pathname);

    if (!target) {
      send(res, 403, "Forbidden");
      return;
    }

    const stat = await fs.stat(target);
    const file = stat.isDirectory() ? path.join(target, "index.html") : target;
    const body = await fs.readFile(file);
    send(res, 200, body, mimeTypes[path.extname(file)] || "application/octet-stream");
  } catch (error) {
    const status = error && error.code === "ENOENT" ? 404 : 500;
    send(res, status, status === 404 ? "Not found" : "Server error");
  }
});

server.listen(port, host, () => {
  console.log(`XVideos API Browser running at http://${host}:${port}`);
});
