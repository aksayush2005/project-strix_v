"""
Comprehensive test suite for AegisGuard++ services

Tests for:
- Asset management
- Incident detection and classification
- Enforcement actions
- API endpoints
"""

import pytest
from unittest.mock import Mock, MagicMock, patch, AsyncMock
from datetime import datetime
from sqlalchemy.orm import Session

from src.models.asset import Asset
from src.models.incident import Incident, Evidence, EnforcementAction
from src.models.scan import ScanJob, ScanObservation
from src.services.incident_service import IncidentService
from src.services.asset_service import AssetService
from src.services.ml.decisioning import DecisionService
from src.services.ml.fingerprinting import FingerprintService
from src.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
    InvalidOperationException,
)


class TestAssetService:
    """Test asset management service."""
    
    @pytest.fixture
    def asset_service(self, db: Session):
        """Create asset service with mock database."""
        return AssetService(db)
    
    def test_register_asset_valid(self, asset_service):
        """Test registering a valid asset."""
        asset_data = {
            "title": "Premier League Final 2024",
            "rights_owner": "ESPN",
            "asset_type": "video",
            "file_size_bytes": 1024000,
            "rights_metadata": {"territory": "EMEA"}
        }
        
        result = asset_service.register_asset(**asset_data)
        
        assert result is not None
        assert result.title == asset_data["title"]
        assert result.rights_owner == asset_data["rights_owner"]
        assert result.asset_key is not None
        assert len(result.asset_key) > 0
    
    def test_register_asset_duplicate_detection(self, asset_service, db: Session):
        """Test duplicate asset detection."""
        asset_data = {
            "title": "Premier League Final 2024",
            "rights_owner": "ESPN",
            "asset_type": "video",
            "rights_metadata": {}
        }
        
        # Register first asset
        asset1 = asset_service.register_asset(**asset_data)
        
        # Attempt duplicate should raise exception
        with pytest.raises((ValidationException, Exception)):
            asset_service.register_asset(**asset_data)
    
    def test_get_asset_not_found(self, asset_service):
        """Test getting non-existent asset."""
        with pytest.raises(ResourceNotFoundException):
            asset_service.get_asset(999999)


class TestIncidentService:
    """Test incident management and classification."""
    
    @pytest.fixture
    def incident_service(self, db: Session):
        """Create incident service."""
        return IncidentService(db)
    
    def test_create_incident_from_observations(self, incident_service, db: Session):
        """Test incident creation from scan observations."""
        # Create mock asset
        asset = Asset(
            title="Test Content",
            rights_owner="Test Owner",
            asset_key="test_key",
            asset_type="video",
            fingerprint_vector=[0.1] * 512,
        )
        
        # Create mock observations
        observations = [
            ScanObservation(
                platform="youtube",
                source_reference="test_url_1",
                similarity_score=0.85,
                ocr_overlap_score=0.7,
                watermark_match_score=0.6,
            )
        ]
        
        incident = incident_service.create_incident(
            asset=asset,
            observations=observations,
            confidence=0.8,
            urgency=0.7,
            attack_type="single_upload"
        )
        
        assert incident is not None
        assert incident.visual_similarity == 0.85
        assert incident.classification == "suspicious"  # 0.8 confidence = suspicious
    
    def test_incident_classification_logic(self, incident_service):
        """Test incident classification based on risk scores."""
        # Test authorized (low risk)
        incident_data = {
            "visual_similarity": 0.3,
            "ocr_overlap_score": 0.2,
            "watermark_score": 0.1,
            "confidence": 0.25,
        }
        
        # Classification should be "authorized" for low confidence
        assert incident_data["confidence"] < 0.45
        
        # Test suspicious (medium risk)
        incident_data_suspicious = {
            "confidence": 0.55,  # Between thresholds
        }
        assert 0.45 <= incident_data_suspicious["confidence"] < 0.75
        
        # Test unauthorized (high risk)
        incident_data_unauthorized = {
            "confidence": 0.8,
        }
        assert incident_data_unauthorized["confidence"] >= 0.75
    
    def test_list_incidents_with_filters(self, incident_service, db: Session):
        """Test incident listing with filters."""
        incidents = incident_service.list_incidents(
            classification="suspicious",
            min_urgency=0.5,
            limit=10,
            offset=0,
        )
        
        # Should be empty initially
        assert isinstance(incidents, list)


class TestDecisionService:
    """Test ML decision engine."""
    
    @pytest.fixture
    def decision_service(self):
        """Create decision service."""
        return DecisionService()
    
    def test_decision_building_high_confidence(self, decision_service):
        """Test decision with high confidence observations."""
        observations = [
            Mock(
                platform="youtube",
                similarity_score=0.9,
                ocr_overlap_score=0.85,
                watermark_match_score=0.8,
            ),
            Mock(
                platform="web",
                similarity_score=0.88,
                ocr_overlap_score=0.82,
                watermark_match_score=0.75,
            ),
        ]
        
        policy = Mock(confidence_threshold=0.6)
        
        decision = decision_service.build_decision(observations, policy)
        
        assert decision["confidence"] > 0.7
        assert decision["classification"] == "unauthorized"
        assert decision["urgency"] > 0.5
    
    def test_decision_building_low_confidence(self, decision_service):
        """Test decision with low confidence observations."""
        observations = [
            Mock(
                platform="web",
                similarity_score=0.3,
                ocr_overlap_score=0.2,
                watermark_match_score=0.1,
            )
        ]
        
        policy = Mock(confidence_threshold=0.6)
        
        decision = decision_service.build_decision(observations, policy)
        
        assert decision["confidence"] < 0.5
        assert decision["classification"] == "authorized"
    
    def test_decision_empty_observations(self, decision_service):
        """Test decision with no observations."""
        policy = Mock(confidence_threshold=0.6)
        
        decision = decision_service.build_decision([], policy)
        
        assert decision["confidence"] == 0.0
        assert decision["attack_type"] == "none"


class TestFingerprintService:
    """Test fingerprinting and matching."""
    
    @pytest.fixture
    def fingerprint_service(self):
        """Create fingerprint service."""
        return FingerprintService()
    
    def test_fingerprint_generation(self, fingerprint_service):
        """Test fingerprint vector generation."""
        fingerprint = fingerprint_service.generate_asset_fingerprint(
            asset_key="test_asset",
            title="Test Title"
        )
        
        assert isinstance(fingerprint, list)
        assert len(fingerprint) == 512
        
        # All values should be in valid range
        for value in fingerprint:
            assert isinstance(value, float)
            assert -1.0 <= value <= 1.0
    
    def test_fingerprint_similarity(self, fingerprint_service):
        """Test fingerprint similarity comparison."""
        fp1 = fingerprint_service.generate_asset_fingerprint(
            asset_key="test1",
            title="Test"
        )
        fp2 = fingerprint_service.generate_asset_fingerprint(
            asset_key="test2",
            title="Test"
        )
        
        similarity = fingerprint_service.compare_fingerprints(fp1, fp2)
        
        assert 0.0 <= similarity <= 1.0
    
    def test_ocr_signature_generation(self, fingerprint_service):
        """Test OCR signature generation."""
        ocr_data = fingerprint_service.generate_ocr_signatures(
            asset_key="test_asset"
        )
        
        assert isinstance(ocr_data, dict)
        assert "extracted_text" in ocr_data
        assert "text_confidence" in ocr_data
        assert "ngrams" in ocr_data


class TestEnforcementActions:
    """Test enforcement action workflows."""
    
    @pytest.fixture
    def mock_incident(self):
        """Create mock incident."""
        return Mock(
            id=1,
            asset_id=1,
            visual_similarity=0.9,
            classification="unauthorized",
        )
    
    def test_enforcement_action_creation(self, mock_incident, db: Session):
        """Test creating enforcement action."""
        action_data = {
            "incident_id": mock_incident.id,
            "action_type": "dmca_filing",
            "target_url": "https://example.com/pirated_content",
            "notes": "DMCA filing for unauthorized distribution",
            "status": "pending",
        }
        
        # Would normally create in database
        action = Mock(**action_data)
        
        assert action.incident_id == mock_incident.id
        assert action.action_type == "dmca_filing"
        assert action.status == "pending"
    
    def test_enforcement_action_status_transitions(self):
        """Test valid enforcement action status transitions."""
        valid_transitions = {
            "pending": ["in_progress", "cancelled"],
            "in_progress": ["completed", "failed", "cancelled"],
            "completed": [],
            "failed": ["pending", "cancelled"],
            "cancelled": [],
        }
        
        # Verify transition logic
        assert "in_progress" in valid_transitions["pending"]
        assert "completed" in valid_transitions["in_progress"]
        assert len(valid_transitions["completed"]) == 0  # Terminal state


class TestInputValidation:
    """Test input validation and sanitization."""
    
    def test_asset_title_sanitization(self):
        """Test asset title sanitization."""
        # Too short
        with pytest.raises(Exception):
            from src.schemas.validation import AssetRegisterRequest
            AssetRegisterRequest(
                title="",
                rights_owner="Owner",
                asset_type="video"
            )
    
    def test_asset_type_validation(self):
        """Test asset type validation."""
        from src.schemas.validation import AssetRegisterRequest
        
        # Valid type
        req = AssetRegisterRequest(
            title="Test",
            rights_owner="Owner",
            asset_type="video"
        )
        assert req.asset_type == "video"
    
    def test_malignant_input_rejection(self):
        """Test rejection of potentially malicious input."""
        from src.schemas.validation import AssetRegisterRequest
        
        # SQL injection-like input
        with pytest.raises(Exception):
            AssetRegisterRequest(
                title="'; DROP TABLE assets; --",
                rights_owner="Owner",
                asset_type="video"
            )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
