import gradio as gr

def calculate_bmi(weight: float, height_cm: float) -> tuple[str, str]:
    """
    Kullanıcının boy ve kilo verilerine göre Vücut Kitle Endeksini (VKE) hesaplar.
    
    Args:
        weight (float): Kullanıcının kilosu (kg).
        height_cm (float): Kullanıcının boyu (cm).
        
    Returns:
        tuple[str, str]: Hesaplanmış VKE değeri ve durum kategorisi.
    """
    # Mantıksal hata kontrolü
    if weight <= 0 or height_cm <= 0:
        raise gr.Error("Boy ve kilo değerleri 0'dan büyük olmalıdır.")
        
    # Hesaplama işlemleri
    height_m = height_cm / 100.0
    bmi = weight / (height_m ** 2)
    
    # Kategorizasyon
    if bmi < 18.5:
        category = "Zayıf (Kilo almanız önerilir)"
    elif bmi < 25.0:
        category = "Normal (Sağlıklı kilodasınız)"
    elif bmi < 30.0:
        category = "Fazla Kilolu (Diyet ve egzersiz önerilir)"
    else:
        category = "Obez (Bir sağlık uzmanına danışmanız önerilir)"
        
    # Formatlı string döndürme (virgülden sonra 2 hane)
    return f"{bmi:.2f}", category

def create_ui() -> gr.Blocks:
    """
    Gradio arayüzünü oluşturur ve döndürür.
    """
    with gr.Blocks(theme=gr.themes.Monochrome(), title="VKE Hesaplayıcı") as app:
        gr.Markdown(
            """
            # ⚖️ Vücut Kitle Endeksi (VKE) Hesaplayıcı
            Lütfen boy ve kilo bilgilerinizi girerek sağlık durumunuzu kontrol edin.
            """
        )
        
        # Arayüz düzeni: Girdiler solda, çıktılar sağda olacak şekilde iki kolon
        with gr.Row():
            with gr.Column():
                weight_input = gr.Number(label="Kilo (kg)", value=70.0, minimum=1.0, step=0.5)
                height_input = gr.Number(label="Boy (cm)", value=175.0, minimum=1.0, step=1.0)
                calc_btn = gr.Button("Hesapla", variant="primary")
                
            with gr.Column():
                bmi_output = gr.Textbox(label="Vücut Kitle Endeksiniz", interactive=False)
                category_output = gr.Textbox(label="Sağlık Durumunuz", interactive=False)
                
        # Olay (Event) Bağlaması
        calc_btn.click(
            fn=calculate_bmi,
            inputs=[weight_input, height_input],
            outputs=[bmi_output, category_output]
        )
        
    return app

# Modül olarak içe aktarıldığında otomatik çalışmasını engellemek için standart yapı
if __name__ == "__main__":
    demo = create_ui()
    demo.launch()