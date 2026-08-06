"""
Skrip ingestion untuk basis pengetahuan RAG Pesantren Al-Hikam Depok.

Proses yang dilakukan:
1. Membaca data terstruktur dari data/data.json
2. Membentuk representasi teks enriched untuk setiap node parent dan child
3. Menghasilkan vector embedding menggunakan model multilingual-e5-small
4. Melakukan upsert idempoten ke collection Qdrant Cloud

Idempoten berarti operasi ini dapat dijalankan berulang kali dengan hasil
akhir yang konsisten. ID setiap point dihasilkan secara deterministik dari
identitas sumber data (parent_id dan index child), bukan dari posisi dalam
iterasi. Dengan demikian, eksekusi ulang terhadap data yang sama akan
memperbarui point yang sama, bukan menciptakan duplikat.
"""

import json
import os
import uuid
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct, PayloadSchemaType
from sentence_transformers import SentenceTransformer
from dotenv import load_dotenv

load_dotenv()

DATA_FILE = "data/data.json"
MODEL_PATH = "intfloat/multilingual-e5-small"
COLLECTION_NAME = "alhikam_data"
VECTOR_SIZE = 384
BATCH_SIZE = 100

# Namespace UUID tetap, digunakan sebagai basis uuid5.
# Nilai ini harus konstan sepanjang siklus hidup sistem, agar hasil
# id_from_string selalu identik untuk string_id yang sama di setiap
# eksekusi skrip ini.
ID_NAMESPACE = uuid.UUID("6ba7b810-9dad-11d1-80b4-00c04fd430c8")


def build_enriched_text(section_name: str, parent_text: str, child_text: str, keywords: list) -> str:
    """Membentuk representasi teks untuk node child, digabung dengan konteks parent."""
    keyword_str = ", ".join(keywords) if keywords else ""
    parts = [f"passage: {section_name}."]
    if parent_text:
        parts.append(f"Konteks: {parent_text}")
    parts.append(child_text)
    if keyword_str:
        parts.append(f"Kata kunci terkait: {keyword_str}")
    return " ".join(parts).strip()


def build_summary_text(section_name: str, parent_text: str, keywords: list) -> str:
    """Membentuk representasi teks ringkasan untuk node parent."""
    keyword_str = ", ".join(keywords) if keywords else ""
    text = f"passage: Ringkasan {section_name}. {parent_text}"
    if keyword_str:
        text += f" Topik ini berkaitan dengan: {keyword_str}"
    return text.strip()


def id_from_string(string_id: str) -> str:
    """
    Menghasilkan UUID deterministik dari string_id menggunakan uuid5.

    Qdrant mewajibkan point ID berupa UUID atau integer. Fungsi ini
    memetakan identifier internal (misal id_123_0) menjadi UUID yang
    konsisten pada setiap pemanggilan, sehingga upsert bersifat idempoten.
    """
    return str(uuid.uuid5(ID_NAMESPACE, string_id))


def ensure_collection(client: QdrantClient) -> None:
    """Membuat collection Qdrant jika belum tersedia, sekaligus payload index untuk strategi parent-child.

    Index pada parent_id wajib ada agar group_by/filter berbasis parent berjalan cepat.
    Index pada doc_type memisahkan pencarian antara ringkasan parent dan detail child.
    """
    if client.collection_exists(COLLECTION_NAME):
        return
    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
    )
    client.create_payload_index(
        collection_name=COLLECTION_NAME,
        field_name="parent_id",
        field_schema=PayloadSchemaType.KEYWORD,
    )
    client.create_payload_index(
        collection_name=COLLECTION_NAME,
        field_name="doc_type",
        field_schema=PayloadSchemaType.KEYWORD,
    )


def load_source_data(path: str) -> list:
    """Membaca dan memvalidasi keberadaan file sumber data."""
    if not os.path.exists(path):
        raise FileNotFoundError(f"File sumber data tidak ditemukan: {path}")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def build_documents(raw_json: list) -> tuple:
    """
    Mengubah struktur data mentah menjadi tiga list paralel:
    documents (teks untuk embedding), metadatas (payload Qdrant),
    dan string_ids (identifier sumber sebelum dikonversi ke UUID).
    """
    documents, metadatas, string_ids = [], [], []
    seen_ids = set()

    for section_item in raw_json:
        s_name = str(section_item.get("section", "UMUM")).strip().upper()
        data_list = section_item.get("data", [])

        for item in data_list:
            p_id_raw = str(item.get("parent_id") or "no_id")
            p_section_name = str(item.get("section_name", "")).strip()
            p_text = (item.get("parent_text") or "").strip()

            p_meta = item.get("metadata", {})
            p_keywords = p_meta.get("keywords", [])
            p_has_multi = p_meta.get("has_multiple_locations", False)
            keywords_list = p_keywords if isinstance(p_keywords, list) else []
            keywords_str = ", ".join(keywords_list)

            children = item.get("children", [])

            if p_text and len(children) >= 1:
                summary_id = f"summary_{p_id_raw}"
                if summary_id not in seen_ids:
                    seen_ids.add(summary_id)
                    summary_doc = build_summary_text(p_section_name, p_text, keywords_list)
                    documents.append(summary_doc)
                    string_ids.append(summary_id)
                    metadatas.append({
                        "doc_id": summary_id,
                        "parent_id": p_id_raw,
                        "section": s_name,
                        "category": p_section_name,
                        "doc_type": "parent_sum",
                        "has_multiple_locations": str(p_has_multi),
                        "city": "",
                        "keywords": keywords_str,
                        "clean_text": summary_doc,
                    })

            for idx, child in enumerate(children):
                c_text = child.get("text", "").strip()
                if not c_text:
                    continue

                c_id = str(child.get("child_id") or f"id_{p_id_raw}_{idx}")
                if c_id in seen_ids:
                    c_id = f"{c_id}_dup{idx}"
                seen_ids.add(c_id)

                c_meta = child.get("metadata", {})
                c_city = c_meta.get("city", "")

                enriched_doc = build_enriched_text(p_section_name, p_text, c_text, keywords_list)

                documents.append(enriched_doc)
                string_ids.append(c_id)
                metadatas.append({
                    "doc_id": c_id,
                    "parent_id": p_id_raw,
                    "section": s_name,
                    "category": p_section_name,
                    "doc_type": "child",
                    "has_multiple_locations": str(p_has_multi),
                    "city": c_city,
                    "keywords": keywords_str,
                    "clean_text": c_text,
                    "parent_text": p_text,
                })

    return documents, metadatas, string_ids


def upsert_documents(client: QdrantClient, documents: list, metadatas: list, string_ids: list, model: SentenceTransformer) -> int:
    """Menghasilkan embedding dan melakukan upsert batch ke Qdrant. Mengembalikan jumlah point yang diproses."""
    embeddings = model.encode(documents, show_progress_bar=True)

    points = [
        PointStruct(id=id_from_string(sid), vector=vector.tolist(), payload=meta)
        for vector, meta, sid in zip(embeddings, metadatas, string_ids)
    ]

    for i in range(0, len(points), BATCH_SIZE):
        client.upsert(collection_name=COLLECTION_NAME, points=points[i:i + BATCH_SIZE])

    return len(points)


def run_ingest() -> None:
    qdrant_url = os.getenv("QDRANT_URL")
    qdrant_api_key = os.getenv("QDRANT_API_KEY")

    if not qdrant_url or not qdrant_api_key:
        raise RuntimeError("QDRANT_URL dan QDRANT_API_KEY wajib diset sebagai environment variable.")

    client = QdrantClient(url=qdrant_url, api_key=qdrant_api_key)
    ensure_collection(client)

    print(f"Memuat model embedding: {MODEL_PATH}")
    model = SentenceTransformer(MODEL_PATH)

    raw_json = load_source_data(DATA_FILE)
    documents, metadatas, string_ids = build_documents(raw_json)

    if not documents:
        raise RuntimeError("Tidak ada dokumen valid yang dapat diproses dari sumber data.")

    print(f"Total dokumen yang akan diproses: {len(documents)}")
    total = upsert_documents(client, documents, metadatas, string_ids, model)
    print(f"Ingestion selesai. {total} dokumen berhasil di-upsert ke collection '{COLLECTION_NAME}'.")


if __name__ == "__main__":
    run_ingest()