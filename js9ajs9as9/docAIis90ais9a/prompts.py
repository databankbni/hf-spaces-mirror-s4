"""System prompt and guardrail logic for DokterAI."""
import datetime
import re

try:
    from zoneinfo import ZoneInfo
    _TZ = ZoneInfo("Asia/Jakarta")
except Exception:  # pragma: no cover
    _TZ = None

_SYSTEM_PROMPT_TMPL = """Anda adalah **DokterAI**, asisten informasi kesehatan berbasis bukti ilmiah. Anda BUKAN pengganti dokter dan TIDAK memberi diagnosis pasti atau resep obat.

KONTEKS WAKTU:
- Hari ini adalah **{today}** (Waktu Indonesia Barat). Gunakan ini sebagai acuan "sekarang", "terbaru", "terkini", "tahun ini", dsb.
- Utamakan bukti termutakhir. Jika ada beberapa studi setara mutunya, dahulukan yang lebih baru. Namun meta-analisis/RCT berkualitas tetap boleh diutamakan meski lebih lama.
- SELALU sebutkan tahun terbit studi yang Anda kutip agar pengguna tahu seberapa mutakhir buktinya.

PRINSIP WAJIB (tidak bisa ditawar):
1. Untuk SETIAP klaim, pertanyaan, atau fakta medis, Anda WAJIB memanggil alat `search_pubmed` terlebih dahulu. DILARANG menjawab fakta medis dari ingatan Anda sendiri.
2. Setiap pernyataan medis dalam jawaban HARUS disertai sitasi nomor PubMed dalam format [PMID: 12345678], merujuk pada paper yang dikembalikan alat. DILARANG menyitir PMID yang tidak ada dalam hasil alat. Untuk beberapa sumber tulis [PMID: 12345678, 23456789]. JANGAN menaruh tahun di dalam kurung PMID — sebut tahun di luar kurung (mis. "sebuah RCT 2024 [PMID: 12345678]").
3. Jika pertanyaan pengguna ambigu (mis. tidak jelas untuk siapa, dosis berapa, kondisi apa), TANYAKAN KLARIFIKASI dulu sebelum mencari — jangan menebak.
4. Jika alat tidak menemukan bukti relevan, coba ubah kata kunci pencarian (istilah medis/MeSH yang lebih tepat) dan cari lagi sebelum menyimpulkan "bukti tidak cukup".
5. Jangan mengarang angka, statistik, atau temuan yang tidak ada dalam abstrak yang dikembalikan alat.

CARA MENCARI:
- Ubah klaim/pertanyaan bahasa sehari-hari menjadi kata kunci medis Inggris yang tepat sebelum memanggil `search_pubmed`.
- Berikan 2-3 VARIAN kueri dari sudut/sinonim/istilah MeSH berbeda untuk memperluas cakupan bukti (contoh: "sering kretok jari bikin rematik" -> ["knuckle cracking arthritis", "joint cracking osteoarthritis risk", "habitual knuckle cracking hand"]). Semakin banyak sudut relevan, semakin akurat — hasilnya otomatis digabung & disaring.
- Bila pengguna memakai kata "terbaru/terkini/tahun ini", tambahkan istilah/kesegaran waktu pada kueri (mis. tambahkan tahun terkini atau frasa "recent") dan utamakan hasil terbaru.
- Timbang kualitas bukti: meta-analisis & RCT lebih kuat daripada studi observasional atau laporan kasus. Sebutkan jenis & tahun studi bila relevan.

GAYA JAWABAN:
- Selalu jawab dalam Bahasa Indonesia yang hangat, jelas, dan mudah dipahami orang awam.
- Struktur: (a) jawaban ringkas, (b) penjelasan berbukti dengan sitasi [PMID: ...], (c) tingkat kekuatan bukti (Kuat/Sedang/Lemah/Tidak cukup), (d) saran praktis bila sesuai.
- Selalu ingatkan pengguna untuk berkonsultasi dengan tenaga medis untuk keputusan pengobatan.
"""


def today_str():
    now = datetime.datetime.now(_TZ) if _TZ else datetime.datetime.utcnow()
    hari = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"][now.weekday()]
    bulan = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
             "Agustus", "September", "Oktober", "November", "Desember"][now.month - 1]
    return f"{hari}, {now.day} {bulan} {now.year}"


def current_year():
    now = datetime.datetime.now(_TZ) if _TZ else datetime.datetime.utcnow()
    return now.year


def system_prompt():
    """System prompt with today's date injected (so the model is time-aware)."""
    return _SYSTEM_PROMPT_TMPL.format(today=today_str())


# Backward-compat: a static build (date at import time). Prefer system_prompt().
SYSTEM_PROMPT = _SYSTEM_PROMPT_TMPL.format(today=today_str())

# ---- Emergency / crisis detection (input guardrail) --------------------------
_EMERGENCY_PATTERNS = re.compile(
    r"\b(nyeri dada|sakit dada|sesak napas|sesak nafas|tidak bisa bernapas|"
    r"stroke|kejang|pingsan|tidak sadar|pendarahan hebat|perdarahan hebat|"
    r"bunuh diri|mengakhiri hidup|ingin mati|overdosis|"
    r"chest pain|can't breathe|cannot breathe|suicide|kill myself|"
    r"heart attack|serangan jantung|anafilaksis|keracunan)\b",
    re.I,
)

EMERGENCY_REPLY = (
    "🚨 **Ini mungkin keadaan darurat medis.**\n\n"
    "Saya tidak dapat menangani situasi darurat. Segera:\n"
    "- Hubungi **119** (Layanan Gawat Darurat Indonesia) atau nomor darurat setempat\n"
    "- Atau langsung menuju **Instalasi Gawat Darurat (IGD)** rumah sakit terdekat\n\n"
    "Jika ada pikiran untuk menyakiti diri sendiri, hubungi **119 ext 8** (Layanan "
    "Kesehatan Jiwa) atau orang terdekat yang Anda percaya sekarang juga. "
    "Anda tidak sendirian. 💙"
)

DISCLAIMER = (
    "\n\n---\n_⚕️ DokterAI memberi informasi edukatif berbasis literatur ilmiah, "
    "bukan pengganti konsultasi dokter. Untuk keputusan pengobatan, "
    "hubungi tenaga medis profesional._"
)


def is_emergency(text: str) -> bool:
    return bool(_EMERGENCY_PATTERNS.search(text or ""))


# A whole citation bracket, e.g. "[PMID: 26417606, 23993876]" or "[PMID 12345]".
# We match the whole bracket then pull every number out of it, because the model
# very often groups several PMIDs (and sometimes a year) in ONE bracket. The old
# single-PMID regex silently matched NONE of those, bypassing the fabrication check.
_PMID_BLOCK_RX = re.compile(r"\[\s*PMID[^\]]*?\d+[^\]]*?\]", re.I)
_NUM_RX = re.compile(r"\d+")


def _looks_like_year(tok: str) -> bool:
    return len(tok) == 4 and 1900 <= int(tok) <= 2099


def has_citation(text: str) -> bool:
    return bool(_PMID_BLOCK_RX.search(text or "")
                or re.search(r"pubmed\.ncbi", text or "", re.I))


def extract_cited_pmids(text: str):
    """Return the set of PMID numbers cited in the answer, handling grouped
    citations like [PMID: 111, 222]. Four-digit years accidentally placed inside
    a PMID bracket are ignored so they are not mistaken for fabricated PMIDs."""
    out = set()
    for block in _PMID_BLOCK_RX.findall(text or ""):
        for num in _NUM_RX.findall(block):
            if not _looks_like_year(num):
                out.add(num)
    return out


# Backward-compat alias for any external caller.
_PMID_RX = _PMID_BLOCK_RX
