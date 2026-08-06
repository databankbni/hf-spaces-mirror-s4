---
license: mit
title: omin1
sdk: gradio
emoji: 🚀
colorFrom: red
colorTo: red
---
# 🌁 OmniVoice Hugging Face Space Bridge Setup Guide

यह गाइड आपको अपना खुद का **Hugging Face Space** बनाने और उसे एक **Voice Bank (आवाज तिजोरी)** के रूप में सेटअप करने में मदद करेगी। इससे आपको बार-बार भारी ऑडियो फाइलें अपलोड नहीं करनी पड़ेंगी, और वॉयस जनरेशन की स्पीड बहुत तेज (2x Fast) हो जाएगी।

---

## 🛠️ Hugging Face पर Space कैसे बनाएं?

1. **Hugging Face** पर लॉगिन करें या एक नया अकाउंट बनाएं: [https://huggingface.co/](https://huggingface.co/)
2. ऊपर दाईं ओर **"+" (New)** बटन पर क्लिक करें और **"Space"** चुनें।
3. **Space Name** में कोई भी नाम डालें (उदा. `my-voice-bridge`).
4. **SDK** में **"Gradio"** को सेलेक्ट करें।
5. **Space Hardware** को **"CPU Basic (Free)"** पर ही रहने दें (इसके लिए किसी पैसे या GPU की जरूरत नहीं है)।
6. **Public / Private**: आप इसे अपनी पसंद के अनुसार रख सकते हैं।
7. नीचे **"Create Space"** बटन पर क्लिक करें।

---

## 📂 Files अपलोड और फोल्डर स्ट्रक्चर

जब आपका Space बन जाए, तो आपको उसमें निम्नलिखित फाइलें रखनी हैं। आप इसे डायरेक्ट Hugging Face के UI (Files and versions tab -> Add file) से अपलोड कर सकते हैं:

### 1. Repository Files
* `app.py` (यहाँ से कोड कॉपी करें)
* `requirements.txt` (यहाँ से कॉपी करें)
* `voices.json` (यह आपकी आवाजों की लिस्ट है)

### 2. Audio Files Folder (आवाजों की फाइल्स)
* आपको अपने Space में एक **`audios`** नाम का फोल्डर बनाना होगा।
* इस फोल्डर के अंदर आप अपनी आवाजों की `.wav` या `.mp3` रिकॉर्डिंग फाइलें डालेंगे।
* **फाइल पाथ इस तरह दिखेगा:**
  * `audios/modiji.wav`
  * `audios/amitabh.wav`

---

## 📝 voices.json को कैसे एडिट करें?

`voices.json` फाइल के अंदर आपको अपनी सभी फाइलों का नाम और उनका **Ref Text** (जो उन्होंने बोला है) लिखना होगा।

**उदाहरण:**
```json
{
  "modiji": {
    "name": "Modiji Voice",
    "filename": "modiji.wav",
    "ref_text": "अपनी आवाज़ क्लोन करने के लिए पाँच से दस सेकंड का साफ ऑडियो रिकॉर्ड करें।"
  },
  "amitabh": {
    "name": "Amitabh Bachchan",
    "filename": "amitabh.wav",
    "ref_text": "देवियों और सज्जनों नमस्कार।"
  }
}
```

> ⚠️ **नोट:** `filename` बिल्कुल वैसा ही होना चाहिए जो फाइल आपने `audios/` फोल्डर में डाली है (उदा. `modiji.wav`), और `ref_text` में बिल्कुल वही शब्द होने चाहिए जो ऑडियो में बोले गए हैं।

---

## 🔗 इस ऐप में अपना Space कैसे कनेक्ट करें?

1. अपना Space पब्लिश करने के बाद, उसका URL कॉपी करें (उदा. `username/my-voice-bridge`).
2. इस वॉयस स्टूडियो ऐप को खोलें।
3. ऊपर **"Connection Rules" (कनेक्शन सेटिंग्स)** पर क्लिक करें।
4. **Custom HF Space Path** में अपना Space path (`username/my-voice-bridge`) डाल दें!
5. बस! अब वॉयस जनरेशन बिल्कुल आपके सुरक्षित Space के माध्यम से आपके कस्टमाइज्ड वॉयस बैंक का इस्तेमाल करके चलेगा!

🚀 **Speed Benefits:** इससे ऑडियो सीधे Hugging Face के सर्वर पर ही प्रोसेस होगा जिससे आपका इंटरनेट डेटा बचेगा और स्पीड दोगुनी हो जाएगी!