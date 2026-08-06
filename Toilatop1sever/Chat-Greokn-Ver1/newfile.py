"""
push_all.py — Đẩy (đè) TOÀN BỘ file .py/.txt/Dockerfile trong thư mục hiện
tại lên 1 HF Space, đọc token từ .env. Dùng khi có nhiều file cần update
cùng lúc (như đợt update v2 này) thay vì gọi push từng file 1.

Chuẩn bị:
  1. Giải nén crawler_v2.zip, sẽ có 2 thư mục: space1/ và space2/
  2. Đặt push_all.py vào TỪNG thư mục (space1/ và space2/), cạnh các file .py
  3. Cài: pip install huggingface_hub python-dotenv
  4. Tạo file .env cạnh push_all.py (mỗi thư mục 1 file .env riêng, vì mỗi
     Space có SPACE_ID khác nhau):
       HF_TOKEN=hf_xxxxxxxxxxxxxxxxxxxxxxxx
       SPACE_ID=Toilatop1sever/Chat-Greokn-Ver1

Cách dùng (chạy trong từng thư mục):
  cd space1
  python push_all.py

  cd ../space2
  python push_all.py
"""

import os
import sys
from pathlib import Path
from huggingface_hub import HfApi
from dotenv import load_dotenv

load_dotenv()

HF_TOKEN = os.environ.get("HF_TOKEN")
SPACE_ID = os.environ.get("SPACE_ID")

if not HF_TOKEN:
    print("[!!] Không tìm thấy HF_TOKEN trong .env. Kiểm tra lại file .env "
          "cạnh push_all.py có dòng: HF_TOKEN=hf_xxxx...")
    sys.exit(1)

if not SPACE_ID:
    print("[!!] Không tìm thấy SPACE_ID trong .env. Thêm dòng: "
          "SPACE_ID=username/space-name")
    sys.exit(1)

# Các phần mở rộng file sẽ được đẩy lên. Tự động quét toàn bộ file khớp
# trong thư mục hiện tại (không cần liệt kê tên từng file thủ công).
ALLOWED_EXTENSIONS = {".py", ".txt"}
ALLOWED_EXACT_NAMES = {"Dockerfile"}

# Các file/thư mục KHÔNG được đẩy lên (rác local, không phải source thật)
EXCLUDE_NAMES = {"push_all.py", ".env", "token.txt", "__pycache__"}

here = Path(__file__).parent
api = HfApi(token=HF_TOKEN)

files_to_push = []
for item in here.iterdir():
    if item.name in EXCLUDE_NAMES or item.name.startswith("."):
        continue
    if item.is_dir():
        continue
    if item.suffix in ALLOWED_EXTENSIONS or item.name in ALLOWED_EXACT_NAMES:
        files_to_push.append(item)

if not files_to_push:
    print("[!] Không tìm thấy file nào để đẩy trong thư mục hiện tại.")
    sys.exit(1)

print(f"Sẽ đẩy {len(files_to_push)} file lên Space: {SPACE_ID}")
for f in files_to_push:
    print(f"  - {f.name}")
print()

success, failed = 0, []
for local_path in files_to_push:
    print(f"[push] {local_path.name} ...", end=" ")
    try:
        api.upload_file(
            path_or_fileobj=str(local_path),
            path_in_repo=local_path.name,
            repo_id=SPACE_ID,
            repo_type="space",
            commit_message=f"update {local_path.name} (v2)",
        )
        print("OK")
        success += 1
    except Exception as e:
        print(f"LỖI: {e}")
        failed.append(local_path.name)

print(f"\nXong: {success}/{len(files_to_push)} file thành công.")
if failed:
    print(f"Thất bại: {', '.join(failed)}")
    print("Chạy lại script này để thử lại các file lỗi (file đã push OK sẽ "
          "chỉ bị ghi đè lại, không sao).")
