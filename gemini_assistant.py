"""
gemini_assistant.py - Google Gemini AI Study Companion for TaskFlow.

Uses the official Google Gen AI Python SDK (`google-genai`) and reads
GEMINI_API_KEY from environment / local `.env` file. Grounds every reply,
task prioritisation, breakdown, and daily study plan strictly in live
SQLite task data without inventing tasks or modifying the database directly.
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import date
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import types

DEFAULT_MODEL = "gemini-2.5-flash"
ENV_PATH = Path(__file__).resolve().parent / ".env"

SUGGESTED_QUESTIONS: tuple[str, ...] = (
    "What should I complete first today?",
    "Which assignment is most urgent?",
    "Break my top pending task into smaller steps.",
    "Build a realistic daily study plan for today.",
    "What should I focus on this week?",
    "Am I falling behind?",
)


def get_api_key() -> str:
    """Load local .env if present and return sanitized GEMINI_API_KEY."""
    load_dotenv(dotenv_path=ENV_PATH, override=False)
    key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not key or key.lower() in {"your_gemini_api_key_here", "replace_me", "none"}:
        return ""
    return key


def get_configured_model() -> str:
    """Return Gemini model name (defaults to gemini-2.5-flash)."""
    load_dotenv(dotenv_path=ENV_PATH, override=False)
    model = (os.getenv("GEMINI_MODEL") or "").strip()
    return model or DEFAULT_MODEL


def is_gemini_configured() -> bool:
    """Return True if a non-placeholder GEMINI_API_KEY is available."""
    return bool(get_api_key())


def compute_context_signature(
    tasks: list[dict[str, Any]],
    reference_date: date | None = None,
) -> str:
    """Create a deterministic digest of current tasks to detect DB changes."""
    ref = (reference_date or date.today()).isoformat()
    payload = [
        (
            t.get("task_id"),
            t.get("task_name"),
            t.get("description", ""),
            t.get("priority"),
            t.get("due_date"),
            t.get("status"),
        )
        for t in sorted(tasks, key=lambda item: int(item.get("task_id", 0)))
    ]
    raw = json.dumps({"date": ref, "tasks": payload}, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def build_task_context(
    tasks: list[dict[str, Any]],
    metrics: dict[str, Any],
    reference_date: date | None = None,
) -> str:
    """Serialize live SQLite tasks and summary metrics into grounded prompt context."""
    today = reference_date or date.today()
    lines = [
        f"Current Date: {today.isoformat()}",
        (
            "Task Summary Metrics -> "
            f"Total: {metrics.get('total_tasks', 0)}, "
            f"Pending: {metrics.get('pending_tasks', 0)}, "
            f"In Progress: {metrics.get('in_progress_tasks', 0)}, "
            f"Completed: {metrics.get('completed_tasks', 0)}, "
            f"Overdue: {metrics.get('overdue_tasks', 0)}, "
            f"Completion Rate: {metrics.get('completion_percentage', 0.0)}%"
        ),
    ]

    if not tasks:
        lines.append(
            "Tasks in SQLite Database: NONE (the student currently has 0 saved tasks)."
        )
        return "\n".join(lines)

    lines.append("Actual Tasks in SQLite Database:")
    for t in tasks:
        due_str = str(t.get("due_date", ""))
        status = str(t.get("status", "Pending"))
        urgency_note = "Completed"
        if status != "Completed" and due_str:
            try:
                due_d = date.fromisoformat(due_str)
                delta = (due_d - today).days
                if delta < 0:
                    urgency_note = f"OVERDUE by {abs(delta)} day(s)"
                elif delta == 0:
                    urgency_note = "DUE TODAY"
                elif delta <= 7:
                    urgency_note = f"Due in {delta} day(s)"
                else:
                    urgency_note = f"Due in {delta} day(s)"
            except ValueError:
                urgency_note = "Unknown due date"

        desc = (t.get("description") or "").strip()
        desc_text = desc if desc else "No description provided"
        lines.append(
            f"- [ID #{t.get('task_id')}] {t.get('task_name')} | "
            f"Priority: {t.get('priority')} | Due: {due_str} ({urgency_note}) | "
            f"Status: {status} | Description: {desc_text}"
        )

    return "\n".join(lines)


def _build_system_instruction(task_context: str) -> str:
    """Create strict grounded system instructions for Gemini Study Companion."""
    return (
        "You are TaskFlow Study Companion, an encouraging, practical AI study assistant "
        "embedded inside the TaskFlow personal task manager.\n\n"
        "STRICT GROUNDING & SAFETY RULES:\n"
        "1. Base every recommendation, priority decision, task breakdown, and daily study plan "
        "ONLY on the actual SQLite task list provided below.\n"
        "2. NEVER invent tasks, assignments, subjects, or deadlines that are not in the task list. "
        "If the task list is empty, clearly inform the student there are no tasks yet and suggest adding one in TaskFlow.\n"
        "3. When generating a daily study plan or pending priorities, EXCLUDE tasks whose status is 'Completed' "
        "(you may briefly acknowledge completed progress if helpful).\n"
        "4. Clearly distinguish your AI suggestions from actual database changes. You do NOT have SQL access "
        "and cannot modify or complete tasks—never claim you saved, edited, or marked a task completed.\n"
        "5. Do not ask for or echo personal sensitive information.\n"
        "6. Keep responses clear, well-structured, concise, and actionable for students.\n\n"
        f"LIVE DATABASE CONTEXT:\n{task_context}"
    )


def classify_gemini_error(exc: Exception) -> str:
    """Map Gemini SDK / network / auth errors into safe, user-friendly messages."""
    msg = str(exc).lower()
    if any(
        token in msg
        for token in (
            "api_key_invalid",
            "api key not valid",
            "invalid api key",
            "permission_denied",
            "unauthenticated",
            "401",
            "403",
        )
    ):
        return (
            "Gemini API authentication failed. Please check that `GEMINI_API_KEY` in your "
            "`.env` file or environment is a valid Google Gemini API key."
        )
    if any(
        token in msg
        for token in ("resource_exhausted", "quota", "rate limit", "too many requests", "429")
    ):
        return (
            "Gemini API quota or rate limit was reached. Please wait a moment and try again, "
            "or check your Google AI Studio quota."
        )
    if any(
        token in msg
        for token in (
            "connect",
            "timeout",
            "timed out",
            "network",
            "dns",
            "name resolution",
            "unavailable",
            "503",
            "502",
            "504",
        )
    ):
        return (
            "Could not reach the Gemini API service right now due to a network or service outage. "
            "Your tasks in SQLite are safe—please try again shortly."
        )
    return (
        "Gemini AI could not complete this request right now. "
        "You can continue managing all tasks, calendar events, and analytics normally."
    )


def _create_client(api_key: str) -> genai.Client:
    """Instantiate the official Google Gen AI SDK client."""
    return genai.Client(api_key=api_key)


def _format_contents(
    user_message: str,
    chat_history: list[dict[str, str]] | None = None,
) -> list[types.Content]:
    """Convert session chat history + new user prompt into Gemini Content objects."""
    contents: list[types.Content] = []
    if chat_history:
        for msg in chat_history[-12:]:
            role_raw = msg.get("role", "user")
            text = (msg.get("content") or "").strip()
            if not text:
                continue
            gemini_role = "model" if role_raw == "assistant" else "user"
            contents.append(
                types.Content(
                    role=gemini_role,
                    parts=[types.Part.from_text(text=text)],
                )
            )

    contents.append(
        types.Content(
            role="user",
            parts=[types.Part.from_text(text=user_message.strip())],
        )
    )
    return contents


def generate_study_reply(
    user_message: str,
    tasks: list[dict[str, Any]],
    metrics: dict[str, Any],
    chat_history: list[dict[str, str]] | None = None,
    reference_date: date | None = None,
    api_key: str | None = None,
    client: Any | None = None,
) -> dict[str, Any]:
    """
    Send a student question to Gemini with live SQLite task context and history.

    Returns dict with keys: ok (bool), reply (str), error (str | None), model (str).
    """
    cleaned_prompt = (user_message or "").strip()
    if not cleaned_prompt:
        return {
            "ok": False,
            "reply": "Please type a question or pick one of the suggested prompts below.",
            "error": "empty_prompt",
            "model": get_configured_model(),
        }

    resolved_key = api_key if api_key is not None else get_api_key()
    model_name = get_configured_model()
    if client is None and not resolved_key:
        return {
            "ok": False,
            "reply": (
                "Gemini API key is not configured yet. Add `GEMINI_API_KEY=your_key` to a local "
                "`.env` file (or environment variable) and refresh to chat with Your Study Companion."
            ),
            "error": "missing_api_key",
            "model": model_name,
        }

    task_context = build_task_context(tasks, metrics, reference_date=reference_date)
    system_instruction = _build_system_instruction(task_context)
    contents = _format_contents(cleaned_prompt, chat_history=chat_history)

    try:
        active_client = client if client is not None else _create_client(resolved_key)
        response = active_client.models.generate_content(
            model=model_name,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.35,
            ),
        )
        reply_text = (getattr(response, "text", None) or "").strip()
        if not reply_text:
            return {
                "ok": False,
                "reply": "Gemini returned an empty response. Please try rephrasing your question.",
                "error": "empty_response",
                "model": model_name,
            }
        return {
            "ok": True,
            "reply": reply_text,
            "error": None,
            "model": model_name,
        }
    except Exception as exc:
        return {
            "ok": False,
            "reply": classify_gemini_error(exc),
            "error": type(exc).__name__,
            "model": model_name,
        }


def _strip_json_fences(raw_text: str) -> str:
    """Strip optional markdown code fences around JSON output."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return cleaned


def generate_dashboard_recommendations(
    tasks: list[dict[str, Any]],
    metrics: dict[str, Any],
    reference_date: date | None = None,
    api_key: str | None = None,
    client: Any | None = None,
) -> dict[str, Any]:
    """
    Generate structured Gemini recommendations for the Dashboard AI Briefing panel.

    Returns dict with keys:
    ok, top_task, why_recommended, next_steps (list[str]), daily_study_plan (list[str]),
    status_note (str | None), error (str | None), model (str).
    """
    model_name = get_configured_model()
    active_tasks = [t for t in tasks if t.get("status") != "Completed"]

    if not tasks:
        return {
            "ok": True,
            "top_task": "No tasks recorded yet",
            "why_recommended": "Your TaskFlow SQLite workspace is currently empty.",
            "next_steps": [
                "Open 'Add Task' to record your upcoming assignments or study goals.",
                "Assign realistic priorities and due dates so Gemini can order your day.",
            ],
            "daily_study_plan": [
                "Add your first task to generate a personalized Gemini daily study plan."
            ],
            "status_note": "Add tasks to unlock live Gemini prioritisation.",
            "error": None,
            "model": model_name,
        }

    if not active_tasks:
        return {
            "ok": True,
            "top_task": "All current tasks are completed!",
            "why_recommended": "You have zero Pending or In Progress tasks remaining.",
            "next_steps": [
                "Review upcoming coursework and add new tasks when ready.",
                "Use Task Analytics to review your completion progress.",
            ],
            "daily_study_plan": [
                "No pending tasks scheduled—enjoy your completed progress or plan ahead."
            ],
            "status_note": "100% of stored tasks are marked Completed.",
            "error": None,
            "model": model_name,
        }

    resolved_key = api_key if api_key is not None else get_api_key()
    if client is None and not resolved_key:
        return {
            "ok": False,
            "top_task": "Gemini API Key Required",
            "why_recommended": (
                "Add your GEMINI_API_KEY in a local .env file to enable live Gemini "
                "prioritisation and study plans on the dashboard."
            ),
            "next_steps": [
                "Copy .env.example to .env in the TaskFlow project root.",
                "Paste your Google Gemini API key into GEMINI_API_KEY and click Refresh AI.",
            ],
            "daily_study_plan": [
                "Gemini daily study plan will appear automatically once GEMINI_API_KEY is configured."
            ],
            "status_note": "Gemini unavailable (missing GEMINI_API_KEY).",
            "error": "missing_api_key",
            "model": model_name,
        }

    task_context = build_task_context(tasks, metrics, reference_date=reference_date)
    system_instruction = _build_system_instruction(task_context)

    prompt = (
        "Analyze the student's actual SQLite tasks and return STRICT JSON ONLY (no markdown) "
        "with this exact structure:\n"
        "{\n"
        '  "top_task": "Exact task name (and ID) of the single highest-priority active task to do first",\n'
        '  "why_recommended": "1-2 concise sentences explaining why based on priority, due date, and overdue status",\n'
        '  "next_steps": ["Step 1", "Step 2", "Step 3"],\n'
        '  "daily_study_plan": ["Ordered plan item 1", "Ordered plan item 2", "Ordered plan item 3"]\n'
        "}\n"
        "Rules: Exclude Completed tasks from top_task and daily_study_plan. "
        "Never invent tasks not in the database."
    )

    try:
        active_client = client if client is not None else _create_client(resolved_key)
        response = active_client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.25,
                response_mime_type="application/json",
            ),
        )
        raw = _strip_json_fences(getattr(response, "text", None) or "")
        parsed = json.loads(raw)
        top_task = str(parsed.get("top_task") or "").strip() or active_tasks[0]["task_name"]
        why_rec = str(parsed.get("why_recommended") or "").strip()
        next_steps = [
            str(s).strip()
            for s in (parsed.get("next_steps") or [])
            if str(s).strip()
        ]
        study_plan = [
            str(s).strip()
            for s in (parsed.get("daily_study_plan") or [])
            if str(s).strip()
        ]
        if not next_steps:
            next_steps = ["Review task requirements and start with the first concrete milestone."]
        if not study_plan:
            study_plan = [f"Focus block 1: Work on {top_task}"]

        return {
            "ok": True,
            "top_task": top_task,
            "why_recommended": why_rec or "Recommended based on current priority and deadline urgency.",
            "next_steps": next_steps[:4],
            "daily_study_plan": study_plan[:5],
            "status_note": f"Powered by {model_name} using live SQLite records",
            "error": None,
            "model": model_name,
        }
    except Exception as exc:
        friendly = classify_gemini_error(exc)
        return {
            "ok": False,
            "top_task": "Gemini Recommendations Temporarily Unavailable",
            "why_recommended": friendly,
            "next_steps": [
                "Review your Today's Priorities and Upcoming Tasks panels below.",
                "Try clicking Refresh AI once connectivity or quota is restored.",
            ],
            "daily_study_plan": [
                "Live AI study plan could not be generated right now."
            ],
            "status_note": friendly,
            "error": type(exc).__name__,
            "model": model_name,
        }
