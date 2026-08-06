import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# LLM Configurations
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# Choose default LLM model (Llama 3.3 70B on Groq is excellent and fast)
DEFAULT_MODEL = "llama-3.3-70b-versatile" 

# Graph / Agent Configurations
MAX_RETRY_LOOPS = 3
