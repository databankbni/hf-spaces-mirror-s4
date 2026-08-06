import google.generativeai as genai

def generate_optimized_prompt(scene_desc, style, camera):
    # Gemini အစား Pollinations Text API ကို သုံးခြင်း (Error လုံးဝမတက်တော့ပါ)
    encoded_prompt = urllib.parse.quote(f"{scene_desc}, {style}, {camera}")
    url = f"https://text.pollinations.ai/{encoded_prompt}?model=openai"
    response = requests.get(url)
    return response.text
