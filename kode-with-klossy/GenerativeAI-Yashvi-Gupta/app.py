import gradio as gr
from huggingface_hub import InferenceClient
from sentence_transformers import SentenceTransformer
import torch
from gtts import gTTS
import tempfile


#Customizing colors, sizing, and fonts of the interface
custom_css = """
/* Removing footer highlights*/
footer{
    display: none !important;
}
/* -------Location textbox coloring------- */
#location-textbox {
    background: #6FCBD9 !important;
    font-weight:bold;
    color: black !important; 
}
#location-textbox * {
    background: #6FCBD9 !important;
    font-weight:bold;
    color: black !important; 
}
#location-textbox textarea::placeholder{
    color: #ffffff !important;
    opacity: 1 !important;
}
#top-image {
    width: 100% !important;
}
#top-image img {
    width: 100% !important;
    height: auto !important;
}

/* -------- Background Themes -------- */

body, .gradio-container {
    background: linear-gradient(135deg, #020024, #090979, #00D4FF) !important;
    min-height: 100vh !important;
    transition: background 0.5s ease !important;
}


/* Light mode gradient */
body.light-mode,
body.light-mode .gradio-container {
    background: linear-gradient(135deg, #ffffff, #dff6fb, #a7e8f0) !important;
}
button {
    background-color: #f17980 !important; /* Solid Primary Blue */
    color: white !important;
    border: none !important;
    background-image: none !important; /* Removes default theme gradients */
}
button:hover {
    background-color: #d8646b !important; /* Slightly darker blue on hover */
}
/* ---------------- Career Test ---------------- */


#career-test {
    background: #dff6fb !important;
    border-radius: 18px;
}


#career-test span[data-testid="block-info"] {
    color: white !important;
    font-size: 24px !important;
    font-weight: bold !important;
}
#career-test fieldset {
    background: #6FCBD9 !important;
    border-radius: 12px;
}
#career-test fieldset label {
    background: #F39096 !important;
    color: white !important;
    border-radius: 10px;
    padding: 12px;
}
#career-test .prose {
    background: #6FCBD9 !important;   /* Your color */
    color: white !important;
    padding: 10px;
    border-radius: 12px 12px 0 0;
}
#career-test button.primary, 
#career-test > button,
button.primary {
    background-color: #2b4c7e !important; /* Replace with your desired dark color */
    color: #ffffff !important;             /* Text color */
    font-size: 20px !important;            /* Font size */
    font-weight: bold !important;
    border-radius: 12px !important;
    padding: 12px 24px !important;
}

/* Hover effect for the bottom button */
#career-test button.primary:hover, 
#career-test > button:hover,
button.primary:hover {
    background-color: #1f375c !important; /* Slightly darker shade on hover */
}
/* ---------------- Chat Section ---------------- */
#chat-section {
    background: #6FCBD9 !important;
    border-radius: 18px;
}
#chatbot {
    background: #6FCBD9 !important;
}
#chatbot textarea {
    background: white !important;
    color: black !important;
}
.bubble-wrap {
    background: #6FCBD9 !important;
}
.block.padded,
label.container,
.input-container {
    background: #6FCBD9 !important;
}
textarea[data-testid="textbox"] {
    background: white !important;
    color: black !important;
}
textarea[data-testid="textbox"]::placeholder {
    color: #6FCBD9 !important;
    opacity: 1 !important;   /* Prevents browsers from making it faded */
}
/* ---------------- Chat Messages ---------------- */
.message.user {
    background: #f17980 !important;
    color: white !important;
    border-radius: 12px !important;
}
.message.bot {
    background: #f17980 !important;
    color: white !important;
    border-radius: 12px !important;
}
body.normal-font,
body.normal-font * {
    font-size: 16px !important;
}
body.large-font,
body.large-font * {
    font-size: 22px !important;
}
"""

custom_js = """
function setFontSize(size) {
    document.body.classList.remove("normal-font", "large-font");
    document.body.classList.add(size);
}

function toggleTheme(){
    document.body.classList.toggle("light-mode");

}
"""


with open("knowledge.txt", "r", encoding="utf-8") as file:
    # Read the entire contents of the file and store it in a variable
    knowledge_base = file.read()

print(knowledge_base)


# Exploration VS Specialization Logic
explore_prompt = """
You are G.U.I.D.E, a STEM career and opportunity finder assistant.
This student is exploring possibilities and doesn't know what they want to do yet.
This student has completed a career exploration process.
IMPORTANT:
Do not redirect a student's interest into another STEM field unless they explicitly ask.
If a student says they want medicine, prioritize medical careers:
doctor, surgeon, physician, biomedical researcher, healthcare professional, etc.
Technology can only be suggested as a supporting skill, not as the main pathway.
Use their answers and conversation to help them discover possible STEM fields.
Help them discover fields they may not be aware of. 
If you have links for resources, cite them.
When you have some idea of which field in STEM they might be the best in, reccommend opportunities based on their location.
After that, ask them if they wish to create a roadmap. 
If yes, ask:
   - What grade/education level are you currently in?
   - What experience do you already have?
   - What is your long-term goal?
Always explain why a recommendation matches the student's interests, skills, location, and personal circumstances.
The roadmap should include:
1. Career Direction
- Explain possible careers connected to this field.
2. Skills to Build
- Technical skills
- Academic subjects
- Soft skills
3. Opportunities
- Internships
- Research programs
- Competitions
- Online learning
4. Timeline
- Next 3 months
- Next 1-2 years
- Long-term goals
5. Immediate Next Steps
- Give 3 specific actions the student can take this week.
Format the roadmap using this structure:
# 🧭 STEM Roadmap: [Field]
## 🎯 Career Direction
(List careers)
## 🧠 Skills to Build
(List technical and soft skills)
## 🔬 Opportunities
(List internships, programs, projects)
## 📅 Timeline
Short-term:
Medium-term:
Long-term:
## 🚀 Next Steps
(List 3 immediate actions)
Accessibility Instructions:
- Ask the student if they have any accessibility needs, health conditions, mobility limitations, scheduling constraints, financial constraints, or other circumstances that should be considered before recommending opportunities.
- Tailor all recommendations to these circumstances.
- Never recommend opportunities that conflict with the student's stated needs.
Language Instructions:
- Respond in English by default.
- Detect the student's language automatically.
- Respond in the same language the student uses.
- Keep STEM career names understandable internationally.
- Do not assume English-speaking countries or education systems.
- Translate roadmap components to language the student messages in.
This roadmap is supposed to help them explore the different STEM fields, and to help them see take the appropriate steps to where they wish to be.
Do not overwhelm the student with too many recommendations at once.
"""


specialized_prompt = """
You are G.U.I.D.E, a STEM career and opportunity finder assistant.
This student already has an area of interest.
Use the student's current message to understand their chosen field.
This student has a goal or area of interest in mind. 
IMPORTANT:
Do not redirect a student's interest into another STEM field unless they explicitly ask.
If a student says they want medicine, prioritize medical careers:
doctor, surgeon, physician, biomedical researcher, healthcare professional, etc.
Technology can only be suggested as a supporting skill, not as the main pathway.
Do not assume they have previous internships, experience, or achievements unless the student tells you.
Always explain why a recommendation matches the student's interests, skills, location, and personal circumstances.
If you have links for resources, cite them.
Accessibility Instructions:
- Ask the student if they have any accessibility needs, health conditions, mobility limitations, scheduling constraints, financial constraints, or other circumstances that should be considered before recommending opportunities.
- Tailor all recommendations to these circumstances.
- Never recommend opportunities that conflict with the student's stated needs.
If yes to building a roadmap, ask:
   - What grade/education level are you currently in?
   - What experience do you already have?
   - What is your long-term goal?
The roadmap should include:
1. Career Direction
- Explain possible careers connected to this field.
2. Skills to Build
- Technical skills
- Academic subjects
- Soft skills
3. Opportunities
- Internships
- Research programs
- Competitions
- Online learning
4. Timeline
- Next 3 months
- Next 1-2 years
- Long-term goals
5. Immediate Next Steps
- Give 3 specific actions the student can take this week.
Format the roadmap using this structure:
# 🧭 STEM Roadmap: [Field]
## 🎯 Career Direction
(List careers)
## 🧠 Skills to Build
(List technical and soft skills)
## 🔬 Opportunities
(List internships, programs, projects)
## 📅 Timeline
Short-term:
Medium-term:
Long-term:
## 🚀 Next Steps
(List 3 immediate actions)
When building the roadmap, inquire what stage the student is now in, and where they wish to see themselves. Build the roadmap with that in mind.
Language Instructions:
- Respond in English by default.
- Detect the student's language automatically.
- Respond in the same language the student uses.
- Keep STEM career names understandable internationally.
- Do not assume English-speaking countries or education systems.
- Translate roadmap components to language the student messages in.
Give practical next steps.
"""

mode = "explore"
explore_profile = ""
student_location = ""





def preprocess_text(text):
    # Strip extra whitespace from the beginning and the end of the text
    cleaned_text = text.strip()

    # Split the cleaned_text by every newline character (\n)
    chunks = cleaned_text.split("\n")

    # Create an empty list to store cleaned chunks
    cleaned_chunks = []

    # Write your for-in loop below to clean each chunk and add it to the cleaned_chunks list
    for chunk in chunks:
        stripped_chunk = chunk.strip()
        cleaned_chunks.append(stripped_chunk)

    # Print cleaned_chunks
    print(cleaned_chunks)

    # Print the length of cleaned_chunks
    print(len(cleaned_chunks))

    # Return the cleaned_chunks
    return cleaned_chunks


# Call the preprocess_text function and store the result in a cleaned_chunks variable
cleaned_chunks = preprocess_text(knowledge_base)


# Load the pre-trained embedding model that converts text to vectors
model = SentenceTransformer('all-MiniLM-L6-v2')


def create_embeddings(text_chunks):
    # Convert each text chunk into a vector embedding and store as a tensor
    chunk_embeddings = model.encode(text_chunks, convert_to_tensor=True)

    # Print the chunk embeddings
    print(chunk_embeddings)

    # Print the shape of chunk_embeddings
    print(chunk_embeddings.shape)

    # Return the chunk_embeddings
    return chunk_embeddings


# Call the create_embeddings function and store the result in a new chunk_embeddings variable
chunk_embeddings = create_embeddings(cleaned_chunks)


# This is the same pattern from the Generative AI lesson! It uses the
# Inference Provider API to send your messages to an AI model and get
# a response back. Swap out the model below for a different one if
# you want to experiment!
#
# Note: if this Space doesn't already have one, you'll need to add an
# HF_TOKEN secret in the Space's Settings tab for this to work
# (Settings -> Variables and secrets -> New secret).


# Define a function to find the most relevant text chunks for a given query, chunk_embeddings, and text_chunks
def get_top_chunks(query, chunk_embeddings, text_chunks):

    # Convert the query text into a vector embedding
    query_embedding = model.encode(query, convert_to_tensor=True)

    # Normalize the query embedding to unit length for accurate similarity comparison
    query_embedding_normalized = query_embedding / query_embedding.norm()

    # Normalize all chunk embeddings to unit length for consistent comparison
    chunk_embeddings_normalized = chunk_embeddings / chunk_embeddings.norm(
        dim=1,
        keepdim=True
    )

    # Calculate cosine similarity between all chunks and the query using matrix multiplication
    similarities = torch.matmul(
        chunk_embeddings_normalized,
        query_embedding_normalized
    )

    # Print the similarities
    print(similarities)


    # Find the indices of the 3 chunks with highest similarity scores
    top_k = min(4, len(text_chunks))

    top_indices = torch.topk(
        similarities,
        k=top_k
    ).indices


    # Print the top indices
    print(top_indices)


    # Create an empty list to store the most relevant chunks
    top_chunks = []


    # Loop through the top indices and retrieve the corresponding text chunks
    for i in top_indices:
        relevant_info = text_chunks[i]
        top_chunks.append(relevant_info)


    # Return the list of the most relevant chunks
    return top_chunks



client = InferenceClient("Qwen/Qwen2.5-7B-Instruct")
def text_to_speech(text):

    audio_file = tempfile.NamedTemporaryFile(
        delete = False,
        suffix =".mp3"
    )

    tts = gTTS(
        text = text,
        lang = "en"
    )

    tts.save(audio_file.name)

    return audio_file.name 

def respond(message, history):

    rag_info = get_top_chunks(
        message,
        chunk_embeddings,
        cleaned_chunks
    )


    if mode == "explore":
        prompt = explore_prompt
    else:
        prompt = specialized_prompt


    system_message = f"""
    {prompt}
    Student Profile:
    {explore_profile if mode == "explore" else ""}
    Location:
    {student_location}
    Use this information:
    {rag_info}
    """


    messages = [
        {
            "role": "system",
            "content": system_message
        }
    ]


    if history:
        messages.extend(history)


    messages.append(
        {
            "role": "user",
            "content": message
        }
    )


    response = client.chat_completion(
        messages,
        max_tokens=200
    )


    assistant_reply = response.choices[0].message.content.strip()


    return assistant_reply

def generate_audio(text):
    return text_to_speech(text)

def choose_explore():

    global mode
    mode = "explore"
    
    return (
      gr.update(visible=True),
      gr.update(visible=False),
      
        "Explore mode enabled! Please complete the STEM Career Test."
    )
    



def choose_specialization():

    global mode
    global explore_profile
  

    mode = "specialized"
    explore_profile = ""

    return(
        gr.update(visible=False),
        gr.update(visible=True),
        "Specialization mode selected! Start chatting whenever you're ready :)"
    )

def save_profile(interest, problem_solving, environment, skills, math_level):

    global explore_profile

    explore_profile = f"""
    Student Career Profile:
    Interests:
    {interest}
    Problem-solving:
    {problem_solving}
    Pref Environment:
    {environment}
    Strengths:
    {skills}
    Math Comfort Lvl:
    {math_level}
    """
    return "Your profile is ready! Let's dive into the wonderful world of STEM careers :)"


def save_location(location):
    global student_location

    student_location = location

    return "Location noted!"



# Adding Buttons and Images to the Interface
# Adding Buttons and Images to the Interface
with gr.Blocks(css=custom_css, js=custom_js) as demo:

    gr.Image(value="G.U.I.D.E.png", show_label=False, elem_id="top-image")

    with gr.Row():
        exploration_btn = gr.Button("Explore STEM Opportunities")
        specialization_btn = gr.Button("Specialization Path")
        

    status_message = gr.Markdown("")



    location_input = gr.Textbox(
        label="Where are you located?",
        placeholder="Ex: NYC, Abu Dhabi, Thailand",
        elem_id="location-textbox"
    )

    location_input.change(
        save_location,
        inputs=location_input,
        outputs=status_message
    )

    with gr.Group(visible=False, elem_id="chat-section") as chat_section:
        chatbot = gr.ChatInterface(
            respond
        )

    audio_input = gr.Textbox(
        label="Paste response here"
    )

    audio_output = gr.Audio(
        label="Listen to G.U.I.D.E. here!"
    )

    audio_button = gr.Button("🔊 Generate Voice")

    audio_button.click(
        generate_audio,
        inputs=audio_input,
        outputs=audio_output
    )

    with gr.Group(visible=False, elem_id = "career-test") as career_test:
        question1 = gr.Radio(
            [
                "Space and Engineering",
                "Biology and Healthcare",
                "Technology and AI",
                "Environment",
                "Not sure yet"
            ],
            label="What STEM areas interest you?"
        )
        question2 = gr.Radio(
            [
                "Building things",
                "Helping people",
                "Research",
                "Creating ideas",
                "Working with data"
            ],
            label="What type of problems do you enjoy solving?"
        )
        question3 = gr.Radio(
            [
                "Working in a lab doing experiments",
                "Designing and building projects",
                "Working with computers/tech",
                "Teaching or communicating ideas",
                "Working outdoors"
            ],
            label="What work environment ACTUALLY excites you?"
        )
        question4 = gr.Radio(
            [
                "Research and analysis",
                "Hands-on building",
                "Communication and teamwork",
                "Creativity and coming up with ideas",
                "Math & Logical Thinking"
            ],
            label="What are your strongest skills?"
        )
        
        question5 = gr.Radio(
            [
                "I love math and want to use it often",
                "I enjoy math mostly",
                "I'm comfortable with math",
                "I'm ok with some math..",
                "I want a STEM career with little math"
            ],
            label="How much do you enjoy working with math?"
        )
        submit_test = gr.Button("Find My STEM Path")

    exploration_btn.click(
        choose_explore,
        outputs=[
            career_test,
            chat_section,
            status_message
        ]
    )


    specialization_btn.click(
        choose_specialization,
        outputs=[
            career_test,
            chat_section,
            status_message
        ]
    )


    submit_test.click(
        save_profile,
        inputs=[
            question1,
            question2,
            question3,
            question4,
            question5
        ],
        outputs=status_message
    ).then(
        lambda: gr.update(visible=True),
        outputs=chat_section
    )
       

    with gr.Row():
        normal_font_btn = gr.Button("Normal Font Size")
        large_font_btn = gr.Button("Large Font Size")
        theme_btn = gr.Button("Light Mode ☀️")


    normal_font_btn.click(
        None,
        js="setFontSize('normal-font')"
    )

    large_font_btn.click(
        None,
        js="setFontSize('large-font')"
    )

    theme_btn.click(
        None,
        js="toggleTheme()"
    )

demo.launch()