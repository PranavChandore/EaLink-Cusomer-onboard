"""
app/models/execution.py
=======================
Execution and ExecutionLog ORM models.
"""

import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, JSON, Enum, Integer, Text, Float, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID
from app.database import Base
import enum


class ExecutionStatus(str, enum.Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    ABORTED = "ABORTED"


class Execution(Base):
    __tablename__ = "executions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(200))
    environment: Mapped[str] = mapped_column(String(10))  # DEV/QAS/PROD
    status: Mapped[ExecutionStatus] = mapped_column(
        Enum(ExecutionStatus), default=ExecutionStatus.PENDING
    )
    workflow: Mapped[dict] = mapped_column(JSON)  # Full workflow definition
    concurrency: Mapped[int] = mapped_column(Integer, default=50)
    customer_source: Mapped[str] = mapped_column(String(50))  # new/existing/upload/previous
    customer_source_config: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    total_requests: Mapped[int] = mapped_column(Integer, default=0)
    success_count: Mapped[int] = mapped_column(Integer, default=0)
    failure_count: Mapped[int] = mapped_column(Integer, default=0)
    pending_count: Mapped[int] = mapped_column(Integer, default=0)

    avg_response_time_ms: Mapped[float] = mapped_column(Float, default=0.0)
    throughput_per_min: Mapped[float] = mapped_column(Float, default=0.0)

    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    logs: Mapped[list["ExecutionLog"]] = relationship("ExecutionLog", back_populates="execution")


class ExecutionLog(Base):
    __tablename__ = "execution_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    execution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("executions.id"), index=True
    )
    customer_uid: Mapped[str] = mapped_column(String(20), index=True)
    operation: Mapped[str] = mapped_column(String(50))  # ONBOARD, TOPUP, PLAN_PURCHASE, etc.
    step_index: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    request_payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    response_payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    response_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(20))  # SUCCESS, FAILED, SKIPPED
    execution_time_ms: Mapped[int] = mapped_column(Integer, default=0)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    execution: Mapped["Execution"] = relationship("Execution", back_populates="logs")
