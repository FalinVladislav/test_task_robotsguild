import { useEffect, useRef, useState, type FormEvent } from "react";
import { analyzeMeeting, ApiError } from "../api/meetingApi";
import type { MeetingResult } from "../types/meeting";
import { EMPTY_TRANSCRIPT_MESSAGE, isBlankTranscript } from "../validation";

const EXAMPLE = "Договорились выпустить первую версию в пятницу. Аня подготовит макет, Борис проверит форму.";
const MAX = 20_000;

export function useMeetingAnalysis() {
  const [text, setText] = useState("");
  const [result, setResult] = useState<MeetingResult | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(false);
  const [cooldown, setCooldown] = useState(0);
  const pending = useRef<AbortController | null>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const resultRef = useRef<HTMLHeadingElement>(null);
  const count = Array.from(text.replace(/\r\n?/g, "\n")).length;
  useEffect(() => () => { pending.current?.abort(); pending.current = null; }, []);
  useEffect(() => {
    if (!cooldown) return;
    const timer = window.setTimeout(() => setCooldown(value => Math.max(0, value - 1)), 1000);
    return () => window.clearTimeout(timer);
  }, [cooldown]);
  useEffect(() => {
    if (result && window.matchMedia("(max-width: 760px)").matches) resultRef.current?.focus();
  }, [result]);
  function changeText(value: string) {
    setText(value);
    setError(isBlankTranscript(value)
      ? new ApiError("empty_transcript", EMPTY_TRANSCRIPT_MESSAGE)
      : null);
    setResult(null);
  }
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (pending.current || cooldown) return;
    if (isBlankTranscript(text)) {
      setError(new ApiError("empty_transcript", EMPTY_TRANSCRIPT_MESSAGE));
      inputRef.current?.focus(); return;
    }
    if (count > MAX) {
      setError(new ApiError("input_too_long", "Сократите текст до 20 000 символов."));
      inputRef.current?.focus(); return;
    }
    const controller = new AbortController();
    pending.current = controller;
    setLoading(true); setError(null); setResult(null);
    try {
      const output = await analyzeMeeting(text, controller.signal);
      if (pending.current === controller) setResult(output);
    } catch (failure) {
      if (pending.current === controller) {
        const apiError = failure instanceof ApiError ? failure : new ApiError("internal_error", "Не удалось обработать встречу. Попробуйте ещё раз.");
        setError(apiError); setCooldown(apiError.retryAfter);
      }
    } finally {
      if (pending.current === controller) { pending.current = null; setLoading(false); }
    }
  }
  const validation = Boolean(error && ["empty_transcript","input_too_long","invalid_input","insufficient_input"].includes(error.code));
  return {
    text,
    result,
    error,
    loading,
    cooldown,
    inputRef,
    resultRef,
    count,
    max: MAX,
    validation,
    changeText,
    insertExample: () => changeText(EXAMPLE),
    submit,
  };
}
