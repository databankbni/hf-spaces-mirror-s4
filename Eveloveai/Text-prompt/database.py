# database.py
import sqlite3

def init_db():
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    # ဇာတ်လမ်းသိမ်းရန် Table
    c.execute('''CREATE TABLE IF NOT EXISTS scenes 
                 (id INTEGER PRIMARY KEY, scene_num INTEGER, prompt TEXT)''')
    conn.commit()
    conn.close()

init_db() # ဖိုင်အလုပ်လုပ်ချိန်တိုင်း DB ကို စစ်ဆေးမယ်
