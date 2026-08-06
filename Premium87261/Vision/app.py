import os
import threading
import time
import asyncio
import subprocess
import sys

# Force UTF-8 encoding for standard input/output (highly recommended for Windows)
if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')
if sys.stderr.encoding != 'utf-8':
    sys.stderr.reconfigure(encoding='utf-8')

# Programmatic Pip Installer to force-install dependencies on Hugging Face if missing
try:
    import telethon
    import FastTelethonhelper
    import cryptg
    import hachoir
    import yt_dlp
    import cryptography
    import pycryptodome
    import gradio
    import curl_cffi
    import requests
except ImportError:
    print("Required packages not found. Installing dependencies programmatically...")
    try:
        req_file = "requirements (2).txt" if os.path.exists("requirements (2).txt") else "requirements.txt"
        if os.path.exists(req_file):
            subprocess.run([sys.executable, "-m", "pip", "install", "-r", req_file], check=True)
        else:
            packages = ["telethon", "FastTelethonhelper", "cryptg", "hachoir", "yt-dlp", "cryptography", "pycryptodome", "gradio", "curl_cffi", "requests"]
            subprocess.run([sys.executable, "-m", "pip", "install"] + packages, check=True)
        print("Dependencies successfully installed!")
    except Exception as e:
        print(f"Error during programmatic package installation: {e}")

import gradio as gr

# Global reference to the bot process
bot_process = None

# Watchdog Subprocess Supervisor for bot.py / bot (2).py
def _run_bot():
    global bot_process
    bot_script = "bot (2).py" if os.path.exists("bot (2).py") else "bot.py"
    print(f"Watchdog supervisor: starting infinite {bot_script} process monitor...")
    while True:
        try:
            print(f"Watchdog supervisor: launching {bot_script} subprocess...")
            
            # Clean up old console log if any
            if os.path.exists("bot_console.log"):
                try:
                    os.remove("bot_console.log")
                except:
                    pass

            bot_process = subprocess.Popen(
                [sys.executable, "-u", bot_script],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8"
            )
            
            # Stream subprocess logs live to stdout and write to bot_console.log
            for line in iter(bot_process.stdout.readline, ""):
                sys.stdout.write(line)
                sys.stdout.flush()
                try:
                    with open("bot_console.log", "a", encoding="utf-8") as f:
                        f.write(line)
                except:
                    pass
                
            bot_process.wait()
            rc = bot_process.returncode
            print(f"Watchdog supervisor: {bot_script} exited with return code {rc}")
        except Exception as e:
            print(f"Watchdog supervisor: Error running bot process: {e}")
            
        print("Watchdog supervisor: waiting 5 seconds before clean reboot...")
        time.sleep(5)

# Start background bot supervisor thread
bot_thread = threading.Thread(target=_run_bot, daemon=True)
bot_thread.start()

start_time = time.time()

def get_status_info():
    uptime_s = int(time.time() - start_time)
    h, remainder = divmod(uptime_s, 3600)
    m, s = divmod(remainder, 60)
    uptime_str = f"{h:02d}h {m:02d}m {s:02d}s"
    
    # Determine actual bot status
    if bot_process is None:
        status_str = "⚪ Starting..."
    else:
        rc = bot_process.poll()
        if rc is None:
            status_str = "🟢 Online / Running"
        else:
            status_str = f"🔴 Offline / Crashed (Code: {rc})"
            
    # Read log tail
    log_content = ""
    # Try reading bot_console.log first (contains stdout/stderr/tracebacks)
    if os.path.exists("bot_console.log"):
        try:
            with open("bot_console.log", "r", encoding="utf-8") as f:
                lines = f.readlines()
                log_content = "=== Console Stdout/Stderr ===\n" + "".join(lines[-35:])
        except Exception as e:
            log_content = f"Error reading bot_console.log: {e}\n"
            
    # Also append vision_course.log if it has content
    if os.path.exists("vision_course.log"):
        try:
            with open("vision_course.log", "r", encoding="utf-8") as f:
                lines = f.readlines()
                log_content += "\n\n=== Bot Event Logs ===\n" + "".join(lines[-35:])
        except Exception as e:
            log_content += f"\nError reading event logs: {e}"
            
    if not log_content.strip():
        log_content = "No logs yet. Waiting for bot to generate output..."
        
    return status_str, uptime_str, log_content

# Gradio Dashboard
with gr.Blocks(title="VisionIAS Bot Dashboard", css="footer {visibility: hidden}") as demo:
    gr.Markdown("# 🤖 VisionIAS Course & Media Downloader Bot Dashboard")
    gr.Markdown("This dashboard keeps the Hugging Face Space active and provides live status and console log monitoring.")
    
    with gr.Row():
        status_box = gr.Textbox(label="Bot Status", value="⚪ Initializing...", interactive=False)
        uptime_box = gr.Textbox(label="Uptime", value="00h 00m 00s", interactive=False)
        
    with gr.Tab("📋 Live Console Logs"):
        log_view = gr.Code(label="Console Logs (including errors/crashes)", value="Reading logs...", language="python", interactive=False)
        btn_refresh_logs = gr.Button("🔄 Refresh Console Logs")
        
    def update_dashboard():
        status_str, uptime_str, log_tail = get_status_info()
        return status_str, uptime_str, log_tail
        
    btn_refresh_logs.click(fn=update_dashboard, inputs=[], outputs=[status_box, uptime_box, log_view])
    
    # Auto-load initial stats
    demo.load(fn=update_dashboard, inputs=[], outputs=[status_box, uptime_box, log_view])

if __name__ == '__main__':
    demo.launch(
        server_name="0.0.0.0",
        server_port=7860
    )
