import os
import gradio as gr
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from sklearn.preprocessing import MinMaxScaler
from sklearn.neighbors import NearestNeighbors
from scipy.optimize import nnls
import warnings
warnings.filterwarnings("ignore")

BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
MENU_CSV   = os.path.join(BASE_DIR, "Dataset_Menu_dan_Bahan_Coffe_shop_kopmer.csv")
STOCK_XLSX = os.path.join(BASE_DIR, "dataset_bahan_baku_3_bulan.xlsx")

STOCK_TO_MENU_MAP = {
    "Kopi (kg)":             "Kopi (gram)",
    "Susu UHT (liter)":      "Susu UHT (Ml)",
    "gula cair (liter)":     "Gula Cair(gram)",
    "Air (liter)":           "Air(ml)",
    "Es (kg)":                "Es(Gram)",
    "skm (liter)":            "Susu Kental Manis (ml)",
    "Matcha (kg)":            "Matcha (Gram)",
    "Coklat (liter)":         "Coklat(ML)",
    "Lemon (liter)":          "Lemon(Ml)",
    "Selai Strawberry (kg)":  "Selai strawberry(Gram)",
    "Sirup Mangga (liter)":   "Sirup Mangga (Ml)",
    "soda (liter)":           "Soda(Ml)",
    "creamer (liter)":        "Creamer (Gram)",
}

FRIENDLY = {
    "Kopi (gram)":            "☕ Kopi",
    "Susu UHT (Ml)":          "🥛 Susu UHT",
    "Gula Cair(gram)":        "🍬 Gula Cair",
    "Air(ml)":                "💧 Air",
    "Es(Gram)":               "🧊 Es",
    "Susu Kental Manis (ml)": "🍦 SKM",
    "Matcha (Gram)":          "🍵 Matcha",
    "Coklat(ML)":             "🍫 Coklat",
    "Lemon(Ml)":              "🍋 Lemon",
    "Selai strawberry(Gram)": "🍓 Selai Strawberry",
    "Sirup Mangga (Ml)":      "🥭 Sirup Mangga",
    "Soda(Ml)":               "🫧 Soda",
    "Creamer (Gram)":         "🌿 Creamer",
}

MENU_EMOJI = {
    "espresso": "☕", "americano": "🖤", "kopi latte": "🍶",
    "vietnam drip": "🇻🇳", "matcha latte": "🍵", "lemon rock": "🍋",
    "matcha berry": "🍓", "soda gembira": "🫧", "es coklat": "🍫",
    "manggocano": "🥭",
}

BULAN_LIST  = ["Januari", "Februari", "Maret"]
BULAN_INDEX = {"Januari": 0, "Februari": 1, "Maret": 2}

# KNN bobot: 40% similarity bahan, 60% kapasitas porsi
KNN_W_SIM   = 0.40
KNN_W_PORSI = 0.60

JENIS_COFFEE      = "☕ Coffee"
JENIS_NONCOFFEE    = "🥤 Non-Coffee"
SUB_SEMUA          = "Semua Coffee"
SUB_MURNI          = "☕ Coffee Murni"
SUB_CAMPUR         = "🍯 Coffee + Bahan Lain"


# ============================================================
# ==================== LOAD DATA ==============================
# ============================================================
def load_data():
    df_menu = pd.read_csv(MENU_CSV, sep=";")
    df_menu.columns = df_menu.columns.str.strip()
    df_menu = df_menu.apply(lambda c: c.map(lambda x: x.strip() if isinstance(x, str) else x))
    ingredient_cols = df_menu.columns[2:].tolist()
    for col in ingredient_cols:
        df_menu[col] = pd.to_numeric(df_menu[col], errors="coerce").fillna(0)

    df_raw = pd.read_excel(STOCK_XLSX)
    df_raw.columns = df_raw.columns.str.strip()

    stock_rows = {"Bulan": df_raw["Bulan"].tolist()}
    for sc, mc in STOCK_TO_MENU_MAP.items():
        if sc in df_raw.columns:
            stock_rows[mc] = (df_raw[sc] * 1000).tolist()
        else:
            stock_rows[mc] = [0] * len(df_raw)

    df_stock = pd.DataFrame(stock_rows)
    return df_menu, df_stock, ingredient_cols


df_menu, df_stock, ingredient_cols = load_data()

FLAVOR_COLS = [
    "Matcha (Gram)", "Coklat(ML)", "Lemon(Ml)",
    "Selai strawberry(Gram)", "Sirup Mangga (Ml)",
    "Soda(Ml)", "Creamer (Gram)", "Susu Kental Manis (ml)",
]


def classify_menu(row):
    has_kopi = row.get("Kopi (gram)", 0) > 0
    has_flavor = any(row.get(c, 0) > 0 for c in FLAVOR_COLS)
    if has_kopi and not has_flavor:
        return "coffee_pure"
    elif has_kopi and has_flavor:
        return "coffee_mix"
    else:
        return "non_coffee"


MENU_CATEGORY = {row["Nama Menu"]: classify_menu(row) for _, row in df_menu.iterrows()}


def build_knn_model(df_menu, ingredient_cols):
    X = df_menu[ingredient_cols].values.astype(float)
    scaler = MinMaxScaler()
    X_scaled = scaler.fit_transform(X)
    knn = NearestNeighbors(n_neighbors=len(df_menu), metric="euclidean")
    knn.fit(X_scaled)
    return knn, scaler, X


knn_model, knn_scaler, X_raw = build_knn_model(df_menu, ingredient_cols)


# ============================================================
# ==================== FILTER HELPERS ==========================
# ============================================================
def get_menu_choices(jenis, sub_coffee):
    semua = df_menu["Nama Menu"].tolist()
    if jenis == JENIS_COFFEE:
        filtered = [m for m in semua if MENU_CATEGORY.get(m) in ("coffee_pure", "coffee_mix")]
        if sub_coffee == SUB_MURNI:
            filtered = [m for m in filtered if MENU_CATEGORY.get(m) == "coffee_pure"]
        elif sub_coffee == SUB_CAMPUR:
            filtered = [m for m in filtered if MENU_CATEGORY.get(m) == "coffee_mix"]
        return filtered
    else:
        return [m for m in semua if MENU_CATEGORY.get(m) == "non_coffee"]


def update_menu_dropdown(jenis, sub_coffee):
    choices = get_menu_choices(jenis, sub_coffee)
    if not choices:
        return gr.update(choices=[], value=None)
    return gr.update(choices=choices, value=choices[0])


def filter_by_kategori(results, jenis, sub_coffee):
    if jenis == JENIS_COFFEE:
        filtered = [r for r in results if MENU_CATEGORY.get(r["Nama_Raw"]) in ("coffee_pure", "coffee_mix")]
        if sub_coffee == SUB_MURNI:
            filtered = [r for r in filtered if MENU_CATEGORY.get(r["Nama_Raw"]) == "coffee_pure"]
        elif sub_coffee == SUB_CAMPUR:
            filtered = [r for r in filtered if MENU_CATEGORY.get(r["Nama_Raw"]) == "coffee_mix"]
        return filtered
    else:
        return [r for r in results if MENU_CATEGORY.get(r["Nama_Raw"]) == "non_coffee"]


def toggle_jenis(jenis):
    return gr.update(visible=(jenis == JENIS_COFFEE))


# ============================================================
# ==================== KNN CORE =================================
# ============================================================
def compute_knn_recommendations(df_menu, ingredient_cols, stok_dict, knn_model, scaler, X_raw, k=5):
    stok_arr = np.array([stok_dict.get(c, 0) for c in ingredient_cols], dtype=float)

    # ── Step 1: Max Porsi (kapasitas produksi berdasarkan bahan paling terbatas) ──
    porsi_list = []
    bahan_kurang_list = []
    for row in X_raw:
        max_p = float("inf")
        kurang = []
        for j, need in enumerate(row):
            if need > 0:
                if stok_arr[j] <= 0:
                    max_p = 0
                    kurang.append(ingredient_cols[j])
                else:
                    max_p = min(max_p, stok_arr[j] / need)
        porsi_list.append(int(max_p) if max_p != float("inf") else 0)
        bahan_kurang_list.append(kurang)
    porsi_arr = np.array(porsi_list, dtype=float)

    # ── Step 2: Query vector (profil stok terhadap rata-rata kebutuhan) ──────
    mean_need = np.where(X_raw.mean(axis=0) > 0, X_raw.mean(axis=0), 1.0)
    query_raw = (stok_arr / mean_need).reshape(1, -1)

    # ── Step 3: Normalisasi query ────────────────────────────────────────────
    query_scaled = scaler.transform(np.clip(query_raw, 0, None))

    # ── Step 4: KNN ──────────────────────────────────────────────────────────
    distances, indices = knn_model.kneighbors(query_scaled)
    distances = distances[0]
    indices   = indices[0]

    knn_lookup = {idx: (rank, dist) for rank, (idx, dist) in enumerate(zip(indices, distances))}

    # ── Step 5 & 6: Scoring & Ranking ────────────────────────────────────────
    max_porsi_val = porsi_arr.max() if porsi_arr.max() > 0 else 1.0
    max_dist      = distances.max() if distances.max() > 0 else 1.0

    results = []
    for i, menu_row in df_menu.iterrows():
        porsi     = porsi_list[i]
        knn_rank, dist = knn_lookup.get(i, (len(df_menu) - 1, max_dist))
        sim_score = 1.0 / (1.0 + dist)
        porsi_norm = porsi / max_porsi_val
        final_score = KNN_W_SIM * sim_score + KNN_W_PORSI * porsi_norm

        if porsi >= 300:
            kategori, warna = "🟢 Sangat Direkomendasikan", "#22c55e"
        elif porsi >= 150:
            kategori, warna = "🟡 Direkomendasikan", "#eab308"
        elif porsi >= 50:
            kategori, warna = "🟠 Terbatas", "#f97316"
        elif porsi > 0:
            kategori, warna = "🔴 Stok Rendah", "#ef4444"
        else:
            kategori, warna = "⛔ Tidak Tersedia", "#6b7280"

        pct = (porsi / 500) * 100
        nama = menu_row["Nama Menu"]
        emoji = MENU_EMOJI.get(nama.lower(), "🍹")
        bahan_dict = {c: menu_row[c] for c in ingredient_cols if menu_row[c] > 0}

        results.append({
            "No":           int(menu_row["No"]),
            "Nama Menu":    f"{emoji} {nama}",
            "Nama_Raw":     nama,
            "Max Porsi":    porsi,
            "KNN Rank":     knn_rank + 1,
            "KNN Dist":     round(dist, 4),
            "KNN Sim":      round(sim_score, 4),
            "Final Score":  round(final_score, 4),
            "Kategori":     kategori,
            "Warna":        warna,
            "Persen":       min(100, pct),
            "Bahan":        bahan_dict,
            "Bahan Kurang": bahan_kurang_list[i],
        })

    return sorted(results, key=lambda x: x["Final Score"], reverse=True)


def get_stok(bulan_idx, custom_state=None, bulan_label=None):
    """Ambil stok dari custom_state (per bulan) atau fallback ke dataset."""
    if custom_state and bulan_label and bulan_label in custom_state:
        return custom_state[bulan_label]
    row = df_stock.iloc[bulan_idx]
    return {c: row[c] for c in ingredient_cols}


# ============================================================
# ==================== RENDER HELPERS ===========================
# ============================================================
def format_table_knn(results):
    html = """
    <style>
        .rt{width:100%;border-collapse:collapse;font-family:'Segoe UI',sans-serif;font-size:13px;}
        .rt th{background:linear-gradient(135deg,#1e3a5f,#2563eb);color:white;padding:10px 14px;text-align:left;font-weight:600;}
        .rt td{padding:9px 14px;border-bottom:1px solid #e2e8f0;}
        .rt tr:hover td{background:#f0f7ff;}
        .rt tr:nth-child(even) td{background:#f8fafc;}
        .badge{padding:3px 9px;border-radius:20px;font-size:11px;font-weight:600;color:white;display:inline-block;}
        .bw{background:#e5e7eb;border-radius:999px;height:8px;width:100px;display:inline-block;vertical-align:middle;}
        .bf{height:8px;border-radius:999px;}
        .score-chip{background:#1e293b;color:#60a5fa;font-size:11px;font-weight:700;
                    border-radius:6px;padding:2px 7px;border:1px solid #334155;}
    </style>
    <table class="rt">
        <thead><tr>
            <th>#</th><th>Menu</th><th>Max Porsi</th>
            <th>KNN Score</th><th>Kapasitas</th><th>Status</th>
        </tr></thead><tbody>"""
    for i, r in enumerate(results, 1):
        w, p = r["Warna"], r["Persen"]
        html += f"""<tr>
            <td style="font-weight:700;color:#64748b;">{i}</td>
            <td style="font-weight:600;">{r['Nama Menu']}</td>
            <td style="font-weight:700;font-size:15px;color:#ffffff;">{r['Max Porsi']:,}</td>
            <td>
                <span class="score-chip">{r['Final Score']:.3f}</span>
                <span style="font-size:10px;color:#ffffff;margin-left:4px;">sim:{r['KNN Sim']:.3f}</span>
            </td>
            <td>
                <div class="bw"><div class="bf" style="width:{p:.0f}%;background:{w};"></div></div>
                <span style="margin-left:5px;font-size:11px;color:#ffffff;">{p:.0f}%</span>
            </td>
            <td><span class="badge" style="background:{w};">{r['Kategori']}</span></td>
        </tr>"""
    html += "</tbody></table>"
    return html


def detail_menu_html(result, sumber=""):
    bahan = result["Bahan"]
    kurang = result["Bahan Kurang"]
    rows = ""
    for col, need in bahan.items():
        icon = "❌" if col in kurang else "✅"
        rows += (f"<tr>"
                 f"<td style='padding:6px 4px;color:#ffffff;'>{icon} {FRIENDLY.get(col, col)}</td>"
                 f"<td style='text-align:right;font-weight:600;padding:6px 4px;color:#ffffff;'>{need:g} ml/gr</td>"
                 f"</tr>")
    sumber_tag = f"<p style='margin:0 0 10px;font-size:12px;color:#94a3b8;'>Sumber stok: {sumber}</p>" if sumber else ""
    return f"""
    <div style="background:#1e293b;border-radius:12px;padding:16px;color:white;
                font-family:'Segoe UI',sans-serif;border:1px solid #334155;">
        <h3 style="margin:0 0 4px;color:#60a5fa;">{result['Nama Menu']} — Detail Bahan</h3>
        {sumber_tag}
        <div style="display:flex;gap:12px;margin-bottom:12px;flex-wrap:wrap;">
            <span style="background:#0f172a;border:1px solid #334155;border-radius:8px;
             padding:6px 12px;font-size:12px;color:#93c5fd;">
                📦 Max Porsi: <strong style="color:white;">{result['Max Porsi']:,}</strong>
            </span>
            <span style="background:#0f172a;border:1px solid #ffffff;border-radius:8px;
                         padding:6px 12px;font-size:12px;color:#ffffff;">
                🤖 KNN Score: <strong style="color:white;">{result['Final Score']:.3f}</strong>
            </span>
            <span style="background:#0f172a;border:1px solid #ffffff;border-radius:8px;
                         padding:6px 12px;font-size:12px;color:#ffffff;">
                📐 KNN Jarak: <strong style="color:white;">{result['KNN Dist']:.4f}</strong>
            </span>
            <span style="background:{result['Warna']}22;border:1px solid {result['Warna']};
                         border-radius:8px;padding:6px 12px;font-size:12px;color:{result['Warna']};">
                {result['Kategori']}
            </span>
        </div>
        <table style="width:100%;border-collapse:collapse;font-size:13px;">
            <tr style="border-bottom:1px solid #334155;">
                <th style="text-align:left;padding:6px 4px;color:#ffffff;font-weight:600;">Bahan</th>
                <th style="text-align:right;padding:6px 4px;color:#ffffff;font-weight:600;">Per Porsi</th>
            </tr>
            {rows}
        </table>
        <p style="margin:12px 0 0;color:#ffffff;font-size:12px;">
            ⚠️ Bahan kurang: {', '.join([FRIENDLY.get(b, b) for b in kurang]) if kurang else '—'}
        </p>
    </div>"""


def build_recommendation_chart(results, label):
    if not results:
        fig, ax = plt.subplots(figsize=(8, 3))
        fig.patch.set_facecolor("#0f172a")
        ax.set_facecolor("#1e293b")
        ax.text(0.5, 0.5, "Tidak ada data untuk filter ini", ha="center", va="center", color="white")
        ax.axis("off")
        return fig

    names  = [r["Nama Menu"] for r in results]
    porsi  = [r["Max Porsi"] for r in results]
    scores = [r["Final Score"] for r in results]
    colors = [r["Warna"] for r in results]
    max_p  = max(porsi) if max(porsi) > 0 else 10

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))
    fig.patch.set_facecolor("#0f172a")
    for ax in (ax1, ax2):
        ax.set_facecolor("#1e293b")
        for sp in ["top", "right"]:
            ax.spines[sp].set_visible(False)
        ax.spines["bottom"].set_color("#475569")
        ax.spines["left"].set_color("#475569")
        ax.tick_params(colors="white", labelsize=9)

    bars = ax1.barh(names, porsi, color=colors, edgecolor="none", height=0.6)
    for bar, val in zip(bars, porsi):
        ax1.text(bar.get_width() + max_p * 0.01, bar.get_y() + bar.get_height() / 2,
                  f"{val:,}", va="center", ha="left", color="white", fontsize=9, fontweight="bold")
    ax1.set_xlabel("Jumlah Porsi", color="white", fontsize=10)
    ax1.set_title("📦 Max Porsi per Menu", color="white", fontsize=12, fontweight="bold", pad=12)
    ax1.set_xlim(0, max_p * 1.18)

    score_colors = ["#60a5fa" if s == max(scores) else "#334155" for s in scores]
    bars2 = ax2.barh(names, scores, color=score_colors, edgecolor="none", height=0.6)
    for bar, val in zip(bars2, scores):
        ax2.text(bar.get_width() + 0.005, bar.get_y() + bar.get_height() / 2,
                  f"{val:.3f}", va="center", ha="left", color="white", fontsize=9)
    ax2.set_xlabel("KNN Final Score", color="white", fontsize=10)
    ax2.set_title("🤖 KNN Score (Similarity + Porsi)", color="white", fontsize=12, fontweight="bold", pad=12)
    ax2.set_xlim(0, max(scores) * 1.18 if max(scores) > 0 else 1)

    legend_items = [
        mpatches.Patch(color="#22c55e", label="≥300 Sangat Direkomendasikan"),
        mpatches.Patch(color="#eab308", label="≥150 Direkomendasikan"),
        mpatches.Patch(color="#f97316", label="≥50 Terbatas"),
        mpatches.Patch(color="#ef4444", label="<50 Stok Rendah"),
        mpatches.Patch(color="#6b7280", label="0 Tidak Tersedia"),
    ]
    ax1.legend(handles=legend_items, loc="lower right", fontsize=7,
               facecolor="#1e293b", edgecolor="#475569", labelcolor="white")

    fig.suptitle(f"☕ Rekomendasi Menu KNN — {label}", color="white",
                 fontsize=14, fontweight="bold", y=1.01)
    plt.tight_layout()
    return fig


def build_knn_analysis_chart(results, stok_dict):
    if not results:
        fig, ax = plt.subplots(figsize=(8, 3))
        fig.patch.set_facecolor("#0f172a")
        ax.set_facecolor("#1e293b")
        ax.text(0.5, 0.5, "Tidak ada data untuk filter ini", ha="center", va="center", color="white")
        ax.axis("off")
        return fig

    names  = [r["Nama_Raw"] for r in results]
    scores = [r["Final Score"] for r in results]
    porsi  = [r["Max Porsi"] for r in results]

    mat = np.zeros((len(results), len(ingredient_cols)))
    for i, r in enumerate(results):
        for j, col in enumerate(ingredient_cols):
            need = r["Bahan"].get(col, 0)
            s = stok_dict.get(col, 0)
            if need > 0 and s > 0:
                mat[i, j] = min(s / need / 500, 1.0)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 6))
    fig.patch.set_facecolor("#0f172a")

    ax1.set_facecolor("#1e293b")
    im = ax1.imshow(mat, cmap="YlGn", aspect="auto", vmin=0, vmax=1)
    ax1.set_xticks(range(len(ingredient_cols)))
    ax1.set_xticklabels([FRIENDLY.get(c, c).split()[-1] for c in ingredient_cols],
                         rotation=45, ha="right", color="white", fontsize=8)
    ax1.set_yticks(range(len(names)))
    ax1.set_yticklabels(names, color="white", fontsize=9)
    ax1.set_title("🗺️ Heatmap Ketersediaan Stok per Bahan\n(hijau tua = stok melimpah)",
                  color="white", fontsize=11, fontweight="bold")
    plt.colorbar(im, ax=ax1, label="Rasio Stok/Kebutuhan", shrink=0.8)

    ax2.set_facecolor("#1e293b")
    sc = ax2.scatter(porsi, scores, c=scores, cmap="plasma", s=120, edgecolors="white", linewidths=0.5, zorder=3)
    for r in results:
        ax2.annotate(r["Nama_Raw"], (r["Max Porsi"], r["Final Score"]),
                     textcoords="offset points", xytext=(5, 3),
                     color="white", fontsize=8, alpha=0.9)
    ax2.set_xlabel("Max Porsi", color="white", fontsize=10)
    ax2.set_ylabel("KNN Final Score", color="white", fontsize=10)
    ax2.set_title("📊 Scatter: Porsi vs KNN Score", color="white", fontsize=11, fontweight="bold")
    ax2.tick_params(colors="white")
    ax2.yaxis.grid(True, color="#334155", linestyle="--", alpha=0.4)
    ax2.xaxis.grid(True, color="#334155", linestyle="--", alpha=0.4)
    ax2.set_axisbelow(True)
    for sp in ["top", "right"]:
        ax2.spines[sp].set_visible(False)
    ax2.spines["bottom"].set_color("#475569")
    ax2.spines["left"].set_color("#475569")
    plt.colorbar(sc, ax=ax2, label="KNN Score", shrink=0.8)

    plt.tight_layout()
    return fig


def build_stock_chart():
    cols_show = [c for c in ingredient_cols if c != "Air(ml)"]
    x = np.arange(len(cols_show))
    width = 0.25
    palette = ["#3b82f6", "#22c55e", "#f97316"]

    fig, ax = plt.subplots(figsize=(14, 6))
    fig.patch.set_facecolor("#0f172a")
    ax.set_facecolor("#1e293b")
    for i, (bln, color) in enumerate(zip(BULAN_LIST, palette)):
        row = df_stock[df_stock["Bulan"] == bln].iloc[0]
        vals = [row[c] / 1000 for c in cols_show]
        ax.bar(x + i * width, vals, width, label=bln, color=color, alpha=0.85, edgecolor="none")
    ax.set_xticks(x + width)
    ax.set_xticklabels([FRIENDLY.get(c, c) for c in cols_show], rotation=35, ha="right", color="white", fontsize=8)
    ax.set_ylabel("Kuantitas (kg / liter)", color="white")
    ax.set_title("📦 Stok Bahan Baku per Bulan", color="white", fontsize=14, fontweight="bold", pad=15)
    ax.tick_params(colors="white")
    for sp in ["top", "right"]:
        ax.spines[sp].set_visible(False)
    ax.spines["bottom"].set_color("#475569")
    ax.spines["left"].set_color("#475569")
    ax.legend(facecolor="#1e293b", edgecolor="#475569", labelcolor="white", fontsize=10)
    ax.yaxis.grid(True, color="#334155", linestyle="--", alpha=0.5)
    ax.set_axisbelow(True)
    plt.tight_layout()
    return fig


# ============================================================
# ==================== HANDLERS =================================
# ============================================================
def handler_rekomendasi(bulan_choice, gunakan_custom, custom_state, jenis, sub_coffee):
    idx   = BULAN_INDEX[bulan_choice]
    stok  = get_stok(idx, custom_state if gunakan_custom else None, bulan_choice)
    label = f"{'⚗️ Custom — ' if (gunakan_custom and custom_state and bulan_choice in custom_state) else '📅 Dataset — '}{bulan_choice}"

    results = compute_knn_recommendations(df_menu, ingredient_cols, stok, knn_model, knn_scaler, X_raw)
    results = filter_by_kategori(results, jenis, sub_coffee)

    if not results:
        kosong = "<p style='color:#94a3b8;padding:20px;'>⚠️ Tidak ada menu pada kategori ini.</p>"
        return kosong, build_recommendation_chart([], label), "### ⚠️ Tidak ada menu yang cocok dengan filter."

    tabel   = format_table_knn(results)
    chart   = build_recommendation_chart(results, label)
    top3    = "\n".join([f"**{i+1}. {r['Nama Menu']}** — {r['Max Porsi']:,} porsi  `Score: {r['Final Score']:.3f}`  `{r['Kategori']}`"
                          for i, r in enumerate(results[:3])])
    summary = f"### 🏆 Top 3 KNN Rekomendasi — {label}\n{top3}"
    return tabel, chart, summary


def handler_detail(menu_choice, bulan_choice, gunakan_custom, custom_state, jenis, sub_coffee):
    if not menu_choice:
        return "<p style='color:#94a3b8;'>⚠️ Tidak ada menu pada kategori ini.</p>"
    idx  = BULAN_INDEX[bulan_choice]
    stok = get_stok(idx, custom_state if gunakan_custom else None, bulan_choice)
    src  = (f"⚗️ Stok Custom — {bulan_choice}"
            if gunakan_custom and custom_state and bulan_choice in custom_state
            else f"📅 Dataset Asli — {bulan_choice}")
    results = compute_knn_recommendations(df_menu, ingredient_cols, stok, knn_model, knn_scaler, X_raw)
    results = filter_by_kategori(results, jenis, sub_coffee)
    for r in results:
        if r["Nama_Raw"].lower() == menu_choice.lower():
            return detail_menu_html(r, src)
    return "<p style='color:#94a3b8;'>⚠️ Menu tidak ditemukan pada kategori filter yang dipilih.</p>"


def handler_knn_analysis(bulan_choice, gunakan_custom, custom_state, jenis, sub_coffee):
    idx     = BULAN_INDEX[bulan_choice]
    stok    = get_stok(idx, custom_state if gunakan_custom else None, bulan_choice)
    results = compute_knn_recommendations(df_menu, ingredient_cols, stok, knn_model, knn_scaler, X_raw)
    results = filter_by_kategori(results, jenis, sub_coffee)

    if not results:
        return build_knn_analysis_chart([], stok), "<p style='color:#94a3b8;padding:20px;'>⚠️ Tidak ada menu pada kategori ini.</p>"

    chart = build_knn_analysis_chart(results, stok)

    html = """
    <style>
        .knn-t{width:100%;border-collapse:collapse;font-family:'Segoe UI',sans-serif;font-size:13px;}
        .knn-t th{background:linear-gradient(135deg,#0f172a,#1e293b);color:#60a5fa;
                  padding:10px 14px;text-align:left;border-bottom:2px solid #3b82f6;}
        .knn-t td{padding:9px 14px;border-bottom:1px solid #1e293b;color:#e2e8f0;}
        .knn-t tr:hover td{background:#0f172a;}
    </style>
    <table class="knn-t">
        <thead><tr>
            <th>Rank</th><th>Menu</th><th>Max Porsi</th>
            <th>KNN Jarak ↓</th><th>KNN Similarity ↑</th><th>Final Score ↑</th><th>Status</th>
        </tr></thead><tbody>"""
    for i, r in enumerate(results, 1):
        html += f"""<tr>
            <td style="font-weight:700;color:#60a5fa;">{i}</td>
            <td style="font-weight:600;">{r['Nama Menu']}</td>
            <td style="font-weight:700;color:#ffffff;">{r['Max Porsi']:,}</td>
            <td style="color:#ffffff;font-family:monospace;">{r['KNN Dist']:.4f}</td>
            <td style="color:#ffffff;font-family:monospace;">{r['KNN Sim']:.4f}</td>
            <td style="color:#ffffff;font-family:monospace;font-weight:700;">{r['Final Score']:.4f}</td>
            <td style="font-size:12px;">{r['Kategori']}</td>
        </tr>"""
    html += "</tbody></table>"
    return chart, html


def handler_custom(bulan, kopi, susu, gula, air, es, skm,
                    matcha, coklat, lemon, selai, mangga, soda, creamer,
                    all_state, jenis, sub_coffee):
    custom = {
        "Kopi (gram)": kopi * 1000, "Susu UHT (Ml)": susu * 1000,
        "Gula Cair(gram)": gula * 1000, "Air(ml)": air * 1000,
        "Es(Gram)": es * 1000, "Susu Kental Manis (ml)": skm * 1000,
        "Matcha (Gram)": matcha * 1000, "Coklat(ML)": coklat * 1000,
        "Lemon(Ml)": lemon * 1000, "Selai strawberry(Gram)": selai * 1000,
        "Sirup Mangga (Ml)": mangga * 1000, "Soda(Ml)": soda * 1000,
        "Creamer (Gram)": creamer * 1000,
    }
    new_state = dict(all_state or {})
    new_state[bulan] = custom

    results = compute_knn_recommendations(df_menu, ingredient_cols, custom, knn_model, knn_scaler, X_raw)
    results = filter_by_kategori(results, jenis, sub_coffee)
    tabel   = format_table_knn(results)
    chart   = build_recommendation_chart(results, f"Custom — {bulan}")

    tersimpan = sorted(new_state.keys())
    badges = "".join(f"<span style='background:#1e3a5f;border:1px solid #3b82f6;border-radius:6px;"
                      f"padding:3px 10px;font-size:12px;color:#93c5fd;margin-right:6px;'>{b}</span>"
                      for b in tersimpan)
    info = f"""
    <div style="background:#164e3a;border:1px solid #22c55e;border-radius:8px;
                padding:12px 16px;color:#86efac;font-size:13px;font-family:'Segoe UI',sans-serif;">
        <div style="font-weight:600;margin-bottom:6px;">✅ Stok <strong>{bulan}</strong> berhasil disimpan!</div>
        <div style="margin-bottom:6px;color:#a7f3d0;">Bulan yang sudah memiliki stok custom:</div>
        <div>{badges}</div>
        <div style="margin-top:8px;color:#6ee7b7;font-size:12px;">
            Buka tab 📋 Detail Menu atau 🔬 Analisis KNN → centang <em>Gunakan Stok Custom</em>
        </div>
    </div>"""
    return tabel, chart, info, new_state


def handler_reset_bulan(bulan, state):
    new_state = dict(state or {})
    new_state.pop(bulan, None)
    tersisa = sorted(new_state.keys())
    badges = "".join(f"<span style='background:#1e3a5f;border:1px solid #3b82f6;border-radius:6px;"
                      f"padding:3px 10px;font-size:12px;color:#93c5fd;margin-right:6px;'>{b}</span>"
                      for b in tersisa) if tersisa else "<span style='color:#94a3b8;font-size:12px;'>— tidak ada —</span>"
    info = f"""
    <div style="background:#1e293b;border:1px solid #ef4444;border-radius:8px;
                padding:12px 16px;color:#fca5a5;font-size:13px;">
        🗑️ Stok custom <strong>{bulan}</strong> dihapus.<br>
        <span style="font-size:12px;color:#94a3b8;margin-top:6px;display:block;">
            Bulan tersisa: {badges}
        </span>
    </div>"""
    return info, new_state


def status_custom_html(state):
    state = state or {}
    if not state:
        return "<div style='font-size:12px;color:#64748b;padding:4px 0;'>Belum ada stok custom tersimpan.</div>"
    badges = "".join(f"<span style='background:#1e3a5f;border:1px solid #3b82f6;border-radius:6px;"
                      f"padding:3px 10px;font-size:12px;color:#93c5fd;margin-right:6px;'>{b}</span>"
                      for b in sorted(state.keys()))
    return f"<div style='font-size:12px;color:#64748b;padding:4px 0;'>Custom tersimpan: {badges}</div>"

# ============================================================
# ==================== ESTIMASI RIWAYAT PENJUALAN ==============
# ============================================================
def estimate_sales_history():
    """
    Estimasi jumlah porsi terjual per menu per bulan dari data
    pemakaian bahan baku bulanan, menggunakan Non-Negative Least Squares.
    A (bahan x menu) * x (porsi per menu) = b (pemakaian bahan bulan itu)
    """
    A = df_menu[ingredient_cols].values.astype(float)  # shape: (n_menu, n_bahan) -> perlu transpose
    A = A.T  # (n_bahan, n_menu)

    hasil = {}
    for _, row in df_stock.iterrows():
        bulan = row["Bulan"]
        b = np.array([row[c] for c in ingredient_cols], dtype=float)  # pemakaian bulan itu
        porsi_est, _residual = nnls(A, b)
        hasil[bulan] = {menu: int(round(p)) for menu, p in zip(df_menu["Nama Menu"], porsi_est)}
    return hasil


SALES_HISTORY = estimate_sales_history()  # dict: {bulan: {menu: estimasi_porsi}}


def build_sales_history_table():
    df = pd.DataFrame(SALES_HISTORY).fillna(0).astype(int)
    df = df[BULAN_LIST]
    df.insert(0, "Menu", df.index)
    return df.reset_index(drop=True)


def build_sales_history_chart():
    df = pd.DataFrame(SALES_HISTORY).fillna(0)
    df = df[BULAN_LIST]
    fig, ax = plt.subplots(figsize=(12, 6))
    fig.patch.set_facecolor("#0f172a")
    ax.set_facecolor("#1e293b")
    x = np.arange(len(df.index))
    width = 0.25
    palette = ["#3b82f6", "#22c55e", "#f97316"]
    for i, bln in enumerate(BULAN_LIST):
        ax.bar(x + i * width, df[bln].values, width, label=bln, color=palette[i])
    ax.set_xticks(x + width)
    ax.set_xticklabels(df.index, rotation=35, ha="right", color="white", fontsize=8)
    ax.set_ylabel("Estimasi Porsi Terjual", color="white")
    ax.set_title("📈 Estimasi Riwayat Penjualan per Menu (dari pemakaian bahan baku)",
                 color="white", fontsize=13, fontweight="bold")
    ax.tick_params(colors="white")
    for sp in ["top", "right"]:
        ax.spines[sp].set_visible(False)
    ax.spines["bottom"].set_color("#475569")
    ax.spines["left"].set_color("#475569")
    ax.legend(facecolor="#1e293b", edgecolor="#475569", labelcolor="white")
    ax.yaxis.grid(True, color="#334155", linestyle="--", alpha=0.4)
    plt.tight_layout()
    return fig


# ============================================================
# ==================== REKOMENDASI STOK OPTIMAL =================
# ============================================================
def compute_optimal_stock(safety_margin=0.15):
    """
    Stok optimal per bahan = rata-rata pemakaian 3 bulan + safety margin.
    Dibandingkan dengan stok aktual bulan Maret (bulan terakhir) untuk
    mendeteksi overstock (boros) / understock (rawan habis).
    """
    rata2 = df_stock[ingredient_cols].mean()
    stok_optimal = rata2 * (1 + safety_margin)
    stok_terakhir = df_stock[df_stock["Bulan"] == "Maret"].iloc[0]

    hasil = []
    for c in ingredient_cols:
        aktual = stok_terakhir[c]
        optimal = stok_optimal[c]
        selisih = aktual - optimal
        pct = (selisih / optimal * 100) if optimal > 0 else 0
        if pct > 20:
            status, warna = "🔴 Overstock (Boros)", "#ef4444"
        elif pct < -20:
            status, warna = "🟠 Understock (Rawan Habis)", "#f97316"
        else:
            status, warna = "🟢 Sesuai", "#22c55e"
        hasil.append({
            "Bahan": FRIENDLY.get(c, c),
            "Stok Aktual (Maret)": round(aktual / 1000, 2),
            "Stok Optimal (Rekomendasi)": round(optimal / 1000, 2),
            "Selisih (%)": round(pct, 1),
            "Status": status,
            "Warna": warna,
        })
    return hasil


def format_optimal_stock_table(hasil):
    html = """<style>
        .os{width:100%;border-collapse:collapse;font-family:'Segoe UI',sans-serif;font-size:13px;}
        .os th{background:linear-gradient(135deg,#1e3a5f,#2563eb);color:white;padding:10px 14px;text-align:left;}
        .os td{padding:9px 14px;border-bottom:1px solid #334155;color:#e2e8f0;}
        .badge{padding:3px 9px;border-radius:20px;font-size:11px;font-weight:600;color:white;}
    </style><table class="os"><thead><tr>
        <th>Bahan</th><th>Stok Aktual (kg/L)</th><th>Stok Optimal (kg/L)</th>
        <th>Selisih</th><th>Status</th></tr></thead><tbody>"""
    for r in hasil:
        html += f"""<tr>
            <td style="font-weight:600;">{r['Bahan']}</td>
            <td>{r['Stok Aktual (Maret)']}</td>
            <td>{r['Stok Optimal (Rekomendasi)']}</td>
            <td style="color:{r['Warna']};font-weight:700;">{r['Selisih (%)']}%</td>
            <td><span class="badge" style="background:{r['Warna']};">{r['Status']}</span></td>
        </tr>"""
    html += "</tbody></table>"
    return html
# ============================================================
# ==================== GRADIO UI =================================
# ============================================================
CSS = """
.primary-btn{
    background:linear-gradient(135deg,#1d4ed8,#2563eb) !important;
    color:white !important; font-weight:700 !important;
    border-radius:10px !important; border:none !important;
    box-shadow:0 4px 16px rgba(37,99,235,0.4) !important;
}
.primary-btn:hover{ transform:translateY(-1px) !important; }
.danger-btn{
    background:linear-gradient(135deg,#991b1b,#dc2626) !important;
    color:white !important; font-weight:600 !important;
    border-radius:10px !important; border:none !important;
}
footer{ display:none !important; }
"""

HEADER = """
<div style="background:linear-gradient(135deg,#1e3a5f,#1e40af,#1d4ed8);border-radius:16px;
            padding:28px 32px;margin-bottom:8px;box-shadow:0 8px 32px rgba(30,64,175,0.4);">
    <div style="display:flex;align-items:center;gap:16px;flex-wrap:wrap;">
        <span style="font-size:48px;">☕</span>
        <div>
            <h1 style="color:white;margin:0;font-size:26px;font-weight:800;letter-spacing:-0.5px;">
                KOPMER Coffee — KNN Menu Recommender
            </h1>
            <p style="color:#93c5fd;margin:4px 0 0;font-size:13px;">
                Rekomendasi menu berbasis algoritma K-Nearest Neighbors · Stok 3 Bulan (Jan–Mar)
            </p>
        </div>
    </div>
    <div style="display:flex;gap:10px;margin-top:16px;flex-wrap:wrap;">
        <div style="background:rgba(255,255,255,0.1);border-radius:10px;padding:10px 18px;text-align:center;">
            <div style="color:#93c5fd;font-size:11px;font-weight:600;">MENU</div>
            <div style="color:white;font-size:22px;font-weight:800;">10</div>
        </div>
        <div style="background:rgba(255,255,255,0.1);border-radius:10px;padding:10px 18px;text-align:center;">
            <div style="color:#93c5fd;font-size:11px;font-weight:600;">BAHAN BAKU</div>
            <div style="color:white;font-size:22px;font-weight:800;">13</div>
        </div>
        <div style="background:rgba(255,255,255,0.1);border-radius:10px;padding:10px 18px;text-align:center;">
            <div style="color:#93c5fd;font-size:11px;font-weight:600;">ALGORITMA</div>
            <div style="color:white;font-size:14px;font-weight:700;">K-Nearest<br>Neighbors</div>
        </div>
        <div style="background:rgba(255,255,255,0.1);border-radius:10px;padding:10px 18px;text-align:center;">
            <div style="color:#86efac;font-size:11px;font-weight:600;">DATASET</div>
            <div style="color:white;font-size:11px;font-weight:600;line-height:1.5;">
                Dataset_Menu_dan_Bahan..csv<br>dataset_bahan_baku_3_bulan.xlsx
            </div>
        </div>
    </div>
</div>
"""

with gr.Blocks(css=CSS, title="KOPMER Coffee — KNN Menu Recommender") as demo:

    custom_stock_state = gr.State(value={})

    gr.HTML(HEADER)

    with gr.Tabs():

        # ══════════════════════════════════════════════════════════
        # TAB 1 — Rekomendasi KNN
        # ══════════════════════════════════════════════════════════
        with gr.Tab("🏠 Rekomendasi KNN"):
            with gr.Row():
                with gr.Column(scale=1, min_width=240):
                    gr.Markdown("### ⚙️ Pengaturan")
                    bulan_dd1 = gr.Dropdown(choices=BULAN_LIST, value="Januari", label="📅 Pilih Bulan")
                    custom_cb1 = gr.Checkbox(label="⚗️ Gunakan Stok Custom", value=False)
                    status_html1 = gr.HTML()

                    jenis_dd = gr.Radio(choices=[JENIS_COFFEE, JENIS_NONCOFFEE], value=JENIS_COFFEE, label="🍹 Jenis Minuman")
                    sub_coffee_dd = gr.Radio(
                        choices=[SUB_SEMUA, SUB_MURNI, SUB_CAMPUR],
                        value=SUB_SEMUA, label="Pilihan Coffee", visible=True
                    )

                    btn_rek = gr.Button("🔍 Tampilkan Rekomendasi", elem_classes="primary-btn", size="lg")
                    gr.Markdown("""
---
#### 🤖 KNN Score
`Final Score = 0.4×Similarity + 0.6×Porsi`

- **Similarity**: kemiripan profil bahan menu dengan profil stok tersedia
- **Porsi**: kapasitas produksi ternormalisasi (bahan paling banyak tersedia → porsi & skor lebih tinggi)

#### 📌 Kategori Porsi
- 🟢 ≥ 300 Sangat Direkomendasikan
- 🟡 ≥ 150 Direkomendasikan
- 🟠 ≥ 50 Terbatas
- 🔴 < 50 Stok Rendah
- ⛔ 0 Tidak Tersedia
                    """)
                with gr.Column(scale=3):
                    summary_md = gr.Markdown("*Pilih bulan, jenis minuman, lalu klik tombol.*")
                    tabel_rek = gr.HTML()
                    chart_rek = gr.Plot()

            jenis_dd.change(fn=toggle_jenis, inputs=[jenis_dd], outputs=[sub_coffee_dd])
            custom_stock_state.change(fn=status_custom_html, inputs=[custom_stock_state], outputs=[status_html1])
            btn_rek.click(fn=handler_rekomendasi,
                          inputs=[bulan_dd1, custom_cb1, custom_stock_state, jenis_dd, sub_coffee_dd],
                          outputs=[tabel_rek, chart_rek, summary_md])

        # ══════════════════════════════════════════════════════════
        # TAB 2 — Detail Menu
        # ══════════════════════════════════════════════════════════
        with gr.Tab("📋 Detail Menu"):
            gr.Markdown("### 🔎 Detail Bahan + KNN per Menu")
            with gr.Row():
                jenis_dd2 = gr.Radio(choices=[JENIS_COFFEE, JENIS_NONCOFFEE], value=JENIS_COFFEE, label="🍹 Jenis Minuman")
                sub_coffee_dd2 = gr.Radio(
                    choices=[SUB_SEMUA, SUB_MURNI, SUB_CAMPUR],
                    value=SUB_SEMUA, label="Pilihan Coffee", visible=True
                )
            with gr.Row():
                menu_dd = gr.Dropdown(choices=get_menu_choices(JENIS_COFFEE, SUB_SEMUA),
                                       value=get_menu_choices(JENIS_COFFEE, SUB_SEMUA)[0],
                                       label="Pilih Menu")
                bulan_dd2 = gr.Dropdown(choices=BULAN_LIST, value="Januari", label="📅 Bulan")
            custom_cb2 = gr.Checkbox(label="⚗️ Gunakan Stok Custom (dari Tab Simulasi)", value=False)
            status_html2 = gr.HTML()
            gr.Markdown("<p style='font-size:12px;color:#64748b;margin-top:-8px;'>"
                        "Tiap bulan bisa punya stok custom berbeda. "
                        "Bulan yang belum di-set otomatis pakai dataset asli.</p>")
            btn_detail = gr.Button("🔍 Lihat Detail", elem_classes="primary-btn", size="lg")
            detail_out = gr.HTML()

            jenis_dd2.change(fn=toggle_jenis, inputs=[jenis_dd2], outputs=[sub_coffee_dd2])
            jenis_dd2.change(fn=update_menu_dropdown, inputs=[jenis_dd2, sub_coffee_dd2], outputs=[menu_dd])
            sub_coffee_dd2.change(fn=update_menu_dropdown, inputs=[jenis_dd2, sub_coffee_dd2], outputs=[menu_dd])
            custom_stock_state.change(fn=status_custom_html, inputs=[custom_stock_state], outputs=[status_html2])
            btn_detail.click(fn=handler_detail,
                             inputs=[menu_dd, bulan_dd2, custom_cb2, custom_stock_state, jenis_dd2, sub_coffee_dd2],
                             outputs=[detail_out])

        # ══════════════════════════════════════════════════════════
        # TAB 3 — Analisis KNN
        # ══════════════════════════════════════════════════════════
        with gr.Tab("🔬 Analisis KNN"):
            gr.Markdown("### 🔬 Detail Perhitungan KNN — Jarak, Similarity & Score")
            with gr.Row():
                jenis_dd3 = gr.Radio(choices=[JENIS_COFFEE, JENIS_NONCOFFEE], value=JENIS_COFFEE, label="🍹 Jenis Minuman")
                sub_coffee_dd3 = gr.Radio(
                    choices=[SUB_SEMUA, SUB_MURNI, SUB_CAMPUR],
                    value=SUB_SEMUA, label="Pilihan Coffee", visible=True
                )
            with gr.Row():
                bulan_dd3 = gr.Dropdown(choices=BULAN_LIST, value="Januari", label="📅 Bulan")
                custom_cb3 = gr.Checkbox(label="⚗️ Gunakan Stok Custom", value=False)
            btn_knn = gr.Button("🤖 Jalankan Analisis KNN", elem_classes="primary-btn", size="lg")
            chart_knn = gr.Plot(label="Visualisasi KNN")
            gr.Markdown("#### 📊 Tabel Detail KNN")
            tabel_knn = gr.HTML()

            jenis_dd3.change(fn=toggle_jenis, inputs=[jenis_dd3], outputs=[sub_coffee_dd3])
            btn_knn.click(fn=handler_knn_analysis,
                          inputs=[bulan_dd3, custom_cb3, custom_stock_state, jenis_dd3, sub_coffee_dd3],
                          outputs=[chart_knn, tabel_knn])

        # ══════════════════════════════════════════════════════════
        # TAB 4 — Stok Bahan Baku
        # ══════════════════════════════════════════════════════════
        with gr.Tab("📦 Stok Bahan Baku"):
            gr.Markdown("### 📦 Visualisasi Stok Bahan Baku Dataset — Januari, Februari, Maret")
            btn_stok = gr.Button("📊 Tampilkan Grafik", elem_classes="primary-btn", size="lg")
            chart_stok = gr.Plot()

            stok_rows = []
            for _, row in df_stock.iterrows():
                stok_rows.append([row["Bulan"]] + [f"{row[c] / 1000:.2f} kg/L" for c in ingredient_cols])
            gr.Dataframe(value=stok_rows,
                        headers=["Bulan"] + [FRIENDLY.get(c, c) for c in ingredient_cols],
                        interactive=False)
            btn_stok.click(fn=build_stock_chart, inputs=[], outputs=[chart_stok])

        # ══════════════════════════════════════════════════════════
        # TAB 5 — Simulasi Stok Custom (per Bulan)
        # ══════════════════════════════════════════════════════════
        with gr.Tab("🧪 Simulasi Stok Custom"):
            gr.Markdown("### 🧪 Input Stok Custom per Bulan\n"
                        "Setiap bulan disimpan **terpisah** — ganti bulan lalu klik Hitung ulang.")
            with gr.Row():
                jenis_dd5 = gr.Radio(choices=[JENIS_COFFEE, JENIS_NONCOFFEE], value=JENIS_COFFEE, label="🍹 Jenis Minuman (untuk hasil rekomendasi)")
                sub_coffee_dd5 = gr.Radio(
                    choices=[SUB_SEMUA, SUB_MURNI, SUB_CAMPUR],
                    value=SUB_SEMUA, label="Pilihan Coffee", visible=True
                )
            bulan_cust = gr.Dropdown(choices=BULAN_LIST, value="Januari", label="📅 Bulan yang Diatur")
            gr.Markdown("Masukkan jumlah bahan dalam satuan **kg / liter**.")
            with gr.Row():
                n_kopi   = gr.Number(label="☕ Kopi (kg)",          value=20.25, minimum=0)
                n_susu   = gr.Number(label="🥛 Susu UHT (L)",       value=168.8, minimum=0)
                n_gula   = gr.Number(label="🍬 Gula Cair (L)",       value=25.0,  minimum=0)
                n_air    = gr.Number(label="💧 Air (L)",              value=275.0, minimum=0)
            with gr.Row():
                n_es     = gr.Number(label="🧊 Es (kg)",             value=157.5, minimum=0)
                n_skm    = gr.Number(label="🍦 SKM (L)",             value=100.0, minimum=0)
                n_matcha = gr.Number(label="🍵 Matcha (kg)",          value=9.0,   minimum=0)
                n_coklat = gr.Number(label="🍫 Coklat (L)",           value=5.6,   minimum=0)
            with gr.Row():
                n_lemon  = gr.Number(label="🍋 Lemon (L)",            value=4.5,   minimum=0)
                n_selai  = gr.Number(label="🍓 Selai Strawberry (kg)", value=6.75,  minimum=0)
                n_mangga = gr.Number(label="🥭 Sirup Mangga (L)",     value=2.2,   minimum=0)
                n_soda   = gr.Number(label="🫧 Soda (L)",             value=25.0,  minimum=0)
            with gr.Row():
                n_creamer = gr.Number(label="🌿 Creamer (L)",         value=10.0,  minimum=0)

            with gr.Row():
                btn_cust  = gr.Button("💾 Simpan & Hitung Rekomendasi", elem_classes="primary-btn", size="lg")
                btn_reset = gr.Button("🗑️ Reset Bulan Ini", elem_classes="danger-btn", size="lg")

            info_cust  = gr.HTML()
            info_reset = gr.HTML()
            tabel_cust = gr.HTML()
            chart_cust = gr.Plot()

            jenis_dd5.change(fn=toggle_jenis, inputs=[jenis_dd5], outputs=[sub_coffee_dd5])
            btn_cust.click(
                fn=handler_custom,
                inputs=[bulan_cust, n_kopi, n_susu, n_gula, n_air, n_es,
                        n_skm, n_matcha, n_coklat, n_lemon, n_selai, n_mangga, n_soda, n_creamer,
                        custom_stock_state, jenis_dd5, sub_coffee_dd5],
                outputs=[tabel_cust, chart_cust, info_cust, custom_stock_state],
            )
            btn_reset.click(
                fn=handler_reset_bulan,
                inputs=[bulan_cust, custom_stock_state],
                outputs=[info_reset, custom_stock_state],
            )


        with gr.Tab("📈 Riwayat Penjualan (Estimasi)"):
            gr.Markdown("""
### 📈 Estimasi Riwayat Penjualan per Menu
Karena data penjualan asli tidak tersedia, jumlah porsi terjual per menu
diestimasi dari data pemakaian bahan baku bulanan menggunakan **Non-Negative
Least Squares (NNLS)** — menyelesaikan sistem persamaan resep menu terhadap
total bahan yang terpakai tiap bulan.
            """)
            gr.Plot(value=build_sales_history_chart())
            gr.Dataframe(value=build_sales_history_table(), interactive=False)

        with gr.Tab("📉 Rekomendasi Stok Optimal"):
            gr.Markdown("""
### 📉 Rekomendasi Stok Bahan Baku Optimal
Dihitung dari rata-rata pemakaian 3 bulan terakhir + margin keamanan 15%,
dibandingkan stok aktual bulan Maret. Tujuannya mendeteksi bahan yang
**boros (overstock)** atau **rawan habis (understock)**.
            """)
            gr.HTML(format_optimal_stock_table(compute_optimal_stock()))
        # ══════════════════════════════════════════════════════════
        # TAB 6 — Tentang
        # ══════════════════════════════════════════════════════════
        with gr.Tab("ℹ️ Tentang"):
            gr.Markdown("""
### ☕ KOPMER Coffee — KNN Menu Recommender

Aplikasi ini merekomendasikan menu kopi/non-kopi terbaik untuk diproduksi berdasarkan
**stok bahan baku yang tersedia**, menggunakan algoritma **K-Nearest Neighbors (KNN)**.

**Cara kerja singkat:**
1. Setiap menu memiliki profil kebutuhan bahan baku (per porsi).
2. Sistem menghitung **Max Porsi** = jumlah porsi maksimum yang bisa dibuat dari stok yang ada
   (dibatasi oleh bahan yang paling sedikit tersedia relatif terhadap kebutuhannya).
3. Profil stok dicocokkan ke profil menu menggunakan **KNN** untuk mendapatkan skor kemiripan (similarity).
4. **Final Score = 0.4 × Similarity + 0.6 × Max Porsi (ternormalisasi)** — sehingga menu yang
   bahan bakunya paling melimpah secara otomatis mendapat skor & rekomendasi lebih tinggi.
5. Pengguna dapat memfilter hasil menjadi **Coffee** (murni atau campuran bahan lain) atau **Non-Coffee**,
   tanpa mengubah logika perhitungan stok — filter hanya menyaring hasil akhir.
            """)

    gr.HTML("""
    <div style="text-align:center;padding:12px;color:#475569;font-size:11px;margin-top:8px;">
        KOPMER Coffee KNN Menu Recommender ·
        Dataset_Menu_dan_Bahan_Coffe_shop_kopmer.csv + dataset_bahan_baku_3_bulan.xlsx
    </div>""")

if __name__ == "__main__":
    demo.launch()
