import json
import os
from pathlib import Path

import numpy as np
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from google import genai
from pydantic import BaseModel
from sklearn.metrics.pairwise import cosine_similarity

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
    "https://www.laukumudrosiba.lv",
    "https://laukumudrosiba.lv",
],
    allow_methods=["*"],
    allow_headers=["*"],
)

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise RuntimeError("GEMINI_API_KEY is required to start the RAG backend.")

client = genai.Client(api_key=api_key)
vector_db_path = Path(__file__).with_name("vector_db.json")
if not vector_db_path.exists():
    raise RuntimeError("vector_db.json not found. Run ingest.py first.")

with vector_db_path.open("r", encoding="utf-8") as file:
    db = json.load(file)

if not db:
    raise RuntimeError("vector_db.json is empty. Run ingest.py to build embeddings.")

db_texts = [item["text"] for item in db]
db_vectors = np.array([item["vector"] for item in db])


class ChatRequest(BaseModel):
    message: str

@app.get("/")
def root():
    return {"status": "ok", "service": "laukumudrosiba RAG backend"}
@app.post("/chat")
def chat_with_website(req: ChatRequest):
    user_embed_result = client.models.embed_content(
        model="gemini-embedding-001",
        contents=req.message,
    )
    user_vector = np.array([user_embed_result.embeddings[0].values])

    similarities = cosine_similarity(user_vector, db_vectors)[0]
    top_indices = similarities.argsort()[-4:][::-1]
    retrieved_context = "\n".join([db_texts[index] for index in top_indices])

    prompt = f"""
You are a helpful customer support bot for our website.
Answer the user's question USING ONLY the following context from our site.
If the answer cannot be found in the context, reply exactly with: "I don't have information on that."
Do not invent or assume any information.

Context:
{retrieved_context}

User Question: {req.message}
""".strip()

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
    )

    return {"answer": response.text}
