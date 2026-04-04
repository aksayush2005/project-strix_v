"""
Input validation schemas and validators for AegisGuard++

Comprehensive Pydantic models for request validation with proper constraints,
type checking, and business rule validation.
"""

from typing import Optional, Annotated
from datetime import datetime
from pydantic import BaseModel, Field, validator, constr, HttpUrl
from enum import Enum


class PlatformEnum(str, Enum):
    """Supported monitoring platforms."""
    YOUTUBE = "youtube"
    WEB = "web"
    TELEGRAM = "telegram"
    DISCORD = "discord"


class IncidentClassificationEnum(str, Enum):
    """Incident classification levels."""
    AUTHORIZED = "authorized"
    SUSPICIOUS = "suspicious"
    UNAUTHORIZED = "unauthorized"


class ActionTypeEnum(str, Enum):
    """Enforcement action types."""
    DMCA_FILING = "dmca_filing"
    TAKEDOWN_REQUEST = "takedown_request"
    COUNTER_NOTICE = "counter_notice"
    LEGAL_NOTICE = "legal_notice"
    SOCIAL_MEDIA_REPORT = "social_media_report"


# ===== ASSET VALIDATION =====

class AssetRegisterRequest(BaseModel):
    """Request schema for registering new media asset."""
    
    title: Annotated[
        str,
        Field(
            min_length=1,
            max_length=500,
            description="Asset title"
        )
    ]
    
    rights_owner: Annotated[
        str,
        Field(
            min_length=1,
            max_length=255,
            description="Organization owning the rights"
        )
    ]
    
    asset_type: Annotated[
        str,
        Field(
            min_length=1,
            max_length=50,
            description="Type: image, video, audio, document"
        )
    ]
    
    rights_metadata: Optional[dict] = Field(
        default=None,
        description="Additional rights information (copyright date, license type, etc.)"
    )
    
    upload_uri: Optional[HttpUrl] = Field(
        default=None,
        description="URL to upload media from"
    )
    
    @validator("title", "rights_owner", "asset_type", pre=True)
    def strip_whitespace(cls, v):
        """Strip whitespace from string fields."""
        if isinstance(v, str):
            return v.strip()
        return v
    
    @validator("asset_type")
    def validate_asset_type(cls, v):
        """Validate asset type is supported."""
        valid_types = ["image", "video", "audio", "document"]
        if v.lower() not in valid_types:
            raise ValueError(f"Asset type must be one of: {', '.join(valid_types)}")
        return v.lower()
    
    class Config:
        json_schema_extra = {
            "example": {
                "title": "Premier League Final 2024",
                "rights_owner": "ESPN",
                "asset_type": "video",
                "rights_metadata": {
                    "copyright_date": "2024-04-01",
                    "license_type": "exclusive",
                    "territory": "EMEA"
                }
            }
        }


class AssetUpdateRequest(BaseModel):
    """Request schema for updating asset metadata."""
    
    title: Optional[str] = Field(None, min_length=1, max_length=500)
    rights_owner: Optional[str] = Field(None, min_length=1, max_length=255)
    rights_metadata: Optional[dict] = None
    
    @validator("title", "rights_owner", pre=True)
    def strip_whitespace(cls, v):
        """Strip whitespace from string fields."""
        if isinstance(v, str):
            return v.strip()
        return v


# ===== SCAN VALIDATION =====

class ScanCreateRequest(BaseModel):
    """Request schema for creating a scan job."""
    
    asset_id: Annotated[
        int,
        Field(gt=0, description="Asset ID to scan")
    ]
    
    targets: Annotated[
        list[PlatformEnum],
        Field(
            min_items=1,
            max_items=4,
            description="Platforms to monitor"
        )
    ]
    
    priority: Optional[Annotated[
        str,
        Field(
            pattern="^(low|medium|high|urgent)$",
            description="Scan priority"
        )
    ]] = "medium"
    
    max_results_per_platform: Annotated[
        int,
        Field(ge=1, le=100, description="Max results per platform")
    ] = 20
    
    @validator("targets")
    def validate_targets(cls, v):
        """Ensure targets are valid platform names."""
        valid = {p.value for p in PlatformEnum}
        for target in v:
            if isinstance(target, str) and target not in valid:
                raise ValueError(f"Invalid platform: {target}")
        return v


class ScanExecuteRequest(BaseModel):
    """Request schema for executing/running a scan job."""
    
    scan_id: Annotated[
        int,
        Field(gt=0, description="Scan job ID")
    ]
    
    force_refresh: Annotated[
        bool,
        Field(description="Force refresh even if recently scanned")
    ] = False


# ===== INCIDENT VALIDATION =====

class IncidentReviewRequest(BaseModel):
    """Request schema for analyzing/reviewing an incident."""
    
    classification: Annotated[
        IncidentClassificationEnum,
        Field(description="Classification decision")
    ]
    
    analyst_notes: Annotated[
        str,
        Field(
            min_length=10,
            max_length=2000,
            description="Analyst notes justifying decision"
        )
    ]
    
    confidence_override: Optional[Annotated[
        float,
        Field(ge=0.0, le=1.0, description="Optional confidence override")
    ]] = None
    
    @validator("analyst_notes", pre=True)
    def strip_and_validate_notes(cls, v):
        """Strip whitespace and validate notes."""
        if isinstance(v, str):
            v = v.strip()
            if len(v) < 10:
                raise ValueError("Analyst notes must be at least 10 characters")
        return v


class IncidentFilterParams(BaseModel):
    """Query parameters for incident filtering."""
    
    classification: Optional[IncidentClassificationEnum] = None
    min_confidence: Optional[Annotated[
        float,
        Field(ge=0.0, le=1.0)
    ]] = None
    max_confidence: Optional[Annotated[
        float,
        Field(ge=0.0, le=1.0)
    ]] = None
    platform: Optional[PlatformEnum] = None
    limit: Annotated[
        int,
        Field(ge=1, le=1000, description="Maximum results to return")
    ] = 50
    offset: Annotated[
        int,
        Field(ge=0, description="Results offset for pagination")
    ] = 0
    sort_by: Annotated[
        str,
        Field(
            pattern="^(confidence|urgency|created_at|-confidence|-urgency|-created_at)$",
            description="Sort field (prefix with - for descending)"
        )
    ] = "-urgency"


# ===== ENFORCEMENT VALIDATION =====

class EnforcementActionRequest(BaseModel):
    """Request schema for enforcement action creation."""
    
    incident_id: Annotated[
        int,
        Field(gt=0, description="Associated incident ID")
    ]
    
    action_type: Annotated[
        ActionTypeEnum,
        Field(description="Type of enforcement action")
    ]
    
    target_url: Annotated[
        HttpUrl,
        Field(description="URL to target for enforcement")
    ]
    
    notes: Annotated[
        str,
        Field(
            min_length=10,
            max_length=2000,
            description="Action details and justification"
        )
    ]


class EnforcementActionUpdateRequest(BaseModel):
    """Request schema for updating enforcement action."""
    
    status: Optional[str] = Field(
        None,
        pattern="^(pending|in_progress|completed|failed|cancelled)$"
    )
    
    notes: Optional[str] = Field(None, min_length=10, max_length=2000)
    response_payload: Optional[dict] = None


# ===== POLICY VALIDATION =====

class PolicyUpdateRequest(BaseModel):
    """Request schema for policy updates."""
    
    confidence_threshold: Optional[Annotated[
        float,
        Field(ge=0.0, le=1.0, description="Minimum confidence threshold")
    ]] = None
    
    watermark_strength: Optional[str] = Field(
        None,
        pattern="^(weak|medium|strong)$"
    )
    
    auto_file_dmca: Optional[bool] = None
    
    alert_on_confidence: Optional[Annotated[
        float,
        Field(ge=0.0, le=1.0)
    ]] = None


# ===== AUTHENTICATION VALIDATION =====

class LoginRequest(BaseModel):
    """Request schema for user login."""
    
    username: Annotated[
        str,
        Field(
            min_length=3,
            max_length=255,
            pattern="^[a-zA-Z0-9_.-]+$",
            description="Username"
        )
    ]
    
    password: Annotated[
        str,
        Field(min_length=8, description="Password")
    ]


# ===== ORGANIZATION VALIDATION =====

class OrganizationCreateRequest(BaseModel):
    """Request schema for creating organization."""
    
    name: Annotated[
        str,
        Field(
            min_length=1,
            max_length=255,
            description="Organization name"
        )
    ]
    
    metadata: Optional[dict] = Field(
        default=None,
        description="Additional organization metadata"
    )


class OrganizationUpdateRequest(BaseModel):
    """Request schema for updating organization."""
    
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    metadata: Optional[dict] = None


# ===== RESPONSE SCHEMAS =====

class ErrorResponse(BaseModel):
    """Standard error response format."""
    
    error: dict = Field(description="Error details")
    request_id: Optional[str] = None


class PaginatedResponse(BaseModel):
    """Generic paginated response wrapper."""
    
    items: list = Field(description="Result items")
    total: int = Field(ge=0, description="Total items available")
    limit: int = Field(gt=0, description="Limit per page")
    offset: int = Field(ge=0, description="Current offset")
    has_more: bool = Field(description="Whether more items exist")
    
    @property
    def next_offset(self) -> int:
        """Calculate next offset for pagination."""
        return self.offset + self.limit if self.has_more else self.offset
