from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from scraper import HiAnimeScraper, BASE_URL
import requests
import random
from datetime import datetime

app = FastAPI(title="AniSenpai API", version="2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

scraper = HiAnimeScraper()

FEATURED = [
    "Solo Leveling", "Attack on Titan", "Jujutsu Kaisen", "One Piece",
    "Demon Slayer", "My Hero Academia", "Chainsaw Man", "Spy x Family",
    "Naruto Shippuden", "Death Note"
]

ANIME_QUOTES = [
    "Believe in yourself. Not in the you who believes in me. Not the me who believes in you. Believe in the you who believes in yourself. - Kamina",
    "If you don't take risks, you can't create a future. - Monkey D. Luffy",
    "The world isn't perfect. But it's there for us, doing the best it can. That's what makes it so damn beautiful. - Roy Mustang",
    "People's lives don't end when they die. It ends when they lose faith. - Itachi Uchiha",
    "Hard work is worthless for those that don't believe in themselves. - Naruto Uzumaki",
    "Whatever you lose, you'll find it again. But what you throw away you'll never get back. - Kenshin Himura",
    "Fear is not evil. It tells you what your weakness is. - Gildarts Clive",
    "A lesson without pain is meaningless. That's because no one can gain without sacrificing something. - Edward Elric"
]

ANILIST_API = "https://graphql.anilist.co"

# GraphQL Queries (kept the same)
TRENDING_QUERY = """
query ($page: Int, $perPage: Int, $sort: [MediaSort]) {
    Page(page: $page, perPage: $perPage) {
        media(sort: $sort, type: ANIME, status: RELEASING) {
            id
            title { romaji english native }
            coverImage { extraLarge large color }
            bannerImage
            averageScore
            episodes
            status
            genres
            format
        }
    }
}
"""

THIS_SEASON_QUERY = """
query ($season: MediaSeason, $year: Int, $perPage: Int) {
    Page(perPage: $perPage) {
        media(season: $season, seasonYear: $year, type: ANIME, sort: POPULARITY_DESC) {
            id
            title { romaji english native }
            coverImage { extraLarge large color }
            bannerImage
            averageScore
            episodes
            status
            genres
            format
        }
    }
}
"""

NEXT_SEASON_QUERY = """
query ($season: MediaSeason, $year: Int, $perPage: Int) {
    Page(perPage: $perPage) {
        media(season: $season, seasonYear: $year, type: ANIME, sort: POPULARITY_DESC) {
            id
            title { romaji english native }
            coverImage { extraLarge large color }
            bannerImage
            averageScore
            episodes
            status
            genres
            format
        }
    }
}
"""

POPULAR_QUERY = """
query ($page: Int, $perPage: Int) {
    Page(page: $page, perPage: $perPage) {
        media(sort: POPULARITY_DESC, type: ANIME) {
            id
            title { romaji english native }
            coverImage { extraLarge large color }
            bannerImage
            averageScore
            episodes
            status
            genres
            format
        }
    }
}
"""

TOP_100_QUERY = """
query ($perPage: Int) {
    Page(perPage: $perPage) {
        media(sort: SCORE_DESC, type: ANIME) {
            id
            title { romaji english native }
            coverImage { extraLarge large color }
            bannerImage
            averageScore
            episodes
            status
            genres
            format
        }
    }
}
"""

GENRE_QUERY = """
query ($genre: String, $page: Int, $perPage: Int, $sort: [MediaSort]) {
    Page(page: $page, perPage: $perPage) {
        media(genre: $genre, sort: $sort, type: ANIME) {
            id
            title { romaji english native }
            coverImage { extraLarge large color }
            bannerImage
            averageScore
            episodes
            status
            genres
            format
        }
    }
}
"""

# 🛡️ UPDATED: Added headers to prevent AniList from blocking the request
def fetch_anilist_data(query, variables):
    try:
        headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'User-Agent': 'AniSenpai/1.0 (https://anisenpai.fun)'
        }
        response = requests.post(
            ANILIST_API,
            json={'query': query, 'variables': variables},
            headers=headers,
            timeout=15
        )
        if response.status_code == 200:
            result = response.json()
            if 'errors' in result:
                print(f"❌ AniList GraphQL Errors: {result['errors']}")
            return result.get('data', {})
        else:
            print(f"❌ AniList API Status: {response.status_code} - {response.text[:200]}")
        return {}
    except Exception as e:
        print(f"❌ AniList API error: {e}")
        return {}

def format_anime_data(media_list):
    formatted = []
    for media in media_list:
        title = media['title']['english'] or media['title']['romaji']
        search_title = media['title']['romaji']
        
        formatted.append({
            'title': title,
            'romaji_title': media['title']['romaji'],
            'image': media['coverImage']['extraLarge'] or media['coverImage']['large'],
            'banner': media.get('bannerImage'),
            'rating': media.get('averageScore', 0) / 10,
            'episodes': media.get('episodes') or '?',
            'status': media.get('status', 'UNKNOWN'),
            'genres': media.get('genres', []),
            'format': media.get('format', 'TV'),
            'color': media['coverImage'].get('color', '#8B5CF6'),
            'path': search_title.lower().replace(' ', '-')
        })
    return formatted

def get_current_season():
    month = datetime.now().month
    year = datetime.now().year
    if month in [12, 1, 2]: return "WINTER", year if month != 12 else year
    elif month in [3, 4, 5]: return "SPRING", year
    elif month in [6, 7, 8]: return "SUMMER", year
    else: return "FALL", year

def get_next_season():
    current_season, current_year = get_current_season()
    if current_season == "WINTER": return "SPRING", current_year
    elif current_season == "SPRING": return "SUMMER", current_year
    elif current_season == "SUMMER": return "FALL", current_year
    else: return "WINTER", current_year + 1

@app.get("/")
def root():
    return {"name": "AniSenpai API", "version": "2.0"}

@app.get("/api/search")
def search(q: str = Query(..., min_length=1)):
    try:
        results = scraper.search(q)
        return {"results": results, "query": q}
    except Exception as e:
        print(f"Search error: {e}")
        return {"results": [], "query": q, "error": str(e)}

@app.get("/api/anime/{path:path}")
def anime_details(path: str):
    try:
        anime_url = f"{BASE_URL}/{path}"
        details = scraper.get_anime_details(anime_url)
        if not details: return {"error": "Anime not found", "path": path}
        return {"anime": details, "path": path}
    except Exception as e:
        print(f"Anime details error: {e}")
        return {"error": str(e)}

@app.get("/api/watch/{path:path}/{ep_num}")
def watch_info(path: str, ep_num: str, lang: str = Query("sub")):
    try:
        anime_url = f"{BASE_URL}/{path}"
        details = scraper.get_anime_details(anime_url)
        if not details: return {"error": "Anime not found"}
        anilist_id = details.get("anilist_id")
        if anilist_id: stream_url = f"https://vidnest.fun/anime/{anilist_id}/{ep_num}/{lang}"
        else: stream_url = f"{BASE_URL}/{path}?ep={ep_num}"
        return {"anime": details, "path": path, "current_ep": ep_num, "stream_url": stream_url, "lang": lang.lower()}
    except Exception as e:
        print(f"Watch info error: {e}")
        return {"error": str(e)}

@app.get("/api/featured")
def featured():
    return {"featured": FEATURED}

@app.get("/api/credits")
def credits():
    return {
        "name": "Clinton Gethi", "title": "Self-taught Developer & Reverse Engineer", "location": "Kenya",
        "bio": "Specializing in low-level programming & reverse engineering. Currently writing C, building games & tools. Streams daily on Twitch.",
        "initials": "CG",
        "socials": {
            "github": "https://github.com/nidashay", "twitch": "https://twitch.tv/dumb_nidashay",
            "youtube": "https://youtube.com/@dumb_nidashay", "instagram": "https://instagram.com/clint_be_me",
            "tiktok": "https://tiktok.com/@clint_be_me", "htb": "https://hackthebox.com"
        }
    }

@app.get("/api/random-quote")
def random_quote():
    return {"quote": random.choice(ANIME_QUOTES)}

@app.get("/api/trending")
def get_trending(page: int = 1, per_page: int = 20):
    print("🔍 Fetching Trending...")
    variables = {"page": page, "perPage": per_page, "sort": "TRENDING_DESC"}
    data = fetch_anilist_data(TRENDING_QUERY, variables)
    media = data.get('Page', {}).get('media', [])
    print(f"✅ Found {len(media)} trending anime")
    return {"trending": format_anime_data(media)}

@app.get("/api/this-season")
def get_this_season(per_page: int = 20):
    season, year = get_current_season()
    print(f" Fetching This Season: {season} {year}")
    variables = {"season": season, "year": year, "perPage": per_page}
    data = fetch_anilist_data(THIS_SEASON_QUERY, variables)
    media = data.get('Page', {}).get('media', [])
    return {"this_season": format_anime_data(media), "season": season, "year": year}

@app.get("/api/next-season")
def get_next_season_api(per_page: int = 20):
    season, year = get_next_season()
    print(f"🔍 Fetching Next Season: {season} {year}")
    variables = {"season": season, "year": year, "perPage": per_page}
    data = fetch_anilist_data(NEXT_SEASON_QUERY, variables)
    media = data.get('Page', {}).get('media', [])
    return {"next_season": format_anime_data(media), "season": season, "year": year}

@app.get("/api/popular")
def get_popular(page: int = 1, per_page: int = 20):
    print(" Fetching Popular...")
    variables = {"page": page, "perPage": per_page}
    data = fetch_anilist_data(POPULAR_QUERY, variables)
    media = data.get('Page', {}).get('media', [])
    return {"popular": format_anime_data(media)}

@app.get("/api/top-100")
def get_top_100():
    print("🔍 Fetching Top 100...")
    variables = {"perPage": 100}
    data = fetch_anilist_data(TOP_100_QUERY, variables)
    media = data.get('Page', {}).get('media', [])
    return {"top_100": format_anime_data(media)}

@app.get("/api/genres")
def get_genres():
    genres = [
        {"name": "Action", "icon": "fas fa-fist-raised", "color": "#EF4444"},
        {"name": "Adventure", "icon": "fas fa-hiking", "color": "#F59E0B"},
        {"name": "Comedy", "icon": "fas fa-laugh", "color": "#10B981"},
        {"name": "Drama", "icon": "fas fa-theater-masks", "color": "#8B5CF6"},
        {"name": "Fantasy", "icon": "fas fa-hat-wizard", "color": "#EC4899"},
        {"name": "Horror", "icon": "fas fa-ghost", "color": "#6366F1"},
        {"name": "Romance", "icon": "fas fa-heart", "color": "#F43F5E"},
        {"name": "Sci-Fi", "icon": "fas fa-rocket", "color": "#06B6D4"},
        {"name": "Slice of Life", "icon": "fas fa-coffee", "color": "#84CC16"},
        {"name": "Sports", "icon": "fas fa-basketball-ball", "color": "#F97316"},
        {"name": "Supernatural", "icon": "fas fa-magic", "color": "#A855F7"},
        {"name": "Mystery", "icon": "fas fa-search", "color": "#14B8A6"},
        {"name": "Psychological", "icon": "fas fa-brain", "color": "#7C3AED"},
        {"name": "Mecha", "icon": "fas fa-robot", "color": "#64748B"},
        {"name": "Music", "icon": "fas fa-music", "color": "#D946EF"},
        {"name": "Isekai", "icon": "fas fa-portal-enter", "color": "#0EA5E9"},
    ]
    return {"genres": genres}

@app.get("/api/genre/{genre}")
def get_genre_anime(genre: str, page: int = 1, per_page: int = 20):
    print(f"🔍 Fetching Genre: {genre}")
    variables = {"genre": genre, "page": page, "perPage": per_page, "sort": "POPULARITY_DESC"}
    data = fetch_anilist_data(GENRE_QUERY, variables)
    media = data.get('Page', {}).get('media', [])
    return {"anime": format_anime_data(media), "genre": genre}

@app.get("/api/hero-banner")
def hero_banner():
    print("🔍 Fetching Hero Banners...")
    variables = {"page": 1, "perPage": 6, "sort": "TRENDING_DESC"}
    data = fetch_anilist_data(TRENDING_QUERY, variables)
    media = data.get('Page', {}).get('media', [])
    
    banners = []
    for anime in media:
        if anime.get('bannerImage'):
            title = anime['title']['english'] or anime['title']['romaji']
            banners.append({
                "title": title, "image": anime['bannerImage'],
                "path": anime['title']['romaji'].lower().replace(' ', '-'),
                "quality": "HD", "rating": anime.get('averageScore', 0) / 10
            })
    return {"banners": banners[:6]}