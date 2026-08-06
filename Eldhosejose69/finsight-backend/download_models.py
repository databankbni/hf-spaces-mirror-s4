from transformers import pipeline

print("Pre-downloading FinBERT model...")
pipeline("sentiment-analysis", model="ProsusAI/finbert")
print("FinBERT model downloaded successfully.")
