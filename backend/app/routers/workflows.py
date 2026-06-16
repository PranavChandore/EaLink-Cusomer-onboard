"""
app/routers/workflows.py
========================
Workflow template save/load API.
"""

import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.workflow import WorkflowTemplate

router = APIRouter(prefix="/api/workflows", tags=["Workflows"])


class WorkflowTemplateCreate(BaseModel):
    name: str
    description: str | None = None
    steps: list
    default_concurrency: int = 50


class WorkflowTemplateResponse(BaseModel):
    id: str
    name: str
    description: str | None
    steps: list
    default_concurrency: int

    class Config:
        from_attributes = True


@router.get("", response_model=List[WorkflowTemplateResponse])
async def list_workflows(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(WorkflowTemplate).order_by(WorkflowTemplate.created_at.desc()))
    return [WorkflowTemplateResponse(
        id=str(w.id), name=w.name, description=w.description,
        steps=w.steps, default_concurrency=w.default_concurrency
    ) for w in result.scalars().all()]


@router.post("", response_model=WorkflowTemplateResponse)
async def save_workflow(body: WorkflowTemplateCreate, db: AsyncSession = Depends(get_db)):
    # Check if name exists — update if so
    result = await db.execute(select(WorkflowTemplate).where(WorkflowTemplate.name == body.name))
    existing = result.scalar_one_or_none()
    if existing:
        existing.steps = body.steps
        existing.description = body.description
        existing.default_concurrency = body.default_concurrency
        await db.commit()
        await db.refresh(existing)
        return WorkflowTemplateResponse(id=str(existing.id), name=existing.name,
            description=existing.description, steps=existing.steps,
            default_concurrency=existing.default_concurrency)

    wf = WorkflowTemplate(
        name=body.name,
        description=body.description,
        steps=body.steps,
        default_concurrency=body.default_concurrency,
    )
    db.add(wf)
    await db.commit()
    await db.refresh(wf)
    return WorkflowTemplateResponse(id=str(wf.id), name=wf.name,
        description=wf.description, steps=wf.steps,
        default_concurrency=wf.default_concurrency)


@router.get("/{workflow_id}", response_model=WorkflowTemplateResponse)
async def get_workflow(workflow_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(WorkflowTemplate).where(WorkflowTemplate.id == uuid.UUID(workflow_id)))
    wf = result.scalar_one_or_none()
    if not wf:
        raise HTTPException(404, "Workflow not found")
    return WorkflowTemplateResponse(id=str(wf.id), name=wf.name,
        description=wf.description, steps=wf.steps,
        default_concurrency=wf.default_concurrency)


@router.delete("/{workflow_id}")
async def delete_workflow(workflow_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(WorkflowTemplate).where(WorkflowTemplate.id == uuid.UUID(workflow_id)))
    wf = result.scalar_one_or_none()
    if not wf:
        raise HTTPException(404, "Workflow not found")
    await db.delete(wf)
    await db.commit()
    return {"deleted": workflow_id}


@router.get("/operations/registry")
async def get_operations_registry():
    """Return the config-driven operations registry."""
    import json
    import os
    ops_file = os.path.join(os.path.dirname(__file__), "../api_definitions/operations.json")
    with open(ops_file) as f:
        return json.load(f)
