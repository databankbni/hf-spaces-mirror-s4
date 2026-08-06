# # import os
# # import logging
# # from dotenv import load_dotenv
# # import uvicorn
# # from fastapi import FastAPI
# # from fastapi.middleware.cors import CORSMiddleware

# # from src.routes import router

# # logging.basicConfig(level=logging.INFO)
# # logger = logging.getLogger("uvicorn")

# # load_dotenv()

# # app = FastAPI(
# #     title="GREEN CURE HUB",
# #     description="A Doctor assistant that answers questions about medicinal plants.",
# #     version="1.0.0"
# # )

# # # -----------------------------
# # # CORS settings
# # # -----------------------------
# # ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "*").split(",")

# # app.add_middleware(
# #     CORSMiddleware,
# #     allow_origins=ALLOWED_ORIGINS,
# #     allow_credentials=True,
# #     allow_methods=["*"],
# #     allow_headers=["*"],
# # )

# # # -----------------------------
# # # API Routes
# # # -----------------------------
# # app.include_router(router, prefix="/api")

# # # -----------------------------
# # # Health Checks
# # # -----------------------------
# # @app.get("/health")
# # def health_check():
# #     return {"status": "healthy", "message": "GREEN CURE HUB is running"}

# # @app.get("/")
# # def root():
# #     return {"message": "Welcome to GREEN CURE HUB - Traditional Medicine Assistant"}

# # @app.get("/test")
# # def test():
# #     return {"message": "API is operational 🚀"}

# # if __name__ == "__main__":
# #     port = int(os.getenv("PORT", 8000))
# #     uvicorn.run("main:app", host="0.0.0.0", port=port, reload=False)


# import os
# import logging
# from dotenv import load_dotenv
# import uvicorn
# from fastapi import FastAPI
# from fastapi.middleware.cors import CORSMiddleware

# from src.routes import router

# # ---------------------------------
# # Load environment variables
# # ---------------------------------
# load_dotenv()

# # ---------------------------------
# # Logging configuration
# # ---------------------------------
# logging.basicConfig(level=logging.INFO)
# logger = logging.getLogger("uvicorn")

# # ---------------------------------
# # FastAPI App
# # ---------------------------------
# app = FastAPI(
#     title="🌿 GREEN CURE HUB",
#     description="An AI Doctor assistant that provides expert advice about traditional medicinal plants.",
#     version="1.0.0"
# )

# # ---------------------------------
# # CORS configuration
# # ---------------------------------
# ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "*").split(",")

# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=ALLOWED_ORIGINS,
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )

# logger.info(f"✅ CORS allowed origins: {ALLOWED_ORIGINS}")

# # ---------------------------------
# # Include API Routes
# # ---------------------------------
# app.include_router(router, prefix="/api")

# # ---------------------------------
# # Health Check Endpoint
# # ---------------------------------
# @app.get("/health")
# def health_check():
#     return {"status": "healthy", "message": "GREEN CURE HUB is running"}

# @app.get("/")
# def root():
#     return {"message": "Welcome to GREEN CURE HUB - Traditional Medicine Assistant"}

# @app.get("/test")
# def test():
#     return {"message": "API is operational 🚀"}

# # ---------------------------------
# # Uvicorn Entrypoint
# # ---------------------------------
# if __name__ == "__main__":
#     port = int(os.getenv("PORT", 8000))
#     logger.info(f" Starting GREEN CURE HUB on port {port}")
#     uvicorn.run("src.main:app", host="0.0.0.0", port=port, reload=False)

import os
import logging
from dotenv import load_dotenv
import uvicorn
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware

from src.routes import router

# -----------------------------
# Setup Logging
# -----------------------------
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("uvicorn")

# -----------------------------
# Load .env
# -----------------------------
load_dotenv()

# -----------------------------
# FastAPI App
# -----------------------------
app = FastAPI(
    title="MediFlora AI",
    description="A Doctor Assistant for Traditional Medicinal Plants",
    version="1.0.0"
)

# -----------------------------
# CORS Settings
# -----------------------------
ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "*").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -----------------------------
# Routes
# -----------------------------
app.include_router(router, prefix="/api")

# -----------------------------
# Health Checks
# -----------------------------
@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "message": "MediFlora AI is running."
    }

@app.get("/")
def root():
    return {
        "message": "Welcome to MediFlora AI - Traditional Medicine Assistant API."
    }

@app.get("/doctor-ui", response_class=HTMLResponse)
def doctor_ui():
    return """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>MediFlora Doctor</title>
  <style>
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: Arial, sans-serif;
      background: #f4f6f5;
      color: #17201b;
    }
    main {
      max-width: 900px;
      margin: 0 auto;
      min-height: 100vh;
      display: grid;
      grid-template-rows: auto 1fr auto;
      background: #ffffff;
      border-left: 1px solid #d9e1dc;
      border-right: 1px solid #d9e1dc;
    }
    header {
      padding: 16px 18px;
      border-bottom: 1px solid #d9e1dc;
      display: flex;
      justify-content: space-between;
      gap: 12px;
      align-items: center;
    }
    h1 {
      font-size: 18px;
      margin: 0;
    }
    #session {
      width: 180px;
      padding: 8px 10px;
      border: 1px solid #c7d1cb;
      border-radius: 6px;
    }
    #messages {
      padding: 18px;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .msg {
      max-width: 78%;
      padding: 10px 12px;
      border-radius: 8px;
      line-height: 1.45;
      white-space: pre-wrap;
    }
    .patient {
      align-self: flex-end;
      background: #dcefe5;
      border: 1px solid #b8ddc8;
    }
    .doctor {
      align-self: flex-start;
      background: #f1f3f2;
      border: 1px solid #dde3df;
    }
    .herb-image {
      display: block;
      width: min(260px, 100%);
      aspect-ratio: 1 / 1;
      object-fit: cover;
      border-radius: 8px;
      margin-top: 10px;
      border: 1px solid #d6ded9;
    }
    .meta {
      font-size: 12px;
      color: #5b6961;
      margin-bottom: 4px;
      font-weight: 700;
    }
    form {
      padding: 14px;
      border-top: 1px solid #d9e1dc;
      display: grid;
      grid-template-columns: 1fr auto;
      gap: 10px;
    }
    textarea {
      min-height: 54px;
      max-height: 160px;
      resize: vertical;
      padding: 10px;
      border: 1px solid #c7d1cb;
      border-radius: 6px;
      font: inherit;
    }
    button {
      padding: 0 18px;
      border: 0;
      border-radius: 6px;
      background: #226b45;
      color: white;
      font-weight: 700;
      cursor: pointer;
    }
    button:disabled {
      opacity: .55;
      cursor: wait;
    }
    @media (max-width: 640px) {
      header { align-items: stretch; flex-direction: column; }
      #session { width: 100%; }
      .msg { max-width: 92%; }
      form { grid-template-columns: 1fr; }
      button { min-height: 44px; }
    }
  </style>
</head>
<body>
  <main>
    <header>
      <h1>MediFlora Doctor Conversation</h1>
      <input id="session" value="patient_1" aria-label="Session ID" />
    </header>
    <section id="messages"></section>
    <form id="form">
      <textarea id="question" placeholder="Type your message..." required></textarea>
      <button id="send" type="submit">Send</button>
    </form>
  </main>
  <script>
    const form = document.getElementById("form");
    const question = document.getElementById("question");
    const session = document.getElementById("session");
    const messages = document.getElementById("messages");
    const send = document.getElementById("send");

    function escapeHtml(value) {
      return String(value)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
    }

    function addMessage(role, text, image) {
      const node = document.createElement("div");
      node.className = `msg ${role}`;
      const safeText = escapeHtml(text);
      const imageHtml = image?.data_uri
        ? `<img class="herb-image" src="${image.data_uri}" alt="${escapeHtml(image.alt || image.title || "Recommended herb")}" />`
        : "";
      node.innerHTML = `<div class="meta">${role === "patient" ? "Patient" : "Doctor"}</div>${safeText}${imageHtml}`;
      messages.appendChild(node);
      messages.scrollTop = messages.scrollHeight;
    }

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const text = question.value.trim();
      if (!text) return;
      addMessage("patient", text);
      question.value = "";
      send.disabled = true;
      try {
        const response = await fetch("/api/doctor", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({question: text, session_id: session.value.trim() || "default"})
        });
        const payload = await response.json();
        addMessage(
          "doctor",
          payload?.data?.doctor || payload?.detail || "No response",
          payload?.data?.recommended_image
        );
      } catch (error) {
        addMessage("doctor", "Unable to reach the doctor endpoint.");
      } finally {
        send.disabled = false;
        question.focus();
      }
    });
  </script>
</body>
</html>
"""

@app.get("/test")
def test():
    return {
        "message": "API is operational "
    }

# -----------------------------
# Entry Point
# -----------------------------
if __name__ == "__main__":
    port = int(os.getenv("PORT", 8000))
    logger.info(f"🌿 Starting MediFlora AI on port {port}...")
    uvicorn.run("src.main:app", host="0.0.0.0", port=port, reload=False)
