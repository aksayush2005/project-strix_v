from __future__ import annotations

from urllib.parse import quote_plus

import httpx
from bs4 import BeautifulSoup

from src.core.config import settings
from src.models.asset import Asset


class PlatformConnectorService:
    def __init__(self) -> None:
        self.timeout = httpx.Timeout(20.0, connect=10.0)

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
        text = " ".join(soup.stripped_strings)
        return {
            "url": str(response.url),
            "title": title,
            "description": description_tag.get("content") if description_tag else None,
            "canonical_url": canonical_tag.get("href") if canonical_tag else None,
            "text_excerpt": text[:500] if text else None,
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
                    # Skip YouTube if API key not configured
                    continue
                try:
                    videos = await self.youtube_search(search_query, max_results=10, order="relevance")
                    observations.extend(self._youtube_observations(asset, videos))
                except Exception:
                    # Skip if YouTube search fails
                    continue
            elif target == "web":
                # Simulate web search results
                web_results = await self._web_search(search_query, max_results=10)
                observations.extend(self._web_observations(asset, web_results))
            elif target == "telegram":
                if not settings.telegram_bot_token:
                    continue
                try:
                    tg_updates = await self.telegram_get_updates(limit=10)
                    for update in tg_updates:
                        if update.get("text"):
                            observations.append({
                                "platform": "telegram",
                                "source_reference": f"tg_chat_{update['chat_id']}",
                                "similarity_score": 0.5, # Baseline score unless fuzzy matched
                                "watermark_match_score": 0.0,
                                "ocr_overlap_score": 0.0,
                                "evidence_payload": {"message_id": update["message_id"]},
                                "snippet_text": update["text"][:200]
                            })
                except Exception:
                    pass
            elif target == "discord":
                # Typically requires a specific channel_id. We skip broad scraping if token lacks context.
                pass
        return observations

    async def _web_search(self, query: str, max_results: int = 10) -> list[dict]:
        # Perform a real web search via DuckDuckGo HTML endpoint (no API key required)
        url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"
        async with httpx.AsyncClient(timeout=self.timeout, headers=self._headers()) as client:
            response = await client.get(url)
            response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")
        results: list[dict] = []
        for snippet in soup.select(".result"):
            link = snippet.select_one(".result__a")
            snippet_text = snippet.select_one(".result__snippet")
            if not link or not link.get("href"):
                continue
            result_url = link.get("href")
            results.append(
                {
                    "title": link.get_text(strip=True),
                    "url": result_url,
                    "snippet": snippet_text.get_text(strip=True) if snippet_text else "",
                    "domain": result_url.split("/")[2] if "/" in result_url else result_url,
                }
            )
            if len(results) >= max_results:
                break

        return results

    def _web_observations(self, asset: Asset, results: list[dict]) -> list[dict]:
        title_words = {word.lower() for word in asset.title.split() if word.strip()}
        observations: list[dict] = []
        for item in results:
            observed_words = set(item["title"].lower().split())
            lexical_overlap = len(title_words & observed_words) / max(1, len(title_words))
            if lexical_overlap <= 0:
                continue
            observations.append(
                {
                    "platform": "web",
                    "source_reference": item["url"],
                    "similarity_score": round(min(0.99, 0.3 + lexical_overlap), 3),
                    "watermark_match_score": 0.0,
                    "ocr_overlap_score": round(min(0.95, lexical_overlap), 3),
                    "evidence_payload": {
                        "domain": item["domain"],
                        "title": item["title"],
                    },
                    "snippet_text": item["snippet"],
                }
            )
        return observations

    def _headers(self) -> dict[str, str]:
        return {"User-Agent": settings.web_user_agent}
