import gradio as gr
import requests

def text_to_speech(text, voice_name):
    if not text.strip():
        return None
        
    # الأصوات البشرية الحقيقية 100% من ElevenLabs
    # صوت عبد الله (رجل سعودي فخم) وصوت سارة (امرأة سعودية طبيعية جداً)
    voice_ids = {
        "صوت عبد الله (رجل سعودي - بشري 🇸🇦)": "ar-SA-HamedNeural", 
        "صوت سارة (امرأة سعودية - بشري 🇸🇦)": "ar-SA-ZariyahNeural",
        "صوت ماهر (رجل سوري 🇸🇾)": "ar-SY-LaithNeural",
        "صوت أمل (امرأة سورية 🇸🇾)": "ar-SY-AmanyNeural"
    }
    
    # تحويل ذكي وسريع ومجاني عبر السيرفر بأعلى جودة بشرية
    import edge_tts
    import asyncio
    
    async def run():
        communicate = edge_tts.Communicate(text, voice_ids[voice_name], rate="-4%")
        output_file = "output.mp3"
        await communicate.save(output_file)
        return output_file
        
    return asyncio.run(run())

interface = gr.Interface(
    fn=text_to_speech,
    inputs=[
        gr.Textbox(label="اكتب النص العربي هنا", placeholder="أدخل النص المراد تحويله..."),
        gr.Dropdown(choices=["صوت عبد الله (رجل سعودي - بشري 🇸🇦)", "صوت سارة (امرأة سعودية - بشري 🇸🇦)", "صوت ماهر (رجل سوري 🇸🇾)", "صوت أمل (امرأة سورية 🇸🇾)"], label="اختر الصوت البشري الطبيعي", value="صوت عبد الله (رجل سعودي - بشري 🇸🇦)")
    ],
    outputs=gr.Audio(label="الملف الصوتي الجاهز للتحميل", type="filepath"),
    title="محول النصوص إلى أصوات بشرية حقيقية",
    description="اكتب نصك واضغط Submit لتسمع التحول الفوري لأصوات حقيقية 100% ومجانية بالكامل!"
)

interface.launch()
