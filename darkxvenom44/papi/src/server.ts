import { createServer, IncomingMessage, Server, ServerResponse } from "http";
import path from "path";
import XVideos from "./xvideos";

type JsonValue =
  | string
  | number
  | boolean
  | null
  | JsonValue[]
  | { [key: string]: JsonValue };

type RouteHandler = (
  url: URL,
  req: IncomingMessage,
) => Promise<unknown> | unknown;

class ApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

const verifiedTypes = ["women", "men", "gay", "trans"] as const;
const sortTypes = [
  "relevance",
  "uploaddate",
  "rating",
  "length",
  "views",
  "random",
] as const;
const datefTypes = [
  "today",
  "week",
  "month",
  "3month",
  "6month",
  "all",
] as const;
const durfTypes = [
  "1-3min",
  "3-10min",
  "10min_more",
  "10-20min",
  "20min_more",
  "allduration",
] as const;
const qualityTypes = ["hd", "1080P", "all"] as const;
const thumbnailTypes = [
  "auto",
  "image",
  "thumb",
  "thumb69",
  "slide",
  "slideBig",
] as const;

type ThumbnailType = (typeof thumbnailTypes)[number];

function createClient(): XVideos {
  return new XVideos();
}

function readPort(): number {
  const rawPort = process.env.PORT;
  if (!rawPort) return 3000;

  const port = Number(rawPort);
  if (!Number.isInteger(port) || port <= 0) {
    throw new Error(`Invalid PORT value: ${rawPort}`);
  }

  return port;
}

function readPage(url: URL): number {
  const rawPage = cleanQueryValue(url.searchParams.get("page") ?? "1");
  const page = Number(rawPage);

  if (!Number.isInteger(page) || page <= 0) {
    throw new ApiError(
      400,
      "INVALID_PAGE",
      "Query parameter 'page' must be an integer greater than 0.",
    );
  }

  return page;
}

function cleanQueryValue(value: string | null | undefined): string {
  return String(value ?? "")
    .trim()
    .replace(/^["']+|["']+$/g, "");
}

function readRequiredParam(url: URL, name: string): string {
  const value = cleanQueryValue(url.searchParams.get(name));

  if (!value) {
    throw new ApiError(
      400,
      "MISSING_PARAMETER",
      `Query parameter '${name}' is required.`,
    );
  }

  return value;
}

function readEnum<T extends readonly string[]>(
  url: URL,
  name: string,
  allowedValues: T,
  fallback: T[number],
): T[number] {
  const value = cleanQueryValue(url.searchParams.get(name));

  if (!value) return fallback;
  if (!allowedValues.includes(value)) {
    throw new ApiError(
      400,
      "INVALID_PARAMETER",
      `Query parameter '${name}' must be one of: ${allowedValues.join(", ")}.`,
    );
  }

  return value;
}

function readBoolean(url: URL, name: string, fallback = false): boolean {
  const rawValue = url.searchParams.get(name);

  if (rawValue === null) return fallback;
  const value = cleanQueryValue(rawValue);
  if (["1", "true", "yes"].includes(value.toLowerCase())) return true;
  if (["0", "false", "no"].includes(value.toLowerCase())) return false;

  throw new ApiError(
    400,
    "INVALID_PARAMETER",
    `Query parameter '${name}' must be true or false.`,
  );
}

function readSearchTerm(url: URL): string {
  const value = cleanQueryValue(
    url.searchParams.get("q") ?? url.searchParams.get("k"),
  );

  if (!value?.trim()) {
    throw new ApiError(
      400,
      "MISSING_PARAMETER",
      "Query parameter 'q' is required.",
    );
  }

  return value.trim();
}

function readThumbnailType(url: URL): ThumbnailType {
  const rawValue = cleanQueryValue(url.searchParams.get("type")) || "auto";
  const aliases: Record<string, ThumbnailType> = {
    poster: "image",
    wide: "thumb69",
    thumbslide: "slide",
    "thumb-slide": "slide",
    slidebig: "slideBig",
    "slide-big": "slideBig",
    thumbslidebig: "slideBig",
    "thumb-slide-big": "slideBig",
  };
  const normalizedValue =
    aliases[rawValue.toLowerCase()] ?? (rawValue as ThumbnailType);

  if (!thumbnailTypes.includes(normalizedValue)) {
    throw new ApiError(
      400,
      "INVALID_THUMBNAIL_TYPE",
      `Query parameter 'type' must be one of: ${thumbnailTypes.join(", ")}.`,
    );
  }

  return normalizedValue;
}

function readDownloadTarget(url: URL): string {
  const rawFilename = url.searchParams.get("filename")?.trim();
  const downloadDir = path.resolve(
    process.cwd(),
    process.env.DOWNLOAD_DIR ?? "downloads",
  );
  const fallbackFilename = `xvideos-${Date.now()}`;
  const filename = path
    .basename((rawFilename || fallbackFilename).replace(/\\/g, "/"))
    .replace(/[<>:"|?*]/g, "-");

  return path.join(downloadDir, filename);
}

function ensureDownloadsEnabled(): void {
  if (process.env.ENABLE_DOWNLOADS !== "true") {
    throw new ApiError(
      403,
      "DOWNLOADS_DISABLED",
      "Download endpoints are disabled. Set ENABLE_DOWNLOADS=true to enable them.",
    );
  }
}

function listRoutes(): JsonValue {
  return {
    name: "xvideos.js API",
    version: "1.0.3",
    routes: [
      "GET /health",
      "GET /fresh?page=1",
      "GET /search?q=keyword&page=1&sort=relevance&datef=all&durf=allduration&quality=all&premium=false",
      "GET /verified?type=women&page=1",
      "GET /details?url=https://www.xvideos.com/video...",
      "GET /thumbai?format=json&url=<encoded-video-url>&type=auto",
      "GET /thumbnail?format=json&url=<encoded-video-url>&type=auto",
      "GET /download/high?url=https://www.xvideos.com/video...&filename=video.mp4",
      "GET /download/low?url=https://www.xvideos.com/video...&filename=video.mp4",
      "GET /download/image?url=https://www.xvideos.com/video...&filename=thumbnail.jpg",
    ],
    notes: [
      "Download endpoints are disabled by default.",
      "Set ENABLE_DOWNLOADS=true to enable downloads.",
    ],
  };
}

function docsHtml(): string {
  return `<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>xvideos.js API Docs</title>
  <style>
    :root { color-scheme: light dark; font-family: Arial, sans-serif; }
    body { margin: 0; background: #0e1117; color: #f5f7fb; }
    main { max-width: 920px; margin: 0 auto; padding: 40px 20px; }
    h1 { font-size: 34px; margin: 0 0 8px; }
    p { color: #bac4d5; line-height: 1.6; }
    section { margin-top: 28px; }
    code, pre { background: #171c26; border: 1px solid #2a3242; border-radius: 8px; }
    code { padding: 2px 6px; }
    pre { padding: 16px; overflow: auto; color: #dce7ff; }
    a { color: #7cc7ff; }
  </style>
</head>
<body>
  <main>
    <h1>xvideos.js API</h1>
    <p>JSON API wrapper with live listing, search, verified, premium, and details endpoints.</p>
    <section>
      <h2>Endpoints</h2>
      <pre>GET /health
GET /fresh?page=1
GET /search?q=keyword&page=1&sort=relevance&datef=all&durf=allduration&quality=all&premium=false
GET /premium?page=1
GET /verified?type=women&page=1
GET /details?url=https://www.xvideos.com/video...
GET /thumbai?format=json&url=&lt;encoded-video-url&gt;&type=auto
GET /thumbnail?format=json&url=&lt;encoded-video-url&gt;&type=auto</pre>
    </section>
    <section>
      <h2>Examples</h2>
      <pre>curl "/search?q=example&page=1"
curl "/fresh?page=1"
curl "/premium?page=1"
curl "/verified?type=women&page=1"
curl "/thumbai?format=json&type=auto&url=&lt;encoded-video-url&gt;"</pre>
    </section>
    <section>
      <h2>Response Shape</h2>
      <pre>{
  "success": true,
  "data": {}
}</pre>
    </section>
  </main>
</body>
</html>`;
}

function thumbnailPayload(details: VideoDetails, requestedType: ThumbnailType) {
  const thumbnails = {
    image: details.image,
    thumb: details.files?.thumb,
    thumb69: details.files?.thumb69,
    slide: details.files?.thumbSlide,
    slideBig: details.files?.thumbSlideBig,
  };
  const priority =
    requestedType === "auto"
      ? ["image", "thumb69", "thumb", "slideBig", "slide"]
      : [requestedType];
  const type = priority.find(
    (thumbnailType) => thumbnails[thumbnailType as keyof typeof thumbnails],
  );

  if (!type) {
    throw new ApiError(
      404,
      "THUMBNAIL_NOT_FOUND",
      `No thumbnail URL was found for type '${requestedType}'.`,
    );
  }

  return {
    requested_type: requestedType,
    type,
    url: thumbnails[type as keyof typeof thumbnails],
    title: details.title,
    thumbnails,
  };
}

const thumbnailHandler: RouteHandler = async (url) =>
  thumbnailPayload(
    await createClient().details(readRequiredParam(url, "url")),
    readThumbnailType(url),
  );

const routes: Record<string, RouteHandler> = {
  "/": () => listRoutes(),
  "/health": () => ({ status: "ok" }),
  "/fresh": async (url) => createClient().fresh(readPage(url)),
  "/search": async (url) =>
    createClient().search(readSearchTerm(url), readPage(url), {
      sort: readEnum(url, "sort", sortTypes, "relevance"),
      datef: readEnum(url, "datef", datefTypes, "all"),
      durf: readEnum(url, "durf", durfTypes, "allduration"),
      quality: readEnum(url, "quality", qualityTypes, "all"),
      premium: readBoolean(url, "premium", false),
    }),
  "/verified": async (url) =>
    createClient().getVerified(
      readEnum(url, "type", verifiedTypes, "women"),
      readPage(url),
    ),
  "/details": async (url) =>
    createClient().details(readRequiredParam(url, "url")),
  "/thumbai": thumbnailHandler,
  "/thumbnail": thumbnailHandler,
  "/thumb": thumbnailHandler,
  "/download/high": async (url) => {
    ensureDownloadsEnabled();
    const filename = readDownloadTarget(url);
    const savedTo = await createClient().downloadHigh(
      readRequiredParam(url, "url"),
      filename,
    );
    return { savedTo };
  },
  "/download/low": async (url) => {
    ensureDownloadsEnabled();
    const filename = readDownloadTarget(url);
    const savedTo = await createClient().downloadLow(
      readRequiredParam(url, "url"),
      filename,
    );
    return { savedTo };
  },
  "/download/image": async (url) => {
    ensureDownloadsEnabled();
    const filename = readDownloadTarget(url);
    const savedTo = await createClient().downloadImage(
      readRequiredParam(url, "url"),
      filename,
    );
    return { savedTo };
  },
};

function sendJson(
  res: ServerResponse,
  status: number,
  payload: Record<string, unknown>,
): void {
  res.writeHead(status, {
    "Access-Control-Allow-Headers": "Content-Type",
    "Access-Control-Allow-Methods": "GET, OPTIONS",
    "Access-Control-Allow-Origin": process.env.CORS_ORIGIN ?? "*",
    "Content-Type": "application/json; charset=utf-8",
  });
  res.end(JSON.stringify(payload, null, 2));
}

function sendHtml(res: ServerResponse, html: string): void {
  res.writeHead(200, {
    "Access-Control-Allow-Headers": "Content-Type",
    "Access-Control-Allow-Methods": "GET, OPTIONS",
    "Access-Control-Allow-Origin": process.env.CORS_ORIGIN ?? "*",
    "Content-Type": "text/html; charset=utf-8",
  });
  res.end(html);
}

function messageFromError(error: unknown): string {
  if (error instanceof Error) return error.message;
  return String(error);
}

function normalizeError(error: unknown): ApiError {
  if (error instanceof ApiError) return error;

  const message = messageFromError(error);
  if (message.startsWith("Invalid URL:")) {
    return new ApiError(
      400,
      "INVALID_URL",
      `${message}. Replace VIDEO_URL with a real video URL from /fresh or /search.`,
    );
  }
  if (message.includes("Page must be an integer greater than 0")) {
    return new ApiError(400, "INVALID_PAGE", message);
  }
  if (message.includes("ECONNRESET") || message.includes("socket hang up")) {
    return new ApiError(
      503,
      "UPSTREAM_CONNECTION_RESET",
      "The upstream site reset the connection before the API could read a response.",
    );
  }

  return new ApiError(502, "UPSTREAM_ERROR", message);
}

async function handleRequest(
  req: IncomingMessage,
  res: ServerResponse,
): Promise<void> {
  if (req.method === "OPTIONS") {
    sendJson(res, 204, {});
    return;
  }

  if (req.method !== "GET") {
    sendJson(res, 405, {
      success: false,
      error: {
        code: "METHOD_NOT_ALLOWED",
        message: "Only GET requests are supported.",
      },
    });
    return;
  }

  const requestUrl = new URL(req.url ?? "/", `http://${req.headers.host}`);

  if (requestUrl.pathname === "/") {
    sendHtml(res, docsHtml());
    return;
  }

  const handler = routes[requestUrl.pathname];

  if (!handler) {
    sendJson(res, 404, {
      success: false,
      error: {
        code: "NOT_FOUND",
        message: `Route not found: ${requestUrl.pathname}`,
      },
    });
    return;
  }

  try {
    const data = await handler(requestUrl, req);
    sendJson(res, 200, { success: true, data });
  } catch (error) {
    const apiError = normalizeError(error);
    sendJson(res, apiError.status, {
      success: false,
      error: {
        code: apiError.code,
        message: apiError.message,
      },
    });
  }
}

export function createApiServer(): Server {
  return createServer(handleRequest);
}

export function startServer(
  port = readPort(),
  host = process.env.HOST ?? "0.0.0.0",
): Server {
  const server = createApiServer();

  server.listen(port, host, () => {
    console.log(`xvideos.js API listening on http://${host}:${port}`);
  });

  return server;
}

if (path.basename(process.argv[1] ?? "") === "server.js") {
  startServer();
}
