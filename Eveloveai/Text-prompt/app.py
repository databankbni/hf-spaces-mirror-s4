import gradio as gr
import requests
import urllib.parse

def get_scene_prompts(story, style, camera):
    # System instruction ကို အတိုချုပ်လိုက်သည် (Server ပိုမြန်လာအောင်)
    system = (
        "You are a Cinematic Director. Segment story into visual scenes. "
        "Apply context: Void/Nothingness = Minimalist/Atmospheric. "
        "Characters = Physical/Biological. Objects = Textural. "
        "Format: [Scene X]: Title - [Role] - [Visuals/Lighting]"
    )
    
    # Prompt ကို အဓိကဇာတ်လမ်းနဲ့ တွဲပြီး ပို့ပါ
    query = f"Story: {story}. Style: {style}. Camera: {camera}."
    
    # URL တည်ဆောက်ခြင်း
    encoded_query = urllib.parse.quote(query)
    encoded_system = urllib.parse.quote(system)
    
    # Pollinations API (Timeout ကို 90 စက္ကန့်အထိ တိုးထားသည်)
    url = f"https://text.pollinations.ai/{encoded_query}?system={encoded_system}&model=openai"
    
    try:
        response = requests.get(url, timeout=90)
        if response.status_code == 200:
            return response.text
        else:
            return f"Error: Status {response.status_code}. Please try again."
    except Exception as e:
        return f"Error: {str(e)}"

# Gradio UI
demo = gr.Interface(
    fn=get_scene_prompts,
    inputs=[
        gr.Textbox(label="ဇာတ်လမ်းကို ထည့်သွင်းပါ", lines=5),
        gr.Dropdown(["Realistic", "Cinematic", "Fantasy", "Anime"], label="Style"),
        gr.Dropdown(["Close-up", "Wide-shot", "Drone-view", "POV"], label="Camera Angle")
    ],
    outputs=gr.Textbox(label="AI Director Output", lines=20),
    title="AI Cinematic Director"
)

if __name__ == "__main__":
    demo.launch()
