from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field
from app.config.bpm_config import ProcessStatus, TaskStatus, TaskType


# ── Process Schemas ───────────────────────────────────────────────────────────

class ProcessStartRequest(BaseModel):
    process_key: str = Field(..., description="Key of the registered process definition")
    priority: int = Field(default=5, ge=1, le=10)
    variables: Dict[str, Any] = Field(default_factory=dict)
    due_date: Optional[datetime] = None


class ProcessActionRequest(BaseModel):
    action: str = Field(..., description="Action: approve | reject | cancel | complete")
    comment: Optional[str] = None
    variables: Dict[str, Any] = Field(default_factory=dict)


class TaskInstanceResponse(BaseModel):
    id: str
    process_instance_id: str
    tenant_id: str
    task_key: str
    task_name: str
    task_type: TaskType
    status: TaskStatus
    assignee_id: Optional[str]
    assignee_role: Optional[str]
    priority: int
    variables: Dict[str, Any]
    result: Dict[str, Any]
    retry_count: int
    error_message: Optional[str]
    assigned_at: Optional[datetime]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    due_date: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ProcessInstanceResponse(BaseModel):
    id: str
    tenant_id: str
    process_key: str
    process_name: str
    version: int
    status: ProcessStatus
    initiated_by: str
    priority: int
    variables: Dict[str, Any]
    current_task_id: Optional[str]
    started_at: datetime
    completed_at: Optional[datetime]
    due_date: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    tasks: List[TaskInstanceResponse] = []

    model_config = {"from_attributes": True}


class ProcessListResponse(BaseModel):
    id: str
    tenant_id: str
    process_key: str
    process_name: str
    status: ProcessStatus
    priority: int
    initiated_by: str
    current_task_id: Optional[str]
    started_at: datetime
    completed_at: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Task Schemas ──────────────────────────────────────────────────────────────

class TaskClaimRequest(BaseModel):
    assignee_id: str


class TaskCompleteRequest(BaseModel):
    result: Dict[str, Any] = Field(default_factory=dict)
    comment: Optional[str] = None


# ── BPM Process Definition Schemas ───────────────────────────────────────────

class ProcessDefinitionResponse(BaseModel):
    process_key: str
    name: str
    description: str
    version: int
    is_active: bool
    start_task_id: str
    task_count: int
