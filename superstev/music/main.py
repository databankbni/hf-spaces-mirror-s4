import os
import urllib.request
import cv2
import numpy as np
import face_recognition
from fastapi import FastAPI, File, UploadFile, Request
from ultralytics import YOLO

app = FastAPI()

# =========================================================================
# FASE 1: PERSIAPAN MODEL YOLOv8 (DETEKSI) & DATASET (CNN)
# =========================================================================

YOLO_MODEL_PATH = "yolov8n-face.pt"

if not os.path.exists(YOLO_MODEL_PATH):
    print("Mengunduh model YOLOv8 Face dari server Hugging Face...", flush=True)
    try:
        url = "https://huggingface.co/Bingsu/yolov8-face/resolve/main/yolov8n-face.pt"
        opener = urllib.request.build_opener()
        opener.addheaders = [('User-agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)')]
        urllib.request.install_opener(opener)
        urllib.request.urlretrieve(url, YOLO_MODEL_PATH)
        print("Download YOLOv8 Face berhasil!", flush=True)
    except Exception as e:
        print(f"Gagal download model khusus wajah. Menggunakan model YOLOv8 default. Error: {e}", flush=True)
        YOLO_MODEL_PATH = "yolov8n.pt" 

yolo_detector = YOLO(YOLO_MODEL_PATH)

dataset_dir = "dataset_wajah"
known_face_encodings = []
known_face_names = []
known_face_nims = []

print("Memulai proses pemuatan dataset wajah untuk CNN...", flush=True)

if not os.path.exists(dataset_dir):
    os.makedirs(dataset_dir)
    print(f"Folder {dataset_dir} dibuat.", flush=True)

for filename in os.listdir(dataset_dir):
    if filename.lower().endswith((".jpg", ".jpeg", ".png")):
        try:
            nim, nama_lengkap = filename.split("_", 1)
            nama = os.path.splitext(nama_lengkap)[0]
            
            filepath = os.path.join(dataset_dir, filename)
            image = face_recognition.load_image_file(filepath)
            
            encodings = face_recognition.face_encodings(image, num_jitters=10)
            if len(encodings) > 0:
                known_face_encodings.append(encodings[0])
                known_face_names.append(nama)
                known_face_nims.append(nim)
                print(f"[BERHASIL] Wajah termuat: {nama} ({nim})", flush=True)
        except Exception as e:
            print(f"[ERROR] Gagal memproses {filename}: {e}", flush=True)

print(f"Total wajah di database: {len(known_face_names)} referensi dasar.", flush=True)

# =========================================================================
# FASE 2: API PREDIKSI (YOLOv8 + CNN + SELF-LEARNING + LONG-TERM MEMORY)
# =========================================================================

@app.post("/predict")
async def predict_face(request: Request, file: UploadFile = None):
    try:
        contents = None
        if file is not None:
            contents = await file.read()
        else:
            contents = await request.body()
            
        if not contents:
            return {"data": [], "error": "Tidak ada gambar."}

        nparr = np.frombuffer(contents, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if img is None:
            print("-> [ERROR FATAL] Gagal decode gambar.", flush=True)
            return {"data": [], "error": "Gagal decode gambar."}
        
        # ---------------------------------------------------------
        # PENGOBATAN RESOLUSI & CAHAYA (CLAHE)
        # ---------------------------------------------------------
        tinggi, lebar = img.shape[:2]
        if tinggi < 300 or lebar < 300:
            img = cv2.resize(img, (lebar * 2, tinggi * 2), interpolation=cv2.INTER_CUBIC)

        rgb_img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

        lab_img = cv2.cvtColor(rgb_img, cv2.COLOR_RGB2LAB)
        l, a, b = cv2.split(lab_img)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        cl = clahe.apply(l)
        limg = cv2.merge((cl, a, b))
        rgb_img = cv2.cvtColor(limg, cv2.COLOR_LAB2RGB)

        # ---------------------------------------------------------
        # FITUR: AUTO-ROTATE (ANTI HP MIRING)
        # ---------------------------------------------------------
        rotations = [
            None,                            
            cv2.ROTATE_90_CLOCKWISE,         
            cv2.ROTATE_180,                  
            cv2.ROTATE_90_COUNTERCLOCKWISE   
        ]
        
        wajah_ketemu = False
        
        for rot in rotations:
            if rot is not None:
                test_img = cv2.rotate(rgb_img, rot)
            else:
                test_img = rgb_img
                
            results = yolo_detector(test_img, verbose=False)
            for r in results:
                if len(r.boxes) > 0:
                    wajah_ketemu = True
                    break
            if wajah_ketemu:
                rgb_img = test_img 
                break 

        if not wajah_ketemu:
            return {"data": []}

        # ---------------------------------------------------------
        # TAHAP 1: YOLOv8 MENCARI LOKASI WAJAH
        # ---------------------------------------------------------
        results = yolo_detector(rgb_img, verbose=False) 
        detected_faces = []
        
        for r in results:
            boxes = r.boxes
            for box in boxes:
                x1, y1, x2, y2 = box.xyxy[0]
                left, top, right, bottom = int(x1), int(y1), int(x2), int(y2)
                fr_box = (top, right, bottom, left)
                
                # ---------------------------------------------------------
                # TAHAP 2: CNN MENGEKSTRAK IDENTITAS & BELAJAR BERADAPTASI
                # ---------------------------------------------------------
                face_encodings = face_recognition.face_encodings(rgb_img, [fr_box], num_jitters=1)
                
                name = "Unknown"
                nim = "Unknown"
                
                if len(face_encodings) > 0:
                    face_encoding = face_encodings[0]
                    
                    if len(known_face_encodings) > 0:
                        face_distances = face_recognition.face_distance(known_face_encodings, face_encoding)
                        best_match_index = np.argmin(face_distances)
                        jarak_kemiripan = face_distances[best_match_index]
                        
                        print(f"-> Jarak kemiripan: {jarak_kemiripan:.3f}", flush=True)
                        
                        if jarak_kemiripan < 0.55: 
                            name = known_face_names[best_match_index]
                            nim = known_face_nims[best_match_index]
                            print(f"   [COCOK] Dikenali: {name}", flush=True)
                            
                            # =========================================================
                            # FITUR DYNAMIC MEMORY & LONG-TERM MEMORY
                            # =========================================================
                            if jarak_kemiripan < 0.45:
                                total_referensi = known_face_nims.count(nim)
                                if total_referensi < 10:
                                    # 1. Simpan ke RAM (Memori Sementara)
                                    known_face_encodings.append(face_encoding)
                                    known_face_names.append(name)
                                    known_face_nims.append(nim)
                                    print(f"   [AI ADAPTASI] Wajah {name} dihafal ke RAM! (Referensi ke-{total_referensi + 1}/10)", flush=True)
                                    
                                    # 2. Simpan ke Harddisk (Memori Permanen)
                                    try:
                                        bgr_save = cv2.cvtColor(rgb_img, cv2.COLOR_RGB2BGR)
                                        face_crop = bgr_save[top:bottom, left:right]
                                        
                                        nama_file_baru = f"{dataset_dir}/{nim}_{name}_var{total_referensi}.jpg"
                                        cv2.imwrite(nama_file_baru, face_crop)
                                        print(f"   [LONG-TERM MEMORY] Wajah {name} berhasil disimpan permanen sebagai: {nama_file_baru}", flush=True)
                                    except Exception as e:
                                        print(f"   [ERROR MEMORY] Gagal menyimpan file fisik: {e}", flush=True)
                            # =========================================================
                        else:
                            print(f"   [TIDAK DIKENAL] Wajah kurang identik.", flush=True)
                            
                if len(face_encodings) > 0:
                    detected_faces.append({
                        "nim": nim,
                        "name": name,
                        "box": [left, top, right, bottom] 
                    })
                
        return {"data": detected_faces}
        
    except Exception as e:
        print(f"[ERROR FATAL]: {str(e)}", flush=True)
        return {"data": [], "error": str(e)}

@app.get("/")
def home():
    return {"message": "Server YOLOv8 + CNN Active dengan Fitur Adaptasi Permanen!"}