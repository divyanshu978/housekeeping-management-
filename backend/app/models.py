from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Index, Integer, JSON, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Room(Base):
    __tablename__ = "rooms"

    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str] = mapped_column(String(10), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="READY")
    guest_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    guest_count: Mapped[int] = mapped_column(Integer, default=1)
    tasks: Mapped[list["Task"]] = relationship(back_populates="room")
    guest_requests: Mapped[list["GuestRequest"]] = relationship(back_populates="room")


class Cleaner(Base):
    __tablename__ = "cleaners"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (
        Index(
            "uq_pending_cleaning_task_per_room",
            "room_id",
            unique=True,
            postgresql_where=text("task_type = 'CLEANING' AND status = 'PENDING'"),
            sqlite_where=text("task_type = 'CLEANING' AND status = 'PENDING'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id"), index=True)
    title: Mapped[str] = mapped_column(String(240))
    task_type: Mapped[str] = mapped_column(String(30), default="GUEST_REQUEST")
    status: Mapped[str] = mapped_column(String(20), default="PENDING")
    cleaner_id: Mapped[int | None] = mapped_column(ForeignKey("cleaners.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    room: Mapped[Room] = relationship(back_populates="tasks")
    cleaner: Mapped[Cleaner | None] = relationship()


class GuestRequest(Base):
    __tablename__ = "guest_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id"), index=True)
    original_message: Mapped[str] = mapped_column(Text)
    extracted_requests: Mapped[list] = mapped_column(JSON, default=list)
    required_tasks: Mapped[list] = mapped_column(JSON, default=list)
    notes: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(20), default="NEEDS_REVIEW")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    room: Mapped[Room] = relationship(back_populates="guest_requests")
