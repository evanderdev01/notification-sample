from enum import Enum
from typing import Dict, List, Any
from dataclasses import dataclass, field


class ProcessStatus(str, Enum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    FAILED = "FAILED"


class TaskStatus(str, Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"
    CANCELLED = "CANCELLED"


class TaskType(str, Enum):
    USER_TASK = "USER_TASK"
    SERVICE_TASK = "SERVICE_TASK"
    GATEWAY = "GATEWAY"
    START_EVENT = "START_EVENT"
    END_EVENT = "END_EVENT"
    SEND_TASK = "SEND_TASK"
    RECEIVE_TASK = "RECEIVE_TASK"
    SCRIPT_TASK = "SCRIPT_TASK"


class TransitionCondition(str, Enum):
    ALWAYS = "ALWAYS"
    ON_COMPLETE = "ON_COMPLETE"
    ON_APPROVE = "ON_APPROVE"
    ON_REJECT = "ON_REJECT"
    ON_ERROR = "ON_ERROR"
    CONDITIONAL = "CONDITIONAL"


@dataclass
class TaskDefinition:
    task_id: str
    name: str
    task_type: TaskType
    assignee_role: str = ""
    timeout_seconds: int = 300
    retry_count: int = 3
    retry_delay: int = 5
    auto_complete: bool = False
    notification_on_assign: bool = True
    notification_on_complete: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TransitionDefinition:
    from_task: str
    to_task: str
    condition: TransitionCondition = TransitionCondition.ON_COMPLETE
    condition_expression: str = ""
    notification_channel: str = ""


@dataclass
class ProcessDefinition:
    process_key: str
    name: str
    description: str
    version: int
    tasks: List[TaskDefinition]
    transitions: List[TransitionDefinition]
    is_active: bool = True
    start_task_id: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


# ── Default Process Definitions ──────────────────────────────────────────────

LEAVE_APPROVAL_PROCESS = ProcessDefinition(
    process_key="leave_approval",
    name="Leave Approval Process",
    description="Standard employee leave request approval workflow",
    version=1,
    start_task_id="submit_request",
    tasks=[
        TaskDefinition(
            task_id="submit_request",
            name="Submit Leave Request",
            task_type=TaskType.USER_TASK,
            assignee_role="employee",
            notification_on_assign=True,
        ),
        TaskDefinition(
            task_id="manager_review",
            name="Manager Review",
            task_type=TaskType.USER_TASK,
            assignee_role="manager",
            timeout_seconds=86400,  # 24h
            notification_on_assign=True,
        ),
        TaskDefinition(
            task_id="hr_approval",
            name="HR Approval",
            task_type=TaskType.USER_TASK,
            assignee_role="hr",
            notification_on_assign=True,
        ),
        TaskDefinition(
            task_id="notify_result",
            name="Notify Applicant",
            task_type=TaskType.SEND_TASK,
            auto_complete=True,
        ),
    ],
    transitions=[
        TransitionDefinition("submit_request", "manager_review", TransitionCondition.ON_COMPLETE),
        TransitionDefinition("manager_review", "hr_approval", TransitionCondition.ON_APPROVE),
        TransitionDefinition("manager_review", "notify_result", TransitionCondition.ON_REJECT),
        TransitionDefinition("hr_approval", "notify_result", TransitionCondition.ON_COMPLETE),
    ],
)

PURCHASE_ORDER_PROCESS = ProcessDefinition(
    process_key="purchase_order",
    name="Purchase Order Approval",
    description="Purchase order approval and fulfillment workflow",
    version=1,
    start_task_id="create_order",
    tasks=[
        TaskDefinition(
            task_id="create_order",
            name="Create Purchase Order",
            task_type=TaskType.USER_TASK,
            assignee_role="requester",
        ),
        TaskDefinition(
            task_id="budget_check",
            name="Budget Check",
            task_type=TaskType.SERVICE_TASK,
            auto_complete=True,
        ),
        TaskDefinition(
            task_id="finance_approval",
            name="Finance Approval",
            task_type=TaskType.USER_TASK,
            assignee_role="finance",
            timeout_seconds=172800,  # 48h
            notification_on_assign=True,
        ),
        TaskDefinition(
            task_id="procurement",
            name="Procurement",
            task_type=TaskType.USER_TASK,
            assignee_role="procurement",
            notification_on_assign=True,
        ),
        TaskDefinition(
            task_id="close_order",
            name="Close Order",
            task_type=TaskType.END_EVENT,
            auto_complete=True,
        ),
    ],
    transitions=[
        TransitionDefinition("create_order", "budget_check", TransitionCondition.ON_COMPLETE),
        TransitionDefinition("budget_check", "finance_approval", TransitionCondition.ON_COMPLETE),
        TransitionDefinition("finance_approval", "procurement", TransitionCondition.ON_APPROVE),
        TransitionDefinition("finance_approval", "close_order", TransitionCondition.ON_REJECT),
        TransitionDefinition("procurement", "close_order", TransitionCondition.ON_COMPLETE),
    ],
)

# Registry of all built-in process definitions
PROCESS_REGISTRY: Dict[str, ProcessDefinition] = {
    LEAVE_APPROVAL_PROCESS.process_key: LEAVE_APPROVAL_PROCESS,
    PURCHASE_ORDER_PROCESS.process_key: PURCHASE_ORDER_PROCESS,
}
