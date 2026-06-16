"""
app/models/customer.py
======================
Customer inventory ORM model.
"""

import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, JSON, Enum, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID
from app.database import Base
import enum


class CustomerStatus(str, enum.Enum):
    PENDING = "PENDING"
    ACTIVE = "ACTIVE"
    FAILED = "FAILED"


class Environment(str, enum.Enum):
    DEV = "DEV"
    QAS = "QAS"
    PROD = "PROD"


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    uid: Mapped[str] = mapped_column(String(20), index=True)  # Our 10-digit generated ID
    end_user_id: Mapped[str | None] = mapped_column(String(30), nullable=True)  # accountNumber from onboarding
    contract_id: Mapped[str | None] = mapped_column(String(30), nullable=True)  # contractNumber from onboarding
    actual_contract_id: Mapped[str | None] = mapped_column(String(30), nullable=True)  # HANA-resolved
    status: Mapped[CustomerStatus] = mapped_column(
        Enum(CustomerStatus), default=CustomerStatus.PENDING
    )
    environment: Mapped[Environment] = mapped_column(Enum(Environment))
    execution_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )
    # Store all step results
    step_results: Mapped[dict | None] = mapped_column(JSON, nullable=True)
