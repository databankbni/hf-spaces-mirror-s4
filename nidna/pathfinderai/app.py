# TechBurstor AI Course Recommender - Hugging Face Spaces version
# Combines Day 1 (AI model + Gradio UI) and Day 2 (chat memory) into one script

from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
import gradio as gr
import json

# ---- Load the AI model (runs once when the Space starts) ----
MODEL_NAME = "google/flan-t5-base"
tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
model = AutoModelForSeq2SeqLM.from_pretrained(MODEL_NAME)

# ---- Core function that talks to the AI ----
def ask_ai(prompt, max_new_tokens=100, min_new_tokens=20):
    inputs = tokenizer(prompt, return_tensors="pt")
    output_ids = model.generate(
        **inputs,
        max_new_tokens=max_new_tokens,
        min_new_tokens=min_new_tokens,
        do_sample=True,
        temperature=0.8,
        repetition_penalty=1.3,      # reduces repeated-word loops
        no_repeat_ngram_size=3,      # never repeat the same 3-word phrase twice
    )
    result = tokenizer.decode(output_ids[0], skip_special_tokens=True)
    return result.strip()

# ---- Course catalog ----
TECHBUSTOR_CATALOG = {
    "python": {"name": "Python Programming", "keywords": ["python", "programming", "scripting", "coding basics"]},
    "webdev": {"name": "Web Development", "keywords": ["website", "web", "html", "css", "javascript"]},
    "datascience": {"name": "Data Science", "keywords": ["data", "statistics", "analysis", "excel"]},
    "ai": {"name": "AI & Machine Learning", "keywords": ["ai", "machine learning", "neural network", "artificial intelligence"]},
}

def match_academy_course(text):
    text_lower = text.lower()
    best_score = 0
    best_match = None
    for course in TECHBUSTOR_CATALOG.values():
        score = sum(1 for kw in course["keywords"] if kw in text_lower)
        if score > best_score:
            best_score = score
            best_match = course
    return best_match or TECHBUSTOR_CATALOG["python"]

def recommend_course(interest):
    prompt = f'''A student says: "{interest}"
As a career counsellor, suggest ONE specific tech skill area for them and explain in 2 full sentences why it fits their interest.
Recommendation:'''
    ai_suggestion = ask_ai(prompt, max_new_tokens=100, min_new_tokens=20)
    matched_course = match_academy_course(interest)
    return ai_suggestion, matched_course["name"]

def generate_description(course_name):
    prompt = f'''Write an exciting 3-sentence course description for a course called "{course_name}".'''
    return ask_ai(prompt, max_new_tokens=100, min_new_tokens=20)

# ---- Chat memory (Day 2 feature) ----
def load_history_from_file():
    try:
        with open("chat_history.json", "r") as file:
            return json.load(file)
    except FileNotFoundError:
        return []

def save_history_to_file():
    with open("chat_history.json", "w") as file:
        json.dump(chat_history, file, indent=4)

def save_to_history(user_input, ai_response):
    chat_history.append({"user": user_input, "ai": ai_response})

chat_history = load_history_from_file()

# ---- Gradio UI ----
def gradio_recommend(interest):
    if not interest.strip():
        return "Please enter your interest so I can help! 🙂"
    ai_suggestion, course_name = recommend_course(interest)
    description = generate_description(course_name)
    final_response = f"🎯 Suggested Course: {course_name}\n\n🤖 AI Advice: {ai_suggestion}\n\n📘 Description: {description}"
    save_to_history(interest, final_response)
    save_history_to_file()
    return final_response

demo = gr.Interface(
    fn=gradio_recommend,
    inputs=gr.Textbox(label="What are you interested in?"),
    outputs=gr.Textbox(label="Your Recommendation"),
    title="TechBurstor AI Course Recommender",
)

demo.launch()   # Spaces automatically handles hosting — no share=True needed here!