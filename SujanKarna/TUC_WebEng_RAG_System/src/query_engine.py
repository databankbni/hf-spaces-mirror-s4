import os
import pickle
import chromadb
from huggingface_hub import hf_hub_download
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction
from src.config import RUNNING_IN_HF, EMBEDDING_MODEL_NAME, COLLECTION_NAME, CHROMA_DIR
from huggingface_hub import login
from typing import List
from src.config import (
    HF_TOKEN,
    COLLECTION_NAME,
    EMBEDDING_MODEL_NAME,
    N_RESULTS,
)


from src.vectorstore import query_collection
from src.llm_engine import generate_answer


# Log in to Hugging Face Hub
def login_to_hf():
    if HF_TOKEN:
        login(HF_TOKEN)
    else:
        raise ValueError("HF_TOKEN is not set in the environment variables.")
    


def load_collection():
    if RUNNING_IN_HF:
        # Load from Space persistent storage bucket
        bucket_path = "/data/vectorstore.pkl"

        if not os.path.exists(bucket_path):
            raise FileNotFoundError(f"vectorstore.pkl not found at {bucket_path}")

        with open(bucket_path, "rb") as f:
            data = pickle.load(f)

        # Rebuild in-memory Chroma collection
        embedding_fn = SentenceTransformerEmbeddingFunction(
            model_name=EMBEDDING_MODEL_NAME
        )

        client = chromadb.Client()  # in-memory
        collection = client.create_collection(
            name=COLLECTION_NAME,
            embedding_function=embedding_fn
        )

        collection.add(
            embeddings=data["embeddings"],
            documents=data["documents"],
            metadatas=data["metadatas"],
            ids=data["ids"]
        )

        return collection

    else:
        # Local mode: load persistent Chroma DB
        client = chromadb.PersistentClient(path=CHROMA_DIR)
        return client.get_collection(COLLECTION_NAME)

def answer_query(collection, query: str, n_results: int = N_RESULTS) -> List[str]:
    retrieved_docs = query_collection(collection, query, n_results)
    return retrieved_docs



def answer_with_rag(collection, query: str, n_results: int = N_RESULTS):
    docs = answer_query(collection, query, n_results)

    if not docs:
        return "No relevant documents found.\nKeine relevanten Dokumente gefunden.", []

    answer = generate_answer(query, docs)
    return answer, docs
