import type { MeetingResult } from "../types/meeting";
import { EMPTY_TRANSCRIPT_MESSAGE, isBlankTranscript } from "../validation";

export class ApiError extends Error {
  constructor(public code: string, message: string, public retryAfter = 0) {
    super(message);
  }
}
const record = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);
function validResult(value: unknown): value is MeetingResult {
  return record(value) && typeof value.summary === "string" && value.summary.trim().length > 0 &&
    Array.isArray(value.tasks) && value.tasks.every(task => record(task) &&
      typeof task.description === "string" && task.description.trim().length > 0 &&
      Array.isArray(task.assignees) && task.assignees.every((name: unknown) => typeof name === "string" && name.trim()) &&
      (task.deadline === null || typeof task.deadline === "string"));
}
export async function analyzeMeeting(transcript: string, signal: AbortSignal): Promise<MeetingResult> {
  if (isBlankTranscript(transcript)) {
    throw new ApiError("empty_transcript", EMPTY_TRANSCRIPT_MESSAGE);
  }
  const controller = new AbortController();
  const abort = () => controller.abort();
  signal.addEventListener("abort", abort, { once: true });
  if (signal.aborted) abort();
  const timer = window.setTimeout(abort, 50_000);
  try {
    const response = await fetch("/api/meetings/analyze", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ transcript }), signal: controller.signal,
    });
    const value: unknown = await response.json().catch(() => null);
    if (!response.ok) {
      if (record(value) && record(value.error) && typeof value.error.code === "string" && typeof value.error.message === "string") {
        throw new ApiError(value.error.code, value.error.message, Number(response.headers.get("Retry-After")) || 0);
      }
      throw new ApiError("unavailable", "Сервис временно недоступен. Попробуйте ещё раз.");
    }
    if (!validResult(value)) throw new ApiError("invalid_result", "Не удалось получить полные итоги. Попробуйте ещё раз.");
    return value;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (controller.signal.aborted) throw new ApiError("analysis_timeout", "Обработка заняла слишком много времени. Попробуйте ещё раз.");
    throw new ApiError("network_error", "Не удалось связаться с сервером. Проверьте подключение и повторите.");
  } finally {
    window.clearTimeout(timer);
    signal.removeEventListener("abort", abort);
  }
}
