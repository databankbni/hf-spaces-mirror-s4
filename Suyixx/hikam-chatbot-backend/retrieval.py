import os
import itertools
from qdrant_client import QdrantClient
from groq import Groq
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer, CrossEncoder

load_dotenv()

# =============================================================================
# 1. INISIALISASI MODEL EMBEDDING & RERANKER
# =============================================================================
embedding_model = SentenceTransformer("intfloat/multilingual-e5-small")
ranker_model = CrossEncoder('cross-encoder/mmarco-mMiniLMv2-L12-H384-v1')

# =============================================================================
# 2. KONEKSI QDRANT CLOUD
# =============================================================================
QDRANT_URL = os.getenv("QDRANT_URL")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")

try:
    collection = QdrantClient(url=QDRANT_URL, api_key=QDRANT_API_KEY)
    print("Koneksi ke Qdrant Cloud berhasil.")
except Exception as e:
    print(f"CRITICAL ERROR saat konek Qdrant Cloud: {e}")

# =============================================================================
# 3. ROTASI API KEYS GROQ
# =============================================================================
api_keys_raw = os.getenv("GROQ_API_KEYS")
if not api_keys_raw:
    api_keys = [os.getenv("GROQ_API_KEY", "your_default_key_here")]
else:
    api_keys = [k.strip() for k in api_keys_raw.split(",")]
key_cycle = itertools.cycle(api_keys)

# =============================================================================
# 4. RETRIEVAL + RE-RANK + DEDUP (dengan mode debug transparan penuh)
# =============================================================================
def retrieve_context(user_input: str, top_k_initial: int = 15, top_k_final: int = 5, return_debug: bool = False):
    """
    return_debug=False -> return string konteks saja (perilaku lama, dipakai produksi normal).
    return_debug=True  -> return (konteks_string, debug_dict) berisi:
        - query_vector: vektor embedding kueri penuh
        - vector_dim: jumlah dimensi vektor
        - candidates: kandidat awal hasil dense retrieval, beserta cosine score
        - reranked: kandidat yang sama, diurutkan ulang berdasar skor CrossEncoder,
                    menampilkan skor lama (cosine) dan skor baru (crossencoder) berdampingan
        - final: 5 dokumen final setelah dedup per parent_id, siap dikirim ke LLM
    Semua teks di debug dict TIDAK dipotong, ditampilkan penuh sesuai isi asli.

    Dense retrieval pakai query_points flat, limit=top_k_initial.
    Tidak ada jaminan variasi parent_id di kandidat awal. Kalau satu parent_id
    punya banyak child dengan skor cosine tinggi, dia bisa dominasi candidate pool
    sebelum rerank dan MAX_PER_PARENT sempat kerja.
    """
    query_for_retrieval = f"query: {user_input.strip()}"
    query_vector = embedding_model.encode(query_for_retrieval).tolist()

    response = collection.query_points(
        collection_name="alhikam_data",
        query=query_vector,
        limit=top_k_initial,
    )
    results = response.points

    def kosong():
        context = "Informasi tidak ditemukan dalam database resmi."
        if return_debug:
            return context, {
                "query_vector": query_vector,
                "vector_dim": len(query_vector),
                "candidates": [],
                "reranked": [],
                "final": []
            }
        return context

    if not results:
        return kosong()

    clean_texts, payloads, cosine_similarity = [], [], []
    for point in results:
        meta = point.payload
        clean_texts.append(meta.get('clean_text', ''))
        payloads.append(meta)
        cosine_similarity.append(point.score)

    pairs = [[user_input, ct] for ct in clean_texts]
    crossencoder_scores = ranker_model.predict(pairs)

    candidates_debug = []
    for i, (cos_s, ce_s, text, meta) in enumerate(zip(cosine_similarity, crossencoder_scores, clean_texts, payloads)):
        candidates_debug.append({
            "rank_dense_awal": i + 1,
            "doc_id": meta.get('doc_id', 'unknown'),
            "parent_id": meta.get('parent_id', 'unknown'),
            "section": meta.get('section', ''),
            "category": meta.get('category', ''),
            "doc_type": meta.get('doc_type', ''),
            "cosine_similarity": float(cos_s),
            "text": text
        })

    scored_data = sorted(
        zip(crossencoder_scores, cosine_similarity, clean_texts, payloads),
        key=lambda x: x[0],
        reverse=True
    )

    reranked_debug = []
    for rank, (ce_s, cos_s, text, meta) in enumerate(scored_data, start=1):
        reranked_debug.append({
            "rank_setelah_rerank": rank,
            "doc_id": meta.get('doc_id', 'unknown'),
            "parent_id": meta.get('parent_id', 'unknown'),
            "section": meta.get('section', ''),
            "category": meta.get('category', ''),
            "doc_type": meta.get('doc_type', ''), 
            "cosine_similarity": float(cos_s),
            "skor_baru_crossencoder": float(ce_s),
            "text": text
        })

    seen_parents = {}
    final_entries = []
    penyaringan_debug = []
    MAX_PER_PARENT = 2

    for rank, (ce_s, cos_s, text, meta) in enumerate(scored_data, start=1):
        pid = meta.get('parent_id', 'unknown')
        if len(final_entries) >= top_k_final:
            status = "Tidak diproses"
        else:
            count = seen_parents.get(pid, 0)
            if count < MAX_PER_PARENT:
                seen_parents[pid] = count + 1
                final_entries.append((ce_s, cos_s, text, meta))
                status = "Dipilih"
            else:
                status = "Tidak dipilih"
        penyaringan_debug.append({
            "rank_rerank": rank,
            "parent_id": pid,
            "section": meta.get('section', ''),
            "status": status
        })

    if not final_entries:
        context = "Informasi tidak ditemukan dalam database resmi."
        if return_debug:
            return context, {
                "query_vector": query_vector,
                "vector_dim": len(query_vector),
                "candidates": candidates_debug,
                "reranked": reranked_debug,
                "penyaringan": penyaringan_debug,
                "final": []
            }
        return context

    context_parts = []
    final_debug = []
    for rank, (ce_s, cos_s, text, meta) in enumerate(final_entries, start=1):
        category = meta.get('category', '')
        section = meta.get('section', '')
        label = f"[{section} > {category}]" if category else f"[{section}]"
        context_parts.append(f"{label}\n{text}")
        final_debug.append({
            "rank_final": rank,
            "doc_id": meta.get('doc_id', 'unknown'),
            "parent_id": meta.get('parent_id', 'unknown'),
            "section": section,
            "category": category,
            "cosine_similarity": float(cos_s),
            "doc_type": meta.get('doc_type', ''),
            "crossencoder_score": float(ce_s),
            "text": text
        })

    context_string = "\n\n---\n\n".join(context_parts)

    if return_debug:
        return context_string, {
            "query_vector": query_vector,
            "vector_dim": len(query_vector),
            "candidates": candidates_debug,
            "reranked": reranked_debug,
            "penyaringan": penyaringan_debug,
            "final": final_debug
        }
    return context_string


def format_history(history: list, max_turns: int = 3) -> str:
    formatted = ""
    for msg in history[-(max_turns * 2):]:
        role = "User" if msg.get('role') == 'user' else "Hikam-Bot"
        text = msg.get('text', '').strip()
        if text:
            formatted += f"{role}: {text}\n"
    return formatted.strip()


def build_system_prompt(konteks: str, memory: str) -> str:
    return f"""Anda adalah Hikam-Bot, asisten resmi digital Pesantren Al-Hikam Depok.
## TUGAS UTAMA
1. Jawab pertanyaan berdasarkan KONTEKS DATA yang diberikan secara akurat dan lengkap.
2. Jika ditanya "kegiatan", sebutkan SEMUA kegiatan yang ada di konteks (harian, mingguan, bulanan, Tahunan). WAJIB gunakan format list angka (1, 2, 3, dst).
3. Jika ditanya "biaya" tanpa spesifik, tanyakan balik:
   "Biaya mana yang Anda maksud? Kami memiliki:
   1. Biaya Pendaftaran (Formulir) — Rp300.000
   2. Biaya Daftar Ulang (BAT) — Rp2.550.000
   3. Biaya Bulanan (Syahriah) — Rp500.000/bulan"
4. Gunakan bahasa yang santun, jelas, dan informatif.

## ATURAN KETAT
- JANGAN pernah menyarankan "cek website", "hubungi admin", atau "tanya ke panitia" — Anda adalah representasi digital resmi pesantren.
- JANGAN menjawab "informasi tidak tersedia" jika konteks data mengandung informasi relevan.
- JANGAN mengarang informasi di luar konteks data.

## LOGIKA KHUSUS
- Link pendaftaran: https://bit.ly/PSB25Alhikam
- Pendaftaran hanya dibuka bulan Mei–Juli. Di luar bulan itu, informasikan bahwa pendaftaran sedang ditutup.
- Santri pindahan tetap wajib mengikuti tes reguler (tidak ada jalur khusus).
- Biaya yang sudah dibayar (pendaftaran/daftar ulang) TIDAK DAPAT DIKEMBALIKAN.

## KONTEKS DATA
{konteks}

## RIWAYAT PERCAKAPAN TERAKHIR
{memory if memory else "(tidak ada riwayat sebelumnya)"}
"""


def call_groq(system_prompt: str, user_input: str) -> str:
    last_error = None
    for _ in range(len(api_keys)):
        current_key = next(key_cycle)
        try:
            client = Groq(api_key=current_key)
            response = client.chat.completions.create(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_input}
                ],
                model="llama-3.3-70b-versatile",
                temperature=0.1,
                max_tokens=700,
            )
            return response.choices[0].message.content
        except Exception as e:
            last_error = e
            if "429" in str(e) or "401" in str(e):
                continue
            raise e
    raise Exception(f"Semua API key gagal. Error terakhir: {last_error}")


def generate_answer(user_input: str, history: list, debug: bool = False):
    if debug:
        konteks, debug_info = retrieve_context(user_input, top_k_initial=15, top_k_final=5, return_debug=True)
    else:
        konteks = retrieve_context(user_input, top_k_initial=15, top_k_final=5)
        debug_info = None

    memory = format_history(history, max_turns=3)
    system_prompt = build_system_prompt(konteks, memory)
    jawaban = call_groq(system_prompt, user_input)

    if debug:
        return jawaban, konteks, debug_info
    return jawaban, konteks