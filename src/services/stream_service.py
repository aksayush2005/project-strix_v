import hashlib
import re
import xml.etree.ElementTree as ET
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from src.core.config import settings
from src.models.asset import Asset
from src.models.incident import Evidence, Incident
from src.models.policy import PolicySnapshot
from src.models.stream import RebroadcastCandidate, RebroadcastScan, StreamEvent, StreamSegment, StreamSession
from src.schemas.stream import RebroadcastScanCreate, StreamEventCreate, StreamSessionCreate


class StreamService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.timeout = httpx.Timeout(20.0, connect=10.0)

    def create_event(self, payload: StreamEventCreate) -> StreamEvent:
        asset = self.db.query(Asset).filter(Asset.id == payload.asset_id).first()
        if not asset:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset does not exist")

        event = StreamEvent(**payload.model_dump())
        self.db.add(event)
        self.db.commit()
        self.db.refresh(event)
        return event

    def list_events(self) -> list[StreamEvent]:
        return self.db.query(StreamEvent).order_by(StreamEvent.created_at.desc()).all()

    def create_session(self, payload: StreamSessionCreate) -> StreamSession:
        event = self.db.query(StreamEvent).filter(StreamEvent.id == payload.event_id).first()
        if not event:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stream event does not exist")

        manifest_type = payload.manifest_type.lower()
        if manifest_type not in {"hls", "dash"}:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="manifest_type must be hls or dash")

        session = StreamSession(
            event_id=payload.event_id,
            session_key=payload.session_key,
            manifest_url=str(payload.manifest_url),
            manifest_type=manifest_type,
            drm_protected=payload.drm_protected,
            session_metadata=payload.session_metadata,
        )
        self.db.add(session)
        self.db.commit()
        self.db.refresh(session)
        return session

    def list_sessions(self, event_id: int | None = None) -> list[StreamSession]:
        query = self.db.query(StreamSession)
        if event_id is not None:
            query = query.filter(StreamSession.event_id == event_id)
        return query.order_by(StreamSession.created_at.desc()).all()

    def get_rebroadcast_scan(self, scan_id: int) -> RebroadcastScan | None:
        return self.db.query(RebroadcastScan).filter(RebroadcastScan.id == scan_id).first()

    async def poll_manifest(self, session_id: int) -> dict:
        session = self.db.query(StreamSession).filter(StreamSession.id == session_id).first()
        if not session:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stream session not found")

        async with httpx.AsyncClient(timeout=self.timeout, headers=self._headers(), follow_redirects=True) as client:
            response = await client.get(session.manifest_url)
            response.raise_for_status()

        content = response.text
        manifest_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
        segments = self._parse_manifest(session.manifest_type, session.manifest_url, content)
        known = {
            (segment.sequence_number, segment.segment_url)
            for segment in self.db.query(StreamSegment).filter(StreamSegment.session_id == session.id).all()
        }

        new_segments = 0
        latest_sequence = session.latest_sequence
        for segment in segments:
            key = (segment["sequence_number"], segment["segment_url"])
            if key in known:
                continue
            self.db.add(StreamSegment(session_id=session.id, **segment))
            new_segments += 1
            latest_sequence = segment["sequence_number"]

        session.last_manifest_etag = response.headers.get("etag")
        session.last_manifest_hash = manifest_hash
        session.latest_sequence = latest_sequence
        session.status = "active"
        self.db.commit()

        return {
            "session_id": session.id,
            "manifest_type": session.manifest_type,
            "new_segments": new_segments,
            "latest_sequence": session.latest_sequence,
            "status": session.status,
        }

    def list_segments(self, session_id: int) -> list[StreamSegment]:
        return (
            self.db.query(StreamSegment)
            .filter(StreamSegment.session_id == session_id)
            .order_by(StreamSegment.sequence_number.desc())
            .all()
        )

    def create_rebroadcast_scan(self, payload: RebroadcastScanCreate) -> RebroadcastScan:
        event = self.db.query(StreamEvent).filter(StreamEvent.id == payload.event_id).first()
        if not event:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stream event does not exist")

        scan = RebroadcastScan(event_id=payload.event_id, target_url=str(payload.target_url))
        self.db.add(scan)
        self.db.commit()
        self.db.refresh(scan)
        return scan

    async def run_rebroadcast_scan(self, scan_id: int) -> dict:
        scan = self.db.query(RebroadcastScan).filter(RebroadcastScan.id == scan_id).first()
        if not scan:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rebroadcast scan not found")

        event = self.db.query(StreamEvent).filter(StreamEvent.id == scan.event_id).first()
        policy = self.db.query(PolicySnapshot).filter(PolicySnapshot.is_active.is_(True)).first()
        if not event or not policy:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing stream event or active policy")

        async with httpx.AsyncClient(timeout=self.timeout, headers=self._headers(), follow_redirects=True) as client:
            response = await client.get(scan.target_url)
            response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")
        page_title = soup.title.string.strip() if soup.title and soup.title.string else ""
        page_text = " ".join(soup.stripped_strings).lower()
        links = [
            urljoin(str(response.url), str(href))
            for element in soup.find_all("a")
            if (href := getattr(element, "attrs", {}).get("href"))
        ]

        indicators = self._detect_rebroadcast_indicators(event, page_title.lower(), page_text, links)
        for indicator in indicators:
            self.db.add(RebroadcastCandidate(scan_id=scan.id, **indicator))

        summary = f"Found {len(indicators)} rebroadcast indicators on target page."
        scan.status = "completed"
        scan.findings_summary = summary
        scan.scan_metadata = {"resolved_url": str(response.url), "candidate_count": len(indicators)}
        self.db.commit()

        if indicators:
            top_confidence = max(item["confidence"] for item in indicators)
            incident = Incident(
                asset_id=event.asset_id,
                status="open",
                infringement_confidence=top_confidence,
                urgency_score=min(1.0, top_confidence + 0.15),
                attack_type="rebroadcast_page",
                attribution_hypothesis=f"Mirror or rebroadcast page detected at {response.url}",
                summary=summary,
                decision_payload={
                    "event_key": event.event_key,
                    "target_url": scan.target_url,
                    "candidate_count": len(indicators),
                    "policy_threshold": policy.confidence_threshold,
                },
            )
            self.db.add(incident)
            self.db.commit()
            self.db.refresh(incident)

            for indicator in indicators:
                self.db.add(
                    Evidence(
                        incident_id=incident.id,
                        evidence_type="rebroadcast-indicator",
                        location=indicator["url"],
                        confidence=indicator["confidence"],
                        payload=indicator["payload"],
                    )
                )
            self.db.commit()

        return {"scan_id": scan.id, "status": scan.status, "candidates": len(indicators)}

    def list_rebroadcast_candidates(self, scan_id: int) -> list[RebroadcastCandidate]:
        return (
            self.db.query(RebroadcastCandidate)
            .filter(RebroadcastCandidate.scan_id == scan_id)
            .order_by(RebroadcastCandidate.confidence.desc())
            .all()
        )

    def _parse_manifest(self, manifest_type: str, manifest_url: str, content: str) -> list[dict]:
        if manifest_type == "hls":
            return self._parse_hls_manifest(manifest_url, content)
        return self._parse_dash_manifest(manifest_url, content)

    def _parse_hls_manifest(self, manifest_url: str, content: str) -> list[dict]:
        segments: list[dict] = []
        sequence = 0
        media_sequence = 0
        pending_duration = 0.0
        pending_range = None
        for raw_line in content.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            if line.startswith("#EXT-X-MEDIA-SEQUENCE:"):
                media_sequence = int(line.split(":", 1)[1])
                sequence = media_sequence
            elif line.startswith("#EXTINF:"):
                pending_duration = float(line.split(":", 1)[1].split(",", 1)[0])
            elif line.startswith("#EXT-X-BYTERANGE:"):
                pending_range = line.split(":", 1)[1]
            elif not line.startswith("#"):
                segments.append(
                    {
                        "sequence_number": sequence,
                        "segment_url": urljoin(manifest_url, line),
                        "duration_seconds": pending_duration,
                        "byte_range": pending_range,
                        "codec": None,
                        "fingerprint_hint": self._fingerprint_hint(line),
                        "segment_metadata": {"source": "hls"},
                    }
                )
                sequence += 1
                pending_duration = 0.0
                pending_range = None
        return segments

    def _parse_dash_manifest(self, manifest_url: str, content: str) -> list[dict]:
        root = ET.fromstring(content)
        ns = {"mpd": "urn:mpeg:dash:schema:mpd:2011"}
        segments: list[dict] = []
        sequence = 0
        for template in root.findall(".//mpd:SegmentTemplate", ns):
            media = template.attrib.get("media")
            duration = float(template.attrib.get("duration", "0"))
            timescale = float(template.attrib.get("timescale", "1"))
            init = template.attrib.get("initialization")
            codec = None
            rep = template.find("../..")
            if rep is not None:
                codec = rep.attrib.get("codecs")
            if media:
                segment_url = urljoin(manifest_url, media.replace("$Number$", "1"))
                segments.append(
                    {
                        "sequence_number": sequence,
                        "segment_url": segment_url,
                        "duration_seconds": round(duration / timescale, 3) if timescale else 0.0,
                        "byte_range": None,
                        "codec": codec,
                        "fingerprint_hint": self._fingerprint_hint(media),
                        "segment_metadata": {"source": "dash", "initialization": init},
                    }
                )
                sequence += 1
        return segments

    def _detect_rebroadcast_indicators(self, event: StreamEvent, title: str, text: str, links: list[str]) -> list[dict]:
        markers = [
            ("watch live", 0.52),
            ("live stream", 0.58),
            ("m3u8", 0.88),
            (".mpd", 0.88),
            ("embedded player", 0.41),
            ("ace stream", 0.92),
            ("stream now", 0.5),
        ]
        event_tokens = {
            token.lower()
            for token in [event.home_team, event.away_team, event.competition, event.sport, event.title]
            if token
        }
        indicators: list[dict] = []

        for phrase, score in markers:
            if phrase in text or phrase in title:
                indicators.append(
                    {
                        "url": "",
                        "title": event.title,
                        "indicator": phrase,
                        "confidence": score,
                        "payload": {"source": "page_text"},
                    }
                )

        for link in links:
            lowered = link.lower()
            confidence = 0.0
            if lowered.endswith(".m3u8") or ".m3u8?" in lowered:
                confidence = 0.97
            elif lowered.endswith(".mpd") or ".mpd?" in lowered:
                confidence = 0.97
            elif any(word in lowered for word in ("stream", "watch", "live", "player")):
                confidence = 0.55

            if confidence > 0:
                title_match = any(re.sub(r"\s+", "-", token) in lowered or token in text for token in event_tokens)
                if title_match:
                    confidence = min(0.99, confidence + 0.08)
                indicators.append(
                    {
                        "url": link,
                        "title": event.title,
                        "indicator": "rebroadcast_link",
                        "confidence": round(confidence, 3),
                        "payload": {"source": "href"},
                    }
                )
        return indicators

    def _fingerprint_hint(self, value: str) -> str:
        return hashlib.sha1(value.encode("utf-8")).hexdigest()[:16]

    def _headers(self) -> dict[str, str]:
        return {"User-Agent": settings.web_user_agent}
