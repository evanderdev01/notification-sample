import logging
from datetime import datetime, timezone
from typing import Optional, List
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException, status

from app.models.bpm import ProcessInstance, TaskInstance
from app.models.notification import NotificationType, NotificationChannel
from app.config.bpm_config import (
    ProcessStatus, TaskStatus, TaskType, TransitionCondition,
    PROCESS_REGISTRY, ProcessDefinition,
)
from app.schemas.bpm import ProcessStartRequest, ProcessActionRequest

logger = logging.getLogger(__name__)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class BPMService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # ── Process Definitions ───────────────────────────────────────────────────

    def list_definitions(self) -> List[ProcessDefinition]:
        return list(PROCESS_REGISTRY.values())

    def get_definition(self, process_key: str) -> ProcessDefinition:
        defn = PROCESS_REGISTRY.get(process_key)
        if not defn:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Process definition '{process_key}' not found",
            )
        return defn

    # ── Process Instances ─────────────────────────────────────────────────────

    async def start_process(
        self,
        tenant_id: str,
        initiated_by: str,
        request: ProcessStartRequest,
    ) -> ProcessInstance:
        defn = self.get_definition(request.process_key)
        if not defn.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Process '{request.process_key}' is not active",
            )

        instance = ProcessInstance(
            tenant_id=tenant_id,
            process_key=defn.process_key,
            process_name=defn.name,
            version=defn.version,
            status=ProcessStatus.ACTIVE,
            initiated_by=initiated_by,
            priority=request.priority,
            variables=request.variables,
            current_task_id=defn.start_task_id,
            due_date=request.due_date,
        )
        self.db.add(instance)
        await self.db.flush()

        # Create the first task
        start_task_def = next(
            (t for t in defn.tasks if t.task_id == defn.start_task_id), None
        )
        if start_task_def:
            task = TaskInstance(
                process_instance_id=instance.id,
                tenant_id=tenant_id,
                task_key=start_task_def.task_id,
                task_name=start_task_def.name,
                task_type=start_task_def.task_type,
                status=TaskStatus.IN_PROGRESS,
                assignee_role=start_task_def.assignee_role,
                priority=request.priority,
                variables=request.variables,
                started_at=utcnow(),
            )
            self.db.add(task)

        await self.db.commit()
        await self.db.refresh(instance)
        logger.info(
            "Process started",
            extra={"process_id": instance.id, "tenant_id": tenant_id},
        )
        return instance

    async def get_process(self, process_id: str, tenant_id: str) -> ProcessInstance:
        result = await self.db.execute(
            select(ProcessInstance)
            .where(
                ProcessInstance.id == process_id,
                ProcessInstance.tenant_id == tenant_id,
            )
            .options(selectinload(ProcessInstance.tasks))
        )
        instance = result.scalar_one_or_none()
        if not instance:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Process instance not found",
            )
        return instance

    async def list_processes(
        self,
        tenant_id: str,
        process_key: Optional[str] = None,
        status_filter: Optional[ProcessStatus] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> List[ProcessInstance]:
        query = select(ProcessInstance).where(ProcessInstance.tenant_id == tenant_id)
        if process_key:
            query = query.where(ProcessInstance.process_key == process_key)
        if status_filter:
            query = query.where(ProcessInstance.status == status_filter)
        query = query.order_by(ProcessInstance.created_at.desc())
        query = query.offset((page - 1) * page_size).limit(page_size)

        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def take_action(
        self,
        process_id: str,
        tenant_id: str,
        user_id: str,
        request: ProcessActionRequest,
    ) -> ProcessInstance:
        instance = await self.get_process(process_id, tenant_id)

        if instance.status not in (ProcessStatus.ACTIVE,):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot act on process with status '{instance.status}'",
            )

        defn = self.get_definition(instance.process_key)
        action = request.action.lower()

        if action == "cancel":
            await self._cancel_process(instance)
        elif action in ("approve", "reject", "complete"):
            await self._advance_process(instance, defn, action, user_id, request)
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown action '{action}'. Allowed: approve, reject, complete, cancel",
            )

        await self.db.commit()
        await self.db.refresh(instance)
        return instance

    async def _cancel_process(self, instance: ProcessInstance) -> None:
        instance.status = ProcessStatus.CANCELLED
        instance.completed_at = utcnow()
        # Cancel all pending tasks
        await self.db.execute(
            update(TaskInstance)
            .where(
                TaskInstance.process_instance_id == instance.id,
                TaskInstance.status.in_([TaskStatus.PENDING, TaskStatus.IN_PROGRESS]),
            )
            .values(status=TaskStatus.CANCELLED, completed_at=utcnow())
        )

    async def _advance_process(
        self,
        instance: ProcessInstance,
        defn: ProcessDefinition,
        action: str,
        user_id: str,
        request: ProcessActionRequest,
    ) -> None:
        # Complete current task
        active_task_result = await self.db.execute(
            select(TaskInstance).where(
                TaskInstance.process_instance_id == instance.id,
                TaskInstance.status == TaskStatus.IN_PROGRESS,
            )
        )
        active_task = active_task_result.scalar_one_or_none()
        if active_task:
            active_task.status = TaskStatus.COMPLETED
            active_task.completed_at = utcnow()
            active_task.result = {
                "action": action,
                "comment": request.comment,
                **request.variables,
            }

        # Determine condition for transitions
        condition_map = {
            "approve": TransitionCondition.ON_APPROVE,
            "reject": TransitionCondition.ON_REJECT,
            "complete": TransitionCondition.ON_COMPLETE,
        }
        target_condition = condition_map[action]

        # Find applicable transitions from current task
        current_key = instance.current_task_id
        next_transitions = [
            t for t in defn.transitions
            if t.from_task == current_key
            and t.condition in (target_condition, TransitionCondition.ON_COMPLETE, TransitionCondition.ALWAYS)
        ]
        # Prefer exact match
        exact = [t for t in next_transitions if t.condition == target_condition]
        chosen = (exact or next_transitions)[0] if next_transitions else None

        if not chosen:
            # No more transitions — process is complete
            instance.status = ProcessStatus.COMPLETED
            instance.completed_at = utcnow()
            instance.current_task_id = None
            return

        # Create next task
        next_task_def = next(
            (t for t in defn.tasks if t.task_id == chosen.to_task), None
        )
        if not next_task_def:
            instance.status = ProcessStatus.COMPLETED
            instance.completed_at = utcnow()
            instance.current_task_id = None
            return

        instance.current_task_id = next_task_def.task_id
        new_task = TaskInstance(
            process_instance_id=instance.id,
            tenant_id=instance.tenant_id,
            task_key=next_task_def.task_id,
            task_name=next_task_def.name,
            task_type=next_task_def.task_type,
            status=TaskStatus.IN_PROGRESS
            if next_task_def.auto_complete or next_task_def.task_type == TaskType.SERVICE_TASK
            else TaskStatus.PENDING,
            assignee_role=next_task_def.assignee_role,
            priority=instance.priority,
            started_at=utcnow(),
        )
        self.db.add(new_task)

        # Auto-complete service/script tasks
        if next_task_def.auto_complete or next_task_def.task_type in (
            TaskType.SERVICE_TASK, TaskType.SCRIPT_TASK, TaskType.END_EVENT
        ):
            new_task.status = TaskStatus.COMPLETED
            new_task.completed_at = utcnow()
            # Check if this is the last task
            follow_up = [t for t in defn.transitions if t.from_task == next_task_def.task_id]
            if not follow_up or next_task_def.task_type == TaskType.END_EVENT:
                instance.status = ProcessStatus.COMPLETED
                instance.completed_at = utcnow()

    # ── Task Operations ───────────────────────────────────────────────────────

    async def get_my_tasks(
        self,
        tenant_id: str,
        assignee_id: str,
        page: int = 1,
        page_size: int = 20,
    ) -> List[TaskInstance]:
        result = await self.db.execute(
            select(TaskInstance)
            .where(
                TaskInstance.tenant_id == tenant_id,
                TaskInstance.assignee_id == assignee_id,
                TaskInstance.status.in_([TaskStatus.PENDING, TaskStatus.IN_PROGRESS]),
            )
            .order_by(TaskInstance.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(result.scalars().all())

    async def claim_task(
        self, task_id: str, tenant_id: str, user_id: str
    ) -> TaskInstance:
        result = await self.db.execute(
            select(TaskInstance).where(
                TaskInstance.id == task_id,
                TaskInstance.tenant_id == tenant_id,
            )
        )
        task = result.scalar_one_or_none()
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")
        if task.status != TaskStatus.PENDING:
            raise HTTPException(
                status_code=400, detail=f"Task status is '{task.status}', cannot claim"
            )
        task.assignee_id = user_id
        task.status = TaskStatus.IN_PROGRESS
        task.assigned_at = utcnow()
        task.started_at = utcnow()
        await self.db.commit()
        await self.db.refresh(task)
        return task
