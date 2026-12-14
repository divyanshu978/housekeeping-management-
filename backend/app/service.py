import json
import os
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .models import Cleaner, GuestRequest, Room, Task, utc_now


def find_room(db: Session, number: str) -> Room:
    room = db.scalar(select(Room).where(Room.number == number))
    if room is None:
        raise LookupError(f"Room {number} was not found.")
    return room


def room_detail(db: Session, number: str) -> dict:
    room = db.scalar(select(Room).where(Room.number == number))
    if room is None:
        raise LookupError(f"Room {number} was not found.")
    tasks = sorted(room.tasks, key=lambda task: (task.status != "PENDING", task.created_at))
    pending_tasks = [task for task in tasks if task.status == "PENDING"]
    cleaning_task = next(
        (task for task in pending_tasks if task.task_type == "CLEANING"),
        None,
    )
    return {
        "number": room.number,
        "status": room.status,
        "guest_name": room.guest_name,
        "guest_count": room.guest_count,
        "assigned_cleaner": cleaning_task.cleaner.name if cleaning_task and cleaning_task.cleaner else None,
        "pending_task_count": len(pending_tasks),
        "tasks": [
            {
                "id": task.id,
                "title": task.title,
                "task_type": task.task_type,
                "status": task.status,
                "cleaner_id": task.cleaner_id,
                "cleaner_name": task.cleaner.name if task.cleaner else None,
                "created_at": task.created_at,
            }
            for task in tasks
        ],
        "guest_requests": [
            {
                "id": request.id,
                "original_message": request.original_message,
                "extracted_requests": request.extracted_requests or [],
                "required_tasks": request.required_tasks or [],
                "notes": request.notes or [],
                "status": request.status,
                "created_at": request.created_at,
            }
            for request in sorted(room.guest_requests, key=lambda item: item.created_at, reverse=True)
        ],
    }


def list_rooms(db: Session) -> list[dict]:
    rooms = db.scalars(select(Room).order_by(Room.number)).all()
    return [room_detail(db, room.number) for room in rooms]


def checkout_guest(db: Session, number: str) -> dict:
    room = find_room(db, number)
    if room.status != "OCCUPIED":
        raise ValueError(f"Room {number} cannot be checked out because it is {room.status.lower()}.")
    existing = db.scalar(
        select(Task).where(
            Task.room_id == room.id,
            Task.task_type == "CLEANING",
            Task.status == "PENDING",
        )
    )
    if existing is not None:
        raise ValueError(f"Room {number} already has a pending cleaning task.")

    room.status = "DIRTY"
    room.guest_name = None
    db.add(Task(room_id=room.id, title="Clean room after checkout", task_type="CLEANING"))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ValueError(f"Room {number} already has a pending cleaning task.") from exc
    return room_detail(db, number)


def assign_cleaner(db: Session, number: str, cleaner_id: int) -> dict:
    room = find_room(db, number)
    if room.status != "DIRTY":
        raise ValueError("A cleaner can only be assigned to a dirty room.")
    task = db.scalar(
        select(Task).where(
            Task.room_id == room.id,
            Task.task_type == "CLEANING",
            Task.status == "PENDING",
        )
    )
    if task is None:
        raise ValueError("This room has no pending cleaning task.")
    cleaner = db.get(Cleaner, cleaner_id)
    if cleaner is None:
        raise LookupError(f"Cleaner {cleaner_id} was not found.")
    task.cleaner_id = cleaner.id
    db.commit()
    return room_detail(db, number)


def create_task(db: Session, number: str, title: str) -> dict:
    room = find_room(db, number)
    task = Task(room_id=room.id, title=title.strip(), task_type="GUEST_REQUEST")
    db.add(task)
    db.commit()
    return room_detail(db, number)


def complete_task(db: Session, number: str, task_id: int) -> dict:
    room = find_room(db, number)
    task = db.scalar(select(Task).where(Task.id == task_id, Task.room_id == room.id))
    if task is None:
        raise LookupError(f"Task {task_id} was not found in room {number}.")
    if task.status != "PENDING":
        raise ValueError("This task has already been completed.")
    if task.task_type == "CLEANING" and room.status != "DIRTY":
        raise ValueError("A cleaning task can only be completed while the room is dirty.")

    task.status = "COMPLETED"
    task.completed_at = utc_now()
    if task.task_type == "CLEANING":
        room.status = "READY"
    db.commit()
    return room_detail(db, number)


def _extract_request(message: str) -> dict:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("AI extraction is not configured.")
    model = quote(os.getenv("GEMINI_MODEL", "gemini-2.5-flash"), safe="")
    payload = {
        "systemInstruction": {
            "parts": [
                {
                    "text": (
                    "Extract a hotel guest message as JSON only with string arrays "
                    "requests, tasks, and notes. Do not invent details. If unclear, "
                    "return empty arrays. A task is a concrete staff action."
                    )
                }
            ]
        },
        "contents": [{"role": "user", "parts": [{"text": message}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0},
    }
    request = Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps(payload).encode("utf-8"),
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=15) as response:
            result = json.loads(response.read().decode("utf-8"))
        if not isinstance(result, dict):
            raise ValueError("Gemini returned an invalid result.")
        candidates = result.get("candidates")
        if not isinstance(candidates, list) or not candidates:
            raise ValueError("Gemini returned no candidate.")
        candidate = candidates[0]
        content = candidate.get("content") if isinstance(candidate, dict) else None
        parts = content.get("parts") if isinstance(content, dict) else None
        if not isinstance(parts, list):
            raise ValueError("Gemini returned invalid content.")
        text_parts = [
            part["text"]
            for part in parts
            if isinstance(part, dict) and isinstance(part.get("text"), str)
        ]
        if not text_parts:
            raise ValueError("Gemini returned no text.")
        content_text = "".join(text_parts)
        extracted = json.loads(content_text)
        if not isinstance(extracted, dict):
            raise ValueError("AI returned an invalid result.")
        values = {}
        for key in ("requests", "tasks", "notes"):
            items = extracted.get(key)
            if not isinstance(items, list) or any(not isinstance(item, str) for item in items):
                raise ValueError("AI returned an invalid result.")
            values[key] = [item.strip() for item in items if item.strip()]
        if not any(values.values()):
            raise ValueError("AI could not identify a clear request.")
        return values
    except (URLError, TimeoutError, KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError("AI extraction is unavailable or returned an invalid result.") from exc


def process_guest_request(db: Session, number: str, message: str) -> dict:
    room = find_room(db, number)
    request = GuestRequest(room_id=room.id, original_message=message.strip())
    try:
        extracted = _extract_request(message.strip())
        request.extracted_requests = extracted["requests"]
        request.required_tasks = extracted["tasks"]
        request.notes = extracted["notes"]
        request.status = "PROCESSED"
    except ValueError:
        request.status = "NEEDS_REVIEW"
    db.add(request)
    db.flush()
    for title in request.required_tasks:
        db.add(Task(room_id=room.id, title=title, task_type="GUEST_REQUEST"))
    db.commit()
    return room_detail(db, number)


def review_guest_request(db: Session, number: str, request_id: int) -> dict:
    room = find_room(db, number)
    request = db.scalar(
        select(GuestRequest).where(
            GuestRequest.id == request_id,
            GuestRequest.room_id == room.id,
        )
    )
    if request is None:
        raise LookupError(f"Guest request {request_id} was not found in room {number}.")
    if request.status != "NEEDS_REVIEW":
        raise ValueError("Only requests needing review can be marked reviewed.")
    request.status = "REVIEWED"
    db.commit()
    return room_detail(db, number)
