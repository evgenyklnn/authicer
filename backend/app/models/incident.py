from sqlalchemy import Column, Integer, DateTime, ForeignKey, String, Enum as SQLAlchemyEnum
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.sql import func
import uuid
from enum import Enum

Base = declarative_base()

class TypeOfNotification(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"
    ADMIN = "admin"

class IncidentRecord(Base):
    __tablename__ = "incidents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), nullable=False)
    incident_type = Column(String(100), nullable=False)
    weight = Column(Integer, nullable=False)
    timestamp = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    notification_type = Column(
        SQLAlchemyEnum(
            TypeOfNotification,
            name="notification_type",
            values_callable=lambda enum_cls: [item.value for item in enum_cls],
        ),
        nullable=False,
    )
    message = Column(String(100), nullable=False)
    details = Column(JSONB, nullable=True)
