import gradio as gr

CUSTOM_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Lexend:wght@300;400;500;700&family=OpenDyslexic:wght@400;700&display=swap');
.gradio-container, button, input, textarea, .prose, .prose p, .prose li {
    font-family: 'Atkinson Hyperlegible', sans-serif !important;
}
h1, h2, h3, h4, h5, h6 {
    font-family: 'Fraunces', serif !important;
}

.cadre {
    border: 3px solid #0F6E56 !important;
    border-radius: 22px !important;
    padding: 18px !important;
    background-color: #F6F1E7 !important;
    box-shadow: 6px 6px 0px 0px #E8A33D !important;
}
.genre-chip button {
    border-radius: 999px !important;
    background-color: #D85A30 !important;
    color: #F6F1E7 !important;
    border: none !important;
}
.genre-chip button:hover {
    background-color: #BF4F2A !important;
}
#mute-btn button {
    border-radius: 50% !important;
    width: 44px !important;
    height: 44px !important;
    font-size: 18px !important;
    padding: 0 !important;
    background-color: #0F6E56 !important;
    color: #F6F1E7 !important;
}
/* User messages */
.message.user {
    background-color: #0F6E56 !important;
    color: #F6F1E7 !important;
}
/* Assistant messages */
.message.bot {
    background-color: #D85A30 !important;
    color: #F6F1E7 !important;
}
button {
    background-color: #0F6E56  !important;
    color: white !important;
    border-radius: 8px !important;
}
button:hover {
    background-color: #D85A30 !important;
    transform: translateY(-2px);
    box-shadow: 0 4px 12px color-mix(in srgb, var(--primary-500) 40%, transparent);
}

/* Reading timer styling */
.timer-input label span {
    color: #0F6E56 !important;
    font-weight: 600;
}

.timer-input input, .timer-input textarea {
    border-radius: 8px !important;
    border: none !important;
    box-shadow: none !important;
    background-color: #F6F1E7 !important;
    color: #2A231D !important; 
}
.timer-input {
    border: none !important;
    box-shadow: none !important;
    background: transparent !important;
}

.start-timer-btn {
    width: 100% !important;
    border-radius: 8px !important;
    font-weight: 600;
    padding: 10px 0 !important;
}

/* Welcome text color */
#site-description,
#site-description h1,
#site-description h2,
#site-description h3,
#site-description p {
    color: #2A231D !important;
}

#site-description {
    text-align: center !important;
}

#bgm-audio {
    display: none !important;
}

.resources h1 {
    text-align: center !important;
    margin-bottom: 30px;
}

.resource-row {
    display: flex;
    align-items: stretch;
    justify-content: space-between;
    gap: 25px;
}

.resource-section {
    flex: 1;
}

.resource-section h2 {
    text-align: center !important;
}

.resource-divider {
    width: 2px;
    background-color: #0F6E56;
}
"""