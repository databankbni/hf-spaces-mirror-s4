import pickle
import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction
from src.config import CHROMA_DIR

def export_chroma(collection_name: str):
    client = chromadb.PersistentClient(path=CHROMA_DIR)
    collection = client.get_collection(collection_name)

    data = collection.get(include=["embeddings", "documents", "metadatas"])

    with open("vectorstore.pkl", "wb") as f:
        pickle.dump(data, f)

    print("Exported to vectorstore.pkl")

if __name__ == "__main__":
    export_chroma("german_pdf_chunks")
