"""
app/schemas/execution.py
========================
Pydantic schemas for Execution API.
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from uuid import UUID


class WorkflowStep(BaseModel):
    id: str  # Unique step ID
    type: str  # ONBOARD, TOPUP, PLAN_PURCHASE, PLAN_RENEW, PLAN_CHANGE, PLAN_C_RENEW, REVERSAL, WAIT
    label: Optional[str] = None
    count: Optional[int] = None  # Number of customers for this step
    amount: Optional[float] = None  # For TOPUP
    duration_seconds: Optional[int] = None  # For WAIT
    payload_overrides: Optional[Dict[str, Any]] = None  # Field overrides for request
    use_hana_contract: Optional[bool] = True  # Use HANA-resolved contract for renew/change
    use_full_payload: Optional[bool] = False  # Toggle for full payload editor mode
    full_payload_template: Optional[Any] = None  # Raw full JSON payload template



class WorkflowDefinition(BaseModel):
    steps: List[WorkflowStep]
    name: Optional[str] = None


class CustomerSourceConfig(BaseModel):
    source: str  # new | existing | upload | previous | selected
    count: Optional[int] = None  # For new customers
    execution_id: Optional[UUID] = None  # For previous execution
    filter_status: Optional[str] = None  # For existing: ACTIVE/PENDING
    filter_env: Optional[str] = None
    uids: Optional[List[str]] = None  # For source="selected" or "upload": explicit customer UIDs


class ExecutionCreate(BaseModel):
    name: str
    environment: str  # DEV/QAS/PROD
    workflow: WorkflowDefinition
    customer_source: CustomerSourceConfig
    concurrency: int = Field(default=200, ge=1, le=500)


class ExecutionResponse(BaseModel):
    id: UUID
    name: str
    environment: str
    status: str
    total_requests: int
    success_count: int
    failure_count: int
    pending_count: int
    avg_response_time_ms: float
    throughput_per_min: float
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    error_message: Optional[str] = None
    workflow: Dict[str, Any]

    class Config:
        from_attributes = True


class ExecutionPreflightRequest(BaseModel):
    environment: str
    workflow: WorkflowDefinition
    customer_source: CustomerSourceConfig
    concurrency: int = Field(default=200, ge=1, le=500)


class ExecutionRetryRequest(BaseModel):
    operations: Optional[List[str]] = None  # e.g. ["PLAN_RENEW"] — all if omitted
    statuses: List[str] = Field(default=["FAILED", "SKIPPED"])


class ExecutionLogResponse(BaseModel):
    id: UUID
    customer_uid: str
    operation: str
    step_index: Optional[int] = None
    status: str
    status_code: Optional[int]
    response_code: Optional[int]
    execution_time_ms: int
    timestamp: datetime
    error_message: Optional[str] = None
    request_payload: Optional[Dict[str, Any]] = None
    response_payload: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True
