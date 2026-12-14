import json

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db, normalize_database_url
from app.main import app
from app.models import Cleaner, Room, Task


engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def setup_function():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestSession() as db:
        db.add_all(
            [
                Room(number="101", status="OCCUPIED", guest_name="Taylor Guest"),
                Room(number="102", status="DIRTY"),
                Cleaner(name="Maya Chen"),
            ]
        )
        db.flush()
        db.add(Task(room_id=2, title="Clean room after checkout", task_type="CLEANING"))
        db.commit()


def override_get_db():
    db = TestSession()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


def test_postgres_urls_use_psycopg3_driver():
    assert normalize_database_url("postgresql://db.example/stayops").drivername == "postgresql+psycopg"
    assert normalize_database_url("postgres://db.example/stayops").drivername == "postgresql+psycopg"


def test_checkout_creates_one_cleaning_task_and_rejects_duplicate_checkout():
    response = client.post("/api/rooms/101/checkout")
    assert response.status_code == 200
    assert response.json()["status"] == "DIRTY"
    assert response.json()["guest_name"] is None
    assert len([task for task in response.json()["tasks"] if task["task_type"] == "CLEANING"]) == 1

    duplicate = client.post("/api/rooms/101/checkout")
    assert duplicate.status_code == 409
    with TestSession() as db:
        tasks = db.query(Task).filter_by(room_id=1, task_type="CLEANING").all()
        assert len(tasks) == 1


def test_completing_cleaning_task_makes_room_ready():
    detail = client.get("/api/rooms/102").json()
    cleaning_task = next(task for task in detail["tasks"] if task["task_type"] == "CLEANING")
    response = client.post(f"/api/rooms/102/tasks/{cleaning_task['id']}/complete")
    assert response.status_code == 200
    assert response.json()["status"] == "READY"
    assert response.json()["tasks"][0]["status"] == "COMPLETED"


def test_assigning_cleaner_updates_pending_cleaning_task():
    with TestSession() as db:
        cleaner = db.query(Cleaner).filter_by(name="Maya Chen").one()
        cleaner_id = cleaner.id

    response = client.post("/api/rooms/102/assign-cleaner", json={"cleaner_id": cleaner_id})
    assert response.status_code == 200
    cleaning_task = next(task for task in response.json()["tasks"] if task["task_type"] == "CLEANING")
    assert cleaning_task["cleaner_name"] == "Maya Chen"


def test_guest_request_is_kept_for_staff_when_ai_is_unavailable(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    response = client.post(
        "/api/rooms/101/guest-requests",
        json={"message": "Please send extra towels and skip room cleaning today."},
    )
    assert response.status_code == 200
    request = response.json()["guest_requests"][0]
    assert request["original_message"] == "Please send extra towels and skip room cleaning today."
    assert request["status"] == "NEEDS_REVIEW"


def test_guest_request_uses_gemini_and_creates_extracted_tasks(monkeypatch):
    class MockResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def read(self):
            return json.dumps(
                {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {
                                        "text": json.dumps(
                                            {
                                                "requests": ["Extra towels"],
                                                "tasks": ["Deliver extra towels"],
                                                "notes": ["Skip room cleaning today"],
                                            }
                                        )
                                    }
                                ]
                            }
                        }
                    ]
                }
            ).encode()

    def mock_urlopen(request, timeout):
        assert request.full_url == (
            "https://generativelanguage.googleapis.com/v1beta/"
            "models/gemini-2.5-flash:generateContent"
        )
        assert request.get_header("X-goog-api-key") == "test-gemini-key"
        assert timeout == 15
        return MockResponse()

    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    monkeypatch.setattr("app.service.urlopen", mock_urlopen)
    response = client.post(
        "/api/rooms/101/guest-requests",
        json={"message": "Please send extra towels and skip room cleaning today."},
    )

    assert response.status_code == 200
    result = response.json()
    request = result["guest_requests"][0]
    assert request["status"] == "PROCESSED"
    assert request["extracted_requests"] == ["Extra towels"]
    assert request["required_tasks"] == ["Deliver extra towels"]
    assert request["notes"] == ["Skip room cleaning today"]
    assert any(task["title"] == "Deliver extra towels" for task in result["tasks"])


def test_invalid_gemini_response_is_saved_for_staff_review(monkeypatch):
    class MockResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def read(self):
            return b'{"candidates":[]}'

    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    monkeypatch.setattr("app.service.urlopen", lambda *_args, **_kwargs: MockResponse())
    response = client.post(
        "/api/rooms/101/guest-requests",
        json={"message": "Please bring more towels."},
    )

    assert response.status_code == 200
    request = response.json()["guest_requests"][0]
    assert request["original_message"] == "Please bring more towels."
    assert request["status"] == "NEEDS_REVIEW"
