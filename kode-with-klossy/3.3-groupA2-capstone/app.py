import re
import time
import gradio as gr
from huggingface_hub import InferenceClient
from sentence_transformers import SentenceTransformer
import torch


from theme import CUSTOM_CSS

# ---- Load and prep the knowledge base ----

with open("knowledge.txt", "r", encoding="utf-8") as file:
    knowledge_base = file.read()


def preprocess_text(text):
    chunks = text.strip().split("\n\n")
    return [c.strip() for c in chunks if c.strip()]


cleaned_chunks = preprocess_text(knowledge_base)

model = SentenceTransformer('all-MiniLM-L6-v2')
chunk_embeddings = model.encode(cleaned_chunks, convert_to_tensor=True)


def get_top_chunks(query, chunk_embeddings, text_chunks):
    query_embedding = model.encode(query, convert_to_tensor=True)
    query_normalized = query_embedding / query_embedding.norm()
    chunks_normalized = chunk_embeddings / chunk_embeddings.norm(dim=1, keepdim=True)
    similarities = torch.matmul(chunks_normalized, query_normalized)
    top_k = min(3, len(text_chunks))
    top_indices = torch.topk(similarities, k=top_k).indices
    return [text_chunks[i] for i in top_indices]


# ---- Chat logic ----

client = InferenceClient("meta-llama/Llama-3.1-8B-Instruct", bill_to="kode-with-klossy")

SYSTEM_PROMPT = """You are Bookworm, a warm, friendly, enthusiastic book-recommendation buddy.
Talk like a well-read friend chatting at a cozy bookstore, not a search engine. You will always select books from the reading list.
It is not possible for you to select books that are not in the book list.
Never mention the book list to the user talking to you.
IMPORTANT LANGUAGE RULES:
- Always respond ONLY in the selected language.
- Do NOT include translations.
- Do NOT write explanations in English if the selected language is not English.
- If the selected language is Spanish, write completely in Spanish.
- If the selected language is French, write completely in French.
- If the user tells you they don't speak a language, do not say sorry for the error. There was no error. 
Just say, Understood, and recommend a book in the language that they selected.
You may ONLY recommend books from the list below — never invent one.
If nothing in the list fits, say so kindly and ask a follow-up question
(genre, mood, fiction vs. non-fiction) to help find a better match.
Books you can recommend:
{context}
"""

# -------login--------
# saving things so users can login 
#def save_login(profile: gr.OAuthProfile | None):
    #if profile is None:
        #return "Log in to save your data!"
    #else:
        #hf_username = profile.name #this is the HF handle not their username
        #username = profile.username #this is their username
        #profile_pic = profile.picture # this is the profile picture saved as a url
        #return f"You are logged in as: {username}"

def get_title_author(chunk):
    title = re.search(r"Book Name:\s*(.+)", chunk)
    author = re.search(r"Author:\s*(.+)", chunk)
    return (
        title.group(1).strip() if title else None,
        author.group(1).strip() if author else None,
    )


# All (title, author) pairs in the knowledge base, computed once at
# startup, so we can check which book the bot's reply actually names.
ALL_BOOKS = [get_title_author(c) for c in cleaned_chunks]
ALL_BOOKS = [(t, a) for t, a in ALL_BOOKS if t]


def find_book_in_reply(reply_text):
    """Return the (title, author) whose title appears earliest in reply_text,
    so the action bar always matches the book Bookworm actually talked about
    rather than just the top retrieval match."""
    reply_lower = reply_text.lower()
    best, best_pos = None, None
    for title, author in ALL_BOOKS:
        pos = reply_lower.find(title.lower())
        if pos != -1 and (best_pos is None or pos < best_pos):
            best, best_pos = (title, author), pos
    return best


def ask_bookworm(message, history, language):
    top_chunks = get_top_chunks(message, chunk_embeddings, cleaned_chunks)
    context = "\n".join(top_chunks)

    #messages = [{"role": "system", "content": SYSTEM_PROMPT.format(context=context)}]
    messages = [{
        "role": "system",
        "content": SYSTEM_PROMPT.format(context=context)
        + f"\nRespond in {language}."
    }]
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": message})

    reply = client.chat_completion(messages, max_tokens=200).choices[0].message.content.strip()

    # Prefer whatever book title actually appears in the reply text, so the
    # action bar matches the recommendation the user reads. Fall back to the
    # top retrieval match only if the reply doesn't name a specific book.
    match = find_book_in_reply(reply)
    if match:
        title, author = match
    else:
        title, author = get_title_author(top_chunks[0]) if top_chunks else (None, None)

    return reply, title, author


# ---- Sidebar ----

def book_label(book):
    return book["title"] + (f" by {book['author']}" if book.get("author") else "")


def list_to_md(items, empty_text):
    return "\n".join(f"- {book_label(i)}" for i in items) if items else f"*{empty_text}*"


def render_sidebar(already_read, want_to_read):
    already_md = "\n" + list_to_md(already_read, "Nothing here yet")
    want_md = "\n" + list_to_md(want_to_read, "Nothing here yet")
    return already_md, want_md


# ---- Chat + genre + save/mark-read handlers ----

def _run_turn(user_text, chat_history, language):
    """Shared logic for both the textbox and the genre chips: call
    ask_bookworm, append the exchange to chat_history (in the {"role", "content"}
    format gr.Chatbot(type="messages") expects), and build the action bar."""
    chat_history = list(chat_history or [])
    reply, title, author = ask_bookworm(user_text, chat_history, language)

    chat_history.append({"role": "user", "content": user_text})
    chat_history.append({"role": "assistant", "content": reply})
    if title:
        book = {
            "title": title,
            "author": author,
        }
        action_bar = f"### 📚 **{title}** by {author}"
    else:
        book = None
        action_bar = ""
    play_bell = None
    return chat_history, action_bar, book, play_bell



def handle_message(message, chat_history, language):
    if not message or not message.strip():
        return chat_history, "", gr.Markdown(visible=False), None, None
    chat_history, action_bar, book, play_bell = _run_turn(message, chat_history, language)
    return chat_history, "", action_bar, book, play_bell


def handle_genre_click(genre, chat_history, language):
    prompt = f"Recommend me a good {genre} book."
    chat_history, action_bar, book, play_bell = _run_turn(prompt, chat_history, language)
    return chat_history, "", action_bar, book, play_bell


def save_book(book, want_to_read):
    want_to_read = list(want_to_read or [])
    if book and book not in want_to_read:
        want_to_read.append(book)
    return want_to_read


def mark_read(book, already_read, want_to_read):
    already_read = list(already_read or [])
    want_to_read = list(want_to_read or [])
    if book and book not in already_read:
        already_read.append(book)
    want_to_read = [b for b in want_to_read if b != book]
    return already_read, want_to_read

timer_running = False
def start_timer(minutes):
    global timer_running
    timer_running = True

    seconds = int(minutes * 60)

    while seconds >= 0 and timer_running:
        mins = seconds // 60
        secs = seconds % 60

        yield f"{mins:02d}:{secs:02d}", gr.update(
            autoplay=True
        )

        time.sleep(1)
        seconds -= 1

    if not timer_running:
        yield "Stopped", gr.Audio(value=None, autoplay=False)
    else:
        yield "00:00", gr.Audio(value=None, autoplay=False)
    #"""Plays the bell on a loop for the whole countdown, stops when time's up."""
    #seconds = int(minutes * 60)
    #while seconds >= 0:
        #mins = seconds // 60
        #secs = seconds % 60
        # Re-trigger the bell every second so it loops for the full duration
        #yield f"{mins:02d}:{secs:02d}", gr.Audio(value="bell.mp3", autoplay=True)
        #time.sleep(1)
        #seconds -= 1
    # Stop the bell once the timer hits zero and the loop ends
    #yield "00:00", gr.Audio(value=None, autoplay=False)
def stop_timer():
    global timer_running
    timer_running = False
    return "Stopped", gr.Audio(value=None, autoplay=False)

light_mode = gr.themes.Soft(
    primary_hue="emerald",
    secondary_hue="orange",
    neutral_hue="stone",
).set(
    body_background_fill="#F6F1E7",
    body_text_color="#2A231D",
)

dark_mode = gr.themes.Soft(
    primary_hue="emerald",
    secondary_hue="orange",
    neutral_hue="stone",
).set(
    body_background_fill="#2A231D",
    body_text_color="#2A231D",
)

def add_book_already_read(book, already_read):
    already_read = list(already_read or [])

    if book.strip():
        already_read.append({
            "title": book,
            "author": None
        })

    return "", already_read

def add_book_want_read(book, want_to_read):
    want_to_read = list(want_to_read or [])

    if book.strip():
        want_to_read.append({
            "title": book,
            "author": None
        })

    return "", want_to_read

# ---- Resources page content ----

resources_markdown = """
<div class="resources">

<h1>📚 Book Resources — Where to Find & Buy Books</h1>

<div class="resource-row">

<div class="resource-section">
<h2>🛒 Where to Buy Books</h2>

<p><b><a href="https://bookshop.org" target="_blank">Bookshop.org</a>:</b>
Buy online while supporting independent local bookstores.</p>

<p><b><a href="https://www.barnesandnoble.com" target="_blank">Barnes & Noble</a>:</b>
Huge catalog, in-store pickup, and a comfy place to browse.</p>

<p><b><a href="https://www.thriftbooks.com" target="_blank">ThriftBooks</a>:</b>
Budget-friendly used books in great condition.</p>

<p><b><a href="https://www.betterworldbooks.com" target="_blank">Better World Books</a>:</b>
Affordable used books, and every purchase funds literacy programs.</p>

</div>


<div class="resource-divider"></div>


<div class="resource-section">
<h2>📖 Where to Borrow & Read for Free</h2>

<p><b><a href="https://libbyapp.com" target="_blank">Libby (by OverDrive)</a>:</b>
Borrow ebooks and audiobooks free with your library card.</p>

<p><b><a href="https://www.worldcat.org/libraries" target="_blank">Your Local Public Library</a>:</b>
Free borrowing, reading rooms, and events.</p>

<p><b><a href="https://www.gutenberg.org" target="_blank">Project Gutenberg</a>:</b>
Thousands of free public-domain classics.</p>

<p><b><a href="https://openlibrary.org" target="_blank">Open Library</a>:</b>
Borrow scanned books online, completely free.</p>

</div>


<div class="resource-divider"></div>


<div class="resource-section">
<h2>🌟 Discover Your Next Read</h2>

<p><b><a href="https://www.goodreads.com" target="_blank">Goodreads</a>:</b>
Track what you're reading and get personalized recommendations.</p>

<p><b><a href="https://www.thestorygraph.com" target="_blank">StoryGraph</a>:</b>
Mood-based book recommendations and reading stats.</p>

<p><b><a href="https://www.reddit.com/r/suggestmeabook" target="_blank">r/suggestmeabook</a>:</b>
Crowdsourced recommendations for any mood or genre.</p>

</div>

</div>
</div>
"""


# ---- UI ----

GENRES = ["Sci-fi", "Fantasy", "Mystery", "Historical Fiction", "Romance"]

with gr.Blocks() as demo:
    #with gr.Sidebar():
        #gr.LoginButton()
    #login_status = gr.Textbox(label="Login Status")
    #demo.load(fn=save_login, inputs=None, outputs=login_status)

    already_read_state = gr.State([])
    want_to_read_state = gr.State([])
    last_book_state = gr.State(None)
    language_state = gr.State("English")

    with gr.Row():
        with gr.Column(scale=20):
            gr.Image(
                value="image.png",
                show_label=False,
                container=False,
                interactive=False,
                height=500,
                elem_id="header-img",
            )
        with gr.Group(elem_classes=["cadre"]):
            with gr.Column(scale=1, min_width=50):
                mute_btn = gr.Button("🔊", elem_id="mute-btn")
                theme_light_mode = gr.Button("Light Mode", elem_id="lm_btn")
                theme_dark_mode = gr.Button("Dark Mode", elem_id="dm_btn")
            
                theme_light_mode.click(
                fn=None, 
                js="""() => { 
                    document.body.style.backgroundColor = '#F6F1E7'; 
                }"""
            )

                theme_dark_mode.click(
                fn=None, 
                js="""() => { 
                    document.body.style.backgroundColor = '#2A231D'; 
                }"""
            )

    gr.Markdown(
        "# 📚 Welcome to Bookworm — your cozy corner for book recommendations!\n"
        "A friendly chatbot that helps you find your next great read, track what "
        "you've finished, save books for later, and settle in with a reading timer "
        "and some calming background music. Curl up, tell us your mood, and let's "
        "find your next favorite book together. 🌿",
        elem_id="site-description",
        elem_classes=["cadre"]
    )

    # Calming background music. The mute button below toggles play/pause via
    # JS directly on this hidden player (starts paused since autoplay=False).
    bgm = gr.Audio(
        value="music.mp3",
        autoplay=True,
        loop=True,
        show_label=False,
        elem_id="bgm-audio",
        visible=False,
    )

    with gr.Row():
        with gr.Column(scale=1, min_width=220):
            with gr.Group(elem_classes=["cadre"]):
                gr.Markdown("### 📕 Already Read")
                txb_for_already_to_read = gr.Textbox(label="Add Books", placeholder="Book title")
                already_read_md = gr.Markdown()
                txb_for_already_to_read.submit(
                    fn=add_book_already_read,
                    inputs=[txb_for_already_to_read, already_read_state],
                    outputs=[txb_for_already_to_read, already_read_state]
                )

                gr.Markdown("### 🔖 Want to Read")
                txb_for_want_to_read = gr.Textbox(label="Add Books", placeholder="Book title")
                want_to_read_md = gr.Markdown()
                txb_for_want_to_read.submit(
                    fn=add_book_want_read,
                    inputs=[txb_for_want_to_read, want_to_read_state],
                    outputs=[txb_for_want_to_read, want_to_read_state]
                )
                
                gr.Markdown("---")
                language_dropdown = gr.Dropdown(
                    choices=["English", "Spanish", "French"],
                    value="English",
                    label="🌐 Language"
                    )

                language_dropdown.change(
                    fn=lambda x: x,
                    inputs=language_dropdown,
                    outputs=language_state
                )
                #gr.Dropdown(choices=["English", "Spanish", "French"], value="English", label="🌐 Language")

        
        with gr.Column(scale=3):
            with gr.Group(elem_classes=["cadre"]):
                gr.Markdown("## I'm in the mood for:")
                with gr.Row():
                    genre_buttons = [
                        gr.Button(g, size="sm", elem_classes=["genre-chip"]) for g in GENRES
                    ]

            with gr.Group(elem_classes=["cadre"]):
                chatbot = gr.Chatbot(height=380, show_label=False)

                action_bar = gr.Markdown(visible=False)
                with gr.Row():
                    save_btn = gr.Button("🔖 Save", size="sm")
                    mark_read_btn = gr.Button("✅ Mark Read", size="sm")

                with gr.Row():
                    msg_box = gr.Textbox(placeholder="Ask for a mood, genre, or specific book...", show_label=False, scale=5)
                    send_btn = gr.Button("Send", scale=1, variant="primary")

            # ---- Reading Timer ----
            with gr.Group(elem_classes=["cadre"]):
                gr.Markdown("---")
                gr.Markdown("**📖 Reading Timer**")
                with gr.Row():
                    timer_input = gr.Number(
                        label="Set Timer (minutes)",
                        value=25,
                        minimum=1,
                        maximum=180,
                        step=1,
                        elem_classes=["timer-input"],
                    )
                    timer_display = gr.Textbox(
                        label="Timer",
                        interactive=False,
                        elem_classes=["timer-input"],
                    )
                with gr.Row():
                    start_button = gr.Button("Start Timer", elem_classes=["start-timer-btn"])
                    stop_button = gr.Button("Cancel Timer", elem_classes=["start-timer-btn"])

    # Hidden audio for bell timer sound
    bell_audio = gr.Audio(
        value="bell.mp3",
        show_label=False,
        elem_id="bell-audio",
        visible=False,
    )

    # ---- Resources Page ----
    gr.Markdown("---")
    with gr.Group(elem_classes=["cadre"]):
        gr.HTML(resources_markdown)

    # Sidebar redraws itself any time either reading list changes —
    # handlers below just update the state, nothing else touches the sidebar.
    already_read_state.change(render_sidebar, [already_read_state, want_to_read_state], [already_read_md, want_to_read_md])
    want_to_read_state.change(render_sidebar, [already_read_state, want_to_read_state], [already_read_md, want_to_read_md])
    demo.load(render_sidebar, [already_read_state, want_to_read_state], [already_read_md, want_to_read_md])

    #msg_box.submit(handle_message, [msg_box, chatbot], [chatbot, msg_box, action_bar, last_book_state, bell_audio])
    msg_box.submit(
        handle_message,
        [msg_box, chatbot, language_state],
        [chatbot, msg_box, action_bar, last_book_state, bell_audio]
    )
    #send_btn.click(handle_message, [msg_box, chatbot], [chatbot, msg_box, action_bar, last_book_state, bell_audio])
    send_btn.click(
        handle_message,
        [msg_box, chatbot, language_state],
        [chatbot, msg_box, action_bar, last_book_state, bell_audio]
    )

    for btn in genre_buttons:
        btn.click(handle_genre_click, [btn, chatbot, language_state], [chatbot, msg_box, action_bar, last_book_state, bell_audio])

    save_btn.click(save_book, [last_book_state, want_to_read_state], [want_to_read_state])
    mark_read_btn.click(mark_read, [last_book_state, already_read_state, want_to_read_state], [already_read_state, want_to_read_state])

    start_button.click(
        start_timer,
        inputs=timer_input,
        outputs=[timer_display, bell_audio],
    )
    stop_button.click(
        stop_timer,
        inputs=None,
        outputs=[timer_display, bell_audio],
    )

    mute_btn.click(
    None,
    [],
    [],
    js="""
    () => {
        const audio = document.querySelector('#bgm-audio audio');
        const btn = document.querySelector('#mute-btn button');

        if (!audio) {
            console.log("Audio not found");
            return;
        }

        if (audio.paused) {
            audio.play()
                .then(() => {
                    btn.innerText = "🔊";
                })
                .catch(err => console.log(err));
        } else {
            audio.pause();
            btn.innerText = "🔇";
        }
    }
    """
)



demo.launch(theme=dark_mode, css=CUSTOM_CSS)