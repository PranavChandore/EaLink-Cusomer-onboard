"""
app/routers/customers.py
========================
Customer inventory management API.
"""

import uuid
import csv
import io
from typing import Optional, List
from fastapi import APIRouter, Depends, Query, UploadFile, File, HTTPException
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.models.customer import Customer, CustomerStatus, Environment
from app.schemas.customer import CustomerResponse, CustomerFilter

router = APIRouter(prefix="/api/customers", tags=["Customers"])


@router.get("", response_model=dict)
async def list_customers(
    environment: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    execution_id: Optional[str] = Query(None),
    limit: int = Query(100, le=5000),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    """List customers with optional filters."""
    filters = []
    if environment:
        filters.append(Customer.environment == environment.upper())
    if status:
        filters.append(Customer.status == status.upper())
    if execution_id:
        try:
            filters.append(Customer.execution_id == uuid.UUID(execution_id))
        except ValueError:
            raise HTTPException(400, "Invalid execution_id format")

    query = select(Customer).where(and_(*filters)).order_by(Customer.created_at.desc())
    count_q = select(func.count()).select_from(Customer).where(and_(*filters))

    total = (await db.execute(count_q)).scalar()
    result = await db.execute(query.offset(offset).limit(limit))
    customers = result.scalars().all()

    return {
        "total": total,
        "offset": offset,
        "limit": limit,
        "items": [CustomerResponse.model_validate(c).model_dump() for c in customers],
    }


@router.get("/stats")
async def customer_stats(db: AsyncSession = Depends(get_db)):
    """Aggregate stats across all customers."""
    total = (await db.execute(select(func.count()).select_from(Customer))).scalar()
    active = (await db.execute(
        select(func.count()).select_from(Customer).where(Customer.status == CustomerStatus.ACTIVE)
    )).scalar()
    failed = (await db.execute(
        select(func.count()).select_from(Customer).where(Customer.status == CustomerStatus.FAILED)
    )).scalar()
    pending = (await db.execute(
        select(func.count()).select_from(Customer).where(Customer.status == CustomerStatus.PENDING)
    )).scalar()
    return {"total": total, "active": active, "failed": failed, "pending": pending}


@router.get("/{customer_id}", response_model=CustomerResponse)
async def get_customer(customer_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Customer).where(Customer.id == uuid.UUID(customer_id)))
    c = result.scalar_one_or_none()
    if not c:
        raise HTTPException(404, "Customer not found")
    return CustomerResponse.model_validate(c)


@router.post("/upload")
async def upload_customers(
    environment: str,
    execution_id: Optional[str] = None,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    """Upload a CSV file with customer UIDs."""
    content = await file.read()
    reader = csv.DictReader(io.StringIO(content.decode("utf-8")))

    created = []
    for row in reader:
        uid = str(row.get("uid") or row.get("end_user_id") or "").strip()
        if not uid:
            continue
        c = Customer(
            uid=uid,
            environment=Environment(environment.upper()),
            end_user_id=row.get("end_user_id"),
            contract_id=row.get("contract_id"),
            actual_contract_id=row.get("actual_contract_id"),
            status=CustomerStatus.ACTIVE,
            execution_id=uuid.UUID(execution_id) if execution_id else None,
        )
        db.add(c)
        created.append(uid)

    await db.commit()
    return {"created": len(created), "uids": created}
