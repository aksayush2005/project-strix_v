from sqlalchemy import Boolean, Column, Integer, String
from src.models.base import Base

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    hashed_password = Column(String)
    is_active = Column(Boolean, default=True)
    
    # Multi-tenant: organization this user belongs to
    organization_id = Column(String(64), index=True, default="default", nullable=False)
