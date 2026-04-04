# AegisGuard++ Project Structure Exploration

## Overview
AegisGuard++ is an AI-native digital media protection system implementing a multi-agent architecture for watermarking, monitoring, attribution, and adaptive enforcement across web, Telegram, Discord, and YouTube platforms.

**Architecture Pipeline**: protect → monitor → detect → attribute → respond → learn

---

## 1. TAKEDOWN HANDLING ARCHITECTURE

### Current Implementation Flow

```
User initiates takedown
    ↓
POST /api/v1/incidents/{id}/respond
    ↓
IncidentService.create_response_action()
    ↓
ResponseOrchestrator.prepare_action()
    ↓
EnforcementAction created (status: "queued")
    ↓
Evidence package organized
    ↓
Response payload stored in database
```

### Key Components

#### ResponseOrchestrator (enforce blueprint)
**File**: [src/services/agents/orchestrator.py](src/services/agents/orchestrator.py)

```python
class ResponseOrchestrator:
    def prepare_action(self, incident: Incident, action: str, include_evidence: bool) -> dict:
        """Prepare enforcement action payload"""
        payload = {
            "recommended_action": action,
            "incident_id": incident.id,
            "incident_status": incident.status,
            "classification": incident.classification,
            "urgency_score": incident.urgency_score,
            "infringement_confidence": incident.infringement_confidence,
            "attribution_hypothesis": incident.attribution_hypothesis,
            "agent": "Response Agent",
            "evidence_summary": {...},  # If include_evidence=True
            "evidence_count": len(incident.evidence_items)
        }
        return payload
```

#### ResponseAgent (within orchestrator)
Responsibilities:
- **prepare_alert()**: Classify by urgency (HIGH/MEDIUM/LOW)
- **organize_evidence()**: Package evidence items for enforcement
- **queue_enforcement()**: Queue takedown/DMCA/report actions

#### EnforcementService
**File**: [src/services/enforcement_service.py](src/services/enforcement_service.py)

```python
class EnforcementService:
    def create_action(self, incident_id: int, action_type: str, 
                      response_payload: dict, notes: str | None = None):
        """Create queued enforcement action"""
        action = EnforcementAction(
            incident_id=incident_id,
            action_type=action_type,
            status="queued",
            response_payload=response_payload,
            notes=notes
        )
```

---

## 2. RESPONSE/VIOLATION STRUCTURES

### Core Models

#### EnforcementAction Model
**File**: [src/models/incident.py](src/models/incident.py)

| Field | Type | Purpose |
|-------|------|---------|
| `id` | int | Primary key |
| `incident_id` | int | Foreign key to Incident |
| `action_type` | str | takedown/dmca/report/etc |
| `status` | str | queued/executing/completed/failed |
| `executor` | str | response-agent (default) |
| `response_payload` | JSON | Full enforcement details |
| `notes` | Text | Optional notes |
| `created_at` | DateTime | Creation timestamp |
| `updated_at` | DateTime | Last update timestamp |

### Response Payload Structure

The `response_payload` contains:
```json
{
  "recommended_action": "takedown",
  "incident_id": 42,
  "incident_status": "open",
  "classification": "unauthorized",
  "urgency_score": 0.85,
  "infringement_confidence": 0.78,
  "attribution_hypothesis": "Leaked from source X",
  "agent": "Response Agent",
  "evidence_summary": {
    "incident_id": 42,
    "total_evidence_items": 5,
    "evidence_by_type": {
      "visual": 2,
      "ocr": 1,
      "watermark": 1,
      "source": 1
    },
    "evidence_items": [
      {
        "type": "visual",
        "location": "https://piracy-site.com/video",
        "confidence": 0.89,
        "platform": "piracy-website"
      },
      // ... more evidence
    ]
  },
  "evidence_count": 5
}
```

### Evidence Model
**File**: [src/models/incident.py](src/models/incident.py)

| Field | Type | Purpose |
|-------|------|---------|
| `id` | int | Primary key |
| `incident_id` | int | Parent incident |
| `evidence_type` | str | visual/ocr/watermark/timing/source |
| `location` | str | URL/platform location of violation |
| `confidence` | float | 0.0-1.0 confidence score |
| `source_platform` | str | Platform where found (youtube/telegram/discord/web) |
| `payload` | JSON | Detailed findings |
| `discovery_method` | str | scan/continuous/manual |
| `snippet_text` | Text | Sample text/caption from violation |
| `created_at` | DateTime | Discovery timestamp |

### Violation Detection Signals

#### In Incident Model
**File**: [src/models/incident.py](src/models/incident.py)

| Signal | Type | Weight in Risk Formula | Purpose |
|--------|------|----------------------|---------|
| `visual_similarity` | float | 0.35 | Image/frame matching confidence |
| `ocr_overlap` | float | 0.20 | Text extraction match score |
| `watermark_score` | float | 0.20 | Watermark recoverability |
| `audio_match_score` | float | 0.0 | (reserved for audio) |
| `propagation_speed` | float | 0.15 | Spread velocity |
| `source_trust` | float | -0.10 | (inverse penalty) |
| `policy_mismatch` | bool | +0.15 bonus | Violates platform policy |
| `tamper_detected` | bool | Flag | Content modification detected |
| `tamper_confidence` | float | Scoring | Tampering confidence |

#### Risk Score Formula
```
risk = 0.35*visual + 0.20*ocr + 0.20*watermark + 0.15*propagation + 0.10*(1-trust)

Classification:
- risk >= 0.75: UNAUTHORIZED (strong misuse evidence)
- 0.45 <= risk < 0.75: SUSPICIOUS (high likelihood)
- risk < 0.45: AUTHORIZED (expected use/weak evidence)
```

---

## 3. TAKEDOWN WORKFLOW IMPLEMENTATION

### Step-by-Step Workflow

#### 1. **Incident Detection** (Decision Layer)
- [src/services/ml/decisioning.py](src/services/ml/decisioning.py) computes risk scores
- JudgeAgent fuses multimodal evidence signals
- Creates Incident with classification and urgency

#### 2. **Incident Created & Dashboard Alert**
- Incident status: "open"
- Urgency > 0.5 shows "Initiate Takedown" button in UI
- Evidence items linked and indexed by platform

#### 3. **Analyst Review** (Optional)
- POST /api/incidents/{id}/review
- Analyst marks as: authorized/suspicious/unauthorized
- Feeds analyst decision to Learning Agent

#### 4. **Response Action Queued**
- POST /api/incidents/{id}/respond
- Payload: `{ "incident_id": 42, "action": "generate_takedown", "include_evidence": true }`
- IncidentService.create_response_action() called
- ResponseOrchestrator.prepare_action() builds enforcement payload
- EnforcementAction created with status="queued"

#### 5. **Response Payload Stored**
- Contains organized evidence package
- Includes incident metadata and risk signals
- Ready for external enforcement (DMCA, platform reports, etc.)

#### 6. **Action Status Tracking**
- GET /api/enforcement/actions/{action_id}
- Monitor: queued → executing → completed/failed
- Executor field tracks which agent/system handling it

### API Endpoints for Takedown Flow

**File**: [src/api/routes/incidents.py](src/api/routes/incidents.py) and [src/api/routes/enforcement.py](src/api/routes/enforcement.py)

| Method | Endpoint | Purpose |
|--------|----------|---------|
| POST | `/api/v1/incidents/{id}/respond` | Queue enforcement action |
| GET | `/api/v1/incidents/{id}/actions` | Get actions for incident |
| GET | `/api/v1/enforcement/actions` | List all enforcement actions |
| GET | `/api/v1/enforcement/actions/{id}` | Get specific action details |
| GET | `/api/v1/incidents/{id}/evidence` | View evidence package |

### Frontend Integration

**File**: [script.js](script.js)

```javascript
async function initiateTakedown(incidentId) {
  const response = await fetch(`/api/v1/incidents/respond`, {
    method: 'POST',
    headers: { 
      'Authorization': `Bearer ${token}`,
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({
      incident_id: incidentId,
      action: 'generate_takedown',
      include_evidence: true,
      notes: 'User-initiated takedown'
    })
  });
  
  if (response.ok) {
    const action = await response.json();
    console.log('Enforcement action created:', action.id);
    // UI updates enforcement action list
  }
}
```

---

## 4. DATA MODELS FOR VIOLATIONS/TAKEDOWNS

### Model Relationships

```
Asset
  ├── Incident (has_many)
  │   ├── Evidence (has_many)
  │   ├── EnforcementAction (has_many)
  │   ├── AnalystFeedback (has_many)
  │   └── ScanJob (belongs_to)
```

### Incident Model
**File**: [src/models/incident.py](src/models/incident.py)

```python
class Incident(TimestampMixin, Base):
    # Identity
    id: Mapped[int] = Primary Key
    asset_id: Mapped[int] = FK to Asset
    scan_job_id: Mapped[int | None] = FK to ScanJob
    
    # Status & Classification
    status: Mapped[str] = "open" | "closed" | "archived"
    classification: Mapped[str] = "authorized" | "suspicious" | "unauthorized"
    
    # Multimodal Evidence Signals
    visual_similarity: float
    ocr_overlap: float
    watermark_score: float
    audio_match_score: float
    
    # Risk Scoring
    infringement_confidence: float (0.0-1.0)
    urgency_score: float (0.0-1.0)
    tamper_detected: bool
    tamper_confidence: float
    
    # Source & Context
    source_trust: float
    propagation_speed: float
    policy_mismatch: bool
    
    # Attribution & Analysis
    attack_type: str = "unauthorized_repost" | "deepfake" | "OCR_attack" | etc.
    attribution_hypothesis: str (optional)
    summary: str
    
    # Enforcement & Review
    analyst_review: str (optional)
    analyst_notes: str (optional)
    reviewed_at: datetime (optional)
    decision_payload: dict = {full Judge Agent output}
    
    # Relationships
    asset = relationship("Asset")
    evidence_items = relationship("Evidence")
    actions = relationship("EnforcementAction")
    feedback = relationship("AnalystFeedback")
```

### Evidence Model
Tracks individual pieces of violation evidence:
- **visual**: Image/frame similarity matches
- **ocr**: Text extraction overlaps
- **watermark**: Watermark recovery attempts
- **timing**: Propagation/posting timestamps
- **source**: Platform and source metadata

Each evidence item stores:
- Platform where found (youtube/telegram/discord/web)
- Confidence score (0.0-1.0)
- Location (URL/channel/etc)
- Discovery method (scan/continuous/manual)
- Full payload with details

### EnforcementAction Model
Represents queued/executed enforcement:
- Links to incident and evidence
- Stores action type (takedown/dmca/report)
- Current status (queued/executing/completed)
- Full response_payload for external execution
- Optional executor notes

---

## 5. EXISTING EXPORT/REPORTING FUNCTIONALITY

### Dashboard Analytics

#### Summary Endpoint
**File**: [src/api/routes/incidents.py](src/api/routes/incidents.py)

```python
@router.get("", response_model=dict, tags=["analytics"])
def incidents_summary(db: Session = Depends(get_db)) -> dict:
    """Get summary statistics for incidents dashboard"""
    return IncidentService(db).get_incidents_summary()
```

**Returned Data**:
```json
{
  "total_incidents": 147,
  "by_classification": {
    "unauthorized": 45,
    "suspicious": 78,
    "authorized": 24
  },
  "by_status": {
    "open": 98,
    "closed": 37,
    "archived": 12
  },
  "mean_urgency": 0.62,
  "mean_confidence": 0.58,
  "high_priority_count": 34
}
```

#### System Stats Endpoint
**File**: [src/api/routes/analytics.py](src/api/routes/analytics.py)

```python
@router.get("/stats")
def get_system_stats(db: Session = Depends(get_db)):
    return AnalyticsService(db).get_system_stats()
```

**Returned Data**:
```json
{
  "total_assets": 12,
  "total_scans": 156,
  "total_incidents": 147,
  "scan_status_counts": {
    "queued": 5,
    "running": 2,
    "completed": 142,
    "failed": 7
  },
  "incident_platforms": {
    "youtube": 45,
    "telegram": 32,
    "discord": 28,
    "web": 42
  }
}
```

### Listing & Filtering

#### List Incidents with Filters
**File**: [src/api/routes/incidents.py](src/api/routes/incidents.py)

```python
@router.get("")
def list_incidents(
    status_filter: str | None = Query(None),
    classification_filter: str | None = Query(None),
    min_urgency: float | None = Query(None, ge=0.0, le=1.0),
    db: Session = Depends(get_db),
) -> list[IncidentRead]:
    """List incidents with filtering by status, classification, urgency"""
```

Supports filtering on:
- **status**: open, closed, archived
- **classification**: authorized, suspicious, unauthorized  
- **min_urgency**: Numeric threshold filter
- Returns sorted by urgency score (descending)

#### Get Evidence Package
```python
@router.get("/{incident_id}/evidence")
def get_incident_evidence(incident_id: int, db: Session = Depends(get_db)):
    """Retrieve all evidence items for an incident"""
```

### Current Reporting Limitations

**What exists**:
- ✅ Dashboard summary statistics
- ✅ Incident listing with filters
- ✅ Evidence package retrieval
- ✅ Evidence-by-type aggregation
- ✅ Classification/status counts
- ✅ Platform distribution stats

**What is missing**:
- ❌ PDF/CSV export functionality
- ❌ Custom report generation
- ❌ Takedown report generation (DMCA templates)
- ❌ Evidence export formats (JSON/CSV)
- ❌ Time-series analytics
- ❌ Comparative metrics (week-over-week, etc.)
- ❌ Automated email reports
- ❌ Watermark verification reports
- ❌ Policy evaluation reports

---

## 6. MONITORING & CONTINUOUS DETECTION

### URL Continuous Monitoring
**File**: [src/tasks/continuous_monitor.py](src/tasks/continuous_monitor.py)

Celery tasks track URLs for ongoing violations:

```python
@celery_app.task(name="monitor.continuous_crawl")
def continuous_crawl_task():
    """Monitor registered URLs every 6 hours by default"""
    # For each active asset:
    # 1. Check all platforms (web/youtube/telegram/discord)
    # 2. Create scan job if new violations found
    # 3. Register URLs for future monitoring
```

### Platform Detection Capabilities
**File**: [src/services/platforms/connectors.py](src/services/platforms/connectors.py)

Monitors across:

| Platform | Features | Method |
|----------|----------|--------|
| **YouTube** | Reuploads, retitles, compilations | API search + deep crawl |
| **Web** | Piracy sites, mirrors, archives | DuckDuckGo + site crawling |
| **Telegram** | Open channels, file distributions | Bot message collection |
| **Discord** | Open servers, file uploads | Message scraping |

Each search generates observations with:
- Confidence scores
- Content hashes (SHA-256)
- Platform location
- Evidence type categorization

---

## 7. DECISION LAYER (Risk Scoring)

### DecisionService
**File**: [src/services/ml/decisioning.py](src/services/ml/decisioning.py)

```python
def score_evidence_multimodal(evidence_signals: dict) -> dict:
    """
    Fuse multimodal signals into risk classification
    
    Inputs (0.0-1.0 unless noted):
    - visual_similarity: Image/frame match
    - ocr_overlap: Text extraction match
    - watermark_score: Watermark recovery
    - source_trust: Platform reputation
    - propagation_speed: Spread velocity
    
    Output:
    - risk_score: Composite 0.0-1.0
    - classification: "unauthorized" | "suspicious" | "authorized"
    - severity: "high" | "medium" | "low"
    - Components: individual weighted contributions
    """
```

### Learning Agent (Feedback Loop)
**File**: [src/services/agents/orchestrator.py](src/services/agents/orchestrator.py)

```python
class LearningAgent:
    def record_feedback(self, incident_id: int, decision: str, 
                       confidence_adjustment: float, notes: str):
        """Record analyst decision for Q-learning improvement"""
```

Integrates analyst feedback to improve:
- Risk score thresholds
- Evidence weighting
- Platform-specific heuristics

---

## 8. KEY TAKEAWAY: CURRENT STATE VS CAPABILITY

### Currently Live
- ✅ Incident detection and classification
- ✅ Multimodal evidence organization
- ✅ Risk scoring and urgency ranking
- ✅ Enforcement action queuing
- ✅ Evidence packaging for takedown
- ✅ Continuous monitoring and tracking
- ✅ Dashboard analytics
- ✅ Analyst review workflow
- ✅ Learning feedback loop

### Architecture Ready For
- 🔧 External DMCA generation (needs template system)
- 🔧 Platform API integration (YouTube, Twitter DMCA submission)
- 🔧 Automated takedown execution (needs executor agents)
- 🔧 Report generation (needs template/export modules)
- 🔧 Webhook notifications (needs notification service)
- 🔧 Escalation workflows (needs policy engine)

---

## File Reference Map

```
Core Models:
- src/models/incident.py          → Incident, Evidence, EnforcementAction, AnalystFeedback
- src/models/asset.py              → Asset (protected media)

Services:
- src/services/incident_service.py         → Incident lifecycle management
- src/services/enforcement_service.py      → Enforcement action handling
- src/services/agents/orchestrator.py      → All 7 agents + orchestrators
- src/services/ml/decisioning.py           → Risk scoring (Judge Agent)
- src/services/platforms/connectors.py     → Platform monitoring

API Routes:
- src/api/routes/incidents.py     → Incident endpoints + response action
- src/api/routes/enforcement.py   → Enforcement action endpoints
- src/api/routes/analytics.py     → System stats

Tasks:
- src/tasks/continuous_monitor.py → URL monitoring (Celery)

Schemas:
- src/schemas/incident.py         → All incident-related request/response schemas

Frontend:
- script.js                        → Takedown initiation UI
- index.html                       → Dashboard
- styles.css                       → Styling
```

---

## Summary

The AegisGuard++ system has a **mature incident detection and enforcement queuing infrastructure** with:
- Comprehensive multimodal violation detection
- Evidence-based risk scoring aligned with the README formula
- Analyst review and learning feedback loops
- Dashboard analytics and filtering
- Foundation for report/export generation

What's needed to complete enforcement automation:
- Template system for DMCA/takedown notices
- External platform API integration (YouTube Data API, social platforms)
- Executor agents to submit actions to platforms
- Export/report generation services
