import polib
import deepl
import os
import uvicorn
from fastapi import FastAPI
import threading
import time
from fastapi.responses import FileResponse

app = FastAPI()

@app.get("/")
@app.head("/")
def read_root():
    return {"status": "ok"}

def run_web_server():
    uvicorn.run(app, host="0.0.0.0", port=7860)

import shutil
import os
from fastapi.responses import FileResponse

@app.get("/download")
def download_file():
    source_file = "uk.po"
    temp_file = "uk_download.po"
    
    if not os.path.exists(source_file):
        return {"error": "Файл перевода еще не существует"}
        
    try:
        shutil.copy(source_file, temp_file)
        
        return FileResponse(
            path=temp_file, 
            media_type='application/octet-stream', 
            filename='uk.po'
        )
    except Exception as e:
        return {"error": f"Ошибка при подготовке файла: {str(e)}"}

def start_translation():
    translator = deepl.Translator(os.environ.get("API"))
    po = polib.pofile("uk.po")
    
    for entry in po:
        if entry.msgid and not entry.msgstr:
            success = False
            while not success:
                try:
                    result = translator.translate_text(entry.msgid, source_lang="FR", target_lang="UK")
                    entry.msgstr = result.text
                    po.save()
                    success = True
                except Exception as e:
                    print(e)
    print("Done!")

if __name__ == "__main__":
    threading.Thread(target=run_web_server, daemon=True).start()
    start_translation()
    while True:
        time.sleep(60)