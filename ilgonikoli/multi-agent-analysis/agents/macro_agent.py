from langchain_core.messages import HumanMessage, SystemMessage
from core.prompts import SYNTHESIS_AGENT_PROMPT
from agents.state import GraphState
from langchain_groq import ChatGroq
from config import DEFAULT_MODEL

def macro_agent_node(state: GraphState) -> GraphState:
    """
    Synthesis_Agent: Araştırmaları derinlemesine yorumlayarak sentez yapar.
    """
    topic = state.get("topic")
    research_data = state.get("research_data", "")
    feedback = state.get("editor_feedback", "")
    
    print(f"--- [Synthesis_Agent] '{topic}' için analiz/sentez yapılıyor ---")
    
    # İstem (Prompt) hazırlığı
    llm = ChatGroq(model=DEFAULT_MODEL, temperature=0.6)
    content = f"Konu: {topic}\n\nAraştırma Verileri:\n{research_data}"
    
    # Eğer döngüde geri gelmişsek (feedback varsa) bunu analiste söyleyelim
    if feedback:
        content += f"\n\nÖNEMLİ - Baş Editör Geri Bildirimi (Bunu dikkate alarak analizini düzelt):\n{feedback}"
        
    messages = [
        SystemMessage(content=SYNTHESIS_AGENT_PROMPT),
        HumanMessage(content=content)
    ]
    
    response = llm.invoke(messages)
    
    # State'i güncelle (Eğer feedback ile geldiysek feedback'i temizleyebiliriz)
    return {"synthesis": response.content, "editor_feedback": ""}
