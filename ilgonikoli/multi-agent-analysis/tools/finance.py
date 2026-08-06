import yfinance as yf

def get_market_data(ticker_or_topic: str) -> str:
    """
    Yahoo Finance üzerinden piyasa verisi çeker.
    """
    # Basit bir eşleştirme (Gerçekte LLM ticker çıkarabilir)
    ticker = "SPY"
    if "kripto" in ticker_or_topic.lower() or "crypto" in ticker_or_topic.lower():
        ticker = "BTC-USD"
    
    try:
        data = yf.Ticker(ticker)
        hist = data.history(period="5d")
        if hist.empty:
            return "Piyasa verisi bulunamadı."
        
        last_close = hist['Close'].iloc[-1]
        return f"{ticker} son 5 günlük kapanış: {last_close:.2f} USD"
    except Exception as e:
        return f"Veri çekilirken hata oluştu: {str(e)}"
