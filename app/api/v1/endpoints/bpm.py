from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, TokenData
from app.core.dependencies import get_validated_tenant
from app.config.bpm_config import ProcessStatus, PROCESS_REGISTRY
from app.services.bpm_service import BPMService
from app.schemas.bpm import (
    ProcessStartRequest,
    ProcessActionRequest,
    ProcessInstanceResponse,
    ProcessListResponse,
    TaskInstanceResponse,
    ProcessDefinitionResponse,
)

router = APIRouter(prefix="/bpm", tags=["BPM - Business Process Management"])


# ── Process Definitions ───────────────────────────────────────────────────────

@router.get(
    "/definitions",
    response_model=List[ProcessDefinitionResponse],
    summary="List all available process definitions",
)
async def list_definitions(
    current_user: TokenData = Depends(get_current_user),
):
    return [
        ProcessDefinitionResponse(
            process_key=d.process_key,
            name=d.name,
            description=d.description,
            version=d.version,
            is_active=d.is_active,
            start_task_id=d.start_task_id,
            task_count=len(d.tasks),
        )
        for d in PROCESS_REGISTRY.values()
    ]


# ── Process Instance Management ───────────────────────────────────────────────

@router.post(
    "/processes",
    response_model=ProcessInstanceResponse,
    status_code=201,
    summary="Start a new process instance",
)
async def start_process(
    data: ProcessStartRequest,
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
    tenant_id: str = Depends(get_validated_tenant),
):
    svc = BPMService(db)
    instance = await svc.start_process(
        tenant_id=tenant_id,
        initiated_by=current_user.user_id,
        request=data,
    )
    return await svc.get_process(instance.id, tenant_id)


@router.get(
    "/processes",
    response_model=List[ProcessListResponse],
    summary="List process instances for the current tenant",
)
async def list_processes(
    process_key: Optional[str] = Query(default=None),
    status: Optional[ProcessStatus] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
    tenant_id: str = Depends(get_validated_tenant),
):
    svc = BPMService(db)
    return await svc.list_processes(
        tenant_id=tenant_id,
        process_key=process_key,
        status_filter=status,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/processes/{process_id}",
    response_model=ProcessInstanceResponse,
    summary="Get a process instance with its tasks",
)
async def get_process(
    process_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
    tenant_id: str = Depends(get_validated_tenant),
):
    svc = BPMService(db)
    return await svc.get_process(process_id, tenant_id)


@router.post(
    "/processes/{process_id}/action",
    response_model=ProcessInstanceResponse,
    summary="Take an action on a process (approve/reject/complete/cancel)",
)
async def process_action(
    process_id: str,
    data: ProcessActionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
    tenant_id: str = Depends(get_validated_tenant),
):
    svc = BPMService(db)
    return await svc.take_action(process_id, tenant_id, current_user.user_id, data)


# ── Task Management ───────────────────────────────────────────────────────────

@router.get(
    "/tasks/mine",
    response_model=List[TaskInstanceResponse],
    summary="Get tasks assigned to the current user",
)
async def my_tasks(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
    tenant_id: str = Depends(get_validated_tenant),
):
    svc = BPMService(db)
    return await svc.get_my_tasks(
        tenant_id=tenant_id,
        assignee_id=current_user.user_id,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/tasks/{task_id}/claim",
    response_model=TaskInstanceResponse,
    summary="Claim a pending task",
)
async def claim_task(
    task_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
    tenant_id: str = Depends(get_validated_tenant),
):
    svc = BPMService(db)
    return await svc.claim_task(task_id, tenant_id, current_user.user_id)
