import gradio as gr
import numpy as np
import pandas as pd
import joblib
import logging

# 屏蔽冗余日志
logging.getLogger("asyncio").setLevel(logging.CRITICAL)

# 全局模型、标准化器懒加载
model = None
scaler = None
def load_model():
    global model, scaler
    if model is None:
        model = joblib.load("ET_best_model.pkl")
        scaler = joblib.load("scaler_zscore.pkl")

# 内置污染物库（全部来自你的W-descriptors.xlsx）
aromatic_pollutants = [
    {"name": "1-Amino-4-sulfo-2-naphthol", "Dipole": 5.8406, "TPSA": 100.62},
    {"name": "2,3,6-trichloroanisole", "Dipole": 1.9622, "TPSA": 9.23},
    {"name": "2,4,6-trichlorophenol", "Dipole": 1.3855, "TPSA": 20.23},
    {"name": "2,4-Dinitroanisole", "Dipole": 6.6824, "TPSA": 95.51},
    {"name": "2-Nitroaniline", "Dipole": 4.7282, "TPSA": 69.16},
    {"name": "3,5-Dinitrosalicylic Acid", "Dipole": 5.5231, "TPSA": 143.81},
    {"name": "4-Aminobenzoate", "Dipole": 4.4384, "TPSA": 66.15},
    {"name": "4-Hydroxybenzoic acid", "Dipole": 1.8702, "TPSA": 57.53},
    {"name": "4-Nitrophenol", "Dipole": 5.3070, "TPSA": 63.37},
    {"name": "5-fluorouracil", "Dipole": 3.9385, "TPSA": 65.72},
    {"name": "acetamiprid", "Dipole": 6.0190, "TPSA": 52.28},
    {"name": "Alizarin Red S", "Dipole": 6.8852, "TPSA": 128.97},
    {"name": "amoxicillin", "Dipole": 1.6223, "TPSA": 132.96},
    {"name": "antipyrine", "Dipole": 5.2211, "TPSA": 26.93},
    {"name": "Atenolol", "Dipole": 5.9644, "TPSA": 84.58},
    {"name": "Azure I", "Dipole": 11.8575, "TPSA": 27.93},
    {"name": "benzophenone-3", "Dipole": 3.9977, "TPSA": 46.53},
    {"name": "benzophenone-8", "Dipole": 2.8676, "TPSA": 66.76},
    {"name": "Bismarck Brown Y", "Dipole": 2.8683, "TPSA": 153.52},
    {"name": "Bisphenol_A", "Dipole": 2.2743, "TPSA": 40.46},
    {"name": "Bromoxynil", "Dipole": 3.7898, "TPSA": 44.02},
    {"name": "Caffeine", "Dipole": 3.8793, "TPSA": 61.82},
    {"name": "Calconcarboxylic Acid", "Dipole": 7.3043, "TPSA": 156.85},
    {"name": "Chloramphenicol", "Dipole": 3.7138, "TPSA": 112.70},
    {"name": "ciprofloxacin", "Dipole": 7.9835, "TPSA": 74.57},
    {"name": "Clenbuterol", "Dipole": 2.4154, "TPSA": 58.28},
    {"name": "Diclofenac", "Dipole": 2.2452, "TPSA": 49.33},
    {"name": "dimethyl phthalate", "Dipole": 0.3381, "TPSA": 52.60},
    {"name": "Dimetridazole", "Dipole": 4.8980, "TPSA": 60.96},
    {"name": "Etodolac", "Dipole": 2.0203, "TPSA": 62.32},
    {"name": "Febuxostat", "Dipole": 4.0884, "TPSA": 83.21},
    {"name": "florfenicol", "Dipole": 7.0100, "TPSA": 83.47},
    {"name": "Flumequine", "Dipole": 9.6664, "TPSA": 59.30},
    {"name": "Ibuprofen", "Dipole": 1.6132, "TPSA": 37.30},
    {"name": "Indigotin", "Dipole": 2.0274, "TPSA": 65.45},
    {"name": "levofloxacin", "Dipole": 8.2329, "TPSA": 75.01},
    {"name": "m-Cresol Purple", "Dipole": 7.7253, "TPSA": 83.83},
    {"name": "Methylene Blue", "Dipole": 6.9851, "TPSA": 19.14},
    {"name": "Metronidazole", "Dipole": 6.1897, "TPSA": 81.19},
    {"name": "Naphthalene-2,7-disulfonate", "Dipole": 9.0618, "TPSA": 114.40},
    {"name": "Naproxen", "Dipole": 3.1128, "TPSA": 46.53},
    {"name": "nitrobenzene", "Dipole": 4.5416, "TPSA": 43.14},
    {"name": "ofloxacin", "Dipole": 8.2472, "TPSA": 75.01},
    {"name": "p-chlorobenzoic acid", "Dipole": 1.4225, "TPSA": 37.30},
    {"name": "Phenol Red", "Dipole": 5.1957, "TPSA": 83.83},
    {"name": "Phthalate", "Dipole": 5.7164, "TPSA": 80.26},
    {"name": "Propranolol ", "Dipole": 3.2651, "TPSA": 41.49},
    {"name": "Pyrocatechol Violet", "Dipole": 5.4543, "TPSA": 124.29},
    {"name": "Ractopamine", "Dipole": 3.0641, "TPSA": 72.72},
    {"name": "ribavirin", "Dipole": 8.8142, "TPSA": 143.72},
    {"name": "Ronidazole", "Dipole": 4.2510, "TPSA": 113.28},
    {"name": "Salbutamol", "Dipole": 2.0619, "TPSA": 72.72},
    {"name": "Salicylic Acid", "Dipole": 3.3562, "TPSA": 57.53},
    {"name": "Sulfamethoxazole", "Dipole": 6.3696, "TPSA": 98.22},
    {"name": "Terephthalate", "Dipole": 0.0016, "TPSA": 80.26},
    {"name": "Tinidazole", "Dipole": 3.6314, "TPSA": 95.10},
    {"name": "Trimethoprim", "Dipole": 2.9438, "TPSA": 105.51},
    {"name": "Venlafaxine", "Dipole": 3.3244, "TPSA": 32.70}
]
pollutant_names = [item["name"] for item in aromatic_pollutants]

# 【修复核心】不再返回下拉自身，仅返回Dipole、TPSA两个更新对象
def dropdown_refresh(poll_name):
    if not poll_name:
        return gr.update(value=None), gr.update(value=None)
    dip_val = None
    tpsa_val = None
    for item in aromatic_pollutants:
        if item["name"] == poll_name:
            dip_val = item["Dipole"]
            tpsa_val = item["TPSA"]
            break
    # 只更新两个数值输入框，不操作Dropdown组件
    return gr.update(value=dip_val), gr.update(value=tpsa_val)

# 特征配置（和训练完全对齐，包含Volume均值填充）
all_13_feats = [
    "C_H2O2", "pH", "Corg", "UV intensity",
    "E_HOMO", "E_LUMO", "GAP", "Dipole",
    "TPSA", "N_C", "N_AR", "N_N", "Volume"
]
scaler_10_feats = [
    "C_H2O2", "pH", "Corg", "UV intensity",
    "E_HOMO", "E_LUMO", "GAP", "Dipole",
    "TPSA", "Volume"
]
fixed_mean_dict = {
    "pH": 0.0, "Corg": 0.0, "E_HOMO": 0.0, "E_LUMO": 0.0, "GAP": 0.0,
    "N_C": 17.566553, "N_AR": 1.662116, "N_N": 1.730375, "Volume": 0.0
}

def get_scaler_idx(feat_name):
    return scaler_10_feats.index(feat_name)

# 标准化特征构建
def create_full_x(dipole_in, tpsa_in, ch2o2_in, uv_in):
    full_x = np.zeros(13)
    mean_fill_list = ["pH", "Corg", "E_HOMO", "E_LUMO", "GAP", "N_C", "N_AR", "N_N", "Volume"]
    for feat_name in mean_fill_list:
        pos = all_13_feats.index(feat_name)
        full_x[pos] = fixed_mean_dict[feat_name]

    ch2o2_log = np.log10(ch2o2_in)
    full_x[all_13_feats.index("C_H2O2")] = (ch2o2_log - scaler.mean_[get_scaler_idx("C_H2O2")]) / scaler.scale_[get_scaler_idx("C_H2O2")]
    uv_log = np.log10(uv_in)
    full_x[all_13_feats.index("UV intensity")] = (uv_log - scaler.mean_[get_scaler_idx("UV intensity")]) / scaler.scale_[get_scaler_idx("UV intensity")]
    full_x[all_13_feats.index("Dipole")] = (dipole_in - scaler.mean_[get_scaler_idx("Dipole")]) / scaler.scale_[get_scaler_idx("Dipole")]
    full_x[all_13_feats.index("TPSA")] = (tpsa_in - scaler.mean_[get_scaler_idx("TPSA")]) / scaler.scale_[get_scaler_idx("TPSA")]
    return full_x.reshape(1, -1)

# 单样本预测
def predict_single(Dipole, TPSA, C_H2O2, UV_intensity):
    load_model()
    if any(v is None or np.isnan(v) for v in [Dipole, TPSA, C_H2O2, UV_intensity]):
        raise gr.Error("Dipole、TPSA、过氧化氢浓度、紫外强度均不能为空")
    if C_H2O2 < 0.01 or UV_intensity < 0.01:
        raise gr.Error("过氧化氢浓度、紫外强度必须≥0.01")
    x_arr = create_full_x(Dipole, TPSA, C_H2O2, UV_intensity)
    pred_val = round(float(model.predict(x_arr)[0]), 4)
    return pred_val

# 批量CSV预测函数
def batch_predict(csv_file):
    load_model()
    if csv_file is None:
        return None, None
    df = pd.read_csv(csv_file)
    required_cols = ["Dipole", "TPSA", "C_H2O2", "UV intensity"]
    if not all(col in df.columns for col in required_cols):
        raise gr.Error("CSV必须包含列：Dipole, TPSA, C_H2O2, UV intensity")
    pred_list = []
    for _, row in df.iterrows():
        dip = float(row["Dipole"])
        tps = float(row["TPSA"])
        ch = float(row["C_H2O2"])
        uv = float(row["UV intensity"])
        if ch < 0.01 or uv < 0.01:
            pred_list.append("参数非法")
            continue
        x = create_full_x(dip, tps, ch, uv)
        pred_list.append(round(float(model.predict(x)[0]),4))
    df["Predicted lgk"] = pred_list
    out_path = "/tmp/batch_result.csv"
    df.to_csv(out_path, index=False, encoding="utf-8-sig")
    return df, out_path

# UI美化CSS
custom_css = """
h1 { 
    color: #2c3e50; 
    font-weight: 600; 
    font-family: 'Times New Roman'; 
    text-align: center;
    margin-bottom: 24px;
}
.group { 
    border-radius: 14px !important; 
    padding: 18px 22px !important; 
    box-shadow: 0 2px 8px rgba(0,0,0.04);
}
button.primary { 
    background-color: #4154e8 !important; 
    border-radius: 10px !important;
    height: 44px !important;
    font-weight: 500;
}
label, .prose, .textbox-label, .number-label {
    font-family: 'Times New Roman' !important;
    font-size: 15px;
    font-weight: 500;
}
.gr-tab-item { 
    font-size: 16px; 
    font-weight: 500; 
}
.tabs {
    margin-top: 10px;
}
"""

# 页面布局（修复outputs列表，移除pollutant）
with gr.Blocks(title="UV/H₂O₂ Aromatic Pollutants lg k Prediction", theme=gr.themes.Soft(), css=custom_css) as demo:
    gr.Markdown("# ExtraTrees Model: lg k Prediction for Aromatic Pollutants in UV/H₂O₂ Advanced Oxidation System")
    with gr.Tabs():
        with gr.Tab("Single Sample Prediction"):
            with gr.Row():
                with gr.Column(scale=1):
                    with gr.Group():
                        pollutant = gr.Dropdown(
                            label="Built-in Aromatic Pollutants Library",
                            choices=pollutant_names,
                            allow_custom_value=True,
                            value=None
                        )
                        Dipole_input = gr.Number(label="Dipole Moment(D)", value=None)
                        TPSA_input = gr.Number(label="TPSA (Å²)", value=None)
                        CH2O2 = gr.Number(label="C H₂O₂ (mM)", minimum=0.01, maximum=120, value=None)
                        UV = gr.Number(label="UV intensity (mW/cm²)", minimum=0.01, maximum=10, value=None)
                        run_btn = gr.Button("Run Single Prediction", variant="primary")
                with gr.Column(scale=1):
                    with gr.Group():
                        out_lgk = gr.Number(label="Predicted lgk", value=None)
            # 【修复关键】outputs仅保留两个数值框，不包含下拉组件
            pollutant.change(
                fn=dropdown_refresh,
                inputs=[pollutant],
                outputs=[Dipole_input, TPSA_input]
            )
            run_btn.click(predict_single, inputs=[Dipole_input, TPSA_input, CH2O2, UV], outputs=out_lgk)

        with gr.Tab("Batch CSV Prediction"):
            with gr.Group():
                gr.Markdown("**Required CSV Column Headers:** `Dipole`, `TPSA`, `C_H2O2`, `UV intensity`")
                with gr.Row():
                    upload_file = gr.File(label="Upload CSV File", file_types=[".csv"])
                    batch_btn = gr.Button("Run Batch Prediction", variant="primary")
                preview_table = gr.Dataframe(label="Prediction Preview Table")
                download_file = gr.File(label="Download Predicted CSV Result")
                batch_btn.click(batch_predict, inputs=[upload_file], outputs=[preview_table, download_file])
# ====================== 关键修改：开启公网分享给审稿人 ======================
if __name__ == "__main__":
    # share=True 生成临时公网链接，外网审稿人可访问
    # server_name="0.0.0.0" 允许局域网/外网设备接入
    demo.launch(
        share=True,
        server_name="0.0.0.0",
        server_port=7860,
        inbrowser=True
    )