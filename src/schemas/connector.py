from pydantic import BaseModel, HttpUrl


class YouTubeSearchRequest(BaseModel):
    query: str
    max_results: int = 10
    order: str = "relevance"


class YouTubeVideoRead(BaseModel):
    video_id: str
    title: str
    channel_title: str
    description: str
    published_at: str
    url: str


class WebFetchRequest(BaseModel):
    url: HttpUrl


class WebDocumentRead(BaseModel):
    url: str
    title: str | None = None
    description: str | None = None
    canonical_url: str | None = None
    text_excerpt: str | None = None


class DiscordChannelRequest(BaseModel):
    channel_id: str
    limit: int = 20


class DiscordMessageRead(BaseModel):
    id: str
    channel_id: str
    author_id: str | None = None
    content: str | None = None
    timestamp: str


class TelegramUpdatesRequest(BaseModel):
    offset: int | None = None
    limit: int = 25
    timeout: int = 0


class TelegramUpdateRead(BaseModel):
    update_id: int
    chat_id: int | None = None
    message_id: int | None = None
    text: str | None = None
