import gradio as gr
import pandas as pd
import numpy as np
import base64
import os
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import KNNImputer
from pymoo.core.problem import Problem
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.optimize import minimize
import warnings
warnings.filterwarnings('ignore')

# ==========================================
# 1. INISIALISASI MESIN AI (TRAINING DATA)
# ==========================================
print("Membangunkan AI dan membaca data matriks historis...")

file_path = 'MATRIKS_DSS_NSGA2_FINAL_BATCH_AKTUAL.xlsx'
if not os.path.exists(file_path):
    raise FileNotFoundError(f"⚠️ File Excel tidak ditemukan! Pastikan '{file_path}' sudah di-upload ke Colab/Hugging Face.")

df = pd.read_excel(file_path)
df.columns = df.columns.str.strip()

X_columns = [
    'Kepadatan (batang/plot)', 'Diameter Batang Rata-rata (cm)', 
    'Luas Basal Area (m²/plot)', 'Proporsi Batang Tua', 
    'Elevasi Aktual (mdpl)', 'Slope / Kelerengan (Skor 1-3)', 
    'Intensitas Panen AKTUAL (Fisik)', 'Waktu Sejak Panen AKTUAL (thn)', 
    'Frekuensi Panen AKTUAL (kali/thn)'
]
target_col = 'Stok Karbon Awal (kg/plot)'
X = df[X_columns]
y = df[target_col]

# Ekstraksi Batas Ekstrem (Boundary Conditions) untuk Sistem Clipping
batas_historis = {}
for col in X_columns:
    batas_historis[col] = {
        'min': df[col].min(),
        'max': df[col].max()
    }

# Ekstraksi Modus Diameter untuk Konversi Karbon ke Fisik Batang (Zar, 2010)
# Ini akan menghasilkan angka ~6.39 cm dan karbon per batang ~5.05 kg
mode_diameter = df['Diameter Batang Rata-rata (cm)'].mode()[0]
agb_per_batang_mode = 0.0602 * (mode_diameter ** 2.795) # Rumus Sumarga dkk. (2025)
karbon_per_batang_mode = agb_per_batang_mode * 0.47     # Fraksi Karbon IPCC

# Melatih Random Forest & KNN
rf_model = RandomForestRegressor(n_estimators=500, random_state=42, n_jobs=-1)
rf_model.fit(X, y)

knn_imputer = KNNImputer(n_neighbors=5, weights='distance')
knn_imputer.fit(X)

# Parameter Global
batas_bawah_int_historis = df[df['Intensitas Panen AKTUAL (Fisik)'] > 0]['Intensitas Panen AKTUAL (Fisik)'].min()
max_frekuensi_historis = float(df['Frekuensi Panen AKTUAL (kali/thn)'].max())
if max_frekuensi_historis < 4.0:
    max_frekuensi_historis = 4.0

print(f"✅ AI Siap! Modus Diameter: {round(mode_diameter, 2)} cm (Kapasitas: {round(karbon_per_batang_mode, 2)} kg C/batang)")

# ==========================================
# 2. KELAS OPTIMASI NSGA-II
# ==========================================
class TataKelolaBambuVectorized(Problem):
    def __init__(self, baris_fitur_dict, stok_awal, batas_bawah_int, batas_atas_int, batas_bawah_frek, batas_atas_frek):
        super().__init__(n_var=2, n_obj=2, 
                         xl=np.array([batas_bawah_int, batas_bawah_frek]),
                         xu=np.array([batas_atas_int, batas_atas_frek]))
        self.stok_awal = stok_awal
        self.X_base = np.array([[baris_fitur_dict[col] for col in X_columns]])
        self.idx_kepadatan = X_columns.index('Kepadatan (batang/plot)')
        self.idx_basal = X_columns.index('Luas Basal Area (m²/plot)')
        self.idx_int = X_columns.index('Intensitas Panen AKTUAL (Fisik)')
        self.idx_frek = X_columns.index('Frekuensi Panen AKTUAL (kali/thn)')

    def _evaluate(self, X_pop, out, *args, **kwargs):
        intensitas_array = X_pop[:, 0]
        frekuensi_array = np.round(X_pop[:, 1])

        f1 = -1.0 * (self.stok_awal * intensitas_array)
        
        n_samples = X_pop.shape[0]
        X_batch = np.repeat(self.X_base, n_samples, axis=0)

        X_batch[:, self.idx_kepadatan] = np.maximum(0, X_batch[:, self.idx_kepadatan] * (1 - intensitas_array))
        X_batch[:, self.idx_basal] = np.maximum(0, X_batch[:, self.idx_basal] * (1 - intensitas_array))
        X_batch[:, self.idx_int] = intensitas_array
        X_batch[:, self.idx_frek] = frekuensi_array
        
        karbon_akhir_array = rf_model.predict(X_batch)

        batas_atap = self.stok_awal * 2.5
        karbon_akhir_array = np.where(karbon_akhir_array > batas_atap, batas_atap, karbon_akhir_array)

        f2 = -1.0 * karbon_akhir_array

        out["F"] = np.column_stack([f1, f2])

# ==========================================
# 3. TRIPLE INJEKSI GAMBAR BACKGROUND
# ==========================================
try:
    with open("bambu.jpg", "rb") as img_file:
        b64_utama = base64.b64encode(img_file.read()).decode('utf-8')
        bg_utama_url = f"data:image/jpeg;base64,{b64_utama}"
except: bg_utama_url = ""

try:
    with open("panel_bambu.jpg", "rb") as img_file:
        b64_panel = base64.b64encode(img_file.read()).decode('utf-8')
        bg_panel_url = f"data:image/jpeg;base64,{b64_panel}"
except: bg_panel_url = "" 

try:
    with open("tekstur_bambu.jpg", "rb") as img_file:
        b64_input = base64.b64encode(img_file.read()).decode('utf-8')
        bg_input_url = f"data:image/jpeg;base64,{b64_input}"
except: bg_input_url = "" 

# ==========================================
# 4. TEMA VISUAL BAMBU CANGGIH (CSS)
# ==========================================
bambu_css = f"""
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;700&display=swap');

body, gradio-app, .gradio-container, .main, .app, #root {{
    background-image: url('{bg_utama_url}') !important;
    background-size: cover !important;
    background-position: center !important;
    background-attachment: fixed !important;
    font-family: 'Outfit', sans-serif !important;
    border: none !important;
}}

.gradio-container {{
    --body-background-fill: transparent !important;
    --background-fill-primary: transparent !important;
    --background-fill-secondary: transparent !important;
}}

.gr-box, .gr-panel, .gr-accordion, .gr-block {{
    background-image: linear-gradient(rgba(10, 25, 12, 0.85), rgba(10, 25, 12, 0.85)), url('{bg_panel_url}') !important;
    background-size: cover !important;
    background-position: center !important;
    border: 1px solid rgba(255, 255, 255, 0.3) !important;
    border-radius: 16px !important;
    box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.8) !important;
}}

h1, h2, h3, p, label, .gr-form-label, span, .markdown-text, .gr-accordion-content, li {{
    color: #ffffff !important;
    text-shadow: 1px 1px 4px rgba(0,0,0,1) !important;
}}

h1 {{
    font-weight: 700 !important;
    letter-spacing: 1px !important;
    text-shadow: 0px 4px 15px rgba(0,0,0,1) !important;
}}

input[type="number"], input[type="text"], .gr-input, .gr-box-body, .gr-form, .gr-form > div {{
    background-image: linear-gradient(rgba(15, 30, 15, 0.7), rgba(15, 30, 15, 0.7)), url('{bg_input_url}') !important;
    background-size: cover !important;
    background-position: center !important;
    color: white !important;
    border: 1px solid rgba(255, 255, 255, 0.3) !important;
    border-radius: 10px !important;
}}

input[type=range] {{
    -webkit-appearance: none;
    width: 100%;
    background: transparent !important;
}}

input[type=range]::-webkit-slider-runnable-track {{
    width: 100%;
    height: 12px;
    background: repeating-linear-gradient(90deg, #689f38, #689f38 30px, #2e7d32 30px, #2e7d32 33px) !important; 
    border-radius: 6px;
    border: 1px solid #000;
    box-shadow: inset 0 1px 5px rgba(0,0,0,0.8);
}}

input[type=range]::-webkit-slider-thumb {{
    -webkit-appearance: none;
    height: 26px;
    width: 26px;
    margin-top: -8px; 
    background: linear-gradient(135deg, #8bc34a 0%, #33691e 100%) !important;
    border: 2px solid #ffffff !important;
    border-radius: 0 50% 50% 50% !important; 
    transform: rotate(45deg) !important;
    box-shadow: 2px 2px 8px rgba(0,0,0,0.9) !important;
    cursor: pointer;
    transition: transform 0.2s;
}}

input[type=range]::-webkit-slider-thumb:hover {{
    transform: rotate(45deg) scale(1.15) !important;
    box-shadow: 0 0 12px #8bc34a !important;
}}

button.primary {{
    background: linear-gradient(135deg, #2e7d32 0%, #1b5e20 100%) !important;
    border: 1px solid rgba(255,255,255,0.4) !important;
    border-radius: 12px !important;
    color: white !important;
    font-weight: 600 !important;
    letter-spacing: 1.5px !important;
    font-size: 16px !important;
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.8) !important;
    transition: all 0.3s ease !important;
}}

button.primary:hover {{
    transform: translateY(-2px) !important;
    box-shadow: 0 8px 25px rgba(0, 0, 0, 1) !important;
    background: linear-gradient(135deg, #388e3c 0%, #2e7d32 100%) !important;
}}
"""

# ==========================================
# 5. FUNGSI LOGIKA UTAMA (PREDIKSI & CLIPPING)
# ==========================================
def jalankan_kalkulator_petani(kepadatan, proporsi_tua, slope, diameter, basal_area, elevasi, int_aktual, waktu_panen, frek_aktual, karbon_awal_input):
    
    input_mentah = {
        'Kepadatan (batang/plot)': kepadatan,
        'Diameter Batang Rata-rata (cm)': diameter if diameter > 0 else np.nan,
        'Luas Basal Area (m²/plot)': basal_area if basal_area > 0 else np.nan,
        'Proporsi Batang Tua': proporsi_tua,
        'Elevasi Aktual (mdpl)': elevasi if elevasi > 0 else np.nan,
        'Slope / Kelerengan (Skor 1-3)': slope,
        'Intensitas Panen AKTUAL (Fisik)': int_aktual if int_aktual > 0 else np.nan,
        'Waktu Sejak Panen AKTUAL (thn)': waktu_panen if waktu_panen > 0 else np.nan,
        'Frekuensi Panen AKTUAL (kali/thn)': frek_aktual if frek_aktual > 0 else np.nan
    }
    
    # PROSES CLIPPING (Mencegah Ekstrapolasi Random Forest)
    peringatan_sistem = []
    for col, val in input_mentah.items():
        if pd.notna(val):
            val_min = batas_historis[col]['min']
            val_max = batas_historis[col]['max']
            
            if val < val_min:
                input_mentah[col] = val_min
                peringatan_sistem.append(f"<li><b>{col.split(' (')[0]}</b> dinaikkan ke batas minimum alamiah ({round(val_min, 2)})</li>")
            elif val > val_max:
                input_mentah[col] = val_max
                peringatan_sistem.append(f"<li><b>{col.split(' (')[0]}</b> dipotong ke batas maksimal alamiah ({round(val_max, 2)})</li>")

    df_input = pd.DataFrame([input_mentah], columns=X_columns)
    array_imputed = knn_imputer.transform(df_input)
    fitur_input_web = dict(zip(X_columns, array_imputed[0]))
    df_fitur_lengkap = pd.DataFrame([fitur_input_web], columns=X_columns)
    
    if karbon_awal_input > 0:
        karbon_awal_final = karbon_awal_input
    else:
        karbon_awal_final = rf_model.predict(df_fitur_lengkap)[0]
        
    batas_atas_int = fitur_input_web['Proporsi Batang Tua']
    if batas_atas_int <= batas_bawah_int_historis:
        batas_bawah_int = batas_atas_int
    else:
        batas_bawah_int = batas_bawah_int_historis
        
    batas_bawah_frek = 1.0
    batas_atas_frek = max_frekuensi_historis
    
    if batas_atas_int > 0:
        masalah = TataKelolaBambuVectorized(fitur_input_web, karbon_awal_final, batas_bawah_int, batas_atas_int, batas_bawah_frek, batas_atas_frek)
        algoritma = NSGA2(pop_size=100)
        hasil = minimize(masalah, algoritma, ('n_gen', 100), seed=42, verbose=False)
        
        F_pareto = hasil.F
        X_pareto = hasil.X
        
        F_norm = (F_pareto - F_pareto.min(axis=0)) / (F_pareto.max(axis=0) - F_pareto.min(axis=0) + 1e-8)
        jarak_utopia = np.sqrt(F_norm[:, 0]**2 + F_norm[:, 1]**2)
        idx_pemenang = np.argmin(jarak_utopia)
        
        int_final = min(X_pareto[idx_pemenang][0], batas_atas_int)
        frek_final = int(np.round(X_pareto[idx_pemenang][1]))
        sisa_c_final = -1.0 * F_pareto[idx_pemenang][1]
    else:
        int_final, frek_final, sisa_c_final = 0.0, 0, karbon_awal_final

    # ====================================================
    # KONVERSI KARBON KE JUMLAH BATANG BERDASARKAN MODUS
    # ====================================================
    # Memakai nilai karbon_per_batang_mode (5.05 kg) yang sudah dikalkulasi saat inisialisasi AI
    if karbon_per_batang_mode > 0:
        estimasi_batang_sisa = int(np.round(sisa_c_final / karbon_per_batang_mode))
    else:
        estimasi_batang_sisa = 0

    # Merakit Pesan Peringatan Ekstrapolasi Jika Ada
    html_peringatan = ""
    if peringatan_sistem:
        html_peringatan = f"""
        <div style='background-color: rgba(255, 193, 7, 0.2); border-left: 5px solid #ffc107; padding: 12px; margin-bottom: 15px; border-radius: 5px;'>
            <h4 style='color: #ffca28; margin: 0 0 5px 0; font-weight: bold;'>⚠️ Penyesuaian Ekstrapolasi:</h4>
            <p style='margin: 0; font-size: 13px; color: #fff;'>Input Anda melebihi rentang wajar biologis. Mesin otomatis menyesuaikan data untuk menjaga akurasi:</p>
            <ul style='margin: 5px 0 0 15px; font-size: 12px;'>
                {''.join(peringatan_sistem)}
            </ul>
        </div>
        """

    hasil_html = f"""
    <div style='background-image: linear-gradient(rgba(10, 25, 12, 0.85), rgba(10, 25, 12, 0.85)), url("{bg_panel_url}"); background-size: cover; background-position: center; padding: 25px; border-radius: 12px; border-left: 6px solid #8bc34a; box-shadow: 0 4px 20px rgba(0,0,0,0.8); font-family: "Outfit", sans-serif;'>
        <h2 style='color: #ffffff; margin-top:0; font-weight: 700; letter-spacing: -0.5px;'>Hasil Analisis Kelestarian AI</h2>
        {html_peringatan}
        <p style='font-size: 15px; color: #e0e0e0;'>Berdasarkan proyeksi algoritma terhadap kondisi rumpun bambu yang diinput, sistem merekomendasikan tata kelola berikut:</p>
        
        <div style='display: grid; grid-template-columns: 1fr; gap: 12px; margin-top: 15px;'>
            <div style='background-image: linear-gradient(rgba(15, 30, 15, 0.7), rgba(15, 30, 15, 0.7)), url("{bg_input_url}"); background-size: cover; background-position: center; padding: 15px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.2);'>
                <span style='font-size: 13px; color: #aed581; font-weight: 600; text-transform: uppercase;'>Batas Maksimal Penebangan</span><br>
                <span style='font-size: 24px; color: #ffffff; font-weight: 700;'>{round(int_final * 100, 2)}%</span> <span style='color: #bdbdbd;'>dari total populasi batang</span>
            </div>
            
            <div style='background-image: linear-gradient(rgba(15, 30, 15, 0.7), rgba(15, 30, 15, 0.7)), url("{bg_input_url}"); background-size: cover; background-position: center; padding: 15px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.2);'>
                <span style='font-size: 13px; color: #aed581; font-weight: 600; text-transform: uppercase;'>Frekuensi Panen Optimal</span><br>
                <span style='font-size: 24px; color: #ffffff; font-weight: 700;'>{frek_final} Kali</span> <span style='color: #bdbdbd;'>dalam siklus satu tahun</span>
            </div>
            
            <div style='background-image: linear-gradient(rgba(15, 30, 15, 0.7), rgba(15, 30, 15, 0.7)), url("{bg_input_url}"); background-size: cover; background-position: center; padding: 15px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.2);'>
                <span style='font-size: 13px; color: #aed581; font-weight: 600; text-transform: uppercase;'>Target Sisa Tegakan (Retensi)</span><br>
                <span style='font-size: 24px; color: #ffffff; font-weight: 700;'>~ {estimasi_batang_sisa} Batang</span> <span style='color: #bdbdbd;'>dibiarkan hidup (setara {round(sisa_c_final, 1)} kg C)</span>
            </div>
        </div>
        <p style='font-size: 13px; color: #9e9e9e; margin-top: 15px; border-top: 1px solid rgba(255,255,255,0.2); padding-top: 10px;'>
            <i>Catatan: Prediksi C Awal yang digunakan mesin = {round(karbon_awal_final, 2)} kg. Rekomendasi ini dikalkulasi untuk memastikan produktivitas rebung musim depan tetap maksimal.</i>
        </p>
    </div>
    """
    return hasil_html

# ==========================================
# 6. ANTARMUKA WEB (UI)
# ==========================================
with gr.Blocks(css=bambu_css, title="Decision Support System Bambu") as aplikasi:
    
    gr.HTML(f"""
    <div style="text-align: center; margin-bottom: 25px; padding: 25px; background-image: linear-gradient(rgba(10, 25, 12, 0.7), rgba(10, 25, 12, 0.7)), url('{bg_panel_url}'); background-size: cover; background-position: center; border-radius: 15px; border: 1px solid rgba(255,255,255,0.3); box-shadow: 0 6px 20px rgba(0,0,0,0.7);">
        <h1 style="font-size: 2.8em; color: #ffffff; margin: 0; text-shadow: 2px 2px 10px rgba(0,0,0,1);">Sistem Cerdas Panen Bambu</h1>
        <p style="font-size: 1.1em; color: #e0e0e0; max-width: 650px; margin: 10px auto 0 auto; font-weight: 400; text-shadow: 1px 1px 5px rgba(0,0,0,1);">
            Masukkan spesifikasi fisik rumpun pada panel kiri. Biarkan arsitektur AI menganalisis dan menemukan titik optimal kelestarian panen Anda.
        </p>
    </div>
    """)
    
    with gr.Row():
        with gr.Column(scale=1):
            gr.Markdown("### Parameter Utama Lahan")
            
            in_kepadatan = gr.Number(
                label="Jumlah Batang Bambu (Per luasan 10 meter x 10 meter)", 
                value=0,
                info="Hitung total batang bambu dalam area seukuran 10x10 langkah orang dewasa."
            )
            
            in_proporsi_tua = gr.Slider(
                minimum=0.0, maximum=1.0, step=0.05, 
                label="Porsi Bambu Tua (0.0 = Habis, 1.0 = Sangat Padat)", 
                value=0.5
            )
            
            with gr.Accordion("💡 Bingung? Klik di sini untuk ciri-ciri Bambu Tali yang TUA", open=False):
                gr.Markdown(
                    """
                    **1. Warna Kulit:** Hijau pudar, kekuningan, atau kecoklatan (tidak lagi hijau cerah/muda).
                    
                    **2. Permukaan Batang:** Sering kali ditumbuhi bercak-bercak putih, abu-abu, atau lumut kerak (*lichens*) pada kulitnya.
                    
                    **3. Kelopak/Pelepah:** Pelepah yang membungkus ruas batang biasanya sudah mengelupas dan jatuh sepenuhnya.
                    
                    **4. Suara Ketukan:** Jika batangnya diketuk dengan benda keras, suaranya terdengar nyaring dan keras (menandakan dinding batang sudah tebal dan padat), bukan suara "mendem" atau tumpul seperti bambu muda.
                    
                    **5. Posisi di Dalam Rumpun (Tata Ruang):** Secara alami, rebung baru selalu tumbuh di bagian luar/pinggir rumpun untuk mencari cahaya. Oleh karena itu, bambu yang paling tua hampir selalu terjepit di bagian paling tengah atau pusat rumpun.
                    
                    **6. Lapisan Serbuk/Lilin (Miang):** Bambu tali yang masih muda (terutama di bawah 1 tahun) biasanya diselimuti oleh serbuk putih tipis atau bulu halus (*miang*) pada ruas-ruasnya yang terasa gatal atau kasar jika diusap. Pada bambu tua, lapisan lilin ini sudah hilang tercuci hujan berulang kali, sehingga permukaan kulitnya terasa jauh lebih licin dan keras jika diraba (meskipun berlumut).
                    """
                )
            
            in_slope = gr.Slider(
                minimum=1, maximum=3, step=1, 
                label="Tingkat Kemiringan Kontur Lahan (1-3)", 
                value=2
            )
            
            with gr.Accordion("📐 Panduan Visual Kemiringan Lahan (Skor 1-3)", open=False):
                gr.Markdown("Gunakan panduan gambar di bawah ini untuk mencocokkan kondisi lahan Anda:")
                gr.Image("SkorKelerengan.jfif", show_label=False, interactive=False, container=False)

        with gr.Column(scale=1):
            gr.Markdown("### Parameter Biofisik Lanjutan (Opsional)")
            with gr.Accordion("Buka menu untuk data dimensi (Kosongkan bila tidak tahu)", open=False):
                in_diameter = gr.Number(label="Rata-rata Lingkar Batang (cm)", value=0)
                in_basal = gr.Number(label="Estimasi Luas Pangkal (m²)", value=0)
                in_elevasi = gr.Number(label="Ketinggian Topografi (MDPL)", value=0)
                
            with gr.Accordion("Buka menu untuk riwayat silvikultur (Kosongkan bila tidak tahu)", open=False):
                in_int_aktual = gr.Number(label="Intensitas Tebang Sebelumnya (%)", value=0)
                in_waktu_panen = gr.Number(label="Waktu Sejak Panen Terakhir (Tahun)", value=0)
                in_frek_aktual = gr.Number(label="Frekuensi Tebang Biasa (Kali/Tahun)", value=0)
                in_karbon = gr.Number(label="Validasi Karbon Aktual (Otomatis jika 0)", value=0)

    btn_hitung = gr.Button("KALKULASI OPTIMASI PANEN", variant="primary")
    out_hasil = gr.HTML(label="Resolusi Sistem")
    
    btn_hitung.click(
        fn=jalankan_kalkulator_petani,
        inputs=[in_kepadatan, in_proporsi_tua, in_slope, in_diameter, in_basal, in_elevasi, in_int_aktual, in_waktu_panen, in_frek_aktual, in_karbon],
        outputs=out_hasil
    )

if __name__ == "__main__":
    aplikasi.launch(debug=True)