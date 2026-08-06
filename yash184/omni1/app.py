# 🎬 SCRIPT SERVER — Autonomous Engine (12Labs Digital Store Edition)
# ========================================================================

import os
import io
import re
import json
import secrets
import string
import traceback
from datetime import datetime

import requests
import uvicorn
import gradio as gr
from fastapi import FastAPI, BackgroundTasks
from apscheduler.schedulers.background import BackgroundScheduler
from PIL import Image

import firebase_admin
from firebase_admin import credentials, db, firestore
import boto3
from botocore.client import Config as BotoConfig

from google import genai
from google.genai import types

# ------------------------------------------------------------------ #
# 🔧 CONFIG & SECRETS 
# ------------------------------------------------------------------ #
GEMINI_API_KEY              = os.environ.get("GEMINI_API_KEY", "")
FIREBASE_SERVICE_ACCOUNT_KEY = os.environ.get("FIREBASE_SERVICE_ACCOUNT_KEY", "")

R2_ACCOUNT_ID               = os.environ.get("R2_ACCOUNT_ID", "")
R2_ACCESS_KEY_ID            = os.environ.get("R2_ACCESS_KEY_ID", "")
R2_SECRET_ACCESS_KEY        = os.environ.get("R2_SECRET_ACCESS_KEY", "")

# 🛠️ HARDCODED CONFIG
NETLIFY_RELAY               = "https://creative-bombolone-fe8bba.netlify.app/.netlify/functions/send-log"
FIREBASE_DB_URL             = "https://twelvelabs-copy-88796906-8d524-default-rtdb.asia-southeast1.firebasedatabase.app"
WATERMARK_URL               = "https://ik.imagekit.io/bgdcdxitr/4988%20(1).png"

R2_BUCKET                   = "script-server-bucket" 
R2_PUBLIC_URL               = "https://pub-xxxxxx.r2.dev" 

# ✅ UPDATED: Using the absolute latest Gemini 3.6 Flash model
TEXT_MODEL                  = "gemini-3.6-flash"  
TEXT_MODEL_FALLBACK         = "gemini-3.5-flash" 
IMAGE_MODEL                 = "gemini-2.5-flash-image" 
PREVIEW_PCT                 = 0.30

app = FastAPI()
firestore_db = None
r2_client = None
_watermark_cache = {}
relay_session = requests.Session()

ui_logs = []

def log(msg):
    timestamp = datetime.now().strftime('%H:%M:%S')
    log_msg = f"[{timestamp}] {msg}"
    print(log_msg, flush=True)
    ui_logs.append(log_msg)
    if len(ui_logs) > 50: ui_logs.pop(0)

# ------------------------------------------------------------------ #
# 🔌 CONNECTIONS
# ------------------------------------------------------------------ #
def init_firebase():
    global firestore_db
    if firebase_admin._apps: return
    if not FIREBASE_SERVICE_ACCOUNT_KEY:
        log("⚠️ FIREBASE_SERVICE_ACCOUNT_KEY missing.")
        return
    try:
        info = json.loads(FIREBASE_SERVICE_ACCOUNT_KEY)
        cred = credentials.Certificate(info)
        firebase_admin.initialize_app(cred, {"databaseURL": FIREBASE_DB_URL})
        firestore_db = firestore.client()
        log("✅ Firebase connected.")
    except Exception as e:
        log("🚨 Firebase init failed: " + str(e))

def init_r2():
    global r2_client
    if not (R2_ACCOUNT_ID and R2_ACCESS_KEY_ID and R2_SECRET_ACCESS_KEY):
        log("⚠️ R2 credentials missing.")
        return
    try:
        r2_client = boto3.client(
            "s3", endpoint_url=f"https://{R2_ACCOUNT_ID}.r2.cloudflarestorage.com",
            aws_access_key_id=R2_ACCESS_KEY_ID, aws_secret_access_key=R2_SECRET_ACCESS_KEY,
            config=BotoConfig(signature_version="s3v4"), region_name="auto"
        )
        log("✅ R2 connected.")
    except Exception as e:
        log("🚨 R2 init failed: " + str(e))

init_firebase()
init_r2()

def send_telegram_log(message):
    try:
        relay_session.post(NETLIFY_RELAY, json={"message": message}, timeout=10)
    except Exception as e:
        log(f"[Relay Connection Fault] {e}")

# ------------------------------------------------------------------ #
# 🧠 AI GENERATION PIPELINE (With Fallback Protection)
# ------------------------------------------------------------------ #
def safe_generate_text(text_client, prompt):
    try:
        return text_client.models.generate_content(model=TEXT_MODEL, contents=prompt)
    except Exception as e:
        if "404" in str(e) or "not found" in str(e).lower() or "deprecated" in str(e).lower():
            log(f"⚠️ {TEXT_MODEL} failed, switching to backup model ({TEXT_MODEL_FALLBACK})...")
            return text_client.models.generate_content(model=TEXT_MODEL_FALLBACK, contents=prompt)
        raise e

def generate_ideas(text_client, request_text, count, genre, language):
    prompt = f"""You are a creative story ideation engine. Request: "{request_text}". Genre: {genre}. Language context: {language}.
Generate {count} distinct short-story ideas.
Return ONLY raw JSON: {{"ideas": [{{"title": "...", "premise": "..."}}]}}"""
    resp = safe_generate_text(text_client, prompt)
    raw = re.sub(r"^```json|```$", "", resp.text.strip(), flags=re.MULTILINE).strip()
    return json.loads(raw)["ideas"]

def generate_script_and_image_prompt(text_client, idea, genre, language):
    prompt = f"""Write a short story script for this idea.
Title: {idea.get('title')} | Premise: {idea.get('premise')} | Genre: {genre}
Target Language: {language.upper()} (Script MUST be entirely in {language})

Return ONLY raw JSON:
{{
  "projectName": "short title in {language}",
  "script": "full script text strictly in {language} language",
  "image_prompt": "a single vivid, widescreen cinematic (16:9) text-to-image prompt describing the key scene, strictly in ENGLISH"
}}"""
    resp = safe_generate_text(text_client, prompt)
    raw = re.sub(r"^```json|```$", "", resp.text.strip(), flags=re.MULTILINE).strip()
    return json.loads(raw)

def generate_image(image_client, image_prompt):
    response = image_client.models.generate_images(
        model=IMAGE_MODEL,
        prompt=image_prompt,
        config=types.GenerateImagesConfig(
            number_of_images=1,
            aspect_ratio="16:9",
            output_mime_type="image/jpeg",
        ),
    )
    for generated_image in response.generated_images:
        return generated_image.image.image_bytes
    raise Exception("Image model returned no image data.")

# ------------------------------------------------------------------ #
# 🖼️ IMAGE PROCESSING & 12LABS DB STORAGE (URLs ONLY)
# ------------------------------------------------------------------ #
def apply_watermark(image_bytes):
    base = Image.open(io.BytesIO(image_bytes)).convert("RGBA")
    if WATERMARK_URL not in _watermark_cache:
        wm_resp = requests.get(WATERMARK_URL, timeout=15)
        _watermark_cache[WATERMARK_URL] = Image.open(io.BytesIO(wm_resp.content)).convert("RGBA")
    wm = _watermark_cache[WATERMARK_URL].copy()
    
    target_w = int(base.width * 0.15)
    wm = wm.resize((target_w, max(1, int(wm.height * (target_w / wm.width)))))
    base.alpha_composite(wm, dest=(base.width - wm.width - int(base.width * 0.02), base.height - wm.height - int(base.width * 0.02)))
    out = io.BytesIO()
    base.convert("RGB").save(out, format="WEBP", quality=82, method=6)
    return out.getvalue()

def upload_and_save_12labs(uid, email, project_name, script, genre, image_bytes, language):
    project_id = "SCR_" + "".join(secrets.choice(string.ascii_lowercase + string.digits) for _ in range(10))
    base_folder = f"scriptserver/{uid}/{project_id}"

    img_path = f"{base_folder}/thumbnail.webp"
    if r2_client: r2_client.put_object(Bucket=R2_BUCKET, Key=img_path, Body=image_bytes, ContentType="image/webp")
    image_url = f"{R2_PUBLIC_URL}/{img_path}" if R2_PUBLIC_URL else ""

    full_script_path = f"{base_folder}/full_script.txt"
    if r2_client: r2_client.put_object(Bucket=R2_BUCKET, Key=full_script_path, Body=script.encode('utf-8'), ContentType="text/plain")
    full_script_url = f"{R2_PUBLIC_URL}/{full_script_path}" if R2_PUBLIC_URL else ""

    char_count = len(script)
    preview_text = script[:max(1, int(char_count * PREVIEW_PCT))] + "\n\n... [Purchase to read full script]"
    preview_script_path = f"{base_folder}/preview_script.txt"
    if r2_client: r2_client.put_object(Bucket=R2_BUCKET, Key=preview_script_path, Body=preview_text.encode('utf-8'), ContentType="text/plain")
    preview_script_url = f"{R2_PUBLIC_URL}/{preview_script_path}" if R2_PUBLIC_URL else ""

    calculated_price = max(10, int((char_count / 1000) * 10))

    payload = {
        "id": project_id,
        "sellerId": uid,
        "sellerName": "12Labs Auto-Bot" if uid == "ZXAjUAxPv2SA5e1e0N7avpEptCx2" else email,
        "title": project_name,
        "description": f"An exclusive {genre} script written in {language}.",
        "price": calculated_price,
        "productType": "Hand Written Script",
        "isOneTimePurchase": True,
        "fullScriptContent": full_script_url,      
        "characterCount": char_count,
        "scriptPreviewUrl": preview_script_url,    
        "downloadableFiles": [{"fileName": "thumbnail.webp", "url": image_url}],
        "previews": [image_url],
        "status": "pending",
        "createdAt": datetime.now().isoformat()
    }
    
    if firestore_db:
        db.reference(f"pendingProducts/{project_id}").set(payload)
    
    send_telegram_log(
        f"📝 <b>New Script Submitted (Pending Approval)</b>\n"
        f"👤 Seller: {payload['sellerName']}\n"
        f"📂 Title: {project_name}\n"
        f"🔤 Node Count: {char_count} chars\n"
        f"💰 Suggested Price: ₹{calculated_price}\n"
        f"🆔 {project_id}\n"
        f"⏳ Status: pending"
    )
    return image_url, project_id

# ------------------------------------------------------------------ #
# 🚀 CORE HEADLESS PIPELINE
# ------------------------------------------------------------------ #
def run_pipeline_headless(request_text, count, genre, language, uid, email):
    text_client = genai.Client(api_key=GEMINI_API_KEY)
    image_client = genai.Client(api_key=GEMINI_API_KEY)

    log(f"🚀 Starting background job with {TEXT_MODEL}: {count} scripts in {language}...")
    try:
        ideas = generate_ideas(text_client, request_text, count, genre, language)
        for i, idea in enumerate(ideas, 1):
            try:
                sp = generate_script_and_image_prompt(text_client, idea, genre, language)
                raw_img = generate_image(image_client, sp["image_prompt"])
                webp_bytes = apply_watermark(raw_img)
                upload_and_save_12labs(uid, email, sp.get("projectName", f"Auto {i}"), sp.get("script", ""), genre, webp_bytes, language)
                log(f"✅ Created & Submitted {i}/{count} ({sp.get('projectName')})")
            except Exception as e:
                log(f"🚨 Script {i} Error: {e}")
                traceback.print_exc() 
    except Exception as e:
        log(f"🚨 Pipeline crashed: {e}")
        traceback.print_exc()
    log("🏁 Background job finished.")

# ------------------------------------------------------------------ #
# ⏰ AUTOMATION: DAILY CRON JOB
# ------------------------------------------------------------------ #
def daily_batch_job():
    log("⏰ DAILY BATCH: Auto-generating 5 scripts...")
    run_pipeline_headless(
        request_text="Trending engaging story", count=5, genre="drama", 
        language="hindi", uid="ZXAjUAxPv2SA5e1e0N7avpEptCx2", email="toonday378@gmail.com"
    )

scheduler = BackgroundScheduler()
scheduler.add_job(daily_batch_job, 'cron', hour=10, minute=0)
scheduler.start()

# ------------------------------------------------------------------ #
# 🌐 FASTAPI DYNAMIC ROUTE
# ------------------------------------------------------------------ #
@app.get("/generate/{language}")
def trigger_api(language: str, background_tasks: BackgroundTasks):
    log(f"🌐 API hit for language: {language}")
    background_tasks.add_task(
        run_pipeline_headless, 
        request_text=f"A viral story in {language}", count=1, genre="general", 
        language=language, uid="ZXAjUAxPv2SA5e1e0N7avpEptCx2", email="toonday378@gmail.com"
    )
    return {"status": "success", "message": f"Queued 1 script in {language}"}

# ------------------------------------------------------------------ #
# 🖥️ GRADIO UI
# ------------------------------------------------------------------ #
with gr.Blocks(title="12Labs Script Server") as demo:
    gr.Markdown("## 🎬 12Labs Auto-Seller Bot\n*Generates scripts and submits them to `pendingProducts` for admin approval.*")
    with gr.Row():
        request_text = gr.Textbox(label="Prompt", value="A moral story")
        language = gr.Textbox(label="Language", value="hindi")
        count = gr.Number(label="Count", value=1, precision=0)
        genre = gr.Dropdown(label="Genre", choices=["moral", "horror", "drama"], value="moral")
    with gr.Row():
        uid = gr.Textbox(label="Seller UID", value="ZXAjUAxPv2SA5e1e0N7avpEptCx2")
        user_email = gr.Textbox(label="Seller Name/Email", value="toonday378@gmail.com")
    
    run_btn = gr.Button("🚀 Generate & Submit to Store", variant="primary")
    
    with gr.Row():
        log_box = gr.Textbox(label="Server Logs", lines=8, interactive=False, scale=4)
        refresh_btn = gr.Button("🔄 Refresh Logs", scale=1)
    
    def ui_trigger(rt, l, c, g, u, e):
        run_pipeline_headless(rt, int(c), g, l, u, e)
        return "\n".join(ui_logs)
        
    def refresh_logs():
        return "\n".join(ui_logs) if ui_logs else "No logs yet... Waiting for generation."

    run_btn.click(fn=ui_trigger, inputs=[request_text, language, count, genre, uid, user_email], outputs=log_box)
    refresh_btn.click(fn=refresh_logs, inputs=[], outputs=log_box)
    demo.load(fn=refresh_logs, inputs=[], outputs=log_box) 

app = gr.mount_gradio_app(app, demo, path="/")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=7861)