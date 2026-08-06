import json
import os
import numpy as np
import gradio as gr
from sentence_transformers import SentenceTransformer, util
from fastapi.middleware.cors import CORSMiddleware

# Initialize model
print("Loading semantic search model...")
model = SentenceTransformer('all-MiniLM-L6-v2')

DB_FILE = "my_notes.json"

def initialize_database():
    if not os.path.exists(DB_FILE):
        sample_notes = [
            {
                "topic": "Quantum Theory",
                "tags": ["physics", "quantum", "mechanics"],
                "content": "Quantum theory is a theoretical framework in physics that describes the behavior of matter and energy at the atomic and subatomic levels."
            },
            {
                "topic": "Laws of Motion",
                "tags": ["physics", "motion", "newton"],
                "content": "Sir Isaac Newton's three laws of motion describe the relationship between the motion of an object and the forces acting on it."
            }
        ]
        with open(DB_FILE, 'w') as f:
            json.dump(sample_notes, f, indent=4)

initialize_database()

# --- API Functions ---
def search_notes(query):
    with open(DB_FILE, 'r') as f:
        notes = json.load(f)
    
    query_lower = query.lower()
    
    for note in notes:
        if query_lower == note['topic'].lower() or query_lower in [t.lower() for t in note['tags']]:
            return {"status": "success", "match_type": "Exact Match", "note": note}
            
    corpus = [f"{note['topic']}: {note['content']}" for note in notes]
    corpus_embeddings = model.encode(corpus, convert_to_tensor=True)
    query_embedding = model.encode(query, convert_to_tensor=True)
    
    cos_scores = util.cos_sim(query_embedding, corpus_embeddings)[0]
    best_match_idx = int(np.argmax(cos_scores.cpu().numpy()))
    best_score = cos_scores[best_match_idx].item()
    
    if best_score > 0.35:
        return {"status": "success", "match_type": f"AI Semantic Match (Confidence: {best_score:.2f})", "note": notes[best_match_idx]}
    return {"status": "error", "message": "No closely matching notes found."}

def add_note(topic, tags, content):
    if not topic or not content:
        return {"status": "error", "message": "Topic and content required."}
        
    with open(DB_FILE, 'r') as f:
        notes = json.load(f)
        
    new_note = {
        "topic": topic,
        "tags": [tag.strip().lower() for tag in tags.split(",")] if tags else [],
        "content": content
    }
    notes.append(new_note)
    
    with open(DB_FILE, 'w') as f:
        json.dump(notes, f, indent=4)
        
    return {"status": "success", "message": f"Successfully added '{topic}'!"}

# --- Wrap it as a clean Gradio API interface ---
with gr.Blocks() as demo:
    search_query = gr.Textbox(visible=False)
    search_output = gr.JSON(visible=False)
    search_btn = gr.Button(visible=False)
    search_btn.click(search_notes, inputs=[search_query], outputs=[search_output], api_name="search")
    
    add_topic = gr.Textbox(visible=False)
    add_tags = gr.Textbox(visible=False)
    add_content = gr.Textbox(visible=False)
    add_output = gr.JSON(visible=False)
    add_btn = gr.Button(visible=False)
    add_btn.click(add_note, inputs=[add_topic, add_tags, add_content], outputs=[add_output], api_name="add")

# Initialize backend server adjustments
demo.app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

demo.launch()
