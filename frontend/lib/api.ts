export type RoomStatus = "OCCUPIED" | "DIRTY" | "READY";

export type Task = {
  id: number;
  title: string;
  task_type: string;
  status: string;
  cleaner_id: number | null;
  cleaner_name: string | null;
  created_at: string;
};

export type GuestRequest = {
  id: number;
  original_message: string;
  extracted_requests: string[];
  required_tasks: string[];
  notes: string[];
  status: string;
  created_at: string;
};

export type Room = {
  number: string;
  status: RoomStatus;
  guest_name: string | null;
  guest_count: number;
  assigned_cleaner: string | null;
  pending_task_count: number;
  tasks: Task[];
  guest_requests: GuestRequest[];
};

export type Cleaner = { id: number; name: string };

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      ...options,
      headers: { "Content-Type": "application/json", ...options?.headers },
      cache: "no-store",
    });
  } catch {
    throw new Error("Cannot reach StayOps. Check that the housekeeping API is running.");
  }
  const result = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = result && typeof result.detail === "string" ? result.detail : "The request could not be completed.";
    throw new Error(detail);
  }
  return result as T;
}
