import requests
from bs4 import BeautifulSoup
import re
import base64
import json
import gzip

BASE_URL = "https://hianime.ms"

# Vidnest decryption
VIDNEST_KEY_STR = "RB0fpH8ZEyVLkv7c2i6MAJ5u3IKFDxlS1NTsnGaqmXYdUrtzjwObCgQP94hoeW+/="
VIDNEST_CUSTOM_ALPHABET = VIDNEST_KEY_STR[:64]
VIDNEST_PAD_CHAR = VIDNEST_KEY_STR[64]
VIDNEST_CHAR_TO_VAL = {ch: i for i, ch in enumerate(VIDNEST_CUSTOM_ALPHABET)}

def vidnest_decrypt(encrypted_b64):
    result = bytearray()
    i = 0
    data = encrypted_b64
    while i < len(data):
        chunk = data[i:i+4]
        i += 4
        while len(chunk) < 4: chunk += VIDNEST_PAD_CHAR
        vals = []
        for ch in chunk:
            if ch in VIDNEST_CHAR_TO_VAL: vals.append(VIDNEST_CHAR_TO_VAL[ch])
            elif ch == VIDNEST_PAD_CHAR: vals.append(64)
            else: vals.append(0)
        combined = (vals[0] << 18) | (vals[1] << 12) | (vals[2] << 6) | vals[3]
        result.append((combined >> 16) & 0xFF)
        if vals[2] != 64: result.append((combined >> 8) & 0xFF)
        if vals[3] != 64: result.append(combined & 0xFF)
    
    decoded = bytes(result)
    if decoded[:2] == b'\x1f\x8b': decoded = gzip.decompress(decoded)
    return json.loads(decoded.decode())

class HiAnimeScraper:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept-Language": "en-US,en;q=0.9"
        })

    def get_home_page(self):
        try:
            resp = self.session.get(BASE_URL, timeout=15)
            if resp.status_code != 200: return []
            soup = BeautifulSoup(resp.text, "html.parser")
            results = []
            
            items = soup.find_all("div", class_="flw-item")[:12]
            if not items: items = soup.find_all("div", class_="film_list-item")[:12]
                
            for item in items:
                a_tag = item.find("a", class_="dynamic-link") or item.find("h3", class_="film-name").find("a")
                if not a_tag: continue
                
                link = a_tag.get("href", "")
                if link and not link.startswith("http"): link = BASE_URL + link
                
                img = item.find("img", class_="film-poster-img")
                img_url = img.get("data-src") or img.get("src") if img else ""
                quality = item.find("div", class_="tick-quality")
                
                results.append({
                    "title": a_tag.text.strip(),
                    "link": link,
                    "image": img_url,
                    "quality": quality.text.strip() if quality else "HD"
                })
            return results
        except Exception as e:
            print(f"[Scraper] Home page error: {e}")
            return []
    # Add this method to HiAnimeScraper class in scraper.py

    def get_anime_details_complete(self, anime_url):
        """Get complete anime details including rating, genres, duration, etc."""
        try:
            resp = self.session.get(anime_url, timeout=15)
            if resp.status_code != 200:
                return None
            soup = BeautifulSoup(resp.text, "html.parser")
            
            # Get basic info from meta tags
            title = soup.find("meta", property="og:title")
            title = title["content"].strip() if title else "Unknown"
            
            image = soup.find("meta", property="og:image")
            image = image["content"] if image else ""
            
            description = soup.find("meta", property="og:description")
            description = description["content"].strip() if description else ""
            
            # Extract detailed info from page
            details = {}
            
            # Genres
            genres = []
            genre_tags = soup.find_all("a", href=re.compile(r"/genre/"))
            for tag in genre_tags:
                genres.append(tag.text.strip())
            
            # Rating/Score
            score_tag = soup.find("span", class_="score") or soup.find("div", class_="rating")
            score = score_tag.text.strip() if score_tag else "N/A"
            
            # Duration
            duration_tag = soup.find("span", string=re.compile(r"Duration|Dur"))
            duration = duration_tag.next_sibling.strip() if duration_tag else "N/A"
            
            # Status
            status_tag = soup.find("span", string=re.compile(r"Status|Stat"))
            status = status_tag.next_sibling.strip() if status_tag else "N/A"
            
            # Type (TV, Movie, OVA, etc)
            type_tag = soup.find("span", string=re.compile(r"Type|Format"))
            anime_type = type_tag.next_sibling.strip() if type_tag else "TV"
            
            # Total episodes
            eps_tag = soup.find("span", string=re.compile(r"Total Episode|Episodes"))
            total_eps = eps_tag.next_sibling.strip() if eps_tag else "?"
            
            return {
                "title": title,
                "image": image,
                "description": description,
                "genres": genres,
                "score": score,
                "duration": duration,
                "status": status,
                "type": anime_type,
                "total_episodes": total_eps,
                "path": anime_url.replace(BASE_URL + "/", "")
            }
        except Exception as e:
            print(f"Error getting details: {e}")
            return None

    def get_trending_anime(self, limit=10):
        """Get trending anime from homepage."""
        try:
            resp = self.session.get(BASE_URL, timeout=15)
            if resp.status_code != 200:
                return []
            soup = BeautifulSoup(resp.text, "html.parser")
            
            results = []
            # Look for trending sections
            sections = soup.find_all("div", class_="block_area block_area_home")
            
            for section in sections[:limit]:
                items = section.find_all("div", class_="flw-item")
                for item in items[:6]:  # Get top 6 from each section
                    a_tag = item.find("h3", class_="film-name").find("a")
                    if not a_tag:
                        continue
                    
                    img = item.find("img", class_="film-poster-img")
                    img_url = img.get("data-src") or img.get("src") if img else ""
                    
                    # Get rating if available
                    rating_tag = item.find("div", class_="film-rating")
                    rating = rating_tag.text.strip() if rating_tag else "N/A"
                    
                    # Get episode info
                    ep_tag = item.find("div", class_="tick-eps")
                    episodes = ep_tag.text.strip() if ep_tag else "?"
                    
                    results.append({
                        "title": a_tag.text.strip(),
                        "link": a_tag.get("href", ""),
                        "image": img_url,
                        "rating": rating,
                        "episodes": episodes
                    })
            
            return results[:limit]
        except Exception as e:
            print(f"Trending error: {e}")
            return []

    def search_suggestions(self, query):
        """Get search suggestions for autocomplete."""
        if not query or len(query) < 2:
            return []
        
        try:
            # HiAnime might have a search API, or we can scrape search results
            url = f"{BASE_URL}/search?keyword={query}"
            resp = self.session.get(url, timeout=10)
            if resp.status_code != 200:
                return []
            
            soup = BeautifulSoup(resp.text, "html.parser")
            suggestions = []
            
            for item in soup.find_all("div", class_="flw-item")[:5]:  # Top 5
                a_tag = item.find("h3", class_="film-name").find("a")
                if a_tag:
                    img = item.find("img", class_="film-poster-img")
                    suggestions.append({
                        "title": a_tag.text.strip(),
                        "link": a_tag.get("href", ""),
                        "image": img.get("data-src") if img else ""
                    })
            
            return suggestions
        except:
            return []
    def search(self, keyword):
        url = f"{BASE_URL}/search?keyword={keyword}"
        try:
            resp = self.session.get(url, timeout=15)
            if resp.status_code != 200: return []
            soup = BeautifulSoup(resp.text, "html.parser")
            results = []
            for item in soup.find_all("div", class_="flw-item"):
                a_tag = item.find("h3", class_="film-name").find("a")
                if not a_tag: continue
                
                link = a_tag.get("href", "")
                if link and not link.startswith("http"): link = BASE_URL + link
                
                img = item.find("img", class_="film-poster-img")
                img_url = img.get("data-src") or img.get("src") if img else ""
                quality = item.find("div", class_="tick-quality")
                
                results.append({
                    "title": a_tag.text.strip(),
                    "link": link,
                    "image": img_url,
                    "quality": quality.text.strip() if quality else "HD"
                })
            return results
        except Exception as e:
            print(f"[Scraper] Search error: {e}")
            return []

    def get_anime_details(self, anime_url):
        try:
            print(f"[Scraper] Fetching anime details for: {anime_url}")
            resp = self.session.get(anime_url, timeout=15)
            if resp.status_code != 200: 
                print(f"[Scraper] Failed to fetch anime page: {resp.status_code}")
                return None
            soup = BeautifulSoup(resp.text, "html.parser")
            
            # Bulletproof Title
            title = "Unknown Anime"
            og_title = soup.find("meta", property="og:title")
            if og_title and og_title.get("content"):
                title = og_title["content"].strip()
            else:
                title_tag = soup.find("h2", class_="film-name") or soup.find("h1", class_="film-name") or soup.find("title")
                if title_tag: title = title_tag.text.strip()

            # Bulletproof Image
            image = ""
            og_image = soup.find("meta", property="og:image")
            if og_image and og_image.get("content"):
                image = og_image["content"].strip()
            else:
                img_tag = soup.find("img", class_="film-poster-img")
                if img_tag: image = img_tag.get("data-src") or img_tag.get("src") or ""
            
            print(f"[Scraper] Found anime: {title}")

            # Find watch page
            play_btn = soup.find("a", class_="btn-play") or soup.find("a", href=re.compile(r"/watch-"))
            if not play_btn:
                print("[Scraper] No play button found")
                return {"title": title, "image": image, "episodes": [], "anilist_id": None}
                
            watch_url = play_btn.get("href", "")
            if not watch_url.startswith("http"): watch_url = BASE_URL + watch_url
            
            print(f"[Scraper] Fetching watch page: {watch_url}")
            watch_resp = self.session.get(watch_url, timeout=15)
            if watch_resp.status_code != 200:
                print(f"[Scraper] Failed to fetch watch page: {watch_resp.status_code}")
                return {"title": title, "image": image, "episodes": [], "anilist_id": None}
                
            watch_soup = BeautifulSoup(watch_resp.text, "html.parser")
            
            # Anilist ID
            anilist_id = None
            match = re.search(r"var anilistId = (\d+);", watch_resp.text)
            if match: 
                anilist_id = match.group(1)
                print(f"[Scraper] Found anilist_id: {anilist_id}")
            
            # Episodes
            episodes = []
            ep_items = watch_soup.find_all("a", class_="ws-ep")
            print(f"[Scraper] Found {len(ep_items)} episodes")
            
            for ep in ep_items:
                try:
                    ep_num = ep.get("data-episode")
                    if not ep_num:
                        num_span = ep.find("span", class_="ws-ep__num")
                        ep_num = num_span.text.strip() if num_span else ep.text.strip()
                    
                    title_span = ep.find("span", class_="ws-ep__title")
                    ep_title = title_span.text.strip() if title_span else f"Episode {ep_num}"
                    
                    if not ep_num: continue
                        
                    episodes.append({"number": ep_num, "title": ep_title})
                except Exception as ep_err:
                    print(f"[Scraper] Error parsing episode: {ep_err}")
                    continue
                
            return {"title": title, "image": image, "episodes": episodes, "anilist_id": anilist_id}
        except Exception as e:
            print(f"[Scraper] CRITICAL ERROR in get_anime_details: {e}")
            import traceback
            traceback.print_exc()
            return None