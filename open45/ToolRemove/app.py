import asyncio
import re
import os
import edge_tts
from pydub import AudioSegment
import gradio as gr

# កំណត់សំឡេង Edge TTS ភាសាខ្មែរ
VOICE_FEMALE = "km-KH-SreymomNeural"  # សំឡេងស្រី
VOICE_MALE = "km-KH-PisethNeural"      # សំឡេងប្រុស

def time_to_ms(time_str):
    """បំប្លែងម៉ោង (00:02.83) ទៅជា Milliseconds"""
    time_str = time_str.replace(',', '.').strip()
    parts = time_str.split(':')
    if len(parts) == 3:
        h, m, s = parts
        return int((int(h) * 3600 + int(m) * 60 + float(s)) * 1000)
    elif len(parts) == 2:
        m, s = parts
        return int((int(m) * 60 + float(s)) * 1000)
    else:
        return int(float(parts[0]) * 1000)

async def generate_speech_file(text, voice, rate_str, output_path):
    """បង្កើត File សំឡេងតាមរយៈ Edge TTS"""
    communicate = edge_tts.Communicate(text, voice, rate=rate_str)
    await communicate.save(output_path)

async def process_dubbing_async(script_text):
    if not script_text.strip():
        return None

    lines = script_text.strip().split('\n')
    parsed_segments = []
    max_video_end_ms = 0

    # ១. Parse Script និងស្វែងរក Time ដើម និង Time ចុងក្រោយបង្អស់នៃវីដេអូ
    for line in lines:
        line = line.strip()
        if not line or line.startswith("ND") or line.startswith("START"):
            continue

        times = re.findall(r'\d{2}:\d{2}(?::\d{2})?(?:[.,]\d+)?', line)
        if len(times) < 2:
            continue

        start_ms = time_to_ms(times[0])
        end_ms = time_to_ms(times[1])
        target_duration_ms = max(400, end_ms - start_ms)

        if end_ms > max_video_end_ms:
            max_video_end_ms = end_ms

        # កំណត់សំឡេង ប្រុស ឬ ស្រី
        voice = VOICE_MALE
        if 'ស្រី' in line or '[F]' in line or '👩' in line or '[FEMALE]' in line.upper():
            voice = VOICE_FEMALE
        elif 'ប្រុស' in line or '[M]' in line or '👨' in line or '[MALE]' in line.upper():
            voice = VOICE_MALE

        # សម្អាតអត្ថបទ
        clean_text = line
        for t in times:
            clean_text = clean_text.replace(t, '')
        clean_text = re.sub(r'\[.*?\]|👩|👨|ស្រី|ប្រុស|SPEAKER|TRANSLATE KHMER', '', clean_text).strip()
        clean_text = clean_text.lstrip('-').strip()

        if clean_text:
            parsed_segments.append((start_ms, end_ms, target_duration_ms, voice, clean_text))

    if not parsed_segments:
        return None

    # បង្កើត Audio Background ទទេ ដែលមានប្រវែងប្រាកដប្រជាស្មើនឹង max_video_end_ms
    master_audio = AudioSegment.silent(duration=max_video_end_ms)

    # ២. បង្កើតសំឡេង សារ៉េល្បឿន និងកាត់តម្រឹមឱ្យត្រូវតាម Window Time ដាច់ខាត
    for idx, (start_ms, end_ms, target_duration_ms, voice, text) in enumerate(parsed_segments):
        temp_file = f"temp_{idx}.mp3"
        
        try:
            # បង្កើតសំឡេងធម្មតជាមុន
            await generate_speech_file(text, voice, "+0%", temp_file)
            
            if os.path.exists(temp_file) and os.path.getsize(temp_file) > 0:
                speech_segment = AudioSegment.from_file(temp_file)
                actual_duration_ms = len(speech_segment)

                # បើប្រយោគវែងជាងពេលដែលគេឱ្យ -> បង្កើនល្បឿន
                if actual_duration_ms > target_duration_ms:
                    speed_factor = actual_duration_ms / target_duration_ms
                    rate_percent = int((speed_factor - 1.0) * 100)
                    rate_percent = min(rate_percent, 90) # បង្កើនបានរហូតដល់ +90%
                    rate_str = f"+{rate_percent}%"

                    os.remove(temp_file)
                    await generate_speech_file(text, voice, rate_str, temp_file)
                    speech_segment = AudioSegment.from_file(temp_file)

                # បើនៅតែលើស Time Window (end_ms) -> កាត់សំឡេងកុំឱ្យលៀនទៅរំខានប្រយោគបន្ទាប់
                if len(speech_segment) > target_duration_ms:
                    speech_segment = speech_segment[:target_duration_ms]

                # បញ្ចូលសំឡេងទៅក្នុង Master Audio
                master_audio = master_audio.overlay(speech_segment, position=start_ms)
                os.remove(temp_file)

        except Exception as e:
            print(f"Error processing line {idx}: {e}")
            if os.path.exists(temp_file):
                os.remove(temp_file)

    # ៣. កាត់ Master Audio ឱ្យស្មើនឹង max_video_end_ms ដាច់ខាត (ការពារកុំឱ្យលើសនាទី)
    master_audio = master_audio[:max_video_end_ms]

    output_file = "Dubbed_Audio_Output.mp3"
    master_audio.export(output_file, format="mp3")
    
    return output_file

def process_dubbing(script_text):
    return asyncio.run(process_dubbing_async(script_text))

# Interface Gradio - UI Clean & Simple
custom_css = """
footer {visibility: hidden}
.gradio-container {min-height: 0px !important;}
"""

with gr.Blocks(title="AI Dubbing Tool", css=custom_css) as demo:
    script_input = gr.Textbox(
        label="Paste Gemini Script ទីនេះ", 
        lines=12, 
        placeholder="START END SPEAKER TRANSLATE KHMER\n00:00.00 00:02.80 [M] ..."
    )
    
    generate_btn = gr.Button("Generate Full Dubbed Audio (MP3)", variant="primary")
    
    audio_output = gr.Audio(label="File សំឡេងដែលទទួលបាន (MP3)", type="filepath")

    generate_btn.click(
        fn=process_dubbing,
        inputs=[script_input],
        outputs=[audio_output]
    )

demo.queue().launch()
