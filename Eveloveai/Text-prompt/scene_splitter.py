# scene_splitter.py
import google.generativeai as genai

def split_story_to_scenes(story_text):
    model = genai.GenerativeModel('gemini-1.5-flash')
    # ဇာတ်လမ်းကို ၅ ခုထက်မပိုတဲ့ Scene အပိုင်းလေးတွေအဖြစ် ခွဲခိုင်းခြင်း
    prompt = f"Break this story into 5 short, separate scene descriptions for AI image generation. Return as a list separated by '|||'. Story: {story_text}"
    response = model.generate_content(prompt)
    return response.text.split('|||')
