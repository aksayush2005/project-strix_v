from fastapi import APIRouter, HTTPException, status

from src.schemas.connector import (
    DiscordChannelRequest,
    DiscordMessageRead,
    TelegramUpdateRead,
    TelegramUpdatesRequest,
    WebDocumentRead,
    WebFetchRequest,
    YouTubeSearchRequest,
    YouTubeVideoRead,
)
from src.services.platforms.connectors import PlatformConnectorService

router = APIRouter()


@router.post("/youtube/search", response_model=list[YouTubeVideoRead])
async def youtube_search(payload: YouTubeSearchRequest) -> list[YouTubeVideoRead]:
    return await PlatformConnectorService().youtube_search(payload.query, payload.max_results, payload.order)


@router.post("/web/fetch", response_model=WebDocumentRead)
async def web_fetch(payload: WebFetchRequest) -> WebDocumentRead:
    return await PlatformConnectorService().fetch_web_document(str(payload.url))


@router.post("/discord/channel-messages", response_model=list[DiscordMessageRead])
async def discord_channel_messages(payload: DiscordChannelRequest) -> list[DiscordMessageRead]:
    try:
        return await PlatformConnectorService().discord_channel_messages(payload.channel_id, payload.limit)
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/telegram/updates", response_model=list[TelegramUpdateRead])
async def telegram_updates(payload: TelegramUpdatesRequest) -> list[TelegramUpdateRead]:
    try:
        return await PlatformConnectorService().telegram_get_updates(
            offset=payload.offset,
            limit=payload.limit,
            timeout=payload.timeout,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
