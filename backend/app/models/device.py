from sqlalchemy import Column, String, LargeBinary, Enum, ForeignKey, DateTime, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import uuid
import enum

from app.db.base import Base

class DeviceStatus(enum.Enum):
    PENDING = "PENDING"
    ACTIVE = "ACTIVE"

class Device(Base):
    __tablename__ = "devices"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    api_key_id = Column(UUID(as_uuid=True), ForeignKey("api_keys.id", ondelete="CASCADE"), nullable=False)
    fingerprint_hash = Column(LargeBinary(32), nullable=False)   # SHA-256 от fingerprint
    status = Column(Enum(DeviceStatus), default=DeviceStatus.PENDING, nullable=False)
    pending_expires_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    last_used = Column(DateTime(timezone=True), onupdate=func.now())

    user = relationship("User", backref="devices")
    api_key = relationship("ApiKey", backref="devices")