import torch
import gradio as gr
import platform
import tokenizers
import transformers
from transformers import (
    T5ForConditionalGeneration,
    AutoTokenizer,
)
import os
import json

# ==========================================================
# Model Configuration
# ==========================================================
MODEL_DIR = "chormi/tangkhul-byt5"
MODEL_REVISION = os.environ.get(
    "MODEL_REVISION",
    "f21a5bcd7c358419b9a6d9ce7c68094f4046fcc6",
)
PROMPT_TEMPLATE = "translate Tangkhul to English: {source}"
MAX_INPUT_LEN = 512
MAX_NEW_TOKENS = 256

RUNTIME_VERSIONS = {
    "python": platform.python_version(),
    "torch": torch.__version__,
    "transformers": transformers.__version__,
    "tokenizers": tokenizers.__version__,
    "gradio": gr.__version__,
}
print("Runtime versions: " + json.dumps(RUNTIME_VERSIONS, sort_keys=True))

# ==========================================================
# Load Model
# ==========================================================
print("Loading tokenizer...")
tokenizer = AutoTokenizer.from_pretrained(
    MODEL_DIR,
    revision=MODEL_REVISION,
)
print("Loading model...")
model = T5ForConditionalGeneration.from_pretrained(
    MODEL_DIR,
    revision=MODEL_REVISION,
)
model.eval()
device = torch.device("cpu")
model = model.to(device)
print(" Model loaded on CPU")

# ==========================================================
# Translation Function
# ==========================================================
def translate(text: str):
    if not text or not text.strip():
        return "Please enter some Tangkhul text."
    
    src = PROMPT_TEMPLATE.format(source=text.strip())
    
    inputs = tokenizer(
        src,
        return_tensors="pt",
        truncation=False,
        add_special_tokens=True,
    )
    
    if inputs.input_ids.shape[1] > MAX_INPUT_LEN:
        raise gr.Error("INPUT_TOO_LONG")
    
    inputs = inputs.to(device)
    
    with torch.no_grad():
        output = model.generate(
            **inputs,
            max_new_tokens=MAX_NEW_TOKENS,
            num_beams=4,
            early_stopping=True,
        )
        
    return tokenizer.decode(
        output[0],
        skip_special_tokens=True,
    )

# ==========================================================
# JavaScript
# ==========================================================
HEAD_CONTENT = """
<style>
footer {display:none !important;}
.built-with {display:none !important;}
</style>
<script>
function insertChar(char) {
    const textareas = document.querySelectorAll('textarea');
    let textarea = null;
    for (let ta of textareas) {
        if (ta.placeholder && ta.placeholder.includes('Tangkhul')) {
            textarea = ta;
            break;
        }
    }
    if (!textarea) {
        textarea = textareas[0];
    }
    if (!textarea) return;
    const start = textarea.selectionStart;
    const end = textarea.selectionEnd;
    const value = textarea.value;
    textarea.value = value.substring(0, start) + char + value.substring(end);
    textarea.selectionStart = start + char.length;
    textarea.selectionEnd = start + char.length;
    
    const setter = Object.getOwnPropertyDescriptor(
        window.HTMLTextAreaElement.prototype,
        'value'
    ).set;
    
    setter.call(textarea, textarea.value);
    textarea.dispatchEvent(new Event('input', { bubbles:true }));
    textarea.focus();
}
</script>
"""

# ==========================================================
# Apple Style CSS (Fluid & Modern)
# ==========================================================
css = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

/* Base Theme */
html { color-scheme: light !important; }
body, body * { color: #1D1D1F !important; }
body { 
    background: #FAFAFA !important; 
    font-family: 'Inter', -system-ui, BlinkMacSystemFont, 'Segoe UI', sans-serif !important; 
}
.gradio-container {
    max-width: 900px !important;
    margin: auto !important;
    padding-top: 24px !important;
    padding-bottom: 90px !important;
    background: transparent !important;
}

/* Fluid Inputs & Textareas */
textarea, input {
    background: rgba(255, 255, 255, 0.7) !important;
    backdrop-filter: blur(12px) !important;
    border: 1px solid rgba(0, 0, 0, 0.08) !important;
    border-radius: 20px !important;
    box-shadow: 0 2px 12px rgba(0,0,0,0.02) !important;
    transition: all 0.3s cubic-bezier(0.25, 0.8, 0.25, 1) !important;
    padding: 16px !important;
    font-size: 16px !important;
    line-height: 1.5 !important;
}
textarea:focus, input:focus {
    border-color: #FF9500 !important;
    box-shadow: 0 0 0 4px rgba(255, 149, 0, 0.15), 0 4px 20px rgba(0,0,0,0.04) !important;
    outline: none !important;
    background: #FFFFFF !important;
}
textarea::placeholder, input::placeholder { color: #AEAEB2 !important; }

/* Hide Gradios default block borders to make it seamless */
.block, .form, .panel {
    border: none !important;
    background: transparent !important;
    box-shadow: none !important;
}

/* Modern Primary Button (Translate) */
button.primary {
    background: linear-gradient(135deg, #FF9500 0%, #FF3B30 100%) !important;
    border: none !important;
    border-radius: 999px !important;
    color: white !important;
    font-weight: 600 !important;
    font-size: 16px !important;
    box-shadow: 0 4px 14px rgba(255, 59, 48, 0.3) !important;
    transition: all 0.3s ease !important;
}
button.primary:hover {
    transform: translateY(-2px) !important;
    box-shadow: 0 6px 20px rgba(255, 59, 48, 0.4) !important;
}
button.primary:active {
    transform: translateY(1px) !important;
}

/* Secondary Buttons (Special Characters & Submit) */
button.secondary {
    border-radius: 999px !important;
    background: #FFFFFF !important;
    border: 1px solid #E5E5E7 !important;
    box-shadow: 0 1px 3px rgba(0,0,0,0.04) !important;
    transition: all 0.2s ease !important;
    font-weight: 500 !important;
}
button.secondary:hover {
    background: #F2F2F7 !important;
    border-color: #D1D1D6 !important;
}

/* Custom HTML Cards */
.section-title { font-size: 42px; font-weight: 800; letter-spacing: -1px; text-align: center; margin-bottom: 24px; color: #1D1D1F; }
.support-card { background: #FFFFFF; border: 1px solid rgba(0,0,0,0.05); border-radius: 24px; padding: 24px; box-shadow: 0 4px 24px rgba(0,0,0,0.04); }

/* Bottom Nav */
.bottom-nav { display: flex; justify-content: space-evenly; align-items: center; width: 100%; padding: 14px 0; background: rgba(255,255,255,0.9); backdrop-filter: blur(20px); border-top: 1px solid rgba(0,0,0,0.05); position: fixed; bottom: 0; left: 0; z-index: 100; }
.bottom-nav button { background: transparent !important; border: none !important; box-shadow: none !important; color: #6E6E73 !important; font-size: 18px !important; font-weight: 500 !important; }
.bottom-nav button:hover { color: #FF9500 !important; }

/* Force Special Characters into a single row on mobile */
.char-row {
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    gap: 8px !important;
}
.char-row > * {
    min-width: 0 !important;
    flex: 1 !important;
}

@media(max-width:768px){
    .section-title { font-size: 32px; }
    .support-card { padding: 20px; }
    .bottom-nav button { font-size: 16px !important; }
    textarea, input { font-size: 16px !important; } /* Prevents iOS auto-zoom */
}
"""

# ==========================================================
# Home Page
# ==========================================================
# Removed the "Only good for basic translation" card.
home_html = """
<h2 class="section-title">Tangkhul → English Translator</h2>
"""

# ==========================================================
# Support Page
# ==========================================================
support_html = """
<h2 class="section-title">Support the Project</h2>
<div class="support-card">
    <h3>Support the Tangkhul Translator</h3>
    <p style="line-height:1.9;color:#6E6E73;">This translator is an independent effort to preserve and promote the Tangkhul language through technology. Building and maintaining AI models, datasets and infrastructure requires ongoing time, expertise and financial resources. Community support helps keep the project alive and growing.</p>
</div><br>
<div class="support-card">
    <h3>Get Involved</h3>
    <p style="line-height:1.9;color:#6E6E73;">I welcome support from anyone who shares this mission, especially those with experience or interest in:</p>
    <ul style="line-height:2;">
        <li>Securing grants and funding for non-profit or community projects</li>
        <li>Corporate partnerships and sponsorships</li>
        <li>Startup and cloud technology programs</li>
    </ul>
    <p style="line-height:1.9;color:#6E6E73;">Whether you are a professional, student, researcher or community member, please reach out to connectus@ramtui.com.</p>
</div><br>
<div class="support-card">
    <h3>Community Contributors</h3>
    <p style="line-height:1.9;color:#6E6E73;">Meiphung Productions, Makanmi Ramror, Rindhar Kashung, Tongyo Kharei K, Thotchui D Khansu, Zeinorin Angkang Vashum, Chanyahor A Shimray, Leiyolan Vashum, Shimreingam A Shimray, Rinshimphi Sareo, Lummi Kaping.</p>
</div><br>
<div class="support-card">
    <h3>Donate</h3>
    <p style="line-height:1.9;color:#6E6E73;">Running this project involves ongoing costs for hosting, model training, storage and maintenance. If you would like to support its continued development, any donation is greatly appreciated.</p>
</div><br>
"""

# ==========================================================
# Navigation Functions
# ==========================================================
def show_home():
    return "home"

def show_support():
    return "support"


# ==========================================================
# Gradio Application
# ==========================================================
custom_theme = gr.themes.Soft(
    primary_hue="orange",
    neutral_hue="slate",
    font=[gr.themes.GoogleFont("Inter"), "ui-sans-serif", "system-ui", "sans-serif"],
    radius_size=gr.themes.sizes.radius_lg,
).set(
    body_background_fill="#FAFAFA",
    block_background_fill="transparent",
    block_border_width="0px",
    input_background_fill="rgba(255, 255, 255, 0.7)",
)

with gr.Blocks(
    title="Tangkhul Language Project",
    css=css,
    head=HEAD_CONTENT,
    theme=custom_theme,
) as demo:
    
    # ------------------------------------------------------
    # HOME PAGE
    # ------------------------------------------------------
    with gr.Column(visible=True) as home_page:
        gr.HTML(home_html)
        
        input_box = gr.Textbox(
            label="Tangkhul Input",
            placeholder="Enter Tangkhul text here...",
            lines=4,
        )
        
        gr.Markdown("**Special characters** — click to insert at cursor position:")
        
        # ADDED: elem_classes="char-row" to force them horizontally on mobile.
        # ADDED: min_width=1 to override Gradio's strict sizing limits.
        with gr.Row(elem_classes=["char-row"]):
            btn_A_macron = gr.Button("Ā", size="sm", min_width=1)
            btn_a_macron = gr.Button("ā", size="sm", min_width=1)
            btn_A_below = gr.Button("A̱", size="sm", min_width=1)
            btn_a_below = gr.Button("a̱", size="sm", min_width=1)
            
        translate_btn = gr.Button("Translate", variant="primary")
        
        output_box = gr.Textbox(
            label="English Translation",
            lines=4,
            interactive=False,
        )
        
        gr.Markdown("---")
        
        gr.Markdown("*Please reach out to connectus@ramtui.com if you would like to contribute to this translation. You only need basic Tangkhul, basic English and a smartphone/laptop*")

    # ------------------------------------------------------
    # SUPPORT PAGE CONTENT
    # ------------------------------------------------------
    dynamic_page = gr.HTML(value="")

    # ------------------------------------------------------
    # QR SECTION
    # ------------------------------------------------------
    with gr.Column(visible=False) as qr_section:
        gr.Markdown(
            """
            <div style="text-align:center;margin-top:20px;">
            <h3>Donate via QR</h3>
            </div>
            """
        )
        qr_image = gr.Image(
            value="donate_qr.png",
            show_label=False,
            interactive=False,
            width=260,
        )
        gr.Markdown(
            """
            <div style="text-align:center;color:#6E6E73;">
            Scan using any UPI orr payment application.
            </div>
            """
        )

    # ------------------------------------------------------
    # NAVIGATION
    # ------------------------------------------------------
    with gr.Row(elem_classes=["bottom-nav"]):
        home_btn = gr.Button("Home")
        support_btn = gr.Button("Support")

    # ------------------------------------------------------
    # PAGE SWITCH FUNCTIONS
    # ------------------------------------------------------
    def go_home():
        return (
            gr.update(visible=True),
            gr.update(value=""),
            gr.update(visible=False),
        )

    def go_support():
        return (
            gr.update(visible=False),
            gr.update(value=support_html),
            gr.update(visible=True),
        )

    page_outputs = [
        home_page,
        dynamic_page,
        qr_section,
    ]
    
    # ------------------------------------------------------
    # NAVIGATION EVENTS
    # ------------------------------------------------------
    home_btn.click(fn=go_home, outputs=page_outputs)
    support_btn.click(fn=go_support, outputs=page_outputs)

    # ------------------------------------------------------
    # SPECIAL CHARACTER BUTTONS
    # ------------------------------------------------------
    btn_A_macron.click(fn=None, js="() => insertChar('Ā')")
    btn_a_macron.click(fn=None, js="() => insertChar('ā')")
    btn_A_below.click(fn=None, js="() => insertChar('A\\u0331')")
    btn_a_below.click(fn=None, js="() => insertChar('a\\u0331')")

    # ------------------------------------------------------
    # TRANSLATE & FEEDBACK EVENTS
    # ------------------------------------------------------
    translate_btn.click(
        fn=translate,
        inputs=input_box,
        outputs=output_box,
        api_name="translate",
    )
    
    # ==========================================================
# Launch
# ==========================================================
if __name__ == "__main__":
    demo.launch()