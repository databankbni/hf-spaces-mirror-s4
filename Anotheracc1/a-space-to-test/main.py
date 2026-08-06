from fastapi import FastAPI
from pydantic import BaseModel
import json
import re
import os
import random
import markovify
import string

app = FastAPI()

# ---------------------------------------------------------
# Constantes de configuración
# ---------------------------------------------------------
BASE_DIR = "/memory" 
GENERAL_FILE = os.path.join(BASE_DIR, "bot_memory.json")
INDIVIDUAL_DIR = os.path.join(BASE_DIR, "individual")

os.makedirs(INDIVIDUAL_DIR, exist_ok=True)

MAX_MESSAGES_MEMORY = 2000 
ANSWER_PROBABILITY = 0.03
STATE_SIZE = 2 

DELETE_USERNAME_PATTERN = r"^~.*?:\s*|^\+.*?:\s*"
IGNORE_MESSAGES = ["💟 Envió un sticker.", "👾 Envió un GIF.", "📌 Envió una ubicación.", "📷 Envió una foto.", "① Envió una foto.", "① Mensaje de voz"]
IGNORE_START = ("🎤 Mensaje de voz")

# ---------------------------------------------------------
# Data model
# ---------------------------------------------------------
class WebhookRequest(BaseModel):
    groupName: str = ""
    isMessageFromGroup: bool = False
    messageDateTime: int = 0
    receiveMessageAppId: str = ""
    receiveMessagePattern: list = []
    senderMessage: str = ""
    senderName: str = ""

# ---------------------------------------------------------
# Functions
# ---------------------------------------------------------
def load_general_data():
    if os.path.exists(GENERAL_FILE):
        try:
            with open(GENERAL_FILE, "r") as f:
                return json.load(f).get("history", [])
        except:
            pass
    return []

def save_general_data(history):
    with open(GENERAL_FILE, "w") as f:
        json.dump({"history": history}, f)

def is_phone_number(name):
    return bool(re.match(r"^\+?[\d\s\-]+$", name.strip()))

def generate_random_suffix():
    chars = string.ascii_lowercase + string.digits
    return ''.join(random.choice(chars) for _ in range(4))

def get_or_create_file_id(sender_name):
    for filename in os.listdir(INDIVIDUAL_DIR):
        if filename.endswith(".json"):
            file_path = os.path.join(INDIVIDUAL_DIR, filename)
            try:
                with open(file_path, "r") as f:
                    data = json.load(f)
                    if data.get("sender") == sender_name:
                        return data.get("name") 
            except:
                continue

    if is_phone_number(sender_name):
        return f"id_{generate_random_suffix()}"
    else:
        valid_chars = "-_.() %s%s" % (string.ascii_letters, string.digits)
        cleaned = ''.join(c for c in sender_name if c in valid_chars)
        return cleaned.strip().lower().replace(" ", "_") or f"user_{generate_random_suffix()}"

def load_individual_data(file_id):
    file_path = os.path.join(INDIVIDUAL_DIR, f"{file_id}.json")
    if os.path.exists(file_path):
        try:
            with open(file_path, "r") as f:
                data = json.load(f)
                return data.get("history", [])
        except:
            pass
    return []

def save_individual_data(file_id, sender_name, history):
    file_path = os.path.join(INDIVIDUAL_DIR, f"{file_id}.json")
    with open(file_path, "w") as f:
        json.dump({"name": file_id, "sender": sender_name, "history": history}, f)

def find_individual_data_by_name(target_name):
    # Limpiamos la variable de cualquier residuo invisible
    target_name = re.sub(r"[\u2068\u2069]", "", target_name).strip()
    
    if target_name.startswith("@"):
        # 1. ES MENCIÓN
        search_term = target_name[1:].strip().lower()
        
        for filename in os.listdir(INDIVIDUAL_DIR):
            if filename.endswith(".json"):
                file_path = os.path.join(INDIVIDUAL_DIR, filename)
                try:
                    with open(file_path, "r") as f:
                        data = json.load(f)
                        sender_val = data.get("sender", "").strip().lower()
                        
                        if sender_val == search_term:
                            # Retornamos el historial y la variable "name"
                            return data.get("history", []), data.get("name", "")
                except:
                    continue
    else:
        # 2. NO ES MENCIÓN
        search_term = target_name.lower().replace(" ", "_")
        
        for filename in os.listdir(INDIVIDUAL_DIR):
            if filename.endswith(".json"):
                file_path = os.path.join(INDIVIDUAL_DIR, filename)
                try:
                    with open(file_path, "r") as f:
                        data = json.load(f)
                        name_val = data.get("name", "").strip().lower()
                        
                        if name_val == search_term:
                            # Retornamos el historial y la variable "name"
                            return data.get("history", []), data.get("name", "")
                except:
                    continue

    # Si no encuentra nada, retorna None para ambos valores
    return None, None

def generate_text(history):
    if len(history) < 2:
        return ""
    corpus = "\n".join(history)
    try:
        text_model = markovify.NewlineText(corpus, state_size=STATE_SIZE)
        return text_model.make_sentence(tries=50) or ""
    except Exception:
        return ""

def clean_sender_and_message(sender, message):
    # 0. DESINFECTAR CARACTERES INVISIBLES
    sender = re.sub(r"[\u202f\u200e\u200f\u2068\u2069]", "", sender).strip()
    message = re.sub(r"[\u2068\u2069]", "", message).strip()

    # 1. Rescatar el nombre si la app leyó "Te respondió"
    if sender.lower() in ["te respondió", "te respondio"]:
        match = re.match(r"^~?([^:]+):\s*(.*)$", message)
        if match:
            sender = re.sub(r"[\u202f\u200e\u200f\u2068\u2069]", "", match.group(1)).strip()
            message = match.group(2).strip()
            
    # 2. Limpieza general del cuerpo del mensaje
    message = re.sub(DELETE_USERNAME_PATTERN, "", message).strip()
    
    # 3. Filtro de ignorados
    if not message or message.startswith(IGNORE_START) or message in IGNORE_MESSAGES:
        return sender, ""  
        
    return sender, message

# ---------------------------------------------------------
# Webhook
# ---------------------------------------------------------
@app.post("/webhook")
async def process_message(data_input: WebhookRequest):
    sender_name, received_message = clean_sender_and_message(
        data_input.senderName.strip(), 
        data_input.senderMessage.strip()
    )
    
    if not received_message:
        return {"data": []}
        
    file_id = get_or_create_file_id(sender_name)

    # 1. COMANDO: /ID
    if received_message.lower() == "/id":
        if sender_name:
            respuesta = f"'{sender_name}'\n\nEstás registrado como '{file_id}'"
            return {"data": [{"message": respuesta}]}
        return {"data": []}

    # 2. COMANDO: /FAKE
    cmd_match = re.match(r"^/fake\s+[\"']?([^\"']+)[\"']?$", received_message, re.IGNORECASE)
    
    if cmd_match:
        target_name = cmd_match.group(1)
        
        # Desempaquetamos los dos valores que ahora retorna la función
        target_history, real_name = find_individual_data_by_name(target_name)
        
        # Comprobamos si nos trajo un historial
        if target_history:
            ai_response = generate_text(target_history)
            if not ai_response:
                ai_response = random.choice(target_history)
                
            # Mostramos el 'real_name' (variable "name" del JSON) en lugar de la mención
            return {"data": [{"message": f"> {real_name}: \n{ai_response}"}]}
        else:
            return {"data": [{"message": f"No tengo suficientes datos sobre '{target_name}' aún."}]}

    # 3. GUARDADO INDIVIDUAL
    if sender_name:
        ind_history = load_individual_data(file_id)
        ind_history.append(received_message)
        if len(ind_history) > MAX_MESSAGES_MEMORY:
            ind_history = ind_history[-MAX_MESSAGES_MEMORY:]
        save_individual_data(file_id, sender_name, ind_history)
        
    # 4. GUARDADO GENERAL
    gen_history = load_general_data()
    gen_history.append(received_message)
    if len(gen_history) > MAX_MESSAGES_MEMORY:
        gen_history = gen_history[-MAX_MESSAGES_MEMORY:]
    save_general_data(gen_history)

    # 5. DISPARO ALEATORIO
    if random.random() < ANSWER_PROBABILITY:
        ai_response = generate_text(gen_history)
            
        if not ai_response and gen_history:
            ai_response = random.choice(gen_history)
            
        if ai_response:
            return {"data": [{"message": ai_response}]}
            
    return {"data": []}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=7860)
