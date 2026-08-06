from duckduckgo_search import DDGS
from typing import List

def search_news(queries: List[str]) -> str:
    """
    DuckDuckGoSearch (Ücretsiz) kullanarak birden fazla sorgu için genel arama yapar
    ve sonuçları birleştirerek döner.
    """
    all_results = []
    
    try:
        ddgs = DDGS()
        for query in queries:
            results = ddgs.text(query, max_results=3)
            if results:
                all_results.append(f"--- '{query}' Arama Sonuçları ---")
                for r in results:
                    all_results.append(f"Başlık: {r.get('title', '')}\nÖzet: {r.get('body', '')}")
        
        if not all_results:
            return "Verilen sorgular hakkında bilgi bulunamadı."
            
        return "\n\n".join(all_results)
    except Exception as e:
        return f"Arama sırasında hata: {str(e)}"
