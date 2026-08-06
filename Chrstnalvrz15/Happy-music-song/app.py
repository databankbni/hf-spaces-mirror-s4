import gradio as gr
from huggingface_hub import list_repo_files

# --- CONFIGURATION ---
# Replace these with your details!
USER_NAME = "arcagrabielo22" 
DATASET_NAME = "my-music-collection" # The name of the dataset you created in Step 1
# ---------------------

REPO_ID = f"{USER_NAME}/{DATASET_NAME}"

def get_online_music():
    """
    Fetches the list of MP3 files directly from your Hugging Face Dataset.
    """
    try:
        # Get list of all files in the dataset
        all_files = list_repo_files(repo_id=REPO_ID, repo_type="dataset")
        
        # Filter for mp3s
        music_files = [f for f in all_files if f.lower().endswith(".mp3")]
        return sorted(music_files)
    except Exception as e:
        return [f"Error fetching files: {str(e)}"]

def get_music_url(song_name):
    """
    Generates a direct streaming URL for the selected song.
    """
    if not song_name or "Error" in song_name:
        return None
    
    # This URL pattern streams raw data from Hugging Face Datasets
    # Format: https://huggingface.co/datasets/USER/REPO/resolve/main/FILENAME
    url = f"https://huggingface.co/datasets/{REPO_ID}/resolve/main/{song_name}"
    return url

# --- APP INTERFACE ---
with gr.Blocks(title="Cloud Music Player") as demo:
    gr.Markdown(f"# 🎵 Streaming from {DATASET_NAME}")
    
    # Load song list
    songs = get_online_music()
    
    with gr.Row():
        # Dropdown
        song_dropdown = gr.Dropdown(
            choices=songs, 
            label="Select a Song",
            value=songs[0] if songs else None
        )
    
    with gr.Row():
        # Audio Player
        # Note: We do NOT set type="filepath" here because we are passing a URL
        audio_player = gr.Audio(label="Now Playing")

    # Link logic
    song_dropdown.change(
        fn=get_music_url, 
        inputs=song_dropdown, 
        outputs=audio_player
    )

demo.launch() 