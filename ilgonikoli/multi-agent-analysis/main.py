import argparse
import config # load .env
from core.graph import build_graph

def main():
    parser = argparse.ArgumentParser(description="Multi-Agent Araştırma ve Analiz CLI")
    parser.add_argument("--topic", type=str, default="Türkiye şartlarında asgari ücretle nasıl yaşanır", help="Araştırılacak konu")
    args = parser.parse_args()

    print(f"=== Multi-Agent Araştırma ve Analiz Başlatılıyor ===")
    print(f"Konu: {args.topic}\n")

    # LangGraph StateGraph'ı oluştur
    graph = build_graph()
    
    # Başlangıç state'i
    initial_state = {
        "topic": args.topic,
        "research_data": "",
        "synthesis": "",
        "editor_feedback": "",
        "revision_count": 0,
        "final_report": None
    }
    
    # Graph'ı çalıştır
    for output in graph.stream(initial_state):
        for key, value in output.items():
            print(f"\n[{key}] nodu tamamlandı.")
            
    print("\n=== SÜREÇ TAMAMLANDI ===")
    
    final_node_name = list(output.keys())[0]
    final_state = output[final_node_name]
    
    report = final_state.get("final_report")
    if report:
        print("\n🏆 NİHAİ ANALİZ RAPORU (JSON ÇIKTISI):")
        print(report.model_dump_json(indent=2))
    else:
        print("\n❌ Baş Editör onaylı bir rapor çıkarılamadı.")

if __name__ == "__main__":
    main()
