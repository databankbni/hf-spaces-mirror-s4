from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from transformers import AutoModelForCausalLM, AutoTokenizer
import torch

app = FastAPI()

# ফ্রন্টএন্ড সংযোগের জন্য CORS সক্রিয় করা
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# আপনার মডেল এবং টোকেনাইজার লোড করা (মেমোরি বাঁচানোর জন্য CPU অপ্টিমাইজড)
model_name = "sumitsen/BanglaGptAi1.0"
print("Loading model and tokenizer...")
tokenizer = AutoTokenizer.from_pretrained(model_name)
model = AutoModelForCausalLM.from_pretrained(
    model_name,
    torch_dtype="auto",
    device_map="cpu" # ফ্রি স্পেসে চালানোর জন্য CPU সিলেক্ট করা হয়েছে
)
print("Model loaded successfully!")

class ChatMessage(BaseModel):
    message: str

@app.get("/")
def read_root():
    return {"status": "BanglaGptAi Backend is Running with BanglaGptAi1.0!"}

@app.post("/api/chat")
async def chat_endpoint(data: ChatMessage):
    user_text = data.message
    
    try:
        # BanglaGptAi1.0 এর জন্য চ্যাট ফরম্যাট তৈরি (সঠিক বাংলা উত্তরের জন্য সিস্টেম প্রম্পট সহ)
        messages = [
            {"role": "system", "content": "You are BanglaGptAi, a helpful and advanced Bengali AI developed by Sumit Sen. Always respond fluently and correctly in Bengali language."},
            {"role": "user", "content": user_text}
        ]
        
        # টেমপ্লেট অনুযায়ী টেক্সট ফরম্যাট করা
        text = tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True
        )
        
        # মডেল ইনপুট তৈরি করা
        model_inputs = tokenizer([text], return_tensors="pt").to("cpu")
        
        # মডেল থেকে উত্তর তৈরি (Text Generation)
        generated_ids = model.generate(
            **model_inputs,
            max_new_tokens=512, # উত্তরের সর্বোচ্চ দৈর্ঘ্য
            temperature=0.7,    # ক্রিয়েটিভিটি কন্ট্রোল
            top_p=0.9,
            do_sample=True
        )
        
        # শুধু নতুন তৈরি হওয়া অংশটুকু আলাদা করা
        generated_ids = [
            output_ids[len(input_ids):] for input_ids, output_ids in zip(model_inputs.input_ids, generated_ids)
        ]
        
        # টেক্সটে রূপান্তর করা
        ai_response = tokenizer.batch_decode(generated_ids, skip_special_tokens=True)[0]
        
        return {"reply": ai_response.strip()}
        
    except Exception as e:
        return {"reply": f"দুঃখিত, উত্তর তৈরিতে সমস্যা হয়েছে: {str(e)}"}
