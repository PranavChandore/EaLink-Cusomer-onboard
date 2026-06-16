"""
app/schemas/customer.py
=======================
Pydantic schemas for Customer API.
"""

from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from datetime import datetime
from uuid import UUID


class CustomerBase(BaseModel):
    uid: str
    environment: str
    end_user_id: Optional[str] = None
    contract_id: Optional[str] = None
    actual_contract_id: Optional[str] = None
    status: str = "PENDING"


class CustomerResponse(CustomerBase):
    id: UUID
    execution_id: Optional[UUID] = None
    created_at: datetime
    step_results: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True


class CustomerFilter(BaseModel):
    environment: Optional[str] = None
    status: Optional[str] = None
    execution_id: Optional[UUID] = None
    limit: int = Field(default=100, le=5000)
    offset: int = Field(default=0, ge=0)
