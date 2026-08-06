from langchain_core.messages import HumanMessage, SystemMessage
from core.prompts import EDITOR_AGENT_PROMPT
from agents.state import GraphState
from schemas.output import AnalysisReport
from langchain_groq import ChatGroq
from config import DEFAULT_MODEL

def strategist_agent_node(state: GraphState) -> GraphState:
    """
    Editor_Agent: Sentezci analizi inceler, beğenmezse geri çevirir, beğenirse JSON (AnalysisReport) basar.
    """
    synthesis = state.get("synthesis", "")
    rev_count = state.get("revision_count", 0)
    
    print(f"--- [Editor_Agent] Sentez değerlendiriliyor (Revizyon: {rev_count}) ---")
    
    # LLM kullanarak değerlendirme ve JSON çıktısı alma (Structured Output)
    llm = ChatGroq(model=DEFAULT_MODEL, temperature=0.1)
    
    # Langchain'in with_structured_output yeteneğini kullanarak kesin JSON alıyoruz
    structured_llm = llm.with_structured_output(AnalysisReport)
    
    messages = [
        SystemMessage(content=EDITOR_AGENT_PROMPT),
        HumanMessage(content=f"Sentezci Analizi:\n{synthesis}")
    ]
    
    # Eğer analiz kalitesiz bulunursa bir 'red' mantığı kuralım.
    # (Örnek: Eğer sentez çok kısaysa reddet)
    if len(synthesis.split()) < 50 and rev_count < 2:
        return {
            "editor_feedback": "Analiz çok yüzeysel. Daha detaylı açıklamalar ve çok boyutlu faktörler ekle.",
            "revision_count": rev_count + 1,
            "final_report": None
        }
    
    # Onaylama durumu (JSON üretimi)
    try:
        result: AnalysisReport = structured_llm.invoke(messages)
        return {
            "final_report": result,
            "editor_feedback": "APPROVED"
        }
    except Exception as e:
        # Eğer JSON çevirmede hata olursa feedback olarak geri yolla
        return {
            "editor_feedback": f"Format hatası: {str(e)} Lütfen analizi düzelt.",
            "revision_count": rev_count + 1,
            "final_report": None
        }
