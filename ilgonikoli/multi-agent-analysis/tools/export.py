from docx import Document
from schemas.output import AnalysisReport
import io

def generate_docx_report(report: AnalysisReport, topic: str) -> io.BytesIO:
    """
    Analiz raporu JSON çıktısını alıp şık bir DOCX (Word) dökümanına çevirir.
    Hafızada (RAM) oluşturup bayt nesnesi olarak döner.
    """
    doc = Document()
    
    # Başlık
    doc.add_heading('🤖 Makro-Finansal Analiz Raporu', 0)
    doc.add_paragraph(f"Araştırılan Konu: {topic}").bold = True
    
    # Alt Başlıklar ve İçerik
    doc.add_heading('Olayın Çıkış Noktası (Primary Driver)', level=1)
    doc.add_paragraph(report.primary_driver)
    
    doc.add_heading('Güvenilirlik Skoru (1-10)', level=1)
    doc.add_paragraph(str(report.confidence_score))
    
    doc.add_heading('Piyasa Etkisi Özeti', level=1)
    doc.add_paragraph(report.market_impact_summary)
    
    doc.add_heading('Nihai Makro-Finansal Sonuç (Conclusion)', level=1)
    conclusion_para = doc.add_paragraph()
    conclusion_run = conclusion_para.add_run(report.conclusion)
    conclusion_run.bold = True
    
    doc.add_heading('Sektör Önerileri ve Varlık Sınıfları', level=1)
    for point in report.sector_recommendations:
        doc.add_paragraph(point, style='List Bullet')
        
    doc.add_paragraph("\n\nNot: Bu rapor yapay zeka ajanları (Araştırmacı, Makro-Stratejist ve Fon Yöneticisi) tarafından oluşturulmuştur. Kesin bir yatırım tavsiyesi değildir.")
    
    # Dosyayı byte olarak kaydet
    file_stream = io.BytesIO()
    doc.save(file_stream)
    file_stream.seek(0)
    
    return file_stream
