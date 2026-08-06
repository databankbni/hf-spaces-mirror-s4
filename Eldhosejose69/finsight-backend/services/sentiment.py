from transformers import pipeline
import logging

logger = logging.getLogger(__name__)

# Use a lightweight pre-trained sentiment model for financial news
# "ProsusAI/finbert" is excellent for financial sentiment, but can be large.
# We will use a smaller default or finbert if memory permits.
try:
    sentiment_pipeline = pipeline("sentiment-analysis", model="ProsusAI/finbert")
except Exception as e:
    logger.error(f"Failed to load FinBERT, falling back to default: {e}")
    sentiment_pipeline = pipeline("sentiment-analysis")

def analyze_sentiment(texts: list[str]) -> dict:
    """
    Analyzes sentiment of a list of news headlines or texts.
    Returns aggregated sentiment score.
    """
    if not texts:
        return {"score": 0.5, "label": "neutral"}
    
    results = sentiment_pipeline(texts)
    
    # FinBERT labels: positive, negative, neutral
    score = 0
    for res in results:
        label = res['label'].lower()
        if 'pos' in label:
            score += 1
        elif 'neg' in label:
            score -= 1
            
    normalized_score = score / len(texts) # -1 to 1
    
    return {
        "raw_score": normalized_score,
        "label": "positive" if normalized_score > 0.2 else ("negative" if normalized_score < -0.2 else "neutral")
    }
