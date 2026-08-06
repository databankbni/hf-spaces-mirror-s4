import gradio as gr

PRESETS = {
    "サンプル１": "examples/sample1sr.opus",
    "サンプル２": "examples/sample2sr.opus",
    "サンプル３": "examples/sample3sr.opus",
    "サンプル４": "examples/sample4sr.opus",
    "サンプル５": "examples/sample5sr.opus",
    "Whispers A006": "examples/A006.opus",
    "Whispers B011": "examples/B011.opus",
    "Whispers C006": "examples/C006.opus",
    "Whispers D002": "examples/D002.opus",
    "Whispers E007": "examples/E007.opus",
    "Whispers F004": "examples/F004.opus",
    "Whispers G009": "examples/G009.opus",
}
REFERENCE_TXT = "事業を 継続 しながら、事業が 依拠 して いる 不動産を、切り売り して いく ことなど 非現実的な のだ。"
INFER_TXT ="チップが、グラスひとつの 中の 十セントで あれば、\nウェイトレスは 次の 客に 備えて、\n\
急いで テーブルを 片付けようと して グラスを 持ち上げ、\n水が こぼれだし、事は おしまいと いう ことに なろう。" 
MAX_OPTIONS = 6
MAX_FILE_SIZE = "6mb"

from gsv_tts import TTS
tts = TTS()
tts.load_gpt_model("models/NiteBuzz.ckpt")
tts.load_sovits_model("models/NiteBuzz.pth")
tts.init_language_module("ja")

def InferVoice(preset,target):
  ref = PRESETS[preset]

  audio = tts.infer(
      spk_audio_path=ref,
      prompt_audio_path=ref,
      prompt_audio_text=REFERENCE_TXT,
      text=target,
  )
  return (audio.samplerate, audio.audio_data)

def InferVoice_c(ref_c, ref_txt_c, target_c, option_c, speed_c):
    if ref_c is None:
        raise gr.Error("リファレンス音声を指定してください")

    files = files_to_paths(option_c)
    spk = ref_c if not files else {f: 1.0 / len(files[:MAX_OPTIONS]) for f in files[:MAX_OPTIONS]}

    audio = tts.infer(
        spk_audio_path=spk,
        prompt_audio_path=ref_c,
        prompt_audio_text=ref_txt_c,
        speed=speed_c,
        text=target_c,
    )

    return audio.samplerate, audio.audio_data

def GetRef(preset):
    return PRESETS[preset]

def files_to_paths(files):
    if not files:
        return None
    return [getattr(f, "name", f) for f in files]

with gr.Blocks() as demo:
    gr.Markdown(f"""
    # NiteBuzz Demo
    ## ささやき特化 Text-to-Speech
    GPT-SoVITS によるゼロショットクローニングでテキストを読み上げます。ささやき声に特化させたモデルです。
    """)
    with gr.Tab(label="プリセット"):
      preset = gr.Dropdown(
        choices=list(PRESETS.keys()),
        value="サンプル１",
        label="プリセット"
      )
      ref_audio = gr.Audio(
        label="リファレンス音声（編集不可）",
        value=PRESETS["サンプル１"],
        interactive=False
      )
      gr.Textbox(
        label = "リファレンス音声のテキスト（編集不可）",
        value = REFERENCE_TXT,
        interactive=False
      )
      target = gr.Textbox(
        value=INFER_TXT,
        label="生成テキスト",
        max_length=200,
        lines=4
      )
      btn = gr.Button("ささやき声を生成")
      out = gr.Audio(label="生成音声")

      preset.change(
        fn=GetRef,
        inputs=preset,
        outputs=ref_audio
      )
      btn.click(
         fn=InferVoice,
         inputs=[preset, target],
         outputs=out
      )
    with gr.Tab(label="カスタム"):
      ref_au_c = gr.Audio(
        label="リファレンス音声：3〜10秒の音声を準備してください",
        type="filepath",
        sources=["upload", "microphone"]
      )
      ref_txt_c = gr.Textbox(
        label="リファレンス音声のテキスト：音声と同じ内容を入力してください",
        max_length=200
      )
      target_c = gr.Textbox(
        label="生成テキスト",
        max_length=200,
        lines=4
      )
      with gr.Accordion("アドバンス", open=False):
          option_c = gr.File(
            label="オプション（最大 %d）：複数の音声ファイルから声色を混ぜることができます。近いささやき声と混ぜることで、対象の人物のささやき声を作り出せるかもしれません。" % MAX_OPTIONS,
            file_count="multiple",
            file_types=[".wav", ".mp3", ".opus", ".ogg", ".flac", ".m4a"]
          )
          speed_c = gr.Slider(
            minimum=0.6,
            maximum=1.65,
            value=1.0,
            step=0.05,
            label="話速"
        )
      btn_c = gr.Button("ささやき声を生成") 
      out_c = gr.Audio(label="生成音声")
      btn_c.click(
         fn=InferVoice_c,
         inputs=[ref_au_c, ref_txt_c, target_c, option_c, speed_c],
         outputs=out_c
      )

demo.queue().launch(
  max_file_size=MAX_FILE_SIZE,
  server_name="0.0.0.0", server_port=7860
)
