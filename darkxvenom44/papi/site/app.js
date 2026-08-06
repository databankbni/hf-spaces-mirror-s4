const DEFAULT_API_BASE = "https://xvideos-api.shnwazdeveloperx.workers.dev";
const API_STORAGE_KEY = "xvideos-api-browser-base";
const AGE_GATE_KEY = "xvideos-api-age-ok";

const state = {
  apiBase: localStorage.getItem(API_STORAGE_KEY) || DEFAULT_API_BASE,
  mode: "idle",
  query: "",
  route: "",
  verifiedType: "women",
  page: 1,
  pagination: null,
  loading: false,
  currentVideos: [],
  currentVideo: null,
  currentDetails: null,
  currentDownloadUrl: "",
  sourceRequestId: 0,
};

const detailsCache = new Map();
let previewBatchId = 0;

const languages = [
  ["cs", "Cestina"],
  ["da", "Danske"],
  ["de", "Deutsch"],
  ["et", "Eesti keel"],
  ["es", "Espanol"],
  ["fr", "Francais"],
  ["ga", "Gaeilge"],
  ["hr", "Hrvatski"],
  ["it", "Italiano"],
  ["lv", "Latviesu"],
  ["lt", "Lietuviu"],
  ["hu", "Magyar"],
  ["mt", "Malti"],
  ["nl", "Nederlandse"],
  ["no", "Norsk"],
  ["pl", "Polskie"],
  ["pt", "Portugues"],
  ["ro", "Romana"],
  ["sk", "Slovencina"],
  ["sl", "Slovenscina"],
  ["fi", "Suomen kieli"],
  ["sv", "Svenska"],
  ["vi", "Tieng Viet"],
  ["tr", "Turkce"],
  ["el", "Elliniki"],
  ["bg", "Bulgarski"],
  ["ru", "Russkij"],
  ["he", "Hebrew"],
];

const orientations = ["Straight", "Gay", "Trans", "Bi"];

const countries = [
  "Afghanistan", "Albania", "Algeria", "American Samoa", "Andorra", "Angola", "Anguilla", "Argentina", "Armenia", "Aruba",
  "Australia", "Austria", "Azerbaijan", "Bahamas", "Bahrain", "Bangladesh", "Barbados", "Belarus", "Belgium", "Belize",
  "Benin", "Bermuda", "Bhutan", "Bolivia", "Bosnia and Herzegovina", "Botswana", "Brazil", "Brunei Darussalam", "Bulgaria", "Burkina Faso",
  "Burundi", "Cambodia", "Cameroon", "Canada", "Cape Verde", "Cayman Islands", "Central African Republic", "Chad", "Chile", "China",
  "Colombia", "Comoros", "Congo", "Costa Rica", "Croatia", "Cuba", "Cyprus", "Czech Republic", "Denmark", "Djibouti",
  "Dominica", "Dominican Republic", "Ecuador", "Egypt", "El Salvador", "Equatorial Guinea", "Eritrea", "Estonia", "Ethiopia", "Finland",
  "France", "Gabon", "Gambia", "Georgia", "Germany", "Ghana", "Gibraltar", "Greece", "Greenland", "Grenada",
  "Guadeloupe", "Guam", "Guatemala", "Guernsey", "Guinea", "Guinea-Bissau", "Guyana", "Haiti", "Honduras", "Hong Kong",
  "Hungary", "Iceland", "India", "Indonesia", "Iraq", "Ireland", "Isle of Man", "Israel", "Italy", "Jamaica",
  "Japan", "Jersey", "Jordan", "Kazakhstan", "Kenya", "Kuwait", "Kyrgyzstan", "Latvia", "Lebanon", "Lesotho",
  "Liberia", "Libya", "Liechtenstein", "Lithuania", "Luxembourg", "Macao", "Macedonia", "Madagascar", "Malaysia", "Maldives",
  "Mali", "Malta", "Marshall Islands", "Martinique", "Mauritania", "Mauritius", "Mayotte", "Mexico", "Moldova", "Monaco",
  "Mongolia", "Montenegro", "Morocco", "Mozambique", "Myanmar", "Namibia", "Nepal", "Netherlands", "New Zealand", "Nicaragua",
  "Niger", "Nigeria", "Niue", "Norfolk Island", "Norway", "Oman", "Pakistan", "Palau", "Palestinian Territory", "Panama",
  "Papua New Guinea", "Paraguay", "Peru", "Philippines", "Poland", "Portugal", "Puerto Rico", "Qatar", "Romania", "Russia",
  "Rwanda", "Saint Barthelemy", "Saint Lucia", "Saint Martin", "Samoa", "San Marino", "Saudi Arabia", "Senegal", "Serbia", "Seychelles",
  "Sierra Leone", "Singapore", "Slovakia", "Slovenia", "Solomon Islands", "Somalia", "South Africa", "Spain", "Sri Lanka", "Sudan",
  "Suriname", "Swaziland", "Sweden", "Switzerland", "Taiwan", "Tajikistan", "Tanzania", "Thailand", "Timor-Leste", "Togo",
  "Tonga", "Trinidad and Tobago", "Tunisia", "Turkey", "Turkmenistan", "Turks and Caicos Islands", "Uganda", "Ukraine", "United Arab Emirates", "United Kingdom",
  "United States", "Uruguay", "USA", "Uzbekistan", "Vanuatu", "Venezuela", "Vietnam", "Virgin Islands, British", "Virgin Islands, U.S.", "Yemen",
  "Zambia", "Zimbabwe",
];

const els = {
  searchForm: document.querySelector("#searchForm"),
  searchInput: document.querySelector("#searchInput"),
  sortSelect: document.querySelector("#sortSelect"),
  dateSelect: document.querySelector("#dateSelect"),
  durationSelect: document.querySelector("#durationSelect"),
  qualitySelect: document.querySelector("#qualitySelect"),
  resultsGrid: document.querySelector("#resultsGrid"),
  statusText: document.querySelector("#statusText"),
  prevButton: document.querySelector("#prevButton"),
  nextButton: document.querySelector("#nextButton"),
  pageText: document.querySelector("#pageText"),
  videoDialog: document.querySelector("#videoDialog"),
  closeDialog: document.querySelector("#closeDialog"),
  backHomeButton: document.querySelector("#backHomeButton"),
  dialogTitle: document.querySelector("#dialogTitle"),
  dialogMeta: document.querySelector("#dialogMeta"),
  videoPlayer: document.querySelector("#videoPlayer"),
  posterImage: document.querySelector("#posterImage"),
  qualityRow: document.querySelector("#qualityRow"),
  detailList: document.querySelector("#detailList"),
  modelsList: document.querySelector("#modelsList"),
  tagsList: document.querySelector("#tagsList"),
  settingsDialog: document.querySelector("#settingsDialog"),
  closeSettings: document.querySelector("#closeSettings"),
  settingsForm: document.querySelector("#settingsForm"),
  apiBaseInput: document.querySelector("#apiBaseInput"),
  resetApiButton: document.querySelector("#resetApiButton"),
  pageStrip: document.querySelector("#pageStrip"),
  bigPlayButton: document.querySelector("#bigPlayButton"),
  controlPlay: document.querySelector("#controlPlay"),
  controlMute: document.querySelector("#controlMute"),
  controlSnapshot: document.querySelector("#controlSnapshot"),
  controlDownload: document.querySelector("#controlDownload"),
  controlFullscreen: document.querySelector("#controlFullscreen"),
  progressTrack: document.querySelector("#progressTrack"),
  progressFill: document.querySelector("#progressFill"),
  timeText: document.querySelector("#timeText"),
  watchViews: document.querySelector("#watchViews"),
  likeButton: document.querySelector("#likeButton"),
  dislikeButton: document.querySelector("#dislikeButton"),
  commentsButton: document.querySelector("#commentsButton"),
  downloadButton: document.querySelector("#downloadButton"),
  saveButton: document.querySelector("#saveButton"),
  shareButton: document.querySelector("#shareButton"),
  reportButton: document.querySelector("#reportButton"),
  liveGrid: document.querySelector("#liveGrid"),
  ageGate: document.querySelector("#ageGate"),
  ageEnterButton: document.querySelector("#ageEnterButton"),
  ageExitButton: document.querySelector("#ageExitButton"),
  ageGateNote: document.querySelector("#ageGateNote"),
};

function cleanBase(value) {
  return String(value || "").trim().replace(/\/+$/, "");
}

function apiUrl(path, params = {}) {
  const url = new URL(`${cleanBase(state.apiBase)}${path}`);
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      url.searchParams.set(key, value);
    }
  });
  return url.toString();
}

async function apiGet(path, params) {
  const response = await fetch(apiUrl(path, params));
  const contentType = response.headers.get("content-type") || "";
  const payload = contentType.includes("application/json")
    ? await response.json()
    : { success: false, error: { message: await response.text() } };

  if (!response.ok || payload.success === false) {
    throw new Error(payload.error?.message || `Request failed with HTTP ${response.status}`);
  }

  return payload.data;
}

function setStatus(message) {
  els.statusText.textContent = message;
}

function setLoading(isLoading, message = "") {
  state.loading = isLoading;
  els.searchForm.querySelector("button").disabled = isLoading;
  if (message) setStatus(message);
}

function decodeText(value) {
  const textarea = document.createElement("textarea");
  textarea.innerHTML = String(value || "");
  return textarea.value;
}

function displayValue(value, fallback = "Unknown") {
  const text = decodeText(value);
  return text && text !== "Unknown" ? text : fallback;
}

function normalizeVideoUrl(value) {
  try {
    const url = new URL(value);
    url.pathname = url.pathname.replace(/\/\d+\/THUMBNUM(?=\/)/i, "");
    return url.toString();
  } catch {
    return value;
  }
}

function normalizeVideo(video) {
  return {
    ...video,
    url: normalizeVideoUrl(video.url),
  };
}

function renderEmpty(message) {
  els.resultsGrid.innerHTML = "";
  const box = document.createElement("div");
  box.className = "empty-state";
  box.textContent = message;
  els.resultsGrid.append(box);
}

function renderError(message) {
  els.resultsGrid.innerHTML = "";
  const box = document.createElement("div");
  box.className = "error-state";
  box.textContent = message;
  els.resultsGrid.append(box);
}

function isAgeVerified() {
  return sessionStorage.getItem(AGE_GATE_KEY) === "yes";
}

function lockSiteForAgeGate() {
  document.body.classList.add("is-age-locked");
  els.ageGate.hidden = false;
  setLoading(true);
}

function unlockSiteForAgeGate() {
  sessionStorage.setItem(AGE_GATE_KEY, "yes");
  document.body.classList.remove("is-age-locked");
  els.ageGate.hidden = true;
  setLoading(false);
  loadRoute({ mode: "fresh", route: "fresh", page: 1 });
}

function downloadUrl(video, quality) {
  const normalizedVideo = normalizeVideo(video);
  return apiUrl("/download", {
    url: normalizedVideo.url,
    quality,
    filename: `${displayValue(normalizedVideo.title, "video")}.${quality === "hls" ? "m3u8" : "mp4"}`,
  });
}

function thumbnailUrl(video, type = "auto") {
  const normalizedVideo = normalizeVideo(video);
  return apiUrl("/thumbai", {
    url: normalizedVideo.url,
    type,
  });
}

function makeButton(label, className, action, video) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = className;
  button.textContent = label;
  button.dataset.action = action;
  button.dataset.video = JSON.stringify(video);
  return button;
}

function makeThumb(video) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "thumb thumb-button";
  button.dataset.action = "play";
  button.dataset.video = JSON.stringify(video);
  button.dataset.overlay = qualityBadge(video) === "720p" ? "..." : "view";
  button.setAttribute("aria-label", `Play ${displayValue(video.title, "video")}`);

  if (video.image) {
    setThumbImage(button, video.image);
  } else {
    const span = document.createElement("span");
    span.className = "thumb-label";
    span.textContent = "Loading preview";
    button.append(span);
  }

  return button;
}

function qualityBadge(video) {
  const title = `${video.title || ""}${video.url || ""}`;
  let hash = 0;
  for (let index = 0; index < title.length; index += 1) {
    hash = (hash + title.charCodeAt(index) * (index + 1)) % 3;
  }
  return ["1080p", "1440p", "720p"][hash];
}

function makeMetaLine(video) {
  const meta = document.createElement("p");
  meta.className = "meta-line";

  const uploader = document.createElement("span");
  uploader.className = "uploader-name";
  uploader.textContent = displayValue(video.profile?.name);

  const duration = document.createElement("span");
  duration.className = "duration-pill";
  duration.textContent = displayValue(video.duration);

  meta.append(
    uploader,
    document.createTextNode(` - ${displayValue(video.views)} - `),
    duration,
  );

  return meta;
}

function setThumbImage(thumb, src) {
  thumb.classList.add("has-image");
  thumb.innerHTML = "";
  const img = document.createElement("img");
  img.src = src;
  img.alt = "";
  img.loading = "lazy";
  thumb.append(img);
}

function makeDownload(label, video, quality) {
  const link = document.createElement("a");
  link.href = downloadUrl(video, quality);
  link.target = "_blank";
  link.rel = "noopener";
  link.textContent = label;
  return link;
}

function renderVideos(videos = []) {
  els.resultsGrid.innerHTML = "";
  const normalizedVideos = videos.map(normalizeVideo);
  state.currentVideos = normalizedVideos;

  if (!normalizedVideos.length) {
    renderEmpty("No videos returned for this request.");
    return;
  }

  const fragment = document.createDocumentFragment();

  normalizedVideos.forEach((video) => {
    const card = document.createElement("article");
    card.className = "video-card";
    card.dataset.videoUrl = video.url;

    const thumb = makeThumb(video);

    const body = document.createElement("div");
    body.className = "card-body";

    const title = document.createElement("button");
    title.type = "button";
    title.className = "card-title";
    title.textContent = displayValue(video.title, "Untitled video");
    title.dataset.action = "play";
    title.dataset.video = JSON.stringify(video);

    const meta = makeMetaLine(video);

    body.append(title, meta);
    card.append(thumb, body);
    fragment.append(card);
  });

  els.resultsGrid.append(fragment);
  hydratePreviews(normalizedVideos, ++previewBatchId);
}

function previewImageFromDetails(details) {
  return (
    details.image ||
    details.files?.thumb69 ||
    details.files?.thumb ||
    details.files?.thumbSlideBig ||
    details.files?.thumbSlide ||
    ""
  );
}

async function getDetails(video) {
  const normalizedVideo = normalizeVideo(video);
  const cached = detailsCache.get(normalizedVideo.url);
  if (cached) return cached;

  const request = apiGet("/details", { url: normalizedVideo.url });
  detailsCache.set(normalizedVideo.url, request);

  try {
    const details = await request;
    detailsCache.set(normalizedVideo.url, details);
    return details;
  } catch (error) {
    detailsCache.delete(normalizedVideo.url);
    throw error;
  }
}

function findCard(video) {
  const normalizedVideo = normalizeVideo(video);
  return Array.from(els.resultsGrid.querySelectorAll(".video-card")).find(
    (card) => card.dataset.videoUrl === normalizedVideo.url,
  );
}

function updateCardPreview(video, details) {
  const card = findCard(video);
  if (!card) return;

  const image = previewImageFromDetails(details);
  if (image) {
    state.currentVideos = state.currentVideos.map((item) =>
      item.url === video.url ? { ...item, image } : item,
    );
  }
  const thumb = card.querySelector(".thumb");
  if (thumb && image) {
    setThumbImage(thumb, image);
  } else if (thumb) {
    thumb.classList.remove("has-image");
    thumb.innerHTML = "";
    const span = document.createElement("span");
    span.className = "thumb-label";
    span.textContent = "Preview unavailable";
    thumb.append(span);
  }

  const playButton = card.querySelector('button[data-action="play"]');
  if (playButton) {
    playButton.dataset.video = JSON.stringify({
      ...video,
      image: image || video.image,
    });
  }

  const detailButton = card.querySelector('button[data-action="details"]');
  if (detailButton) {
    detailButton.dataset.video = JSON.stringify({
      ...video,
      image: image || video.image,
    });
  }
}

async function hydratePreviews(videos, batchId) {
  const queue = videos.filter((video) => video?.url);
  let cursor = 0;

  async function worker() {
    while (cursor < queue.length && batchId === previewBatchId) {
      const video = queue[cursor];
      cursor += 1;

      try {
        const details = await getDetails(video);
        if (batchId === previewBatchId) {
          updateCardPreview(video, details);
        }
      } catch {
        const card = findCard(video);
        const label = card?.querySelector(".thumb-label");
        if (label) label.textContent = "Preview unavailable";
      }
    }
  }

  await Promise.all(Array.from({ length: Math.min(5, queue.length) }, worker));
}

function updatePager() {
  const page = state.pagination?.page || state.page;
  els.pageText.textContent = `Page ${page}`;
  els.prevButton.disabled = state.loading || !state.pagination?.has_previous;
  els.nextButton.disabled = state.loading || !state.pagination?.has_next;
  renderPageStrip();
}

function loadPage(page) {
  loadRoute({
    mode: state.mode === "idle" ? "fresh" : state.mode,
    route: state.route || "fresh",
    query: state.query,
    verifiedType: state.verifiedType,
    page,
  });
}

function renderPageStrip() {
  if (!els.pageStrip) return;
  const current = state.pagination?.page || state.page || 1;
  const pages = Array.from({ length: 20 }, (_, index) => index + 2);
  els.pageStrip.innerHTML = "";

  pages.forEach((page) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `page-button${page === current ? " is-current" : ""}`;
    button.textContent = String(page);
    button.disabled = state.loading;
    button.addEventListener("click", () => loadPage(page));
    els.pageStrip.append(button);
  });

  const ellipsis = document.createElement("span");
  ellipsis.className = "page-ellipsis";
  ellipsis.textContent = "...";
  els.pageStrip.append(ellipsis);

  const last = document.createElement("button");
  last.type = "button";
  last.className = `page-button${current === 1001 ? " is-current" : ""}`;
  last.textContent = "1001";
  last.disabled = state.loading;
  last.addEventListener("click", () => loadPage(1001));
  els.pageStrip.append(last);

  const next = document.createElement("button");
  next.type = "button";
  next.className = "page-next";
  next.textContent = "Next";
  next.disabled = state.loading || !state.pagination?.has_next;
  next.addEventListener("click", () => {
    if (state.pagination?.next) loadPage(state.pagination.next);
  });
  els.pageStrip.append(next);
}

function currentFilters() {
  return {
    sort: els.sortSelect.value,
    datef: els.dateSelect.value,
    durf: els.durationSelect.value,
    quality: els.qualitySelect.value,
    premium: "false",
  };
}

function closeHeaderMenus(except) {
  [
    [els.languageButton, els.languageMenu],
    [els.countryButton, els.countryMenu],
    [els.orientationButton, els.orientationMenu],
  ].forEach(([button, menu]) => {
    if (menu === except) return;
    menu.hidden = true;
    button.setAttribute("aria-expanded", "false");
  });
}

function toggleHeaderMenu(button, menu) {
  const nextOpen = menu.hidden;
  closeHeaderMenus(menu);
  menu.hidden = !nextOpen;
  button.setAttribute("aria-expanded", String(nextOpen));
}

function flagColor(name) {
  const palette = [
    ["#d71920", "#ffffff", "#1d4fa3"],
    ["#009246", "#ffffff", "#ce2b37"],
    ["#002395", "#ffffff", "#ed2939"],
    ["#ffce00", "#dd0000", "#000000"],
    ["#00843d", "#fcd116", "#e31b23"],
    ["#0052b4", "#ffffff", "#d80027"],
  ];
  let hash = 0;
  for (let index = 0; index < name.length; index += 1) hash += name.charCodeAt(index);
  return palette[hash % palette.length];
}

function makeFlag(name) {
  const flag = document.createElement("span");
  const colors = flagColor(name);
  flag.className = "mini-flag";
  flag.style.background = `linear-gradient(${colors[0]} 0 33%, ${colors[1]} 33% 66%, ${colors[2]} 66%)`;
  return flag;
}

function buildHeaderMenus() {
  els.languageMenu.innerHTML = "";
  languages.forEach(([code, label]) => {
    const option = document.createElement("button");
    option.type = "button";
    option.className = `menu-option${code === "en" ? " is-selected" : ""}`;
    option.append(makeFlag(label), document.createTextNode(label));
    option.addEventListener("click", () => {
      els.languageLabel.textContent = code.toUpperCase();
      els.languageMenu.querySelectorAll(".menu-option").forEach((item) => item.classList.remove("is-selected"));
      option.classList.add("is-selected");
      closeHeaderMenus();
    });
    els.languageMenu.append(option);
  });

  els.orientationMenu.innerHTML = "";
  orientations.forEach((label) => {
    const option = document.createElement("button");
    option.type = "button";
    option.className = `menu-option${label === "Straight" ? " is-selected" : ""}`;
    option.textContent = label;
    option.addEventListener("click", () => {
      els.orientationButton.firstChild.textContent = label;
      els.orientationMenu.querySelectorAll(".menu-option").forEach((item) => item.classList.remove("is-selected"));
      option.classList.add("is-selected");
      closeHeaderMenus();
    });
    els.orientationMenu.append(option);
  });

  els.countryMenu.innerHTML = "";
  countries.forEach((country) => {
    const option = document.createElement("button");
    option.type = "button";
    option.className = `country-option${country === "India" ? " is-selected" : ""}`;
    option.append(makeFlag(country), document.createTextNode(country));
    option.addEventListener("click", () => {
      els.countryButton.firstChild.textContent = country;
      els.countryMenu.querySelectorAll(".country-option").forEach((item) => item.classList.remove("is-selected"));
      option.classList.add("is-selected");
    });
    els.countryMenu.append(option);
  });

  const save = document.createElement("button");
  save.type = "button";
  save.className = "country-save";
  save.textContent = "Save my countries";
  save.addEventListener("click", () => closeHeaderMenus());
  els.countryMenu.append(save);
}

async function loadRoute({ mode, route, query = state.query, verifiedType = state.verifiedType, page = 1 }) {
  state.mode = mode;
  state.route = route;
  state.query = query;
  state.verifiedType = verifiedType;
  state.page = page;
  setLoading(true, "Loading videos...");
  updatePager();

  try {
    let data;
    if (mode === "search") {
      data = await apiGet("/search", { q: query, page, ...currentFilters() });
      setStatus(`Search results for "${query}"`);
    } else if (route === "verified") {
      data = await apiGet("/verified", { type: verifiedType, page });
      setStatus(`Verified ${verifiedType} videos`);
    } else if (route === "premium") {
      data = await apiGet("/premium", { page, ...currentFilters() });
      setStatus("Premium feed");
    } else {
      data = await apiGet("/fresh", { page });
      setStatus("Fresh feed");
    }

    state.pagination = data.pagination || null;
    renderVideos(data.videos || []);
  } catch (error) {
    state.pagination = null;
    setStatus("Request failed.");
    renderError(error.message);
  } finally {
    setLoading(false);
    updatePager();
  }
}

function secondsToDuration(seconds) {
  const value = Number(seconds);
  if (!Number.isFinite(value) || value <= 0) return "Unknown";
  const minutes = Math.floor(value / 60);
  const remaining = value % 60;
  return `${minutes}:${String(remaining).padStart(2, "0")}`;
}

function detailRows(details) {
  return [
    ["Duration", secondsToDuration(details.duration)],
    ["Views", displayValue(details.views)],
    ["Likes", displayValue(details.likePercentage)],
    ["Dislikes", displayValue(details.dislikePercentage)],
    ["Uploader", displayValue(details.mainUploader?.name)],
    ["Comments", displayValue(details.commentsCount)],
  ];
}

function renderDetails(details) {
  els.detailList.innerHTML = "";
  detailRows(details).forEach(([name, value]) => {
    const dt = document.createElement("dt");
    dt.textContent = name;
    const dd = document.createElement("dd");
    dd.textContent = value;
    els.detailList.append(dt, dd);
  });

  renderChips(els.modelsList, details.models || [], "No models listed");
  renderChips(els.tagsList, details.tags || [], "No tags listed");
}

function renderChips(container, values, emptyText) {
  container.innerHTML = "";
  if (!values.length) {
    const muted = document.createElement("span");
    muted.className = "meta-line";
    muted.textContent = emptyText;
    container.append(muted);
    return;
  }

  values.slice(0, 30).forEach((item) => {
    const chip = document.createElement("span");
    chip.className = "chip";
    chip.textContent = displayValue(item.name || item);
    container.append(chip);
  });
}

function pickFile(files = {}, quality = "high") {
  if (quality === "low") return files.low || files.high || files.HLS || "";
  if (quality === "hls") return files.HLS || files.high || files.low || "";
  return files.high || files.low || files.HLS || "";
}

async function resolveMedia(video, quality, details) {
  const normalizedVideo = normalizeVideo(video);
  const direct = pickFile(details.files, quality);
  if (direct) {
    return {
      url: direct,
      quality,
      source: "details",
    };
  }

  const media = await apiGet("/download", {
    url: normalizedVideo.url,
    quality,
    format: "json",
  });
  return {
    url: media.url,
    quality: media.quality || quality,
    source: "download",
  };
}

function setPoster(details) {
  if (details.image) {
    els.videoPlayer.poster = details.image;
    els.posterImage.src = details.image;
    els.posterImage.hidden = true;
  } else {
    els.videoPlayer.removeAttribute("poster");
    els.posterImage.hidden = true;
  }
}

function formatClock(seconds) {
  const safeSeconds = Number.isFinite(seconds) && seconds > 0 ? seconds : 0;
  const minutes = Math.floor(safeSeconds / 60);
  const rest = Math.floor(safeSeconds % 60);
  return `${minutes}:${String(rest).padStart(2, "0")}`;
}

function syncPlayerControls() {
  const duration = els.videoPlayer.duration || 0;
  const current = els.videoPlayer.currentTime || 0;
  const percent = duration > 0 ? (current / duration) * 100 : 0;
  els.progressFill.style.width = `${Math.min(100, Math.max(0, percent))}%`;
  els.timeText.textContent = `${formatClock(current)} / ${formatClock(duration)}`;
  els.controlPlay.textContent = els.videoPlayer.paused ? "Play" : "Pause";
  els.controlMute.textContent = els.videoPlayer.muted ? "Muted" : "Vol";
  els.controlPlay.classList.toggle("is-playing", !els.videoPlayer.paused);
  els.controlMute.classList.toggle("is-muted", els.videoPlayer.muted);
  els.videoPlayer.closest(".player-frame")?.classList.toggle("is-playing", !els.videoPlayer.paused);
}

function togglePlayback() {
  if (!els.videoPlayer.getAttribute("src")) return;
  if (els.videoPlayer.paused) {
    els.videoPlayer.play().catch(() => {});
  } else {
    els.videoPlayer.pause();
  }
  syncPlayerControls();
}

function resetPlayer() {
  state.sourceRequestId += 1;
  els.videoPlayer.pause();
  els.videoPlayer.removeAttribute("src");
  els.videoPlayer.removeAttribute("poster");
  els.videoPlayer.currentTime = 0;
  els.videoPlayer.load();
  els.videoPlayer.closest(".player-frame")?.classList.remove("is-playing");
  syncPlayerControls();
}

function renderLiveSidebar(activeVideo) {
  const source = state.currentVideos
    .filter((video) => video.url !== activeVideo.url)
    .filter((video) => video.image)
    .slice(0, 6);

  els.liveGrid.innerHTML = "";
  source.forEach((video, index) => {
    const card = document.createElement("button");
    card.type = "button";
    card.className = "live-card";
    card.dataset.video = JSON.stringify(video);

    const img = document.createElement("img");
    img.src = video.image;
    img.alt = "";
    img.loading = "lazy";

    const label = document.createElement("span");
    label.textContent = video.profile?.name && video.profile.name !== "Unknown"
      ? video.profile.name
      : `live_${index + 1}`;

    card.append(img, label);
    card.addEventListener("click", () => openVideo(video, true));
    els.liveGrid.append(card);
  });
}

function updateWatchToolbar(video, details) {
  els.watchViews.textContent = displayValue(details.views || video.views, "0 views");
  els.commentsButton.textContent = `${displayValue(details.commentsCount, "0")} Comments`;
  [els.likeButton, els.dislikeButton, els.saveButton, els.reportButton].forEach((button) => {
    button.classList.remove("is-active");
  });
}

async function setPlayerSource(video, quality, details) {
  const requestId = state.sourceRequestId + 1;
  state.sourceRequestId = requestId;
  els.dialogMeta.textContent = `Loading ${quality} stream`;
  els.videoPlayer.pause();
  els.videoPlayer.removeAttribute("src");
  els.videoPlayer.load();

  const qualities = [quality, "high", "low", "hls"].filter(
    (item, index, items) => items.indexOf(item) === index,
  );
  let lastError;

  for (const candidate of qualities) {
    try {
      const media = await resolveMedia(video, candidate, details);
      if (requestId !== state.sourceRequestId) return;
      els.videoPlayer.src = media.url;
      state.currentDownloadUrl = media.url;
      els.videoPlayer.load();
      els.videoPlayer.play().catch(() => {});
      els.dialogMeta.textContent = `${displayValue(video.duration)} | ${displayValue(video.views)}`;
      syncPlayerControls();
      return;
    } catch (error) {
      if (requestId !== state.sourceRequestId) return;
      lastError = error;
    }
  }

  els.dialogMeta.textContent = lastError?.message || "No playable stream found";
}

function renderQualityActions(video, details) {
  els.qualityRow.innerHTML = "";
  ["high", "low", "hls"].forEach((quality) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = quality === "high" ? "primary-button compact" : "secondary-button compact";
    button.textContent = `Play ${quality.toUpperCase()}`;
    button.addEventListener("click", () => setPlayerSource(video, quality, details));
    els.qualityRow.append(button);
  });

  ["high", "low", "hls"].forEach((quality) => {
    const link = makeDownload(`Download ${quality.toUpperCase()}`, video, quality);
    els.qualityRow.append(link);
  });

  const thumbnailLink = document.createElement("a");
  thumbnailLink.href = thumbnailUrl(video);
  thumbnailLink.target = "_blank";
  thumbnailLink.rel = "noopener";
  thumbnailLink.textContent = "Thumbnail";
  els.qualityRow.append(thumbnailLink);
}

async function openVideo(video, shouldPlay) {
  video = normalizeVideo(video);
  state.currentVideo = video;
  state.currentDownloadUrl = downloadUrl(video, "high");
  els.dialogTitle.textContent = displayValue(video.title, "Video");
  els.dialogMeta.textContent = "Loading details";
  resetPlayer();
  els.qualityRow.innerHTML = "";
  els.detailList.innerHTML = "";
  els.modelsList.innerHTML = "";
  els.tagsList.innerHTML = "";
  renderLiveSidebar(video);
  updateWatchToolbar(video, {});
  syncPlayerControls();
  els.videoDialog.showModal();

  try {
    const details = await getDetails(video);
    state.currentDetails = details;
    els.dialogTitle.textContent = displayValue(details.title || video.title, "Video");
    setPoster(details);
    renderDetails(details);
    renderQualityActions(video, details);
    updateWatchToolbar(video, details);
    els.dialogMeta.textContent = `${displayValue(video.duration)} | ${displayValue(video.views)}`;
    if (shouldPlay) {
      await setPlayerSource(video, "high", details);
    }
  } catch (error) {
    els.dialogMeta.textContent = "Details failed";
    renderDetails({});
    const dt = document.createElement("dt");
    dt.textContent = "Error";
    const dd = document.createElement("dd");
    dd.textContent = error.message;
    els.detailList.append(dt, dd);
  }
}

function closeVideoDialog() {
  resetPlayer();
  els.videoDialog.close();
}

function goHomeFromPlayer() {
  closeVideoDialog();
  els.searchInput.value = "";
  state.query = "";
  window.scrollTo({ top: 0, behavior: "smooth" });
  loadRoute({ mode: "fresh", route: "fresh", page: 1 });
}

els.searchForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const query = els.searchInput.value.trim();
  if (!query) {
    renderEmpty("Type a search term first.");
    return;
  }
  loadRoute({ mode: "search", route: "search", query, page: 1 });
});

els.resultsGrid.addEventListener("click", (event) => {
  const button = event.target.closest("button[data-action]");
  if (!button) return;
  const video = JSON.parse(button.dataset.video);
  openVideo(video, button.dataset.action === "play");
});

els.prevButton.addEventListener("click", () => {
  if (!state.pagination?.previous) return;
  loadRoute({
    mode: state.mode,
    route: state.route,
    query: state.query,
    verifiedType: state.verifiedType,
    page: state.pagination.previous,
  });
});

els.nextButton.addEventListener("click", () => {
  if (!state.pagination?.next) return;
  loadRoute({
    mode: state.mode,
    route: state.route,
    query: state.query,
    verifiedType: state.verifiedType,
    page: state.pagination.next,
  });
});

els.closeDialog.addEventListener("click", closeVideoDialog);
els.backHomeButton.addEventListener("click", goHomeFromPlayer);
els.videoDialog.addEventListener("cancel", () => {
  els.videoPlayer.pause();
});
els.videoDialog.addEventListener("close", () => {
  els.videoPlayer.pause();
});
els.videoPlayer.addEventListener("timeupdate", syncPlayerControls);
els.videoPlayer.addEventListener("durationchange", syncPlayerControls);
els.videoPlayer.addEventListener("play", syncPlayerControls);
els.videoPlayer.addEventListener("pause", syncPlayerControls);
els.videoPlayer.addEventListener("click", togglePlayback);
els.bigPlayButton.addEventListener("click", togglePlayback);
els.controlPlay.addEventListener("click", togglePlayback);
els.controlMute.addEventListener("click", () => {
  els.videoPlayer.muted = !els.videoPlayer.muted;
  syncPlayerControls();
});
els.progressTrack.addEventListener("click", (event) => {
  const rect = els.progressTrack.getBoundingClientRect();
  const ratio = (event.clientX - rect.left) / rect.width;
  if (Number.isFinite(els.videoPlayer.duration)) {
    els.videoPlayer.currentTime = Math.max(0, Math.min(1, ratio)) * els.videoPlayer.duration;
  }
});
els.controlFullscreen.addEventListener("click", () => {
  const frame = els.videoPlayer.closest(".player-frame");
  if (document.fullscreenElement) {
    document.exitFullscreen().catch(() => {});
  } else {
    frame?.requestFullscreen?.().catch(() => {});
  }
});
els.controlDownload.addEventListener("click", () => {
  window.open(downloadUrl(state.currentVideo || {}, "high"), "_blank", "noopener");
});
els.downloadButton.addEventListener("click", () => {
  window.open(downloadUrl(state.currentVideo || {}, "high"), "_blank", "noopener");
});
els.shareButton.addEventListener("click", async () => {
  const url = state.currentVideo?.url || location.href;
  if (navigator.share) {
    navigator.share({ title: els.dialogTitle.textContent, url }).catch(() => {});
  } else {
    await navigator.clipboard?.writeText(url).catch(() => {});
    els.shareButton.classList.add("is-active");
  }
});
els.saveButton.addEventListener("click", () => {
  els.saveButton.classList.toggle("is-active");
});
els.likeButton.addEventListener("click", () => {
  els.likeButton.classList.toggle("is-active");
  els.dislikeButton.classList.remove("is-active");
});
els.dislikeButton.addEventListener("click", () => {
  els.dislikeButton.classList.toggle("is-active");
  els.likeButton.classList.remove("is-active");
});
els.reportButton.addEventListener("click", () => {
  els.reportButton.classList.toggle("is-active");
});
els.commentsButton.addEventListener("click", () => {
  els.detailList.scrollIntoView({ behavior: "smooth", block: "center" });
});
els.controlSnapshot.addEventListener("click", () => {
  els.controlSnapshot.classList.toggle("is-active");
});

els.closeSettings.addEventListener("click", () => els.settingsDialog.close());

els.resetApiButton.addEventListener("click", () => {
  els.apiBaseInput.value = DEFAULT_API_BASE;
});

els.settingsForm.addEventListener("submit", (event) => {
  event.preventDefault();
  state.apiBase = cleanBase(els.apiBaseInput.value);
  detailsCache.clear();
  localStorage.setItem(API_STORAGE_KEY, state.apiBase);
  els.settingsDialog.close();
  setStatus(`API set to ${state.apiBase}`);
});

els.ageEnterButton.addEventListener("click", unlockSiteForAgeGate);
els.ageExitButton.addEventListener("click", () => {
  sessionStorage.removeItem(AGE_GATE_KEY);
  els.ageGateNote.textContent = "Access denied. Confirm that you are 18+ to enter.";
  lockSiteForAgeGate();
});

updatePager();
renderEmpty("Loading fresh videos...");
if (isAgeVerified()) {
  unlockSiteForAgeGate();
} else {
  lockSiteForAgeGate();
}
