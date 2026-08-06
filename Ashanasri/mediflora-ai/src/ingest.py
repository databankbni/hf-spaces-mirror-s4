import os
import fitz  # PyMuPDF
import numpy as np
import faiss
import pickle
from dotenv import load_dotenv
from openai import OpenAI

# Load API Key
load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

PDF_FOLDER = "../data"
VECTOR_STORE_FOLDER = "vector_store"

os.makedirs(VECTOR_STORE_FOLDER, exist_ok=True)

def extract_text_from_pdfs(folder=PDF_FOLDER):
    all_text = []
    for fname in os.listdir(folder):
        if fname.endswith(".pdf"):
            path = os.path.join(folder, fname)
            print(f"🔍 Reading: {fname}")
            doc = fitz.open(path)
            text = ""
            for page in doc:
                text += page.get_text()
            all_text.append(text)
    return all_text

def chunk_text(text, size=512):
    return [text[i:i+size] for i in range(0, len(text), size)]

def create_vector_store(texts):
    chunks = []
    for text in texts:
        chunks.extend(chunk_text(text))

    print(f"📄 Total chunks: {len(chunks)}")

    vectors = []
    for chunk in chunks:
        response = client.embeddings.create(
            input=chunk,
            model="text-embedding-ada-002"
        )
        embedding = response.data[0].embedding
        vectors.append(embedding)

    vectors = np.array(vectors).astype("float32")
    index = faiss.IndexFlatL2(len(vectors[0]))
    index.add(vectors)

    # Save the index and chunks
    faiss.write_index(index, os.path.join(VECTOR_STORE_FOLDER, "greencure.index"))
    with open(os.path.join(VECTOR_STORE_FOLDER, "chunks.pkl"), "wb") as f:
        pickle.dump(chunks, f)

    print("✅ Vector store saved to 'vector_store/'")

if __name__ == "__main__":
    print("🚀 Starting ingestion process...")
    texts = extract_text_from_pdfs()
    create_vector_store(texts)
    print("🎉 Ingestion complete.")
