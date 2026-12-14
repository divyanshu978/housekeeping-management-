from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class CleanerOut(BaseModel):
    id: int
    name: str


class TaskOut(BaseModel):
    id: int
    title: str
    task_type: str
    status: str
    cleaner_id: int | None
    cleaner_name: str | None
    created_at: datetime


class GuestRequestOut(BaseModel):
    id: int
    original_message: str
    extracted_requests: list[str]
    required_tasks: list[str]
    notes: list[str]
    status: str
    created_at: datetime


class RoomOut(BaseModel):
    number: str
    status: str
    guest_name: str | None
    guest_count: int
    assigned_cleaner: str | None
    pending_task_count: int


class RoomDetail(RoomOut):
    tasks: list[TaskOut]
    guest_requests: list[GuestRequestOut]


class AssignCleanerIn(BaseModel):
    cleaner_id: int


class CreateTaskIn(BaseModel):
    title: str = Field(min_length=2, max_length=240)

    @field_validator("title")
    @classmethod
    def trim_title(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Task title must contain at least two non-space characters.")
        return value


class GuestRequestIn(BaseModel):
    message: str = Field(min_length=3, max_length=3000)

    @field_validator("message")
    @classmethod
    def trim_message(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 3:
            raise ValueError("Guest request must contain at least three non-space characters.")
        return value
