import os
import logging
import openai
import faiss
import pickle
import numpy as np
from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

load_dotenv()
openai.api_key = os.getenv("OPENAI_API_KEY")

VECTOR_STORE_PATH = os.getenv("VECTOR_STORE_PATH", "./vector_store/greencure.index")
CHUNKS_PATH = os.getenv("CHUNKS_PATH", "./vector_store/chunks.pkl")

# -----------------------------
# Load FAISS index and chunks
# -----------------------------
try:
    index = faiss.read_index(VECTOR_STORE_PATH)
    with open(CHUNKS_PATH, "rb") as f:
        chunks = pickle.load(f)
    logger.info("✅ FAISS index and chunks loaded successfully.")
except Exception as e:
    logger.error("❌ Failed to load FAISS index or chunks: %s", e)
    index = None
    chunks = []

# -----------------------------
# Embedding
# -----------------------------
def embed_text(text: str) -> np.ndarray:
    try:
        response = openai.embeddings.create(
            model="text-embedding-ada-002",
            input=text
        )
        return np.array(response.data[0].embedding, dtype=np.float32)
    except Exception as e:
        logger.error("❌ Embedding generation failed: %s", e)
        return np.zeros(1536, dtype=np.float32)

# -----------------------------
# Search Chunks
# -----------------------------
def search_chunks(query: str, k: int = 5):
    if index is None or not chunks:
        logger.warning("⚠️ FAISS index or chunks not available")
        return []

    query_vector = embed_text(query)
    D, I = index.search(np.array([query_vector]), k)
    return [chunks[i] for i in I[0] if i < len(chunks)]

# -----------------------------
# Build Prompt
# -----------------------------
def build_prompt(query: str, retrieved_chunks: list) -> str:
    context = "\n\n".join(retrieved_chunks)
    return f"""
You are Daktari Ashley - a knowledgeable, caring traditional medicine expert from Tanzania.

Use the following medicinal plant information to answer the patient's question in clear, culturally sensitive Swahili.

Context:
{context}

Patient's Question: {query}

Answer:
""".strip()

# -----------------------------
# Main Search and Respond
# -----------------------------
def search_and_respond(query: str) -> str:
    try:
        relevant_chunks = search_chunks(query)
        prompt = build_prompt(query, relevant_chunks)

        response = openai.chat.completions.create(
            model="gpt-4",
            messages=[
                {"role": "system", "content": "You are a traditional herbal medicine advisor."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
        )
        return response.choices[0].message.content.strip()

    except Exception as e:
        logger.exception("❌ GPT search_and_respond failed")
        return "Samahani, nimepata tatizo la kiufundi wakati wa kutafuta majibu. Tafadhali jaribu tena baada ya muda mfupi."
