from pydantic import BaseModel
from datetime import date


class TaskCreate(BaseModel):
    task_name: str
    deadline: date
    priority: str
    energy_level: str
    focus_level: str
    goal_type: str
    importance: str