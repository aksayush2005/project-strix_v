from __future__ import annotations

import logging
import hashlib
from urllib.parse import quote_plus, urlparse
from datetime import datetime, timedelta

import httpx
from bs4 import BeautifulSoup

from src.core.config import settings
from src.models.asset import Asset
from src.services.ml.text_embeddings import TextEmbeddingService

logger = logging.getLogger(__name__)

# Known piracy domains - used to detect and score suspicious content
KNOWN_PIRACY_DOMAINS = {
    # Streaming/download sites
    "doodstream.com", "dood.li", "dood.wtf", "dood.sh",
    "streamlare.com", "streamlare.io",
    "dailymotion.com",  # Often contains pirated content
    "mega.nz", "mega.co.nz",  # File hosting
    "mediafire.com",  # File hosting
    "zippyshare.com",  # File hosting
    "uptobox.com",  # File hosting
    "1fichier.com",  # File hosting
    "filescdn.com",  # File hosting
    "filedot.com",  # File hosting
    # Movie/TV piracy sites
    "putlocker", "123movies", "fmovies", "popcornflix", "primewire",
    "solarmovie", "123moviesfree", "xmovies8", "watchfreemovies",
    "filmrise", "flixanity", "letmewatchthis", "openload",
    # Torrent sites
    "piratebay", "thepiratebay", "tpb", "kickass", "torrents",
    "torrentz", "rarbg", "yify", "1337x", "limetorrent",
}

# Search keyword variations for deep searching - optimized for live sports piracy
SEARCH_KEYWORDS = {
    # General piracy/streaming keywords
    "piracy": ["pirated", "free download", "full match", "watch online free", "streaming free", "stream now", "live stream"],
    
    # Sports-specific keywords
    "sports_streaming": ["live match", "watch live", "live game", "live broadcast", "direct stream", "full match replay"],
    "unauthorized_distribution": ["leaked", "unauthorized stream", "unofficial", "unlicensed", "pirated broadcast"],
    
    # Sports leagues and tournaments
    "soccer": ["premier league", "la liga", "serie a", "bundesliga", "mls", "champions league", "world cup", "euro", "copa"],
    "basketball": ["nba", "nba stream", "march madness", "ncaa", "euroleague", "basketball game"],
    "american_football": ["nfl", "super bowl", "ncaa football", "college football", "gridiron"],
    "cricket": ["ipl", "test match", "odi", "t20", "bcci", "cricket match", "world cup cricket"],
    "tennis": ["wimbledon", "us open", "french open", "australian open", "atp", "wta", "tennis match"],
    "baseball": ["mlb", "world series", "baseball game", "spring training"],
    "hockey": ["nhl", "stanley cup", "ice hockey", "hockey match"],
    "rugby": ["rugby match", "rugby league", "six nations", "rugby union"],
    "motorsports": ["formula 1", "f1 race", "motogp", "moto2", "moto3", "wrc", "nascar"],
    "golf": ["pga tour", "golf tournament", "major championship", "golf match"],
    
    # Common live sports keywords
    "live_events": ["highlights", "extended highlights", "match recap", "live replay", "full replay"],
    "mirror": ["mirror", "copy", "repost", "reuploaded", "unauthorized copy"],
    "archive": ["full match", "replay", "recording", "archived", "vod"],
}

# Sports-specific piracy domains (in addition to general piracy domains)
SPORTS_PIRACY_DOMAINS = {
    # General sports streaming sites
    "firstrowsports", "ronaldo7", "buffstreams", "nflbite", "mlbbite",
    "nbastreams", "cfbstreams", "soccerstreams", "cricketstreams",
    "streamsod", "livetv", "sportsbay", "bosscast", "crackstreams",
    # Additional sports-specific sites
    "streameast", "viable", "bilasport", "hehestreams", "sflix",
}

# Update KNOWN_PIRACY_DOMAINS to include sports domains
KNOWN_PIRACY_DOMAINS.update(SPORTS_PIRACY_DOMAINS)

def _get_piracy_keywords() -> list[str]:
    """Get all keywords related to piracy and unauthorized distribution."""
    all_keywords = []
    for key in ["piracy", "sports_streaming", "unauthorized_distribution", "mirror", "archive"]:
        all_keywords.extend(SEARCH_KEYWORDS.get(key, []))
    return all_keywords

def _truncate(text: str, max_length: int = 500) -> str:
    """Truncate text to a maximum length."""
    if not text:
        return ""
    if len(text) <= max_length:
        return text
    return text[:max_length] + "..."

def _get_domain(url: str) -> str:
    """Extract domain from URL."""
    try:
        parsed = urlparse(url)
        return parsed.netloc or url.split("/")[2] if "/" in url else url
    except Exception:
        return url.split("/")[2] if "/" in url else url

def _is_piracy_site(domain: str) -> bool:
    """Check if domain is a known piracy site."""
    domain_lower = domain.lower()
    for piracy_domain in KNOWN_PIRACY_DOMAINS:
        if piracy_domain in domain_lower:
            return True
    return False

def _calculate_content_hash(content: str | bytes) -> str:
    """Calculate SHA-256 hash of content for fingerprinting."""
    if isinstance(content, str):
        content = content.encode('utf-8')
    return hashlib.sha256(content).hexdigest()

def _generate_search_variations(base_query: str, asset_title: str) -> list[str]:
    """Generate multiple search variations for comprehensive coverage - optimized for live sports."""
    variations = [base_query]
    
    # Add piracy-specific searches
    for keyword in SEARCH_KEYWORDS.get("piracy", []):
        variations.append(f'{asset_title} "{keyword}"')
        variations.append(f'{base_query} {keyword}')
    
    # Add sports-specific searches
    for keyword in SEARCH_KEYWORDS.get("sports_streaming", []):
        variations.append(f'{asset_title} {keyword}')
        variations.append(f'{base_query} {keyword}')
    
    # Add unauthorized distribution searches
    for keyword in SEARCH_KEYWORDS.get("unauthorized_distribution", []):
        variations.append(f'{asset_title} {keyword}')
    
    # Add league-specific searches
    for league_key in ["soccer", "basketball", "cricket", "american_football", "tennis", "rugby", "motorsports"]:
        for keyword in SEARCH_KEYWORDS.get(league_key, []):
            # If asset_title mentions the league, add variations
            if any(league_term in asset_title.lower() for league_term in keyword.split()):
                variations.append(f'{asset_title} {keyword} stream')
                variations.append(f'{keyword} {asset_title} live')
    
    # Add mirror/repost searches
    for keyword in SEARCH_KEYWORDS.get("mirror", []):
        variations.append(f'{asset_title} {keyword}')
    
    # Add archive/replay searches
    for keyword in SEARCH_KEYWORDS.get("archive", []):
        variations.append(f'{asset_title} {keyword}')
    
    return list(dict.fromkeys(variations))  # Remove duplicates while preserving order


class PlatformConnectorService:
    def __init__(self) -> None:
        self.timeout = httpx.Timeout(20.0, connect=10.0)
        # Initialize text embedding service for semantic matching
        try:
            self.embedding_service = TextEmbeddingService(model_name="all-MiniLM-L6-v2")
            logger.info("Text embedding service initialized for semantic search")
        except Exception as e:
            logger.warning(f"Failed to initialize embedding service: {e}. Falling back to lexical matching.")
            self.embedding_service = None

    async def youtube_search(self, query: str, max_results: int = 10, order: str = "relevance") -> list[dict]:
        if not settings.youtube_api_key:
            raise PermissionError("YOUTUBE_API_KEY is not configured.")

        url = "https://www.googleapis.com/youtube/v3/search"
        params = {
            "part": "snippet",
            "q": query,
            "type": "video",
            "maxResults": max(1, min(max_results, 50)),
            "order": order,
            "key": settings.youtube_api_key,
        }
        async with httpx.AsyncClient(timeout=self.timeout, headers=self._headers()) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
        payload = response.json()
        items = payload.get("items", [])
        return [
            {
                "video_id": item["id"]["videoId"],
                "title": item["snippet"]["title"],
                "channel_title": item["snippet"]["channelTitle"],
                "description": item["snippet"].get("description", ""),
                "published_at": item["snippet"]["publishedAt"],
                "url": f"https://www.youtube.com/watch?v={item['id']['videoId']}",
            }
            for item in items
            if item.get("id", {}).get("videoId")
        ]

    async def fetch_web_document(self, url: str) -> dict:
        async with httpx.AsyncClient(timeout=self.timeout, headers=self._headers(), follow_redirects=True) as client:
            response = await client.get(url)
            response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")
        title = soup.title.string.strip() if soup.title and soup.title.string else None
        description_tag = soup.find("meta", attrs={"name": "description"}) or soup.find(
            "meta", attrs={"property": "og:description"}
        )
        canonical_tag = soup.find("link", attrs={"rel": "canonical"})
        text_str = str(" ".join(soup.stripped_strings))
        return {
            "url": str(response.url),
            "title": title,
            "description": str(description_tag.get("content")) if description_tag else None,
            "canonical_url": str(canonical_tag.get("href")) if canonical_tag else None,
            "text_excerpt": _truncate(text_str, 500) if text_str else None,
        }

    async def discord_channel_messages(self, channel_id: str, limit: int = 20) -> list[dict]:
        if not settings.discord_bot_token:
            raise PermissionError("DISCORD_BOT_TOKEN is not configured.")

        url = f"https://discord.com/api/v10/channels/{channel_id}/messages"
        headers = {**self._headers(), "Authorization": f"Bot {settings.discord_bot_token}"}
        params = {"limit": max(1, min(limit, 100))}
        async with httpx.AsyncClient(timeout=self.timeout, headers=headers) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()

        return [
            {
                "id": item["id"],
                "channel_id": item["channel_id"],
                "author_id": item.get("author", {}).get("id"),
                "content": item.get("content"),
                "timestamp": item["timestamp"],
            }
            for item in response.json()
        ]

    async def telegram_get_updates(self, offset: int | None = None, limit: int = 25, timeout: int = 0) -> list[dict]:
        if not settings.telegram_bot_token:
            raise PermissionError("TELEGRAM_BOT_TOKEN is not configured.")

        url = f"https://api.telegram.org/bot{quote_plus(settings.telegram_bot_token)}/getUpdates"
        params = {"limit": max(1, min(limit, 100)), "timeout": max(0, min(timeout, 50))}
        if offset is not None:
            params["offset"] = offset

        async with httpx.AsyncClient(timeout=self.timeout, headers=self._headers()) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()

        payload = response.json()
        if not payload.get("ok"):
            raise httpx.HTTPStatusError("Telegram returned an unsuccessful response.", request=response.request, response=response)

        results: list[dict] = []
        for item in payload.get("result", []):
            message = item.get("message") or item.get("channel_post") or {}
            chat = message.get("chat") or {}
            results.append(
                {
                    "update_id": item["update_id"],
                    "chat_id": chat.get("id"),
                    "message_id": message.get("message_id"),
                    "text": message.get("text"),
                }
            )
        return results

    async def collect_observations(self, asset: Asset, targets: list[str]) -> list[dict]:
        observations: list[dict] = []
        search_query = f'"{asset.title}" "{asset.rights_owner}"'
        
        for target in targets:
            if target == "youtube":
                if not settings.youtube_api_key:
                    continue
                try:
                    # Standard search
                    videos = await self.youtube_search(search_query, max_results=15)
                    observations.extend(self._youtube_observations(asset, videos))
                    
                    # Deep crawl for related content and playlists
                    deep_videos = await self._youtube_deep_crawl(asset)
                    observations.extend(deep_videos)
                    
                except Exception as exc:
                    logger.warning(f"YouTube search failed for {asset.title}: {exc}")
                    continue
                    
            elif target == "web":
                try:
                    # Deep search with multiple query variations
                    web_results = await self._deep_web_search(asset, max_queries=5)
                    observations.extend(self._web_observations(asset, web_results))
                    
                    # Directly check known piracy sites
                    piracy_results = await self._check_direct_piracy_sites(asset)
                    for result in piracy_results:
                        obs = {
                            "platform": "web",
                            "source_reference": result["url"],
                            "similarity_score": 0.85,  # High confidence for direct site matches
                            "watermark_match_score": 0.0,
                            "ocr_overlap_score": 0.0,
                            "evidence_payload": {
                                "domain": result["domain"],
                                "site_type": "known_piracy_site",
                                "site_name": result.get("site_name", "Unknown"),
                            },
                            "snippet_text": result.get("snippet", "Found on known piracy site"),
                        }
                        observations.append(obs)
                    
                    # Crawl found URLs for mirrors
                    for obs in observations:
                        if obs.get("platform") == "web" and obs.get("similarity_score", 0) > 0.6:
                            try:
                                mirrors = await self._crawl_for_mirrors(obs["source_reference"], max_depth=1)
                                for mirror in mirrors:
                                    obs_mirror = {
                                        "platform": "web",
                                        "source_reference": mirror["url"],
                                        "similarity_score": 0.75,
                                        "watermark_match_score": 0.0,
                                        "ocr_overlap_score": 0.0,
                                        "evidence_payload": {
                                            "domain": mirror["domain"],
                                            "mirror_of": obs["source_reference"],
                                            "link_text": mirror["link_text"],
                                        },
                                        "snippet_text": f"Mirror found: {mirror['link_text']}",
                                    }
                                    observations.append(obs_mirror)
                            except Exception:
                                pass
                                
                except Exception as exc:
                    logger.warning(f"Web search failed for {asset.title}: {exc}")
                    
            elif target == "telegram":
                if not settings.telegram_bot_token:
                    continue
                try:
                    tg_updates = await self.telegram_get_updates(limit=200)  # Increased from 25 to 200
                    for update in tg_updates:
                        if update.get("text"):
                            text = update["text"].lower()
                            # Score using hash-based fingerprinting and text matching
                            content_hash = _calculate_content_hash(update["text"])
                            text_match_score = self._calculate_text_similarity(asset.title, text)
                            
                            # Check for piracy keywords - sports-focused list
                            piracy_keywords = _get_piracy_keywords()
                            has_piracy_keywords = any(
                                keyword in text 
                                for keyword in piracy_keywords
                            )
                            
                            # LOWERED THRESHOLD from 0.1 to 0.01 to catch more matches
                            if text_match_score > 0.01 or has_piracy_keywords:
                                observations.append({
                                    "platform": "telegram",
                                    "source_reference": f"tg_chat_{update['chat_id']}_msg_{update['message_id']}",
                                    "similarity_score": min(0.85, text_match_score + (0.25 if has_piracy_keywords else 0)),  # Increased boost from 0.15 to 0.25
                                    "watermark_match_score": 0.0,
                                    "ocr_overlap_score": text_match_score * 0.7,
                                    "evidence_payload": {
                                        "message_id": str(update["message_id"]),
                                        "chat_id": str(update["chat_id"]),
                                        "content_hash": content_hash,
                                        "has_suspicious_keywords": has_piracy_keywords,
                                    },
                                    "snippet_text": _truncate(str(update["text"]), 200)
                                })
                except Exception as exc:
                    logger.warning(f"Telegram search failed: {exc}")
                    
            elif target == "discord":
                if not settings.discord_bot_token:
                    continue
                try:
                    channel_id = getattr(settings, "discord_monitor_channel_id", None)
                    if channel_id:
                        messages = await self.discord_channel_messages(channel_id, limit=200)  # Increased from 50 to 200
                        for msg in messages:
                            if msg.get("content"):
                                text = msg["content"].lower()
                                content_hash = _calculate_content_hash(msg["content"])
                                text_match_score = self._calculate_text_similarity(asset.title, text)
                                
                                # Check for suspicious links and files - expanded patterns
                                has_links = any(pattern in text for pattern in ['http://', 'https://', '.zip', '.rar', '.7z', '.torrent', '|', 'mega.nz', 'drive.google'])
                                piracy_keywords = _get_piracy_keywords()
                                has_piracy_keywords = any(
                                    keyword in text 
                                    for keyword in piracy_keywords
                                )
                                
                                # LOWERED THRESHOLD from 0.1 to 0.01 to catch more matches
                                if text_match_score > 0.01 or has_piracy_keywords or has_links:
                                    observations.append({
                                        "platform": "discord",
                                        "source_reference": f"discord_{msg['channel_id']}_msg_{msg['id']}",
                                        "similarity_score": min(0.85, text_match_score + (0.25 if has_piracy_keywords else 0) + (0.15 if has_links else 0)),  # Increased boosts, added link boost
                                        "watermark_match_score": 0.0,
                                        "ocr_overlap_score": text_match_score * 0.7,
                                        "evidence_payload": {
                                            "channel_id": str(msg["channel_id"]),
                                            "message_id": str(msg["id"]),
                                            "author_id": str(msg.get("author_id", "unknown")),
                                            "content_hash": content_hash,
                                            "has_links": has_links,
                                            "has_suspicious_keywords": has_piracy_keywords,
                                        },
                                        "snippet_text": _truncate(str(msg["content"]), 200)
                                    })
                except Exception as exc:
                    logger.warning(f"Discord search failed: {exc}")
        
        logger.info(f"[Observations] Collected {len(observations)} observations for {asset.title}")
        return observations

    async def _web_search(self, query: str, max_results: int = 10) -> list[dict]:
        """
        Perform comprehensive web search with pagination and deep crawling.
        Returns all matching results from multiple pages.
        """
        all_results = []
        pages_to_check = 3  # Check first 3 pages for comprehensive coverage
        results_per_page = max(5, max_results // pages_to_check)
        
        for page in range(pages_to_check):
            try:
                page_results = await self._web_search_page(query, page=page, max_results=results_per_page)
                all_results.extend(page_results)
                
                if len(all_results) >= max_results:
                    break
                    
            except Exception as exc:
                logger.warning(f"Web search page {page} failed: {exc}")
                continue
        
        # Remove duplicates by URL
        unique_urls = {}
        for result in all_results:
            if result["url"] not in unique_urls:
                unique_urls[result["url"]] = result
        
        return list(unique_urls.values())[:max_results]
    
    async def _web_search_page(self, query: str, page: int = 0, max_results: int = 5) -> list[dict]:
        """Search a specific page of DuckDuckGo results."""
        offset = page * 30  # DuckDuckGo uses 30 results per page
        url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}&s={offset}"
        
        async with httpx.AsyncClient(timeout=self.timeout, headers=self._headers()) as client:
            response = await client.get(url)
            response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")
        results = []
        
        for snippet in soup.select(".result"):
            link = snippet.select_one(".result__a")
            snippet_text = snippet.select_one(".result__snippet")
            if not link or not link.get("href"):
                continue
                
            result_url = link.get("href")
            results.append({
                "title": link.get_text(strip=True),
                "url": result_url,
                "snippet": snippet_text.get_text(strip=True) if snippet_text else "",
                "domain": _get_domain(result_url),
            })
            
            if len(results) >= max_results:
                break

        return results
    
    async def _deep_web_search(self, asset: Asset, max_queries: int = 5) -> list[dict]:
        """
        Perform deep search using multiple keyword variations for comprehensive coverage.
        """
        all_results = []
        base_query = f'"{asset.title}" "{asset.rights_owner}"'
        
        # Generate search variations
        search_queries = _generate_search_variations(base_query, asset.title)[:max_queries]
        
        for query in search_queries:
            try:
                results = await self._web_search(query, max_results=5)
                all_results.extend(results)
                logger.info(f"[DeepSearch] Query '{query}' returned {len(results)} results")
            except Exception as exc:
                logger.warning(f"[DeepSearch] Query '{query}' failed: {exc}")
                continue
        
        # Deduplicate
        unique_urls = {}
        for result in all_results:
            if result["url"] not in unique_urls:
                unique_urls[result["url"]] = result
        
        return list(unique_urls.values())
    
    async def _crawl_for_mirrors(self, found_url: str, max_depth: int = 2) -> list[dict]:
        """
        Crawl a found URL and follow links to detect mirrors and copies.
        Limited depth to avoid excessive crawling.
        """
        mirrors = []
        visited = {found_url}
        to_visit = [found_url]
        depth = 0
        
        while to_visit and depth < max_depth:
            url = to_visit.pop(0)
            depth += 1
            
            try:
                async with httpx.AsyncClient(timeout=self.timeout, headers=self._headers(), follow_redirects=True) as client:
                    response = await client.get(url)
                    response.raise_for_status()
                
                soup = BeautifulSoup(response.text, "html.parser")
                
                # Look for suspicious links
                for link in soup.find_all('a', href=True):
                    href = link.get('href')
                    if not href or href in visited:
                        continue
                    
                    # Resolve relative URLs
                    if href.startswith('/'):
                        href = f"{urlparse(url).scheme}://{urlparse(url).netloc}{href}"
                    elif not href.startswith('http'):
                        continue
                    
                    visited.add(href)
                    
                    # Check if it's a mirror/suspicious
                    link_domain = _get_domain(href).lower()
                    link_text = link.get_text(strip=True).lower()
                    
                    if (_is_piracy_site(link_domain) or 
                        any(keyword in link_text for keyword in ['mirror', 'backup', 'alternative', 'download'])):
                        mirrors.append({
                            "url": href,
                            "source": url,
                            "link_text": link_text,
                            "domain": link_domain,
                        })
                        
                        if len(to_visit) < 10:  # Limit exploration
                            to_visit.append(href)
            
            except Exception as exc:
                logger.warning(f"[MirrorCrawl] Failed to crawl {url}: {exc}")
                continue
        
        return mirrors
    
    async def _check_direct_piracy_sites(self, asset: Asset) -> list[dict]:
        """
        Directly check known piracy sites for the asset.
        More efficient than general web search.
        """
        results = []
        query = f"{asset.title} {asset.rights_owner}"
        
        # Check specific known sites
        piracy_checks = [
            ("https://thepiratebay.org/search.php?q={}", "TPB"),
            ("https://yify-movies.cc/?s={}", "YIFY"),
            ("https://1337x.to/search/{}/1/", "1337x"),
        ]
        
        for url_template, site_name in piracy_checks:
            try:
                search_url = url_template.format(quote_plus(query))
                async with httpx.AsyncClient(timeout=self.timeout, headers=self._headers(), follow_redirects=True) as client:
                    response = await client.get(search_url)
                    
                    if response.status_code == 200:
                        soup = BeautifulSoup(response.text, "html.parser")
                        
                        # Look for actual content (varies by site structure)
                        if soup.find(text=True):  # Site returned content
                            results.append({
                                "url": search_url,
                                "domain": _get_domain(search_url),
                                "title": f"Found on {site_name}",
                                "snippet": f"Asset potentially available on {site_name}",
                                "is_piracy_site": True,
                                "site_name": site_name,
                            })
                            logger.info(f"[DirectCheck] Found potential content on {site_name}")
            except Exception as exc:
                logger.debug(f"[DirectCheck] {site_name} check failed: {exc}")
                continue
        
        return results

    def _web_observations(self, asset: Asset, results: list[dict]) -> list[dict]:
        title_words = {word.lower() for word in asset.title.split() if word.strip()}
        observations: list[dict] = []
        for item in results:
            observed_words = set(item["title"].lower().split())
            lexical_overlap = len(title_words & observed_words) / max(1, len(title_words))
            
            # Skip results with no relevance
            if lexical_overlap <= 0:
                continue
            
            domain = item.get("domain", "").lower()
            is_piracy = _is_piracy_site(domain)
            
            # Base similarity score from lexical overlap
            base_similarity = min(0.99, 0.3 + lexical_overlap)
            
            # Boost score for piracy sites or suspicious indicators
            if is_piracy or any(keyword in item["title"].lower() 
                               for keyword in ["free", "watch", "download", "stream"]):
                base_similarity = min(0.99, base_similarity + 0.15)
            
            # Calculate watermark score based on piracy indicators
            watermark_score = 0.0
            if is_piracy:
                watermark_score = min(0.95, 0.3 + lexical_overlap * 0.7)
            
            observations.append({
                "platform": "web",
                "source_reference": item["url"],
                "similarity_score": int(float(base_similarity) * 1000 + 0.5) / 1000.0,
                "watermark_match_score": int(float(watermark_score) * 1000 + 0.5) / 1000.0,
                "ocr_overlap_score": int(float(min(0.95, lexical_overlap)) * 1000 + 0.5) / 1000.0,
                "evidence_payload": {
                    "domain": item["domain"],
                    "title": item["title"],
                    "is_piracy_site": is_piracy,
                },
                "snippet_text": item["snippet"],
            })
        return observations

    def _youtube_observations(self, asset: Asset, results: list[dict]) -> list[dict]:
        title_words = {word.lower() for word in asset.title.split() if word.strip()}
        observations: list[dict] = []
        for item in results:
            observed_words = set(item["title"].lower().split())
            lexical_overlap = len(title_words & observed_words) / max(1, len(title_words))
            if lexical_overlap <= 0:
                continue
            
            # Hash the video metadata for fingerprinting
            content_hash = _calculate_content_hash(
                f"{item['video_id']}_{item['title']}_{item['channel_title']}"
            )
            
            observations.append({
                "platform": "youtube",
                "source_reference": item["url"],
                "similarity_score": int(float(min(0.99, 0.3 + lexical_overlap)) * 1000 + 0.5) / 1000.0,
                "watermark_match_score": 0.0,
                "ocr_overlap_score": int(float(min(0.95, lexical_overlap)) * 1000 + 0.5) / 1000.0,
                "evidence_payload": {
                    "video_id": item["video_id"],
                    "channel": item["channel_title"],
                    "title": item["title"],
                    "content_hash": content_hash,
                    "published_at": item.get("published_at"),
                },
                "snippet_text": item["description"],
            })
        return observations
    
    async def _youtube_deep_crawl(self, asset: Asset) -> list[dict]:
        """
        Deep crawl YouTube for related content, playlists, and channels.
        Finds reuploads and mirrors.
        """
        if not settings.youtube_api_key:
            return []
        
        observations = []
        try:
            # Search for variations (e.g., "Movie Name full", "Movie Name HD", etc.)
            search_variations = [
                f'{asset.title} full',
                f'{asset.title} HD',
                f'{asset.title} complete',
                f'{asset.title} watch',
            ]
            
            for query in search_variations:
                try:
                    videos = await self.youtube_search(query, max_results=5)
                    obs = self._youtube_observations(asset, videos)
                    observations.extend(obs)
                except Exception as exc:
                    logger.debug(f"YouTube variation search '{query}' failed: {exc}")
                    continue
        
        except Exception as exc:
            logger.warning(f"YouTube deep crawl failed: {exc}")
        
        return observations

    def _calculate_text_similarity(self, query: str, text: str) -> float:
        """
        Calculate semantic similarity between query and text using embeddings.
        Falls back to lexical matching if embedding service unavailable.
        
        Returns a score from 0.0 to 1.0 based on semantic similarity.
        """
        if not query or not text:
            return 0.0
        
        # Try embedding-based similarity first
        if self.embedding_service:
            try:
                similarity = self.embedding_service.semantic_similarity(query, text)
                # embeddings return [0,1] score, cap at 0.7 for text-based matches
                return min(0.7, float(similarity))
            except Exception as e:
                logger.debug(f"Embedding similarity failed: {e}. Falling back to lexical matching.")
        
        # Fallback: lexical word overlap matching
        query_words = {word.lower() for word in query.split() if word.strip()}
        text_words = {word.lower() for word in text.split() if word.strip()}
        
        if not query_words:
            return 0.0
        
        overlap = len(query_words & text_words)
        similarity = overlap / len(query_words)
        
        return min(0.7, similarity)

    def _headers(self) -> dict[str, str]:
        return {"User-Agent": settings.web_user_agent}
