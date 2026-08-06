"""
Data models for the BA Agent RL Environment.

Wraps the BA Agent Bench (enterprise requirements generation) as an OpenEnv
environment. Agents take one feature spec + KB documents through a five-stage
BA pipeline — EXTRACT -> INTERVIEW -> GRAPH -> STORY_GEN -> PRD -> FINISH —
and are scored against BA-authored golden user stories.
"""

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from openenv.core.env_server.types import Action, Observation, State


class ActionType(str, Enum):
    EXTRACT = "EXTRACT"
    INTERVIEW = "INTERVIEW"
    GRAPH = "GRAPH"
    STORY_GEN = "STORY_GEN"
    FINISH = "FINISH"


class PipelineStage(str, Enum):
    AWAITING_EXTRACT = "awaiting_extract"
    AWAITING_INTERVIEW = "awaiting_interview"
    AWAITING_GRAPH = "awaiting_graph"
    AWAITING_STORY_GEN = "awaiting_story_gen"
    READY_TO_FINISH = "ready_to_finish"
    DONE = "done"


class TaskStatus(str, Enum):
    RUNNING = "running"
    COMPLETED = "completed"
    INVALID_ACTION_ORDER = "invalid_action_order"
    INVALID_PAYLOAD = "invalid_payload"
    TASK_LIMIT_REACHED = "task_limit_reached"
    TASK_ERROR = "task_error"


class InputDocument(BaseModel):
    filename: str
    content: str


class GeneratedStory(BaseModel):
    story_id: Optional[str] = None
    title: str
    description: str = ""
    acceptance_criteria: Any = ""
    story_points: Optional[int] = None
    state: Optional[str] = None


class TaskSample(BaseModel):
    """A single feature task from the BA Agent Bench dataset."""

    task_id: str = Field(..., description="Task identifier, e.g. 'T-001'")
    title: str
    description: str = ""
    input_documents: List[InputDocument] = Field(default_factory=list)
    golden_stories: List[GeneratedStory] = Field(default_factory=list)


class BAAgentAction(Action):
    """One pipeline stage emitted by the agent."""

    action_type: ActionType
    payload: str = Field(
        default="",
        description=(
            "Stage output. For EXTRACT/INTERVIEW/GRAPH/PRD: any free-text or JSON. "
            "For STORY_GEN: JSON-serialized list of {title, description, acceptance_criteria, story_points?, state?}. "
            "For FINISH: empty."
        ),
    )


class BAAgentObservation(Observation):
    """Observation returned to the agent. Embeds reward + done per OpenEnv convention."""

    task_id: str = ""
    title: str = ""
    description: str = ""
    input_documents: List[InputDocument] = Field(default_factory=list)
    current_stage: PipelineStage = PipelineStage.AWAITING_EXTRACT
    available_actions: List[ActionType] = Field(default_factory=list)
    pipeline_outputs: Dict[str, str] = Field(default_factory=dict)
    step_count: int = 0
    max_steps: int = 12
    feedback: str = ""
    status: TaskStatus = TaskStatus.RUNNING
    reward: float = 0.0
    done: bool = False
    metadata: Dict[str, Any] = Field(default_factory=dict)


class BAAgentState(State):
    """Internal env state."""

    task: Optional[TaskSample] = None
    current_stage: PipelineStage = PipelineStage.AWAITING_EXTRACT
    pipeline_outputs: Dict[str, str] = Field(default_factory=dict)
    generated_stories: List[GeneratedStory] = Field(default_factory=list)
    step_count: int = 0
    max_steps: int = 12
    status: TaskStatus = TaskStatus.RUNNING
    last_reward: float = 0.0
    episode_id: str = ""
