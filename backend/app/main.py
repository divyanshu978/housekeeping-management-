from contextlib import asynccontextmanager
import os

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from .models import Cleaner, Room, Task
from .schemas import AssignCleanerIn, CreateTaskIn, GuestRequestIn, RoomDetail
from . import service


def initialize_database() -> None:
    Base.metadata.create_all(bind=engine)
    with Session(engine) as db:
        if db.scalar(select(Room.id).limit(1)) is not None:
            return
        cleaners = [Cleaner(name=name) for name in ("Maya Chen", "Luis Ortega", "Asha Patel")]
        db.add_all(cleaners)
        db.flush()
        rooms = [
            Room(number="101", status="OCCUPIED", guest_name="Morgan Lee", guest_count=2),
            Room(number="102", status="DIRTY", guest_name=None),
            Room(number="103", status="READY", guest_name=None),
            Room(number="104", status="OCCUPIED", guest_name="Sam Rivera", guest_count=1),
            Room(number="105", status="DIRTY", guest_name=None),
            Room(number="106", status="READY", guest_name=None),
            Room(number="107", status="OCCUPIED", guest_name="Jamie Park", guest_count=2),
            Room(number="108", status="DIRTY", guest_name=None),
            Room(number="109", status="READY", guest_name=None),
            Room(number="110", status="OCCUPIED", guest_name="Alex Morgan", guest_count=1),
        ]
        db.add_all(rooms)
        db.flush()
        db.add_all(
            [
                Task(room_id=rooms[1].id, title="Clean room after checkout", task_type="CLEANING", cleaner_id=cleaners[0].id),
                Task(room_id=rooms[4].id, title="Clean room after checkout", task_type="CLEANING", cleaner_id=cleaners[1].id),
                Task(room_id=rooms[7].id, title="Clean room after checkout", task_type="CLEANING"),
            ]
        )
        db.commit()


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize_database()
    yield


app = FastAPI(title="StayOps Housekeeping API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in os.getenv("FRONTEND_ORIGINS", "http://localhost:3000").split(",")
        if origin.strip()
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)


def run_action(action):
    try:
        return action()
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/rooms", response_model=list[RoomDetail])
def get_rooms(db: Session = Depends(get_db)):
    return service.list_rooms(db)


@app.get("/api/rooms/{number}", response_model=RoomDetail)
def get_room(number: str, db: Session = Depends(get_db)):
    return run_action(lambda: service.room_detail(db, number))


@app.get("/api/cleaners")
def get_cleaners(db: Session = Depends(get_db)):
    return [{"id": cleaner.id, "name": cleaner.name} for cleaner in db.scalars(select(Cleaner).order_by(Cleaner.name)).all()]


@app.post("/api/rooms/{number}/checkout", response_model=RoomDetail)
def checkout(number: str, db: Session = Depends(get_db)):
    return run_action(lambda: service.checkout_guest(db, number))


@app.post("/api/rooms/{number}/assign-cleaner", response_model=RoomDetail)
def assign_room_cleaner(number: str, body: AssignCleanerIn, db: Session = Depends(get_db)):
    return run_action(lambda: service.assign_cleaner(db, number, body.cleaner_id))


@app.post("/api/rooms/{number}/tasks", response_model=RoomDetail)
def add_task(number: str, body: CreateTaskIn, db: Session = Depends(get_db)):
    return run_action(lambda: service.create_task(db, number, body.title))


@app.post("/api/rooms/{number}/tasks/{task_id}/complete", response_model=RoomDetail)
def finish_task(number: str, task_id: int, db: Session = Depends(get_db)):
    return run_action(lambda: service.complete_task(db, number, task_id))


@app.post("/api/rooms/{number}/guest-requests", response_model=RoomDetail)
def add_guest_request(number: str, body: GuestRequestIn, db: Session = Depends(get_db)):
    return run_action(lambda: service.process_guest_request(db, number, body.message))


@app.post("/api/rooms/{number}/guest-requests/{request_id}/review", response_model=RoomDetail)
def mark_request_reviewed(number: str, request_id: int, db: Session = Depends(get_db)):
    return run_action(lambda: service.review_guest_request(db, number, request_id))
