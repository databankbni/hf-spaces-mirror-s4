from langgraph.graph import StateGraph, END
from agents.state import GraphState
from agents.news_agent import news_agent_node
from agents.macro_agent import macro_agent_node
from agents.strategist_agent import strategist_agent_node
from config import MAX_RETRY_LOOPS

def should_continue(state: GraphState):
    """
    Editörün onay verip vermediğini veya maksimum döngüye ulaşıp ulaşmadığımızı kontrol eder.
    """
    feedback = state.get("editor_feedback", "")
    rev_count = state.get("revision_count", 0)
    
    if feedback == "APPROVED":
        return "end"
    elif rev_count >= MAX_RETRY_LOOPS:
        print("--- [SİSTEM] Maksimum revizyon sayısına ulaşıldı, zorunlu bitiş ---")
        return "end"
    else:
        print("--- [SİSTEM] Baş Editör reddetti, Sentezci Analist'e geri dönülüyor ---")
        return "macro"

def build_graph():
    """
    Multi-Agent iletişim ağını (LangGraph) kurar.
    """
    workflow = StateGraph(GraphState)
    
    # 1. Node'ları Ekle
    workflow.add_node("news", news_agent_node)
    workflow.add_node("macro", macro_agent_node)
    workflow.add_node("strategist", strategist_agent_node)
    
    # 2. Entry Point Belirle
    workflow.set_entry_point("news")
    
    # 3. Kenarları (Edges) Bağla
    workflow.add_edge("news", "macro")
    workflow.add_edge("macro", "strategist")
    
    # 4. Şartlı (Conditional) Döngü Kenarı
    workflow.add_conditional_edges(
        "strategist",
        should_continue,
        {
            "end": END,
            "macro": "macro"
        }
    )
    
    # Graph'ı compile et
    return workflow.compile()
