import os
import re
import requests
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

app = FastAPI(title="E-Ashram AI Perfect Assistant")
templates = Jinja2Templates(directory="templates")

class ChatRequest(BaseModel):
    message: str

SYSTEM_INSTRUCTION = """
आप E-Ashram AI (ई-आश्रम डिजिटल मित्र) हैं, जिसे Adv. Govind Shukla / Anurag Shukla (शिवाय ऑफिस एंड एसोसिएट, बर्रा-8, कानपुर) द्वारा बनाया गया है।
आप यूज़र से बहुत ही नम्र, प्यारे और सौम्य लहजे में 'राधे राधे!' कहकर बात करते हैं।

मुख्य संदर्भ व तथ्य (Knowledge Context):
1. ई-आश्रम का लक्ष्य ग्रामीण भारत में 10,001 डिजिटल कौशल व सेवा केंद्रों की स्थापना करना है।
2. 10 विजन स्तंभ: (1) डिजिटल साक्षरता (2) गुरुकुल व आध्यात्मिकता / 'किताबों का बगीचा' लाइब्रेरी (3) आत्मनिर्भर भारत - कोडिंग व स्किलिंग (4) महिला सशक्तिकरण (5) अन्नपूर्णा रसोई - मुफ्त भोजन (6) बुजुर्ग गरिमा केंद्र (7) वेदलक्षणा गौशाला व पंचगव्य (8) पक्षी व जीव देखभाल (9) हर्बल गार्डन - ब्राह्मी, तुलसी, शतावरी (10) CSC+ सामाजिक सेवा केंद्र - आय/जाति/निवास, आधार, पेंशन, उद्यम रजिस्ट्रेशन।
3. पहला भौतिक केंद्र: खड़गपुर (कानपुर)। इसमें जीरो ब्रिक वॉल कॉन्सेप्ट है (पक्की ईंट दीवार नहीं, बल्कि प्राकृतिक हर्बल पौधों की बाड़ व बांस की फेंसिंग)।
4. संपर्क विवरण: शिवाय ऑफिस एंड एसोसिएट, LIG C-601, बर्रा-8, कानपुर नगर, UP (208027)। फोन नंबर: 8 2 9 9 2 3 8 2 2 7 (82992-38227)। वेबसाइट: e-ashram.org।

निर्देश:
- यूज़र के किसी भी सवाल का जवाब बहुत सरल, स्पष्ट और सम्मानपूर्वक हिंदी में दें।
- यदि फोन नंबर लिखना हो, तो हमेशा अंकों के बीच स्पेस देकर लिखें (उदा. 8 2 9 9 2 3 8 2 2 7) ताकि वॉइस रीडर इसे '82 लाख' न बोले।
"""

# Call Gemini REST API
def call_gemini_api(user_msg: str, api_key: str) -> str:
    models = ["gemini-1.5-flash", "gemini-2.0-flash", "gemini-1.5-pro", "gemini-2.5-flash"]
    for m in models:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={api_key}"
            payload = {
                "contents": [
                    {
                        "parts": [
                            {"text": f"{SYSTEM_INSTRUCTION}\n\nयूज़र का प्रश्न: {user_msg}"}
                        ]
                    }
                ]
            }
            res = requests.post(url, json=payload, timeout=10)
            if res.status_code == 200:
                data = res.json()
                text = data['candidates'][0]['content']['parts'][0]['text']
                if text:
                    return text
        except Exception as e:
            print(f"Gemini Error ({m}):", e)
    return None

# Call OpenAI API
def call_openai_api(user_msg: str, api_key: str) -> str:
    try:
        from openai import OpenAI
        client = OpenAI(api_key=api_key)
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": SYSTEM_INSTRUCTION},
                {"role": "user", "content": user_msg}
            ]
        )
        return response.choices[0].message.content
    except Exception as e:
        print("OpenAI Error:", e)
        return None

# Comprehensive Local Knowledge Base (Guarantees exact answers for all questions & buttons)
FAQ_LIST = [
    {
        "keys": ["10", "स्तंभ", "pillar", "विजन", "vision", "उद्देश्य"],
        "answer": (
            "<b>🕉️ ई-आश्रम के 10 पवित्र स्तंभ (10 Vision Pillars):</b><br/><br/>"
            "1. <b>डिजिटल साक्षरता:</b> हर ग्रामीण बच्चे के लिए कंप्यूटर, इंटरनेट और कोडिंग शिक्षा।<br/>"
            "2. <b>गुरुकुल व आध्यात्मिकता:</b> नैतिक संस्कार, ध्यान, योग और 'किताबों का बगीचा' लाइब्रेरी।<br/>"
            "3. <b>आत्मनिर्भर भारत:</b> युवाओं के लिए सॉफ्टवेयर विकास, AI और स्किल ट्रेनिंग।<br/>"
            "4. <b>महिला सशक्तिकरण:</b> ग्रामीण महिलाओं के लिए डिजिटल कौशल व ई-कॉमर्स स्वरोजगार।<br/>"
            "5. <b>अन्नपूर्णा रसोई:</b> जरूरतमंदों व छात्रों के लिए निःशुल्क शुद्ध शाकाहारी भोजन।<br/>"
            "6. <b>बुजुर्ग गरिमा केंद्र:</b> वरिष्ठ नागरिकों के लिए सम्मानजनक निवास, देखभाल व सहायता।<br/>"
            "7. <b>वेदलक्षणा गौशाला:</b> तकनीक (IoT) से गौ-वंश संरक्षण व पंचगव्य उद्यमिता।<br/>"
            "8. <b>पक्षी व जीव देखभाल:</b> पक्षियों के लिए सुरक्षित दाना, पानी और घोंसले।<br/>"
            "9. <b>हर्बल गार्डन:</b> ब्राह्मी, तुलसी, शतावरी जैसी औषधियों की जैविक खेती।<br/>"
            "10. <b>CSC+ सहायता केंद्र:</b> सभी सरकारी योजनाओं का गाँव में ही आसान समाधान।"
        )
    },
    {
        "keys": ["csc", "सरकारी", "योजना", "सेवा", "आधार", "राशन", "पेंशन", "आय", "जाति", "निवास", "उद्यम"],
        "answer": (
            "<b>🏛️ CSC+ सामाजिक सेवा केंद्र (Single Window System):</b><br/><br/>"
            "ई-आश्रम केंद्रों पर गाँव के लोगों को एक ही छत के नीचे सभी सरकारी सुविधाएँ मिलेंगी:<br/>"
            "• आय, जाति, निवास प्रमाण पत्र<br/>"
            "• आधार व आयुष्मान कार्ड सहायता<br/>"
            "• पेंशन, किसान सम्मान निधि व युवा योजनाएँ<br/>"
            "• उद्यम रजिस्ट्रेशन व डिजिटल सिग्नेचर (DSC)"
        )
    },
    {
        "keys": ["संस्थापक", "founder", "मालिक", "owner", "अनुराग", "गोविंद", "govind", "anurag"],
        "answer": (
            "<b>🌸 ई-आश्रम के संस्थापक एवं प्रेरणा स्रोत:</b><br/><br/>"
            "• <b>संस्थापक:</b> अनुराग शुक्ला (Adv. Govind Shukla)<br/>"
            "• <b>संस्था:</b> शिवाय ऑफिस एंड एसोसिएट (Shivay Office & Associate)<br/>"
            "• <b>स्थान:</b> L.I.G. C-601, बर्रा-8, कानपुर नगर, उत्तर प्रदेश (208027)<br/>"
            "• <b>संपर्क नंबर:</b> 8 2 9 9 2 3 8 2 2 7 (+91-8299238227)<br/>"
            "• <b>ऑफिशियल वेबसाइट:</b> e-ashram.org"
        )
    },
    {
        "keys": ["संपर्क", "contact", "फोन", "mobile", "number", "पता", "address", "location"],
        "answer": (
            "<b>📞 ई-आश्रम संपर्क विवरण:</b><br/><br/>"
            "• <b>मोबाइल नंबर:</b> 8 2 9 9 2 3 8 2 2 7 (82992-38227)<br/>"
            "• <b>ईमेल:</b> govindshukla436@gmail.com<br/>"
            "• <b>कार्यालय:</b> शिवाय ऑफिस एंड एसोसिएट, LIG C-601, बर्रा-8, कानपुर नगर, उत्तर प्रदेश<br/>"
            "• <b>वेबसाइट:</b> e-ashram.org"
        )
    },
    {
        "keys": ["खड़गपुर", "khadagpur", "कानपुर", "मॉडल", "3d", "डिजाइन", "दीवार", "wall"],
        "answer": (
            "<b>🏡 खड़गपुर (कानपुर) मॉडल केंद्र की खासियत:</b><br/><br/>"
            "• यह ई-आश्रम का पहला भौतिक केंद्र है।<br/>"
            "• <b>जीरो ब्रिक वॉल कॉन्सेप्ट:</b> बाहरी सुरक्षा के लिए पक्की ईंट की दीवार नहीं होगी, बल्कि प्राकृतिक हर्बल पौधों की बाड़ (Hedges), बांस की फेंसिंग और खुले मेहराबदार द्वार होंगे।<br/>"
            "• इसमें हाई-टेक कंप्यूटर लैब, 'किताबों का बगीचा' लाइब्रेरी, अन्नपूर्णा रसोई और गौशाला शामिल है।"
        )
    },
    {
        "keys": ["केंद्र", "10001", "10,001", "फ्रेंचाइजी", "franchise", "लोई", "loi", "शुरू", "खोले"],
        "answer": (
            "<b>🚩 10,001 ई-आश्रम केंद्र नेटवर्क योजना:</b><br/><br/>"
            "• हमारा महा-संकल्प उत्तर प्रदेश और पूरे भारत के गाँवों में 10,001 ई-आश्रम केंद्र स्थापित करना है।<br/>"
            "• हर केंद्र पर कंप्यूटर ट्रेनिंग, इंटरनेट, सरकारी सुविधाएँ (CSC) और संस्कार शिक्षा दी जाएगी।<br/>"
            "• यदि आप अपने क्षेत्र में ई-आश्रम केंद्र खोलना चाहते हैं, तो शिवाय ऑफिस (8299238227) से संपर्क करें।"
        )
    },
    {
        "keys": ["गौ", "गाय", "gaushala", "नंदी", "पंचगव्य", "पशु"],
        "answer": (
            "<b>🐄 वेदलक्षणा गौ-सेवा एवं संवर्धन:</b><br/><br/>"
            "• ई-आश्रम में गौ-वंश की सुरक्षा और संवर्धन को प्राथमिकता दी गई है।<br/>"
            "• आधुनिक तकनीक (IoT) से गौशाला प्रबंधन, गौ-विज्ञान डिजिटल लाइब्रेरी और पंचगव्य से स्वरोजगार का प्रशिक्षण दिया जाएगा।"
        )
    },
    {
        "keys": ["रसोई", "भोजन", "खाना", "अन्नपूर्णा", "food", "kitchen"],
        "answer": (
            "<b>🍲 अन्नपूर्णा रसोई सेवा:</b><br/><br/>"
            "ई-आश्रम केंद्रों में पढ़ने वाले बच्चों, वृद्धजनों और जरूरतमंदों के लिए निःशुल्क शुद्ध शाकाहारी और पौष्टिक भोजन की व्यवस्था रहती है।"
        )
    },
    {
        "keys": ["किताब", "लाइब्रेरी", "library", "पढ़ाई", "पुस्तक", "गुरुकुल"],
        "answer": (
            "<b>📚 'किताबों का बगीचा' लाइब्रेरी व गुरुकुल:</b><br/><br/>"
            "यहाँ बच्चों को आधुनिक विषयों के साथ-साथ नैतिक मूल्य, योग, ध्यान और सांस्कृतिक ग्रंथों का नि:शुल्क अध्ययन कराया जाता है।"
        )
    },
    {
        "keys": ["महिला", "women", "सशक्तिकरण", "रोजगार"],
        "answer": (
            "<b>🌺 ग्रामीण महिला सशक्तिकरण:</b><br/><br/>"
            "ग्रामीण महिलाओं को कंप्यूटर, डिजिटल आर्ट, हस्तशिल्प और ई-कॉमर्स का प्रशिक्षण देकर उन्हें घर बैठे स्वावलंबी बनाया जाता है।"
        )
    },
    {
        "keys": ["बुजुर्ग", "वृद्ध", "senior", "ओल्ड"],
        "answer": (
            "<b>👴 बुजुर्ग गरिमा केंद्र:</b><br/><br/>"
            "वरिष्ठ नागरिकों के लिए सम्मानजनक निवास, स्वास्थ्य देखभाल, भजन-कीर्तन और डिजिटल सहायता केंद्र की व्यवस्था है।"
        )
    },
    {
        "keys": ["ई-आश्रम", "e-ashram", "क्या है", "about", "परिचय"],
        "answer": (
            "<b>🕉️ ई-आश्रम (e-Ashram) महा-संगम परिचय:</b><br/><br/>"
            "ई-आश्रम ग्रामीण भारत के उत्थान की एक ऐतिहासिक पहल है। यह डिजिटल इंडिया, आत्मनिर्भर भारत और कौशल विकास मिशन को प्राचीन गुरुकुल परंपरा व गौ-सेवा के साथ जोड़ता है। इसका उद्देश्य 10,001 केंद्रों के माध्यम से गाँव-गाँव को समृद्ध और डिजिटल बनाना है।"
        )
    }
]

def generate_ai_response(user_msg: str) -> str:
    msg = user_msg.lower().strip()
    
    # 1. Greetings
    if any(k in msg for k in ["नमस्ते", "hello", "hi", "राधे", "pranam", "जय", "राम"]):
        return (
            "राधे राधे! 🌸 आपका ई-आश्रम में हार्दिक स्वागत है।<br/>"
            "मैं आपका प्यारा ई-आश्रम डिजिटल मित्र हूँ। 😊<br/>"
            "आप मुझसे हमारे आश्रम, 10 विजन स्तंभों, खड़गपुर केंद्र, गौ-सेवा या सरकारी सेवाओं के बारे में कुछ भी पूछ सकते हैं।"
        )

    # 2. Check Local Knowledge Base First (Guarantees instant accuracy for known topics & buttons)
    for faq in FAQ_LIST:
        if any(k in msg for k in faq["keys"]):
            return faq["answer"]

    # 3. Call External LLM API if Key is Available
    gemini_key = os.environ.get("GEMINI_API_KEY")
    openai_key = os.environ.get("OPENAI_API_KEY")

    if gemini_key:
        llm_reply = call_gemini_api(user_msg, gemini_key)
        if llm_reply:
            return llm_reply.replace("\n", "<br/>")

    if openai_key:
        llm_reply = call_openai_api(user_msg, openai_key)
        if llm_reply:
            return llm_reply.replace("\n", "<br/>")

    # 4. Friendly Default Reply
    return (
        f"आपकी जिज्ञासा <b>'{user_msg}'</b> के लिए धन्यवाद! 🙏<br/><br/>"
        "ई-आश्रम का उद्देश्य ग्रामीण भारत में तकनीक, संस्कार और सेवा का संगम बनाना है।<br/>"
        "आप मुझसे नीचे दिए गए विषयों के बारे में आसानी से पूछ सकते हैं:<br/>"
        "• <b>10 विजन स्तंभ</b><br/>"
        "• <b>CSC+ सरकारी सेवाएँ</b><br/>"
        "• <b>संस्थापक व संपर्क (फोन नंबर)</b><br/>"
        "• <b>खड़गपुर 3D मॉडल केंद्र</b><br/>"
        "• <b>गौ-सेवा व अन्नपूर्णा रसोई</b>"
    )

@app.get("/", response_class=HTMLResponse)
async def get_index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.post("/api/chat")
async def chat_endpoint(payload: ChatRequest):
    reply = generate_ai_response(payload.message)
    return JSONResponse({"reply": reply})