import subprocess, requests, time, os, threading, re, tempfile
from datetime import datetime, timedelta, timezone

HLS_DIR     = "/tmp/hls"
SOURCE_M3U8 = os.environ.get("SOURCE_M3U8_URL", "")

current_title    = {"title": "Yuklanmoqda...", "index": 0, "total": 0}
schedule_lock    = threading.Lock()
program_schedule = []
DEFAULT_DURATION = 90 * 60
_real_durations  = {}
_dur_lock        = threading.Lock()

_seg_counter = 0
_seg_lock    = threading.Lock()

# Joriy kino indeksi va boshlanish vaqti
_current_index      = 0   # 0-based
_current_start_time = None


def _next_seg_start():
    global _seg_counter
    with _seg_lock:
        try:
            segs = [f for f in os.listdir(HLS_DIR) if f.startswith("seg") and f.endswith(".ts")]
            if segs:
                nums = [int(re.search(r'\d+', s).group()) for s in segs if re.search(r'\d+', s)]
                if nums:
                    _seg_counter = max(nums) + 1
        except Exception:
            pass
        return _seg_counter


def _update_seg_counter():
    global _seg_counter
    with _seg_lock:
        try:
            segs = [f for f in os.listdir(HLS_DIR) if f.startswith("seg") and f.endswith(".ts")]
            if segs:
                nums = [int(re.search(r'\d+', s).group()) for s in segs if re.search(r'\d+', s)]
                if nums:
                    _seg_counter = max(nums) + 1
        except Exception:
            pass


def build_schedule_fast(items):
    """
    EPG ni hozirgi vaqtdan to'g'ri hisoblaydi.
    Joriy kino (_current_index) ning boshlanish vaqti (_current_start_time) dan
    oldingi kinolar orqaga, keyingilar oldinga hisoblanadi.
    """
    global program_schedule
    now = datetime.now(timezone.utc)

    # Joriy kino boshlanish vaqtini aniqlash
    idx = _current_index
    start_of_current = _current_start_time if _current_start_time else now

    # Har bir kino davomiyligini olish
    durations = []
    for item in items:
        with _dur_lock:
            dur = _real_durations.get(item["url"], DEFAULT_DURATION)
        durations.append(dur)

    # Joriy kinodan oldingilarni orqaga hisoblash
    cursor = start_of_current
    starts = [None] * len(items)
    starts[idx] = cursor

    # Oldinga (joriy + keyingilar)
    for i in range(idx, len(items)):
        starts[i] = cursor
        cursor += timedelta(seconds=durations[i])

    # Orqaga (oldingilar)
    cursor = start_of_current
    for i in range(idx - 1, -1, -1):
        cursor -= timedelta(seconds=durations[i])
        starts[i] = cursor

    sched = []
    for i, item in enumerate(items):
        start = starts[i]
        stop  = start + timedelta(seconds=durations[i])
        sched.append({"title": item["title"], "start": start, "stop": stop, "logo": item.get("logo", ""), "desc": item.get("desc", ""), "trailer": item.get("trailer", "")})

    with schedule_lock:
        program_schedule = sched
    print(f"📅 EPG yangilandi: {len(sched)} ta dastur (hozir: {items[idx]['title']})")


def get_schedule():
    with schedule_lock:
        return list(program_schedule)


def parse_playlist(url):
    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        items, title, pending_dur, pending_logo, pending_desc, pending_trailer = [], "", None, None, "", ""
        for line in resp.text.splitlines():
            line = line.strip()
            if line.startswith("#EXTINF"):
                # Davomiylik
                m = re.match(r'#EXTINF:([\d.-]+)', line)
                if m:
                    try:
                        d = float(m.group(1))
                        if d > 0:
                            pending_dur = d
                    except Exception:
                        pass
                # Atributlarni olish
                logo_m = re.search(r'tvg-logo="([^"]*)"', line)
                pending_logo = logo_m.group(1) if logo_m else None
                desc_m = re.search(r'tvg-description="([^"]*)"', line)
                pending_desc = desc_m.group(1) if desc_m else ""
                trailer_m = re.search(r'tvg-trailer="([^"]*)"', line)
                pending_trailer = trailer_m.group(1) if trailer_m else ""
                # Title — barcha atributlardan KEYIN, oxirgi verguldan keyin
                # Avval barcha "key=value" qismlarni olib tashlaymiz
                clean = re.sub(r'#EXTINF:[^\s,]+', '', line)
                clean = re.sub(r'\w[\w-]*="[^"]*"', '', clean)
                # Qolgan qismdan verguldan keyin title
                if ',' in clean:
                    title = clean.split(',', 1)[1].strip()
                else:
                    title = clean.strip()
            elif line and not line.startswith("#"):
                item = {"url": line, "title": title or line.split("/")[-1], "logo": pending_logo or "", "desc": pending_desc or "", "trailer": pending_trailer or ""}
                if pending_dur:
                    with _dur_lock:
                        _real_durations[line] = pending_dur
                    pending_dur = None
                items.append(item)
                title = ""
                pending_logo = None
                pending_desc = ""
                pending_trailer = ""
        print(f"📋 {len(items)} ta kino topildi")
        return items
    except Exception as e:
        print(f"❌ Playlist xato: {e}")
        return []


def stream_one(item, index, total, items):
    global current_title, _current_index, _current_start_time

    _current_index      = index - 1   # 0-based
    _current_start_time = datetime.now(timezone.utc)

    current_title = {"title": item["title"], "index": index, "total": total}
    print(f"🎬 [{index}/{total}] Efir: {item['title']}")

    # EPG ni hozirgi vaqt bilan yangilash
    build_schedule_fast(items)

    start_num = _next_seg_start()
    cmd = [
        "ffmpeg", "-y",
        "-re",
        "-i", item["url"],
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "128k",
        "-f", "hls",
        "-hls_time", "4",
        "-hls_list_size", "10",
        "-hls_flags", "append_list+delete_segments",
        "-hls_delete_threshold", "3",
        "-start_number", str(start_num),
        "-hls_segment_filename", f"{HLS_DIR}/seg%d.ts",
        f"{HLS_DIR}/stream.m3u8"
    ]

    # Kutilgan davomiylik asosida maksimal ruxsat etilgan vaqt (osilib qolishning oldini olish uchun)
    with _dur_lock:
        known_dur = _real_durations.get(item["url"], DEFAULT_DURATION)
    max_allowed = known_dur * 1.5 + 300  # +50% zaxira + 5 daqiqa

    t_start = time.time()
    proc = None
    # stderr'ni PIPE qilmaymiz — aks holda bufer to'lib, ffmpeg yozishda "osilib qoladi"
    # (biz uni doim o'qib turmasak). Shuning uchun faylga yozamiz.
    errfile = tempfile.NamedTemporaryFile(mode="w+", dir="/tmp", prefix="ffmpeg_err_", suffix=".log", delete=False)
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=errfile)
        while True:
            ret = proc.poll()
            if ret is not None:
                if ret != 0:
                    try:
                        errfile.flush()
                        with open(errfile.name, "r", errors="ignore") as f:
                            f.seek(0, os.SEEK_END)
                            size = f.tell()
                            f.seek(max(0, size - 500))
                            err = f.read()
                        print(f"⚠️ FFmpeg xato: {err}")
                    except Exception:
                        pass
                break
            elapsed = time.time() - t_start
            if elapsed > max_allowed:
                print(f"⏱ FFmpeg juda uzoq davom etyapti ({elapsed:.0f}s, limit {max_allowed:.0f}s) — majburan to'xtatilmoqda: {item['title']}")
                proc.kill()
                proc.wait(timeout=10)
                break
            time.sleep(5)
    except Exception as e:
        print(f"⚠️ FFmpeg bilan muammo: {e}")
        if proc is not None:
            try:
                proc.kill()
                proc.wait(timeout=10)
            except Exception:
                pass
    finally:
        try:
            errfile.close()
        except Exception:
            pass
        try:
            os.remove(errfile.name)
        except Exception:
            pass

    _update_seg_counter()

    real_dur = time.time() - t_start
    if real_dur > 10:
        with _dur_lock:
            _real_durations[item["url"]] = real_dur


def stream():
    os.makedirs(HLS_DIR, exist_ok=True)

    if not SOURCE_M3U8:
        print("❌ SOURCE_M3U8_URL secret qo'yilmagan!")
        while True:
            time.sleep(60)

    while True:
        try:
            items = parse_playlist(SOURCE_M3U8)
            if not items:
                print("⚠️ Playlist bo'sh, 30s kutilmoqda...")
                time.sleep(30)
                continue

            for i, item in enumerate(items, 1):
                stream_one(item, i, len(items), items)
                time.sleep(1)

            print("🔄 Barcha kinolar tugadi, qayta boshlanmoqda...")
        except Exception as e:
            print(f"❌ Asosiy sikl xatosi: {e}")
            time.sleep(10)


if __name__ == "__main__":
    stream()