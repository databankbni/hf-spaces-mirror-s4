import gradio as gr
from transformers import pipeline

# مدل ASR
# model = pipeline(
#     "automatic-speech-recognition",
#     model="jonatasgrosman/wav2vec2-large-xlsr-53-persian"
# )


# # مسیر فایل صوتی که کنار app.py قرار دارد
# audio_paths = ["قرعه کشی.mp3"]


# # پردازش فایل
# transcriptions = model(audio_paths[0])["text"]



# pipe = pipeline(
#     "automatic-speech-recognition",
#     model="nezamisafa/whisper-persian-v4"
# )

# result = pipe("بیمه سامان.mp3")

# from transformers import pipeline

# # pipe = pipeline("automatic-speech-recognition", model="Neurai/Qwen3-ASR-1.7B-Persian")
# pipe = pipeline("automatic-speech-recognition", model="Reza2kn/Shenava-Koochik-v1.0")
# result = pipe("بیمه سامان.mp3")


# # import nemo.collections.asr as nemo_asr

# # # بارگذاری مدل از Hugging Face
# # model = nemo_asr.models.ASRModel.from_pretrained("MohammadGholizadeh/parakeet-ctc-1.1b-persian.nemo")

# # # پیاده‌سازی روی یک فایل صوتی


# # result = model.transcribe(["بیمه سامان.mp3"])
# # print(result[0])

# # print(transcriptions[0])

# def transcribe():
#     # print(result["text"])
    
#     return result["text"]

# demo = gr.Interface(
#     fn=transcribe,
#     inputs=[],
#     outputs="text",
#     title="Persian STT Test"
# )

# demo.launch()
import gradio as gr
import torch
import librosa
from transformers import Wav2Vec2Processor, Wav2Vec2ForCTC

model_id = "jonatasgrosman/wav2vec2-large-xlsr-53-persian"
audio_path = "قرعه کشی.mp3"

processor = Wav2Vec2Processor.from_pretrained(model_id)
model = Wav2Vec2ForCTC.from_pretrained(model_id)

def transcribe_fixed_file():
    audio, sr = librosa.load(audio_path, sr=16000, mono=True)
    inputs = processor(audio, sampling_rate=16000, return_tensors="pt", padding=True)

    with torch.no_grad():
        logits = model(inputs.input_values).logits

    pred_ids = torch.argmax(logits, dim=-1)
    text = processor.batch_decode(pred_ids)[0]
    return text

demo = gr.Interface(
    fn=transcribe_fixed_file,
    inputs=[],
    outputs="text",
    title="Persian ASR",
    description="Transcription of the built-in audio file."
)

demo.launch()

