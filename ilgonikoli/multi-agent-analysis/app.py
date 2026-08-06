import gradio as gr
import config # load .env
from core.graph import build_graph

def run_analysis(topic):
    graph = build_graph()
    initial_state = {
        "topic": topic,
        "research_data": "",
        "synthesis": "",
        "editor_feedback": "",
        "revision_count": 0,
        "final_report": None
    }
    
    final_state = None
    # Graph stream'ini izliyoruz
    for output in graph.stream(initial_state):
        for key, value in output.items():
            final_state = value
            
    if final_state and final_state.get("final_report"):
        report = final_state["final_report"]
        
        from tools.export import generate_docx_report
        import tempfile
        
        docx_bytes = generate_docx_report(report, topic)
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".docx")
        temp_file.write(docx_bytes.getvalue())
        temp_file.close()
        
        return report.model_dump_json(indent=2), temp_file.name
    else:
        feedback = final_state.get("editor_feedback", "Bilinmeyen hata.") if final_state else "Hata."
        return f"Baş editör onaylı bir analiz raporu oluşturamadı.\nSon Geri Bildirim: {feedback}", None

# Gradio Arayüzü Tasarımı
with gr.Blocks(title="Multi-Agent Araştırma Ağı") as demo:
    gr.Markdown("# 🤖 Multi-Agent Araştırma ve Analiz Ağı")
    gr.Markdown("Bu uygulama, Araştırmacı, Sentezci Analist ve Baş Editör ajanlarını kullanarak girdiğiniz konu hakkında derinlemesine bir analiz raporu oluşturur.")
    
    with gr.Row():
        topic_input = gr.Textbox(label="Araştırılacak Konu", value="Türkiye'de asgari ücretle yaşamak", placeholder="Örn: Yapay zekanın eğitime etkisi...")
        analyze_btn = gr.Button("Analizi Başlat", variant="primary")
        
    with gr.Row():
        output_json = gr.Code(label="🏆 Nihai Analiz Raporu (JSON)", language="json", interactive=False)
        output_file = gr.File(label="📄 Raporu İndir (Word / DOCX)")
        
    analyze_btn.click(
        fn=run_analysis,
        inputs=[topic_input],
        outputs=[output_json, output_file]
    )

if __name__ == "__main__":
    demo.launch(share=False, theme=gr.themes.Monochrome())
