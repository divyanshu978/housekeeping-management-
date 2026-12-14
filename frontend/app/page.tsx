"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { api, Cleaner, Room, RoomStatus, Task } from "@/lib/api";

const sections: { status: RoomStatus; title: string }[] = [
  { status: "OCCUPIED", title: "Occupied" },
  { status: "DIRTY", title: "Dirty" },
  { status: "READY", title: "Ready" },
];

function statusLabel(status: RoomStatus) {
  return status.charAt(0) + status.slice(1).toLowerCase();
}

export default function Home() {
  const [rooms, setRooms] = useState<Room[]>([]);
  const [cleaners, setCleaners] = useState<Cleaner[]>([]);
  const [selectedRoom, setSelectedRoom] = useState<Room | null>(null);
  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [taskTitle, setTaskTitle] = useState("");
  const [guestMessage, setGuestMessage] = useState("");
  const [cleanerId, setCleanerId] = useState("");

  const loadData = useCallback(async () => {
    setError("");
    try {
      const [roomData, cleanerData] = await Promise.all([
        api<Room[]>("/api/rooms"),
        api<Cleaner[]>("/api/cleaners"),
      ]);
      setRooms(roomData);
      setCleaners(cleanerData);
      setSelectedRoom((current) => current ? roomData.find((room) => room.number === current.number) ?? null : null);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load rooms.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void loadData(); }, [loadData]);

  const today = useMemo(
    () => new Intl.DateTimeFormat("en", { weekday: "long", month: "long", day: "numeric", year: "numeric" }).format(new Date()),
    [],
  );
  const totalRooms = rooms.length;

  async function performAction(action: () => Promise<Room>, successMessage: string) {
    if (!selectedRoom) return;
    setWorking(true);
    setError("");
    setNotice("");
    try {
      const updatedRoom = await action();
      setRooms((current) => current.map((room) => room.number === updatedRoom.number ? updatedRoom : room));
      setSelectedRoom(updatedRoom);
      setNotice(successMessage);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "The action could not be completed.");
    } finally {
      setWorking(false);
    }
  }

  function onCheckout() {
    if (!selectedRoom || !window.confirm(`Check out the guest in room ${selectedRoom.number}?`)) return;
    void performAction(
      () => api<Room>(`/api/rooms/${selectedRoom.number}/checkout`, { method: "POST" }),
      `Room ${selectedRoom.number} checked out. A cleaning task was created.`,
    );
  }

  function onAssignCleaner(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!cleanerId) return;
    void performAction(
      () => api<Room>(`/api/rooms/${selectedRoom?.number}/assign-cleaner`, {
        method: "POST",
        body: JSON.stringify({ cleaner_id: Number(cleanerId) }),
      }),
      "Cleaner assigned.",
    );
  }

  function onCreateTask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedRoom || !taskTitle.trim()) return;
    void performAction(
      () => api<Room>(`/api/rooms/${selectedRoom.number}/tasks`, {
        method: "POST",
        body: JSON.stringify({ title: taskTitle.trim() }),
      }),
      "Task added.",
    );
    setTaskTitle("");
  }

  function onGuestRequest(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedRoom || !guestMessage.trim()) return;
    const message = guestMessage.trim();
    void performAction(
      () => api<Room>(`/api/rooms/${selectedRoom.number}/guest-requests`, {
        method: "POST",
        body: JSON.stringify({ message }),
      }),
      "Guest request saved. Check its review status below.",
    );
    setGuestMessage("");
  }

  function onCompleteTask(task: Task) {
    if (!selectedRoom) return;
    void performAction(
      () => api<Room>(`/api/rooms/${selectedRoom.number}/tasks/${task.id}/complete`, { method: "POST" }),
      task.task_type === "CLEANING" ? "Cleaning completed. Room marked ready." : "Task completed.",
    );
  }

  function onReviewRequest(requestId: number) {
    if (!selectedRoom) return;
    void performAction(
      () => api<Room>(`/api/rooms/${selectedRoom.number}/guest-requests/${requestId}/review`, { method: "POST" }),
      "Request marked reviewed.",
    );
  }

  return (
    <>
      <header className="topbar">
        <div className="shell topbar-inner">
          <div className="brand">
            <div className="brand-mark" aria-hidden="true">S</div>
            <span className="brand-name">StayOps</span>
            <span className="brand-divider" />
            <span className="brand-section">Housekeeping</span>
          </div>
          <time className="date">{today}</time>
        </div>
      </header>

      <main className="shell main">
        <div className="page-heading">
          <div>
            <div className="eyebrow">Daily operations</div>
            <h1>Housekeeping</h1>
            <p className="subheading">Room status and work in progress</p>
          </div>
          <div className="day-summary">{totalRooms} rooms · Select a room to view details</div>
        </div>

        {error && <div className="feedback error" role="alert">{error}</div>}
        {notice && <div className="feedback" role="status">{notice}</div>}
        {loading ? (
          <div className="loading" role="status">Loading today&apos;s rooms…</div>
        ) : rooms.length === 0 ? (
          <div className="feedback">No rooms are available yet. Check the housekeeping API setup.</div>
        ) : (
          <div className="sections">
            {sections.map((section) => {
              const sectionRooms = rooms.filter((room) => room.status === section.status);
              return (
                <section className="room-section" key={section.status} aria-label={`${section.title} rooms`}>
                  <div className="section-heading">
                    <span className="section-title">{section.title}</span>
                    <span className="section-count">{sectionRooms.length} rooms</span>
                  </div>
                  {sectionRooms.length ? (
                    <div className="room-list">
                      {sectionRooms.map((room) => (
                        <button className="room-card" key={room.number} onClick={() => { setSelectedRoom(room); setError(""); setNotice(""); }}>
                          <span className="room-topline">
                            <span className="room-number">{room.number}</span>
                            <span className={`status status-${room.status.toLowerCase()}`}>{statusLabel(room.status)}</span>
                          </span>
                          <span className="room-guest">
                            {room.guest_name ? `${room.guest_name} · ${room.guest_count} ${room.guest_count === 1 ? "guest" : "guests"}` : "No guest checked in"}
                          </span>
                          <span className="room-meta">
                            <span>{room.assigned_cleaner ?? (room.status === "DIRTY" ? "Cleaner unassigned" : "No cleaner assigned")}</span>
                            <span>{room.pending_task_count ? `${room.pending_task_count} task${room.pending_task_count > 1 ? "s" : ""}` : "—"}</span>
                          </span>
                        </button>
                      ))}
                    </div>
                  ) : <div className="empty-column">No {section.title.toLowerCase()} rooms</div>}
                </section>
              );
            })}
          </div>
        )}
      </main>

      {selectedRoom && (
        <div className="overlay" onMouseDown={(event) => { if (event.target === event.currentTarget) setSelectedRoom(null); }}>
          <aside className="panel" role="dialog" aria-modal="true" aria-labelledby="room-panel-title">
            <div className="panel-head">
              <div>
                <h2 className="panel-title" id="room-panel-title">Room {selectedRoom.number}</h2>
                <div className="detail-status">{statusLabel(selectedRoom.status)}</div>
              </div>
              <button className="close-button" aria-label="Close room details" onClick={() => setSelectedRoom(null)}>×</button>
            </div>

            <div className="detail-block">
              <div className="detail-label">Guest</div>
              <div className="detail-value">
                {selectedRoom.guest_name
                  ? `${selectedRoom.guest_name} · ${selectedRoom.guest_count} ${selectedRoom.guest_count === 1 ? "guest" : "guests"}`
                  : "No guest currently checked in"}
              </div>
            </div>

            {selectedRoom.status === "DIRTY" && (
              <div className="detail-block">
                <div className="detail-label">Assign cleaner</div>
                <form className="form-row" onSubmit={onAssignCleaner}>
                  <select className="select" aria-label="Cleaner" value={cleanerId} onChange={(event) => setCleanerId(event.target.value)} required>
                    <option value="">Choose a cleaner</option>
                    {cleaners.map((cleaner) => <option value={cleaner.id} key={cleaner.id}>{cleaner.name}</option>)}
                  </select>
                  <button className="primary-button" disabled={working || !cleanerId}>Assign</button>
                </form>
              </div>
            )}

            <div className="detail-block">
              <div className="detail-label">Tasks</div>
              {selectedRoom.tasks.length ? selectedRoom.tasks.map((task) => (
                <div className="task-row" key={task.id}>
                  <div>
                    <div className="task-title">{task.title}</div>
                    <div className="task-subtitle">{task.cleaner_name ? `Assigned to ${task.cleaner_name}` : task.task_type === "CLEANING" ? "Cleaner unassigned" : "Guest request"}</div>
                  </div>
                  {task.status === "PENDING" ? (
                    <button className="secondary-button" disabled={working} onClick={() => onCompleteTask(task)}>Complete</button>
                  ) : <span className="task-state">Done</span>}
                </div>
              )) : <div className="detail-value">No tasks pending.</div>}

              <form className="form-row" onSubmit={onCreateTask}>
                <input className="field" placeholder="Add a task…" value={taskTitle} onChange={(event) => setTaskTitle(event.target.value)} maxLength={240} />
                <button className="secondary-button" disabled={working || taskTitle.trim().length < 2}>Add</button>
              </form>
            </div>

            <div className="detail-block">
              <div className="detail-label">Guest requests</div>
              {selectedRoom.guest_requests.map((request) => (
                <div className="request-card" key={request.id}>
                  <div className="request-message">“{request.original_message}”</div>
                  <div className="request-tag">{request.status === "PROCESSED" ? "AI processed" : request.status.replace("_", " ")}</div>
                  {request.extracted_requests.length > 0 && <ul className="request-list">{request.extracted_requests.map((item, index) => <li key={`${request.id}-request-${index}`}>{item}</li>)}</ul>}
                  {request.required_tasks.length > 0 && <ul className="request-list">{request.required_tasks.map((item, index) => <li key={`${request.id}-task-${index}`}>Task: {item}</li>)}</ul>}
                  {request.notes.map((item, index) => <div className="task-subtitle" key={`${request.id}-note-${index}`}>Note: {item}</div>)}
                  {request.status === "NEEDS_REVIEW" && <button className="secondary-button full-button" disabled={working} onClick={() => onReviewRequest(request.id)}>Mark reviewed</button>}
                </div>
              ))}
              {selectedRoom.guest_requests.length === 0 && <div className="detail-value">No guest requests recorded.</div>}
              <form onSubmit={onGuestRequest}>
                <textarea className="textarea" placeholder="Record a guest request…" value={guestMessage} onChange={(event) => setGuestMessage(event.target.value)} maxLength={3000} />
                <button className="secondary-button full-button" disabled={working || guestMessage.trim().length < 3}>Save guest request</button>
              </form>
            </div>

            {selectedRoom.status === "OCCUPIED" && (
              <div className="danger-action">
                <button className="primary-button full-button" disabled={working} onClick={onCheckout}>Check out guest</button>
              </div>
            )}
          </aside>
        </div>
      )}
    </>
  );
}
