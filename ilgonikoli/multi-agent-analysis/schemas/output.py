from pydantic import BaseModel, Field
from typing import List, Literal

class AnalysisReport(BaseModel):
    """Sürecin en sonunda üretilecek olan kesin yapıdaki çıktı (JSON Schema)"""
    primary_driver: Literal["Sosyoloji", "Jeopolitik", "Politika", "Makroekonomi", "Teknoloji", "Genel"] = Field(
        ..., description="Analiz edilen olayın çıkış noktası veya ana teması."
    )
    confidence_score: int = Field(
        ..., ge=1, le=10, description="Analizin güvenilirlik skoru. 1 (En düşük) ile 10 (En yüksek) arasında."
    )
    market_impact_summary: str = Field(
        ..., description="Bu olayın finansal piyasalara ve ekonomiye genel etkisinin özeti."
    )
    conclusion: str = Field(
        ..., description="Analiz sonucunda ulaşılan nihai makro-finansal çıkarım veya yatırım/risk tezi."
    )
    sector_recommendations: List[str] = Field(
        ..., description="Bu durumdan olumlu/olumsuz etkilenecek sektörler veya varlık sınıfları (Örn: Gıda değerlenir, lüks düşer)."
    )
