import gradio as gr

# The logic function (Dummy data for testing)
def respond(question):
    answer = f"This is a generated response based on the knowledge base for your question: '{question}'."
    sources = "1. University Admission Guide 1446H.\n2. Admission and Registration Deanship."
    return answer, sources

# Building the UI
with gr.Blocks(theme=gr.themes.Monochrome()) as demo:
    gr.Markdown("# University Admission Guide")
    gr.Markdown("Grounded answers from the University Admission Guide knowledge base (MiniLM + FAISS + Qwen2.5).")
    
    with gr.Row():
        # Left Column (User Inputs)
        with gr.Column():
            user_input = gr.Textbox(label="Ask about university admission", placeholder="Type your question here...")
            
            with gr.Row():
                clear_btn = gr.ClearButton(value="Clear")
                submit_btn = gr.Button("Submit", variant="primary")
                
        # Right Column (System Outputs)
        with gr.Column():
            answer_output = gr.Textbox(label="Answer", interactive=False, lines=8)
            sources_output = gr.Textbox(label="Sources", interactive=False, lines=4)

    # Adding the Examples at the bottom
    gr.Examples(
        examples=[
            "What are the general admission requirements?",
            "What is the minimum qualifying percentage for health specialties?",
            "What is the minimum weighted percentage for diploma programs?",
            "What specialties are included under Engineering?",
            "Is there an age limit for applicants?"
        ],
        inputs=user_input
    )

    # Button Clicks & Enter Key Actions
    submit_btn.click(fn=respond, inputs=user_input, outputs=[answer_output, sources_output])
    user_input.submit(fn=respond, inputs=user_input, outputs=[answer_output, sources_output])
    clear_btn.add([user_input, answer_output, sources_output])

# Launch the app
demo.launch()