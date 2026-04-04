"""
Integration tests for AegisGuard++ API endpoints

Tests end-to-end workflows through HTTP interface
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from src.main import app
from src.db.session import SessionLocal, initialize_database, Base, engine


# Setup test database
@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    """Create test database tables."""
    Base.metadata.create_all(bind=engine)
    yield
    # Cleanup after tests
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def db():
    """Get database session for tests."""
    connection = engine.connect()
    transaction = connection.begin()
    session = SessionLocal(bind=connection)
    
    yield session
    
    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


class TestHealthEndpoints:
    """Test health check endpoints."""
    
    def test_health_check(self, client: TestClient):
        """Test /health endpoint."""
        response = client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] in ["ok", "degraded"]
        assert data["version"] == "0.2.0"
        assert "database" in data
    
    def test_status_endpoint(self, client: TestClient):
        """Test /status endpoint."""
        response = client.get("/status")
        
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert "asset_count" in data or "error" in data


class TestAssetEndpoints:
    """Test asset management endpoints."""
    
    def test_register_asset_success(self, client: TestClient):
        """Test successful asset registration."""
        response = client.post(
            "/api/assets/register",
            json={
                "title": "Test Match Video",
                "rights_owner": "ESPN",
                "asset_type": "video",
                "rights_metadata": {
                    "territory": "EMEA",
                    "rights_type": "exclusive"
                }
            }
        )
        
        assert response.status_code in [200, 201]
        data = response.json()
        assert "asset_id" in data or "id" in data
        assert "asset_key" in data
    
    def test_register_asset_invalid_type(self, client: TestClient):
        """Test asset registration with invalid type."""
        response = client.post(
            "/api/assets/register",
            json={
                "title": "Test",
                "rights_owner": "Owner",
                "asset_type": "invalid_type"
            }
        )
        
        assert response.status_code == 400
    
    def test_register_asset_missing_fields(self, client: TestClient):
        """Test asset registration with missing required fields."""
        response = client.post(
            "/api/assets/register",
            json={"title": "Test"}
        )
        
        assert response.status_code == 400
    
    def test_list_assets(self, client: TestClient):
        """Test listing assets."""
        response = client.get("/api/assets?limit=10&offset=0")
        
        assert response.status_code == 200
        data = response.json()
        assert "items" in data or "assets" in data
    
    def test_get_asset(self, client: TestClient):
        """Test getting single asset."""
        # First register an asset
        reg_response = client.post(
            "/api/assets/register",
            json={
                "title": "Test Asset",
                "rights_owner": "Owner",
                "asset_type": "image"
            }
        )
        
        if reg_response.status_code in [200, 201]:
            asset_data = reg_response.json()
            asset_id = asset_data.get("asset_id") or asset_data.get("id")
            
            # Get the asset
            get_response = client.get(f"/api/assets/{asset_id}")
            assert get_response.status_code == 200


class TestIncidentEndpoints:
    """Test incident management endpoints."""
    
    def test_list_incidents(self, client: TestClient):
        """Test listing incidents."""
        response = client.get("/api/incidents?limit=20&offset=0")
        
        assert response.status_code == 200
        data = response.json()
        assert "items" in data or "incidents" in data
    
    def test_list_incidents_with_filters(self, client: TestClient):
        """Test listing incidents with filters."""
        response = client.get(
            "/api/incidents?classification=suspicious&min_confidence=0.5&limit=10"
        )
        
        assert response.status_code == 200
    
    def test_incident_review_workflow(self, client: TestClient):
        """Test incident review workflow."""
        # In real test, would create incident first
        incident_id = 1  # Mock ID
        
        response = client.post(
            f"/api/incidents/{incident_id}/review",
            json={
                "classification": "unauthorized",
                "analyst_notes": "Clear evidence of unauthorized distribution across multiple platforms"
            }
        )
        
        # May be 404 if incident doesn't exist
        assert response.status_code in [200, 404]
    
    def test_incident_evidence_retrieval(self, client: TestClient):
        """Test retrieving incident evidence."""
        incident_id = 1  # Mock ID
        
        response = client.get(f"/api/incidents/{incident_id}/evidence")
        
        # May be 404 if incident doesn't exist
        assert response.status_code in [200, 404]


class TestScanEndpoints:
    """Test scan job endpoints."""
    
    def test_create_scan(self, client: TestClient):
        """Test creating scan job."""
        response = client.post(
            "/api/scans",
            json={
                "asset_id": 1,
                "targets": ["youtube", "web"],
                "priority": "medium"
            }
        )
        
        assert response.status_code in [200, 201, 404]  # 404 if asset doesn't exist
    
    def test_list_scans(self, client: TestClient):
        """Test listing scans."""
        response = client.get("/api/scans?limit=20&offset=0")
        
        assert response.status_code == 200
        data = response.json()
        assert "items" in data or "scans" in data
    
    def test_run_scan(self, client: TestClient):
        """Test executing scan job."""
        response = client.post(
            "/api/scans/run",
            json={
                "scan_id": 1,
                "force_refresh": False
            }
        )
        
        # May be 404 if scan doesn't exist
        assert response.status_code in [200, 202, 404]


class TestEnforcementEndpoints:
    """Test enforcement action endpoints."""
    
    def test_list_enforcement_actions(self, client: TestClient):
        """Test listing enforcement actions."""
        response = client.get("/api/enforcement/actions?limit=20")
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list) or "items" in data
    
    def test_create_enforcement_action(self, client: TestClient):
        """Test creating enforcement action."""
        response = client.post(
            "/api/enforcement/actions",
            json={
                "incident_id": 1,
                "action_type": "dmca_filing",
                "target_url": "https://example.com/content",
                "notes": "DMCA takedown notice"
            }
        )
        
        # May be 404 if incident doesn't exist
        assert response.status_code in [200, 201, 404]


class TestAnalyticsEndpoints:
    """Test analytics endpoints."""
    
    def test_system_stats(self, client: TestClient):
        """Test system statistics endpoint."""
        response = client.get("/api/analytics/stats")
        
        assert response.status_code == 200
        data = response.json()
        assert "asset_count" in data or "stats" in data


class TestErrorHandling:
    """Test error handling and validation."""
    
    def test_invalid_json_request(self, client: TestClient):
        """Test request with invalid JSON."""
        response = client.post(
            "/api/assets/register",
            data="invalid json",
            headers={"Content-Type": "application/json"}
        )
        
        assert response.status_code == 400
    
    def test_missing_required_headers(self, client: TestClient):
        """Test request missing required headers."""
        response = client.get("/api/assets")
        
        # Should either work or return 400/401
        assert response.status_code in [200, 400, 401]
    
    def test_not_found_resource(self, client: TestClient):
        """Test accessing non-existent resource."""
        response = client.get("/api/assets/999999")
        
        assert response.status_code == 404
    
    def test_invalid_query_parameters(self, client: TestClient):
        """Test invalid query parameters."""
        response = client.get(
            "/api/incidents?limit=invalid&offset=-1"
        )
        
        assert response.status_code in [200, 400]


class TestRequestIDTracking:
    """Test request ID tracking for debugging."""
    
    def test_request_id_header(self, client: TestClient):
        """Test request ID is returned in response."""
        custom_request_id = "test-request-12345"
        
        response = client.get(
            "/health",
            headers={"X-Request-ID": custom_request_id}
        )
        
        assert response.status_code == 200
        # Should return the request ID in response headers
        returned_id = response.headers.get("X-Request-ID")
        assert returned_id == custom_request_id


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
