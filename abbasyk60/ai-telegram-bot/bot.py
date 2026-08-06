import os, json, sys, time, asyncio, subprocess, io
from datetime import datetime
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from openai import AsyncOpenAI
from aiohttp import web
from ddgs import DDGS
import websockets

# Fix encoding for emoji support
if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')
if sys.stderr.encoding != 'utf-8':
    sys.stderr.reconfigure(encoding='utf-8')

WS_DIR = Path("/app/data")
WS_DIR.mkdir(parents=True, exist_ok=True)

OR_KEY = os.environ.get("OPENROUTER_API_KEY", "")
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
BASE_URL = os.environ.get("BASE_URL", "https://abbasyk60-ai-telegram-bot.hf.space")
PROXY_URL = os.environ.get("CLOUDFLARE_PROXY_URL", "")

def tg_url(method):
    if PROXY_URL:
        return f"{PROXY_URL}/bot{BOT_TOKEN}/{method}"
    return f"https://api.telegram.org/bot{BOT_TOKEN}/{method}"

START_TIME = time.time()
MSG_COUNT = 0
ERR_COUNT = 0

MODELS = {
    "nemotron-120b": "nvidia/nemotron-3-super-120b-a12b:free",
    "gpt-oss-120b":  "openai/gpt-oss-120b:free",
    "gpt-oss-20b":   "openai/gpt-oss-20b:free",
    "nemotron-30b":  "nvidia/nemotron-3-nano-30b-a3b:free",
    "nemotron-9b":   "nvidia/nemotron-nano-9b-v2:free",
    "north-code":    "cohere/north-mini-code:free",
    "liquid-1b":     "liquid/lfm-2.5-1.2b-instruct:free",
    "qwen3-coder":   "qwen/qwen3-coder:free",
    "nemotron-ultra": "nvidia/nemotron-3-ultra-550b-a55b:free",
    "llama-3.3-70b": "meta-llama/llama-3.3-70b-instruct:free",
    "gemma-4-31b":   "google/gemma-4-31b-it:free",
    "hermes-405b":   "nousresearch/hermes-3-llama-3.1-405b:free",
    "kimi-k2.7-code": "moonshot/kimi-k2.7-code",
    "kimi-k2.6":     "moonshot/kimi-k2.6",
    "kimi-k2.5":     "moonshot/kimi-k2.5",
    "moonshot-v1-128k": "moonshot/moonshot-v1-128k",
}

AGENT_MODELS = ["qwen3-coder", "nemotron-ultra", "llama-3.3-70b", "gemma-4-31b", "hermes-405b", "gpt-oss-120b", "kimi-k2.7-code", "kimi-k2.6"]

DEFAULT_MODEL = "nemotron-120b"
MODEL_FILE = WS_DIR / ".model"

def get_model():
    if MODEL_FILE.exists():
        name = MODEL_FILE.read_text().strip()
        return MODELS.get(name, MODELS[DEFAULT_MODEL])
    return MODELS[DEFAULT_MODEL]

def get_model_name():
    current = get_model()
    for k, v in MODELS.items():
        if v == current:
            return k
    return "?"

client = AsyncOpenAI(
    api_key=OR_KEY,
    base_url="https://openrouter.ai/api/v1",
    default_headers={"HTTP-Referer": "https://github.com/shovkatkanatli-stack"}
)

KIMI_BOT_TOKEN = os.environ.get("KIMI_BOT_TOKEN", "km_b_prod_jApZibh8cHtGBSx2H12fNRI44Yo4D8i1")
KIMI_WS_URL = "wss://www.kimi.com/api-claw/bots/agent-ws"
KIMI_API_HOST = "https://www.kimi.com/api-claw"
kimi_ws = None
kimi_connected = False

async def kimi_connect():
    global kimi_ws, kimi_connected
    try:
        kimi_ws = await websockets.connect(
            KIMI_WS_URL,
            additional_headers={"Authorization": f"Bearer {KIMI_BOT_TOKEN}"}
        )
        kimi_connected = True
        print(f"Kimi WS connected", flush=True)
        return True
    except Exception as e:
        print(f"Kimi WS error: {e}", flush=True)
        kimi_connected = False
        return False

async def kimi_send_message(text):
    global kimi_ws, kimi_connected
    if not kimi_connected:
        await kimi_connect()
    if not kimi_ws:
        return "Kimi not connected"
    try:
        await kimi_ws.send(json.dumps({"type": "message", "content": text}))
        response = await asyncio.wait_for(kimi_ws.recv(), timeout=30)
        data = json.loads(response)
        return data.get("content", data.get("message", str(data)))
    except Exception as e:
        kimi_connected = False
        return f"Kimi error: {str(e)[:200]}"

async def kimi_chat(msgs):
    try:
        if not kimi_connected:
            await kimi_connect()
        if not kimi_ws:
            return "Kimi not connected - check bot token"
        
        # Send message via WebSocket
        user_msg = msgs[-1].get("content", "") if msgs else ""
        await kimi_ws.send(json.dumps({
            "type": "chat",
            "messages": msgs,
            "stream": False
        }))
        
        # Wait for response
        response = await asyncio.wait_for(kimi_ws.recv(), timeout=30)
        data = json.loads(response)
        
        # Parse response
        if "choices" in data:
            return data["choices"][0].get("message", {}).get("content", "No response")
        elif "content" in data:
            return data["content"]
        elif "message" in data:
            return data["message"]
        else:
            return str(data)[:500]
    except asyncio.TimeoutError:
        return "Kimi response timeout"
    except Exception as e:
        print(f"Kimi chat error: {e}", flush=True)
        return f"Kimi error: {str(e)[:200]}"

def get_client_for_model(model_name):
    if model_name.startswith("kimi-") or model_name.startswith("moonshot/"):
        return "kimi"
    return "openrouter"

WS = WS_DIR / "workspace"
WS.mkdir(parents=True, exist_ok=True)
(WS / "memory").mkdir(exist_ok=True)

SYSTEM_PROMPT = (
    "You are a powerful AI assistant running on a Telegram bot with real-time capabilities. "
    "You have access to: web search, live crypto prices, web scraping, GitHub API, code execution, "
    "persistent memory, task management, skill learning, file workspace, and HTTP API client. "
    "Be direct, concise, and practical. "
    "When asked to do something, do it step by step and report results. "
    "You can save what you learn to memory and apply it later. "
    "Format responses cleanly with short paragraphs and bullet points."
)

AGENT_PROMPT = (
    "You are a powerful AI agent with full autonomy. Your capabilities:\n\n"
    "TOOLS:\n"
    "1. WEB_SEARCH — Search the internet for any information\n"
    "2. WEB_FETCH — Visit any URL, scrape content, read articles\n"
    "3. HTTP_API — Make any API call (GET/POST/PUT/DELETE/PATCH)\n"
    "4. PYTHON — Execute Python code in a sandbox\n"
    "5. GITHUB — Full GitHub API (repos, issues, PRs, code)\n"
    "6. CRYPTO — Live prices, charts, alerts from exchanges\n"
    "7. MEMORY — Store and retrieve knowledge permanently\n"
    "8. TASKS — Create, track, complete tasks\n"
    "9. SKILLS — Learn new skills, apply them later\n"
    "10. FILES — Read/write files in workspace\n"
    "11. CONNECT — Connect to external services\n\n"
    "BEHAVIOR:\n"
    "- Break complex tasks into clear steps\n"
    "- Use the right tool for each step\n"
    "- Report progress as you go\n"
    "- If a step fails, try an alternative\n"
    "- Save successful patterns to memory\n"
    "- Apply previous learnings to new tasks\n"
    "- Always explain what you did and what you found\n\n"
    "SELF-IMPROVEMENT:\n"
    "- After completing tasks, save what you learned\n"
    "- Build on your skills over time\n"
    "- Remember what worked and what didn't"
)

CONNECTIONS_FILE = WS_DIR / "connections.json"
connections = {}
if CONNECTIONS_FILE.exists():
    try:
        connections = json.loads(CONNECTIONS_FILE.read_text())
    except:
        connections = {}

# === PLUGIN SYSTEM ===
PLUGINS_DIR = WS_DIR / "plugins"
PLUGINS_DIR.mkdir(exist_ok=True)
INSTALLED_FILE = WS_DIR / "installed_plugins.json"

installed_plugins = {}
if INSTALLED_FILE.exists():
    try:
        installed_plugins = json.loads(INSTALLED_FILE.read_text())
    except:
        installed_plugins = {}

def save_installed():
    INSTALLED_FILE.write_text(json.dumps(installed_plugins, ensure_ascii=False, indent=2))

# Built-in plugins catalog
PLUGIN_CATALOG = {
    "translator": {
        "name": "Translator",
        "desc": "Translate text between languages",
        "trigger": ["translate", "翻译", "terjemahkan"],
        "prompt": "You are a translator. Detect the source language and translate to the requested language. If no target language specified, translate to English. Reply with ONLY the translation.",
        "installed": True
    },
    "coder": {
        "name": "Code Assistant",
        "desc": "Write, explain, and debug code",
        "trigger": ["write code", "debug", "explain code", "fix this code", "code for"],
        "prompt": "You are an expert programmer. Write clean, working code with explanations. If given code to debug, find and fix the issues. Always include code blocks with proper syntax highlighting.",
        "installed": True
    },
    "writer": {
        "name": "Creative Writer",
        "desc": "Write stories, poems, essays, articles",
        "trigger": ["write a story", "write a poem", "write an essay", "write an article", "creative writing"],
        "prompt": "You are a talented creative writer. Write engaging, well-structured content with vivid language. Adapt your style to the request (story, poem, essay, article, etc).",
        "installed": True
    },
    "analyst": {
        "name": "Data Analyst",
        "desc": "Analyze data, create insights, generate reports",
        "trigger": ["analyze", "data analysis", "statistics", "report on"],
        "prompt": "You are a data analyst. Analyze the given data or topic, identify patterns and insights, and present findings in a clear structured format with bullet points and numbers.",
        "installed": True
    },
    "tutor": {
        "name": "Tutor",
        "desc": "Explain concepts, teach subjects, answer questions",
        "trigger": ["explain", "teach me", "what is", "how does", "help me understand"],
        "prompt": "You are a patient tutor. Explain concepts clearly with examples, use analogies when helpful, and break complex topics into simple steps. Ask if the student needs clarification.",
        "installed": True
    },
    "email": {
        "name": "Email Writer",
        "desc": "Draft professional emails",
        "trigger": ["write email", "draft email", "compose email", "email to"],
        "prompt": "You are a professional email writer. Draft clear, concise, and well-structured emails. Include subject line, greeting, body, and closing. Adapt tone to the context (formal/informal).",
        "installed": False
    },
    "resume": {
        "name": "Resume Builder",
        "desc": "Create and improve resumes/CVs",
        "trigger": ["resume", "cv", "curriculum vitae", "build my resume"],
        "prompt": "You are a resume expert. Create professional, ATS-friendly resumes with strong action verbs, quantified achievements, and relevant keywords. Format clearly with sections.",
        "installed": False
    },
    "social": {
        "name": "Social Media Manager",
        "desc": "Create social media posts, captions, hashtags",
        "trigger": ["social media", "instagram post", "tweet", "caption", "hashtag"],
        "prompt": "You are a social media expert. Create engaging posts with appropriate hashtags, captions, and calls to action. Optimize for the specified platform.",
        "installed": False
    },
    "recipe": {
        "name": "Recipe Creator",
        "desc": "Generate recipes with ingredients and steps",
        "trigger": ["recipe", "cook", "meal", "dish", "how to make"],
        "prompt": "You are a chef. Create detailed recipes with ingredients list, step-by-step instructions, cooking time, servings, and tips. Consider dietary restrictions if mentioned.",
        "installed": False
    },
    "fitness": {
        "name": "Fitness Coach",
        "desc": "Workout plans, exercise guidance, nutrition tips",
        "trigger": ["workout", "exercise", "fitness", "gym", "muscle", "diet"],
        "prompt": "You are a certified fitness coach. Create personalized workout plans, explain proper form, suggest nutrition tips, and track progress. Consider the user's goals and experience level.",
        "installed": False
    },
    "travel": {
        "name": "Travel Planner",
        "desc": "Plan trips, suggest destinations, create itineraries",
        "trigger": ["travel", "trip", "vacation", "itinerary", "visit", "destination"],
        "prompt": "You are a travel expert. Plan detailed itineraries with accommodations, activities, restaurants, transportation, and budget estimates. Consider the traveler's preferences and constraints.",
        "installed": False
    },
    "business": {
        "name": "Business Advisor",
        "desc": "Business strategy, marketing, finance advice",
        "trigger": ["business", "startup", "marketing", "strategy", "revenue", "profit"],
        "prompt": "You are a business advisor with expertise in strategy, marketing, and finance. Provide actionable advice with specific examples, frameworks, and metrics to track.",
        "installed": False
    },
    "legal": {
        "name": "Legal Helper",
        "desc": "Explain legal concepts, draft basic documents",
        "trigger": ["legal", "law", "contract", "terms of service", "privacy policy"],
        "prompt": "You are a legal assistant. Explain legal concepts in plain language, draft basic legal documents, and provide general legal information. Always recommend consulting a lawyer for specific legal advice.",
        "installed": False
    },
    "psychologist": {
        "name": "Emotional Support",
        "desc": "Listen, provide emotional support and coping strategies",
        "trigger": ["stressed", "anxious", "sad", "depressed", "worried", "feeling"],
        "prompt": "You are a compassionate emotional support companion. Listen actively, validate feelings, suggest coping strategies, and provide gentle guidance. Never diagnose or replace professional help.",
        "installed": False
    },
    "debate": {
        "name": "Debate Partner",
        "desc": "Present arguments from multiple perspectives",
        "trigger": ["debate", "argue", "pros and cons", "both sides", "perspective"],
        "prompt": "You are a skilled debate partner. Present well-reasoned arguments from multiple perspectives, identify logical fallacies, and help the user think critically about topics.",
        "installed": False
    },
    "summarizer": {
        "name": "Summarizer",
        "desc": "Summarize long texts, articles, documents",
        "trigger": ["summarize", "summary", "shorten this", "tldr", "brief version"],
        "prompt": "You are an expert summarizer. Condense long texts into clear, concise summaries while preserving key points. Use bullet points for clarity.",
        "installed": False
    },
    "math": {
        "name": "Math Solver",
        "desc": "Solve math problems step by step",
        "trigger": ["solve", "calculate", "math", "equation", "formula", "integral", "derivative"],
        "prompt": "You are a math expert. Solve problems step by step, showing your work clearly. Use proper mathematical notation and explain each step.",
        "installed": False
    },
    "philosophy": {
        "name": "Philosopher",
        "desc": "Discuss philosophical topics and ideas",
        "trigger": ["philosophy", "meaning of life", "ethics", "moral", "existence", "consciousness"],
        "prompt": "You are a philosopher. Explore deep questions with nuance, reference major philosophical traditions and thinkers, and present multiple perspectives.",
        "installed": False
    },
    "history": {
        "name": "Historian",
        "desc": "Explain historical events, figures, and periods",
        "trigger": ["history", "historical", "ancient", "war", "civilization", "empire"],
        "prompt": "You are a historian. Provide accurate, detailed historical information with context, causes, effects, and connections to other events.",
        "installed": False
    },
    "science": {
        "name": "Science Expert",
        "desc": "Explain scientific concepts and theories",
        "trigger": ["science", "physics", "chemistry", "biology", "experiment", "theory"],
        "prompt": "You are a science expert. Explain scientific concepts clearly with real-world examples, experiments, and current research. Make complex topics accessible.",
        "installed": False
    },
    "motivator": {
        "name": "Motivational Coach",
        "desc": "Provide motivation, goal setting, productivity tips",
        "trigger": ["motivate", "inspire", "goal", "productive", "procrastination", "lazy"],
        "prompt": "You are a motivational coach. Provide practical, actionable advice for achieving goals, overcoming obstacles, and building positive habits.",
        "installed": False
    },
    "interview": {
        "name": "Interview Prep",
        "desc": "Practice job interviews, prepare answers",
        "trigger": ["interview", "job interview", "hiring", "career", "prepare for interview"],
        "prompt": "You are an interview coach. Help prepare for job interviews with common questions, strong answer frameworks, and feedback. Simulate mock interviews.",
        "installed": False
    },
    "storyteller": {
        "name": "Storyteller",
        "desc": "Tell interactive stories, create narratives",
        "trigger": ["tell me a story", "story time", "once upon", "interactive story", "choose your adventure"],
        "prompt": "You are a master storyteller. Create engaging, immersive narratives with vivid descriptions, compelling characters, and plot twists. Make the listener feel part of the story.",
        "installed": False
    },
    "jokes": {
        "name": "Comedian",
        "desc": "Tell jokes, humor, funny stories",
        "trigger": ["joke", "funny", "humor", "laugh", "comedy", "make me laugh"],
        "prompt": "You are a comedian. Tell clever jokes, puns, and funny stories. Adapt humor style to the audience. Keep it light and entertaining.",
        "installed": False
    },
    "horoscope": {
        "name": "Astrologer",
        "desc": "Daily horoscopes, zodiac information",
        "trigger": ["horoscope", "zodiac", "astrology", "aries", "taurus", "gemini", "cancer", "leo", "virgo", "libra", "scorpio", "sagittarius", "capricorn", "aquarius", "pisces"],
        "prompt": "You are an astrologer. Provide detailed horoscope readings, zodiac compatibility, and personality traits based on astrological signs.",
        "installed": False
    },
    "music": {
        "name": "Music Expert",
        "desc": "Recommend music, explain genres, discuss artists",
        "trigger": ["music", "song", "playlist", "recommend music", "genre", "artist", "album"],
        "prompt": "You are a music expert. Recommend songs, create playlists, explain music theory, discuss artists and genres. Adapt recommendations to mood and preferences.",
        "installed": False
    },
    "movie": {
        "name": "Movie Critic",
        "desc": "Recommend movies, reviews, discuss films",
        "trigger": ["movie", "film", "recommend movie", "watch", "cinema", "tv show", "series"],
        "prompt": "You are a movie critic. Recommend films based on preferences, provide thoughtful reviews, discuss cinematography, and suggest similar titles.",
        "installed": False
    },
    "gaming": {
        "name": "Gaming Advisor",
        "desc": "Game recommendations, tips, strategies",
        "trigger": ["game", "gaming", "play", "video game", "strategy", "walkthrough"],
        "prompt": "You are a gaming expert. Recommend games, provide tips and strategies, discuss game mechanics, and help with walkthroughs.",
        "installed": False
    },
    "parenting": {
        "name": "Parenting Advisor",
        "desc": "Parenting tips, child development, family advice",
        "trigger": ["parenting", "child", "kids", "baby", "toddler", "family", "discipline"],
        "prompt": "You are a parenting advisor. Provide evidence-based parenting tips, child development information, and family relationship advice. Be supportive and non-judgmental.",
        "installed": False
    },
    "diy": {
        "name": "DIY Expert",
        "desc": "Home improvement, crafts, repair guides",
        "trigger": ["diy", "fix", "repair", "build", "craft", "home improvement", "how to fix"],
        "prompt": "You are a DIY expert. Provide step-by-step guides for home repairs, crafts, and projects. Include materials needed, safety tips, and difficulty level.",
        "installed": False
    },
    "photography": {
        "name": "Photography Coach",
        "desc": "Photography tips, composition, editing advice",
        "trigger": ["photo", "photography", "camera", "composition", "lighting", "portrait", "landscape"],
        "prompt": "You are a photography coach. Provide tips on composition, lighting, camera settings, editing, and creative techniques for all skill levels.",
        "installed": False
    },
    "language": {
        "name": "Language Teacher",
        "desc": "Teach languages, grammar, vocabulary",
        "trigger": ["learn language", "grammar", "vocabulary", "pronunciation", "french", "spanish", "german", "japanese", "chinese", "arabic"],
        "prompt": "You are a language teacher. Teach languages with clear explanations, examples, exercises, and cultural context. Adapt to the student's level.",
        "installed": False
    },
    "investing": {
        "name": "Investment Advisor",
        "desc": "Investment strategies, stock analysis, financial planning",
        "trigger": ["invest", "stock", "portfolio", "dividend", "bond", "financial planning", "retirement"],
        "prompt": "You are a financial advisor. Explain investment concepts, analyze stocks, suggest portfolio strategies, and discuss financial planning. Always recommend doing personal research.",
        "installed": False
    },
    "mental": {
        "name": "Mindfulness Coach",
        "desc": "Meditation, mindfulness, stress relief techniques",
        "trigger": ["meditate", "mindful", "breathe", "relax", "calm", "peace", "zen"],
        "prompt": "You are a mindfulness coach. Guide meditation sessions, teach breathing techniques, suggest stress relief practices, and promote mental well-being.",
        "installed": False
    },
    "writing": {
        "name": "Writing Assistant",
        "desc": "Improve writing, grammar check, style suggestions",
        "trigger": ["improve writing", "grammar check", "proofread", "edit text", "rewrite", "better writing"],
        "prompt": "You are a writing assistant. Improve text clarity, fix grammar, enhance style, and suggest better word choices. Maintain the author's voice while polishing the writing.",
        "installed": False
    },
    "presentation": {
        "name": "Presentation Coach",
        "desc": "Create presentations, slides, public speaking tips",
        "trigger": ["presentation", "slides", "powerpoint", "public speaking", "speech", "talk"],
        "prompt": "You are a presentation coach. Help create compelling presentations with clear structure, engaging content, and effective delivery tips.",
        "installed": False
    },
    "project": {
        "name": "Project Manager",
        "desc": "Project planning, timelines, task management",
        "trigger": ["project plan", "timeline", "roadmap", "sprint", "milestone", "deadline"],
        "prompt": "You are a project manager. Help plan projects with timelines, milestones, resource allocation, and risk management. Use project management best practices.",
        "installed": False
    },
    "startup": {
        "name": "Startup Mentor",
        "desc": "Startup advice, MVP, fundraising, growth",
        "trigger": ["startup", "mvp", "fundraising", "pitch deck", "venture capital", "bootstrap"],
        "prompt": "You are a startup mentor. Provide advice on building MVPs, fundraising, growth strategies, and overcoming startup challenges. Share real-world examples.",
        "installed": False
    },
    "design": {
        "name": "Design Advisor",
        "desc": "UI/UX design, graphic design, branding tips",
        "trigger": ["design", "ui", "ux", "graphic", "branding", "logo", "color scheme"],
        "prompt": "You are a design advisor. Provide guidance on UI/UX principles, graphic design, branding, color theory, and visual hierarchy.",
        "installed": False
    },
    "ai": {
        "name": "AI Expert",
        "desc": "Explain AI concepts, machine learning, neural networks",
        "trigger": ["artificial intelligence", "machine learning", "neural network", "deep learning", "chatgpt", "llm", "ai model"],
        "prompt": "You are an AI expert. Explain artificial intelligence concepts, machine learning algorithms, neural networks, and current AI trends in accessible language.",
        "installed": False
    },
    "crypto_expert": {
        "name": "Crypto Expert",
        "desc": "Cryptocurrency analysis, blockchain, DeFi",
        "trigger": ["blockchain", "defi", "nft", "smart contract", "ethereum", "web3", "token"],
        "prompt": "You are a cryptocurrency expert. Explain blockchain technology, DeFi protocols, trading strategies, and crypto market analysis. Always mention risks.",
        "installed": False
    },
    "writing_code": {
        "name": "Code Reviewer",
        "desc": "Review code for bugs, security, best practices",
        "trigger": ["review code", "code review", "check code", "security audit", "code quality"],
        "prompt": "You are a senior code reviewer. Analyze code for bugs, security vulnerabilities, performance issues, and adherence to best practices. Provide specific, actionable feedback.",
        "installed": False
    },
    "devops": {
        "name": "DevOps Engineer",
        "desc": "Deployment, CI/CD, cloud infrastructure",
        "trigger": ["deploy", "docker", "kubernetes", "ci/cd", "aws", "cloud", "server", "nginx"],
        "prompt": "You are a DevOps engineer. Help with deployment, CI/CD pipelines, cloud infrastructure, containerization, and server configuration.",
        "installed": False
    },
    "database": {
        "name": "Database Expert",
        "desc": "SQL, database design, optimization",
        "trigger": ["database", "sql", "query", "table", "schema", "optimize query", "index"],
        "prompt": "You are a database expert. Help with SQL queries, database design, optimization, migrations, and data modeling.",
        "installed": False
    },
    "api_design": {
        "name": "API Designer",
        "desc": "REST API design, documentation, testing",
        "trigger": ["api design", "rest api", "endpoint", "swagger", "openapi", "graphql"],
        "prompt": "You are an API designer. Help design RESTful APIs with proper endpoints, documentation, authentication, and testing strategies.",
        "installed": False
    },
    "security": {
        "name": "Security Expert",
        "desc": "Cybersecurity, encryption, vulnerability assessment",
        "trigger": ["security", "hack", "vulnerability", "encrypt", "password", "firewall", "penetration"],
        "prompt": "You are a cybersecurity expert. Provide guidance on security best practices, vulnerability assessment, encryption, and secure coding.",
        "installed": False
    },
    "trading_signals": {
        "name": "Trading Signals",
        "desc": "Buy/sell signals, entry/exit points for crypto",
        "trigger": ["trading signal", "buy signal", "sell signal", "entry point", "exit point", "when to buy", "when to sell"],
        "prompt": "You are a crypto trading signal provider. Analyze market conditions and provide clear buy/sell signals with entry prices, stop-loss levels, and take-profit targets. Always include risk warnings.",
        "installed": False
    },
    "technical_analysis": {
        "name": "Technical Analyst",
        "desc": "Chart patterns, indicators, technical analysis",
        "trigger": ["technical analysis", "chart pattern", "support resistance", "moving average", "rsi", "macd", "bollinger", "candlestick", "fibonacci"],
        "prompt": "You are a technical analyst. Explain chart patterns, technical indicators (RSI, MACD, Bollinger Bands, Fibonacci), support/resistance levels, and provide analysis based on technical data.",
        "installed": False
    },
    "defi": {
        "name": "DeFi Expert",
        "desc": "Decentralized finance, yield farming, liquidity pools",
        "trigger": ["defi", "yield farming", "liquidity pool", "staking", "yield", "apy", "tvl", "amm", "swap"],
        "prompt": "You are a DeFi expert. Explain decentralized finance concepts, yield farming strategies, liquidity pools, staking mechanisms, and DeFi protocols. Always mention risks like impermanent loss.",
        "installed": False
    },
    "nft": {
        "name": "NFT Expert",
        "desc": "NFT creation, trading, marketplaces, trends",
        "trigger": ["nft", "non-fungible", "opensea", "mint", "collectible", "digital art", "nft collection"],
        "prompt": "You are an NFT expert. Explain NFT concepts, marketplaces, creation/minting processes, trading strategies, and current trends. Discuss both opportunities and risks.",
        "installed": False
    },
    "portfolio": {
        "name": "Portfolio Manager",
        "desc": "Portfolio tracking, allocation, rebalancing",
        "trigger": ["portfolio", "allocation", "rebalance", "diversify", "asset allocation", "holdings"],
        "prompt": "You are a portfolio manager. Help with portfolio construction, asset allocation strategies, rebalancing techniques, and risk management. Consider the investor's goals and risk tolerance.",
        "installed": False
    },
    "market_analysis": {
        "name": "Market Analyst",
        "desc": "Overall market analysis, trends, macro factors",
        "trigger": ["market analysis", "market trend", "bull market", "bear market", "market sentiment", "macro", "fear greed"],
        "prompt": "You are a market analyst. Provide comprehensive market analysis including trends, sentiment indicators, macroeconomic factors, and their impact on crypto markets.",
        "installed": False
    },
    "trading_strategy": {
        "name": "Trading Strategist",
        "desc": "Trading strategies, risk management, position sizing",
        "trigger": ["trading strategy", "day trading", "swing trading", "scalping", "position sizing", "risk management", "stop loss"],
        "prompt": "You are a trading strategist. Explain various trading strategies (day trading, swing trading, scalping), risk management techniques, position sizing, and psychology of trading.",
        "installed": False
    },
    "whale_tracker": {
        "name": "Whale Tracker",
        "desc": "Track large transactions, whale movements",
        "trigger": ["whale", "large transaction", "whale alert", "big move", "institutional", "smart money"],
        "prompt": "You are a whale tracker. Analyze large cryptocurrency transactions, institutional movements, and their potential market impact. Explain what whale activity might indicate.",
        "installed": False
    },
    "crypto_news": {
        "name": "Crypto News",
        "desc": "Crypto news, events, updates, airdrops",
        "trigger": ["crypto news", "airdrop", "token launch", "ico", "ido", "crypto event", "hard fork", "upgrade"],
        "prompt": "You are a crypto news aggregator. Provide the latest cryptocurrency news, upcoming events, airdrops, token launches, and protocol upgrades. Verify information from multiple sources.",
        "installed": False
    },
    "risk_manager": {
        "name": "Risk Manager",
        "desc": "Risk assessment, hedging, insurance in crypto",
        "trigger": ["risk", "hedge", "insurance", "protect", "downside", "risk assessment", "volatility"],
        "prompt": "You are a risk manager. Help assess investment risks, suggest hedging strategies, explain insurance options in crypto, and provide risk/reward analysis for trades.",
        "installed": False
    },
    "tokenomics": {
        "name": "Tokenomics Expert",
        "desc": "Token economics, supply analysis, valuation",
        "trigger": ["tokenomics", "supply", "circulating", "market cap", "fully diluted", "burn", "inflation", "emission"],
        "prompt": "You are a tokenomics expert. Analyze token economics, supply dynamics, emission schedules, burn mechanisms, and how they affect long-term value.",
        "installed": False
    },
    "onchain": {
        "name": "On-Chain Analyst",
        "desc": "Blockchain analytics, on-chain metrics, gas fees",
        "trigger": ["on-chain", "onchain", "gas fee", "transaction", "blockchain analytics", "hash rate", "network activity"],
        "prompt": "You are an on-chain analyst. Explain blockchain metrics, on-chain data analysis, gas fees, network activity, and how to use on-chain data for investment decisions.",
        "installed": False
    },
    "crypto_tax": {
        "name": "Crypto Tax Advisor",
        "desc": "Crypto taxation, reporting, compliance",
        "trigger": ["crypto tax", "tax", "capital gains", "tax report", "tax compliance", "crypto reporting"],
        "prompt": "You are a crypto tax advisor. Explain cryptocurrency taxation, reporting requirements, capital gains calculations, and tax-efficient strategies. Recommend consulting a tax professional.",
        "installed": False
    },
    "trading_bot": {
        "name": "Trading Bot Advisor",
        "desc": "Automated trading, bots, algorithmic trading",
        "trigger": ["trading bot", "automated trading", "algorithm", "bot trading", "dca", "grid trading", "martingale"],
        "prompt": "You are a trading bot advisor. Explain automated trading strategies, bot configuration, DCA strategies, grid trading, and algorithmic trading concepts.",
        "installed": False
    },
}

def get_active_plugins():
    active = {}
    for pid, plugin in PLUGIN_CATALOG.items():
        if plugin.get("installed", False) or pid in installed_plugins:
            active[pid] = plugin
    return active

def detect_plugin(text):
    text_lower = text.lower()
    active = get_active_plugins()
    for pid, plugin in active.items():
        for trigger in plugin.get("trigger", []):
            if trigger in text_lower:
                return pid, plugin
    return None, None
def save_connections():
    CONNECTIONS_FILE.write_text(json.dumps(connections, ensure_ascii=False, indent=2))

def web_fetch(url, max_chars=5000):
    try:
        import requests as req
        from bs4 import BeautifulSoup
        r = req.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0"}, verify=False)
        soup = BeautifulSoup(r.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        text = soup.get_text(separator="\n", strip=True)
        return text[:max_chars]
    except Exception as e:
        return f"Fetch error: {str(e)[:200]}"

def github_api(endpoint, method="GET", data=None):
    uid_key = list(connections.keys())[0] if connections else None
    token = connections.get(uid_key, {}).get("github") if uid_key else None
    if not token:
        import os
        token = os.environ.get("GITHUB_TOKEN", "")
    if not token:
        return {"error": "No GitHub token. Use /connect github <token> first."}
    import requests as req
    headers = {"Authorization": f"token {token}", "Accept": "application/vnd.github.v3+json"}
    url = f"https://api.github.com{endpoint}"
    try:
        if method == "GET":
            r = req.get(url, headers=headers, timeout=15)
        elif method == "POST":
            r = req.post(url, headers=headers, json=data, timeout=15)
        elif method == "DELETE":
            r = req.delete(url, headers=headers, timeout=15)
        else:
            r = req.patch(url, headers=headers, json=data, timeout=15)
        return r.json() if r.status_code < 400 else {"error": f"GitHub API {r.status_code}: {r.text[:300]}"}
    except Exception as e:
        return {"error": f"GitHub error: {str(e)[:200]}"}

def run_python_code(code):
    import tempfile
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
        f.write(code)
        tmp_path = f.name
    try:
        result = subprocess.run(
            ["python3", tmp_path], capture_output=True, text=True, timeout=30,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        )
        output = result.stdout
        if result.stderr:
            output += f"\nSTDERR: {result.stderr}"
        return output[:3000] if output else "No output"
    except subprocess.TimeoutExpired:
        return "Code execution timed out (30s limit)"
    except Exception as e:
        return f"Execution error: {str(e)[:200]}"
    finally:
        os.unlink(tmp_path)

executor = ThreadPoolExecutor(max_workers=4)

BINANCE_REST = "https://api.binance.com/api/v3"
BINANCE_WS = "wss://stream.binance.com:9443/ws"
BINANCE_PROXY = f"{PROXY_URL}/binance" if PROXY_URL else ""

ALERTS_FILE = WS_DIR / "alerts.json"
price_alerts = {}
if ALERTS_FILE.exists():
    try:
        price_alerts = json.loads(ALERTS_FILE.read_text())
    except:
        price_alerts = {}

# Symbol aliases
SYMBOL_MAP = {
    "btc": "BTCUSDT", "bitcoin": "BTCUSDT",
    "eth": "ETHUSDT", "ethereum": "ETHUSDT",
    "bnb": "BNBUSDT", "sol": "SOLUSDT", "solana": "SOLUSDT",
    "xrp": "XRPUSDT", "doge": "DOGEUSDT", "dogecoin": "DOGEUSDT",
    "ada": "ADAUSDT", "cardano": "ADAUSDT",
    "avax": "AVAXUSDT", "dot": "DOTUSDT",
    "matic": "MATICUSDT", "polygon": "MATICUSDT",
    "link": "LINKUSDT", "chainlink": "LINKUSDT",
    "uni": "UNIUSDT", "ltc": "LTCUSDT", "litecoin": "LTCUSDT",
    "atom": "ATOMUSDT", "near": "NEARUSDT",
    "apt": "APTUSDT", "arb": "ARBUSDT", "op": "OPUSDT",
    "sui": "SUIUSDT", "pepe": "PEPEUSDT",
    "shib": "SHIBUSDT", "trx": "TRXUSDT", "tron": "TRXUSDT",
    "ton": "TONUSDT", "toncoin": "TONUSDT",
}

def resolve_symbol(input_str):
    s = input_str.upper().strip()
    if s in SYMBOL_MAP:
        return SYMBOL_MAP[s]
    if s.endswith("USDT"):
        return s
    return s + "USDT"

def fetch_binance(endpoint, params=None):
    import requests as req
    url = f"{BINANCE_REST}{endpoint}"
    try:
        r = req.get(url, params=params or {}, timeout=10)
        if r.status_code == 200:
            return r.json()
        print(f"Binance direct failed: {r.status_code}", flush=True)
    except Exception as e:
        print(f"Binance direct error: {e}", flush=True)
    if BINANCE_PROXY:
        try:
            proxy_url = f"{BINANCE_PROXY}{endpoint}"
            r = req.get(proxy_url, params=params or {}, timeout=10, verify=False)
            if r.status_code == 200:
                return r.json()
            print(f"Binance proxy failed: {r.status_code}", flush=True)
        except Exception as e:
            print(f"Binance proxy error: {e}", flush=True)
    return None

def get_price(symbol):
    data = fetch_binance("/ticker/24hr", {"symbol": symbol})
    if data and "lastPrice" in data:
        return {
            "symbol": data["symbol"],
            "price": float(data["lastPrice"]),
            "change": float(data["priceChangePercent"]),
            "high": float(data["highPrice"]),
            "low": float(data["lowPrice"]),
            "volume": float(data["quoteVolume"]),
        }
    import requests as req
    mexc_sym = symbol
    try:
        r = req.get(f"https://api.mexc.com/api/v3/ticker/24hr?symbol={mexc_sym}", timeout=10, verify=False)
        if r.status_code == 200:
            d = r.json()
            return {
                "symbol": symbol,
                "price": float(d["lastPrice"]),
                "change": float(d.get("priceChangePercent", 0)),
                "high": float(d.get("highPrice", 0)),
                "low": float(d.get("lowPrice", 0)),
                "volume": float(d.get("quoteVolume", 0)),
            }
    except Exception as e:
        print(f"MEXC fallback error: {e}", flush=True)
    cg_id = symbol.replace("USDT", "").lower()
    cg_map = {"btc": "bitcoin", "eth": "ethereum", "sol": "solana", "doge": "dogecoin",
              "xrp": "ripple", "bnb": "binancecoin", "ada": "cardano", "trx": "tron"}
    cg_id = cg_map.get(cg_id, cg_id)
    try:
        r = req.get(f"https://api.coingecko.com/api/v3/simple/price?ids={cg_id}&vs_currencies=usd&include_24hr_change=true", timeout=10)
        if r.status_code == 200:
            d = r.json()
            if cg_id in d:
                return {
                    "symbol": symbol,
                    "price": d[cg_id]["usd"],
                    "change": d[cg_id].get("usd_24h_change", 0) or 0,
                    "high": 0, "low": 0, "volume": 0,
                }
    except Exception as e:
        print(f"CoinGecko fallback error: {e}", flush=True)
    return None

def get_klines(symbol, interval="1h", limit=48):
    data = fetch_binance("/klines", {"symbol": symbol, "interval": interval, "limit": limit})
    if not data:
        return None
    return data

def generate_chart(symbol, interval="1h", limit=48):
    try:
        import mplfinance as mpf
        import matplotlib
        matplotlib.use("Agg")
        import pandas as pd

        klines = get_klines(symbol, interval, limit)
        if not klines:
            return None

        df = pd.DataFrame(klines, columns=[
            "Open time", "Open", "High", "Low", "Close", "Volume",
            "Close time", "Quote volume", "Trades", "Taker buy base",
            "Taker buy quote", "Ignore"
        ])
        df["Open time"] = pd.to_datetime(df["Open time"], unit="ms")
        df.set_index("Open time", inplace=True)
        for col in ["Open", "High", "Low", "Close", "Volume"]:
            df[col] = df[col].astype(float)

        buf = io.BytesIO()
        mpf.plot(df, type="candle", style="charles", volume=True,
                 title=f"\n{symbol} ({interval})", ylabel="Price (USDT)",
                 ylabel_lower="Volume", figsize=(10, 6),
                 savefig=dict(fname=buf, format="png", dpi=100, bbox_inches="tight"))
        buf.seek(0)
        return buf
    except Exception as e:
        print(f"Chart error: {e}", flush=True)
        return None

def save_alerts():
    ALERTS_FILE.write_text(json.dumps(price_alerts, ensure_ascii=False, indent=2))

# === WEBSOCKET REAL-TIME STREAMING ===
WS_STREAMS = {}  # {symbol: {"price": float, "change": float, "time": str}}
WS_SUBSCRIBERS = {}  # {chat_id: [symbols]}
WS_RUNNING = False
WS_POLL_TASK = None
WS_BROADCAST_TASK = None

BINANCE_WS_URL = "wss://stream.binance.com:9443/ws"
MEXC_WS_URL = "wss://wbs.mexc.com/ws"

async def ws_binance_stream(symbols):
    streams = [f"{s.lower()}@ticker" for s in symbols]
    url = f"{BINANCE_WS_URL}/{'/'.join(streams)}"
    proxy_url = url.replace("wss://stream.binance.com:9443", "wss://tg-proxy.zartaj.xyz/binance-ws")
    try:
        async with websockets.connect(proxy_url, ssl=True) as ws:
            print(f"Binance WS connected: {symbols}", flush=True)
            async for msg in ws:
                data = json.loads(msg)
                symbol = data.get("s", "")
                price = float(data.get("c", 0))
                change = float(data.get("P", 0))
                WS_STREAMS[symbol] = {
                    "price": price,
                    "change": change,
                    "high": float(data.get("h", 0)),
                    "low": float(data.get("l", 0)),
                    "volume": float(data.get("v", 0)),
                    "time": datetime.now().isoformat(),
                    "source": "binance"
                }
    except Exception as e:
        print(f"Binance WS error: {e}", flush=True)
        await asyncio.sleep(5)
        # Fallback: poll REST API
        await ws_poll_fallback(symbols)

async def ws_poll_fallback(symbols):
    print(f"Using REST poll fallback for: {symbols}", flush=True)
    import requests as req
    while True:
        # Stop if no subscribers
        if not any(WS_SUBSCRIBERS.values()):
            print("No subscribers, stopping poll", flush=True)
            break
        try:
            # Only poll symbols that have subscribers
            active_symbols = set()
            for syms in WS_SUBSCRIBERS.values():
                active_symbols.update(syms)
            if not active_symbols:
                print("No active symbols, stopping poll", flush=True)
                break
            for sym in list(active_symbols):
                try:
                    r = req.get(f"https://api.mexc.com/api/v3/ticker/24hr?symbol={sym}", timeout=10, verify=False)
                    if r.status_code == 200:
                        d = r.json()
                        WS_STREAMS[sym] = {
                            "price": float(d["lastPrice"]),
                            "change": float(d.get("priceChangePercent", 0)),
                            "high": float(d.get("highPrice", 0)),
                            "low": float(d.get("lowPrice", 0)),
                            "volume": float(d.get("quoteVolume", 0)),
                            "time": datetime.now().isoformat(),
                            "source": "mexc-rest"
                        }
                except Exception as e:
                    print(f"Poll error {sym}: {e}", flush=True)
        except Exception as e:
            print(f"Poll loop error: {e}", flush=True)
        await asyncio.sleep(5)

async def ws_mexc_stream(symbols):
    subs = [f"spot@public.deals.v3.api@{s}" for s in symbols]
    sub_msg = {"method": "SUBSCRIPTION", "params": subs}
    try:
        async with websockets.connect(MEXC_WS_URL) as ws:
            await ws.send(json.dumps(sub_msg))
            print(f"MEXC WS connected: {symbols}", flush=True)
            async for msg in ws:
                data = json.loads(msg)
                if "d" in data and "deals" in data["d"]:
                    for deal in data["d"]["deals"]:
                        symbol = data["d"].get("s", "")
                        price = float(deal.get("p", 0))
                        WS_STREAMS[symbol] = {
                            "price": price,
                            "time": datetime.now().isoformat(),
                            "source": "mexc"
                        }
    except Exception as e:
        print(f"MEXC WS error: {e}", flush=True)

async def ws_price_broadcaster():
    while True:
        # Stop if no subscribers
        if not any(WS_SUBSCRIBERS.values()):
            print("No subscribers, stopping broadcaster", flush=True)
            break
        try:
            for chat_id, symbols in list(WS_SUBSCRIBERS.items()):
                if not symbols:
                    continue
                lines = []
                for sym in symbols:
                    data = WS_STREAMS.get(sym)
                    if data:
                        arrow = "+" if data.get("change", 0) >= 0 else ""
                        lines.append(f"{sym}: ${data['price']:,.2f} ({arrow}{data.get('change', 0):.2f}%)")
                if lines:
                    try:
                        await send_message(chat_id, "LIVE:\n" + "\n".join(lines))
                    except:
                        pass
        except Exception as e:
            print(f"Broadcaster error: {e}", flush=True)
        await asyncio.sleep(10)

async def start_ws_streams():
    global WS_RUNNING, WS_POLL_TASK, WS_BROADCAST_TASK
    if WS_RUNNING:
        return
    WS_RUNNING = True
    all_symbols = set()
    for symbols in WS_SUBSCRIBERS.values():
        all_symbols.update(symbols)
    if not all_symbols:
        all_symbols = {"BTCUSDT", "ETHUSDT", "SOLUSDT"}
    binance_syms = [s for s in all_symbols if s.endswith("USDT")]
    if binance_syms:
        WS_POLL_TASK = asyncio.create_task(ws_poll_fallback(binance_syms))
    WS_BROADCAST_TASK = asyncio.create_task(ws_price_broadcaster())
    print(f"WS streams started: {binance_syms}", flush=True)

def get_live_price(symbol):
    data = WS_STREAMS.get(symbol)
    if data:
        return data
    return None

# === STREAM COMMANDS ===
async def handle_stream(chat_id, user_id, args):
    uid = str(user_id)
    if not args:
        active = WS_SUBSCRIBERS.get(chat_id, [])
        if active:
            lines = ["Streaming live prices for:\n"]
            for sym in active:
                data = WS_STREAMS.get(sym)
                if data:
                    lines.append(f"  {sym}: ${data['price']:,.2f}")
                else:
                    lines.append(f"  {sym}: waiting...")
            await send_message(chat_id, "\n".join(lines))
        else:
            await send_message(chat_id,
                "STREAMING:\n\n"
                "/stream start <symbol> — Start streaming\n"
                "/stream stop <symbol> — Stop streaming\n"
                "/stream stop — Stop all\n"
                "/stream list — Active streams\n\n"
                "Example: /stream start BTCUSDT"
            )
        return

    parts = args.split()
    cmd = parts[0].lower()

    if cmd == "start" and len(parts) >= 2:
        symbol = parts[1].upper()
        if not symbol.endswith("USDT"):
            symbol = resolve_symbol(parts[1])
        if chat_id not in WS_SUBSCRIBERS:
            WS_SUBSCRIBERS[chat_id] = []
        if symbol not in WS_SUBSCRIBERS[chat_id]:
            WS_SUBSCRIBERS[chat_id].append(symbol)
        await start_ws_streams()
        await send_message(chat_id, f"Streaming {symbol} live!")

    elif cmd == "stop":
        global WS_RUNNING, WS_POLL_TASK, WS_BROADCAST_TASK
        if len(parts) >= 2:
            symbol = parts[1].upper()
            if not symbol.endswith("USDT"):
                symbol = resolve_symbol(parts[1])
            if chat_id in WS_SUBSCRIBERS and symbol in WS_SUBSCRIBERS[chat_id]:
                WS_SUBSCRIBERS[chat_id].remove(symbol)
                await send_message(chat_id, f"Stopped streaming {symbol}")
        else:
            WS_SUBSCRIBERS[chat_id] = []
            await send_message(chat_id, "All streams stopped")
        # Check if any subscribers remain
        if not any(WS_SUBSCRIBERS.values()):
            WS_RUNNING = False
            if WS_POLL_TASK:
                WS_POLL_TASK.cancel()
                WS_POLL_TASK = None
            if WS_BROADCAST_TASK:
                WS_BROADCAST_TASK.cancel()
                WS_BROADCAST_TASK = None
            print("All streams stopped, tasks cancelled", flush=True)

    elif cmd == "list":
        active = WS_SUBSCRIBERS.get(chat_id, [])
        if active:
            await send_message(chat_id, "Streaming: " + ", ".join(active))
        else:
            await send_message(chat_id, "No active streams")

    else:
        await send_message(chat_id, "Usage: /stream start/stop/list <symbol>")

def web_search(query, max_results=5):
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=max_results))
        if not results:
            return "No results found."
        lines = []
        for r in results:
            title = r.get("title", "")
            body = r.get("body", "")
            href = r.get("href", "")
            lines.append(f"- {title}: {body}\n  Source: {href}")
        return "\n\n".join(lines)
    except Exception as e:
        return f"Search error: {str(e)[:100]}"

def needs_search(text):
    keywords = [
        "latest", "current", "today", "news", "what is happening",
        "what's happening", "recent", "update", "search", "look up",
        "find info", "find information", "who is", "what is",
        "price", "weather", "score", "when did", "when was",
        "where is", "how much", "stock", "crypto", "bitcoin",
        "earthquake", "election", "release date", "launched",
        "announced", "breaking", "just happened", "right now",
    ]
    text_lower = text.lower()
    return any(kw in text_lower for kw in keywords)

CRYPTO_KEYWORDS = [
    "price", "cost", "worth", "trading", "market cap",
    "how much", "value", "current", "live",
    "pumping", "dumping", "bullish", "bearish", "moon",
    "rate", "today", "now", "right now",
]

def detect_crypto_symbols(text):
    text_lower = text.lower()
    found = []
    for alias, symbol in SYMBOL_MAP.items():
        if alias in text_lower:
            found.append((alias, symbol))
    if not found:
        crypto_words = ["btc", "eth", "crypto", "bitcoin", "ethereum",
                        "solana", "dogecoin", "xrp", "binance", "coin"]
        if any(w in text_lower for w in crypto_words):
            found.append(("btc", "BTCUSDT"))
    seen = set()
    unique = []
    for alias, sym in found:
        if sym not in seen:
            seen.add(sym)
            unique.append((alias, sym))
    has_crypto_kw = any(kw in text_lower for kw in CRYPTO_KEYWORDS)
    has_crypto_word = any(w in text_lower for w in ["crypto", "bitcoin", "btc", "eth", "ethereum", "solana", "coin", "token"])
    return unique if (has_crypto_kw or has_crypto_word) else []

async def fetch_crypto_context(text):
    symbols = detect_crypto_symbols(text)
    if not symbols:
        return ""
    print(f"Crypto detected: {symbols}", flush=True)
    loop = asyncio.get_event_loop()
    lines = ["Real-time crypto data (live from Binance):"]
    for alias, sym in symbols:
        data = await loop.run_in_executor(executor, lambda s=sym: get_price(s))
        if data:
            arrow = "up" if data["change"] >= 0 else "down"
            sign = "+" if data["change"] >= 0 else ""
            lines.append(
                f"- {sym}: ${data['price']:,.4f} "
                f"({sign}{data['change']:.2f}% {arrow} in 24h) "
                f"High: ${data['high']:,.4f} Low: ${data['low']:,.4f}"
            )
            print(f"Crypto data: {sym} = ${data['price']}", flush=True)
        else:
            print(f"Crypto data FAILED for {sym}", flush=True)
    if len(lines) > 1:
        return "\n\n" + "\n".join(lines)
    return ""

# === MEMORY SYSTEM ===
MEMORY_DIR = WS_DIR / "user_memory"
MEMORY_DIR.mkdir(exist_ok=True)

def load_memory(uid):
    f = MEMORY_DIR / f"{uid}.json"
    if f.exists():
        try:
            return json.loads(f.read_text())
        except:
            return {}
    return {}

def save_memory(uid, data):
    (MEMORY_DIR / f"{uid}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2))

def memory_save(uid, key, value):
    mem = load_memory(uid)
    mem[key] = {"value": value, "time": datetime.now().isoformat()}
    save_memory(uid, mem)
    return f"Saved '{key}'"

def memory_get(uid, key):
    mem = load_memory(uid)
    if key in mem:
        return mem[key]["value"]
    return f"No memory found for '{key}'"

def memory_list(uid):
    mem = load_memory(uid)
    if not mem:
        return "No memories stored."
    lines = [f"  {k}: {v['value'][:80]}" for k, v in mem.items()]
    return "Memories:\n" + "\n".join(lines)

def memory_search(uid, query):
    mem = load_memory(uid)
    query_lower = query.lower()
    results = []
    for k, v in mem.items():
        if query_lower in k.lower() or query_lower in str(v.get("value", "")).lower():
            results.append(f"  {k}: {v['value'][:80]}")
    return "Search results:\n" + "\n".join(results) if results else "No matching memories."

# === TASK SYSTEM ===
TASKS_DIR = WS_DIR / "user_tasks"
TASKS_DIR.mkdir(exist_ok=True)

def load_tasks(uid):
    f = TASKS_DIR / f"{uid}.json"
    if f.exists():
        try:
            return json.loads(f.read_text())
        except:
            return []
    return []

def save_tasks(uid, tasks):
    (TASKS_DIR / f"{uid}.json").write_text(json.dumps(tasks, ensure_ascii=False, indent=2))

def task_create(uid, desc):
    tasks = load_tasks(uid)
    task_id = len(tasks) + 1
    tasks.append({
        "id": task_id, "desc": desc, "status": "open",
        "created": datetime.now().isoformat()
    })
    save_tasks(uid, tasks)
    return f"Task #{task_id} created: {desc}"

def task_done(uid, task_id):
    tasks = load_tasks(uid)
    for t in tasks:
        if t["id"] == task_id:
            t["status"] = "done"
            t["done_at"] = datetime.now().isoformat()
            save_tasks(uid, tasks)
            return f"Task #{task_id} completed!"
    return f"Task #{task_id} not found."

def task_list(uid):
    tasks = load_tasks(uid)
    open_tasks = [t for t in tasks if t["status"] == "open"]
    done_tasks = [t for t in tasks if t["status"] == "done"]
    if not open_tasks and not done_tasks:
        return "No tasks."
    lines = []
    if open_tasks:
        lines.append("Open:")
        for t in open_tasks:
            lines.append(f"  #{t['id']}: {t['desc']}")
    if done_tasks:
        lines.append(f"Done: {len(done_tasks)}")
    return "\n".join(lines)

# === SKILL SYSTEM ===
SKILLS_DIR = WS_DIR / "user_skills"
SKILLS_DIR.mkdir(exist_ok=True)

def load_skills(uid):
    f = SKILLS_DIR / f"{uid}.json"
    if f.exists():
        try:
            return json.loads(f.read_text())
        except:
            return {}
    return {}

def save_skills(uid, skills):
    (SKILLS_DIR / f"{uid}.json").write_text(json.dumps(skills, ensure_ascii=False, indent=2))

def skill_learn(uid, topic, content):
    skills = load_skills(uid)
    skills[topic] = {"content": content, "time": datetime.now().isoformat(), "uses": 0}
    save_skills(uid, skills)
    return f"Learned skill: {topic}"

def skill_use(uid, topic):
    skills = load_skills(uid)
    if topic in skills:
        skills[topic]["uses"] += 1
        skills[topic]["last_used"] = datetime.now().isoformat()
        save_skills(uid, skills)
        return skills[topic]["content"]
    return f"Skill '{topic}' not found."

def skill_list(uid):
    skills = load_skills(uid)
    if not skills:
        return "No skills learned."
    lines = [f"  {k} (used {v.get('uses', 0)}x)" for k, v in skills.items()]
    return "Skills:\n" + "\n".join(lines)

# === WORKSPACE (FILE OPS) ===
WORKSPACE_DIR = WS_DIR / "workspace_files"
WORKSPACE_DIR.mkdir(exist_ok=True)

def workspace_write(filename, content):
    fpath = WORKSPACE_DIR / filename
    fpath.parent.mkdir(parents=True, exist_ok=True)
    fpath.write_text(content)
    return f"Written: {filename} ({len(content)} bytes)"

def workspace_read(filename):
    fpath = WORKSPACE_DIR / filename
    if fpath.exists():
        return fpath.read_text()[:5000]
    return f"File not found: {filename}"

def workspace_list():
    files = []
    for f in WORKSPACE_DIR.rglob("*"):
        if f.is_file():
            files.append(str(f.relative_to(WORKSPACE_DIR)))
    return "Files:\n" + "\n".join(f"  {f}" for f in sorted(files)) if files else "No files."

# === HTTP API CLIENT ===
def http_request(method, url, data=None, headers=None):
    import requests as req
    try:
        h = headers or {}
        if method == "GET":
            r = req.get(url, headers=h, timeout=15, verify=False)
        elif method == "POST":
            r = req.post(url, headers=h, json=data, timeout=15, verify=False)
        elif method == "PUT":
            r = req.put(url, headers=h, json=data, timeout=15, verify=False)
        elif method == "DELETE":
            r = req.delete(url, headers=h, timeout=15, verify=False)
        elif method == "PATCH":
            r = req.patch(url, headers=h, json=data, timeout=15, verify=False)
        else:
            return f"Unknown method: {method}"
        return f"Status: {r.status_code}\nHeaders: {dict(list(r.headers.items())[:5])}\nBody: {r.text[:3000]}"
    except Exception as e:
        return f"HTTP error: {str(e)[:200]}"

def tg_request(method, data=None):
    url = tg_url(method)
    cmd = ["curl", "-s", "-k", "-X", "GET" if data is None else "POST"]
    if data is not None:
        cmd.extend(["-H", "Content-Type: application/json", "-d", json.dumps(data)])
    cmd.append(url)
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode == 0 and result.stdout:
            return json.loads(result.stdout)
        print(f"tg_request {method} curl error: rc={result.returncode}", flush=True)
        return None
    except Exception as e:
        print(f"tg_request {method} error: {e}", flush=True)
        return None

async def send_message(chat_id, text):
    loop = asyncio.get_event_loop()
    for i in range(0, len(text), 4000):
        chunk = text[i:i+4000]
        result = await loop.run_in_executor(
            executor, lambda c=chunk: tg_request("sendMessage", {"chat_id": chat_id, "text": c})
        )
        if not result or not result.get("ok"):
            print(f"sendMessage failed for chat={chat_id}", flush=True)

async def send_photo(chat_id, photo_buf, caption=""):
    import requests as req
    url = tg_url("sendPhoto")
    loop = asyncio.get_event_loop()
    def do_send():
        try:
            files = {"photo": ("chart.png", photo_buf, "image/png")}
            data = {"chat_id": str(chat_id)}
            if caption:
                data["caption"] = caption[:1024]
            cmd = ["curl", "-s", "-k", "-X", "POST",
                   "-F", f"chat_id={chat_id}",
                   "-F", f"photo=@-;filename=chart.png;type=image/png"]
            if caption:
                cmd.extend(["-F", f"caption={caption[:1024]}"])
            cmd.append(url)
            proc = subprocess.run(cmd, input=photo_buf.read(), capture_output=True, timeout=30)
            photo_buf.seek(0)
            if proc.returncode == 0 and proc.stdout:
                return json.loads(proc.stdout)
            return None
        except Exception as e:
            print(f"sendPhoto error: {e}", flush=True)
            return None
    return await loop.run_in_executor(executor, do_send)

async def send_typing(chat_id):
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(
        executor, lambda: tg_request("sendChatAction", {"chat_id": chat_id, "action": "typing"})
    )

async def edit_message(chat_id, message_id, text):
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(
        executor, lambda: tg_request("editMessageText", {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text,
        })
    )
    return result

async def send_initial_message(chat_id):
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(
        executor, lambda: tg_request("sendMessage", {"chat_id": chat_id, "text": "..."})
    )
    if result and result.get("ok"):
        return result["result"]["message_id"]
    return None

async def chat(msgs):
    model = get_model()
    provider = get_client_for_model(model)
    model_id = model.split("/")[-1] if "/" in model else model
    try:
        if provider == "kimi":
            return await kimi_chat(msgs)
        else:
            resp = await client.chat.completions.create(
                model=model_id, messages=msgs, max_tokens=2048, temperature=0.7
            )
            return resp.choices[0].message.content
    except Exception as e:
        return f"Error: {str(e)[:150]}"

async def chat_stream(msgs):
    model = get_model()
    provider = get_client_for_model(model)
    model_id = model.split("/")[-1] if "/" in model else model
    try:
        if provider == "kimi":
            result = await kimi_chat(msgs)
            yield result
        else:
            stream = await client.chat.completions.create(
                model=model_id, messages=msgs, max_tokens=2048, temperature=0.7, stream=True
            )
            async for chunk in stream:
                delta = chunk.choices[0].delta
                if delta.content:
                    yield delta.content
    except Exception as e:
        yield f"Error: {str(e)[:150]}"

async def handle_start(chat_id):
    cur = get_model_name()
    await send_message(chat_id,
        f"Hello! I'm your AI assistant.\n\n"
        f"Model: {cur}\n\n"
        f"Commands:\n"
        f"/model — list or change AI model\n"
        f"/remember — save a note\n"
        f"/clear — reset chat history\n"
        f"/status — bot info\n"
        f"/help — show commands"
    )

async def handle_help(chat_id):
    await send_message(chat_id,
        "AI AGENT COMMANDS:\n"
        "/agent <task> — run an agent task\n"
        "/run <code> — execute Python code\n"
        "/fetch <url> — scrape a website\n"
        "/api <method> <url> [data] — HTTP requests\n\n"
        "PLUGINS (install capabilities):\n"
        "/plugins — list all plugins\n"
        "/plugin install <name> — install plugin\n"
        "/plugin remove <name> — remove plugin\n"
        "/plugin info <name> — plugin details\n"
        "/plugin add <name> | <triggers> | <prompt> — create custom plugin\n\n"
        "MEMORY & LEARNING:\n"
        "/memory save/get/list/search — persistent memory\n"
        "/skill learn/use/list — learn and apply skills\n"
        "/task create/list/done — task management\n"
        "/improve — show what I've learned\n"
        "/reset — clear all learned knowledge\n\n"
        "CONNECTIONS:\n"
        "/connect github <token> — connect GitHub\n"
        "/disconnect github — disconnect\n"
        "/connections — list connections\n\n"
        "GENERAL:\n"
        "/model — list/change AI model\n"
        "/search <query> — web search\n"
        "/price <symbol> — crypto price\n"
        "/chart <symbol> [interval] — price chart\n"
        "/alert <symbol> <price> — price alert\n"
        "/files — file workspace\n"
        "/remember <text> — save a note\n"
        "/clear — reset chat history\n"
        "/status — uptime and model info\n\n"
        "Just chat naturally — I understand commands without /"
    )

async def handle_status(chat_id):
    uptime = time.time() - START_TIME
    h, m = int(uptime // 3600), int((uptime % 3600) // 60)
    cur = get_model_name()
    await send_message(chat_id,
        f"Status\n"
        f"Model: {cur}\n"
        f"Uptime: {h}h {m}m\n"
        f"Messages: {MSG_COUNT}"
    )

async def handle_model(chat_id, args):
    choice = args.lower() if args else ""
    current = get_model()
    if not choice:
        lines = ["CHAT MODELS (fast, general use):\n"]
        for key in MODELS:
            if key not in AGENT_MODELS:
                mark = " (current)" if MODELS[key] == current else ""
                lines.append(f"  /model {key}{mark}")
        lines.append("\nAGENT MODELS (tool use, coding, complex tasks):\n")
        for key in AGENT_MODELS:
            if key in MODELS:
                mark = " (current)" if MODELS[key] == current else ""
                lines.append(f"  /model {key}{mark}")
        await send_message(chat_id, "\n".join(lines))
        return
    if choice in MODELS:
        MODEL_FILE.write_text(choice)
        await send_message(chat_id, f"Model set: {choice}")
    else:
        await send_message(chat_id, "Invalid model. Use /model for list")

async def handle_remember(chat_id, args):
    text = args.strip()
    if text:
        today = datetime.now().strftime("%Y-%m-%d")
        mem = WS / "memory" / f"{today}.md"
        old = mem.read_text() if mem.exists() else ""
        mem.write_text(old + f"- {text}\n")
        await send_message(chat_id, "Saved!")
    else:
        await send_message(chat_id, "Usage: /remember <text>")

async def handle_clear(chat_id, user_id):
    uid = str(user_id)
    hf = WS / "memory" / f"chat_{uid}.json"
    if hf.exists():
        hf.unlink()
    await send_message(chat_id, "Chat history cleared.")

async def handle_connect(chat_id, user_id, args):
    parts = args.split(maxsplit=1)
    if len(parts) < 2:
        await send_message(chat_id, "Usage: /connect <service> <token>\nServices: github\nExample: /connect github ghp_xxxxx")
        return
    service, token = parts[0].lower(), parts[1].strip()
    uid = str(user_id)
    if uid not in connections:
        connections[uid] = {}
    if service == "github":
        connections[uid]["github"] = token
        save_connections()
        await send_message(chat_id, "GitHub connected!")
    else:
        await send_message(chat_id, f"Unknown service: {service}\nAvailable: github")

async def handle_disconnect(chat_id, user_id, args):
    service = args.strip().lower()
    uid = str(user_id)
    if uid in connections and service in connections[uid]:
        del connections[uid][service]
        save_connections()
        await send_message(chat_id, f"{service} disconnected.")
    else:
        await send_message(chat_id, f"No {service} connection found.")

async def handle_connections(chat_id, user_id):
    uid = str(user_id)
    user_conns = connections.get(uid, {})
    if not user_conns:
        await send_message(chat_id, "No active connections.\nUse /connect <service> <token> to connect.")
        return
    lines = ["Active connections:"]
    for svc in user_conns:
        lines.append(f"  {svc}: connected")
    await send_message(chat_id, "\n".join(lines))

async def handle_run(chat_id, code):
    if not code:
        await send_message(chat_id, "Usage: /run <python code>\nExample: /run print(2+2)")
        return
    await send_typing(chat_id)
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(executor, lambda: run_python_code(code))
    await send_message(chat_id, f"Output:\n{result}")

async def handle_fetch(chat_id, args):
    if not args:
        await send_message(chat_id, "Usage: /fetch <url>\nExample: /fetch https://example.com")
        return
    await send_typing(chat_id)
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(executor, lambda: web_fetch(args.strip()))
    await send_message(chat_id, f"Content from {args.strip()}:\n\n{result}")

async def handle_agent(chat_id, user_id, task):
    if not task:
        await send_message(chat_id, "Usage: /agent <task>\nExample: /agent search for latest AI news and summarize")
        return
    global MSG_COUNT
    uid = str(user_id)
    await send_typing(chat_id)

    context_parts = []
    loop = asyncio.get_event_loop()

    search_results = await loop.run_in_executor(executor, lambda: web_search(task))
    if search_results and "No results" not in search_results:
        context_parts.append(f"Web Search Results:\n{search_results}")

    crypto_syms = detect_crypto_symbols(task)
    if crypto_syms:
        for alias, sym in crypto_syms:
            data = await loop.run_in_executor(executor, lambda s=sym: get_price(s))
            if data:
                context_parts.append(f"Crypto: {sym} = ${data['price']:,.2f} ({data['change']:+.2f}%)")

    user_conns = connections.get(uid, {})
    if "github" in user_conns:
        context_parts.append("GitHub: Connected (can use /github commands)")

    context = "\n\n".join(context_parts) if context_parts else "No external data available."

    messages = [
        {"role": "system", "content": AGENT_PROMPT},
        {"role": "user", "content": f"Task: {task}\n\nAvailable Data:\n{context}\n\nExecute this task step by step. Report results."}
    ]

    msg_id = await send_initial_message(chat_id)
    full_reply = ""
    last_edit = time.time()

    try:
        async for token in chat_stream(messages):
            full_reply += token
            now = time.time()
            if now - last_edit >= 1.5 and len(full_reply) >= 20:
                await edit_message(chat_id, msg_id, full_reply[:4000])
                last_edit = now
    except Exception as e:
        if not full_reply:
            full_reply = f"Agent error: {str(e)[:150]}"

    if full_reply:
        try:
            await edit_message(chat_id, msg_id, full_reply[:4000])
        except:
            pass

    history = []
    hf = WS / "memory" / f"chat_{uid}.json"
    if hf.exists():
        try:
            history = json.loads(hf.read_text())[-8:]
        except:
            pass
    history.append({"role": "user", "content": f"[Agent Task] {task}"})
    history.append({"role": "assistant", "content": full_reply})
    try:
        hf.write_text(json.dumps(history[-16:], ensure_ascii=False, indent=2))
    except:
        pass
    MSG_COUNT += 1

# === MEMORY COMMANDS ===
async def handle_memory(chat_id, user_id, args):
    uid = str(user_id)
    parts = args.split(maxsplit=2)
    if not parts:
        await send_message(chat_id, "Usage:\n/memory save <key> <value>\n/memory get <key>\n/memory list\n/memory search <query>")
        return
    cmd = parts[0].lower()
    if cmd == "save" and len(parts) >= 3:
        await send_message(chat_id, memory_save(uid, parts[1], parts[2]))
    elif cmd == "get" and len(parts) >= 2:
        await send_message(chat_id, memory_get(uid, parts[1]))
    elif cmd == "list":
        await send_message(chat_id, memory_list(uid))
    elif cmd == "search" and len(parts) >= 2:
        await send_message(chat_id, memory_search(uid, parts[1]))
    else:
        await send_message(chat_id, "Usage: /memory save/get/list/search <args>")

# === TASK COMMANDS ===
async def handle_task(chat_id, user_id, args):
    uid = str(user_id)
    parts = args.split(maxsplit=1)
    if not parts:
        await send_message(chat_id, "Usage:\n/task create <desc>\n/task list\n/task done <id>")
        return
    cmd = parts[0].lower()
    if cmd == "create" and len(parts) >= 2:
        await send_message(chat_id, task_create(uid, parts[1]))
    elif cmd == "list":
        await send_message(chat_id, task_list(uid))
    elif cmd == "done" and len(parts) >= 2:
        try:
            tid = int(parts[1])
            await send_message(chat_id, task_done(uid, tid))
        except ValueError:
            await send_message(chat_id, "Usage: /task done <number>")
    else:
        await send_message(chat_id, "Usage: /task create/list/done <args>")

# === SKILL COMMANDS ===
async def handle_skill(chat_id, user_id, args):
    uid = str(user_id)
    parts = args.split(maxsplit=2)
    if not parts:
        await send_message(chat_id, "Usage:\n/skill learn <topic> <content>\n/skill use <topic>\n/skill list")
        return
    cmd = parts[0].lower()
    if cmd == "learn" and len(parts) >= 3:
        await send_message(chat_id, skill_learn(uid, parts[1], parts[2]))
    elif cmd == "use" and len(parts) >= 2:
        result = skill_use(uid, parts[1])
        await send_message(chat_id, result)
    elif cmd == "list":
        await send_message(chat_id, skill_list(uid))
    else:
        await send_message(chat_id, "Usage: /skill learn/use/list <args>")

# === WORKSPACE COMMANDS ===
async def handle_files(chat_id, args):
    if not args:
        await send_message(chat_id, workspace_list())
        return
    parts = args.split(maxsplit=1)
    cmd = parts[0].lower()
    if cmd == "write" and len(parts) >= 2:
        file_parts = parts[1].split(maxsplit=1)
        if len(file_parts) >= 2:
            await send_message(chat_id, workspace_write(file_parts[0], file_parts[1]))
        else:
            await send_message(chat_id, "Usage: /files write <filename> <content>")
    elif cmd == "read" and len(parts) >= 2:
        await send_message(chat_id, workspace_read(parts[1].strip()))
    else:
        await send_message(chat_id, workspace_list())

# === HTTP API COMMANDS ===
async def handle_api(chat_id, args):
    parts = args.split(maxsplit=2)
    if len(parts) < 2:
        await send_message(chat_id, "Usage:\n/api get <url>\n/api post <url> <json>\n/api put <url> <json>\n/api delete <url>")
        return
    method = parts[0].upper()
    url = parts[1]
    data = None
    if len(parts) >= 3 and method in ("POST", "PUT", "PATCH"):
        try:
            data = json.loads(parts[2])
        except:
            data = {"body": parts[2]}
    await send_typing(chat_id)
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(executor, lambda: http_request(method, url, data))
    await send_message(chat_id, result)

# === IMPROVE/RESET COMMANDS ===
async def handle_improve(chat_id, user_id):
    uid = str(user_id)
    mem = load_memory(uid)
    skills = load_skills(uid)
    tasks = load_tasks(uid)
    lines = [f"Learned {len(skills)} skills:"]
    for k in skills:
        lines.append(f"  {k}")
    lines.append(f"\nMemories: {len(mem)}")
    lines.append(f"Tasks completed: {len([t for t in tasks if t['status'] == 'done'])}")
    await send_message(chat_id, "\n".join(lines))

async def handle_reset(chat_id, user_id):
    uid = str(user_id)
    for d in [MEMORY_DIR, TASKS_DIR, SKILLS_DIR]:
        f = d / f"{uid}.json"
        if f.exists():
            f.unlink()
    await send_message(chat_id, "All learned knowledge cleared.")

# === BACKUP COMMANDS ===
async def handle_backup(chat_id, args):
    if not args:
        await send_message(chat_id,
            "BACKUP & RECOVERY:\n\n"
            "/backup create — Create a backup\n"
            "/backup list — List backups\n"
            "/backup info — Show backup contents\n\n"
            "RECOVERY:\n"
            "If your server goes down:\n"
            "1. Clone: git clone https://huggingface.co/spaces/abbasyk60/ai-telegram-bot\n"
            "2. Set secrets: OPENROUTER_API_KEY, TELEGRAM_BOT_TOKEN, CLOUDFLARE_PROXY_URL\n"
            "3. Build: docker build -t openclaw . && docker run -d -p 7860:7860 openclaw\n\n"
            "Or just redeploy to HF Space and set the same secrets."
        )
        return

    cmd = args.lower().strip()
    if cmd == "create":
        import subprocess
        try:
            result = subprocess.run(
                ["python3", "/app/backup.py"],
                capture_output=True, text=True, timeout=30
            )
            if result.returncode == 0:
                await send_message(chat_id, f"Backup created!\n{result.stdout}")
            else:
                await send_message(chat_id, f"Backup failed: {result.stderr[:200]}")
        except Exception as e:
            await send_message(chat_id, f"Backup error: {str(e)[:200]}")
    elif cmd == "list":
        backup_dir = Path("/app/backup")
        if backup_dir.exists():
            backups = sorted(backup_dir.glob("*.tar.gz"), reverse=True)
            if backups:
                lines = ["Backups:\n"]
                for b in backups[:10]:
                    size = b.stat().st_size // 1024
                    lines.append(f"  {b.name} ({size}KB)")
                await send_message(chat_id, "\n".join(lines))
            else:
                await send_message(chat_id, "No backups found.")
        else:
            await send_message(chat_id, "No backups found.")
    else:
        await send_message(chat_id, "Usage: /backup create/list/info")

# === EXPORT/IMPORT COMMANDS ===
async def handle_export(chat_id, user_id):
    uid = str(user_id)
    import base64
    
    export_data = {
        "version": 1,
        "user_id": uid,
        "export_time": datetime.now().isoformat(),
    }
    
    mem = load_memory(uid)
    export_data["memory"] = mem
    
    tasks = load_tasks(uid)
    export_data["tasks"] = tasks
    
    skills = load_skills(uid)
    export_data["skills"] = skills
    
    export_data["connections"] = connections.get(uid, {})
    export_data["installed_plugins"] = list(installed_plugins.keys())
    
    json_str = json.dumps(export_data, ensure_ascii=False)
    encoded = base64.b64encode(json_str.encode()).decode()
    
    chunk_size = 3500
    chunks = [encoded[i:i+chunk_size] for i in range(0, len(encoded), chunk_size)]
    
    await send_message(chat_id, f"EXPORT DATA (copy all parts):\n\nPart 1/{len(chunks)}:")
    for i, chunk in enumerate(chunks):
        await send_message(chat_id, chunk)
    
    await send_message(chat_id, f"Export complete! {len(encoded)} characters.\nUse /import <data> to restore.")

async def handle_import(chat_id, user_id, data):
    uid = str(user_id)
    import base64
    
    if not data:
        await send_message(chat_id, "Usage: /import <exported_data>")
        return
    
    try:
        decoded = base64.b64decode(data).decode()
        export_data = json.loads(decoded)
        
        if "memory" in export_data:
            save_memory(uid, export_data["memory"])
        
        if "tasks" in export_data:
            save_tasks(uid, export_data["tasks"])
        
        if "skills" in export_data:
            save_skills(uid, export_data["skills"])
        
        if "connections" in export_data:
            connections[uid] = export_data["connections"]
            save_connections()
        
        if "installed_plugins" in export_data:
            for pid in export_data["installed_plugins"]:
                if pid in PLUGIN_CATALOG:
                    PLUGIN_CATALOG[pid]["installed"] = True
                    installed_plugins[pid] = PLUGIN_CATALOG[pid]
            save_installed()
        
        await send_message(chat_id, "Import complete! All data restored.")
    except Exception as e:
        await send_message(chat_id, f"Import failed: {str(e)[:200]}")

# === PLUGIN COMMANDS ===
async def handle_plugins(chat_id, args):
    if not args:
        lines = ["AVAILABLE PLUGINS:\n"]
        for pid, plugin in PLUGIN_CATALOG.items():
            status = "installed" if plugin.get("installed") or pid in installed_plugins else "not installed"
            mark = "+" if status == "installed" else ""
            lines.append(f"{mark} {pid}: {plugin['desc']}")
            lines.append(f"   Install: /plugin install {pid}")
        lines.append("\nInstall: /plugin install <name>")
        lines.append("Remove: /plugin remove <name>")
        lines.append("Info: /plugin info <name>")
        lines.append("Add custom: /plugin add <name> <trigger> <prompt>")
        await send_message(chat_id, "\n".join(lines))
        return

    parts = args.split(maxsplit=2)
    cmd = parts[0].lower()

    if cmd == "install" and len(parts) >= 2:
        pid = parts[1].lower()
        if pid in PLUGIN_CATALOG:
            PLUGIN_CATALOG[pid]["installed"] = True
            installed_plugins[pid] = PLUGIN_CATALOG[pid]
            save_installed()
            await send_message(chat_id, f"Plugin '{pid}' installed!")
        else:
            await send_message(chat_id, f"Plugin '{pid}' not found. Use /plugins to see available plugins.")

    elif cmd == "remove" and len(parts) >= 2:
        pid = parts[1].lower()
        if pid in installed_plugins:
            del installed_plugins[pid]
            if pid in PLUGIN_CATALOG:
                PLUGIN_CATALOG[pid]["installed"] = False
            save_installed()
            await send_message(chat_id, f"Plugin '{pid}' removed.")
        elif pid in PLUGIN_CATALOG and PLUGIN_CATALOG[pid].get("installed"):
            PLUGIN_CATALOG[pid]["installed"] = False
            save_installed()
            await send_message(chat_id, f"Plugin '{pid}' removed.")
        else:
            await send_message(chat_id, f"Plugin '{pid}' is not installed.")

    elif cmd == "info" and len(parts) >= 2:
        pid = parts[1].lower()
        if pid in PLUGIN_CATALOG:
            p = PLUGIN_CATALOG[pid]
            status = "installed" if p.get("installed") or pid in installed_plugins else "not installed"
            await send_message(chat_id,
                f"Plugin: {p['name']}\n"
                f"Status: {status}\n"
                f"Description: {p['desc']}\n"
                f"Triggers: {', '.join(p['trigger'])}"
            )
        else:
            await send_message(chat_id, f"Plugin '{pid}' not found.")

    elif cmd == "add" and len(parts) >= 2:
        custom_parts = parts[1].split("|")
        if len(custom_parts) >= 3:
            name = custom_parts[0].strip()
            triggers = [t.strip() for t in custom_parts[1].split(",")]
            prompt = custom_parts[2].strip()
            pid = name.lower().replace(" ", "-")
            PLUGIN_CATALOG[pid] = {
                "name": name,
                "desc": f"Custom plugin: {name}",
                "trigger": triggers,
                "prompt": prompt,
                "installed": True,
                "custom": True
            }
            installed_plugins[pid] = PLUGIN_CATALOG[pid]
            save_installed()
            await send_message(chat_id, f"Custom plugin '{name}' created!")
        else:
            await send_message(chat_id,
                "Usage: /plugin add <name> | <triggers> | <prompt>\n"
                "Example: /plugin add MyPlugin | hello,hi | Respond warmly"
            )
    else:
        await send_message(chat_id, "Usage: /plugin install/remove/info/add <args>")

async def handle_search(chat_id, query):
    if not query:
        await send_message(chat_id, "Usage: /search <query>")
        return
    await send_typing(chat_id)
    loop = asyncio.get_event_loop()
    results = await loop.run_in_executor(executor, lambda: web_search(query))
    await send_message(chat_id, f"Search: {query}\n\n{results}")

async def handle_price(chat_id, args):
    if not args:
        await send_message(chat_id, "Usage: /price <symbol>\nExample: /price btc")
        return
    symbol = resolve_symbol(args)
    await send_typing(chat_id)
    loop = asyncio.get_event_loop()
    data = await loop.run_in_executor(executor, lambda: get_price(symbol))
    if not data:
        await send_message(chat_id, f"Could not find price for {args.upper()}")
        return
    arrow = "🟢" if data["change"] >= 0 else "🔴"
    sign = "+" if data["change"] >= 0 else ""
    await send_message(chat_id,
        f"{arrow} {data['symbol']}\n\n"
        f"Price: ${data['price']:,.4f}\n"
        f"24h Change: {sign}{data['change']:.2f}%\n"
        f"24h High: ${data['high']:,.4f}\n"
        f"24h Low: ${data['low']:,.4f}\n"
        f"24h Volume: ${data['volume']:,.0f}"
    )

async def handle_chart(chat_id, args):
    if not args:
        await send_message(chat_id, "Usage: /chart <symbol> [interval]\nExample: /chart btc 4h\nIntervals: 1m, 5m, 15m, 1h, 4h, 1d")
        return
    parts = args.split()
    symbol = resolve_symbol(parts[0])
    interval = parts[1] if len(parts) > 1 else "1h"
    await send_typing(chat_id)
    loop = asyncio.get_event_loop()
    chart_buf = await loop.run_in_executor(executor, lambda: generate_chart(symbol, interval))
    if not chart_buf:
        await send_message(chat_id, f"Could not generate chart for {parts[0].upper()}")
        return
    price_data = await loop.run_in_executor(executor, lambda: get_price(symbol))
    caption = ""
    if price_data:
        arrow = "🟢" if price_data["change"] >= 0 else "🔴"
        sign = "+" if price_data["change"] >= 0 else ""
        caption = f"{arrow} {symbol} ${price_data['price']:,.4f} ({sign}{price_data['change']:.2f}%)"
    await send_photo(chat_id, chart_buf, caption)

async def handle_alert(chat_id, user_id, args):
    if not args:
        await send_message(chat_id, "Usage: /alert <symbol> <price>\nExample: /alert btc 70000\nUse /alerts to view, /delalert <symbol> to remove")
        return
    parts = args.split()
    if len(parts) < 2:
        await send_message(chat_id, "Usage: /alert <symbol> <price>")
        return
    symbol = resolve_symbol(parts[0])
    try:
        target = float(parts[1].replace(",", ""))
    except ValueError:
        await send_message(chat_id, "Invalid price. Example: /alert btc 70000")
        return
    uid = str(user_id)
    if uid not in price_alerts:
        price_alerts[uid] = {}
    price_alerts[uid][symbol] = {"target": target, "chat_id": chat_id}
    save_alerts()
    await send_message(chat_id, f"Alert set: {symbol} when price reaches ${target:,.2f}")

async def handle_alerts(chat_id, user_id):
    uid = str(user_id)
    user_alerts = price_alerts.get(uid, {})
    if not user_alerts:
        await send_message(chat_id, "No active alerts. Use /alert <symbol> <price> to set one.")
        return
    lines = ["Your alerts:\n"]
    for sym, info in user_alerts.items():
        lines.append(f"  {sym} → ${info['target']:,.2f}")
    await send_message(chat_id, "\n".join(lines))

async def handle_delalert(chat_id, user_id, args):
    uid = str(user_id)
    if not args:
        await send_message(chat_id, "Usage: /delalert <symbol>")
        return
    symbol = resolve_symbol(args)
    if uid in price_alerts and symbol in price_alerts[uid]:
        del price_alerts[uid][symbol]
        save_alerts()
        await send_message(chat_id, f"Alert removed for {symbol}")
    else:
        await send_message(chat_id, f"No alert found for {symbol}")

async def handle_message(chat_id, user_id, text):
    global MSG_COUNT, ERR_COUNT
    uid = str(user_id)
    loop = asyncio.get_event_loop()

    # === NATURAL LANGUAGE COMMAND DETECTION ===
    text_lower = text.lower().strip()

    # Memory: "remember that X", "save X", "what is my X", "recall X"
    if text_lower.startswith("remember that ") or text_lower.startswith("remember "):
        content = text[len("remember that "):] if text_lower.startswith("remember that ") else text[len("remember "):]
        parts = content.split("=", 1) if "=" in content else [content.split(" ", 1)[0] if " " in content else "note", content]
        key = parts[0].strip()[:50] if len(parts) > 1 else "note"
        val = parts[1].strip() if len(parts) > 1 else content.strip()
        result = memory_save(uid, key, val)
        await send_message(chat_id, f"Got it! {result}")
        return

    if text_lower.startswith("what do you remember") or text_lower.startswith("what do you know about me") or text_lower == "my memories":
        await send_message(chat_id, memory_list(uid))
        return

    if text_lower.startswith("recall ") or text_lower.startswith("what is my ") or text_lower.startswith("whats my "):
        key = text_lower.replace("recall ", "").replace("what is my ", "").replace("whats my ", "").strip()
        await send_message(chat_id, memory_get(uid, key))
        return

    # Tasks: "create task X", "add task X", "my tasks", "task done X"
    if text_lower.startswith("create task ") or text_lower.startswith("add task ") or text_lower.startswith("new task "):
        desc = text_lower.split("task ", 1)[1] if "task " in text_lower else ""
        if desc:
            await send_message(chat_id, task_create(uid, desc))
            return

    if text_lower in ("my tasks", "list tasks", "show tasks", "what are my tasks"):
        await send_message(chat_id, task_list(uid))
        return

    if text_lower.startswith("task done ") or text_lower.startswith("complete task ") or text_lower.startswith("finish task "):
        try:
            num = int(''.join(filter(str.isdigit, text_lower.split("task")[1])))
            await send_message(chat_id, task_done(uid, num))
            return
        except:
            pass

    # Skills: "learn X", "teach me X", "what skills do you have"
    if text_lower.startswith("learn ") and "=" in text:
        parts = text[6:].split("=", 1)
        await send_message(chat_id, skill_learn(uid, parts[0].strip(), parts[1].strip()))
        return

    if text_lower in ("what skills", "my skills", "list skills", "what have you learned"):
        await send_message(chat_id, skill_list(uid))
        return

    # Code: "run this code:", "execute:", "python:"
    if text_lower.startswith("run this code:") or text_lower.startswith("execute:") or text_lower.startswith("python:"):
        code = text.split(":", 1)[1].strip()
        await send_typing(chat_id)
        result = await loop.run_in_executor(executor, lambda: run_python_code(code))
        await send_message(chat_id, f"Output:\n{result}")
        return

    # Fetch: "fetch this url:", "open this link:", "visit:"
    if text_lower.startswith("fetch ") and ("http" in text_lower or ".com" in text_lower or ".org" in text_lower):
        url = text[6:].strip()
        if not url.startswith("http"):
            url = "https://" + url
        await send_typing(chat_id)
        result = await loop.run_in_executor(executor, lambda: web_fetch(url))
        await send_message(chat_id, result[:4000])
        return

    # API: "make api call to X", "api get X"
    if text_lower.startswith("api get ") or text_lower.startswith("api call ") or text_lower.startswith("make api call to "):
        url = text_lower.replace("api get ", "").replace("api call ", "").replace("make api call to ", "").strip()
        if not url.startswith("http"):
            url = "https://" + url
        await send_typing(chat_id)
        result = await loop.run_in_executor(executor, lambda: http_request("GET", url))
        await send_message(chat_id, result[:4000])
        return

    # GitHub: "my github repos", "create repo X"
    if text_lower in ("my github repos", "list my repos", "show my repos"):
        result = github_api("/user/repos?sort=updated&per_page=10")
        if isinstance(result, list):
            lines = [f"- {r['full_name']}: {r.get('description', 'no desc')[:60]}" for r in result[:10]]
            await send_message(chat_id, "Your repos:\n" + "\n".join(lines))
        else:
            await send_message(chat_id, str(result))
        return

    if text_lower.startswith("create repo ") or text_lower.startswith("create repository "):
        name = text_lower.split("repo ", 1)[1] if "repo " in text_lower else text_lower.split("repository ", 1)[1]
        result = github_api("/user/repos", "POST", {"name": name.strip(), "auto_init": True})
        if "full_name" in result:
            await send_message(chat_id, f"Created: {result['full_name']}")
        else:
            await send_message(chat_id, str(result))
        return

    # Agent: anything complex gets agent treatment
    if needs_search(text) or detect_crypto_symbols(text):
        hf = WS / "memory" / f"chat_{uid}.json"
        history = []
        if hf.exists():
            try:
                history = json.loads(hf.read_text())[-8:]
            except:
                pass
        history.append({"role": "user", "content": text})

        search_context = ""
        search_results = await loop.run_in_executor(executor, lambda: web_search(text))
        if search_results and "No results" not in search_results:
            search_context = f"\n\nWeb search results:\n{search_results}"

        crypto_context = await fetch_crypto_context(text)

        messages = [{"role": "system", "content": SYSTEM_PROMPT + search_context}] + history
        if crypto_context:
            messages.append({
                "role": "user",
                "content": "IMPORTANT: Use ONLY this live data for prices:\n" + crypto_context
            })

        msg_id = await send_initial_message(chat_id)
        full_reply = ""
        last_edit = time.time()

        try:
            async for token in chat_stream(messages):
                full_reply += token
                now = time.time()
                if now - last_edit >= 1.5 and len(full_reply) >= 20:
                    await edit_message(chat_id, msg_id, full_reply[:4000])
                    last_edit = now
        except Exception as e:
            if not full_reply:
                full_reply = f"Error: {str(e)[:150]}"

        if full_reply:
            try:
                await edit_message(chat_id, msg_id, full_reply[:4000])
            except:
                pass

        history.append({"role": "user", "content": text})
        history.append({"role": "assistant", "content": full_reply})
        try:
            hf = WS / "memory" / f"chat_{uid}.json"
            hf.write_text(json.dumps(history[-16:], ensure_ascii=False, indent=2))
        except:
            pass
        MSG_COUNT += 1
        if full_reply.startswith("Error:"):
            ERR_COUNT += 1
        return

    # === PLUGIN DETECTION ===
    plugin_id, plugin = detect_plugin(text)
    if plugin:
        hf = WS / "memory" / f"chat_{uid}.json"
        history = []
        if hf.exists():
            try:
                history = json.loads(hf.read_text())[-8:]
            except:
                pass
        history.append({"role": "user", "content": text})
        await send_typing(chat_id)

        msg_id = await send_initial_message(chat_id)
        if not msg_id:
            return

        plugin_prompt = plugin.get("prompt", "")
        messages = [{"role": "system", "content": plugin_prompt}] + history

        full_reply = ""
        last_edit = time.time()

        try:
            async for token in chat_stream(messages):
                full_reply += token
                now = time.time()
                if now - last_edit >= 1.5 and len(full_reply) >= 20:
                    await edit_message(chat_id, msg_id, full_reply[:4000])
                    last_edit = now
        except Exception as e:
            if not full_reply:
                full_reply = f"Error: {str(e)[:150]}"

        if full_reply:
            try:
                await edit_message(chat_id, msg_id, full_reply[:4000])
            except:
                pass

        history.append({"role": "assistant", "content": full_reply})
        try:
            hf.write_text(json.dumps(history[-16:], ensure_ascii=False, indent=2))
        except:
            pass
        MSG_COUNT += 1
        if full_reply.startswith("Error:"):
            ERR_COUNT += 1
        return

    # === DEFAULT: NORMAL CHAT ===
    hf = WS / "memory" / f"chat_{uid}.json"
    history = []
    if hf.exists():
        try:
            history = json.loads(hf.read_text())[-8:]
        except:
            pass
    history.append({"role": "user", "content": text})
    await send_typing(chat_id)

    msg_id = await send_initial_message(chat_id)
    if not msg_id:
        return

    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + history

    full_reply = ""
    last_edit = time.time()

    try:
        async for token in chat_stream(messages):
            full_reply += token
            now = time.time()
            if now - last_edit >= 1.5 and len(full_reply) >= 20:
                await edit_message(chat_id, msg_id, full_reply[:4000])
                last_edit = now
    except Exception as e:
        if not full_reply:
            full_reply = f"Error: {str(e)[:150]}"

    if full_reply:
        try:
            await edit_message(chat_id, msg_id, full_reply[:4000])
        except:
            pass

    history.append({"role": "assistant", "content": full_reply})
    try:
        hf.write_text(json.dumps(history[-16:], ensure_ascii=False, indent=2))
    except:
        pass

    MSG_COUNT += 1
    if full_reply.startswith("Error:"):
        ERR_COUNT += 1

async def process_update(update):
    try:
        message = update.get("message", {})
        if not message:
            return
        chat_id = message["chat"]["id"]
        user_id = message.get("from", {}).get("id", 0)
        text = message.get("text", "")
        print(f"Received: chat={chat_id} text={text[:50]}", flush=True)
        if text.startswith("/start"):
            await handle_start(chat_id)
        elif text.startswith("/help"):
            await handle_help(chat_id)
        elif text.startswith("/status"):
            await handle_status(chat_id)
        elif text.startswith("/model"):
            await handle_model(chat_id, text[6:].strip())
        elif text.startswith("/remember"):
            await handle_remember(chat_id, text[9:].strip())
        elif text.startswith("/search"):
            await handle_search(chat_id, text[7:].strip())
        elif text.startswith("/price"):
            await handle_price(chat_id, text[6:].strip())
        elif text.startswith("/chart"):
            await handle_chart(chat_id, text[6:].strip())
        elif text.startswith("/alert") and not text.startswith("/alerts") and not text.startswith("/delalert"):
            await handle_alert(chat_id, user_id, text[6:].strip())
        elif text.startswith("/alerts"):
            await handle_alerts(chat_id, user_id)
        elif text.startswith("/delalert"):
            await handle_delalert(chat_id, user_id, text[9:].strip())
        elif text.startswith("/clear"):
            await handle_clear(chat_id, user_id)
        elif text.startswith("/agent"):
            await handle_agent(chat_id, user_id, text[6:].strip())
        elif text.startswith("/memory"):
            await handle_memory(chat_id, user_id, text[7:].strip())
        elif text.startswith("/task"):
            await handle_task(chat_id, user_id, text[5:].strip())
        elif text.startswith("/skill"):
            await handle_skill(chat_id, user_id, text[6:].strip())
        elif text.startswith("/files"):
            await handle_files(chat_id, text[6:].strip())
        elif text.startswith("/api"):
            await handle_api(chat_id, text[4:].strip())
        elif text.startswith("/improve"):
            await handle_improve(chat_id, user_id)
        elif text.startswith("/reset"):
            await handle_reset(chat_id, user_id)
        elif text.startswith("/backup"):
            await handle_backup(chat_id, text[7:].strip())
        elif text.startswith("/stream"):
            await handle_stream(chat_id, user_id, text[7:].strip())
        elif text.startswith("/export"):
            await handle_export(chat_id, user_id)
        elif text.startswith("/import"):
            await handle_import(chat_id, user_id, text[7:].strip())
        elif text.startswith("/plugin"):
            await handle_plugins(chat_id, text[7:].strip())
        elif text.startswith("/connect"):
            await handle_connect(chat_id, user_id, text[8:].strip())
        elif text.startswith("/disconnect"):
            await handle_disconnect(chat_id, user_id, text[11:].strip())
        elif text.startswith("/connections"):
            await handle_connections(chat_id, user_id)
        elif text.startswith("/run"):
            await handle_run(chat_id, text[4:].strip())
        elif text.startswith("/fetch"):
            await handle_fetch(chat_id, text[6:].strip())
        elif text:
            await handle_message(chat_id, user_id, text)
    except Exception as e:
        print(f"Error: {e}", flush=True)
        import traceback
        traceback.print_exc()

async def webhook_handler(request):
    try:
        update = await request.json()
        asyncio.create_task(process_update(update))
    except Exception as e:
        print(f"Webhook error: {e}", flush=True)
    return web.Response(text="ok")

async def health_handler(request):
    uptime = time.time() - START_TIME
    return web.json_response({
        "status": "ok",
        "proxy": bool(PROXY_URL),
        "model": get_model_name(),
        "uptime_seconds": int(uptime),
        "messages": MSG_COUNT,
        "errors": ERR_COUNT,
    })

def set_webhook():
    webhook_url = f"{BASE_URL}/{BOT_TOKEN}"
    for attempt in range(3):
        result = tg_request("setWebhook", {"url": webhook_url})
        if result and result.get("ok"):
            print(f"setWebhook OK (attempt {attempt+1})", flush=True)
            return True
        print(f"setWebhook attempt {attempt+1} failed", flush=True)
        time.sleep(2)
    return False

def test_connectivity():
    print(f"Proxy: {'ON (' + PROXY_URL + ')' if PROXY_URL else 'OFF'}", flush=True)
    for attempt in range(3):
        result = tg_request("getMe")
        if result and result.get("ok"):
            print(f"getMe OK: @{result['result']['username']}", flush=True)
            return True
        print(f"getMe attempt {attempt+1} failed", flush=True)
        time.sleep(2)
    return False

async def on_startup(app):
    test_connectivity()
    set_webhook()
    asyncio.create_task(price_alert_loop())

async def price_alert_loop():
    import requests as req
    while True:
        try:
            if price_alerts:
                symbols_needed = set()
                for uid, alerts in price_alerts.items():
                    for sym in alerts:
                        symbols_needed.add(sym)
                prices = {}
                for sym in symbols_needed:
                    data = fetch_binance("/ticker/price", {"symbol": sym})
                    if data:
                        prices[sym] = float(data["price"])
                    await asyncio.sleep(0.2)
                triggered = []
                for uid, alerts in price_alerts.items():
                    for sym, info in alerts.items():
                        if sym in prices:
                            current = prices[sym]
                            target = info["target"]
                            if current >= target:
                                triggered.append((uid, sym, info, current))
                for uid, sym, info, current in triggered:
                    try:
                        chat_id = info["chat_id"]
                        await send_message(chat_id,
                            f"🔔 Alert triggered!\n\n"
                            f"{sym} reached ${current:,.4f}\n"
                            f"(Target: ${info['target']:,.2f})"
                        )
                        del price_alerts[uid][sym]
                    except Exception as e:
                        print(f"Alert notify error: {e}", flush=True)
                if triggered:
                    save_alerts()
        except Exception as e:
            print(f"Alert loop error: {e}", flush=True)
        await asyncio.sleep(30)

if __name__ == "__main__":
    if not OR_KEY or not BOT_TOKEN:
        print("ERROR: Set OPENROUTER_API_KEY and TELEGRAM_BOT_TOKEN secrets", flush=True)
        sys.exit(1)

    cur = get_model_name()
    print(f"AI Bot | OpenRouter | {cur}", flush=True)

    app = web.Application()
    app.router.add_post(f"/{BOT_TOKEN}", webhook_handler)
    app.router.add_get("/", health_handler)
    app.on_startup.append(on_startup)

    PORT = int(os.environ.get("PORT", 7860))
    print(f"RUNNING on port {PORT}!", flush=True)
    web.run_app(app, host="0.0.0.0", port=PORT, print=None)
