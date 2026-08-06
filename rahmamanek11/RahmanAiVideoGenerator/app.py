import subprocess, sys, os, time, threading, random, io, math, warnings, re, struct, wave
import urllib.parse
warnings.filterwarnings('ignore')

from flask import Flask, request, jsonify, render_template_string, send_from_directory
import aiohttp, asyncio, cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageFilter

try:
    from scipy.signal import butter, lfilter
    SCIPY_OK = True
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "scipy", "-q"])
    from scipy.signal import butter, lfilter
    SCIPY_OK = True

try:
    from edge_tts import Communicate
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "edge-tts", "-q"])
    from edge_tts import Communicate

try:
    from mutagen.mp3 import MP3
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "mutagen", "-q"])
    from mutagen.mp3 import MP3

# ─── LOCAL TTS NOTE ───
# Piper TTS dan MMS-TTS tidak reliable untuk Bahasa Indonesia
# (Piper: model tidak tersedia, MMS: hanya 1 speaker, tidak natural)
# Solusi: Gunakan Edge-TTS (Microsoft) yang sudah terbukti stabil
# dan punya banyak pilihan suara Indonesia + Internasional

# ─── CONFIG ───
GEMINI_KEYS = [
    "AQ.Ab8RN6LCKlJBGPCMa7YT3EXswM22umIH-IKlWTJJrSQs-ZLw8Q",
    "AQ.Ab8RN6IVD0N9OIkYg3uq1x6x7e6WQ6aIWcBzasMXxr9r2Ajcqw",
    "AQ.Ab8RN6Lfj2xSOkW3d9Qy2l7cb704BNyDEdWepfngGv_zJ3lbSQ",
    "AQ.Ab8RN6J42tK_oie6u5TWRYNOF2OJMBk1BIpmDhm_Hqc7G8-pOg",
    "AQ.Ab8RN6KRmtY3xWBcKVDba2wJRSStWFz8In8pY6kSpu_AMb8rtQ",
    "AQ.Ab8RN6LMzunlMDIsvWNaB9xIMVvx59r_cYio_8C8agFoFZVp1w"
]
GEMINI_MODELS = ["gemini-2.0-flash-exp", "gemini-1.5-flash", "gemini-1.5-pro"]

DEFAULT_DURATION = 30
DEFAULT_RATIO = "9:16"
SR = 44100

# ─── STYLE MAP UNTUK GENERATE GAMBAR (KONSISTEN PER JOB) ───
IMAGE_STYLE_MAP = {
    "realistic": "Cinematic photorealistic image, 8k, ultra-detailed, cinematic lighting, photorealistic, highly detailed, sharp focus",
    "cartoon": "Cartoon illustration, vibrant colors, 2D animation art style, clean bold lines, flat colors, playful, stylized",
    "sketch": "Pencil sketch drawing, hand-drawn illustration, monochrome artistic style, cross-hatching, paper texture, detailed sketch",
    "oil_painting": "Oil painting, classical art style, textured brushstrokes, canvas texture, rich colors, museum quality, fine art, painterly",
    "watercolor": "Watercolor painting, soft artistic style, flowing translucent colors, paper texture, dreamy atmosphere, gentle washes",
    "anime": "Anime style illustration, Japanese animation art, detailed cel shading, vibrant colors, clean line art, manga influence",
    "3d_render": "3D render, octane render, blender style, realistic textures, studio lighting, ray tracing, CGI, volumetric light",
    "cyberpunk": "Cyberpunk digital art, neon lights, futuristic atmosphere, high tech, dramatic lighting, synthwave colors, blade runner style",
    "vintage": "Vintage photograph, retro film style, sepia tones, film grain, old camera aesthetic, nostalgic, analog photo, 1970s look",
    "fantasy": "Fantasy digital painting, magical atmosphere, epic scenery, dramatic lighting, ethereal glow, concept art, enchanted world",
    "whiteboard": "Whiteboard animation style, simple stick figure drawings, hand-drawn doodle illustration, black marker on white background, minimal line art, educational explainer video style, clean simple drawings, infographic style, bold black outlines, white background"
}

# ─── CINEMATIC EFFECT MAP (MANUAL OVERRIDE) ───
CINEMATIC_EFFECT_MAP = {
    "auto": None,
    "dramatic": {"contrast": 1.3, "saturation": 1.2, "vignette": 0.75, "color_shift": [1.0, 0.95, 0.9], "strength": 1.25},
    "warm": {"contrast": 1.1, "saturation": 1.15, "vignette": 0.5, "color_shift": [1.15, 1.05, 0.85], "strength": 1.12},
    "cool": {"contrast": 1.15, "saturation": 1.0, "vignette": 0.6, "color_shift": [0.85, 0.95, 1.15], "strength": 1.15},
    "noir": {"contrast": 1.4, "saturation": 0.0, "vignette": 0.85, "color_shift": [1.0, 1.0, 1.0], "strength": 1.35, "grayscale": 0.85},
    "vintage": {"contrast": 1.1, "saturation": 0.8, "vignette": 0.7, "color_shift": [1.1, 0.9, 0.75], "strength": 1.1, "grain": 0.025},
    "cyberpunk": {"contrast": 1.25, "saturation": 1.3, "vignette": 0.5, "color_shift": [0.9, 1.0, 1.3], "strength": 1.2, "neon": True},
    "fantasy": {"contrast": 1.1, "saturation": 1.25, "vignette": 0.55, "color_shift": [1.1, 0.9, 1.2], "strength": 1.1, "glow": 0.04},
    "none": {"contrast": 1.0, "saturation": 1.0, "vignette": 0.0, "color_shift": [1.0, 1.0, 1.0], "strength": 1.0}
}

app = Flask(__name__)
jobs = {}
jobs_lock = threading.Lock()


def _lpf(data, cutoff, sr=SR, order=4):
    nyq = sr / 2.0
    b, a = butter(order, min(cutoff, nyq - 1) / nyq, btype='low')
    return lfilter(b, a, data)

def _hpf(data, cutoff, sr=SR, order=4):
    nyq = sr / 2.0
    b, a = butter(order, max(cutoff, 1) / nyq, btype='high')
    return lfilter(b, a, data)

def _bpf(data, low, high, sr=SR, order=3):
    nyq = sr / 2.0
    low = max(low, 1)
    high = min(high, nyq - 1)
    if low >= high:
        high = low + 100
    b, a = butter(order, [low / nyq, high / nyq], btype='band')
    return lfilter(b, a, data)

def _normalize(sig, peak=0.85):
    m = np.max(np.abs(sig))
    if m < 1e-9:
        return sig
    return sig / m * peak

def _add_reverb(sig, sr=SR, delays=(0.04, 0.09, 0.17, 0.29), decays=(0.5, 0.35, 0.2, 0.12)):
    out = sig.copy()
    for d, dc in zip(delays, decays):
        s = int(sr * d)
        if s < len(sig):
            out[s:] += sig[:len(sig)-s] * dc
    return out


def synth_fire(dur, sr=SR):
    n = int(sr * dur)
    t = np.linspace(0, dur, n)
    noise = np.random.randn(n)
    rumble = _lpf(noise, 350, sr) * 0.35
    flicker = 0.65 + 0.25 * np.sin(2*np.pi*0.8*t) + 0.1*np.sin(2*np.pi*2.1*t)
    rumble *= flicker
    crack_noise = np.random.randn(n)
    crackle = _bpf(crack_noise, 800, 5000, sr) * 0.12
    pops = np.zeros(n)
    for _ in range(int(dur * 25)):
        pos = random.randint(0, n - 1)
        ln = random.randint(int(sr*0.003), int(sr*0.018))
        amp = random.uniform(0.15, 0.65)
        end = min(pos + ln, n)
        env = np.exp(-np.linspace(0, 14, end - pos))
        pops[pos:end] += amp * env * np.random.randn(end - pos) * 0.6
    hiss_noise = np.random.randn(n)
    hiss = _bpf(hiss_noise, 3000, 10000, sr) * 0.06
    hiss_env = 0.5 + 0.5 * np.sin(2*np.pi*0.4*t)
    hiss *= hiss_env
    sig = rumble + crackle + pops * 0.4 + hiss
    return _normalize(sig).astype(np.float32)


def synth_forest(dur, sr=SR):
    n = int(sr * dur)
    t = np.linspace(0, dur, n)
    w = _bpf(np.random.randn(n), 80, 700, sr) * 0.18
    wmod = 0.4 + 0.6 * np.abs(np.sin(2*np.pi*0.04*t))**1.5
    wind = w * wmod
    rustle_raw = _bpf(np.random.randn(n), 2500, 10000, sr)
    rmod = np.abs(np.sin(2*np.pi*0.12*t))**3 * 0.15
    rustle = rustle_raw * rmod
    birds = np.zeros(n)
    species = [
        (2200, 4500, 0.25, 0.5),
        (1800, 3200, 0.3, 0.7),
        (3500, 7000, 0.12, 0.25),
        (1200, 2000, 0.4, 0.9),
        (4000, 8000, 0.08, 0.2),
    ]
    n_calls = max(4, int(dur * 2.0))
    for _ in range(n_calls):
        flo, fhi, dlo, dhi = random.choice(species)
        start_t = random.uniform(0.3, dur - dhi - 0.3)
        start_s = int(start_t * sr)
        chirp_dur = random.uniform(dlo, dhi)
        chirp_n = int(chirp_dur * sr)
        f_s = random.uniform(flo, fhi)
        f_e = random.uniform(flo, fhi)
        freq_sweep = np.linspace(f_s, f_e, chirp_n)
        phase = np.cumsum(freq_sweep) / sr * 2 * np.pi
        chirp = np.sin(phase)
        if random.random() > 0.4:
            vib_rate = random.uniform(8, 25)
            chirp *= (1 + 0.3 * np.sin(2*np.pi*vib_rate*np.linspace(0, chirp_dur, chirp_n)))
        env = np.hanning(chirp_n) ** 0.7
        amp = random.uniform(0.18, 0.45)
        end = min(start_s + chirp_n, n)
        birds[start_s:end] += chirp[:end-start_s] * env[:end-start_s] * amp
        if random.random() > 0.5:
            gap_s = int(sr * random.uniform(0.06, 0.2))
            pos2 = start_s + chirp_n + gap_s
            if pos2 + chirp_n // 2 < n:
                f2 = random.uniform(flo * 0.9, fhi * 1.1)
                dur2 = chirp_dur * random.uniform(0.3, 0.7)
                n2 = int(dur2 * sr)
                freq2 = np.linspace(f2, f2 * random.uniform(0.8, 1.2), n2)
                ph2 = np.cumsum(freq2) / sr * 2 * np.pi
                end2 = min(pos2 + n2, n)
                env2 = np.hanning(n2)
                birds[pos2:end2] += np.sin(ph2[:end2-pos2]) * env2[:end2-pos2] * amp * 0.6
    sig = wind + rustle + birds * 0.9
    return _normalize(sig).astype(np.float32)


def synth_water(dur, sr=SR):
    n = int(sr * dur)
    t = np.linspace(0, dur, n)
    noise = np.random.randn(n)
    deep = _lpf(noise, 180, sr) * 0.3
    mid = _bpf(np.random.randn(n), 150, 1800, sr) * 0.35
    wave_env = np.zeros(n)
    period = random.uniform(3.0, 5.5)
    for i in range(int(dur / period) + 3):
        wc = i * period * sr
        ws = max(0, int(wc - period * sr * 0.4))
        we = min(n, int(wc + period * sr * 0.6))
        if ws >= we:
            continue
        e_t = np.linspace(-1, 1, we - ws)
        shape = np.maximum(0, 1 - e_t**2)**1.8
        wave_env[ws:we] += shape
    ocean = (deep + mid) * (0.25 + 0.75 * np.clip(wave_env, 0, 1))
    bubbles = _bpf(np.random.randn(n), 2500, 9000, sr) * 0.05
    bub_env = np.clip(wave_env - 0.3, 0, 1)
    bubbles *= bub_env
    splash = np.zeros(n)
    for _ in range(int(dur * 4)):
        pos = random.randint(0, n - int(sr*0.15))
        sp_freq = random.uniform(1500, 4000)
        sp_len = int(sr * 0.12)
        sp_t = np.linspace(0, 0.12, sp_len)
        s_sig = np.sin(2*np.pi*sp_freq*sp_t) * np.exp(-sp_t*22) * random.uniform(0.04, 0.15)
        end = min(pos + sp_len, n)
        splash[pos:end] += s_sig[:end-pos]
    sig = ocean + bubbles + splash
    return _normalize(sig).astype(np.float32)


def synth_rain(dur, sr=SR):
    n = int(sr * dur)
    t = np.linspace(0, dur, n)
    rain_noise = _bpf(np.random.randn(n), 600, 14000, sr) * 0.28
    heavy = _bpf(np.random.randn(n), 100, 600, sr) * 0.15
    drops = np.zeros(n)
    intensity = random.uniform(40, 120)
    for _ in range(int(dur * intensity)):
        pos = random.randint(0, n - 1)
        dl = random.randint(int(sr*0.001), int(sr*0.006))
        amp = random.uniform(0.04, 0.3)
        end = min(pos + dl, n)
        env = np.exp(-np.linspace(0, 12, end - pos))
        drops[pos:end] += amp * env * np.random.randn(end - pos) * 0.3
    puddles = np.zeros(n)
    for _ in range(int(dur * 8)):
        pos = random.randint(0, n - int(sr*0.1))
        freq = random.uniform(1200, 3500)
        pl = int(sr * 0.07)
        pt = np.linspace(0, 0.07, pl)
        psig = np.sin(2*np.pi*freq*pt) * np.exp(-pt*28) * random.uniform(0.03, 0.12)
        end = min(pos + pl, n)
        puddles[pos:end] += psig[:end-pos]
    thunder_base = _lpf(np.random.randn(n), 60, sr) * 0.08 * (0.3 + 0.7*np.abs(np.sin(2*np.pi*0.02*t)))
    sig = rain_noise + heavy + drops + puddles + thunder_base
    return _normalize(sig).astype(np.float32)


def synth_snow(dur, sr=SR):
    n = int(sr * dur)
    t = np.linspace(0, dur, n)
    wind = _bpf(np.random.randn(n), 150, 2500, sr) * 0.35
    gust_env = np.zeros(n)
    for _ in range(int(dur * 0.4) + 2):
        gs = random.randint(0, max(0, n - int(sr*4)))
        gl = random.randint(int(sr*1), int(sr*4))
        ge = min(gs + gl, n)
        ramp = min(int(sr*0.4), (ge - gs) // 2)
        e = np.ones(ge - gs)
        if ramp > 0:
            e[:ramp] = np.linspace(0, 1, ramp)
            e[-ramp:] = np.linspace(1, 0, ramp)
        gust_env[gs:ge] += e * random.uniform(0.3, 1.0)
    wind = wind * (0.15 + 0.85 * np.clip(gust_env, 0, 1))
    whistle = _bpf(np.random.randn(n), 3000, 9000, sr) * 0.07
    wmod = np.abs(np.sin(2*np.pi*0.1*t + random.uniform(0, 6.28)))
    whistle *= wmod
    low_howl = _bpf(np.random.randn(n), 60, 200, sr) * 0.12
    sig = wind + whistle + low_howl
    return _normalize(sig).astype(np.float32)


def synth_nature(dur, sr=SR):
    n = int(sr * dur)
    t = np.linspace(0, dur, n)
    breeze = _bpf(np.random.randn(n), 80, 450, sr) * 0.12
    bmod = 0.4 + 0.6 * np.abs(np.sin(2*np.pi*0.025*t))**2
    breeze *= bmod
    crickets = np.zeros(n)
    for _ in range(random.randint(3, 6)):
        f = random.uniform(3800, 6500)
        mf = random.uniform(8, 20)
        cmod = 0.5 + 0.5 * np.sin(2*np.pi*mf*t + random.uniform(0, 6.28))
        crickets += np.sin(2*np.pi*f*t) * cmod * 0.025
    birds = np.zeros(n)
    for _ in range(max(2, int(dur * 0.6))):
        st = random.uniform(0.5, dur - 1.0)
        ss = int(st * sr)
        f1 = random.uniform(2000, 5500)
        f2 = f1 * random.uniform(0.8, 1.3)
        cl = int(sr * random.uniform(0.2, 0.55))
        freq = np.linspace(f1, f2, cl)
        ph = np.cumsum(freq) / sr * 2 * np.pi
        env = np.hanning(cl)
        end = min(ss + cl, n)
        birds[ss:end] += np.sin(ph[:end-ss]) * env[:end-ss] * random.uniform(0.12, 0.28)
    sig = breeze + crickets + birds * 0.8
    return _normalize(sig).astype(np.float32)


def synth_magic(dur, sr=SR):
    n = int(sr * dur)
    t = np.linspace(0, dur, n)
    base = 174.6
    harmonics = np.zeros(n)
    for i, (mult, amp) in enumerate([(1,0.18),(1.5,0.12),(2,0.09),(2.5,0.07),(3,0.05),(4,0.03),(6,0.02)]):
        mf = random.uniform(0.05, 0.3)
        ph_off = random.uniform(0, 6.28)
        mod = 0.5 + 0.5 * np.sin(2*np.pi*mf*t + ph_off)
        harmonics += np.sin(2*np.pi*base*mult*t) * amp * mod
    pad = _lpf(harmonics, 1200, sr)
    sparkle = np.zeros(n)
    for _ in range(int(dur * 12)):
        pos = random.randint(0, n - int(sr*0.4))
        pf = random.uniform(2500, 9000)
        pl = int(sr * random.uniform(0.08, 0.35))
        pt = np.linspace(0, pl/sr, pl)
        ping = np.sin(2*np.pi*pf*pt) * np.exp(-pt * random.uniform(6, 18))
        end = min(pos + pl, n)
        sparkle[pos:end] += ping[:end-pos] * random.uniform(0.04, 0.18)
    sparkle = _hpf(sparkle, 2000, sr)
    combined = pad + sparkle * 0.6
    combined = _add_reverb(combined, sr)
    return _normalize(combined).astype(np.float32)


def synth_city(dur, sr=SR):
    n = int(sr * dur)
    t = np.linspace(0, dur, n)
    traffic = _bpf(np.random.randn(n), 50, 900, sr) * 0.28
    crowd = _bpf(np.random.randn(n), 300, 3000, sr) * 0.1
    horns = np.zeros(n)
    for _ in range(int(dur * 0.4)):
        hs = random.randint(0, n - int(sr*1.2))
        hf = random.choice([392, 440, 523, 349, 466])
        hl = int(sr * random.uniform(0.15, 0.7))
        ht = np.linspace(0, hl/sr, hl)
        henv = np.ones(hl)
        fade = int(sr * 0.04)
        henv[:fade] = np.linspace(0, 1, fade)
        henv[-fade:] = np.linspace(1, 0, fade)
        horn = np.sin(2*np.pi*hf*ht) * henv * random.uniform(0.05, 0.18)
        he = min(hs + hl, n)
        horns[hs:he] += horn[:he-hs]
    engines = np.zeros(n)
    for _ in range(2):
        ps = random.randint(0, n//2)
        pd = random.uniform(1.5, 3.5)
        pn = int(sr * pd)
        ef = random.uniform(55, 110)
        et = np.linspace(0, pd, pn)
        fmod = np.linspace(1.4, 0.75, pn)
        eng = np.sin(2*np.pi*ef*fmod*et) * 0.08
        env = np.hanning(pn)**0.5
        pe = min(ps + pn, n)
        engines[ps:pe] += eng[:pe-ps] * env[:pe-ps]
    sig = traffic + crowd + horns + engines
    return _normalize(sig).astype(np.float32)


def synth_dark(dur, sr=SR):
    n = int(sr * dur)
    t = np.linspace(0, dur, n)
    rumble = _lpf(np.random.randn(n), 100, sr) * 0.45
    rmod = 0.4 + 0.6 * np.abs(np.sin(2*np.pi*0.04*t))
    rumble *= rmod
    howl = _bpf(np.random.randn(n), 250, 1400, sr) * 0.2
    hmod = np.abs(np.sin(2*np.pi*0.12*t))**2.5
    howl *= hmod
    heartbeat = np.zeros(n)
    bpm = random.uniform(62, 78)
    bi = int(sr * 60 / bpm)
    for i in range(int(dur * bpm / 60) + 1):
        bp = i * bi
        for offset, amp in [(0, 0.35), (int(sr*0.14), 0.22)]:
            pos = bp + offset
            tl = int(sr * 0.09)
            tt = np.linspace(0, 0.09, tl)
            thump = np.sin(2*np.pi*55*tt) * np.exp(-tt * 28) * amp
            thump_filt = _lpf(thump, 180, sr)
            end = min(pos + tl, n)
            if pos < n:
                heartbeat[pos:end] += thump_filt[:end-pos]
    creak = np.zeros(n)
    for _ in range(int(dur * 0.15)):
        cs = random.randint(0, n - int(sr*0.5))
        cf = random.uniform(400, 1200)
        cl = int(sr * random.uniform(0.2, 0.5))
        ct = np.linspace(0, cl/sr, cl)
        csig = np.sin(2*np.pi*cf*ct) * np.exp(-ct*5) * random.uniform(0.03, 0.1)
        ce = min(cs + cl, n)
        creak[cs:ce] += csig[:ce-cs]
    sig = rumble + howl + heartbeat * 0.5 + creak
    return _normalize(sig).astype(np.float32)


def synth_gold(dur, sr=SR):
    n = int(sr * dur)
    t = np.linspace(0, dur, n)
    shimmer = np.zeros(n)
    for freq, amp in [(2093,0.07),(2637,0.06),(3136,0.05),(3951,0.04),(4978,0.03),(6272,0.02)]:
        mf = random.uniform(0.15, 0.6)
        ph = random.uniform(0, 6.28)
        mod = 0.5 + 0.5 * np.sin(2*np.pi*mf*t + ph)
        shimmer += np.sin(2*np.pi*freq*t) * amp * mod
    coins = np.zeros(n)
    for _ in range(int(dur * 3)):
        cs = random.randint(0, n - int(sr*0.25))
        cf = random.choice([2093, 2637, 3136, 3520, 4186, 4699])
        cl = int(sr * 0.18)
        ct = np.linspace(0, 0.18, cl)
        coin = np.sin(2*np.pi*cf*ct) * np.exp(-ct * 18) * random.uniform(0.06, 0.22)
        coin += np.sin(2*np.pi*cf*1.5*ct) * np.exp(-ct*25) * 0.04
        ce = min(cs + cl, n)
        coins[cs:ce] += coin[:ce-cs]
    fanfare_base = np.zeros(n)
    if dur > 3:
        for freq, amp in [(523, 0.04), (659, 0.03), (784, 0.025), (1047, 0.02)]:
            fanfare_base += np.sin(2*np.pi*freq*t) * amp * np.exp(-t*0.4)
    sig = shimmer + coins * 0.7 + fanfare_base
    sig = _add_reverb(sig, sr, delays=(0.03, 0.07), decays=(0.3, 0.15))
    return _normalize(sig).astype(np.float32)


def synth_space(dur, sr=SR):
    n = int(sr * dur)
    t = np.linspace(0, dur, n)
    drone = np.zeros(n)
    for freq, amp in [(55, 0.12), (82.4, 0.08), (110, 0.06), (164.8, 0.04)]:
        mf = random.uniform(0.02, 0.08)
        drone += np.sin(2*np.pi*freq*t + random.uniform(0,6.28)) * amp * (0.5+0.5*np.sin(2*np.pi*mf*t))
    cosmic = _bpf(np.random.randn(n), 30, 300, sr) * 0.1
    sparkle = np.zeros(n)
    for _ in range(int(dur * 5)):
        pos = random.randint(0, n-1)
        pf = random.uniform(1500, 8000)
        pl = int(sr * 0.2)
        pt = np.linspace(0, 0.2, pl)
        end = min(pos+pl, n)
        sparkle[pos:end] += np.sin(2*np.pi*pf*pt[:end-pos]) * np.exp(-pt[:end-pos]*10) * random.uniform(0.02, 0.08)
    sig = drone + cosmic + sparkle
    sig = _add_reverb(sig, sr, delays=(0.15, 0.3, 0.6), decays=(0.4, 0.25, 0.15))
    return _normalize(sig).astype(np.float32)


SYNTH_MAP = {
    "fire":   synth_fire,
    "forest": synth_forest,
    "water":  synth_water,
    "rain":   synth_rain,
    "snow":   synth_snow,
    "nature": synth_nature,
    "magic":  synth_magic,
    "city":   synth_city,
    "dark":   synth_dark,
    "gold":   synth_gold,
    "space":  synth_space,
}

SFX_THEME_MAP = {
    "fire": "fire", "water": "water", "snow": "snow",
    "nature": "nature", "forest": "forest", "magic": "magic",
    "city": "city", "dark": "dark", "gold": "gold",
    "rain": "rain", "space": "space", "default": "nature"
}


def _save_mp3(signal, path, sr=SR, volume=0.28):
    signal = np.clip(signal * volume, -1.0, 1.0)
    pcm = (signal * 32767).astype(np.int16)
    wav_path = path.replace('.mp3', '_tmp.wav')
    with wave.open(wav_path, 'w') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    os.system(f'ffmpeg -y -i "{wav_path}" -codec:a libmp3lame -qscale:a 4 "{path}" 2>/dev/null')
    if os.path.exists(wav_path):
        os.remove(wav_path)


def ensure_sfx_cache():
    os.makedirs("static/sfx", exist_ok=True)
    for theme, fn in SYNTH_MAP.items():
        dest = f"static/sfx/{theme}.mp3"
        if not os.path.exists(dest) or os.path.getsize(dest) < 5000:
            try:
                sig = fn(12.0)
                _save_mp3(sig, dest, volume=0.30)
            except Exception as e:
                print(f"SFX gen failed [{theme}]: {e}")


def get_scene_sfx(theme, scene_dur, job_id, scene_idx):
    sfx_name = SFX_THEME_MAP.get(theme, "nature")
    src = f"static/sfx/{sfx_name}.mp3"
    out = f"static/audio/sfx_{job_id}_{scene_idx}.mp3"

    if not os.path.exists(src) or os.path.getsize(src) < 1000:
        try:
            fn = SYNTH_MAP.get(sfx_name, synth_nature)
            sig = fn(max(scene_dur + 1, 12.0))
            _save_mp3(sig, src, volume=0.30)
        except:
            os.system(f'ffmpeg -y -f lavfi -i anullsrc=r=44100:cl=stereo -t {scene_dur} "{out}" 2>/dev/null')
            return out

    fade_out = max(0.0, scene_dur - 0.5)
    os.system(
        f'ffmpeg -y -stream_loop -1 -i "{src}" '
        f'-af "afade=t=in:st=0:d=0.4,afade=t=out:st={fade_out}:d=0.5,volume=0.28" '
        f'-t {scene_dur} "{out}" 2>/dev/null'
    )
    return out


def analyze_dominant_theme(pil_img, manual_theme=None):
    # Jika manual theme dipilih, langsung return theme tersebut
    if manual_theme and manual_theme != "auto":
        img = np.array(pil_img)
        hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV)
        return {"theme": manual_theme, "confidence": 0.99,
                "brightness": float(np.mean(hsv[:,:,2])), 
                "saturation": float(np.mean(hsv[:,:,1]))}

    # Analisis otomatis (original logic)
    img = np.array(pil_img)
    img_bgr = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
    hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
    h_ch, w_ch = img_bgr.shape[:2]
    total = h_ch * w_ch

    def ratio(lo, hi):
        return np.sum(cv2.inRange(hsv, np.array(lo), np.array(hi)) > 0) / total

    fire = (ratio([0,60,80],[10,255,255]) + ratio([10,80,100],[25,255,255]) +
            ratio([25,80,120],[35,255,255]) + ratio([170,60,80],[180,255,255]))
    if fire > 0.03:
        return {"theme":"fire","confidence":min(0.99,0.68+fire*2.8),
                "brightness":float(np.mean(hsv[:,:,2])),"saturation":float(np.mean(hsv[:,:,1]))}

    green = ratio([35,40,30],[90,255,255])
    edges = cv2.Canny(cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY), 50, 150)
    edge_d = np.sum(edges > 0) / total
    if green > 0.20 and edge_d > 0.03:
        return {"theme":"forest","confidence":min(0.95,0.58+green*1.3),
                "brightness":float(np.mean(hsv[:,:,2])),"saturation":float(np.mean(hsv[:,:,1]))}

    water  = ratio([85,40,40],[130,255,255])
    snow   = ratio([0,0,200],[180,30,255])
    magic  = ratio([130,60,60],[160,255,255])
    gold   = ratio([35,100,100],[50,255,255])
    space  = ratio([100,5,0],[140,50,80])

    brightness = float(np.mean(hsv[:,:,2]))
    city_r = 0
    if brightness < 80:
        _, bm = cv2.threshold(cv2.cvtColor(img_bgr,cv2.COLOR_BGR2GRAY),140,255,cv2.THRESH_BINARY)
        city_r = np.sum(bm>0)/total

    scores = {
        "water": water*2.5, "snow": snow*2.0, "nature": green*1.4,
        "magic": magic*2.5, "gold": gold*2.0, "space": space*2.0,
        "city": city_r*3.0 if brightness<80 else 0,
    }
    valid = {k:v for k,v in scores.items() if v >= 0.07}
    if valid:
        best = max(valid, key=valid.get)
        conf = min(0.95, valid[best])
    else:
        if brightness < 50: best, conf = "dark", 0.72
        elif brightness > 185 and np.mean(hsv[:,:,1]) < 40: best, conf = "snow", 0.55
        else: best, conf = "nature", 0.40

    return {"theme":best,"confidence":round(conf,2),
            "brightness":brightness,"saturation":float(np.mean(hsv[:,:,1]))}


class ParticleSystem:
    def __init__(self, theme, W, H, count=35):
        self.theme = theme
        self.W = W
        self.H = H
        self.particles = []
        self._init(count)

    def _init(self, count):
        W, H = self.W, self.H
        theme = self.theme

        if theme == "fire":
            for _ in range(count):
                self.particles.append({
                    "x": random.uniform(0, W), "y": random.uniform(H*0.5, H+20),
                    "vx": random.uniform(-0.3,0.3), "vy": random.uniform(-2.0,-4.5),
                    "size": random.uniform(2,7), "life": random.uniform(0.5,1.0),
                    "decay": random.uniform(0.008,0.015),
                    "color": random.choice([(0,50,255),(0,100,255),(0,150,255),(30,30,255),(0,200,255)]),
                    "glow": (0,80,255), "type":"fire"
                })
            for _ in range(count//2):
                self.particles.append({
                    "x": random.uniform(0,W), "y": random.uniform(H*0.3,H),
                    "vx": random.uniform(-0.5,0.5), "vy": random.uniform(-0.3,-1.5),
                    "size": random.uniform(6,16), "life": random.uniform(0.6,1.0),
                    "decay": random.uniform(0.003,0.006),
                    "color": random.choice([(80,80,80),(100,100,100),(90,90,85)]), "type":"smoke"
                })

        elif theme == "forest":
            for _ in range(count):
                self.particles.append({
                    "x": random.uniform(-30,W), "y": random.uniform(-20,-5),
                    "vx": random.uniform(1.0,3.0), "vy": random.uniform(0.8,2.0),
                    "size": random.uniform(3,7), "life": random.uniform(0.7,1.0),
                    "decay": random.uniform(0.001,0.003),
                    "color": random.choice([(50,130,50),(60,160,60),(80,180,80),(100,140,40),(120,100,30)]),
                    "type":"leaf","rot":random.uniform(0,6.28),"rot_speed":random.uniform(-0.1,0.1),
                    "sway":random.uniform(0,6.28),"sway_spd":random.uniform(0.02,0.05)
                })
            for _ in range(count//2):
                self.particles.append({
                    "x": random.uniform(0,W), "y": random.uniform(0,H),
                    "vx": random.uniform(0.3,1.5), "vy": random.uniform(-0.2,0.2),
                    "size": random.uniform(1,2.5), "life": random.uniform(0.5,1.0),
                    "decay": random.uniform(0.002,0.004), "color":(255,255,240), "type":"pollen"
                })

        elif theme in ("water","rain"):
            for _ in range(count):
                if theme == "rain":
                    self.particles.append({
                        "x": random.uniform(0,W), "y": random.uniform(-20,H*0.3),
                        "vx": random.uniform(1.0,2.5), "vy": random.uniform(8,18),
                        "size": random.uniform(1,2.5), "life": 1.0, "decay": 0.0,
                        "color":(200,230,255), "glow":(220,240,255), "type":"raindrop"
                    })
                else:
                    self.particles.append({
                        "x": random.uniform(0,W), "y": random.uniform(H*0.5,H+20),
                        "vx": random.uniform(-0.2,0.2), "vy": random.uniform(-0.8,-2.0),
                        "size": random.uniform(2,5), "life": random.uniform(0.6,1.0),
                        "decay": random.uniform(0.003,0.007),
                        "color":(255,220,180), "glow":(200,240,255), "type":"water"
                    })

        elif theme == "snow":
            for _ in range(count):
                self.particles.append({
                    "x": random.uniform(-50,W+50), "y": random.uniform(-30,-5),
                    "vx": random.uniform(-0.6,0.6), "vy": random.uniform(1.0,2.5),
                    "size": random.uniform(1.5,4), "life":1.0,"decay":0.0,
                    "color":(255,255,255),"glow":(240,240,255),"type":"snow"
                })

        elif theme == "magic":
            for _ in range(count):
                self.particles.append({
                    "x": random.uniform(0,W), "y": random.uniform(H*0.3,H),
                    "vx": random.uniform(-0.3,0.3), "vy": random.uniform(-1.0,-2.5),
                    "size": random.uniform(1.5,4), "life": random.uniform(0.4,1.0),
                    "decay": random.uniform(0.005,0.012),
                    "color": random.choice([(255,200,255),(255,150,200),(200,255,255),(255,255,200)]),
                    "glow":(255,200,255),"type":"magic"
                })

        elif theme == "city":
            for _ in range(count):
                self.particles.append({
                    "x": random.uniform(0,W), "y": random.uniform(0,H),
                    "vx": random.uniform(-0.2,0.2), "vy": random.uniform(-0.3,0.3),
                    "size": random.uniform(3,12), "life": random.uniform(0.3,1.0),
                    "decay": random.uniform(0.002,0.006),
                    "color": random.choice([(50,200,255),(50,50,255),(255,50,50),(255,50,255),(255,255,255)]),
                    "glow":(100,100,255),"type":"city"
                })

        elif theme == "gold":
            for _ in range(count):
                self.particles.append({
                    "x": random.uniform(0,W), "y": random.uniform(-20,H*0.3),
                    "vx": random.uniform(-0.3,0.3), "vy": random.uniform(0.8,2.0),
                    "size": random.uniform(2,5), "life": random.uniform(0.5,1.0),
                    "decay": random.uniform(0.003,0.008), "color":(0,215,255),
                    "glow":(0,180,255),"type":"gold"
                })

        elif theme == "space":
            for _ in range(count):
                self.particles.append({
                    "x": random.uniform(0,W), "y": random.uniform(0,H),
                    "vx": random.uniform(-0.05,0.05), "vy": random.uniform(-0.05,0.05),
                    "size": random.uniform(0.5,2.5), "life": random.uniform(0.3,1.0),
                    "decay": random.uniform(0.001,0.004),
                    "color": random.choice([(255,255,255),(200,220,255),(255,240,180),(180,220,255)]),
                    "glow":(200,200,255),"type":"star"
                })

        elif theme == "dark":
            for _ in range(count):
                self.particles.append({
                    "x": random.uniform(0,W), "y": random.uniform(-20,H),
                    "vx": random.uniform(-0.3,0.3), "vy": random.uniform(0.2,0.8),
                    "size": random.uniform(1,2.5), "life":1.0,"decay":0.0,
                    "color":(100,100,110),"glow":(80,80,90),"type":"dark"
                })

        else:
            for _ in range(18):
                self.particles.append({
                    "x": random.uniform(0,W), "y": random.uniform(0,H),
                    "vx": random.uniform(-0.2,0.2), "vy": random.uniform(-0.3,-0.8),
                    "size": random.uniform(0.5,1.5), "life":1.0,"decay":0.0,
                    "color":(240,240,255),"glow":(220,220,240),"type":"default"
                })

    def _blend(self, canvas, cx, cy, r, color, alpha):
        H, W = canvas.shape[:2]
        if r <= 0: return
        x1=max(0,cx-r); y1=max(0,cy-r)
        x2=min(W,cx+r+1); y2=min(H,cy+r+1)
        if x1>=x2 or y1>=y2: return
        yy,xx = np.ogrid[y1:y2,x1:x2]
        mask = (xx-cx)**2+(yy-cy)**2 <= r**2
        if not np.any(mask): return
        b,g,r_ = color
        roi = canvas[y1:y2,x1:x2].astype(np.float32)
        roi[mask,0] = roi[mask,0]*(1-alpha)+b*alpha
        roi[mask,1] = roi[mask,1]*(1-alpha)+g*alpha
        roi[mask,2] = roi[mask,2]*(1-alpha)+r_*alpha
        canvas[y1:y2,x1:x2] = roi.astype(np.uint8)

    def update_and_render(self, frame, canvas):
        H, W = canvas.shape[:2]
        keep = []
        for p in self.particles:
            pt = p["type"]

            if pt == "fire":
                p["x"] += p["vx"] + math.sin(frame*0.015+p["y"]*0.01)*0.35
                p["y"] += p["vy"]; p["life"] -= p["decay"]
                if p["y"] < -30 or p["life"] <= 0:
                    p.update({"y":H+random.randint(10,40),"x":random.uniform(0,W),
                               "life":random.uniform(0.6,1.0),"size":random.uniform(2,7)})
            elif pt == "smoke":
                p["x"] += p["vx"]+math.sin(frame*0.02+p["y"]*0.005)*0.5
                p["y"] += p["vy"]; p["size"] += 0.09; p["life"] -= p["decay"]
                if p["y"]<-50 or p["life"]<=0 or p["size"]>32:
                    p.update({"y":H+random.randint(20,60),"x":random.uniform(0,W),
                               "life":random.uniform(0.7,1.0),"size":random.uniform(5,12)})
            elif pt == "leaf":
                p["rot"]+=p["rot_speed"]; p["sway"]+=p["sway_spd"]
                p["x"]+=p["vx"]+math.sin(p["sway"])*0.65; p["y"]+=p["vy"]; p["life"]-=p["decay"]
                if p["y"]>H+20 or p["x"]>W+30:
                    p.update({"y":-random.randint(5,20),"x":random.uniform(-30,W*0.5),"life":random.uniform(0.7,1.0)})
            elif pt == "pollen":
                p["x"]+=p["vx"]+math.sin(frame*0.01+p["y"]*0.02)*0.3
                p["y"]+=p["vy"]+math.cos(frame*0.015)*0.2; p["life"]-=p["decay"]
                if p["life"]<=0 or p["x"]>W+20:
                    p.update({"x":random.uniform(-20,0),"y":random.uniform(0,H),"life":random.uniform(0.6,1.0)})
            elif pt == "raindrop":
                p["x"]+=p["vx"]; p["y"]+=p["vy"]
                if p["y"]>H+5:
                    p.update({"y":-random.randint(5,20),"x":random.uniform(0,W)})
            elif pt in ("water","snow","nature","gold","dark","star","default"):
                p["x"]+=p["vx"]; p["y"]+=p["vy"]
                if pt in ("water",):
                    p["life"]-=p["decay"]
                    if p["y"]<-20 or p["life"]<=0:
                        p.update({"y":H+random.randint(10,30),"x":random.uniform(0,W),"life":random.uniform(0.6,1.0)})
                elif pt in ("snow","raindrop","dark"):
                    if p["y"]>H+20: p.update({"y":-random.randint(5,20),"x":random.uniform(-30,W+30)})
                elif pt in ("gold","nature"):
                    if p["y"]>H+20: p.update({"y":-random.randint(5,15),"x":random.uniform(0,W)})
                elif pt == "star":
                    p["life"]-=p["decay"]
                    if p["life"]<=0:
                        p.update({"x":random.uniform(0,W),"y":random.uniform(0,H),"life":random.uniform(0.4,1.0)})
                elif pt == "default":
                    if p["y"]<-20: p.update({"y":H+10,"x":random.uniform(0,W)})
            elif pt == "magic":
                p["x"]+=p["vx"]; p["y"]+=p["vy"]; p["life"]-=p["decay"]
                if p["y"]<-20 or p["life"]<=0:
                    p.update({"y":H+random.randint(20,50),"x":random.uniform(0,W),"life":random.uniform(0.5,1.0)})
            elif pt == "city":
                p["x"]+=p["vx"]; p["y"]+=p["vy"]; p["life"]-=p["decay"]
                if p["life"]<=0:
                    p.update({"life":random.uniform(0.4,1.0),"x":random.uniform(0,W),"y":random.uniform(0,H)})

            if p["life"] > 0:
                x,y = int(p["x"]),int(p["y"])
                size = max(1,int(p["size"]*p["life"]))
                if x<-60 or x>W+60 or y<-60 or y>H+60:
                    keep.append(p); continue
                b,g,r_c = p["color"]; alpha = p["life"]

                if pt == "fire":
                    self._blend(canvas,x,y,size+2,p.get("glow",(0,80,255)),alpha*0.38)
                    self._blend(canvas,x,y,size,(b,g,r_c),alpha)
                    if size>2: self._blend(canvas,x,y,max(1,size//2),(200,255,255),alpha*0.8)
                elif pt == "smoke":
                    self._blend(canvas,x,y,size,(b,g,r_c),alpha*0.14)
                    if size>5: self._blend(canvas,x,y,size+3,(int(b*0.8),int(g*0.8),int(r_c*0.8)),alpha*0.06)
                elif pt == "leaf":
                    lc = (int(b*alpha),int(g*alpha),int(r_c*alpha))
                    angle = int(p["rot"]*57.3)%180
                    cv2.ellipse(canvas,(x,y),(size,max(1,size//2)),angle,0,360,lc,-1)
                    sx=x+int(size*0.5*math.cos(p["rot"])); sy=y+int(size*0.5*math.sin(p["rot"]))
                    cv2.line(canvas,(x,y),(sx,sy),(int(b*0.65),int(g*0.65),int(r_c*0.65)),1)
                elif pt == "pollen":
                    self._blend(canvas,x,y,size,(255,255,240),alpha*0.5)
                    if size>1: self._blend(canvas,x,y,size+1,(255,255,240),alpha*0.25)
                elif pt == "raindrop":
                    cv2.line(canvas,(x,y),(x+int(p["vx"]),y-int(p["vy"]*0.3)),(200,230,255),1)
                elif pt == "water":
                    self._blend(canvas,x,y,size,(int(b*alpha*0.8),int(g*alpha*0.9),255),0.7)
                    self._blend(canvas,x-1,y-1,max(1,size//2),(255,255,255),0.9)
                elif pt == "snow":
                    self._blend(canvas,x,y,size+1,(240,240,255),alpha*0.55)
                    self._blend(canvas,x,y,size,(255,255,255),alpha)
                elif pt == "magic":
                    gw = p.get("glow",(255,200,255))
                    self._blend(canvas,x,y,size+2,(int(gw[0]*alpha*0.5),int(gw[1]*alpha*0.5),int(gw[2]*alpha*0.5)),alpha*0.45)
                    self._blend(canvas,x,y,size,(int(b*alpha),int(g*alpha),int(r_c*alpha)),alpha)
                    if frame%4==0 and size>2:
                        cv2.line(canvas,(x-size,y),(x+size,y),(int(b*alpha),int(g*alpha),int(r_c*alpha)),1)
                        cv2.line(canvas,(x,y-size),(x,y+size),(int(b*alpha),int(g*alpha),int(r_c*alpha)),1)
                elif pt == "city":
                    self._blend(canvas,x,y,size*2,(int(b*0.5),int(g*0.5),int(r_c*0.5)),alpha*0.35)
                    self._blend(canvas,x,y,size,(b,g,r_c),alpha)
                elif pt == "star":
                    flicker = 0.5+0.5*math.sin(frame*0.12+x*0.07)
                    self._blend(canvas,x,y,size+1,(int(b*0.6),int(g*0.6),int(r_c*0.6)),alpha*flicker*0.5)
                    self._blend(canvas,x,y,size,(b,g,r_c),alpha*flicker)
                else:
                    self._blend(canvas,x,y,size,(int(b*alpha),int(g*alpha),int(r_c*alpha)),alpha)

                keep.append(p)
        self.particles = keep
        return canvas


def apply_cinematic(frame_bgr, theme, brightness, saturation, frame_idx, W, H, manual_effect="auto"):
    if frame_bgr is None or frame_bgr.size == 0:
        return np.zeros((H,W,3),dtype=np.uint8)

    result = frame_bgr.copy().astype(np.float32)/255.0

    # ─── MANUAL CINEMATIC EFFECT OVERRIDE ───
    if manual_effect != "auto" and manual_effect in CINEMATIC_EFFECT_MAP:
        eff = CINEMATIC_EFFECT_MAP[manual_effect]
        if eff:
            # Vignette
            vs = eff.get("vignette", 0.42)
            X = np.linspace(-1,1,W); Y = np.linspace(-1,1,H)
            xg, yg = np.meshgrid(X,Y); rvg = np.sqrt(xg**2+yg**2)
            vig = 1.0 - np.clip(rvg*vs, 0, 1.0)
            vig = np.stack([vig]*3, axis=-1)
            result = result * (0.68 + 0.32*vig)

            # Color shift (BGR order for OpenCV)
            cs = eff.get("color_shift", [1.0, 1.0, 1.0])
            result[:,:,0] = np.clip(result[:,:,0]*cs[2], 0, 1)
            result[:,:,1] = np.clip(result[:,:,1]*cs[1], 0, 1)
            result[:,:,2] = np.clip(result[:,:,2]*cs[0], 0, 1)

            # Contrast & strength
            strength = eff.get("strength", 1.08)
            result = np.clip((result-0.5)*strength+0.5, 0, 1)

            # Saturation
            sat_factor = eff.get("saturation", 1.0)
            if sat_factor != 1.0:
                gray = np.mean(result, axis=2, keepdims=True)
                result = gray + (result - gray) * sat_factor
                result = np.clip(result, 0, 1)

            # Grayscale (Noir)
            if eff.get("grayscale", 0) > 0:
                gray = np.mean(result, axis=2, keepdims=True)
                result = result * (1 - eff["grayscale"]) + gray * eff["grayscale"]
                result = np.clip(result, 0, 1)

            # Grain (Vintage)
            if eff.get("grain", 0) > 0:
                result = np.clip(result + np.random.normal(0, eff["grain"], result.shape), 0, 1)

            # Glow (Fantasy)
            if eff.get("glow", 0) > 0:
                bright = np.mean(result, axis=2) > 0.6
                for c in range(3):
                    ch = result[:,:,c]
                    ch[bright] = np.clip(ch[bright] * 1.08, 0, 1)
                    result[:,:,c] = ch

            # Chromatic aberration (Cyberpunk)
            if eff.get("neon", False):
                sh = 1
                result[:,:,0] = np.roll(result[:,:,0], sh, axis=1)
                result[:,:,2] = np.roll(result[:,:,2], -sh, axis=1)
                result[:,:sh,0] = result[:,sh:sh+1,0]
                result[:,-sh:,2] = result[:,-sh-1:-sh,2]

            return (result * 255).astype(np.uint8)

    # ─── ORIGINAL AUTO THEME-BASED LOGIC ───
    vs = {"fire":0.65,"dark":0.88,"city":0.52,"forest":0.38,"space":0.72}.get(theme,0.42)
    X=np.linspace(-1,1,W); Y=np.linspace(-1,1,H)
    xg,yg=np.meshgrid(X,Y); rvg=np.sqrt(xg**2+yg**2)
    vig=1.0-np.clip(rvg*vs,0,1.0)
    vig=np.stack([vig]*3,axis=-1)
    result=result*(0.68+0.32*vig)

    if theme=="fire":
        result[:,:,2]=np.clip(result[:,:,2]*1.16,0,1)
        result[:,:,1]=np.clip(result[:,:,1]*1.09,0,1)
        result[:,:,0]=np.clip(result[:,:,0]*0.85,0,1)
        sm=np.mean(result,axis=2)<0.25; result[sm]*=[0.83,1.0,1.22]
    elif theme=="forest":
        result[:,:,1]=np.clip(result[:,:,1]*1.16,0,1)
        result[:,:,2]=np.clip(result[:,:,2]*1.06,0,1)
        result[:,:,0]=np.clip(result[:,:,0]*0.94,0,1)
        sm=np.mean(result,axis=2)<0.3; result[sm]*=[0.88,1.10,0.92]
        if frame_idx%3==0:
            k=np.array([0.15,0.7,0.15])
            for c in range(3): result[:,:,c]=cv2.sepFilter2D(result[:,:,c],-1,k,k)
    elif theme=="water":
        result[:,:,0]=np.clip(result[:,:,0]*1.13,0,1)
        result[:,:,1]=np.clip(result[:,:,1]*1.05,0,1)
        result[:,:,2]=np.clip(result[:,:,2]*0.93,0,1)
    elif theme=="rain":
        result[:,:,0]=np.clip(result[:,:,0]*1.08,0,1)
        result[:,:,1]=np.clip(result[:,:,1]*1.04,0,1)
        result[:,:,2]=np.clip(result[:,:,2]*0.96,0,1)
        result=np.clip(result*0.88,0,1)
    elif theme=="snow":
        result=np.clip(result*1.05,0,1)
        result[:,:,0]=np.clip(result[:,:,0]*1.07,0,1)
    elif theme=="nature":
        result[:,:,1]=np.clip(result[:,:,1]*1.13,0,1)
        result[:,:,2]=np.clip(result[:,:,2]*1.05,0,1)
    elif theme=="magic":
        result[:,:,0]=np.clip(result[:,:,0]*1.07,0,1)
        result[:,:,2]=np.clip(result[:,:,2]*1.09,0,1)
        bm=np.mean(result,axis=2)>0.6; result[bm]*=[1.0,0.94,1.12]
    elif theme=="city":
        result=np.clip((result-0.5)*1.14+0.5,0,1)
    elif theme=="dark":
        gray=np.mean(result,axis=2,keepdims=True)
        result=result*0.72+gray*0.28; result=np.clip(result*0.88+0.02,0,1)
    elif theme=="gold":
        result[:,:,2]=np.clip(result[:,:,2]*1.20,0,1)
        result[:,:,1]=np.clip(result[:,:,1]*1.12,0,1)
        result[:,:,0]=np.clip(result[:,:,0]*0.85,0,1)
    elif theme=="space":
        result=np.clip(result*0.82,0,1)
        result[:,:,0]=np.clip(result[:,:,0]*1.04,0,1)
        result[:,:,2]=np.clip(result[:,:,2]*1.08,0,1)

    strength=1.20 if theme in ["fire","city","dark"] else 1.08
    result=np.clip((result-0.5)*strength+0.5,0,1)

    gi=0.020 if theme=="dark" else 0.012 if theme in ["fire","magic"] else 0.008
    result=np.clip(result+np.random.normal(0,gi,result.shape),0,1)

    if theme in ["fire","magic","city","space"]:
        sh=1
        result[:,:,0]=np.roll(result[:,:,0],sh,axis=1)
        result[:,:,2]=np.roll(result[:,:,2],-sh,axis=1)
        result[:,:sh,0]=result[:,sh:sh+1,0]
        result[:,-sh:,2]=result[:,-sh-1:-sh,2]

    return (result*255).astype(np.uint8)


def get_zoomed_frame(img, progress, W, H, sx=0, sy=0):
    zoom=1.0+progress*0.12
    iw,ih=img.size
    cw,ch=int(iw/zoom),int(ih/zoom)
    cx=max(0,min(iw-cw,(iw-cw)//2+sx))
    cy=max(0,min(ih-ch,(ih-ch)//2+sy))
    return img.crop((cx,cy,cx+cw,cy+ch)).resize((W,H),Image.LANCZOS)


def wrap_words(indexed_words, font, max_width):
    lines,cur,cw=[],[],0
    sp=font.getlength(" ")
    for idx,word in indexed_words:
        ww=font.getlength(word)
        if cw+ww+(len(cur)*sp)>max_width and cur:
            lines.append(cur); cur=[(idx,word)]; cw=ww
        else:
            cur.append((idx,word)); cw+=ww
    if cur: lines.append(cur)
    return lines


def render_video(images, words_timing, audio_path, duration, ratio,
                 highlight_color, output_path, scene_effects, job_id,
                 manual_theme=None, manual_sfx=None, manual_cinematic="auto",
                 screen_shake=True):
    W,H=(540,960) if ratio=="9:16" else (960,540)
    fps=24
    total_frames=int(duration*fps)
    n_img=len(images)
    scene_dur=duration/n_img if n_img>0 else duration

    fs=44 if ratio=="9:16" else 36
    font=None
    for fp in ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
               "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
               "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf"]:
        try: font=ImageFont.truetype(fp,fs); break
        except: pass
    if font is None: font=ImageFont.load_default()

    words_text=[wt["word"] for wt in words_timing]
    indexed_words=list(enumerate(words_text))
    all_lines=wrap_words(indexed_words,font,W*0.90)
    word_to_line={}
    for li,line in enumerate(all_lines):
        for idx,_ in line: word_to_line[idx]=li

    # Override theme in scene_effects jika manual theme dipilih
    effective_effects = []
    for eff in scene_effects:
        if manual_theme and manual_theme != "auto":
            e = eff.copy()
            e["theme"] = manual_theme
            effective_effects.append(e)
        else:
            effective_effects.append(eff)

    pss=[ParticleSystem(
            eff.get("theme","default") if eff else "default",
            W,H,count=38 if (eff.get("theme","") if eff else "")in["fire","forest","magic"] else 28
         ) for eff in effective_effects]

    temp_vid=output_path.replace(".mp4","_temp.mp4")
    writer=cv2.VideoWriter(temp_vid,cv2.VideoWriter_fourcc(*"mp4v"),fps,(W,H))

    for frame in range(total_frames):
        t=frame/fps
        si=min(int(t/scene_dur),n_img-1) if scene_dur>0 else 0
        sp=(t%scene_dur)/scene_dur if scene_dur>0 else 0
        rem=scene_dur-(t%scene_dur)
        fade_d=0.65

        eff=effective_effects[si] if si<len(effective_effects) else None
        theme=eff.get("theme","default") if eff else "default"
        br=eff.get("brightness",128) if eff else 128
        sat=eff.get("saturation",128) if eff else 128

        shx,shy=0,0
        if screen_shake:
            if theme=="fire" and frame%5==0: shx=random.randint(-1,1); shy=random.randint(-1,1)
            if theme=="dark" and frame%8==0: shx=random.randint(-1,1); shy=random.randint(-1,1)

        img_c=get_zoomed_frame(images[si],sp,W,H,shx,shy)
        fa=np.array(img_c)
        if fa.size==0 or np.mean(fa)<5: fa=np.full((H,W,3),28,dtype=np.uint8)
        fb=cv2.cvtColor(fa,cv2.COLOR_RGB2BGR)
        fb=apply_cinematic(fb,theme,br,sat,frame,W,H,manual_effect=manual_cinematic)

        if si<len(pss): fb=pss[si].update_and_render(frame,fb)

        if rem<fade_d and si<n_img-1:
            alpha=(fade_d-rem)/fade_d
            ne=effective_effects[si+1] if (si+1)<len(effective_effects) else None
            nt=ne.get("theme","default") if ne else "default"
            img_n=get_zoomed_frame(images[si+1],0.0,W,H)
            na=np.array(img_n)
            if na.size==0 or np.mean(na)<5: na=np.full((H,W,3),28,dtype=np.uint8)
            nb=cv2.cvtColor(na,cv2.COLOR_RGB2BGR)
            nb=apply_cinematic(nb,nt,
                               ne.get("brightness",128) if ne else 128,
                               ne.get("saturation",128) if ne else 128,frame,W,H,
                               manual_effect=manual_cinematic)
            fb=cv2.addWeighted(fb,1.0-alpha,nb,alpha,0)

        cw_idx=0
        for idx,wt in enumerate(words_timing):
            if wt["start"]<=t<=wt["end"]: cw_idx=idx; break
        else:
            for idx,wt in enumerate(words_timing):
                if wt["start"]<=t: cw_idx=idx

        img_pil=Image.fromarray(cv2.cvtColor(fb,cv2.COLOR_BGR2RGB))
        draw=ImageDraw.Draw(img_pil)

        al=word_to_line.get(cw_idx,0)
        page=al//2
        dlines=[]
        if page*2<len(all_lines): dlines.append(all_lines[page*2])
        if page*2+1<len(all_lines): dlines.append(all_lines[page*2+1])

        lh=int(fs*1.42)
        sy_=int(H*0.77)-(len(dlines)*lh)//2

        for li,line in enumerate(dlines):
            full=" ".join([w for _,w in line])
            x=(W-font.getlength(full))//2
            y=sy_+li*lh
            for idx,word in line:
                wc=highlight_color if idx==cw_idx else "#FFFFFF"
                if idx==cw_idx:
                    glow=Image.new("RGBA",(W,H),(0,0,0,0))
                    gd=ImageDraw.Draw(glow)
                    gd.text((x,y-2),word,fill=wc,font=font,stroke_width=8,stroke_fill=(0,0,0,0))
                    glow=glow.filter(ImageFilter.GaussianBlur(radius=5))
                    img_pil=Image.alpha_composite(img_pil.convert("RGBA"),glow).convert("RGB")
                    draw=ImageDraw.Draw(img_pil)
                    draw.text((x,y-2),word,fill=wc,font=font,stroke_width=5,stroke_fill="black")
                else:
                    draw.text((x,y),word,fill=wc,font=font,stroke_width=4,stroke_fill="black")
                x+=font.getlength(word)+font.getlength(" ")

        writer.write(cv2.cvtColor(np.array(img_pil),cv2.COLOR_RGB2BGR))
        if frame%48==0:
            prog=min(95,80+int((frame/total_frames)*15))
            job_update(job_id,progress=prog,message=f"🎬 [{theme.upper()}] frame {frame}/{total_frames}")

    writer.release()

    # Generate SFX dengan override manual_sfx jika ada
    sfx_segs=[]
    for i,eff in enumerate(scene_effects):
        theme=eff.get("theme","default") if eff else "default"
        sfx_theme = manual_sfx if (manual_sfx and manual_sfx != "auto") else theme
        seg=get_scene_sfx(sfx_theme,scene_dur,job_id,i)
        sfx_segs.append(seg)

    concat_txt=f"static/audio/sfxlist_{job_id}.txt"
    with open(concat_txt,"w") as f:
        for seg in sfx_segs: f.write(f"file '{os.path.abspath(seg)}'\n")

    combined_sfx=f"static/audio/sfxcombined_{job_id}.mp3"
    os.system(f'ffmpeg -y -f concat -safe 0 -i "{concat_txt}" -c:a libmp3lame "{combined_sfx}" 2>/dev/null')

    voice_vol=1.0
    ambient_vol=0.30
    os.system(
        f'ffmpeg -y -i "{temp_vid}" -i "{audio_path}" -i "{combined_sfx}" '
        f'-filter_complex "[1:a]volume={voice_vol}[v];[2:a]volume={ambient_vol}[a];[v][a]amix=inputs=2:duration=first[out]" '
        f'-map 0:v -map "[out]" -c:v libx264 -preset fast -crf 22 -c:a aac -b:a 192k -shortest "{output_path}" 2>/dev/null'
    )

    for f_ in sfx_segs:
        if os.path.exists(f_): os.remove(f_)
    for f_ in [concat_txt, combined_sfx, temp_vid]:
        if os.path.exists(f_): os.remove(f_)


async def gemini_generate(prompt):
    for key in GEMINI_KEYS:
        for model in GEMINI_MODELS:
            try:
                url=f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
                body={"contents":[{"parts":[{"text":prompt}]}],"generationConfig":{"temperature":0.5,"maxOutputTokens":2048}}
                async with aiohttp.ClientSession() as s:
                    async with s.post(url,json=body,timeout=aiohttp.ClientTimeout(total=120)) as r:
                        if r.status==200:
                            data=await r.json()
                            return data["candidates"][0]["content"]["parts"][0]["text"]
                        elif r.status==429: break
            except: continue
    raise Exception("Semua Gemini API key gagal")


async def pollinations_text(prompt):
    try:
        p=urllib.parse.quote(prompt[:800])
        url=f"https://text.pollinations.ai/{p}?model=openai&seed={random.randint(1,9999)}"
        async with aiohttp.ClientSession() as s:
            async with s.get(url,timeout=aiohttp.ClientTimeout(total=120)) as r:
                if r.status==200: 
                    text = await r.text()
                    return text if text and text.strip() else None
    except: pass
    return None


def clean_script(raw,lang="id"):
    if not raw: return ""
    text=re.sub(r'\*+','',raw); text=re.sub(r'#+','',text); text=re.sub(r'`+','',text)
    text=re.sub(r'\[?\s*SCENE\s*\d*\s*\]?','\n',text,flags=re.IGNORECASE)
    text=re.sub(r'\[.*?\]',' ',text); text=re.sub(r'\(.*?\)',' ',text)
    return re.sub(r'\s+',' ',text).strip()


def dedup(text):
    words=text.split()
    if not words: return text
    r=[words[0]]
    for w in words[1:]:
        if w.lower()!=r[-1].lower(): r.append(w)
    return " ".join(r)


# ─── FALLBACK SCRIPT GENERATOR ───
FALLBACK_SCRIPTS_ID = [
    "Tahukah kamu bahwa fenomena ini menyimpan rahasia besar yang belum terungkap selama ribuan tahun.",
    "Para ilmuwan terkejut menemukan fakta menakjubkan yang mengubah segala teori sebelumnya.",
    "Keajaiban alam ini membuktikan betapa luasnya misteri yang masih belum terkuak oleh manusia.",
    "Banyak rahasia tersembunyi di balik hal yang tampak biasa ini, menunggu untuk dijelajahi.",
    "Fenomena luar biasa ini telah mengubah cara pandang manusia tentang dunia selamanya.",
    "Penelitian terbaru menunjukkan kebenaran menakjubkan yang baru terungkap setelah bertahun-tahun.",
]

FALLBACK_SCRIPTS_EN = [
    "Did you know this phenomenon holds secrets that have remained hidden for thousands of years.",
    "Scientists were shocked to discover astonishing facts that changed all previous theories.",
    "This natural wonder proves how vast the mysteries are that still remain unexplored by humans.",
    "Many secrets lie hidden behind what seems ordinary, waiting to be explored.",
    "This extraordinary phenomenon has forever changed humanity's perspective on the world.",
    "Recent research reveals a stunning truth that has only just emerged after years of study.",
]


def generate_fallback_script(img_count, language="id"):
    """Generate fallback script when AI services fail."""
    fallbacks = FALLBACK_SCRIPTS_ID if language == "id" else FALLBACK_SCRIPTS_EN
    scenes = []
    for i in range(img_count):
        scenes.append(fallbacks[i % len(fallbacks)])
    return "\n".join([f"[SCENE]\n{s}" for s in scenes])


async def generate_script_ai(topic, duration, img_count, language="id"):
    if language=="en":
        prompt=(f"Write a fascinating short facts script about '{topic}' completely in English.\n"
                f"Generate exactly {img_count} brief scenes. Each scene: 1-2 short sentences.\n"
                f"Start each scene with '[SCENE]' on a new line.")
    else:
        prompt=(f"Tulis naskah pendek fakta menarik tentang '{topic}' dalam Bahasa Indonesia.\n"
                f"Berikan tepat {img_count} adegan pendek. Setiap adegan: 1-2 kalimat padat.\n"
                f"Format setiap adegan diawali '[SCENE]' di baris baru.")

    raw = None
    last_error = ""

    # Try Gemini
    try: 
        raw = await gemini_generate(prompt)
    except Exception as e:
        last_error = str(e)
        print(f"Gemini failed: {e}")

    # Try Pollinations if Gemini failed
    if not raw or not raw.strip():
        try: 
            raw = await pollinations_text(prompt)
        except Exception as e:
            last_error = str(e)
            print(f"Pollinations failed: {e}")

    # ─── CRITICAL FIX: Handle None/empty raw ───
    if not raw or not raw.strip():
        print(f"WARNING: All AI services failed ({last_error}). Using fallback script.")
        return generate_fallback_script(img_count, language)

    parts=[p.strip() for p in raw.split("[SCENE]") if p.strip()]
    scenes=[]
    for p in parts:
        c=clean_script(p,language); c=dedup(c)
        if c: scenes.append(c)
    if len(scenes)>img_count: scenes=scenes[:img_count]

    # If we got fewer scenes than needed, pad with fallbacks
    fallbacks = FALLBACK_SCRIPTS_ID if language == "id" else FALLBACK_SCRIPTS_EN
    while len(scenes) < img_count:
        scenes.append(fallbacks[len(scenes) % len(fallbacks)])

    return "\n".join([f"[SCENE]\n{s}" for s in scenes])


async def generate_image(topic, scene_text, seed, style="realistic"):
    # Prompt yang konsisten dalam style tapi berbeda konten per adegan
    style_desc = IMAGE_STYLE_MAP.get(style, IMAGE_STYLE_MAP["realistic"])
    p = f"{style_desc}. Scene illustration: {scene_text}. Context: {topic}. No text, no watermark, high quality, detailed composition."
    p = urllib.parse.quote(p[:700])
    url = f"https://image.pollinations.ai/prompt/{p}?width=1024&height=1024&nologo=true&seed={seed}&model=flux"
    async with aiohttp.ClientSession() as s:
        async with s.get(url,timeout=aiohttp.ClientTimeout(total=120)) as r:
            if r.status==200:
                img=Image.open(io.BytesIO(await r.read())).convert("RGB")
                if np.array(img).mean()<5: raise ValueError("Blank image")
                return img
    return None


async def generate_tts(text, voice, output_path):
    """Generate TTS using Piper (local) or Edge-TTS (cloud)"""

    # ─── EDGE-TTS (Microsoft Azure - Cloud) ───
    # Note: TTS lokal (Piper/MMS) tidak reliable untuk Bahasa Indonesia
    # Edge-TTS adalah solusi terbaik saat ini dengan banyak pilihan suara
    try:
        comm = Communicate(text, voice if voice else "id-ID-ArdiNeural")
        timing = []
        with open(output_path, "wb") as f:
            async for chunk in comm.stream():
                if chunk["type"] == "audio":
                    f.write(chunk["data"])
                elif chunk["type"] == "WordBoundary":
                    timing.append({
                        "word": chunk["text"],
                        "start": chunk["offset"] / 10000000,
                        "end": (chunk["offset"] + chunk["duration"]) / 10000000
                    })
        return timing
    except Exception as e:
        print(f"Edge-TTS error: {e}")
        # Create silent audio fallback
        os.system(f'ffmpeg -y -f lavfi -i anullsrc=r=44100:cl=mono -t 5 "{output_path}" 2>/dev/null')
        return []


def get_audio_duration(path):
    try: return MP3(path).info.length
    except: return 30


def job_update(job_id,**kwargs):
    with jobs_lock:
        if job_id not in jobs: jobs[job_id]={}
        jobs[job_id].update(kwargs)


def generate_full_video(job_id, data):
    try:
        topic=data.get("topic","")
        batch_index=data.get("batch_index",0)
        batch_total=data.get("batch_total",1)
        # Add variation to topic for batch generation
        if batch_total > 1 and batch_index > 0:
            variations = ["fakta menarik", "misteri", "sejarah", "penemuan", "fenomena", "rahasia", "keajaiban", "keunikan", "kebenaran", "dunia"]
            topic = f"{topic} - {variations[batch_index % len(variations)]}"
        duration=int(data.get("duration",DEFAULT_DURATION))
        ratio=data.get("ratio",DEFAULT_RATIO)
        voice=data.get("voice","id-ID-ArdiNeural")
        highlight=data.get("highlight_color","#FFD700")
        lang="id" if voice.startswith("id-ID") else "en"
        img_count=max(4,duration//5)

        # ─── PARAMETER BARU: MANUAL OVERRIDE ───
        image_style = data.get("image_style", "realistic")
        manual_theme = data.get("manual_theme", "auto")
        manual_sfx = data.get("manual_sfx", "auto")
        manual_cinematic = data.get("manual_cinematic", "auto")
        screen_shake = data.get("screen_shake", True)

        loop=asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        job_update(job_id,status="generating",progress=4,message="🎵 Menyiapkan Suara Sintetis...")
        ensure_sfx_cache()

        # Edge-TTS tidak perlu pre-download model (cloud-based)

        job_update(job_id,progress=14,message="🧠 Menulis naskah cerdas dengan AI...")
        script=loop.run_until_complete(generate_script_ai(topic,duration,img_count,lang))
        scene_texts=[p.strip() for p in script.split("[SCENE]") if p.strip()]

        # Outro removed as requested - no like/comment/subscribe call to action

        images=[]; scene_effects=[]
        for i,st in enumerate(scene_texts):
            job_update(job_id,progress=22+int((i/len(scene_texts))*38),
                       message=f"🖼️ Gambar {i+1}/{len(scene_texts)} [{image_style.upper()}] + AI Deteksi Tema...")
            try:
                # Generate gambar dengan style konsisten tapi konten spesifik per adegan
                img=loop.run_until_complete(generate_image(topic,st,int(time.time())+i*7,style=image_style))
            except Exception as e:
                print(f"Image gen error: {e}")
                img=None
            if img is None:
                arr=np.zeros((1024,1024,3),dtype=np.uint8)
                for y in range(1024):
                    arr[y,:,0]=int(20+(y/1024)*40); arr[y,:,1]=int(20+(y/1024)*30); arr[y,:,2]=int(30+(y/1024)*55)
                img=Image.fromarray(arr)
            images.append(img)

            # Analisis tema dengan override manual
            ana=analyze_dominant_theme(img, manual_theme=manual_theme)
            scene_effects.append(ana)

            icons={"fire":"🔥","forest":"🍃","water":"💧","snow":"❄️","magic":"✨",
                   "city":"🌆","dark":"🌑","gold":"✨","nature":"🌿","rain":"🌧","space":"🌌"}
            ic=icons.get(ana["theme"],"🎬")
            sfx_label={"fire":"api+asap","forest":"burung+angin","water":"ombak+percikan",
                       "snow":"badai","magic":"nada mistis","city":"lalu lintas",
                       "dark":"gemuruh+hati","gold":"koin+kilap","nature":"alam+serangga",
                       "rain":"hujan deras","space":"kekosongan"}.get(ana["theme"],"ambient")
            job_update(job_id,message=f"🖼️ Gambar {i+1} → {ic}{ana['theme'].upper()} [{image_style}] 🔊[{sfx_label}] ({ana['confidence']*100:.0f}%)")

        job_update(job_id,progress=65,message="🎙️ Mengisi Suara Narasi...")
        audio_path=f"static/audio/voice_{job_id}.mp3"
        fmt=[s.strip()+('' if s.strip().endswith(('.','!','?')) else '.') for s in scene_texts]
        tts_text="  ".join(fmt)
        words_timing=loop.run_until_complete(generate_tts(tts_text,voice,audio_path))

        # ─── FIX: Handle empty TTS timing ───
        if not words_timing:
            clean=clean_script(script); fw=[w.strip('.,!?') for w in clean.split() if w.strip()]
            ad=get_audio_duration(audio_path)
            # If audio file doesn't exist or is tiny, create a dummy duration
            if ad < 1 or not os.path.exists(audio_path):
                ad = duration
                # Create silent audio
                os.system(f'ffmpeg -y -f lavfi -i anullsrc=r=44100:cl=mono -t {duration} "{audio_path}" 2>/dev/null')
            wd=ad/max(len(fw),1)
            words_timing=[{"word":w,"start":i*wd,"end":(i+1)*wd} for i,w in enumerate(fw)]

        job_update(job_id,progress=80,message="🎬 Rendering Cinematic + Mixing Audio Ambient...")
        output_path=f"static/videos/video_{job_id}.mp4"
        actual_dur=get_audio_duration(audio_path)
        if actual_dur < 1: actual_dur = duration

        # Pass manual override ke render_video
        render_video(images,words_timing,audio_path,actual_dur,ratio,highlight,
                     output_path,scene_effects,job_id,
                     manual_theme=manual_theme, manual_sfx=manual_sfx, 
                     manual_cinematic=manual_cinematic,
                     screen_shake=screen_shake)

        tl=[]
        icons={"fire":"🔥","forest":"🍃","water":"💧","snow":"❄️","magic":"✨",
               "city":"🌆","dark":"🌑","gold":"✨","nature":"🌿","rain":"🌧","space":"🌌"}
        for e in scene_effects:
            t_=e['theme']; ic=icons.get(t_,'🎬')
            tl.append(f"{ic}{t_}({e['confidence']*100:.0f}%)")

        job_update(job_id,status="done",progress=100,
                   message=f"✅ Video siap! Style: {image_style.upper()} | 🎵 Suara: {', '.join(tl)}",
                   video_url="/"+output_path)

    except Exception as e:
        import traceback
        print(f"ERROR in generate_full_video: {e}")
        traceback.print_exc()
        job_update(job_id,status="error",progress=0,message=f"❌ Gagal: {str(e)}")


HTML_UI = """<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>🎬 AI Video Generator Pro</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:'Segoe UI',system-ui,sans-serif;background:linear-gradient(135deg,#07070f 0%,#0d0d24 60%,#12091a 100%);color:white;padding:20px;max-width:580px;margin:0 auto;min-height:100vh}
h1{text-align:center;font-size:26px;margin-bottom:4px;background:linear-gradient(90deg,#f59e0b,#fcd34d,#fb923c);-webkit-background-clip:text;-webkit-text-fill-color:transparent}
.sub{text-align:center;color:#64748b;font-size:13px;margin-bottom:22px}
.card{background:rgba(18,22,38,0.96);padding:20px;border-radius:14px;margin-bottom:14px;border:1px solid rgba(255,255,255,0.07);box-shadow:0 6px 28px rgba(0,0,0,0.45)}
.card h3{margin:0 0 12px;color:#f59e0b;font-size:14px;font-weight:700;letter-spacing:.5px}
label{font-size:13px;color:#94a3b8;font-weight:600;display:block;margin-bottom:6px}
textarea,select{width:100%;padding:12px 14px;border-radius:9px;border:1px solid rgba(255,255,255,0.09);background:#111827;color:white;font-size:14px;outline:none;transition:.2s}
textarea{height:78px;resize:none}
textarea:focus,select:focus{border-color:#f59e0b;box-shadow:0 0 0 2px rgba(245,158,11,.2)}
select option{background:#111827;color:white}
.color-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-top:8px}
.color-opt{height:46px;border-radius:9px;cursor:pointer;border:2px solid transparent;display:flex;align-items:center;justify-content:center;font-weight:bold;font-size:12px;transition:.2s}
.color-opt:hover{transform:scale(1.04)}
.color-opt.active{border-color:white;box-shadow:0 0 14px rgba(255,255,255,.55);transform:scale(1.06)}
.sfx-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:8px}
.sfx-item{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.08);border-radius:8px;padding:9px 8px;font-size:11px;text-align:center;color:#94a3b8}
.sfx-item span{display:block;font-size:18px;margin-bottom:3px}
#btn{width:100%;padding:15px;border:none;border-radius:11px;background:linear-gradient(135deg,#f59e0b,#d97706);color:#000;font-weight:800;font-size:17px;cursor:pointer;transition:.3s;margin-top:6px;box-shadow:0 4px 18px rgba(245,158,11,.35)}
#btn:hover:not(:disabled){transform:translateY(-2px);box-shadow:0 7px 22px rgba(245,158,11,.45)}
#btn:disabled{background:#1e293b;color:#475569;cursor:not-allowed;box-shadow:none;transform:none}
.progress-wrap{display:none;margin-top:14px}
.prog-bar{width:100%;height:7px;background:#1e293b;border-radius:4px;overflow:hidden}
.prog-fill{height:100%;background:linear-gradient(90deg,#f59e0b,#fb923c);border-radius:4px;transition:width .6s ease;width:0%}
#status{text-align:center;color:#f59e0b;margin-top:12px;font-size:14px;min-height:22px;line-height:1.5}
.log{background:rgba(5,10,22,.85);border:1px solid rgba(255,255,255,.06);border-radius:9px;padding:12px;margin-top:12px;font-size:11px;color:#64748b;font-family:monospace;max-height:130px;overflow-y:auto;display:none}
.log .th-fire{color:#ef4444;font-weight:700}
.log .th-forest{color:#22c55e;font-weight:700}
.log .th-water{color:#38bdf8;font-weight:700}
.log .th-snow{color:#e2e8f0;font-weight:700}
.log .th-magic{color:#c084fc;font-weight:700}
.log .th-city{color:#fbbf24;font-weight:700}
.log .th-dark{color:#94a3b8;font-weight:700}
.log .th-gold{color:#fcd34d;font-weight:700}
.log .th-nature{color:#86efac;font-weight:700}
.log .th-rain{color:#93c5fd;font-weight:700}
.log .th-space{color:#a78bfa;font-weight:700}
.log .conf{color:#f59e0b}
#videoWrap{display:none;margin-top:18px}
video{width:100%;border-radius:12px;box-shadow:0 8px 32px rgba(0,0,0,.6);border:1px solid rgba(255,255,255,.09)}
.btn-dl{display:block;width:100%;padding:13px;margin-top:12px;border-radius:11px;background:linear-gradient(135deg,#22c55e,#16a34a);color:white;font-weight:800;font-size:15px;text-align:center;text-decoration:none;cursor:pointer;box-shadow:0 4px 15px rgba(34,197,94,.3);transition:.3s}
.btn-dl:hover{transform:translateY(-2px);box-shadow:0 6px 20px rgba(34,197,94,.4)}
.badge-strip{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
.badge{padding:4px 10px;border-radius:20px;font-size:11px;background:rgba(245,158,11,.12);color:#f59e0b;border:1px solid rgba(245,158,11,.25)}
.manual-note{font-size:11px;color:#64748b;margin-top:4px;font-style:italic}
.manual-wrap{display:none;margin-top:10px;padding:10px;background:rgba(255,255,255,.03);border-radius:8px;border:1px solid rgba(255,255,255,.06)}
</style>
</head>
<body>
<h1>🎬 AI Video Generator Pro</h1>
<p class="sub">Suara Otomatis Realistis · Efek Visual Sinematik</p>

<div class="card">
  <label>📝 Topik Video</label>
  <textarea id="topic" placeholder="Contoh: Hutan Amazon, Letusan Gunung, Kehidupan Laut Dalam..."></textarea>
</div>

<div class="card">
  <h3>🎨 Style Gambar (Konsisten per Video)</h3>
  <label>Pilih style visual untuk semua adegan:</label>
  <select id="image_style">
    <option value="realistic">📷 Realistis (Foto 8K)</option>
    <option value="cartoon">🎨 Kartun / 2D Animasi</option>
    <option value="whiteboard">🖊️ Whiteboard Animation (Stick Figure)</option>
    <option value="sketch">✏️ Sketsa Pensil</option>
    <option value="oil_painting">🖼️ Lukisan Minyak</option>
    <option value="watercolor">💧 Cat Air</option>
    <option value="anime">🇯🇵 Anime / Manga</option>
    <option value="3d_render">🧊 3D Render / CGI</option>
    <option value="cyberpunk">🌃 Cyberpunk / Neon</option>
    <option value="vintage">📽️ Vintage / Retro Film</option>
    <option value="fantasy">🐉 Fantasi / Magical</option>
  </select>
  <p class="manual-note">Setiap adegan akan memiliki konten berbeda sesuai naskah, tetapi style visual tetap sama.</p>
</div>

<div class="card">
  <h3>🎭 Tema Visual & Partikel (Efek Layar)</h3>
  <label>Mode Deteksi:</label>
  <select id="theme_mode" onchange="toggleManual('theme')">
    <option value="auto">🤖 Auto (AI Deteksi dari Gambar)</option>
    <option value="manual">✋ Manual Pilih Sendiri</option>
  </select>
  <div id="theme_manual_wrap" class="manual-wrap" style="display:none;">
    <label>Pilih Tema Visual:</label>
    <select id="manual_theme">
      <option value="fire">🔥 Api</option>
      <option value="forest">🍃 Hutan</option>
      <option value="water">💧 Air</option>
      <option value="rain">🌧 Hujan</option>
      <option value="snow">❄️ Salju</option>
      <option value="nature">🌿 Alam</option>
      <option value="magic">✨ Magic</option>
      <option value="city">🌆 Kota</option>
      <option value="dark">🌑 Horor / Gelap</option>
      <option value="gold">💰 Emas / Koin</option>
      <option value="space">🌌 Luar Angkasa</option>
    </select>
  </div>
</div>

<div class="card">
  <h3>🔊 Suara Ambient (SFX)</h3>
  <label>Mode Suara:</label>
  <select id="sfx_mode" onchange="toggleManual('sfx')">
    <option value="auto">🤖 Auto (Ikuti Tema Visual)</option>
    <option value="manual">✋ Manual Pilih Sendiri</option>
  </select>
  <div id="sfx_manual_wrap" class="manual-wrap" style="display:none;">
    <label>Pilih Suara Ambient:</label>
    <select id="manual_sfx">
      <option value="fire">🔥 Api + Gemertak</option>
      <option value="forest">🍃 Burung + Angin</option>
      <option value="water">💧 Ombak + Percikan</option>
      <option value="rain">🌧 Hujan Deras + Petir</option>
      <option value="snow">❄️ Badai Salju</option>
      <option value="nature">🌿 Alam + Serangga</option>
      <option value="magic">✨ Nada Mistis</option>
      <option value="city">🌆 Klakson + Lalu Lintas</option>
      <option value="dark">🌑 Detak Jantung + Gemuruh</option>
      <option value="gold">💰 Koin + Kilap</option>
      <option value="space">🌌 Drone Kosmik</option>
    </select>
  </div>
</div>

<div class="card">
  <h3>🎬 Efek Cinematic (Color Grading)</h3>
  <label>Mode Efek:</label>
  <select id="cinematic_mode" onchange="toggleManual('cinematic')">
    <option value="auto">🤖 Auto (Sesuai Tema)</option>
    <option value="manual">✋ Manual Pilih Sendiri</option>
  </select>
  <div id="cinematic_manual_wrap" class="manual-wrap" style="display:none;">
    <label>Pilih Efek Cinematic:</label>
    <select id="manual_cinematic">
      <option value="dramatic">🎭 Dramatic (Kontras Tinggi)</option>
      <option value="warm">🌅 Warm (Hangat, Emas)</option>
      <option value="cool">❄️ Cool (Dingin, Biru)</option>
      <option value="noir">🕵️ Noir (Hitam Putih)</option>
      <option value="vintage">📼 Vintage (Retro, Grain)</option>
      <option value="cyberpunk">🌃 Cyberpunk (Neon, Ungu)</option>
      <option value="fantasy">🧚 Fantasy (Magical Glow)</option>
      <option value="none">⬜ None (Tanpa Efek)</option>
    </select>
  </div>
</div>

<div class="card">
  <h3>📳 Efek Layar Bergetar (Screen Shake)</h3>
  <label>Mode Getar:</label>
  <select id="screen_shake">
    <option value="true">✅ ON (Aktif untuk Fire & Dark)</option>
    <option value="false">❌ OFF (Mati)</option>
  </select>
  <p class="manual-note">Efek getar otomatis muncul pada tema Api dan Gelap.</p>
</div>

<div class="card">
  <h3>🎬 Jumlah Video (Batch Generate)</h3>
  <label>Pilih berapa video yang ingin dibuat:</label>
  <select id="batch_count">
    <option value="1">1 Video</option>
    <option value="3">3 Video</option>
    <option value="5">5 Video</option>
    <option value="10">10 Video</option>
  </select>
  <p class="manual-note">Video akan dibuat secara berurutan satu per satu.</p>
</div>

<div class="card">
  <label>⏱️ Durasi</label>
  <select id="duration">
    <option value="30">30 Detik (6 Adegan)</option>
    <option value="60">60 Detik (12 Adegan)</option>
    <option value="90">90 Detik (18 Adegan)</option>
    <option value="120">120 Detik (24 Adegan)</option>
  </select>
</div>

<div class="card">
  <label>📐 Format Video</label>
  <select id="ratio">
    <option value="9:16">Vertikal 9:16 — TikTok / Shorts / Reels</option>
    <option value="16:9">Horizontal 16:9 — YouTube Landscape</option>
  </select>
</div>

<div class="card">
  <h3>🎙️ Suara Narator</h3>
  <label>Pilih suara:</label>
  <select id="voice" onchange="onVoiceChange()">
    <optgroup label="🇮🇩 Suara Indonesia (Edge-TTS)">
      <option value="id-ID-ArdiNeural">🇮🇩 Ardi — Pria Indonesia</option>
      <option value="id-ID-GadisNeural">🇮🇩 Gadis — Wanita Indonesia</option>
      <option value="id-ID-ArdiNeural">🇮🇩 Ardi (Alternatif)</option>
    </optgroup>
    <optgroup label="🇺🇸 Suara English (Edge-TTS)">
      <option value="en-US-GuyNeural">🇺🇸 Guy — Male English (US)</option>
      <option value="en-US-JennyNeural">🇺🇸 Jenny — Female English (US)</option>
      <option value="en-GB-RyanNeural">🇬🇧 Ryan — Male English (UK)</option>
      <option value="en-GB-SoniaNeural">🇬🇧 Sonia — Female English (UK)</option>
      <option value="en-AU-NatashaNeural">🇦🇺 Natasha — Female English (AU)</option>
      <option value="en-CA-LiamNeural">🇨🇦 Liam — Male English (CA)</option>
      <option value="en-IN-NeerjaNeural">🇮🇳 Neerja — Female English (IN)</option>
    </optgroup>
    <optgroup label="🌏 Suara Asia Lainnya (Edge-TTS)">
      <option value="ja-JP-KeitaNeural">🇯🇵 Keita — Male Japanese</option>
      <option value="ja-JP-NanamiNeural">🇯🇵 Nanami — Female Japanese</option>
      <option value="ko-KR-InJoonNeural">🇰🇷 InJoon — Male Korean</option>
      <option value="ko-KR-SunHiNeural">🇰🇷 SunHi — Female Korean</option>
      <option value="zh-CN-YunxiNeural">🇨🇳 Yunxi — Male Chinese</option>
      <option value="zh-CN-XiaoxiaoNeural">🇨🇳 Xiaoxiao — Female Chinese</option>
    </optgroup>
  </select>

  <div style="margin-top:12px;display:flex;gap:8px;align-items:center;">
    <button id="testVoiceBtn" onclick="testVoice()" style="flex:1;padding:10px 14px;border:none;border-radius:8px;background:linear-gradient(135deg,#3b82f6,#2563eb);color:white;font-weight:700;font-size:13px;cursor:pointer;transition:.2s;box-shadow:0 2px 10px rgba(59,130,246,.3);">
      🔊 TEST SUARA
    </button>
  </div>

  <div id="voiceTestWrap" style="display:none;margin-top:10px;padding:10px;background:rgba(59,130,246,.08);border-radius:8px;border:1px solid rgba(59,130,246,.2);">
    <p id="voiceTestStatus" style="font-size:12px;color:#60a5fa;margin-bottom:8px;">⏳ Membuat sample suara...</p>
    <audio id="voiceTestAudio" controls style="width:100%;height:36px;" playsinline></audio>
  </div>

  <p class="manual-note" style="margin-top:8px;">
    💡 <strong>Edge-TTS</strong> = Suara online Microsoft Azure, kualitas tinggi, butuh koneksi internet.<br>
    💡 TTS lokal (Piper/MMS) untuk Bahasa Indonesia belum tersedia dengan kualitas baik.
  </p>
</div>

<div class="card">
  <label>🎨 Warna Highlight Kata</label>
  <div class="color-grid">
    <div class="color-opt active" data-color="#FFD700" style="background:#FFD700;color:#333">Emas</div>
    <div class="color-opt" data-color="#FF4444" style="background:#FF4444">Merah</div>
    <div class="color-opt" data-color="#00D4FF" style="background:#00D4FF;color:#333">Biru</div>
    <div class="color-opt" data-color="#00FF88" style="background:#00FF88;color:#333">Hijau</div>
    <div class="color-opt" data-color="#FF88FF" style="background:#FF88FF;color:#333">Pink</div>
    <div class="color-opt" data-color="#FF8800" style="background:#FF8800">Oranye</div>
    <div class="color-opt" data-color="#AAFFAA" style="background:#AAFFAA;color:#333">Mint</div>
    <div class="color-opt" data-color="#FFFFFF" style="background:#FFFFFF;color:#333">Putih</div>
  </div>
</div>

<button id="btn" onclick="proses()">🎬 GENERATE VIDEO SEKARANG</button>

<div class="progress-wrap" id="progressWrap">
  <div class="prog-bar"><div class="prog-fill" id="progFill"></div></div>
  <p id="status"></p>
  <div class="log" id="log"></div>
</div>

<div id="videoWrap">
  <video id="vp" controls playsinline></video>
  <a id="dlLink" href="#" download="ai_video_pro.mp4" class="btn-dl">📥 DOWNLOAD VIDEO</a>
</div>

<script>
let selColor="#FFD700";
document.querySelectorAll('.color-opt').forEach(o=>{
  o.onclick=()=>{
    document.querySelectorAll('.color-opt').forEach(x=>x.classList.remove('active'));
    o.classList.add('active'); selColor=o.dataset.color;
  };
});

function toggleManual(type){
  const mode=document.getElementById(type+'_mode').value;
  const wrap=document.getElementById(type+'_manual_wrap');
  if(wrap){
    wrap.style.display=mode==='manual'?'block':'none';
  }
}

// ─── VOICE TEST FUNCTION ───
let currentTestAudio = null;

function onVoiceChange(){
  // Hide test player when voice changes
  document.getElementById('voiceTestWrap').style.display='none';
  document.getElementById('voiceTestAudio').src='';
}

async function testVoice(){
  const voice = document.getElementById('voice').value;
  const btn = document.getElementById('testVoiceBtn');
  const wrap = document.getElementById('voiceTestWrap');
  const status = document.getElementById('voiceTestStatus');
  const audio = document.getElementById('voiceTestAudio');

  btn.disabled = true;
  btn.textContent = '⏳ Membuat sample...';
  wrap.style.display = 'block';
  status.textContent = '⏳ Sedang generate sample suara (5-15 detik)...';
  status.style.color = '#60a5fa';
  audio.src = '';

  try {
    const res = await fetch('/api/test_voice', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({voice: voice})
    });
    const data = await res.json();

    if(data.success){
      status.textContent = '✅ ' + data.message + ' Klik play untuk dengar!';
      status.style.color = '#22c55e';
      audio.src = data.audio_url;
      currentTestAudio = data.audio_url;
    } else {
      status.textContent = data.message;
      status.style.color = '#ef4444';
    }
  } catch(e) {
    status.textContent = '❌ Gagal: ' + e.message;
    status.style.color = '#ef4444';
  }

  btn.disabled = false;
  btn.textContent = '🔊 TEST SUARA';
}

const THEME_COLORS={
  fire:'th-fire',forest:'th-forest',water:'th-water',snow:'th-snow',
  magic:'th-magic',city:'th-city',dark:'th-dark',gold:'th-gold',
  nature:'th-nature',rain:'th-rain',space:'th-space'
};
const SFX_LABELS={
  fire:'🔥 api+asap',forest:'🍃 burung+angin+daun',water:'💧 ombak+percikan',
  snow:'❄️ badai salju',magic:'✨ nada mistis',city:'🌆 klakson+lalu lintas',
  dark:'🌑 detak jantung',gold:'💰 koin+kilap',nature:'🌿 alam+jangkrik',
  rain:'🌧 hujan deras',space:'🌌 drone kosmik'
};

async function proses(){
  const t=document.getElementById('topic').value.trim();
  if(!t){alert('Silakan isi topik terlebih dahulu!');return;}

  const batchCount = parseInt(document.getElementById('batch_count').value);
  if(batchCount > 1){
    const confirmBatch = confirm('Anda akan membuat '+batchCount+' video secara berurutan. Setiap video akan menggunakan topik yang sama. Lanjutkan?');
    if(!confirmBatch) return;
  }

  const themeMode=document.getElementById('theme_mode').value;
  const sfxMode=document.getElementById('sfx_mode').value;
  const cinematicMode=document.getElementById('cinematic_mode').value;

  const payload={
    topic:t,
    voice:document.getElementById('voice').value,
    highlight_color:selColor,
    duration:document.getElementById('duration').value,
    ratio:document.getElementById('ratio').value,
    image_style:document.getElementById('image_style').value,
    manual_theme: themeMode==='manual' ? document.getElementById('manual_theme').value : 'auto',
    manual_sfx: sfxMode==='manual' ? document.getElementById('manual_sfx').value : 'auto',
    manual_cinematic: cinematicMode==='manual' ? document.getElementById('manual_cinematic').value : 'auto',
    screen_shake: document.getElementById('screen_shake').value === 'true',
    batch_count: parseInt(document.getElementById('batch_count').value)
  };

  document.getElementById('btn').disabled=true;
  document.getElementById('videoWrap').style.display='none';
  document.getElementById('progressWrap').style.display='block';
  document.getElementById('progFill').style.width='0%';
  document.getElementById('log').style.display='none';
  document.getElementById('log').innerHTML='';
  document.getElementById('status').textContent='⏳ Memulai...';

  const batchJobs = [];

  for(let batchIdx = 0; batchIdx < batchCount; batchIdx++){
    const batchPayload = {...payload, batch_index: batchIdx, batch_total: batchCount};
    const res=await fetch('/api/generate_video',{
      method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify(batchPayload)
    });
    const j=await res.json();
    batchJobs.push({job_id: j.job_id, index: batchIdx});

    if(batchIdx < batchCount - 1){
      document.getElementById('status').textContent = '⏳ Video '+(batchIdx + 1)+'/'+batchCount+' sedang dibuat...';
    }
  }

  let currentJobIndex = 0;

  const iv=setInterval(async()=>{
    if(currentJobIndex >= batchJobs.length){
      clearInterval(iv);
      document.getElementById('btn').disabled=false;
      document.getElementById('status').textContent = '✅ Semua '+batchJobs.length+' video selesai!';
      return;
    }

    const currentJob = batchJobs[currentJobIndex];
    const r=await fetch('/api/status/'+currentJob.job_id);
    const s=await r.json();

    const batchInfo = batchCount > 1 ? '['+(currentJob.index + 1)+'/'+batchCount+'] ' : '';
    document.getElementById('status').textContent=batchInfo+(s.message||'')+(s.progress?' ('+s.progress+'%)':'');
    document.getElementById('progFill').style.width=(s.progress||0)+'%';

    if(s.message&&s.message.includes('Suara:')){
      const logEl=document.getElementById('log');
      logEl.style.display='block';
      const part=s.message.split('Suara:')[1]||'';
      const items=part.split(',').map(e=>{
        const m=e.trim().match(/([🔥🍃💧❄️✨🌆🌑💰🌿🌧🌌🎬]?)(\w+)\((\d+)%\)/);
        if(!m) return '<span>'+e.trim()+'</span>';
        const ic=m[1],th=m[2],conf=m[3];
        const cls=THEME_COLORS[th]||'';
        const sfx=SFX_LABELS[th]||th;
        return '<span class="'+cls+'">'+ic+th+'</span> <span class="conf">'+conf+'%</span> ['+sfx+']';
      });
      logEl.innerHTML='<strong style="color:#f59e0b">🎵 Efek+Suara per Adegan:</strong><br>'+items.join(' → ');
    }

    if(s.status==='done'){
      if(batchCount > 1 && currentJobIndex < batchJobs.length - 1){
        currentJobIndex++;
        document.getElementById('progFill').style.width='0%';
        document.getElementById('log').style.display='none';
        document.getElementById('log').innerHTML='';
      } else {
        clearInterval(iv);
        document.getElementById('btn').disabled=false;
        document.getElementById('vp').src=s.video_url;
        document.getElementById('dlLink').href=s.video_url;
        document.getElementById('videoWrap').style.display='block';
        if(batchCount > 1){
          document.getElementById('status').textContent = '✅ '+batchCount+' video berhasil dibuat!';
        }
      }
    }else if(s.status==='error'){
      clearInterval(iv);
      document.getElementById('btn').disabled=false;
      document.getElementById('status').style.color='#ef4444';
      alert(s.message);
    }
  },2000);
}
</script>
</body>
</html>"""


@app.route('/')
def index(): return render_template_string(HTML_UI)

@app.route('/api/generate_video', methods=['POST'])
def api_generate_video():
    data=request.json
    job_id=str(int(time.time()*1000))
    job_update(job_id,status="queued",progress=0,message="⏳ Mengantre...")
    threading.Thread(target=generate_full_video,args=(job_id,data),daemon=True).start()
    return jsonify({"job_id":job_id})

@app.route('/api/status/<job_id>')
def api_status(job_id):
    with jobs_lock: return jsonify(jobs.get(job_id,{}))

@app.route('/api/test_voice', methods=['POST'])
def api_test_voice():
    """Generate a short TTS sample for voice preview"""
    data = request.json
    voice = data.get('voice', 'id-ID-ArdiNeural')
    lang = 'id' if voice.startswith('id-') or voice.startswith('piper-id-') else 'en'
    sample_text = "Halo, ini adalah contoh suara yang akan digunakan untuk narasi video Anda." if lang == 'id' else "Hello, this is a sample of the voice that will be used for your video narration."

    job_id = 'test_' + str(int(time.time()*1000))
    output_path = f"static/audio/test_{job_id}.mp3"

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    try:
        words_timing = loop.run_until_complete(generate_tts(sample_text, voice, output_path))

        if os.path.exists(output_path) and os.path.getsize(output_path) > 1000:
            return jsonify({
                "success": True,
                "audio_url": "/" + output_path,
                "voice": voice,
                "message": "✅ Suara berhasil dibuat!"
            })
        else:
            return jsonify({
                "success": False,
                "message": "❌ Gagal membuat suara. Coba voice lain."
            })
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"❌ Error: {str(e)}"
        })

@app.route('/static/<path:filename>')
def serve_static(filename):
    return send_from_directory('static', filename)

if __name__=='__main__':
    for d in ["static/images","static/audio","static/videos","static/sfx"]:
        os.makedirs(d, exist_ok=True)
    app.run(host='0.0.0.0', port=7860, threaded=True)
