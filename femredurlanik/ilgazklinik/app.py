import os
import pandas as pd
import gradio as gr

EXCEL_PATH = "hasta_takibi.xlsx"

BASE_COLUMNS = [
    "NO",
    "ADI",
    "SOYADI",
    "DOĞUM YILI",
    "TEL",
    "2.TEL",
    "TC",
]


def normalize_columns(df):
    df = df.copy()

    # Sütun adlarını temizle
    df.columns = [str(c).strip() if c is not None else "" for c in df.columns]

    # Boş / isimsiz sütunları at
    df = df.loc[:, [c for c in df.columns if c and not c.lower().startswith("unnamed")]]

    # Beklenen sütun yoksa ekle
    for col in BASE_COLUMNS:
        if col not in df.columns:
            df[col] = ""

    # Sadece temel sütunları sırala
    df = df[BASE_COLUMNS]

    # Tamamen boş satırları temizle
    df = df.dropna(how="all")

    # Boş değerleri metin olarak boş bırak
    df = df.fillna("")

    # NO boşsa otomatik oluştur
    if "NO" in df.columns:
        df["NO"] = df["NO"].replace("", pd.NA)
        df["NO"] = df["NO"].fillna(pd.Series(range(1, len(df) + 1)))
        df["NO"] = df["NO"].astype(str)

    return df


def load_data():
    if not os.path.exists(EXCEL_PATH):
        return pd.DataFrame(columns=BASE_COLUMNS)

    df = pd.read_excel(EXCEL_PATH)
    return normalize_columns(df)


def save_data(df):
    df = normalize_columns(df)
    df.to_excel(EXCEL_PATH, index=False)
    return df


def refresh_table(search_text=""):
    df = load_data()

    if search_text:
        search_text = str(search_text).lower().strip()
        mask = df.apply(
            lambda row: search_text in " ".join(row.astype(str)).lower(),
            axis=1
        )
        df = df[mask]

    return df


def save_table(edited_df):
    edited_df = normalize_columns(edited_df)
    edited_df.to_excel(EXCEL_PATH, index=False)
    return edited_df, "Kayıtlar kaydedildi."


def add_patient(no, adi, soyadi, dogum_yili, tel, tel2, tc):
    df = load_data()

    if not no:
        existing_numbers = pd.to_numeric(df["NO"], errors="coerce")
        max_no = existing_numbers.max()
        no = 1 if pd.isna(max_no) else int(max_no) + 1

    new_row = {
        "NO": str(no),
        "ADI": adi or "",
        "SOYADI": soyadi or "",
        "DOĞUM YILI": dogum_yili or "",
        "TEL": tel or "",
        "2.TEL": tel2 or "",
        "TC": tc or "",
    }

    df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
    df = save_data(df)

    return df, "Yeni hasta eklendi."


def get_patient_choices():
    df = load_data()
    choices = []

    for _, row in df.iterrows():
        no = str(row.get("NO", "")).strip()
        adi = str(row.get("ADI", "")).strip()
        soyadi = str(row.get("SOYADI", "")).strip()
        tel = str(row.get("TEL", "")).strip()

        label = f"{no} - {adi} {soyadi}"
        if tel:
            label += f" / {tel}"

        choices.append(label)

    return choices


def patient_profile(selected_patient):
    if not selected_patient:
        return "Hasta seçilmedi."

    df = load_data()

    selected_no = str(selected_patient).split(" - ")[0].strip()
    patient_rows = df[df["NO"].astype(str).str.strip() == selected_no]

    if patient_rows.empty:
        return "Hasta bulunamadı."

    patient = patient_rows.iloc[0]

    adi = patient.get("ADI", "")
    soyadi = patient.get("SOYADI", "")
    dogum_yili = patient.get("DOĞUM YILI", "")
    tel = patient.get("TEL", "")
    tel2 = patient.get("2.TEL", "")
    tc = patient.get("TC", "")

    profile = f"""
## {adi} {soyadi}

**Hasta No:** {selected_no}  
**Doğum Yılı:** {dogum_yili}  
**Telefon:** {tel}  
**2. Telefon:** {tel2}  
**TC:** {tc}  

---

### Hasta Kartı

Bu ekran şu anda ana hasta bilgilerini gösteriyor.  
Bir sonraki aşamada bu profilin altına şunları ekleyeceğiz:

- Tedavi geçmişi
- Planlanan işlemler
- Ödemeler
- Kalan bakiye
- Randevular
- Takip notları
- AI hasta özeti
"""

    return profile


with gr.Blocks(title="ILGAZ Klinik Hasta Paneli") as demo:
    gr.Markdown("# 🦷 ILGAZ Klinik Hasta Paneli")
    gr.Markdown("Excel dosyasından hasta listesi okur, düzenleme ve yeni hasta ekleme yapar.")

    with gr.Tab("Hasta Listesi"):
        with gr.Row():
            search_input = gr.Textbox(label="Hasta ara", placeholder="Ad, soyad, telefon veya TC ile ara")
            search_btn = gr.Button("Ara")
            refresh_btn = gr.Button("Listeyi Yenile")

        patient_table = gr.Dataframe(
            value=load_data(),
            headers=BASE_COLUMNS,
            interactive=True,
            label="Hasta Listesi",
            wrap=True,
        )

        save_btn = gr.Button("Değişiklikleri Kaydet")
        save_status = gr.Markdown()

        search_btn.click(
            fn=refresh_table,
            inputs=search_input,
            outputs=patient_table,
        )

        refresh_btn.click(
            fn=refresh_table,
            inputs=search_input,
            outputs=patient_table,
        )

        save_btn.click(
            fn=save_table,
            inputs=patient_table,
            outputs=[patient_table, save_status],
        )

    with gr.Tab("Yeni Hasta Ekle"):
        with gr.Row():
            new_no = gr.Textbox(label="NO", placeholder="Boş bırakırsan otomatik verir")
            new_adi = gr.Textbox(label="ADI")
            new_soyadi = gr.Textbox(label="SOYADI")

        with gr.Row():
            new_dogum_yili = gr.Textbox(label="DOĞUM YILI")
            new_tel = gr.Textbox(label="TEL")
            new_tel2 = gr.Textbox(label="2.TEL")
            new_tc = gr.Textbox(label="TC")

        add_btn = gr.Button("Yeni Hastayı Ekle")
        add_status = gr.Markdown()

        add_btn.click(
            fn=add_patient,
            inputs=[
                new_no,
                new_adi,
                new_soyadi,
                new_dogum_yili,
                new_tel,
                new_tel2,
                new_tc,
            ],
            outputs=[patient_table, add_status],
        )

    with gr.Tab("Hasta Profili"):
        patient_dropdown = gr.Dropdown(
            choices=get_patient_choices(),
            label="Hasta seç",
        )

        profile_btn = gr.Button("Hasta Profilini Aç")
        profile_output = gr.Markdown()

        profile_btn.click(
            fn=patient_profile,
            inputs=patient_dropdown,
            outputs=profile_output,
        )

        gr.Markdown(
            """
            Not: Eğer yeni hasta ekledikten sonra hasta seçim listesinde görünmezse uygulamayı yenile.
            Bir sonraki versiyonda bu listeyi otomatik güncelleyeceğiz.
            """
        )

demo.launch()