from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from src.api.deps import get_db
from src.models.organization import Organization
from src.models.asset import Asset
from src.models.user import User
from src.models.incident import Incident, EnforcementAction
from src.schemas.organization import OrganizationCreate, OrganizationResponse, OrganizationUpdate

router = APIRouter(prefix="/organizations", tags=["organizations"])


@router.get("", response_model=list[OrganizationResponse])
def list_organizations(db: Session = Depends(get_db)):
    """List all organizations."""
    orgs = db.query(Organization).all()
    return orgs


@router.post("", response_model=OrganizationResponse)
def create_organization(
    org_data: OrganizationCreate,
    db: Session = Depends(get_db)
):
    """Create a new organization."""
    # Check if organization already exists
    existing = db.query(Organization).filter(Organization.name == org_data.name).first()
    if existing:
        raise HTTPException(status_code=400, detail="Organization already exists")
    
    org = Organization(
        name=org_data.name,
        description=org_data.description
    )
    db.add(org)
    db.commit()
    db.refresh(org)
    return org


@router.get("/{org_id}", response_model=OrganizationResponse)
def get_organization(org_id: int, db: Session = Depends(get_db)):
    """Get organization by ID."""
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    return org


@router.put("/{org_id}", response_model=OrganizationResponse)
def update_organization(
    org_id: int,
    org_data: OrganizationUpdate,
    db: Session = Depends(get_db)
):
    """Update organization."""
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    
    if org_data.name:
        org.name = org_data.name
    if org_data.description is not None:
        org.description = org_data.description
    
    db.commit()
    db.refresh(org)
    return org


@router.delete("/{org_id}")
def delete_organization(org_id: int, db: Session = Depends(get_db)):
    """Delete organization."""
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    
    db.delete(org)
    db.commit()
    return {"message": "Organization deleted"}


@router.get("/{org_id}/assets")
def get_organization_assets(org_id: int, db: Session = Depends(get_db)):
    """Get all assets for an organization."""
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    
    assets = db.query(Asset).filter(Asset.organization_id == str(org_id)).all()
    return [
        {
            "id": a.id,
            "title": a.title,
            "asset_key": a.asset_key,
            "content_type": a.content_type,
            "created_at": a.created_at.isoformat() if hasattr(a, 'created_at') else None
        }
        for a in assets
    ]


@router.get("/{org_id}/users")
def get_organization_users(org_id: int, db: Session = Depends(get_db)):
    """Get all users for an organization."""
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    
    users = db.query(User).filter(User.organization_id == str(org_id)).all()
    return [
        {
            "id": u.id,
            "username": u.username,
            "is_active": u.is_active
        }
        for u in users
    ]


@router.get("/{org_id}/stats")
def get_organization_stats(org_id: int, db: Session = Depends(get_db)):
    """Get statistics for an organization."""
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    
    users_count = db.query(User).filter(User.organization_id == str(org_id)).count()
    assets_count = db.query(Asset).filter(Asset.organization_id == str(org_id)).count()
    incidents_count = db.query(Incident).filter(Incident.organization_id == str(org_id)).count()
    actions_count = db.query(EnforcementAction).filter(
        EnforcementAction.incident_id.in_(
            db.query(Incident.id).filter(Incident.organization_id == str(org_id))
        )
    ).count()
    
    return {
        "users_count": users_count,
        "assets_count": assets_count,
        "incidents_count": incidents_count,
        "actions_count": actions_count
    }
