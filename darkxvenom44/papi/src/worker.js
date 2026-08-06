const BASE_URL = "https://www.xvideos.com";
const PROXY_BASE_URL = "https://api.codetabs.com/v1/proxy?quest=";
const READER_BASE_URL = "https://r.jina.ai/";
const TRANSIENT_STATUS_CODES = new Set([408, 425, 429, 500, 502, 503, 504]);
const VERIFIED_PATHS = {
  women: "/verified/videos",
  men: "/verified-men/videos",
  gay: "/verified-gay/videos",
  trans: "/verified-trans/videos",
};
const SORT_TYPES = new Set([
  "relevance",
  "uploaddate",
  "rating",
  "length",
  "views",
  "random",
]);
const DATE_FILTERS = new Set([
  "today",
  "week",
  "month",
  "3month",
  "6month",
  "all",
]);
const DURATION_FILTERS = new Set([
  "1-3min",
  "3-10min",
  "10min_more",
  "10-20min",
  "20min_more",
  "allduration",
]);
const QUALITY_FILTERS = new Set(["hd", "1080P", "all"]);
const DOWNLOAD_QUALITIES = new Set(["high", "low", "hls"]);
const THUMBNAIL_TYPES = new Set([
  "auto",
  "image",
  "thumb",
  "thumb69",
  "slide",
  "slideBig",
]);
const THUMBNAIL_TYPE_ALIASES = {
  poster: "image",
  wide: "thumb69",
  thumbslide: "slide",
  "thumb-slide": "slide",
  slidebig: "slideBig",
  "slide-big": "slideBig",
  thumbslidebig: "slideBig",
  "thumb-slide-big": "slideBig",
};

const CORS_HEADERS = {
  "Access-Control-Allow-Headers": "Content-Type",
  "Access-Control-Allow-Methods": "GET, OPTIONS",
  "Access-Control-Allow-Origin": "*",
};

const UPSTREAM_HEADERS = {
  accept: "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
  "accept-language": "en-US,en;q=0.9",
  "cache-control": "no-cache",
  pragma: "no-cache",
  referer: `${BASE_URL}/`,
  "user-agent":
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36",
};

class ApiError extends Error {
  constructor(status, code, message) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

function cleanText(value) {
  return String(value ?? "")
    .replace(/\s+/g, " ")
    .trim();
}

function absoluteUrl(path) {
  if (!path || path === "Unknown") return "Unknown";
  return new URL(path, BASE_URL).toString();
}

function json(status, payload) {
  return new Response(JSON.stringify(payload, null, 2), {
    status,
    headers: {
      ...CORS_HEADERS,
      "Content-Type": "application/json; charset=utf-8",
    },
  });
}

function html(payload) {
  return new Response(payload, {
    status: 200,
    headers: {
      ...CORS_HEADERS,
      "Content-Type": "text/html; charset=utf-8",
    },
  });
}

function success(data) {
  return json(200, { success: true, data });
}

function failure(error) {
  if (error instanceof ApiError) {
    return json(error.status, {
      success: false,
      error: {
        code: error.code,
        message: error.message,
      },
    });
  }

  return json(502, {
    success: false,
    error: {
      code: "UPSTREAM_ERROR",
      message: error instanceof Error ? error.message : String(error),
    },
  });
}

function readPage(url) {
  const page = Number(cleanQueryValue(url.searchParams.get("page") ?? "1"));

  if (!Number.isInteger(page) || page <= 0) {
    throw new ApiError(
      400,
      "INVALID_PAGE",
      "Query parameter 'page' must be an integer greater than 0.",
    );
  }

  return page;
}

function cleanQueryValue(value) {
  return String(value ?? "")
    .trim()
    .replace(/^["']+|["']+$/g, "");
}

function readRequiredParam(url, name) {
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

function readEnum(url, name, allowedValues, fallback) {
  const value = cleanQueryValue(url.searchParams.get(name));

  if (!value) return fallback;
  if (!allowedValues.has(value)) {
    throw new ApiError(
      400,
      "INVALID_PARAMETER",
      `Query parameter '${name}' must be one of: ${Array.from(allowedValues).join(", ")}.`,
    );
  }

  return value;
}

function readBoolean(url, name, fallback = false) {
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

function readSearchTerm(url) {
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

function readDownloadQuality(url, fallback = "high") {
  const value = (
    cleanQueryValue(url.searchParams.get("quality")) || fallback
  ).toLowerCase();

  if (!DOWNLOAD_QUALITIES.has(value)) {
    throw new ApiError(
      400,
      "INVALID_QUALITY",
      "Query parameter 'quality' must be one of: high, low, hls.",
    );
  }

  return value;
}

function readThumbnailType(url) {
  const rawValue = cleanQueryValue(url.searchParams.get("type")) || "auto";
  const normalizedValue =
    THUMBNAIL_TYPE_ALIASES[rawValue.toLowerCase()] ?? rawValue;

  if (!THUMBNAIL_TYPES.has(normalizedValue)) {
    throw new ApiError(
      400,
      "INVALID_THUMBNAIL_TYPE",
      "Query parameter 'type' must be one of: auto, image, thumb, thumb69, slide, slideBig.",
    );
  }

  return normalizedValue;
}

function readProxyMode(url) {
  const value = cleanQueryValue(url.searchParams.get("proxy")).toLowerCase();
  return ["1", "true", "yes"].includes(value);
}

function makeUpstreamUrl(path, params = {}) {
  const upstreamUrl = new URL(path, BASE_URL);

  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      upstreamUrl.searchParams.set(key, String(value));
    }
  }

  return upstreamUrl;
}

function makeReaderUrl(path, params = {}) {
  return `${READER_BASE_URL}${makeUpstreamUrl(path, params).toString()}`;
}

function makeProxyUrl(path, params = {}) {
  return `${PROXY_BASE_URL}${encodeURIComponent(makeUpstreamUrl(path, params).toString())}`;
}

function delay(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function fetchUpstream(path, params = {}) {
  const upstreamUrl = makeUpstreamUrl(path, params);
  let lastError;

  for (let attempt = 1; attempt <= 3; attempt += 1) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 20000);

    try {
      const response = await fetch(upstreamUrl, {
        headers: UPSTREAM_HEADERS,
        redirect: "follow",
        signal: controller.signal,
      });

      if (response.ok) return response;

      if (!TRANSIENT_STATUS_CODES.has(response.status) || attempt === 3) {
        throw new ApiError(
          502,
          "UPSTREAM_ERROR",
          `Upstream returned HTTP ${response.status}.`,
        );
      }
    } catch (error) {
      lastError = error;
      if (attempt === 3) break;
    } finally {
      clearTimeout(timeout);
    }

    await delay(250 * attempt);
  }

  if (lastError instanceof ApiError) throw lastError;
  throw new ApiError(
    502,
    "UPSTREAM_ERROR",
    lastError instanceof Error ? lastError.message : String(lastError),
  );
}

async function fetchReaderMarkdown(path, params = {}) {
  let lastError;

  for (let attempt = 1; attempt <= 3; attempt += 1) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 25000);

    try {
      const response = await fetch(makeReaderUrl(path, params), {
        headers: {
          accept: "text/markdown,text/plain;q=0.9,*/*;q=0.8",
        },
        redirect: "follow",
        signal: controller.signal,
      });

      if (response.ok) return response.text();

      if (!TRANSIENT_STATUS_CODES.has(response.status) || attempt === 3) {
        throw new ApiError(
          502,
          "UPSTREAM_ERROR",
          `Reader upstream returned HTTP ${response.status}.`,
        );
      }
    } catch (error) {
      lastError = error;
      if (attempt === 3) break;
    } finally {
      clearTimeout(timeout);
    }

    await delay(300 * attempt);
  }

  if (lastError instanceof ApiError) throw lastError;
  throw new ApiError(
    502,
    "UPSTREAM_ERROR",
    lastError instanceof Error ? lastError.message : String(lastError),
  );
}

async function fetchProxyResponse(path, params = {}) {
  let lastError;

  for (let attempt = 1; attempt <= 3; attempt += 1) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 25000);

    try {
      const response = await fetch(makeProxyUrl(path, params), {
        headers: UPSTREAM_HEADERS,
        redirect: "follow",
        signal: controller.signal,
      });

      if (response.ok) return response;

      if (!TRANSIENT_STATUS_CODES.has(response.status) || attempt === 3) {
        throw new ApiError(
          502,
          "UPSTREAM_ERROR",
          `Proxy upstream returned HTTP ${response.status}.`,
        );
      }
    } catch (error) {
      lastError = error;
      if (attempt === 3) break;
    } finally {
      clearTimeout(timeout);
    }

    await delay(300 * attempt);
  }

  if (lastError instanceof ApiError) throw lastError;
  throw new ApiError(
    502,
    "UPSTREAM_ERROR",
    lastError instanceof Error ? lastError.message : String(lastError),
  );
}

class ListingParser {
  constructor(page, isSearch) {
    this.page = page;
    this.isSearch = isSearch;
    this.videos = [];
    this.pages = new Set();
    this.resultsText = "";
    this.currentVideo = undefined;
  }

  startVideo() {
    this.finishVideo();
    this.currentVideo = {
      duration: "",
      metadataText: "",
      path: "",
      profile: { name: "", url: "" },
      title: "",
      url: "",
      views: "Unknown",
    };
  }

  finishVideo() {
    const video = this.currentVideo;
    if (!video) return;

    video.title = cleanText(video.title);
    video.duration = cleanText(video.duration) || "Unknown";
    video.profile.name = cleanText(video.profile.name) || "Unknown";
    video.profile.url = video.profile.url
      ? absoluteUrl(video.profile.url)
      : "Unknown";
    video.views = parseViews(video.metadataText);

    if (video.title && video.path) {
      this.videos.push({
        url: absoluteUrl(video.path),
        path: video.path,
        title: video.title,
        duration: video.duration,
        profile: video.profile,
        views: video.views,
      });
    }

    this.currentVideo = undefined;
  }

  parsePagination() {
    const pages = Array.from(this.pages).sort((a, b) => a - b);
    const resultsCount = this.isSearch
      ? parseResultsCount(this.resultsText, pages)
      : 27 * 20000;
    const lastPage = this.isSearch
      ? Math.max(
          ...pages,
          Math.min(149, Math.ceil(resultsCount / 27)),
          this.page,
        )
      : Math.max(...pages, this.page);

    return {
      page: this.page,
      pages,
      last_page: lastPage,
      has_next: this.page < lastPage,
      next: this.page < lastPage ? this.page + 1 : null,
      has_previous: this.page > 1,
      previous: this.page > 1 ? this.page - 1 : null,
      results_count: resultsCount,
    };
  }
}

function parseViews(metadataText) {
  const match = cleanText(metadataText).match(/([\d.,]+[KMB]?\s+views?)/i);
  return match ? match[1] : "Unknown";
}

function parseResultsCount(resultsText, pages) {
  const match = cleanText(resultsText).match(/\(([\d.,]+)/);
  if (match) return Number(match[1].replace(/[.,]/g, ""));
  return Math.max(...pages, 1) * 27;
}

function parseDuration(value) {
  const text = cleanText(value);
  const match = text.match(
    /^((?:\d+\s*h\s*)?(?:\d+\s*min\s*)?(?:\d+\s*sec)?|\d{1,2}:\d{2}(?::\d{2})?)/i,
  );

  return cleanText(match?.[1]) || "Unknown";
}

function parseMarkdownPages(markdown, page) {
  const pages = new Set([page]);

  for (const match of markdown.matchAll(/[?&]p=(\d+)/g)) {
    pages.add(Number(match[1]) + 1);
  }

  return Array.from(pages)
    .filter((value) => Number.isInteger(value) && value > 0)
    .sort((a, b) => a - b);
}

function parseMarkdownResultsCount(markdown, pages, videoCount) {
  const resultMatch = cleanText(markdown).match(/([\d.,]+)\s+results/i);

  if (resultMatch) {
    return Number(resultMatch[1].replace(/[.,]/g, ""));
  }

  return Math.max(videoCount, Math.max(...pages, 1) * 27);
}

function parseMarkdownListing(markdown, page, isSearch) {
  const lines = markdown.split(/\r?\n/);
  const videos = [];
  const seenUrls = new Set();
  const titleLinkPattern =
    /\[[^\]]*]\((https:\/\/www\.xvideos\.com\/video\.[^\s")]+)\s+"([^"]+)"\)/;

  for (let index = 0; index < lines.length; index += 1) {
    const match = lines[index].match(titleLinkPattern);
    if (!match) continue;

    const [, videoUrl, rawTitle] = match;
    if (seenUrls.has(videoUrl)) continue;
    seenUrls.add(videoUrl);

    const previousLine = lines[index - 2] ?? lines[index - 1] ?? "";
    const metadataLine = lines
      .slice(index + 1, index + 4)
      .find((line) => cleanText(line));
    const profileMatch = metadataLine?.match(
      /\[([^\]]+)]\((https:\/\/www\.xvideos\.com\/(?!video\.)[^)]+)\)/,
    );
    const thumbnailMatch = previousLine.match(
      /\]\((https:\/\/[^)\s]+xvideos-cdn\.com\/[^)\s]+)/,
    );

    videos.push({
      url: videoUrl,
      path: new URL(videoUrl).pathname,
      title: cleanText(rawTitle),
      duration: parseDuration(metadataLine ?? ""),
      profile: {
        name: cleanText(profileMatch?.[1]) || "Unknown",
        url: profileMatch?.[2] ?? "Unknown",
      },
      views: parseViews(metadataLine ?? ""),
      image: thumbnailMatch?.[1],
    });
  }

  const pages = parseMarkdownPages(markdown, page);
  const resultsCount = isSearch
    ? parseMarkdownResultsCount(markdown, pages, videos.length)
    : Math.max(videos.length, Math.max(...pages, 1) * 27);
  const lastPage = Math.max(...pages, page);

  return {
    videos,
    pagination: {
      page,
      pages,
      last_page: lastPage,
      has_next: page < lastPage,
      next: page < lastPage ? page + 1 : null,
      has_previous: page > 1,
      previous: page > 1 ? page - 1 : null,
      results_count: resultsCount,
    },
  };
}

class PageNumberCollector {
  constructor(target) {
    this.target = target;
    this.buffer = "";
  }

  text(text) {
    this.buffer += text.text;
    if (!text.lastInTextNode) return;

    const value = Number(cleanText(this.buffer));
    if (Number.isInteger(value) && value > 0) {
      this.target.add(value);
    }

    this.buffer = "";
  }
}

async function parseListing(response, page, isSearch) {
  const parser = new ListingParser(page, isSearch);

  await new HTMLRewriter()
    .on(".thumb-block", {
      element: () => parser.startVideo(),
    })
    .on(".thumb-block .title a", {
      element: (element) => {
        if (parser.currentVideo) {
          parser.currentVideo.title = element.getAttribute("title") ?? "";
        }
      },
    })
    .on(".thumb-block .thumb > a", {
      element: (element) => {
        if (parser.currentVideo) {
          parser.currentVideo.path = element.getAttribute("href") ?? "";
        }
      },
    })
    .on(".thumb-block .metadata", {
      text: (text) => {
        if (parser.currentVideo) parser.currentVideo.metadataText += text.text;
      },
    })
    .on(".thumb-block .metadata .duration", {
      text: (text) => {
        if (parser.currentVideo) parser.currentVideo.duration += text.text;
      },
    })
    .on(".thumb-block .metadata span a", {
      element: (element) => {
        if (parser.currentVideo && !parser.currentVideo.profile.url) {
          parser.currentVideo.profile.url = element.getAttribute("href") ?? "";
        }
      },
      text: (text) => {
        if (
          parser.currentVideo &&
          parser.currentVideo.profile.name.length < 120
        ) {
          parser.currentVideo.profile.name += text.text;
        }
      },
    })
    .on(".pagination ul li a", new PageNumberCollector(parser.pages))
    .on("h2.page-title .sub", {
      text: (text) => {
        parser.resultsText += text.text;
      },
    })
    .transform(response)
    .arrayBuffer();

  parser.finishVideo();
  return {
    videos: parser.videos,
    pagination: parser.parsePagination(),
  };
}

class DetailParser {
  constructor(url) {
    this.data = {
      title: undefined,
      url,
      duration: undefined,
      description: undefined,
      image: undefined,
      videoType: undefined,
      views: undefined,
      files: {},
      mainUploader: { name: "", profileUrl: "" },
      models: [],
      tags: [],
      likePercentage: undefined,
      dislikePercentage: undefined,
      commentsCount: undefined,
    };
    this.script = "";
    this.viewsText = "";
    this.likeText = "";
    this.dislikeText = "";
    this.commentsText = "";
    this.mainUploaderName = "";
  }

  finish() {
    this.data.views = cleanText(this.viewsText) || undefined;
    this.data.likePercentage = cleanText(this.likeText) || undefined;
    this.data.dislikePercentage = cleanText(this.dislikeText) || undefined;
    this.data.commentsCount =
      Number.parseInt(cleanText(this.commentsText), 10) || undefined;
    this.data.mainUploader.name = cleanText(this.mainUploaderName);
    this.data.files = extractFiles(this.script);
    return this.data;
  }
}

function scriptMatch(script, pattern) {
  const match = script.match(pattern);
  return match ? match[1] : undefined;
}

function extractFiles(script) {
  return {
    low: scriptMatch(script, /html5player\.setVideoUrlLow\('(.*?)'\);/),
    high: scriptMatch(script, /html5player\.setVideoUrlHigh\('(.*?)'\);/),
    HLS: scriptMatch(script, /html5player\.setVideoHLS\('(.*?)'\);/),
    thumb: scriptMatch(script, /html5player\.setThumbUrl\('(.*?)'\);/),
    thumb69: scriptMatch(script, /html5player\.setThumbUrl169\('(.*?)'\);/),
    thumbSlide: scriptMatch(script, /html5player\.setThumbSlide\('(.*?)'\);/),
    thumbSlideBig: scriptMatch(
      script,
      /html5player\.setThumbSlideBig\('(.*?)'\);/,
    ),
  };
}

async function parseDetails(response, videoUrl) {
  const parser = new DetailParser(videoUrl);

  await new HTMLRewriter()
    .on('meta[property="og:title"]', {
      element: (element) => {
        parser.data.title = element.getAttribute("content") ?? undefined;
      },
    })
    .on('meta[property="og:duration"]', {
      element: (element) => {
        parser.data.duration =
          Number.parseInt(element.getAttribute("content") ?? "", 10) ||
          undefined;
      },
    })
    .on('meta[property="og:image"]', {
      element: (element) => {
        parser.data.image = element.getAttribute("content") ?? undefined;
      },
    })
    .on('meta[property="og:type"]', {
      element: (element) => {
        parser.data.videoType = element.getAttribute("content") ?? undefined;
      },
    })
    .on('meta[name="description"]', {
      element: (element) => {
        parser.data.description = element.getAttribute("content") ?? undefined;
      },
    })
    .on("#v-views strong.mobile-hide", {
      text: (text) => {
        parser.viewsText += text.text;
      },
    })
    .on(".vote-action-good .rating-good-perc", {
      text: (text) => {
        parser.likeText += text.text;
      },
    })
    .on(".vote-action-bad .rating-bad-perc", {
      text: (text) => {
        parser.dislikeText += text.text;
      },
    })
    .on(".comments .badge", {
      text: (text) => {
        parser.commentsText += text.text;
      },
    })
    .on("li.main-uploader a", {
      element: (element) => {
        parser.data.mainUploader.profileUrl = absoluteUrl(
          element.getAttribute("href") ?? "",
        );
      },
    })
    .on("li.main-uploader .name", {
      text: (text) => {
        parser.mainUploaderName += text.text;
      },
    })
    .on(".is-keyword", {
      text: (text) => {
        const tag = cleanText(text.text);
        if (tag) parser.data.tags.push(tag);
      },
    })
    .on("script", {
      text: (text) => {
        parser.script += text.text;
      },
    })
    .transform(response)
    .arrayBuffer();

  return parser.finish();
}

function validateVideoUrl(videoUrl) {
  if (
    !/^https:\/\/(www\.)?xvideos\.com\/video\.[a-zA-Z0-9._-]+\/.+$/.test(
      videoUrl,
    )
  ) {
    throw new ApiError(
      400,
      "INVALID_URL",
      `Invalid video URL: ${videoUrl}. Replace VIDEO_URL with a real video URL from /fresh or /search, for example /thumbai?format=json&url=https%3A%2F%2Fwww.xvideos.com%2Fvideo...`,
    );
  }
}

function routes() {
  return {
    name: "xvideos.js Cloudflare API",
    routes: [
      "GET /health",
      "GET /fresh?page=1",
      "GET /search?q=keyword&page=1&sort=relevance&datef=all&durf=allduration&quality=all&premium=false",
      "GET /premium?page=1",
      "GET /verified?type=women&page=1",
      "GET /details?url=https://www.xvideos.com/video...",
      "GET /thumbai?format=json&url=<encoded-video-url>&type=auto",
      "GET /thumbnail?format=json&url=<encoded-video-url>&type=auto",
      "GET /download?url=https://www.xvideos.com/video...&quality=high",
      "GET /download/high?url=https://www.xvideos.com/video...",
      "GET /download/low?url=https://www.xvideos.com/video...",
      "GET /download/hls?url=https://www.xvideos.com/video...",
    ],
    notes: [
      "The Cloudflare Worker uses edge fetch and HTMLRewriter.",
      "Download endpoints redirect to the resolved media URL by default.",
      "Thumbnail endpoints redirect to the resolved image by default. Use format=json for JSON.",
    ],
  };
}

function docsHtml() {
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
GET /thumbnail?format=json&url=&lt;encoded-video-url&gt;&type=auto
GET /download?url=https://www.xvideos.com/video...&quality=high
GET /download/high?url=https://www.xvideos.com/video...
GET /download/low?url=https://www.xvideos.com/video...
GET /download/hls?url=https://www.xvideos.com/video...</pre>
    </section>
    <section>
      <h2>Examples</h2>
      <pre>curl "/search?q=example&page=1"
curl "/fresh?page=1"
curl "/premium?page=1"
curl "/verified?type=women&page=1"
curl "/thumbai?format=json&type=auto&url=$(node -e "console.log(encodeURIComponent('PASTE_REAL_VIDEO_URL_HERE'))")"
curl -L "/thumbai?type=thumb69&url=$(node -e "console.log(encodeURIComponent('PASTE_REAL_VIDEO_URL_HERE'))")"
curl -L "/download?url=https://www.xvideos.com/video...&quality=low"
curl "/download?url=https://www.xvideos.com/video...&quality=low&format=json"</pre>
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

async function listingFromUpstream(path, params, page, isSearch) {
  const directResponse = await fetchUpstream(path, params);
  const directResult = await parseListing(directResponse, page, isSearch);

  if (directResult.videos.length > 0) {
    return directResult;
  }

  const proxyResponse = await fetchProxyResponse(path, params);
  const proxyResult = await parseListing(proxyResponse, page, isSearch);

  if (proxyResult.videos.length > 0) {
    return proxyResult;
  }

  const markdown = await fetchReaderMarkdown(path, params);
  return parseMarkdownListing(markdown, page, isSearch);
}

async function handleFresh(url) {
  const page = readPage(url);
  const path = page === 1 ? "/" : `/new/${page - 1}`;
  return listingFromUpstream(path, {}, page, false);
}

async function handleSearch(url) {
  const page = readPage(url);
  const term = readSearchTerm(url);
  return listingFromUpstream(
    "/",
    {
      p: page - 1,
      k: term,
      sort: readEnum(url, "sort", SORT_TYPES, "relevance"),
      datef: readEnum(url, "datef", DATE_FILTERS, "all"),
      durf: readEnum(url, "durf", DURATION_FILTERS, "allduration"),
      quality: readEnum(url, "quality", QUALITY_FILTERS, "all"),
      premium: readBoolean(url, "premium", false) ? 1 : 0,
    },
    page,
    true,
  );
}

async function handlePremium(url) {
  const page = readPage(url);

  return listingFromUpstream(
    "/",
    {
      p: page - 1,
      sort: readEnum(url, "sort", SORT_TYPES, "relevance"),
      datef: readEnum(url, "datef", DATE_FILTERS, "all"),
      durf: readEnum(url, "durf", DURATION_FILTERS, "allduration"),
      quality: readEnum(url, "quality", QUALITY_FILTERS, "all"),
      premium: 1,
    },
    page,
    true,
  );
}

async function handleVerified(url) {
  const page = readPage(url);
  const type = readEnum(
    url,
    "type",
    new Set(Object.keys(VERIFIED_PATHS)),
    "women",
  );
  const basePath = VERIFIED_PATHS[type];
  const path = page === 1 ? basePath : `${basePath}/${page - 1}`;
  return listingFromUpstream(path, {}, page, false);
}

async function handleDetails(url) {
  const videoUrl = readRequiredParam(url, "url");
  validateVideoUrl(videoUrl);
  const path = new URL(videoUrl).pathname;
  const directDetails = await parseDetails(await fetchUpstream(path), videoUrl);

  if (directDetails.title) return directDetails;

  return parseDetails(await fetchProxyResponse(path), videoUrl);
}

function pickDownloadUrl(files, quality) {
  const candidates =
    quality === "low"
      ? [
          ["low", files.low],
          ["high", files.high],
          ["hls", files.HLS],
        ]
      : quality === "hls"
        ? [
            ["hls", files.HLS],
            ["high", files.high],
            ["low", files.low],
          ]
        : [
            ["high", files.high],
            ["low", files.low],
            ["hls", files.HLS],
          ];

  const [resolvedQuality, mediaUrl] =
    candidates.find(([, candidateUrl]) => candidateUrl) ?? [];

  if (!mediaUrl) return undefined;

  return {
    quality: resolvedQuality,
    url: mediaUrl,
  };
}

function thumbnailMap(details) {
  return {
    image: details.image,
    thumb: details.files?.thumb,
    thumb69: details.files?.thumb69,
    slide: details.files?.thumbSlide,
    slideBig: details.files?.thumbSlideBig,
  };
}

function pickThumbnail(details, requestedType) {
  const thumbnails = thumbnailMap(details);
  const priority =
    requestedType === "auto"
      ? ["image", "thumb69", "thumb", "slideBig", "slide"]
      : [requestedType];

  for (const type of priority) {
    if (thumbnails[type]) {
      return {
        thumbnails,
        type,
        url: thumbnails[type],
      };
    }
  }

  throw new ApiError(
    404,
    "THUMBNAIL_NOT_FOUND",
    `No thumbnail URL was found for type '${requestedType}'.`,
  );
}

function safeFilename(value, extension = "mp4") {
  const basename = cleanQueryValue(value)
    .replace(/[<>:"/\\|?*\u0000-\u001f]/g, "-")
    .replace(/\s+/g, " ")
    .trim()
    .slice(0, 140);

  if (!basename) return `video.${extension}`;
  if (basename.toLowerCase().endsWith(`.${extension}`)) return basename;
  return `${basename}.${extension}`;
}

function extensionFromUrl(value) {
  try {
    const extension = new URL(value).pathname.match(/\.([a-z0-9]+)$/i)?.[1];
    return extension || "jpg";
  } catch {
    return "jpg";
  }
}

async function handleThumbnail(url) {
  const videoUrl = readRequiredParam(url, "url");
  validateVideoUrl(videoUrl);

  const requestedType = readThumbnailType(url);
  const details = await handleDetails(url);
  const thumbnail = pickThumbnail(details, requestedType);

  if (
    cleanQueryValue(url.searchParams.get("format")).toLowerCase() === "json"
  ) {
    return success({
      requested_type: requestedType,
      type: thumbnail.type,
      url: thumbnail.url,
      title: details.title,
      thumbnails: thumbnail.thumbnails,
    });
  }

  if (!readProxyMode(url)) {
    return new Response(null, {
      status: 302,
      headers: {
        ...CORS_HEADERS,
        Location: thumbnail.url,
      },
    });
  }

  const response = await fetch(thumbnail.url, {
    headers: UPSTREAM_HEADERS,
    redirect: "follow",
  });

  if (!response.ok || !response.body) {
    throw new ApiError(
      502,
      "THUMBNAIL_UPSTREAM_ERROR",
      `Thumbnail upstream returned HTTP ${response.status}.`,
    );
  }

  const headers = new Headers(response.headers);
  const extension = extensionFromUrl(thumbnail.url);
  headers.set("Access-Control-Allow-Origin", "*");
  headers.set(
    "Content-Disposition",
    `inline; filename="${safeFilename(details.title ?? "thumbnail", extension)}"`,
  );

  return new Response(response.body, {
    status: response.status,
    headers,
  });
}

async function handleDownload(url, forcedQuality) {
  const videoUrl = readRequiredParam(url, "url");
  validateVideoUrl(videoUrl);

  const quality = forcedQuality ?? readDownloadQuality(url);
  const details = await handleDetails(url);
  const download = pickDownloadUrl(details.files ?? {}, quality);

  if (!download) {
    throw new ApiError(
      404,
      "MEDIA_NOT_FOUND",
      `No downloadable media URL was found for quality '${quality}'.`,
    );
  }

  if (
    cleanQueryValue(url.searchParams.get("format")).toLowerCase() === "json"
  ) {
    return success({
      quality: download.quality,
      requested_quality: quality,
      url: download.url,
      title: details.title,
    });
  }

  const filename = safeFilename(
    url.searchParams.get("filename") ?? details.title ?? "video",
    download.quality === "hls" ? "m3u8" : "mp4",
  );

  if (!readProxyMode(url)) {
    return new Response(null, {
      status: 302,
      headers: {
        ...CORS_HEADERS,
        Location: download.url,
      },
    });
  }

  const response = await fetch(download.url, {
    headers: UPSTREAM_HEADERS,
    redirect: "follow",
  });

  if (!response.ok || !response.body) {
    throw new ApiError(
      502,
      "DOWNLOAD_UPSTREAM_ERROR",
      `Download upstream returned HTTP ${response.status}.`,
    );
  }

  const headers = new Headers(response.headers);
  headers.set("Access-Control-Allow-Origin", "*");
  headers.set("Content-Disposition", `attachment; filename="${filename}"`);

  return new Response(response.body, {
    status: response.status,
    headers,
  });
}

async function handleRequest(request) {
  if (request.method === "OPTIONS") {
    return new Response(null, { status: 204, headers: CORS_HEADERS });
  }

  if (request.method !== "GET") {
    return json(405, {
      success: false,
      error: {
        code: "METHOD_NOT_ALLOWED",
        message: "Only GET requests are supported.",
      },
    });
  }

  const url = new URL(request.url);

  try {
    if (url.pathname === "/") return html(docsHtml());
    if (url.pathname === "/health") return success({ status: "ok" });
    if (url.pathname === "/fresh") return success(await handleFresh(url));
    if (url.pathname === "/search") return success(await handleSearch(url));
    if (url.pathname === "/premium") return success(await handlePremium(url));
    if (url.pathname === "/verified") return success(await handleVerified(url));
    if (url.pathname === "/details") return success(await handleDetails(url));
    if (
      url.pathname === "/thumbai" ||
      url.pathname === "/thumbnail" ||
      url.pathname === "/thumb"
    ) {
      return await handleThumbnail(url);
    }
    if (url.pathname === "/download") return await handleDownload(url);
    if (url.pathname === "/download/high") return await handleDownload(url, "high");
    if (url.pathname === "/download/low") return await handleDownload(url, "low");
    if (url.pathname === "/download/hls") return await handleDownload(url, "hls");

    throw new ApiError(404, "NOT_FOUND", `Route not found: ${url.pathname}`);
  } catch (error) {
    return failure(error);
  }
}

export default {
  fetch(request) {
    return handleRequest(request);
  },
};
