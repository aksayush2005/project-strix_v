from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.responses import StreamingResponse, FileResponse
from sqlalchemy.orm import Session
from sqlalchemy import and_

from src.api.deps import get_db, get_current_organization
from src.schemas.incident import ResponseActionRead
from src.services.enforcement_service import EnforcementService
from src.services.takedown_report import TakedownReportService, TakedownReportBuilder
from src.models.incident import EnforcementAction, Incident
from src.core.config import settings

router = APIRouter()


@router.get("/actions", response_model=list[ResponseActionRead])
def list_actions(
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_organization)
) -> list[ResponseActionRead]:
    """List enforcement actions for current organization."""
    return db.query(EnforcementAction).join(Incident).filter(
        Incident.organization_id == org_id
    ).order_by(EnforcementAction.created_at.desc()).all()


@router.get("/actions/{action_id}", response_model=ResponseActionRead)
def get_action(
    action_id: int,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_organization)
) -> ResponseActionRead:
    """Get enforcement action (multi-tenant filtered)."""
    action = db.query(EnforcementAction).join(Incident).filter(
        and_(
            EnforcementAction.id == action_id,
            Incident.organization_id == org_id
        )
    ).first()
    if not action:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enforcement action not found")
    return action


@router.get("/export/csv")
def export_csv(
    status_filter: str | None = Query(None, description="Filter by action status (queued/executing/completed)"),
    platform_filter: str | None = Query(None, description="Filter by platform (youtube/web/telegram/discord)"),
    days: int = Query(30, description="Number of days of incidents to include"),
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_organization)
):
    """Export takedown actions as CSV file (multi-tenant filtered)."""
    try:
        # Base query with multi-tenant filtering
        query = db.query(EnforcementAction).join(Incident).filter(
            Incident.organization_id == org_id
        )
        
        if status_filter:
            query = query.filter(EnforcementAction.status == status_filter)
        
        actions = query.order_by(EnforcementAction.created_at.desc()).all()
        
        # Build incident rows for report
        incidents_data = []
        for action in actions:
            incident = action.incident
            asset = incident.asset
            row = TakedownReportBuilder.build_incident_row(
                enforcement_action=action.__dict__,
                incident=incident.__dict__,
                asset=asset.__dict__ if asset else {},
            )
            incidents_data.append(row)
        
        # Generate CSV
        csv_content = TakedownReportService.generate_csv_report(incidents_data)
        
        return StreamingResponse(
            iter([csv_content]),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=takedown_report.csv"}
        )
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get("/export/json")
def export_json(
    status_filter: str | None = Query(None, description="Filter by action status"),
    platform_filter: str | None = Query(None, description="Filter by platform"),
    days: int = Query(30, description="Number of days of incidents"),
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_organization)
):
    """Export takedown actions as JSON file (multi-tenant filtered)."""
    try:
        # Base query with multi-tenant filtering
        query = db.query(EnforcementAction).join(Incident).filter(
            Incident.organization_id == org_id
        )
        
        if status_filter:
            query = query.filter(EnforcementAction.status == status_filter)
        
        actions = query.order_by(EnforcementAction.created_at.desc()).all()
        
        # Build incident rows
        incidents_data = []
        for action in actions:
            incident = action.incident
            asset = incident.asset
            row = TakedownReportBuilder.build_incident_row(
                enforcement_action=action.__dict__,
                incident=incident.__dict__,
                asset=asset.__dict__ if asset else {},
            )
            incidents_data.append(row)
        
        # Generate JSON
        json_content = TakedownReportService.generate_json_report(incidents_data)
        
        return StreamingResponse(
            iter([json_content]),
            media_type="application/json",
            headers={"Content-Disposition": "attachment; filename=takedown_report.json"}
        )
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get("/export/pdf")
def export_pdf(
    status_filter: str | None = Query(None, description="Filter by action status"),
    company_name: str = Query("AegisGuard++ Rights Holder", description="Company name for report"),
    contact_name: str = Query("Report Generated", description="Contact name"),
    contact_email: str = Query("no-reply@aequisguard.com", description="Contact email"),
    contact_phone: str = Query("N/A", description="Contact phone"),
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_organization)
):
    """Export takedown actions as PDF report with DMCA notice template (multi-tenant filtered)."""
    try:
        # Base query with multi-tenant filtering
        query = db.query(EnforcementAction).join(Incident).filter(
            Incident.organization_id == org_id
        )
        
        if status_filter:
            query = query.filter(EnforcementAction.status == status_filter)
        
        actions = query.order_by(EnforcementAction.created_at.desc()).all()
        
        # Build incident rows
        incidents_data = []
        for action in actions:
            incident = action.incident
            asset = incident.asset
            row = TakedownReportBuilder.build_incident_row(
                enforcement_action=action.__dict__,
                incident=incident.__dict__,
                asset=asset.__dict__ if asset else {},
            )
            incidents_data.append(row)
        
        # Generate PDF
        contact_info = {
            "name": contact_name,
            "email": contact_email,
            "phone": contact_phone,
        }
        
        pdf_content = TakedownReportService.generate_pdf_report(
            incidents=incidents_data,
            company_name=company_name,
            contact_info=contact_info,
        )
        
        return StreamingResponse(
            iter([pdf_content]),
            media_type="application/pdf",
            headers={"Content-Disposition": "attachment; filename=takedown_report.pdf"}
        )
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))
