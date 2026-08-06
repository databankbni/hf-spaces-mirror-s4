from langchain_core.messages import HumanMessage, SystemMessage
from core.prompts import RESEARCH_AGENT_PROMPT
from agents.state import GraphState
from tools.search import search_news
from langchain_groq import ChatGroq
from config import DEFAULT_MODEL
from pydantic import BaseModel, Field
from typing import List

class SearchQueries(BaseModel):
    queries: List[str] = Field(..., description="Arama motorunda aratılacak en etkili 3 anahtar kelime öbeği.")

def news_agent_node(state: GraphState) -> GraphState:
    """
    Research_Agent: Konuyu analiz edip akıllı arama terimleri türetir, ardından interneti tarayıp verileri toplar.
    """
    topic = state.get("topic", "Genel Konular")
    print(f"--- [Research_Agent] '{topic}' için akıllı arama terimleri türetiliyor ---")
    
    llm = ChatGroq(model=DEFAULT_MODEL, temperature=0.1)
    
    # 1. LLM kullanarak konudan 3 tane optimum arama terimi çıkar
    query_generator_llm = llm.with_structured_output(SearchQueries)
    system_msg = SystemMessage(content="Sen bir arama optimizasyon uzmanısın. Verilen konuyu en iyi şekilde araştırmak için arama motorunda (Google/DuckDuckGo) aratılacak 3 adet çok spesifik ve etkili anahtar kelime öbeği üret. Uzun cümleler yerine kısa ve net anahtar kelimeler kullan.")
    user_msg = HumanMessage(content=f"Konu: {topic}")
    
    try:
        search_plan = query_generator_llm.invoke([system_msg, user_msg])
        queries = search_plan.queries
    except Exception as e:
        print(f"Sorgu üretilirken hata oluştu, varsayılan sorgu kullanılacak. Hata: {e}")
        queries = [topic]
        
    print(f"--- [Research_Agent] Şu terimler aranıyor: {queries} ---")
    
    # 2. Araştırma verilerini araçlarla topla
    raw_data = search_news(queries)
    
    # 3. LLM kullanarak verileri özetle / temizle
    summarizer_llm = ChatGroq(model=DEFAULT_MODEL, temperature=0.2)
    messages = [
        SystemMessage(content=RESEARCH_AGENT_PROMPT),
        HumanMessage(content=f"Konu: {topic}\n\nHam Veri:\n{raw_data}")
    ]
    
    response = summarizer_llm.invoke(messages)
    
    # State'i güncelle
    return {"research_data": response.content}
