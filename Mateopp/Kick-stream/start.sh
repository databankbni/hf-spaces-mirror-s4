#!/bin/sh

# =================================================================
# 1. تنظيف العمليات القديمة والعالقة (حل مشكلة Address in use)
# =================================================================
echo "[$(date '+%Y-%m-%d %H:%M:%S')] Cleaning up any zombie or old processes..."
pkill -f "settings_server.py" 2>/dev/null
pkill -f "ffmpeg.*hls_segment_filename" 2>/dev/null
nginx -s stop 2>/dev/null || pkill nginx 2>/dev/null
sleep 2 # إعطاء النظام ثانيتين لضمان تحرير البورتات تماماً

# إنشاء المجلدات وضبط الصلاحيات
mkdir -p /usr/share/nginx/html/hls
chmod 755 /usr/share/nginx/html/hls

# تنظيف العمليات عند إيقاف الحاوية بشكل رسمي
trap 'echo "Stopping..."; pkill -f "ffmpeg.*hls_segment_filename"; pkill -f "settings_server.py"; exit 0' TERM INT

# تشغيل خادم Nginx
nginx || echo "nginx failed to start or already handled"

# -----------------------------------------------------------------
# سيرفر بايثون المدمج لإدارة صفحة الإعدادات وتحديث الترجمة حياً
# -----------------------------------------------------------------
cat << 'EOF' > /tmp/settings_server.py
import json
import re
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs

VTT_PATH = '/usr/share/nginx/html/hls/test_subs.vtt'

# كلاس مخصص لضمان إعادة استخدام البورت فوراً دون تعليق من النظام
class LiveHTTPServer(HTTPServer):
    allow_reuse_address = True

class SettingsHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        font_size, line_pos, text_pos = 13, 92, 85
        text_align = 'center'
        sub_text = "هذا البث خاص لتطبيق بلازما فوركي"
        
        try:
            with open(VTT_PATH, 'r', encoding='utf-8') as f:
                content = f.read()
                fs = re.search(r'font-size:\s*(\d+)px', content)
                lp = re.search(r'line:(\d+)%', content)
                tp = re.search(r'position:(\d+)%', content)
                al = re.search(r'align:(\w+)', content)
                tx = re.search(r'\d{2}:\d{2}:\d{2}\.\d{3} --> .*?\n(.*)', content, re.DOTALL)
                
                if fs: font_size = int(fs.group(1))
                if lp: line_pos = int(lp.group(1))
                if tp: text_pos = int(tp.group(1))
                if al: text_align = al.group(1)
                if tx: sub_text = tx.group(1).strip()
        except:
            pass

        html = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
    <meta charset="UTF-8">
    <title>Plasma 4K - الإعدادات</title>
    <script src="https://cdn.jsdelivr.net/npm/@tailwindcss/browser@4"></script>
</head>
<body class="bg-slate-950 text-slate-200 min-h-screen flex flex-col items-center justify-center p-4">
    <div class="w-full max-w-md bg-slate-900 border border-slate-800 rounded-2xl shadow-2xl p-6 space-y-6">
        <div>
            <h1 class="text-lg font-bold text-blue-500">PLASMA 4K <span class="text-xs text-slate-500 font-normal">/ settings</span></h1>
            <p class="text-xs text-slate-400 mt-0.5">تعديل أبعاد وحجم ونص البث بدون ريستارت</p>
        </div>
        <form id="vttForm" class="space-y-4">
            <div>
                <label class="text-xs text-slate-400 mb-1.5 block">نص الإشعار الحالي</label>
                <input type="text" name="sub_text" value="{sub_text}" class="w-full bg-slate-800 border border-slate-700 rounded-xl px-3 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-blue-500 transition">
            </div>
            
            <div>
                <label class="text-xs text-slate-400 mb-1.5 block">محاذاة النص (الاتجاه)</label>
                <select name="text_align" class="w-full bg-slate-800 border border-slate-700 rounded-xl px-3 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-blue-500 transition">
                    <option value="center" {"selected" if text_align == "center" else ""}>وسط (Center)</option>
                    <option value="right" {"selected" if text_align == "right" else ""}>يمين (Right)</option>
                    <option value="left" {"selected" if text_align == "left" else ""}>يسار (Left)</option>
                </select>
            </div>

            <div>
                <div class="flex justify-between mb-1.5"><label class="text-xs text-slate-400">حجم الخط</label><span id="fs_val" class="text-xs font-bold text-blue-400">{font_size}px</span></div>
                <input type="range" name="font_size" id="font_size" min="10" max="40" value="{font_size}" class="w-full h-1.5 bg-slate-800 rounded-lg appearance-none cursor-pointer accent-blue-500">
            </div>
            <div>
                <div class="flex justify-between mb-1.5"><label class="text-xs text-slate-400">الموقع العمودي (Line %)</label><span id="lp_val" class="text-xs font-bold text-blue-400">{line_pos}%</span></div>
                <input type="range" name="line_pos" id="line_pos" min="5" max="95" value="{line_pos}" class="w-full h-1.5 bg-slate-800 rounded-lg appearance-none cursor-pointer accent-blue-500">
            </div>
            <div>
                <div class="flex justify-between mb-1.5"><label class="text-xs text-slate-400">الموقع الأفقي (Position %)</label><span id="tp_val" class="text-xs font-bold text-blue-400">{text_pos}%</span></div>
                <input type="range" name="text_pos" id="text_pos" min="5" max="95" value="{text_pos}" class="w-full h-1.5 bg-slate-800 rounded-lg appearance-none cursor-pointer accent-blue-500">
            </div>
            
            <button type="submit" class="w-full bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium py-2.5 rounded-xl transition shadow-md cursor-pointer">حفظ وتحديث فوري</button>
            <div id="status-msg" class="text-center text-xs hidden font-medium text-emerald-400"></div>
        </form>
    </div>
    <script>
        const fs = document.getElementById('font_size'); const lp = document.getElementById('line_pos'); const tp = document.getElementById('text_pos');
        fs.addEventListener('input', () => document.getElementById('fs_val').innerText = fs.value + 'px');
        lp.addEventListener('input', () => document.getElementById('lp_val').innerText = lp.value + '%');
        tp.addEventListener('input', () => document.getElementById('tp_val').innerText = tp.value + '%');
        
        document.getElementById('vttForm').addEventListener('submit', function(e) {{
            e.preventDefault();
            fetch(window.location.pathname, {{ method: 'POST', body: new URLSearchParams(new FormData(this)) }})
            .then(r => r.json()).then(data => {{
                const msg = document.getElementById('status-msg');
                msg.innerText = data.message; msg.classList.remove('hidden');
                setTimeout(() => msg.classList.add('hidden'), 2500);
            }});
        }});
    </script>
</body>
</html>"""
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.end_headers()
        self.wfile.write(html.encode('utf-8'))

    def do_POST(self):
        content_length = int(self.headers['Content-Length'])
        params = parse_qs(self.rfile.read(content_length).decode('utf-8'))
        try:
            f = params.get('font_size', [13])[0]
            l = params.get('line_pos', [92])[0]
            t = params.get('text_pos', [85])[0]
            a = params.get('text_align', ['center'])[0]
            txt = params.get('sub_text', ["هذا البث خاص لتطبيق بلازما فوركي"])[0]
            
            vtt_template = f"WEBVTT\n\nSTYLE\n::cue {{\n  color: #FFFFFF;\n  background-color: transparent;\n  font-size: {f}px;\n  font-family: Arial, sans-serif;\n}}\n\n00:00:00.000 --> 99:00:00.000 line:{l}% position:{t}% align:{a}\n{txt}"
            with open(VTT_PATH, 'w', encoding='utf-8') as file:
                file.write(vtt_template)
            
            res = {"status": "success", "message": "تم التحديث بنجاح فوري!"}
        except Exception as e:
            res = {"status": "error", "message": str(e)}
        
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(json.dumps(res).encode('utf-8'))

# استخدام الكلاس المطور لمنع تعليق البورت
LiveHTTPServer(('127.0.0.1', 8080), SettingsHandler).serve_forever()
EOF

# تشغيل سيرفر الإعدادات في الخلفية
python3 /tmp/settings_server.py &


# =================================================================
# 3. الدوال المساعدة (Helper Functions)
# =================================================================

detect_video_tag() {
    URL="$1"
    CODEC=$(ffprobe -v error -select_streams v:0 \
        -show_entries stream=codec_name \
        -of default=noprint_wrappers=1:nokey=1 \
        -user_agent "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/108.0.0.0 Safari/537.36" \
        -rw_timeout 5000000 \
        "$URL" 2>/dev/null)

    case "$CODEC" in
        hevc) echo "hvc1" ;;
        *) echo "" ;;
    esac
}

create_webvtt_subtitle() {
    NAME="$1"
    SUB_VTT="/usr/share/nginx/html/hls/${NAME}_subs.vtt"
    SUB_M3U8="/usr/share/nginx/html/hls/${NAME}_subs.m3u8"
    MASTER_M3U8="/usr/share/nginx/html/hls/${NAME}_master.m3u8"

    if [ ! -f "$SUB_VTT" ]; then
        cat > "$SUB_VTT" <<EOF
WEBVTT

STYLE
::cue {
  color: #3A3A3A;
  background-color: transparent;
  font-size: 35px;
  font-family: Arial, sans-serif;
  font-weight: bold;
}

00:00:00.000 --> 99:00:00.000 line:93% position:91% align:center
هذا البث خاص لتطبيق بلازما فوركي و    ExtraAli4K
EOF
    fi

    chmod 666 "$SUB_VTT" 2>/dev/null || true

    if [ ! -f "$SUB_M3U8" ]; then
        cat > "$SUB_M3U8" <<EOF
#EXTM3U
#EXT-X-VERSION:3
#EXT-X-TARGETDURATION:356400
#EXT-X-MEDIA-SEQUENCE:0
#EXTINF:356400.000,
${NAME}_subs.vtt
#EXT-X-ENDLIST
EOF
    fi

    if [ ! -f "$MASTER_M3U8" ]; then
        cat > "$MASTER_M3U8" <<EOF
#EXTM3U
#EXT-X-VERSION:3
#EXT-X-MEDIA:TYPE=SUBTITLES,GROUP-ID="subs",NAME="Arabic",DEFAULT=YES,AUTOSELECT=YES,FORCED=YES,LANGUAGE="ar",URI="${NAME}_subs.m3u8"
#EXT-X-STREAM-INF:BANDWIDTH=2500000,SUBTITLES="subs"
${NAME}.m3u8
EOF
    fi
}


# =================================================================
# 4. الدالة الرئيسية لتشغيل البث (Stream Starter)
# =================================================================
start_stream() {
    NAME="$1"
    URL="$2"

    echo "$URL" | grep -q "ضع_رابط" && return
    pgrep -f "ffmpeg.*${NAME}\.m3u8" > /dev/null && return

    echo "[$(date '+%Y-%m-%d %H:%M:%S')] Probing codec for: $NAME"
    VIDEO_TAG=$(detect_video_tag "$URL")

    if [ -z "$VIDEO_TAG" ]; then
        TAG_ARGS=""
    else
        TAG_ARGS="-tag:v $VIDEO_TAG"
    fi

    create_webvtt_subtitle "$NAME"

    echo "[$(date '+%Y-%m-%d %H:%M:%S')] Starting: $NAME"

    ffmpeg -user_agent "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/108.0.0.0 Safari/537.36" \
        -reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 4 \
        -rw_timeout 15000000 -analyzeduration 1000000 -probesize 1000000 \
        -fflags +genpts+discardcorrupt -i "$URL" -c:v copy $TAG_ARGS -c:a copy \
        -map 0:v:0 -map 0:a? -f hls -hls_time 4 -hls_list_size 10 \
        -hls_flags delete_segments+omit_endlist -hls_segment_type mpegts \
        -hls_segment_filename "/usr/share/nginx/html/hls/${NAME}_%03d.ts" \
        "/usr/share/nginx/html/hls/${NAME}.m3u8" > "/tmp/${NAME}_ffmpeg.log" 2>&1 &
}


# =================================================================
# 5. حلقة المراقبة والتنظيف المستمرة (Main Loop)
# =================================================================
while true; do
    start_stream "test" "https://zaidjr-nginx-stream.hf.space/hls/max1_1080nm.m3u8"
    find /usr/share/nginx/html/hls -name "*.ts" -mmin +3 -delete 2>/dev/null
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] STILL_ALIVE: IPTV Stream Server monitoring is active..."
    sleep 10
done