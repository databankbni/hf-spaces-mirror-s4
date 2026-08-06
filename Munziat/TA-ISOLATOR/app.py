import os

# ====================================================================
# 1. LIMITASI LEVEL OS (WAJIB DI BARIS PERTAMA)
# Mencegah CPU thread nyangkut dan memicu deadlock di server gratis
# ====================================================================
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["VECLIB_MAXIMUM_THREADS"] = "1"
os.environ["NUMEXPR_NUM_THREADS"] = "1"
os.environ["ONNXRUNTIME_INTER_OP_NUM_THREADS"] = "1"
os.environ["ONNXRUNTIME_INTRA_OP_NUM_THREADS"] = "1"

import gradio as gr
import onnxruntime as ort
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont
import base64
import glob
import shutil
from datetime import datetime
from io import BytesIO
import pandas as pd

print("[LOG] Inisialisasi Aplikasi Mode Murni ONNX dengan Safety Net...", flush=True)

# ====================================================================
# 2. INISIALISASI ONNX SESSIONS & SAFETY NET
# ====================================================================
sess_options = ort.SessionOptions()
sess_options.intra_op_num_threads = 1
sess_options.inter_op_num_threads = 1
sess_options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL

# Deklarasi variabel awal (Safety Net)
session_yolo = None
session_cnn = None
input_yolo_name = None
input_cnn_name = None

print("[LOG] Memuat model YOLO ONNX...", flush=True)
try:
    session_yolo = ort.InferenceSession("best.onnx", sess_options, providers=['CPUExecutionProvider'])
    input_yolo_name = session_yolo.get_inputs()[0].name
    print("[LOG] [SUKSES] Model YOLO ONNX siap!", flush=True)
except Exception as e:
    print(f"[LOG] [ERROR] Gagal memuat best.onnx: {e}", flush=True)

print("[LOG] Memuat model CNN ONNX...", flush=True)
try:
    # Pastikan file best_model_transfer.onnx sudah dibersihkan dari layer augmentasi
    session_cnn = ort.InferenceSession("best_model_transfer.onnx", sess_options, providers=['CPUExecutionProvider'])
    input_cnn_name = session_cnn.get_inputs()[0].name
    print("[LOG] [SUKSES] Model CNN ONNX siap!", flush=True)
except Exception as e:
    print(f"[LOG] [ERROR] Gagal memuat CNN ONNX: {e}", flush=True)

# ====================================================================
# 3. VARIABEL & FUNGSI UTILITAS
# ====================================================================
HISTORI_DIR = "histori_deteksi"
if not os.path.exists(HISTORI_DIR):
    os.makedirs(HISTORI_DIR)

class_names = [
    'kaca_bersih',
    'kaca_polutan',
    'keramik_korosi',
    'keramik_korosi+polutan',
    'keramik_bersih',
    'keramik_polutan'
]

def image_to_base64(img_pil):
    buff = BytesIO()
    img_pil.save(buff, format="PNG")
    img_str = base64.b64encode(buff.getvalue()).decode("utf-8")
    return f"data:image/png;base64,{img_str}"

# Fungsi NMS (Non-Maximum Suppression) Manual untuk YOLO ONNX
def nms(boxes, scores, iou_thresh=0.45):
    if len(boxes) == 0:
        return []
    boxes = np.array(boxes)
    scores = np.array(scores)
    x1, y1, x2, y2 = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
    areas = (x2 - x1) * (y2 - y1)
    order = scores.argsort()[::-1]
    keep = []
    while order.size > 0:
        i = order[0]
        keep.append(i)
        xx1 = np.maximum(x1[i], x1[order[1:]])
        yy1 = np.maximum(y1[i], y1[order[1:]])
        xx2 = np.minimum(x2[i], x2[order[1:]])
        yy2 = np.minimum(y2[i], y2[order[1:]])
        w = np.maximum(0.0, xx2 - xx1)
        h = np.maximum(0.0, yy2 - yy1)
        inter = w * h
        iou = inter / (areas[i] + areas[order[1:]] - inter)
        inds = np.where(iou <= iou_thresh)[0]
        order = order[inds + 1]
    return keep

# ====================================================================
# 4. LOGIKA UTAMA (DETEKSI YOLO & KLASIFIKASI CNN ONNX)
# ====================================================================
def proses_deteksi_dan_klasifikasi(image):
    print("\n[LOG] Memproses gambar baru...", flush=True)
    
    # --- JARING PENGAMAN (SAFETY NET) ---
    if session_yolo is None or session_cnn is None:
        print("[LOG] [GAGAL] Eksekusi ditolak. Model belum siap.", flush=True)
        pesan_error = """
        <div style="background-color: #fee2e2; border: 1px solid #ef4444; border-radius: 8px; padding: 15px; text-align: center; color: #b91c1c;">
            <strong>🚨 Gagal Memproses: Model AI Belum Siap</strong><br>
            Salah satu atau kedua model (YOLO/CNN) gagal dimuat di memori server.<br>
            Silakan periksa tab Logs di Hugging Face untuk detail error.
        </div>
        """
        return image, pesan_error, pd.DataFrame(columns=["Kelas Isolator", "Jumlah Ditemukan"])
        
    if image is None:
        return None, "<p style='text-align:center;'>Silakan unggah gambar terlebih dahulu.</p>", pd.DataFrame()
    
    # --- STAGE 1: PRE-PROCESSING & INFERENSI YOLO ---
    img_pil = image.convert("RGB")
    img_array_asli = np.array(img_pil)
    orig_h, orig_w = img_array_asli.shape[:2]
    
    img_resized = cv2.resize(img_array_asli, (640, 640))
    img_blob = img_resized.transpose(2, 0, 1)[np.newaxis, :, :, :].astype(np.float32) / 255.0
    
    print("[LOG] Menjalankan inferensi YOLO ONNX...", flush=True)
    outputs = session_yolo.run(None, {input_yolo_name: img_blob})
    preds = outputs[0][0].T 
    
    boxes_mentah = []
    scores_mentah = []
    
    for row in preds:
        box = row[:4]
        class_scores = row[4:]
        max_score = np.max(class_scores)
        
        if max_score >= 0.5:
            cx, cy, w, h = box
            x1 = cx - w / 2
            y1 = cy - h / 2
            x2 = cx + w / 2
            y2 = cy + h / 2
            
            x1 = int(max(0, x1 * orig_w / 640))
            y1 = int(max(0, y1 * orig_h / 640))
            x2 = int(min(orig_w, x2 * orig_w / 640))
            y2 = int(min(orig_h, y2 * orig_h / 640))
            
            if x2 > x1 and y2 > y1:
                boxes_mentah.append([x1, y1, x2, y2])
                scores_mentah.append(max_score)
                
    keep_indices = nms(boxes_mentah, scores_mentah, iou_thresh=0.45)
    final_boxes = [boxes_mentah[i] for i in keep_indices]
    
    gambar_utama = img_pil.copy()
    draw = ImageDraw.Draw(gambar_utama)
    
    ukuran_teks = 24  # Silakan ubah angka ini jika masih kurang besar (misal: 32 atau 40)
    try:
        # Mencoba memuat font bawaan Linux (Ubuntu/Debian) yang ada di Hugging Face
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", ukuran_teks)
    except IOError:
        try:
            # Alternatif font Linux lainnya
            font = ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", ukuran_teks)
        except IOError:
            # Jika semua gagal, baru pakai font bawaan yang kecil
            font = ImageFont.load_default()
    # ---------------------------------------------------------
    
    html_content = """<div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); gap: 15px; margin-top: 10px;">"""
    ditemukan = False
    deteksi_count = {name: 0 for name in class_names}
    
    # --- STAGE 2: PRE-PROCESSING & INFERENSI CNN ---
    print(f"[LOG] Ditemukan {len(final_boxes)} box dari YOLO. Melanjutkan ke CNN...", flush=True)
    
    for box in final_boxes:
        x1, y1, x2, y2 = box
        
        # Pindahkan perintah menggambar Bounding Box ke bawah,
        # agar kita bisa menempelkan nama kelas dan akurasi dari CNN
        
        crop_array = img_array_asli[y1:y2, x1:x2]
        crop_img = Image.fromarray(crop_array)
        
        # Konversi ke format yang sesuai dengan CNN ONNX
        cnn_input = crop_img.resize((224, 224))
        cnn_array = np.array(cnn_input, dtype=np.float32) / 255.0
        cnn_array = np.expand_dims(cnn_array, axis=0)
        
        cnn_preds = session_cnn.run(None, {input_cnn_name: cnn_array})[0]
        
        class_idx = np.argmax(cnn_preds[0])
        confidence = 100 * np.max(cnn_preds[0])
        label = class_names[class_idx]
        
        if confidence >= 50:
            ditemukan = True
            deteksi_count[label] += 1
            
            # --- MENGGAMBAR BOUNDING BOX + TEKS CNN DI GAMBAR UTAMA ---
            draw.rectangle([x1, y1, x2, y2], outline="#ef4444", width=3) # Kotak Merah
            
            # Teks yang akan ditampilkan (Contoh: keramik_polutan 92.5%)
            teks_label = f"{label} {confidence:.1f}%"
            
            # Mendapatkan ukuran teks agar bisa membuat background kotak
            bbox_teks = draw.textbbox((x1, y1), teks_label, font=font)
            lebar_teks = bbox_teks[2] - bbox_teks[0]
            tinggi_teks = bbox_teks[3] - bbox_teks[1]
            
            # Menggambar background teks (merah solid) agar teks warna putih mudah dibaca
            bg_x1 = x1
            bg_y1 = max(0, y1 - tinggi_teks - 6) # Tarik ke atas kotak
            bg_x2 = x1 + lebar_teks + 6
            bg_y2 = max(0, y1)
            
            draw.rectangle([bg_x1, bg_y1, bg_x2, bg_y2], fill="#ef4444")
            draw.text((bg_x1 + 3, bg_y1 + 1), teks_label, fill="white", font=font)
            # --------------------------------------------------------
            
            waktu = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            nama_file = f"{label}_{waktu}.png"
            path_simpan = os.path.join(HISTORI_DIR, nama_file)
            crop_img.save(path_simpan)
            
            b64_img = image_to_base64(crop_img)
            html_content += f"""
            <div style="border: 1px solid #e5e7eb; border-radius: 12px; padding: 12px; background-color: #ffffff; text-align: center; box-shadow: 0 4px 6px rgba(0,0,0,0.05);">
                <img src="{b64_img}" style="width: 100%; height: 120px; object-fit: contain; border-radius: 6px; margin-bottom: 10px; background-color: #f3f4f6;">
                <div style="font-weight: 800; font-size: 15px; color: #1f2937; margin-bottom: 4px;">{label}</div>
                <div style="font-size: 14px; color: #059669; font-weight: 700; background-color: #d1fae5; padding: 2px 6px; border-radius: 4px; display: inline-block;">
                    Conf: {confidence:.2f}%
                </div>
            </div>
            """
    
    html_content += "</div>"
    
    tabel_data = [{"Kelas Isolator": k, "Jumlah Ditemukan": v} for k, v in deteksi_count.items() if v > 0]
    df_overview = pd.DataFrame(tabel_data) if tabel_data else pd.DataFrame(columns=["Kelas Isolator", "Jumlah Ditemukan"])
    
    if not ditemukan:
        html_content = "<p style='text-align:center; color:red; font-weight:bold;'>Tidak ada isolator yang terdeteksi atau memenuhi standar keyakinan (>= 50%).</p>"
    
    print("[LOG] Pemrosesan gambar selesai.", flush=True)
    return gambar_utama, html_content, df_overview

# ====================================================================
# 5. FUNGSI HISTORI & NAVIGASI UI
# ====================================================================
def muat_histori():
    file_list = glob.glob(os.path.join(HISTORI_DIR, "*.png"))
    file_list.sort(key=os.path.getmtime, reverse=True)
    galeri_data = []
    for file_path in file_list:
        nama_file = os.path.basename(file_path)
        nama_tanpa_ext = os.path.splitext(nama_file)[0]
        parts = nama_tanpa_ext.split('_')
        label_klasifikasi = "_".join(parts[:-3]) 
        caption_rapi = label_klasifikasi.replace('_', ' ').title()
        galeri_data.append((file_path, caption_rapi))
    return galeri_data

def siapkan_download_histori():
    zip_filename = "histori_isolator_backup"
    shutil.make_archive(zip_filename, 'zip', HISTORI_DIR)
    return gr.update(value=f"{zip_filename}.zip", visible=True)

def hapus_semua_histori():
    file_list = glob.glob(os.path.join(HISTORI_DIR, "*.png"))
    for f in file_list:
        try: os.remove(f)
        except: pass
    return []

def tampilkan_home(): return gr.update(visible=True), gr.update(visible=False), gr.update(visible=False)
def tampilkan_deteksi(): return gr.update(visible=False), gr.update(visible=True), gr.update(visible=False)
def tampilkan_histori(): return gr.update(visible=False), gr.update(visible=False), gr.update(visible=True), muat_histori()

# ====================================================================
# 6. DESAIN UI / UX DASHBOARD GRADIO
# ====================================================================
tema_dashboard = gr.themes.Soft(
    primary_hue="indigo",
    secondary_hue="slate",
    font=[gr.themes.GoogleFont("Inter"), "ui-sans-serif", "sans-serif"]
)

css_tambahan = """
.sidebar-panel { background-color: #1e293b; padding: 20px; border-radius: 12px; height: 100%; min-height: 80vh; }
.sidebar-btn { background-color: #324666 !important; border: none !important; color: white !important; font-weight: bold !important; text-align: left !important; justify-content: flex-start !important; margin-bottom: 10px !important; }
.sidebar-btn:hover { background-color: #334155 !important; }
.konten-panel { padding: 20px; }
"""

with gr.Blocks() as app:
    with gr.Row():
        with gr.Column(scale=1, elem_classes="sidebar-panel"):
            btn_menu_home = gr.Button("Dashboard", elem_classes="sidebar-btn")
            btn_menu_deteksi = gr.Button("Deteksi dan Klasifikasi", elem_classes="sidebar-btn")
            btn_menu_histori = gr.Button("Histori Gambar", elem_classes="sidebar-btn")
            
        with gr.Column(scale=4, elem_classes="konten-panel"):
            with gr.Group(visible=True) as page_home:
                gr.Markdown("## 👋 Selamat Datang di Website Klasifikasi Isolator")
                gr.Markdown("""
                Website ini dirancang untuk mendeteksi dan menganalisis kondisi isolator pada saluran transmisi secara otomatis menggunakan arsitektur AI two-stage.
                </br> Stage 1 (Deteksi): Menggunakan YOLOv11s untuk mendeteksi koordinat bounding box isolator secara akurat.
                </br> Stage 2 (Klasifikasi): Setiap hasil crop diumpankan ke CNN khusus untuk klasifikasi kondisi material (seperti bersih, korosi, polutan, atau korosi+polutan).
                </br></br>Overview Otomatis: Panel rekapitulasi jumlah per kelas secara otomatis terbangun setiap kali deteksi selesai dijalankan.
                """)
            
            with gr.Group(visible=False) as page_deteksi:
                gr.Markdown("## Deteksi & Analisis Kondisi Isolator")
                tabel_overview = gr.Dataframe(headers=["Kelas Isolator", "Jumlah Ditemukan"], interactive=False, row_count=3)
                gr.Markdown("---")
                with gr.Row():
                    with gr.Column(scale=1):
                        input_image = gr.Image(type="pil", sources=["upload", "webcam"], label="Unggah Foto / Buka Kamera", height=350)
                        btn_mulai = gr.Button("Mulai Analisis", variant="primary")
                    with gr.Column(scale=1):
                        output_main = gr.Image(type="pil", label="Hasil Deteksi YOLO", height=350)
                gr.Markdown("### Rincian Klasifikasi Otomatis")
                output_html = gr.HTML()
                
            with gr.Group(visible=False) as page_histori:
                gr.Markdown("## Histori Deteksi")
                with gr.Row():
                    btn_refresh_histori = gr.Button("🔄 Segarkan", variant="secondary")
                    btn_download_histori = gr.Button("⬇️ Download ZIP", variant="primary")
                    btn_hapus_histori = gr.Button("🗑️ Hapus Semua", variant="stop")
                output_file_download = gr.File(label="Silakan Download File Anda", visible=False)
                galeri_histori = gr.Gallery(label="Galeri Histori Isolator", show_label=False, columns=[4], rows=[3], object_fit="contain", height="auto")

    # --- EVENT LISTENER ---
    btn_mulai.click(fn=proses_deteksi_dan_klasifikasi, inputs=input_image, outputs=[output_main, output_html, tabel_overview])
    btn_menu_home.click(fn=tampilkan_home, inputs=[], outputs=[page_home, page_deteksi, page_histori])
    btn_menu_deteksi.click(fn=tampilkan_deteksi, inputs=[], outputs=[page_home, page_deteksi, page_histori])
    btn_menu_histori.click(fn=tampilkan_histori, inputs=[], outputs=[page_home, page_deteksi, page_histori, galeri_histori])
    btn_refresh_histori.click(fn=muat_histori, inputs=[], outputs=[galeri_histori])
    btn_download_histori.click(fn=siapkan_download_histori, inputs=[], outputs=[output_file_download])
    btn_hapus_histori.click(fn=hapus_semua_histori, inputs=[], outputs=[galeri_histori])

print("[LOG] Melaunching UI Dashboard...", flush=True)
app.launch(theme=tema_dashboard, css=css_tambahan)