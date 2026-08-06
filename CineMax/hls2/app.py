# ─── VCPro HLS Unified — versión Gradio / HuggingFace Spaces ────────────────
# Misma lógica de negocio que la app de escritorio (Tkinter), reescrita para
# correr como una HuggingFace Space con interfaz Gradio.
# ──────────────────────────────────────────────────────────────────────────

import sys, os, subprocess, threading, shutil, re, json, time, uuid, zipfile
import tarfile, queue, traceback
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
import unicodedata, urllib.request, urllib.parse

import gradio as gr

# ─── DEPENDENCIAS ────────────────────────────────────────────────────────────
_NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

def _pip_install(pkg):
    subprocess.check_call(
        [sys.executable, "-m", "pip", "install", "-U", pkg, "-q"],
    )

HF_OK = False
try:
    from huggingface_hub import HfApi, create_bucket, sync_bucket, list_buckets, list_bucket_tree
    HF_OK = True
except ImportError:
    try:
        _pip_install("huggingface_hub")
        from huggingface_hub import HfApi, create_bucket, sync_bucket, list_buckets, list_bucket_tree
        HF_OK = True
    except Exception:
        HF_OK = False

try:
    import requests
except ImportError:
    try:
        _pip_install("requests")
        import requests
    except Exception:
        requests = None  # GitHub upload will warn if missing

# ─── ARIA2C (BitTorrent — sin dependencias Python) ───────────────────────────
# En una Space (Linux), lo más fiable es agregar "aria2" a packages.txt para
# que el propio Space lo instale vía apt al construir la imagen. Como respaldo,
# intentamos localizarlo en PATH o descargar un binario estático (Linux/Win).
BASE_DIR   = Path(__file__).parent.resolve()
ARIA2_DIR  = BASE_DIR / "_aria2"
ARIA2_EXE  = ARIA2_DIR / ("aria2c.exe" if os.name == "nt" else "aria2c")

_ARIA2_WIN_URL   = ("https://github.com/aria2/aria2/releases/download/release-1.37.0/"
                     "aria2-1.37.0-win-64bit-build1.zip")
_ARIA2_LINUX_URL = ("https://github.com/aria2/aria2/releases/download/release-1.37.0/"
                     "aria2-1.37.0-linux-gnu-64bit-build1.tar.bz2")

def _find_aria2():
    if ARIA2_EXE.exists():
        return str(ARIA2_EXE)
    found = shutil.which("aria2c")
    return found

def _download_aria2(log_cb):
    ARIA2_DIR.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        log_cb("[Torrent] Descargando aria2c (Windows) desde GitHub...")
        tmp_zip = ARIA2_DIR / "aria2.zip"
        try:
            urllib.request.urlretrieve(_ARIA2_WIN_URL, tmp_zip)
            with zipfile.ZipFile(tmp_zip, "r") as z:
                for member in z.namelist():
                    if member.endswith("aria2c.exe"):
                        ARIA2_EXE.write_bytes(z.read(member))
                        break
            tmp_zip.unlink(missing_ok=True)
        except Exception as e:
            log_cb(f"[X] Error descargando aria2c: {e}")
            return False
    else:
        log_cb("[Torrent] aria2c no encontrado. Intentando descargar binario estático (Linux)...")
        tmp_tar = ARIA2_DIR / "aria2.tar.bz2"
        try:
            urllib.request.urlretrieve(_ARIA2_LINUX_URL, tmp_tar)
            with tarfile.open(tmp_tar, "r:bz2") as t:
                for member in t.getmembers():
                    if member.name.endswith("/aria2c") or member.name == "aria2c":
                        f = t.extractfile(member)
                        if f:
                            ARIA2_EXE.write_bytes(f.read())
                            ARIA2_EXE.chmod(0o755)
                            break
            tmp_tar.unlink(missing_ok=True)
        except Exception as e:
            log_cb(f"[X] No se pudo descargar aria2c automáticamente: {e}")
            log_cb("[Torrent] Agrega una línea 'aria2' al archivo packages.txt de "
                   "esta Space y reinicia; apt lo instalará al construir la imagen.")
            return False

    if ARIA2_EXE.exists():
        log_cb("[Torrent] aria2c descargado correctamente.")
        return True
    log_cb("[X] No se encontró aria2c tras el intento de descarga.")
    return False

def _ensure_aria2(log_cb=None):
    _msg = log_cb or (lambda m: None)
    path = _find_aria2()
    if path:
        return path
    _msg("[Torrent] aria2c no encontrado, intentando resolverlo automáticamente...")
    ok = _download_aria2(_msg)
    if ok:
        path = _find_aria2()
    if not path:
        _msg("[X] aria2c no disponible. La descarga por torrent no funcionará.")
    return path

LT_OK = bool(_find_aria2())

# ─── CONSTANTES ──────────────────────────────────────────────────────────────
TMDB_KEY = "3633a0416ea666f002ec317f40bdcf58"

RENDER_PROFILES = {
    720: {"label": "720p", "bitrate": "2800k", "maxrate": "3000k",
          "bufsize": "6000k", "level": "4.0", "codec_tag": "avc1.4d4020"},
    1080: {"label": "1080p", "bitrate": "5000k", "maxrate": "5350k",
           "bufsize": "10700k", "level": "4.1", "codec_tag": "avc1.640029"},
    2160: {"label": "2160p (4K, opcional)", "bitrate": "14000k", "maxrate": "15000k",
           "bufsize": "30000k", "level": "5.1", "codec_tag": "avc1.640033"},
}
AUDIO_BITRATE   = "128k"
AUDIO_RATE      = "48000"
HLS_SEG_SECONDS = "6"
AUTO_THUMB_COUNT = 100

# ─── HERRAMIENTAS EXTERNAS ───────────────────────────────────────────────────
def _get_bin(names, folder=""):
    sd = BASE_DIR
    for n in names:
        if (sd / n).exists(): return str(sd / n)
    if folder and (sd / folder).exists():
        for n in names:
            if (sd / folder / n).exists(): return str(sd / folder / n)
    for n in names:
        if shutil.which(n): return n
    return None

FFMPEG_PATH  = _get_bin(["ffmpeg.exe",  "ffmpeg"])
FFPROBE_PATH = _get_bin(["ffprobe.exe", "ffprobe"])
FFMPEG_OK    = bool(FFMPEG_PATH and FFPROBE_PATH)
YTDLP_PATH   = _get_bin(["yt-dlp.exe", "yt-dlp"], "yt-dlp")
YTDLP_OK     = bool(YTDLP_PATH)

VIDEO_EXTS = {".mp4",".mkv",".avi",".mov",".ts",".m2ts",".wmv",".flv",".webm",".mpg",".mpeg"}

def safe_name(s, maxlen=120):
    if not s: return "video"
    s = "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
    s = s.replace(" ", "_")
    s = re.sub(r'_+', '_', s)
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", s).strip("_")[:maxlen]

def to_leet(text):
    if not text: return "video"
    rep = {"a":"4","A":"4","i":"1","I":"1","t":"7","T":"7","o":"0","O":"0","e":"3","E":"3"}
    return safe_name("".join(rep.get(c, c) for c in text))

def clean_repo(n):
    n = re.sub(r"[^a-zA-Z0-9_-]", "-", n)
    return re.sub(r"-+", "-", n).strip("-")[:100]

def fmt_dur(secs):
    s = int(secs)
    return f"{s//3600:02d}:{(s%3600)//60:02d}:{s%60:02d}"

def fmt_size(b):
    if b < 1024: return f"{b} B"
    if b < 1024**2: return f"{b/1024:.1f} KB"
    if b < 1024**3: return f"{b/1024**2:.1f} MB"
    return f"{b/1024**3:.2f} GB"

# ─── DIAGNÓSTICO DE CRASHES A NIVEL WINDOWS (NTSTATUS) ───────────────────────
_WIN_NTSTATUS_HINTS = {
    0xC0000005: "ACCESS_VIOLATION — el proceso crasheó al iniciar (build corrupto, incompleto).",
    0xC0000135: "DLL_NOT_FOUND — falta una DLL que el ejecutable necesita para arrancar.",
    0xC0000138: "ORDINAL_NOT_FOUND — hay una DLL presente pero de versión incompatible.",
    0xC0000139: "ENTRY_POINT_NOT_FOUND — una DLL cargada no tiene la función esperada.",
    0xC000007B: "INVALID_IMAGE_FORMAT — arquitectura incorrecta.",
    0xC0000409: "STACK_BUFFER_OVERRUN — el proceso crasheó de forma anómala.",
}

def _decode_return_code(code):
    try:
        code = int(code)
    except Exception:
        return None
    unsigned = code + (1 << 32) if code < 0 else code
    if unsigned >= 0xC0000000:
        hexcode = f"0x{unsigned:08X}"
        hint = _WIN_NTSTATUS_HINTS.get(unsigned)
        if not hint:
            hint = "el proceso crasheó a nivel de Windows antes de poder ejecutarse."
        return (f"{hexcode} → {hint}\n")
    return None

def fetch_tmdb(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        ctx = None
        try:
            import ssl, certifi
            ctx = ssl.create_default_context(cafile=certifi.where())
        except Exception:
            ctx = None
        with urllib.request.urlopen(req, timeout=12, context=ctx) as r:
            raw = r.read().decode()
        return json.loads(raw)
    except urllib.error.HTTPError as e:
        body = ""
        try: body = e.read().decode()[:200]
        except Exception: pass
        if e.code == 401:
            raise RuntimeError("API key de TMDb inválida o revocada.") from e
        raise RuntimeError(f"TMDb HTTP {e.code}: {body or e.reason}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"Sin conexión a TMDb: {e.reason}") from e
    except TimeoutError:
        raise RuntimeError("TMDb no respondió a tiempo (timeout).")
    except json.JSONDecodeError as e:
        raise RuntimeError(f"TMDb devolvió una respuesta no válida: {e}") from e

def _even(n):
    n = int(n)
    return n if n % 2 == 0 else n - 1

def _calc_width(src_w, src_h, target_h):
    if not src_w or not src_h:
        return _even(target_h * 16 // 9)
    w = target_h * (src_w / src_h)
    return max(2, _even(round(w)))

# ─── FFPROBE ──────────────────────────────────────────────────────────────────
def probe(source, log_cb):
    info = {"audio": [], "subs": [], "duration": 0.0, "title": "",
            "bit_rate": 0, "width": 0, "height": 0}

    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.\-]*://", str(source)):
        p = Path(source)
        if not p.exists():
            log_cb(f"[X] ffprobe: el archivo no existe → {source}")
            return info
        try:
            if p.stat().st_size <= 0:
                log_cb(f"[X] ffprobe: el archivo está vacío (0 bytes) → {source}")
                return info
        except Exception:
            pass

    if not (FFPROBE_PATH or shutil.which("ffprobe")):
        log_cb("[X] ffprobe: no se encontró el ejecutable ffprobe")
        return info

    try:
        cmd = [FFPROBE_PATH or "ffprobe", "-v", "error",
               "-print_format", "json", "-show_format", "-show_streams", source]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60,
                           creationflags=_NO_WINDOW)
        if r.returncode != 0:
            err_detail = (r.stderr or r.stdout or "(sin salida de error)").strip()
            err_lines = [ln for ln in err_detail.splitlines() if ln.strip()][-6:]
            log_cb(f"[X] ffprobe falló (code {r.returncode}) sobre: {source}")
            hint = _decode_return_code(r.returncode)
            if hint:
                log_cb(f"    │ {hint}")
            else:
                for ln in err_lines:
                    log_cb(f"    │ {ln}")
            return info
        if not r.stdout.strip():
            log_cb(f"[X] ffprobe: no devolvió datos (stdout vacío) sobre: {source}")
            if r.stderr.strip():
                log_cb(f"    │ {r.stderr.strip()[:400]}")
            return info
        data = json.loads(r.stdout)
        tags = data.get("format", {}).get("tags", {})
        info["title"]    = (tags.get("title") or tags.get("TITLE") or "").strip()
        info["duration"] = float(data.get("format", {}).get("duration", 0) or 0)
        info["bit_rate"] = int(data.get("format", {}).get("bit_rate", 0) or 0)
        ai = si = 0
        for s in data.get("streams", []):
            t, ct = s.get("tags", {}), s.get("codec_type", "")
            if ct == "video" and not info["width"]:
                info["width"]  = int(s.get("width") or 0)
                info["height"] = int(s.get("height") or 0)
            elif ct == "audio":
                info["audio"].append({"idx": ai, "real_idx": s.get("index"),
                                      "codec": s.get("codec_name","?"),
                                      "lang": t.get("language","und"),
                                      "title": t.get("title","")})
                ai += 1
            elif ct == "subtitle":
                info["subs"].append({"idx": si, "real_idx": s.get("index"),
                                     "codec": s.get("codec_name","?"),
                                     "lang": t.get("language","und"),
                                     "title": t.get("title","")})
                si += 1
        log_cb(f"[ffprobe] {fmt_dur(info['duration'])} | "
               f"{info['width']}x{info['height']} | audio:{ai} | subs:{si}")
    except Exception as e:
        log_cb(f"[X] ffprobe: {e}")
    return info

# ─── FFMPEG CON PROGRESO ──────────────────────────────────────────────────────
def run_ffmpeg(cmd, total, log_cb, progress_cb, label, cancel_flag, cwd=None):
    from collections import deque
    tail = deque(maxlen=25)
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                universal_newlines=True, bufsize=1,
                                creationflags=_NO_WINDOW, cwd=cwd)
        pat = re.compile(r"time=(\d+):(\d+):(\d+)\.(\d+)")
        for line in proc.stderr:
            if cancel_flag[0]: proc.terminate(); return False
            tail.append(line.rstrip())
            m = pat.search(line)
            if m:
                h, mi, s, cs = map(int, m.groups())
                cur = h*3600 + mi*60 + s + cs/100
                pct = min(99, int(cur / max(total, 1) * 100))
                progress_cb(pct, f"{label}  {pct}%  [{fmt_dur(cur)}/{fmt_dur(total)}]")
        proc.wait()
        if proc.returncode != 0:
            log_cb(f"[X] ffmpeg falló (code {proc.returncode}) en: {label}")
            log_cb(f"    │ cmd: {' '.join(str(c) for c in cmd)}")
            hint = _decode_return_code(proc.returncode)
            if hint:
                log_cb(f"    │ {hint}")
            else:
                useful = [ln for ln in tail if ln.strip()]
                for ln in useful[-12:]:
                    log_cb(f"    │ {ln}")
        return proc.returncode == 0
    except Exception as e:
        log_cb(f"[ERR] ffmpeg: {e}")
        for ln in tail:
            log_cb(f"    │ {ln}")
        return False

# ─── DESCARGA YT-DLP ─────────────────────────────────────────────────────────
def download_with_ytdlp(url, tmp_dir, idx, log_cb, progress_cb, cancel_flag):
    if not YTDLP_OK:
        log_cb("[X] yt-dlp no encontrado."); return None
    out = str(tmp_dir / f"source_{idx}.%(ext)s")
    cmd = [YTDLP_PATH, "--newline", "--no-warnings", "-f", "bestvideo+bestaudio/best", "-o", out, url]
    log_cb(f"[yt-dlp] Descargando {url} ...")
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                universal_newlines=True, bufsize=1,
                                creationflags=_NO_WINDOW)
        pat = re.compile(r"\[download\]\s+(\d+\.\d+)%")
        for line in proc.stdout:
            if cancel_flag[0]: proc.terminate(); return None
            m = pat.search(line)
            if m:
                pct = float(m.group(1))
                progress_cb(int(pct), f"[yt-dlp] {pct:.1f}%")
        proc.wait()
        if proc.returncode == 0:
            dl = list(tmp_dir.glob(f"source_{idx}.*"))
            if dl: log_cb("[yt-dlp] OK"); return str(dl[0])
        log_cb(f"[yt-dlp] Exit code: {proc.returncode}"); return None
    except Exception as e:
        log_cb(f"[ERR] yt-dlp: {e}"); return None

# ─── DESCARGA BITTORRENT via aria2c ──────────────────────────────────────────
_ARIA2_PROG = re.compile(
    r"\[#\w+\s+([\d.]+\w+)/([\d.]+\w+)\((\d+)%\).*?DL:([\d.]+\w+).*?ETA:(\S+)\]"
)

def download_torrent(torrent_src, save_dir, log_cb, progress_cb, cancel_flag):
    aria2 = _ensure_aria2(log_cb)
    if not aria2:
        return []

    save_dir = Path(save_dir)
    save_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        aria2,
        "--dir", str(save_dir),
        "--seed-time=0",
        "--max-connection-per-server=4",
        "--split=4",
        "--bt-enable-lpd=true",
        "--enable-dht=true",
        "--enable-dht6=false",
        "--follow-torrent=mem",
        "--console-log-level=warn",
        "--summary-interval=2",
        "--bt-stop-timeout=0",
        "--file-allocation=none",
        "--check-integrity=true",
        "--bt-detach-seed-only=true",
    ]

    if str(torrent_src).startswith("magnet:"):
        cmd.append(str(torrent_src))
        log_cb(f"[Torrent] Magnet: {str(torrent_src)[:72]}...")
    else:
        cmd.extend(["--input-file", str(torrent_src)])
        log_cb(f"[Torrent] Archivo: {Path(torrent_src).name}")

    log_cb(f"[Torrent] Iniciando aria2c en {save_dir}...")

    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            creationflags=_NO_WINDOW,
        )
    except Exception as e:
        log_cb(f"[X] No se pudo lanzar aria2c: {e}")
        return []

    last_pct = 0
    for raw in proc.stdout:
        if cancel_flag[0]:
            proc.terminate()
            log_cb("[Torrent] Cancelado por usuario.")
            return []
        line = raw.rstrip()
        if not line:
            continue

        m = _ARIA2_PROG.search(line)
        if m:
            done_str, total_str, pct_str, dl_str, eta_str = m.groups()
            pct = int(pct_str)
            label = (f"[Torrent] {pct}%  {done_str}/{total_str}"
                     f"  DL:{dl_str}/s  ETA:{eta_str}")
            progress_cb(pct, label)
            if pct != last_pct and pct % 5 == 0:
                log_cb(label)
            last_pct = pct
        elif any(k in line for k in ("Download complete", "Checksum")):
            log_cb(f"[Torrent] {line}")
        elif line.startswith("[ERROR]") or "Exception" in line:
            log_cb(f"[X] aria2c: {line}")

    proc.wait()
    if proc.returncode not in (0, None):
        log_cb(f"[WARN] aria2c salió con código {proc.returncode}")

    videos = sorted(
        [f for f in save_dir.rglob("*") if f.suffix.lower() in VIDEO_EXTS],
        key=lambda f: f.stat().st_size, reverse=True,
    )
    if videos:
        log_cb(f"[Torrent] {len(videos)} video(s) encontrado(s) en {save_dir.name}.")
    else:
        log_cb("[WARN] Torrent completado pero no se encontraron videos.")
    return [str(v) for v in videos]

def download_torrents_all(torrent_sources, save_dir, log_cb, progress_cb, cancel_flag):
    all_videos = []
    total = len(torrent_sources)
    for idx, src in enumerate(torrent_sources):
        if cancel_flag[0]: break
        log_cb(f"\n[Torrent {idx+1}/{total}] {src[:80]}...")
        sub_dir = Path(save_dir) / f"torrent_{idx+1}"
        def _prog(p, l, _idx=idx):
            overall = int((_idx / total + p / total / 100) * 100)
            progress_cb(overall, l)
        videos = download_torrent(src, sub_dir, log_cb, _prog, cancel_flag)
        all_videos.extend(videos)
    return all_videos


# ─── EXTRAER SUBTÍTULOS → VTT ─────────────────────────────────────────────────
def extract_subs_vtt(src, work_dir, base_name, log_cb, progress_cb, dur, cancel_flag):
    info = probe(src, log_cb)
    for sub in info.get("subs", []):
        if cancel_flag[0]: break
        si, ri = sub["idx"], sub["real_idx"]
        lang = sub.get("lang","und")
        lbl  = f"sub{si:02d}_{lang}_{safe_name(sub.get('title',''),30)}".strip("_")
        srt = work_dir / f"{base_name}_{lbl}.srt"
        vtt = work_dir / f"{base_name}_{lbl}.vtt"
        run_ffmpeg([FFMPEG_PATH or "ffmpeg", "-y", "-i", src,
                    "-map", f"0:{ri}", "-c:s", "srt", str(srt)],
                   dur, log_cb, progress_cb, f"Sub {si}", cancel_flag)
        if srt.exists() and srt.stat().st_size > 0:
            try:
                lines = srt.read_text(encoding="utf-8", errors="replace").splitlines()
                vtt_lines = ["WEBVTT", ""]
                i = 0
                while i < len(lines):
                    ln = lines[i].strip()
                    if re.match(r"^\d+$", ln): i += 1; continue
                    ts = re.match(r"(\d{2}:\d{2}:\d{2}),(\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}),(\d{3})", ln)
                    if ts:
                        vtt_lines.append(f"{ts.group(1)}.{ts.group(2)} --> {ts.group(3)}.{ts.group(4)}")
                        i += 1
                        while i < len(lines) and lines[i].strip():
                            vtt_lines.append(lines[i].rstrip()); i += 1
                        vtt_lines.append(""); continue
                    i += 1
                vtt.write_text("\n".join(vtt_lines), encoding="utf-8")
                srt.unlink()
                log_cb(f"[OK] Sub {lang} → VTT")
            except Exception as e:
                log_cb(f"[X] VTT conv: {e}")


def _lang_name(lang):
    LANG_NAMES = {
        "spa":"Español","eng":"English","jpn":"Japonés",
        "por":"Portugués","lat":"Latino","fre":"Francés",
        "ita":"Italiano","und":"Desconocido"
    }
    return LANG_NAMES.get((lang or "und").lower(), (lang or "und").upper())

def _generate_thumbnails_auto(source, ep_dir, dur, log_cb, progress_cb, cancel_flag,
                              num_thumbnails=AUTO_THUMB_COUNT):
    thumbs_dir = ep_dir / "thumbnails"
    thumbs_dir.mkdir(parents=True, exist_ok=True)
    if num_thumbnails < 2:
        num_thumbnails = 2
    if dur <= 0:
        dur = 1
    interval = dur / (num_thumbnails - 1)
    epsilon  = 0.1
    timestamps = [0.0]
    for i in range(1, num_thumbnails - 1):
        timestamps.append(min(interval * i, dur - epsilon))
    timestamps.append(dur - epsilon if dur > epsilon else 0)

    for idx, ts in enumerate(timestamps, start=1):
        if cancel_flag[0]: break
        h = int(ts // 3600); mnt = int((ts % 3600) // 60); s = ts % 60
        ts_str = f"{h:02d}:{mnt:02d}:{s:06.3f}"
        thumb_path = thumbs_dir / f"thumb{idx}.webp"
        cmd = [FFMPEG_PATH or "ffmpeg", "-y", "-ss", ts_str, "-i", source,
               "-vframes", "1", "-s", "160x90", "-f", "webp", str(thumb_path)]
        try:
            subprocess.run(cmd, capture_output=True, timeout=30, creationflags=_NO_WINDOW)
        except Exception as e:
            log_cb(f"[WARN] Miniatura {idx}: {e}")
        if idx % 20 == 0 or idx == num_thumbnails:
            progress_cb(min(99, int(idx / num_thumbnails * 100)),
                        f"Miniaturas {idx}/{num_thumbnails}")
    log_cb(f"[OK] {num_thumbnails} miniaturas generadas → thumbnails/")

# ─── NÚCLEO: RENDERIZADO HLS ──────────────────────────────────────────────────
def render_hls(source, is_url, work_dir, file_name, log_cb, progress_cb, cancel_flag,
               render_mode="copy", resolutions=None):
    tmp_dl = work_dir.parent / f"tmp_dl_{uuid.uuid4().hex[:6]}"
    tmp_dl.mkdir(parents=True, exist_ok=True)
    direct = source

    try:
        if is_url and YTDLP_OK:
            dl = download_with_ytdlp(source, tmp_dl, 0, log_cb, progress_cb, cancel_flag)
            if not dl or cancel_flag[0]:
                log_cb("[X] Descarga fallida o cancelada.")
                return False
            direct = dl

        if cancel_flag[0]: return False

        if not is_url:
            p = Path(direct)
            if not p.exists():
                log_cb(f"[X] El archivo fuente no existe: {direct}")
                return False
            try:
                sz = p.stat().st_size
            except Exception:
                sz = 0
            if sz <= 0:
                log_cb(f"[X] El archivo fuente está vacío (0 bytes): {direct}")
                return False
            log_cb(f"[OK] Fuente local verificada: {p.name} ({fmt_size(sz)})")

        info         = probe(direct, log_cb)
        if info["duration"] <= 0 and info["width"] == 0 and info["height"] == 0:
            log_cb("[X] ffprobe no pudo leer el archivo. Abortando este video.")
            return False
        dur          = info["duration"] if info["duration"] > 0 else 1
        audio_tracks = info.get("audio", [])
        bit_rate     = info.get("bit_rate", 0)
        src_w, src_h = info.get("width", 0), info.get("height", 0)

        # ─── NUEVA LÓGICA DE BITRATE Y RESOLUCIÓN ─────────────────────────────
        # Si el bitrate es mayor a 5 Mbps (5,000,000 bps), forzamos renderización (auto).
        # De lo contrario (<= 5 Mbps), simplemente copiamos (copy).
        if bit_rate > 5_000_000:
            render_mode = "auto"
        else:
            render_mode = "copy"
            
        # Forzar siempre la resolución 1080p y omitir las demás
        resolutions = [1080]
        # ──────────────────────────────────────────────────────────────────────

        ep_dir = work_dir / file_name
        ep_dir.mkdir(parents=True, exist_ok=True)

        if render_mode == "scratch":
            ok = _render_scratch(direct, ep_dir, file_name, resolutions or [720, 1080],
                                 audio_tracks, dur, src_w, src_h, bit_rate,
                                 log_cb, progress_cb, cancel_flag)
        elif render_mode == "auto":
            ok = _render_auto(direct, ep_dir, file_name, resolutions or [720, 1080],
                              audio_tracks, dur, src_w, src_h, bit_rate,
                              log_cb, progress_cb, cancel_flag)
        else:
            ok = _render_copy(direct, work_dir, ep_dir, file_name, audio_tracks,
                              dur, bit_rate, log_cb, progress_cb, cancel_flag)

        if not ok and not cancel_flag[0]:
            log_cb("[X] Renderizado terminó con error.")

        extract_subs_vtt(direct, work_dir, file_name, log_cb, progress_cb, dur, cancel_flag)

        try:
            dl_p = Path(direct)
            if tmp_dl in dl_p.parents and dl_p.exists():
                dl_p.unlink(); log_cb("[OK] Video descargado eliminado (espacio).")
        except Exception as e:
            log_cb(f"[WARN] No se pudo borrar video: {e}")

        return ok and not cancel_flag[0]

    finally:
        shutil.rmtree(tmp_dl, ignore_errors=True)


def _render_copy(direct, work_dir, ep_dir, file_name, audio_tracks, dur, bit_rate,
                 log_cb, progress_cb, cancel_flag):
    info2 = probe(direct, lambda *_: None)
    h = info2.get("height", 1080)
    res_label = f"{h}p" if h else "video"

    tmp_master = f"_tmp_master_{file_name}.m3u8"

    cmd = [FFMPEG_PATH or "ffmpeg", "-y", "-i", direct, "-map", "0:v:0"]
    for i in range(len(audio_tracks)):
        cmd += ["-map", f"0:a:{i}"]

    cmd += ["-c:v", "copy"]
    for i in range(len(audio_tracks)):
        cmd += [f"-c:a:{i}", "libmp3lame", f"-b:a:{i}", AUDIO_BITRATE, f"-ac:{i}", "2"]

    if audio_tracks:
        var_map = f"v:0,name:{res_label} " + " ".join(
            f"a:{i},name:Aud{i}_{t.get('lang','und')}"
            for i, t in enumerate(audio_tracks)
        )
    else:
        var_map = f"v:0,name:{res_label}"

    cmd += ["-f", "hls", "-hls_time", "10", "-hls_playlist_type", "vod",
            "-master_pl_name", tmp_master,
            "-hls_segment_filename", f"{file_name}/%v/seg_%05d.ts",
            "-var_stream_map", var_map.strip(),
            f"{file_name}/%v/index.m3u8"]

    log_cb("[ffmpeg] Codificando HLS (copiar simultáneo)...")
    ok = run_ffmpeg(cmd, dur, log_cb, progress_cb, "Renderizando HLS (copiar)", cancel_flag, cwd=str(work_dir))

    for f in work_dir.rglob(tmp_master): f.unlink(missing_ok=True)
    for f in work_dir.rglob("master.m3u8"): f.unlink(missing_ok=True)

    master_path = work_dir / f"{file_name}_master.m3u8"
    if not cancel_flag[0]:
        w  = info2.get("width", 1920)
        bw    = bit_rate if bit_rate > 0 else 8_000_000
        abw   = int(bw * 0.6)

        lines = ["#EXTM3U", "#EXT-X-VERSION:6", ""]

        if audio_tracks:
            lines.append("# AUDIO GROUP")
            lang_count = {}
            for i, t in enumerate(audio_tracks):
                lang    = t.get("lang", "und")
                nice    = _lang_name(lang)
                cnt     = lang_count.get(lang, 0)
                if cnt: nice += f" {cnt+1}"
                lang_count[lang] = cnt + 1
                default = "YES" if i == 0 else "NO"
                uri     = f"{file_name}/Aud{i}_{lang}/index.m3u8"
                lines.append(
                    f'#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="audio",'
                    f'NAME="{nice}",LANGUAGE="{lang}",'
                    f'DEFAULT={default},AUTOSELECT=YES,URI="{uri}"'
                )
            lines.append("")

        audio_attr = ',AUDIO="audio"' if audio_tracks else ""
        codec_v = RENDER_PROFILES.get(h, RENDER_PROFILES[1080])["codec_tag"]

        lines.append(f"# VIDEO {res_label}")
        lines.append(f'#EXT-X-STREAM-INF:BANDWIDTH={bw},AVERAGE-BANDWIDTH={abw},RESOLUTION={w}x{h},CODECS="{codec_v}"{audio_attr}')
        lines.append(f"{file_name}/{res_label}/index.m3u8")
        lines.append("")

        master_path.write_text("\n".join(lines).strip(), encoding="utf-8")
        log_cb(f"[OK] Master (copiar) → {file_name}_master.m3u8")

    return ok


def _render_scratch(direct, ep_dir, file_name, resolutions, audio_tracks, dur,
                    src_w, src_h, bit_rate, log_cb, progress_cb, cancel_flag):
    return _render_multi_res(direct, ep_dir, file_name, resolutions, audio_tracks,
                             dur, src_w, src_h, bit_rate, log_cb, progress_cb,
                             cancel_flag, gen_thumbnails=False)


def _render_auto(direct, ep_dir, file_name, resolutions, audio_tracks, dur,
                 src_w, src_h, bit_rate, log_cb, progress_cb, cancel_flag):
    return _render_multi_res(direct, ep_dir, file_name, resolutions, audio_tracks,
                             dur, src_w, src_h, bit_rate, log_cb, progress_cb,
                             cancel_flag, gen_thumbnails=True)


def _render_multi_res(direct, ep_dir, file_name, resolutions, audio_tracks, dur,
                      src_w, src_h, bit_rate, log_cb, progress_cb, cancel_flag,
                      gen_thumbnails=False):
    usable_res = sorted(resolutions) if resolutions else [720]

    if src_h and max(usable_res) > src_h:
        log_cb(f"[WARN] El video fuente ({src_h}p) es menor a algunas calidades elegidas. Se forzará el escalado (upscale).")

    for res in usable_res:
        (ep_dir / f"{res}p").mkdir(parents=True, exist_ok=True)
    for i, track in enumerate(audio_tracks):
        lang = track.get("lang", "und")
        (ep_dir / f"Aud{i}_{lang}").mkdir(parents=True, exist_ok=True)

    cmd = [FFMPEG_PATH or "ffmpeg", "-y", "-i", direct]

    for _ in usable_res:
        cmd.extend(["-map", "0:v:0"])
    for track in audio_tracks:
        cmd.extend(["-map", f"0:{track['real_idx']}"])

    for i, res in enumerate(usable_res):
        profile = RENDER_PROFILES.get(res, RENDER_PROFILES[720])
        cmd.extend([
            f"-c:v:{i}", "libx264",
            f"-profile:v:{i}", "high", f"-level:v:{i}", profile["level"],
            f"-preset:v:{i}", "fast",
            f"-b:v:{i}", profile["bitrate"],
            f"-maxrate:v:{i}", profile["maxrate"],
            f"-minrate:v:{i}", profile["bitrate"],
            f"-bufsize:v:{i}", profile["bufsize"],
            f"-filter:v:{i}", f"scale=-2:{res}:flags=lanczos",
            f"-pix_fmt:v:{i}", "yuv420p",
            f"-g:v:{i}", "48", f"-keyint_min:v:{i}", "48", f"-sc_threshold:v:{i}", "0"
        ])

    for i, track in enumerate(audio_tracks):
        cmd.extend([
            f"-c:a:{i}", "libmp3lame",
            f"-b:a:{i}", AUDIO_BITRATE,
            f"-ar:a:{i}", AUDIO_RATE,
            f"-ac:a:{i}", "2"
        ])

    var_map = []
    for i, res in enumerate(usable_res):
        var_map.append(f"v:{i},name:{res}p")
    for i, track in enumerate(audio_tracks):
        lang = track.get("lang", "und")
        var_map.append(f"a:{i},name:Aud{i}_{lang}")

    cmd.extend([
        "-max_muxing_queue_size", "9999",
        "-f", "hls",
        "-hls_time", HLS_SEG_SECONDS,
        "-hls_playlist_type", "vod",
        "-var_stream_map", " ".join(var_map),
        "-master_pl_name", "dummy_master.m3u8",
        "-hls_segment_filename", "%v/seg_%05d.ts",
        "%v/index.m3u8"
    ])

    log_cb(f"[Video] Renderizando simultáneamente {len(usable_res)} calidades (CBR, Rápido) y {len(audio_tracks)} audios...")

    ok = run_ffmpeg(cmd, dur, log_cb, progress_cb, "Render Simultáneo", cancel_flag, cwd=str(ep_dir))

    if not ok:
        return False

    dummy = ep_dir / "dummy_master.m3u8"
    if dummy.exists():
        dummy.unlink()

    audio_results = [(i, t, f"Aud{i}_{t.get('lang', 'und')}/index.m3u8") for i, t in enumerate(audio_tracks)]
    video_results = [(r, RENDER_PROFILES.get(r, RENDER_PROFILES[720]), f"{r}p/index.m3u8") for r in usable_res]

    master_path = ep_dir.parent / f"{file_name}_master.m3u8"
    lines = ["#EXTM3U", "#EXT-X-VERSION:6", ""]

    if audio_results:
        lines.append("# AUDIO GROUP")
        lang_count = {}
        for i, track, uri in audio_results:
            lang    = track.get("lang", "und")
            nice    = _lang_name(lang)
            cnt     = lang_count.get(lang, 0)
            if cnt: nice += f" {cnt+1}"
            lang_count[lang] = cnt + 1
            default = "YES" if i == audio_results[0][0] else "NO"
            full_uri = f"{file_name}/{uri}"
            lines.append(
                f'#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="audio",'
                f'NAME="{nice}",LANGUAGE="{lang}",'
                f'DEFAULT={default},AUTOSELECT=YES,URI="{full_uri}"'
            )
        lines.append("")

    audio_attr = ',AUDIO="audio"' if audio_results else ""
    audio_bw   = int(AUDIO_BITRATE.rstrip("k")) * 1000

    for res, profile, uri in sorted(video_results, key=lambda x: x[0]):
        v_bw   = int(profile["bitrate"].rstrip("k")) * 1000
        total_bw = v_bw + (audio_bw if audio_results else 0)
        width  = _calc_width(src_w, src_h, res)
        codecs = f'CODECS="{profile["codec_tag"]}"'

        lines.append(f"# VIDEO {res}p")
        lines.append(
            f"#EXT-X-STREAM-INF:BANDWIDTH={total_bw},"
            f"AVERAGE-BANDWIDTH={int(total_bw*0.85)},"
            f"RESOLUTION={width}x{res},{codecs}{audio_attr}"
        )
        lines.append(f"{file_name}/{uri}")
        lines.append("")

    master_path.write_text("\n".join(lines).strip(), encoding="utf-8")
    log_cb(f"[OK] Master ({len(video_results)} calidad(es) + "
          f"{len(audio_results)} audio(s) simultáneos) → {file_name}_master.m3u8")

    if gen_thumbnails and not cancel_flag[0]:
        log_cb("[Auto] Generando miniaturas...")
        _generate_thumbnails_auto(direct, ep_dir, dur, log_cb, progress_cb, cancel_flag)

    return True


# ─── SUBIDA HUGGINGFACE BUCKETS ───────────────────────────────────────────────
def _parse_retry_after(msg):
    m = re.search(r"[Rr]etry after (\d+) second", msg)
    if m: return int(m.group(1)) + 5
    m = re.search(r"retry.*?(\d+)\s*hour", msg)
    if m: return int(m.group(1)) * 3600 + 30
    m = re.search(r"retry.*?(\d+)\s*minute", msg)
    if m: return int(m.group(1)) * 60 + 10
    return 300

def _local_file_set(local_folder):
    base = Path(local_folder)
    out = set()
    for p in base.rglob("*"):
        if p.is_file():
            out.add(p.relative_to(base).as_posix())
    return out

def _remote_file_set(repo_id, remote_path, hf_token, log_cb):
    out = set()
    try:
        for item in list_bucket_tree(repo_id, prefix=remote_path, recursive=True, token=hf_token):
            path = getattr(item, "path", None)
            if not path:
                continue
            itype = getattr(item, "type", None)
            if itype and itype != "file":
                continue
            if path.endswith("/"):
                continue
            rel = path[len(remote_path):].lstrip("/") if path.startswith(remote_path) else path
            if rel:
                out.add(rel)
    except Exception as e:
        log_cb(f"[WARN] No se pudo listar el bucket para verificar ({e}); "
               f"se asume que la subida está incompleta.")
        return None
    return out

def upload_huggingface(hf_token, repo_id, local_folder, remote_path,
                       log_cb, progress_cb, cancel_flag):
    if not HF_OK:
        log_cb("[WARN] huggingface_hub no disponible. Saltando subida HF.")
        return False

    local_files = _local_file_set(local_folder)
    total_local = len(local_files)
    if total_local == 0:
        log_cb("[WARN] No hay archivos locales para subir.")
        return True

    MAX = 6
    for attempt in range(1, MAX + 1):
        if cancel_flag[0]: return False
        try:
            log_cb(f"\n[HF] Sincronizando al Bucket {repo_id}/{remote_path}  "
                   f"(intento {attempt}/{MAX}, {total_local} archivo(s) locales)")
            progress_cb(50, f"Enviando al Bucket... ({attempt}/{MAX})")

            create_bucket(repo_id, exist_ok=True, token=hf_token)
            remote_uri = f"hf://buckets/{repo_id}/{remote_path}"
            sync_bucket(str(local_folder), remote_uri, token=hf_token)

            log_cb("[HF] Verificando integridad de la subida...")
            remote_files = _remote_file_set(repo_id, remote_path, hf_token, log_cb)

            if remote_files is None:
                log_cb(f"[WARN] Verificación no disponible en intento {attempt}. Reintentando...")
                time.sleep(5 * attempt)
                continue

            missing = local_files - remote_files
            if not missing:
                log_cb(f"[OK] Verificado: los {total_local} archivo(s) están en el Bucket.")
                progress_cb(70, "HuggingFace Bucket: listo (verificado)")
                return True

            pct_ok = int((total_local - len(missing)) / total_local * 100)
            log_cb(f"[WARN] Faltan {len(missing)}/{total_local} archivo(s) en el Bucket "
                   f"({pct_ok}% completo). Reintentando solo lo faltante...")
            for m in sorted(missing)[:10]:
                log_cb(f"    │ falta: {m}")
            if len(missing) > 10:
                log_cb(f"    │ ... y {len(missing) - 10} más.")
            time.sleep(3 * attempt)

        except Exception as e:
            err = str(e)
            if any(x in err for x in ("401", "403", "unauthorized", "Unauthorized")):
                log_cb(f"[X] HF auth error: {e}"); return False
            elif "429" in err or "rate limit" in err.lower() or "Too Many Requests" in err:
                wait = _parse_retry_after(err)
                log_cb(f"[WARN] Rate limit 429. Esperando {wait}s...")
                elapsed = 0
                while elapsed < wait and not cancel_flag[0]:
                    chunk = min(30, wait - elapsed); time.sleep(chunk); elapsed += chunk
                    if wait - elapsed > 0: log_cb(f"[HF] {wait - elapsed}s restantes...")
            elif "409" in err or "conflict" in err.lower():
                wait = 10 * attempt; log_cb(f"[WARN] Conflicto 409. Esperando {wait}s..."); time.sleep(wait)
            elif any(x in err for x in ("500", "502", "503", "504")):
                wait = 15 * attempt; log_cb(f"[WARN] Error HF servidor. Esperando {wait}s..."); time.sleep(wait)
            else:
                log_cb(f"[WARN] Intento {attempt}: {e}"); time.sleep(5 * attempt)

    log_cb(f"[X] HF: no se pudo confirmar la subida completa tras {MAX} intentos.")
    return False


# ─── SUBIDA GITHUB ────────────────────────────────────────────────────────────
def _run_git(cmd, cwd, check=True):
    res = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                         creationflags=_NO_WINDOW)
    if check and res.returncode != 0:
        raise RuntimeError(f"git error: {res.stderr.strip()[:400]}")
    return res

def upload_github(gh_token, repo_name, local_folder, manifest_file,
                  batch_size, log_cb, progress_cb, cancel_flag):
    if not requests:
        log_cb("[X] 'requests' no instalado. Saltando subida GitHub."); return None
    headers = {"Authorization": f"token {gh_token}"}

    rr = requests.post("https://api.github.com/user/repos", headers=headers,
                       json={"name": repo_name, "private": True}, timeout=30)
    if rr.status_code in (200, 201):
        html_url = rr.json()["html_url"]
    elif rr.status_code == 422:
        u = requests.get("https://api.github.com/user", headers=headers, timeout=30)
        uname = u.json()["login"]
        html_url = f"https://github.com/{uname}/{repo_name}"
        log_cb("[GH] Repositorio existente, actualizando...")
    else:
        log_cb(f"[X] GitHub API {rr.status_code}: {rr.text[:200]}"); return None

    git_url = html_url.replace("https://", f"https://{gh_token}@") + ".git"
    gd = str(local_folder)

    _run_git(["git", "init"], gd)
    _run_git(["git", "config", "user.email", "vcpro@bot.com"], gd)
    _run_git(["git", "config", "user.name",  "VCProBot"],      gd)
    _run_git(["git", "checkout", "-b", "main"],                gd)
    _run_git(["git", "remote", "remove", "origin"], gd, check=False)
    _run_git(["git", "remote", "add", "origin", git_url], gd)
    _run_git(["git", "config", "http.postBuffer", "524288000"], gd)

    all_files_root = []
    for root, _dirs, files in os.walk(gd):
        for f in files:
            rel = os.path.relpath(os.path.join(root, f), gd)
            if ".git" not in rel.split(os.sep):
                all_files_root.append(rel)

    is_dash = "mpd" in manifest_file.lower()
    ext_s   = ".m4s" if is_dash else ".ts"
    ext_m   = ".mpd" if is_dash else ".m3u8"
    segs    = [f for f in all_files_root if f.endswith(ext_s)]
    mans    = [f for f in all_files_root if f.endswith(ext_m)]

    if mans:
        _run_git(["git", "add"] + mans, gd)
        _run_git(["git", "commit", "-m", f"init {repo_name}"], gd)
        log_cb("[GH] Subiendo manifiestos...")
        _run_git(["git", "push", "-u", "origin", "main", "--force"], gd)

    log_cb(f"[GH] {len(segs)} segmentos → batch {batch_size}")
    for i in range(0, len(segs), batch_size):
        if cancel_flag[0]: break
        batch = segs[i:i+batch_size]
        if not batch: continue
        _run_git(["git", "add"] + batch, gd)
        _run_git(["git", "commit", "-m", f"segs {i}-{i+len(batch)}"], gd)
        for retry in range(3):
            try:
                _run_git(["git", "push", "origin", "main"], gd)
                log_cb(f"[GH] {min(i+batch_size,len(segs))}/{len(segs)} segmentos")
                break
            except Exception as e:
                if retry == 2: log_cb(f"[WARN] Error lote {i}: {e}")
                else: time.sleep(2)
        progress_cb(80 + int((i/max(len(segs),1))*15), f"GitHub: {min(i+batch_size,len(segs))}/{len(segs)}")

    gp = f"https://gooplay.xyz/gp/stream.php?repo={repo_name}&branch=main&file={manifest_file}"
    gh = f"{html_url}/blob/main/{manifest_file}"
    log_cb(f"[OK] GitHub: {html_url}")
    return f"Gooplay: {gp}\nGitHub:  {gh}"


# ─── SUBIDA DE CARPETA CONTENEDORA (HLS YA RENDERIZADO) ───────────────────────
def upload_container_folder(job, log_cb, progress_cb, done_cb):
    hf_token     = job["hf_token"]
    hf_repo      = job["hf_repo"]
    gh_enabled   = job["gh_enabled"]
    gh_token     = job["gh_token"]
    gh_batch     = job["gh_batch"]
    cancel_flag  = job["cancel_flag"]
    local_folder = Path(job["container_folder"])
    remote_path  = job["container_remote_path"]

    try:
        log_cb(f"[1/2] Subiendo carpeta contenedora al Bucket de HuggingFace...")
        log_cb(f"    │ Local:  {local_folder}")
        log_cb(f"    │ Remoto: {hf_repo}/{remote_path}")
        hf_ok = upload_huggingface(
            hf_token, hf_repo, local_folder, remote_path,
            log_cb, progress_cb, cancel_flag
        )
        if not hf_ok:
            log_cb("[WARN] Subida al Bucket incompleta/fallida.")

        gh_link = None
        if gh_enabled and not cancel_flag[0]:
            log_cb(f"[2/2] Subiendo a GitHub...")
            manifests = sorted(local_folder.rglob("*_master.m3u8"))
            if not manifests:
                manifests = sorted(local_folder.rglob("*.m3u8"))
            if manifests:
                manifest_file = manifests[0].relative_to(local_folder).as_posix()
                repo_name = clean_repo(local_folder.name)
                gh_link = upload_github(
                    gh_token, repo_name, local_folder, manifest_file,
                    gh_batch, log_cb, progress_cb, cancel_flag
                )
            else:
                log_cb("[WARN] No se encontró ningún .m3u8 en la carpeta; se omite GitHub.")
        else:
            log_cb("[2/2] GitHub desactivado, omitiendo.")

        log_cb("\n=== CARPETA CONTENEDORA COMPLETADA ===")
        done_cb(bool(hf_ok) or not cancel_flag[0], gh_link or "")

    except Exception as e:
        log_cb(f"\n[X] ERROR CRÍTICO: {e}\n{traceback.format_exc()}")
        done_cb(False, str(e))


# ─── PROCESO PRINCIPAL ────────────────────────────────────────────────────────
def run_job(job, log_cb, progress_cb, done_cb):
    hf_token      = job["hf_token"]
    hf_repo       = job["hf_repo"]
    gh_enabled    = job["gh_enabled"]
    gh_token      = job["gh_token"]
    gh_batch      = job["gh_batch"]
    del_locals    = job["del_locals"]
    sources       = job["sources"]
    is_url        = job["is_url"]
    is_torrent    = job.get("is_torrent", False)
    series_name   = job["series_name"]
    season_folder = job["season_folder"]
    file_names    = job["file_names"]
    cancel_flag   = job["cancel_flag"]
    render_mode   = job.get("render_mode", "copy")
    resolutions   = job.get("resolutions", [720, 1080])

    output_root = BASE_DIR / "Videos_Procesados"
    output_root.mkdir(exist_ok=True)

    all_links = []
    torrent_dl_dir = None

    try:
        if is_torrent and sources:
            log_cb(f"\n[Torrent] Iniciando descarga de {len(sources)} torrent(s)...")
            progress_cb(0, "Descargando torrents...")
            torrent_dl_dir = output_root / f"torrent_dl_{uuid.uuid4().hex[:8]}"
            torrent_dl_dir.mkdir(parents=True, exist_ok=True)
            downloaded = download_torrents_all(
                sources, torrent_dl_dir, log_cb, progress_cb, cancel_flag
            )
            if not downloaded or cancel_flag[0]:
                log_cb("[X] No se descargó ningún video via torrent.")
                done_cb(False, "Sin videos descargados.")
                return
            log_cb(f"[OK] {len(downloaded)} video(s) listos para renderizar.")
            sources    = downloaded
            is_url     = False
            file_names = [to_leet(Path(p).stem) for p in sources]
            if len(sources) > 1:
                file_names = [f"{to_leet(series_name)}_E{i+1:02d}"
                              for i in range(len(sources))]

        total = len(sources)
        for idx, (src, fname) in enumerate(zip(sources, file_names)):
            if cancel_flag[0]: break

            mode_label = {"scratch": "Renderizar desde cero",
                          "auto": "Auto (audio separado + miniaturas)"}.get(render_mode, "Copiar")
            log_cb(f"\n[{idx+1}/{total}] {fname}  (modo: {mode_label})")
            progress_cb(int(idx/total*10), f"[{idx+1}/{total}] Preparando...")

            tmp_root = output_root / f"tmp_{uuid.uuid4().hex[:8]}"
            work_dir = tmp_root / series_name / season_folder
            work_dir.mkdir(parents=True, exist_ok=True)

            log_cb(f"[1/4] Renderizando: {fname}")
            ok = render_hls(src, is_url, work_dir, fname,
                            log_cb, progress_cb, cancel_flag,
                            render_mode=render_mode, resolutions=resolutions)
            if not ok or cancel_flag[0]:
                log_cb("[X] Renderizado fallido o cancelado.")
                shutil.rmtree(tmp_root, ignore_errors=True)
                continue

            log_cb(f"[2/4] Subiendo al Bucket de HuggingFace...")
            remote_path = f"{series_name}/{season_folder}"
            hf_ok = upload_huggingface(
                hf_token, hf_repo,
                work_dir, remote_path,
                log_cb, progress_cb, cancel_flag
            )
            if not hf_ok:
                log_cb("[WARN] Subida al Bucket incompleta/fallida.")

            gh_link = None
            if gh_enabled and not cancel_flag[0]:
                log_cb(f"[3/4] Subiendo a GitHub...")
                manifest_file = f"{fname}_master.m3u8"
                repo_name     = clean_repo(fname)
                gh_link = upload_github(
                    gh_token, repo_name, work_dir, manifest_file,
                    gh_batch, log_cb, progress_cb, cancel_flag
                )
            else:
                log_cb("[3/4] GitHub desactivado, omitiendo.")

            if gh_link:
                all_links.append(f"{fname}\n{gh_link}")

            if del_locals and hf_ok and not cancel_flag[0]:
                log_cb(f"[4/4] Borrando archivos temporales...")
                shutil.rmtree(tmp_root, ignore_errors=True)
                log_cb("[OK] Temporales eliminados.")
            else:
                final = output_root / series_name / season_folder
                final.parent.mkdir(parents=True, exist_ok=True)
                if final.exists(): shutil.rmtree(final, ignore_errors=True)
                shutil.move(str(work_dir), str(final))
                shutil.rmtree(tmp_root, ignore_errors=True)
                if not hf_ok:
                    log_cb(f"[OK] Guardado en: {final}  (conservado por subida incompleta)")
                else:
                    log_cb(f"[OK] Guardado en: {final}")

            progress_cb(int((idx+1)/total*100), f"[{idx+1}/{total}] Completado")

        if is_torrent and del_locals and torrent_dl_dir is not None:
            try:
                shutil.rmtree(torrent_dl_dir, ignore_errors=True)
                log_cb("[OK] Directorio torrent eliminado.")
            except Exception:
                pass

        result = "\n\n".join(all_links) if all_links else ""
        log_cb("\n=== TODOS COMPLETADOS ===\n" + (result or "(sin links de GitHub)"))
        done_cb(True, result)

    except Exception as e:
        log_cb(f"\n[X] ERROR CRÍTICO: {e}\n{traceback.format_exc()}")
        done_cb(False, str(e))

# ══════════════════════════════════════════════════════════════════════════
#  INTERFAZ GRADIO (reemplaza la GUI Tkinter — misma lógica, misma función)
# ══════════════════════════════════════════════════════════════════════════

_CANCEL_FLAG = [False]


def _build_names(sources, is_url, use_tmdb, tmdb_title, tmdb_type, tmdb_season,
                  tmdb_ep_offset, tmdb_eps, manual_name):
    total = len(sources)

    if use_tmdb and tmdb_title:
        base = tmdb_title.split(" (")[0]
        if tmdb_type == "serie":
            snum = int(tmdb_season.split(" ")[1]) if tmdb_season else 1
            series_name   = to_leet(base)
            season_folder = to_leet(f"Temporada_{snum}")
            ep_offset     = max(tmdb_ep_offset, 0)
            names = []
            for i in range(total):
                ei = ep_offset + i
                ep_num = tmdb_eps[ei]["num"] if tmdb_eps and ei < len(tmdb_eps) else ei + 1
                names.append(f"{to_leet(base)}_T{snum}_E{ep_num:02d}")
            return series_name, season_folder, names
        else:
            series_name   = to_leet(base)
            season_folder = to_leet("Peliculas")
            names = [to_leet(f"{base}_{i+1}" if total > 1 else base) for i in range(total)]
            return series_name, season_folder, names

    if manual_name:
        series_name   = to_leet(manual_name)
        season_folder = to_leet("Temporada_1")
        names = [f"{to_leet(manual_name)}_E{i+1:02d}" if total > 1 else to_leet(manual_name)
                 for i in range(total)]
        return series_name, season_folder, names

    if not is_url and sources:
        b = Path(sources[0]).stem
        series_name   = to_leet(b)
        season_folder = to_leet("Temporada_1")
        names = [to_leet(Path(s).stem) for s in sources]
        return series_name, season_folder, names

    series_name   = "Uploads"
    season_folder = "Temporada_1"
    names = [f"V1d30_E{i+1:02d}" if total > 1 else "V1d30" for i in range(total)]
    return series_name, season_folder, names


def status_line():
    parts = []
    parts.append("ffmpeg: OK" if FFMPEG_OK else "ffmpeg: NO")
    parts.append("yt-dlp: OK" if YTDLP_OK else "yt-dlp: NO")
    parts.append("HF Buckets: OK" if HF_OK else "HF: falta huggingface_hub")
    parts.append("aria2c: OK" if _find_aria2() else "aria2c: NO (se intentará descargar)")
    return " | ".join(parts)


def selftest_tools():
    if not FFMPEG_OK:
        return "[X] ffmpeg/ffprobe no encontrados. Agrega 'ffmpeg' a packages.txt de esta Space."
    problems = []
    for name, path in (("ffmpeg", FFMPEG_PATH), ("ffprobe", FFPROBE_PATH)):
        try:
            r = subprocess.run([path or name, "-version"], capture_output=True,
                                text=True, timeout=15, creationflags=_NO_WINDOW)
            if r.returncode != 0:
                problems.append(f"[X] {name} ({path}) falló al arrancar (code {r.returncode}).")
        except Exception as e:
            problems.append(f"[X] {name} ({path}): {e}")
    if problems:
        return "\n".join(problems)
    return "[OK] ffmpeg y ffprobe arrancan correctamente."


# ─── HuggingFace: conectar y listar buckets ──────────────────────────────────
def connect_hf(token):
    if not token or not token.strip():
        return gr.update(choices=[], value=None), "[X] Ingresa tu token de HuggingFace."
    token = token.strip()
    try:
        a  = HfApi()
        w  = a.whoami(token=token)
        au = w.get("name", "")
        try:
            buckets = list(list_buckets(token=token, namespace=au))
        except Exception:
            buckets = list(list_buckets(token=token))
        rs = [getattr(b, "id", None) or getattr(b, "bucket_id", None) for b in buckets]
        rs = [x for x in rs if x]
        msg = f"[OK] HF: {au} — {len(rs)} bucket(s) encontrado(s)."
        if not rs:
            msg += ("\n[WARN] No se encontraron buckets. Puedes escribir el nombre de un "
                    "bucket nuevo directamente; se creará al subir el primer video.")
        return gr.update(choices=rs, value=(rs[0] if rs else None)), msg
    except Exception as e:
        return gr.update(choices=[], value=None), f"[X] HF Error: {e}\n{traceback.format_exc()}"


# ─── TMDb ─────────────────────────────────────────────────────────────────
def test_tmdb_key(key):
    key = (key or "").strip() or TMDB_KEY
    try:
        d = fetch_tmdb(f"https://api.themoviedb.org/3/configuration?api_key={key}")
        if isinstance(d, dict) and d.get("images"):
            return "[OK] TMDb: API key válida."
        return "[X] TMDb: respuesta inesperada."
    except Exception as e:
        return f"[X] TMDb: {e}"


def search_tmdb(query, ttype, key):
    query = (query or "").strip()
    if not query:
        return gr.update(choices=[], value=None), {}, "Escribe un título para buscar."
    key = (key or "").strip() or TMDB_KEY
    t = "movie" if ttype == "pelicula" else "tv"
    try:
        d = fetch_tmdb(
            f"https://api.themoviedb.org/3/search/{t}"
            f"?api_key={key}&query={urllib.parse.quote(query)}&language=es-MX"
        )
        res, tmdb_map = [], {}
        for r in d.get("results", [])[:15]:
            lbl = (f"{r.get('title') or r.get('name')} "
                   f"({(r.get('release_date') or r.get('first_air_date') or 'N/A')[:4]})")
            res.append(lbl)
            tmdb_map[lbl] = r.get("id")
        if not res:
            return gr.update(choices=[], value=None), {}, f"[TMDb] Sin resultados para '{query}'."
        return gr.update(choices=res, value=res[0]), tmdb_map, f"[OK] TMDb: {len(res)} resultado(s)."
    except Exception as e:
        return gr.update(choices=[], value=None), {}, f"[X] TMDb: {e}"


def on_select_tmdb_result(result_label, ttype, key, tmdb_map):
    if ttype == "pelicula":
        return gr.update(choices=[], value=None, interactive=False), []
    tid = (tmdb_map or {}).get(result_label)
    if not tid:
        return gr.update(choices=[], value=None, interactive=False), []
    key = (key or "").strip() or TMDB_KEY
    try:
        d = fetch_tmdb(f"https://api.themoviedb.org/3/tv/{tid}?api_key={key}&language=es-MX")
        ss = [f"Temporada {s['season_number']}" for s in d.get("seasons", []) if s["season_number"] > 0]
        return gr.update(choices=ss, value=(ss[0] if ss else None), interactive=True), []
    except Exception:
        return gr.update(choices=[], value=None, interactive=False), []


def on_select_season(result_label, season_label, ttype, key, tmdb_map):
    if ttype == "pelicula" or not season_label:
        return gr.update(choices=[], value=None, interactive=False), []
    tid = (tmdb_map or {}).get(result_label)
    snum = season_label.split(" ")[1] if season_label else "1"
    key = (key or "").strip() or TMDB_KEY
    try:
        d = fetch_tmdb(f"https://api.themoviedb.org/3/tv/{tid}/season/{snum}?api_key={key}&language=es-MX")
        eps = [{"num": e["episode_number"], "name": e["name"]} for e in d.get("episodes", [])]
        labels = [f"Ep {e['num']:02d}: {e['name']}" for e in eps]
        return gr.update(choices=labels, value=(labels[0] if labels else None), interactive=True), eps
    except Exception:
        return gr.update(choices=[], value=None, interactive=False), []


# ─── Toggle de visibilidad de UI ─────────────────────────────────────────────
def toggle_render_mode(mode):
    show_res = mode in ("scratch", "auto")
    return gr.update(visible=show_res)


def toggle_source_mode(mode):
    return (
        gr.update(visible=(mode == "url")),
        gr.update(visible=(mode == "file")),
        gr.update(visible=(mode == "torrent")),
        gr.update(visible=(mode == "container")),
        gr.update(visible=(mode != "container")),   # card render
        gr.update(visible=(mode != "container")),   # card tmdb
    )


def toggle_github(enabled):
    return gr.update(visible=bool(enabled))


# ─── Directorio de carga para modo "Carpeta Contenedora" ─────────────────────
def _materialize_container_upload(files, manual_path):
    """Si el usuario subió archivos (gr.File file_count='multiple'), los
    copiamos a una carpeta local. Si no, usamos la ruta manual (útil si la
    Space tiene almacenamiento persistente y ya existe la carpeta ahí)."""
    if files:
        dest = BASE_DIR / "Videos_Procesados" / f"container_{uuid.uuid4().hex[:8]}"
        dest.mkdir(parents=True, exist_ok=True)
        for f in files:
            src_path = Path(f.name if hasattr(f, "name") else f)
            rel = getattr(f, "orig_name", None) or src_path.name
            target = dest / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_path, target)
        return str(dest)
    return (manual_path or "").strip()


# ─── Lanzamiento del job (generador para streaming de logs/progreso) ────────
def start_job(source_mode,
              url_text, file_path, torrent_text, torrent_dir,
              container_files, container_manual_path, container_remote,
              hf_token, hf_repo,
              gh_enabled, gh_token, gh_batch,
              del_locals,
              render_mode, res_720, res_1080, res_2160,
              use_tmdb, tmdb_result, tmdb_type, tmdb_season, tmdb_ep_cb, tmdb_eps_state,
              tmdb_key, manual_name):

    global _CANCEL_FLAG
    _CANCEL_FLAG = [False]

    log_lines = []
    def _append(msg):
        log_lines.append(msg)
        return "\n".join(log_lines)

    hf_token = (hf_token or "").strip()
    hf_repo  = (hf_repo or "").strip()
    if not hf_token or not hf_repo:
        yield _append("[X] Ingresa el token HF y selecciona/escribe un bucket."), 0, ""
        return

    try:
        gh_batch_i = int(gh_batch or 30)
    except Exception:
        gh_batch_i = 30

    log_q = queue.Queue()
    def log_cb(m): log_q.put(("log", m))
    def progress_cb(p, l): log_q.put(("prog", p, l))
    def done_cb(ok, result): log_q.put(("done", ok, result))

    # ─── Modo Carpeta Contenedora ───
    if source_mode == "container":
        folder = _materialize_container_upload(container_files, container_manual_path)
        if not folder:
            yield _append("[X] Sube archivos de la carpeta o indica una ruta local."), 0, ""
            return
        fp = Path(folder)
        if not fp.exists() or not fp.is_dir():
            yield _append(f"[X] La carpeta no existe: {folder}"), 0, ""
            return
        remote_path = (container_remote or "").strip() or fp.name

        job = {
            "hf_token": hf_token, "hf_repo": hf_repo,
            "gh_enabled": gh_enabled, "gh_token": (gh_token or "").strip(), "gh_batch": gh_batch_i,
            "cancel_flag": _CANCEL_FLAG,
            "container_folder": str(fp),
            "container_remote_path": remote_path,
        }
        thread = threading.Thread(target=upload_container_folder,
                                   args=(job, log_cb, progress_cb, done_cb), daemon=True)
        thread.start()

    else:
        if not FFMPEG_OK:
            yield _append("[X] No se encontró ffmpeg/ffprobe. Agrega 'ffmpeg' a packages.txt de la Space."), 0, ""
            return

        resolutions = []
        if render_mode in ("scratch", "auto"):
            if res_720:  resolutions.append(720)
            if res_1080: resolutions.append(1080)
            if res_2160: resolutions.append(2160)
            if not resolutions:
                yield _append("[X] Elige al menos una resolución (720p / 1080p / 4K)."), 0, ""
                return
        else:
            resolutions = [720, 1080]

        is_url = source_mode == "url"
        is_torrent = source_mode == "torrent"

        if source_mode == "url":
            sources = [l.strip() for l in (url_text or "").split("\n") if l.strip()]
        elif source_mode == "file":
            sources = [file_path] if file_path else []
        else:
            raw = (torrent_text or "").strip()
            if not raw:
                yield _append("[X] Agrega al menos un magnet link o ruta .torrent."), 0, ""
                return
            sources = [l.strip() for l in raw.split("\n") if l.strip() and not l.strip().startswith("#")]
            is_url = False

        if not sources:
            yield _append("[X] Agrega URLs, sube un archivo o ingresa magnets."), 0, ""
            return

        if source_mode == "file":
            fp = Path(sources[0])
            if not fp.exists():
                yield _append(f"[X] El archivo no existe: {sources[0]}"), 0, ""
                return
            if fp.stat().st_size <= 0:
                yield _append(f"[X] El archivo está vacío (0 bytes): {sources[0]}"), 0, ""
                return

        tmdb_ep_offset = 0
        if tmdb_ep_cb and tmdb_eps_state:
            labels = [f"Ep {e['num']:02d}: {e['name']}" for e in tmdb_eps_state]
            if tmdb_ep_cb in labels:
                tmdb_ep_offset = labels.index(tmdb_ep_cb)

        series_name, season_folder, file_names = _build_names(
            sources, is_url, use_tmdb, tmdb_result, tmdb_type, tmdb_season,
            tmdb_ep_offset, tmdb_eps_state, (manual_name or "").strip()
        )

        job = {
            "hf_token": hf_token, "hf_repo": hf_repo,
            "gh_enabled": gh_enabled, "gh_token": (gh_token or "").strip(), "gh_batch": gh_batch_i,
            "del_locals": bool(del_locals),
            "sources": sources, "is_url": is_url, "is_torrent": is_torrent,
            "series_name": series_name, "season_folder": season_folder, "file_names": file_names,
            "cancel_flag": _CANCEL_FLAG,
            "render_mode": render_mode, "resolutions": resolutions,
        }
        thread = threading.Thread(target=run_job, args=(job, log_cb, progress_cb, done_cb), daemon=True)
        thread.start()

    progress_val = 0
    while True:
        try:
            item = log_q.get(timeout=0.5)
        except queue.Empty:
            if not thread.is_alive():
                break
            yield "\n".join(log_lines), progress_val, gr.update()
            continue

        kind = item[0]
        if kind == "log":
            yield _append(item[1]), progress_val, gr.update()
        elif kind == "prog":
            progress_val = item[1]
            yield "\n".join(log_lines), progress_val, gr.update()
        elif kind == "done":
            ok, result = item[1], item[2]
            final_pct = 100 if ok else progress_val
            yield "\n".join(log_lines), final_pct, (result or "(sin links de GitHub)")
            break


def cancel_job():
    _CANCEL_FLAG[0] = True
    return "[!] Cancelado por el usuario."


# ─── Construcción de la interfaz ─────────────────────────────────────────────
with gr.Blocks(title="VCPro HLS Unified — HF Spaces") as demo:
    gr.Markdown("## VCPro HLS Unified\nRender · HuggingFace Buckets · GitHub — versión Gradio para Spaces")
    status_box = gr.Markdown(status_line())

    tmdb_map_state = gr.State({})
    tmdb_eps_state = gr.State([])

    with gr.Row():
        with gr.Column(scale=1, min_width=380):
            with gr.Group():
                gr.Markdown("### HuggingFace Buckets (obligatorio)")
                hf_token_in = gr.Textbox(label="Token HF", type="password")
                hf_connect_btn = gr.Button("Conectar", variant="primary")
                hf_repo_in = gr.Dropdown(label="Bucket", allow_custom_value=True, choices=[])
                hf_status_out = gr.Markdown("")
                gr.Markdown("Si la lista viene vacía, escribe el nombre del bucket manualmente "
                            "(se creará automáticamente al subir).")

            with gr.Group():
                gr.Markdown("### Opciones")
                del_locals_in = gr.Checkbox(label="Borrar temporales al finalizar (después de todo)", value=True)
                gr.Markdown("Orden: Render → HF Buckets → GitHub (si activo) → Borrar (si activo)")

            with gr.Group():
                gr.Markdown("### GitHub (opcional)")
                gh_enabled_in = gr.Checkbox(label="Activar subida a GitHub", value=False)
                with gr.Group(visible=False) as gh_inner:
                    gh_token_in = gr.Textbox(label="Token GH", type="password")
                    gh_batch_in = gr.Textbox(label="Batch", value="30")

            with gr.Group(visible=True) as card_render:
                gr.Markdown("### Modo de Renderizado (Automático)")
                gr.Markdown("El sistema elegirá automáticamente `copy` (≤ 5 Mbps) o `auto` (> 5 Mbps). La resolución única será 1080p.")
                render_mode_in = gr.State(value="auto")
                res_group = gr.State(value=False)
                res_720_in  = gr.State(value=False)
                res_1080_in = gr.State(value=True)
                res_2160_in = gr.State(value=False)

            with gr.Group(visible=True) as card_tmdb:
                gr.Markdown("### TMDb & Nombre")
                use_tmdb_in = gr.Checkbox(label="Usar TMDb para nombrar", value=False)
                tmdb_key_in = gr.Textbox(label="API Key TMDb", value=TMDB_KEY)
                tmdb_test_btn = gr.Button("Probar key")
                tmdb_test_out = gr.Markdown("")
                tmdb_type_in = gr.Radio(choices=[("Serie", "serie"), ("Película", "pelicula")],
                                         value="serie", label=None)
                tmdb_query_in = gr.Textbox(label="Buscar título")
                tmdb_search_btn = gr.Button("Buscar")
                tmdb_search_status = gr.Markdown("")
                tmdb_result_in = gr.Dropdown(label="Resultado", choices=[])
                tmdb_season_in = gr.Dropdown(label="Temporada", choices=[], interactive=False)
                tmdb_ep_in = gr.Dropdown(label="Episodio (desde)", choices=[], interactive=False)
                manual_name_in = gr.Textbox(label="O nombre manual")

        with gr.Column(scale=1, min_width=420):
            with gr.Group():
                gr.Markdown("### Fuente de Video")
                source_mode_in = gr.Radio(
                    choices=[("URLs", "url"), ("Archivo", "file"),
                             ("BitTorrent", "torrent"), ("Carpeta Contenedora", "container")],
                    value="url", label=None)

                with gr.Group(visible=True) as url_group:
                    url_text_in = gr.Textbox(label="URLs (una por línea)", lines=5)

                with gr.Group(visible=False) as file_group:
                    file_in = gr.File(label="Archivo de video", type="filepath")

                with gr.Group(visible=False) as torrent_group:
                    torrent_text_in = gr.Textbox(label="Magnets o rutas a .torrent (uno por línea)", lines=5)
                    torrent_dir_in = gr.Textbox(label="Carpeta de descarga",
                                                 value=str(BASE_DIR / "Videos_Procesados" / "VCPro_Torrents"))
                    gr.Markdown("Para BitTorrent en Spaces, agrega la línea `aria2` a packages.txt "
                                "de este repositorio (instalación vía apt). Si no está presente, "
                                "la app intentará descargar un binario estático automáticamente.")

                with gr.Group(visible=False) as container_group:
                    gr.Markdown("Carpeta ya renderizada (HLS) a subir tal cual.")
                    container_files_in = gr.File(label="Sube los archivos de la carpeta renderizada",
                                                  file_count="multiple")
                    container_manual_path_in = gr.Textbox(
                        label="...o ruta local ya existente en el servidor (almacenamiento persistente)")
                    container_remote_in = gr.Textbox(label="Ruta remota dentro del Bucket")

            with gr.Row():
                start_btn = gr.Button("INICIAR PROCESAMIENTO", variant="primary")
                cancel_btn = gr.Button("DETENER", variant="stop")

            with gr.Group():
                gr.Markdown("### Links Generados")
                links_out = gr.Textbox(label=None, lines=4, interactive=False)

            with gr.Group():
                gr.Markdown("### Estado y Progreso")
                progress_out = gr.Slider(label="Progreso %", minimum=0, maximum=100, value=0, interactive=False)
                log_out = gr.Textbox(label="Log", lines=22, interactive=False, autoscroll=True)

    hf_connect_btn.click(fn=connect_hf, inputs=[hf_token_in], outputs=[hf_repo_in, hf_status_out])

    gh_enabled_in.change(fn=toggle_github, inputs=[gh_enabled_in], outputs=[gh_inner])

    # render_mode_in es ahora automático, no requiere evento de cambio.

    source_mode_in.change(
        fn=toggle_source_mode, inputs=[source_mode_in],
        outputs=[url_group, file_group, torrent_group, container_group, card_render, card_tmdb]
    )

    tmdb_test_btn.click(fn=test_tmdb_key, inputs=[tmdb_key_in], outputs=[tmdb_test_out])

    tmdb_search_btn.click(
        fn=search_tmdb, inputs=[tmdb_query_in, tmdb_type_in, tmdb_key_in],
        outputs=[tmdb_result_in, tmdb_map_state, tmdb_search_status]
    )

    tmdb_result_in.change(
        fn=on_select_tmdb_result,
        inputs=[tmdb_result_in, tmdb_type_in, tmdb_key_in, tmdb_map_state],
        outputs=[tmdb_season_in, tmdb_eps_state]
    )

    tmdb_season_in.change(
        fn=on_select_season,
        inputs=[tmdb_result_in, tmdb_season_in, tmdb_type_in, tmdb_key_in, tmdb_map_state],
        outputs=[tmdb_ep_in, tmdb_eps_state]
    )

    start_btn.click(
        fn=start_job,
        inputs=[source_mode_in,
                url_text_in, file_in, torrent_text_in, torrent_dir_in,
                container_files_in, container_manual_path_in, container_remote_in,
                hf_token_in, hf_repo_in,
                gh_enabled_in, gh_token_in, gh_batch_in,
                del_locals_in,
                render_mode_in, res_720_in, res_1080_in, res_2160_in,
                use_tmdb_in, tmdb_result_in, tmdb_type_in, tmdb_season_in, tmdb_ep_in, tmdb_eps_state,
                tmdb_key_in, manual_name_in],
        outputs=[log_out, progress_out, links_out],
    )

    cancel_btn.click(fn=cancel_job, outputs=[log_out])

    demo.load(fn=selftest_tools, outputs=[status_box])


if __name__ == "__main__":
    demo.queue().launch()