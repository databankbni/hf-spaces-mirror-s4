from typing import TypedDict, Optional, List, Dict, Any
from schemas.output import AnalysisReport

class GraphState(TypedDict):
    """
    LangGraph State. Represents the memory/state passed between agents.
    """
    topic: str                      # O an incelenen ana konu
    research_data: str              # Research_Agent tarafından toplanan ham veriler/haberler
    synthesis: str                  # Synthesis_Agent tarafından yapılan derin analiz/yorum
    editor_feedback: str            # Editor_Agent eğer beğenmezse vereceği geri bildirim
    revision_count: int             # Sentezciye kaç kez geri dönüldüğünün sayısı
    final_report: Optional[AnalysisReport] # Editör tarafından onaylanan nihai rapor
