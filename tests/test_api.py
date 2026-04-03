from src.tasks.pipeline import run_scan_pipeline_task


def test_asset_scan_and_incident_flow(client):
    asset_response = client.post(
        "/api/v1/assets/upload",
        json={
            "asset_key": "AG-MOV-001",
            "title": "Launch Trailer",
            "rights_owner": "Studio Prime",
            "source_uri": "s3://media/launch-trailer.mp4",
            "content_type": "video/mp4",
            "watermark_profile": "premium-release",
            "watermark_strength": 0.85,
            "metadata_json": {"season": 1, "territory": "global"},
        },
    )
    assert asset_response.status_code == 201
    asset_id = asset_response.json()["id"]

    scan_response = client.post(
        "/api/v1/scans",
        json={"asset_id": asset_id, "targets": ["web", "telegram"], "priority": "high"},
    )
    assert scan_response.status_code == 201
    scan_id = scan_response.json()["id"]

    pipeline_result = run_scan_pipeline_task(scan_id)
    assert pipeline_result["status"] == "completed"

    incidents_response = client.get("/api/v1/incidents")
    assert incidents_response.status_code == 200
    incidents = incidents_response.json()
    assert len(incidents) >= 1

    action_response = client.post(
        "/api/v1/incidents/respond",
        json={"incident_id": incidents[0]["id"], "action": "generate_takedown", "include_evidence": True},
    )
    assert action_response.status_code == 201
    assert action_response.json()["action_type"] == "generate_takedown"


def test_stream_manifest_and_rebroadcast_flow(client, monkeypatch):
    class MockResponse:
        def __init__(self, text, url="https://mirror.example/test", headers=None):
            self.text = text
            self.url = url
            self.headers = headers or {}
            self.request = None

        def raise_for_status(self):
            return None

    async def fake_get(self, url, *args, **kwargs):
        if str(url).endswith(".m3u8"):
            return MockResponse(
                "#EXTM3U\n#EXT-X-MEDIA-SEQUENCE:42\n#EXTINF:6.0,\nsegment42.ts\n#EXTINF:6.0,\nsegment43.ts\n",
                url=str(url),
                headers={"etag": "manifest-1"},
            )
        return MockResponse(
            "<html><head><title>Watch live Team A vs Team B</title></head>"
            "<body><a href='https://mirror.example/live/stream.m3u8'>player</a>live stream</body></html>",
            url=str(url),
        )

    monkeypatch.setattr("httpx.AsyncClient.get", fake_get)

    asset_response = client.post(
        "/api/v1/assets/upload",
        json={
            "asset_key": "AG-SPORT-001",
            "title": "Team A vs Team B",
            "rights_owner": "SportsNet",
            "source_uri": "s3://media/team-a-vs-team-b.mp4",
            "content_type": "video/mp4",
            "watermark_profile": "sports-live",
            "watermark_strength": 0.9,
            "metadata_json": {"sport": "cricket"},
        },
    )
    asset_id = asset_response.json()["id"]

    event_response = client.post(
        "/api/v1/streams/events",
        json={
            "asset_id": asset_id,
            "event_key": "MATCH-001",
            "title": "Team A vs Team B",
            "sport": "cricket",
            "competition": "Premier League",
            "home_team": "Team A",
            "away_team": "Team B",
            "start_time": "2026-04-01T18:00:00Z",
            "rights_metadata": {"territories": ["IN"], "window": "live"},
        },
    )
    assert event_response.status_code == 201
    event_id = event_response.json()["id"]

    session_response = client.post(
        "/api/v1/streams/sessions",
        json={
            "event_id": event_id,
            "session_key": "SESSION-001",
            "manifest_url": "https://cdn.example/live/master.m3u8",
            "manifest_type": "hls",
            "drm_protected": False,
        },
    )
    assert session_response.status_code == 201
    session_id = session_response.json()["id"]

    poll_response = client.post(f"/api/v1/streams/sessions/{session_id}/poll")
    assert poll_response.status_code == 200
    assert poll_response.json()["new_segments"] == 2

    segments_response = client.get(f"/api/v1/streams/sessions/{session_id}/segments")
    assert segments_response.status_code == 200
    assert len(segments_response.json()) == 2

    scan_response = client.post(
        "/api/v1/streams/rebroadcast-scans",
        json={"event_id": event_id, "target_url": "https://mirror.example/watch/team-a-team-b"},
    )
    assert scan_response.status_code == 201
    scan_id = scan_response.json()["id"]

    run_response = client.post(f"/api/v1/streams/rebroadcast-scans/{scan_id}/run")
    assert run_response.status_code == 200
    assert run_response.json()["status"] == "completed"

    candidates_response = client.get(f"/api/v1/streams/rebroadcast-scans/{scan_id}/candidates")
    assert candidates_response.status_code == 200
    assert len(candidates_response.json()) >= 1
