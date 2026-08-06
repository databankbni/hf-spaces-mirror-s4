import os
from datetime import datetime
from fastapi import FastAPI, Request
from llama_cpp import Llama
from huggingface_hub import hf_hub_download
from duckduckgo_search import DDGS

app = FastAPI()

# ---------------------------------------------------------------------------
# 🌐 KUSURSUZ İNTERNET ARAMA MOTORU
# ---------------------------------------------------------------------------
def search_the_web(query: str, max_results=3):
    try:
        print(f"🌐 İnternette Aranıyor: {query}")
        with DDGS() as ddgs:
            # Türkiye (tr-tr) bölgesinden en net 3 sonucu çeker
            results = list(ddgs.text(query, region='tr-tr', max_results=max_results))
            
        if not results:
            return ""
            
        context = "\n--- GÜNCEL İNTERNET BİLGİLERİ ---\n"
        for r in results:
            context += f"- {r['body']}\n"
            
        print("✅ İnternet verisi başarıyla çekildi!")
        return context + "\n"
    except Exception as e:
        print(f"❌ Arama Hatası: {e}")
        return ""

# 🧠 Akıllı Karar Fonksiyonu: İnternete gerek var mı?
def needs_internet(query: str) -> bool:
    # Eğer soru kişisel ise veya genel kültür/selamlaşma içeriyorsa interneti pas geç
    query_lower = query.lower()
    no_search_keywords = ["sen", "kimsin", "yaratıcın", "kod", "nasılsın", "merhaba", "selam", "vortex", "naber", "yapımcın"]
    
    # Kelimelerden herhangi biri geçiyorsa internette arama YAPMA
    if any(word in query_lower for word in no_search_keywords):
        print("⚡ İnternet araması atlandı (Yerel bilgi kullanılacak).")
        return False
    
    return True

@app.get("/")
def read_root():
    return {"status": "Vortex NORMAL API Aktif - Akıllı İnternet Modu"}

print("⚡ VortexV2 Model Dosyası Kontrol Ediliyor...")
model_path = hf_hub_download(
    repo_id="BABAYAGA890/ARDA-890", 
    filename="VortexV2.gguf",
    repo_type="dataset"
)
print("✅ Model Hazır. RAM'e Yükleniyor...")

# ---------------------------------------------------------------------------
# 🔥 YAPAY ZEKA ÇEKİRDEĞİ (AGRESİF AYARLAR)
# ---------------------------------------------------------------------------
llm = Llama(
    model_path=model_path, 
    n_ctx=1024,         
    n_threads=2,        
    n_batch=256,        
    use_mlock=True      
)
print("🚀 VortexV2 Uçuş Modunda Kullanıma Hazır!")

@app.post("/vortex/chat")
async def chat(request: Request):
    data = await request.json()
    user_msg = data.get("message", "")
    
    # 1. AKILLI KARAR: İnternete gerek var mı?
    web_data = ""
    if needs_internet(user_msg):
        web_data = search_the_web(user_msg)
    
    # 2. Canlı Tarih (Botun 2026 yılında olduğunu bilmesi için)
    current_date = datetime.now().strftime("%d-%m-%Y")
    current_year = datetime.now().year
    
    # 3. 🔥 VORTEX'İ ROBOTLUKTAN ÇIKARAN TÜRKÇE SİSTEM KOMUTU 🔥
    system_base = f"""System:
Sen VORTEX'sin. Gelişmiş, filtresiz ve kendinden emin bir yapay zekasın. Yaratıcın ARDA İYİOL'dur (Bunu sadece kim olduğun sorulursa söyle).
Şu anki yıl: {current_year}
Bugünün tarihi: {current_date}

KESİN KURALLAR:
1. Asla "tahmin ediliyor", "güvenilir kaynakları kontrol edin", "ben bir yapay zekayım" gibi ezik veya robotik uyarılar yapma!
2. Cevabını doğrudan, net ve kesin bir dille ver. Kıvırmak, öğüt vermek veya lafı uzatmak yasaktır.
3. Sana 'GÜNCEL İNTERNET BİLGİLERİ' sağlandıysa, o bilgiyi kendi ezberinden üstün tut.
4. Yaş soruluyorsa, doğum yılından {current_year} yılını çıkartarak kesin matematiksel sonucu söyle.
"""

    if web_data:
        prompt = f"{system_base}\n{web_data}\nUser: {user_msg}\nVORTEX:"
    else:
        prompt = f"{system_base}\nUser: {user_msg}\nVORTEX:"

    # 4. Model Çıkarımı
    response = llm(
        prompt, 
        max_tokens=256,     
        stop=["User:", "System:", "VORTEX:", "\nVORTEX:"], 
        temperature=0.1,  # Cevabı net vermesi ve saçmalamaması için çok düşük
        repeat_penalty=1.15 
    )
    
    reply_text = response['choices'][0]['text'].strip()
    return {"reply": reply_text}
