"""
tests/test_taskflow.py - Comprehensive automated verification suite for TaskFlow.

Covers:
A. Existing TaskFlow & Migration Features:
  1. Empty database initialization & schema validation (with description column)
  2. Safe non-destructive migration of legacy 5-column tasks.db preserving existing records
  3. Adding High/Medium/Low tasks with descriptions
  4. Viewing, editing, completing, deleting, searching, and filtering tasks
  5. Monthly calendar queries (month grouping, date selection, today's priorities)
  6. Dashboard counts, analytics, GROUP BY summaries, and restart persistence
  7. Full Streamlit AppTest UI traversal across all 6 pages (including Calendar & Study Assistant)

B. Gemini Study Assistant Features:
  8. Context generation from live SQLite records & change-detection signature
  9. Natural-language questions, follow-up conversation history, task breakdown, daily study plan
  10. Dashboard recommendations & automatic refresh when tasks change
  11. Empty task list handling
  12. Error handling for missing key, invalid API key (401/403), quota exceeded (429), and connection/outage errors
"""

from __future__ import annotations

import json
import sqlite3
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from streamlit.testing.v1 import AppTest

import database as db
import gemini_assistant as gemini


@pytest.fixture()
def temp_db(tmp_path: Path) -> Path:
    """Provide an isolated SQLite database path per test."""
    db_file = tmp_path / "test_tasks.db"
    db.init_db(db_file)
    return db_file


# ---------------------------------------------------------------------------
# Existing Feature & Safe Migration Tests
# ---------------------------------------------------------------------------
def test_01_empty_database_initialization_and_schema(temp_db: Path) -> None:
    """Verify tasks.db initializes cleanly with all mandatory columns + description."""
    assert temp_db.exists()
    with sqlite3.connect(temp_db) as conn:
        cols = conn.execute("PRAGMA table_info(tasks);").fetchall()
    col_names = [row[1] for row in cols]
    assert col_names == [
        "task_id",
        "task_name",
        "description",
        "priority",
        "due_date",
        "status",
    ]
    assert db.get_all_tasks(db_path=temp_db) == []
    assert db.get_total_tasks_count(db_path=temp_db) == 0
    assert db.get_pending_tasks_count(db_path=temp_db) == 0
    assert db.get_status_summary(db_path=temp_db) == {
        "Pending": 0,
        "In Progress": 0,
        "Completed": 0,
    }


def test_01b_safe_migration_preserves_existing_records(tmp_path: Path) -> None:
    """Verify legacy 5-column SQLite tables migrate safely without losing records."""
    legacy_db = tmp_path / "legacy_tasks.db"
    with sqlite3.connect(legacy_db) as conn:
        conn.execute(
            """
            CREATE TABLE tasks (
                task_id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_name TEXT NOT NULL,
                priority TEXT NOT NULL,
                due_date TEXT NOT NULL,
                status TEXT NOT NULL
            );
            """
        )
        conn.execute(
            "INSERT INTO tasks (task_name, priority, due_date, status) VALUES (?, ?, ?, ?);",
            ("Existing Python project", "High", "2026-12-13", "Pending"),
        )
        conn.commit()

    db.init_db(legacy_db)
    tasks = db.get_all_tasks(db_path=legacy_db)
    assert len(tasks) == 1
    assert tasks[0]["task_name"] == "Existing Python project"
    assert tasks[0]["description"] == ""


def test_02_to_08_add_description_view_counts_and_group_by_summary(temp_db: Path) -> None:
    """Verify adding High/Medium/Low tasks with descriptions, counts, and GROUP BY summary."""
    today = date(2026, 12, 12)
    id_high = db.add_task(
        "DBMS Normalization Assignment",
        "High",
        today + timedelta(days=1),
        "Pending",
        db_path=temp_db,
        description="Complete 1NF to BCNF proofs and ER diagram",
    )
    id_med = db.add_task(
        "Implement Plotly charts",
        "Medium",
        today + timedelta(days=3),
        "In Progress",
        db_path=temp_db,
        description="Status donut and priority bar",
    )
    id_low = db.add_task(
        "Update README screenshots",
        "Low",
        today + timedelta(days=5),
        "Completed",
        db_path=temp_db,
    )

    assert (id_high, id_med, id_low) == (1, 2, 3)

    t1 = db.get_task_by_id(id_high, db_path=temp_db)
    assert t1 is not None
    assert t1["description"] == "Complete 1NF to BCNF proofs and ER diagram"

    tasks = db.get_all_tasks(db_path=temp_db)
    assert len(tasks) == 3
    assert db.get_total_tasks_count(db_path=temp_db) == 3
    assert db.get_pending_tasks_count(db_path=temp_db) == 1
    assert db.get_status_summary(db_path=temp_db) == {
        "Pending": 1,
        "In Progress": 1,
        "Completed": 1,
    }
    assert db.get_priority_summary(db_path=temp_db) == {
        "High": 1,
        "Medium": 1,
        "Low": 1,
    }


def test_09_to_11_edit_delete_and_dynamic_metric_updates(temp_db: Path) -> None:
    """Verify editing (including description), deleting, quick completion, and dynamic metrics."""
    today = date(2026, 12, 12)
    tid1 = db.add_task(
        "Draft report", "Medium", today, "Pending", db_path=temp_db, description="Initial outline"
    )
    tid2 = db.add_task(
        "Verify SQLite backup", "High", today - timedelta(days=2), "Pending", db_path=temp_db
    )

    assert db.get_total_tasks_count(db_path=temp_db) == 2
    assert db.get_pending_tasks_count(db_path=temp_db) == 2
    assert db.get_overdue_tasks_count(reference_date=today, db_path=temp_db) == 1

    # Edit task 1 with new description
    assert db.update_task(
        tid1,
        "Finalize academic report",
        "High",
        today + timedelta(days=1),
        "In Progress",
        db_path=temp_db,
        description="Added SQLite schema and Gemini architecture",
    )
    edited = db.get_task_by_id(tid1, db_path=temp_db)
    assert edited is not None
    assert edited["task_name"] == "Finalize academic report"
    assert edited["description"] == "Added SQLite schema and Gemini architecture"
    assert edited["priority"] == "High"
    assert edited["status"] == "In Progress"

    # Quick complete task 2
    assert db.update_task_status(tid2, "Completed", db_path=temp_db)
    assert db.get_overdue_tasks_count(reference_date=today, db_path=temp_db) == 0
    assert db.get_pending_tasks_count(db_path=temp_db) == 0

    # Delete task 1
    assert db.delete_task(tid1, db_path=temp_db)
    assert db.get_task_by_id(tid1, db_path=temp_db) is None
    assert db.get_total_tasks_count(db_path=temp_db) == 1


def test_12_persistence_and_calendar_queries(temp_db: Path) -> None:
    """Verify SQLite persistence across restarts and monthly calendar date queries."""
    db.add_task(
        "Java OOP Lab",
        "High",
        "2026-12-15",
        "Pending",
        db_path=temp_db,
        description="Implement inheritance and interfaces",
    )
    db.add_task("OS Quiz Prep", "Medium", "2026-12-15", "In Progress", db_path=temp_db)
    db.add_task("Next Month Review", "Low", "2027-01-05", "Pending", db_path=temp_db)

    # Simulate restart
    db.init_db(temp_db)
    dec_map = db.get_tasks_for_month(2026, 12, db_path=temp_db)
    assert "2026-12-15" in dec_map
    assert len(dec_map["2026-12-15"]) == 2
    assert "2027-01-05" not in dec_map

    day_tasks = db.get_tasks_by_date("2026-12-15", db_path=temp_db)
    assert [t["priority"] for t in day_tasks] == ["High", "Medium"]

    todays_prios = db.get_todays_priorities(reference_date=date(2026, 12, 15), db_path=temp_db)
    assert len(todays_prios) == 2


def test_validation_and_search_filters(temp_db: Path) -> None:
    """Verify input validation and search (by name or description) + filters."""
    with pytest.raises(ValueError, match="Task name cannot be empty"):
        db.add_task("   ", "High", "2026-12-15", "Pending", db_path=temp_db)

    with pytest.raises(ValueError):
        db.add_task("Valid name", "Urgent", "2026-12-15", "Pending", db_path=temp_db)

    with pytest.raises(ValueError):
        db.add_task("Valid name", "High", "not-a-date", "Pending", db_path=temp_db)

    db.add_task("Alpha setup", "High", "2026-12-14", "Pending", db_path=temp_db, description="SQLite schema")
    db.add_task("Beta UI polish", "Medium", "2026-12-16", "In Progress", db_path=temp_db)
    db.add_task("Gamma SQLite tests", "Low", "2026-12-18", "Completed", db_path=temp_db)

    assert len(db.get_all_tasks(search_query="sqlite", db_path=temp_db)) == 2
    assert len(db.get_all_tasks(priority_filter="High", db_path=temp_db)) == 1
    assert len(db.get_all_tasks(status_filter="In Progress", db_path=temp_db)) == 1


# ---------------------------------------------------------------------------
# Gemini AI Study Assistant Tests
# ---------------------------------------------------------------------------
class _StubModels:
    """Test double matching google.genai.Client.models.generate_content."""

    def __init__(self, handler):
        self._handler = handler
        self.calls: list[dict] = []

    def generate_content(self, *, model, contents, config):
        self.calls.append({"model": model, "contents": contents, "config": config})
        return self._handler(model=model, contents=contents, config=config)


class _StubGenAIClient:
    """Test double matching google.genai.Client."""

    def __init__(self, handler):
        self.models = _StubModels(handler)


def test_gemini_context_and_conversational_followup(temp_db: Path) -> None:
    """Verify Gemini receives live SQLite task context, answers questions, and supports follow-ups."""
    today = date(2026, 12, 12)
    db.add_task(
        "DBMS Assignment",
        "High",
        today + timedelta(days=1),
        "Pending",
        db_path=temp_db,
        description="ER diagram and SQL queries",
    )
    db.add_task(
        "Completed Reading",
        "Low",
        today,
        "Completed",
        db_path=temp_db,
    )
    tasks = db.get_all_tasks(db_path=temp_db)
    metrics = db.get_analytics_metrics(reference_date=today, db_path=temp_db)

    def handler(*, model, contents, config):
        assert model == gemini.DEFAULT_MODEL
        assert "DBMS Assignment" in config.system_instruction
        assert "ER diagram and SQL queries" in config.system_instruction
        last_user_text = contents[-1].parts[0].text
        if "break" in last_user_text.lower():
            return SimpleNamespace(
                text="1. Sketch entities and relationships.\n2. Write normalized tables.\n3. Test SQL queries."
            )
        return SimpleNamespace(
            text="Focus on DBMS Assignment (#1) first because it is High priority and due tomorrow."
        )

    client = _StubGenAIClient(handler)

    # First natural-language question
    res1 = gemini.generate_study_reply(
        "What should I complete first today?",
        tasks,
        metrics,
        chat_history=[],
        reference_date=today,
        client=client,
    )
    assert res1["ok"] is True
    assert "DBMS Assignment" in res1["reply"]

    # Follow-up question with conversation history
    history = [
        {"role": "user", "content": "What should I complete first today?"},
        {"role": "assistant", "content": res1["reply"]},
    ]
    res2 = gemini.generate_study_reply(
        "Break it into smaller steps.",
        tasks,
        metrics,
        chat_history=history,
        reference_date=today,
        client=client,
    )
    assert res2["ok"] is True
    assert "Sketch entities" in res2["reply"]
    # History + new question = 3 Content turns sent to Gemini
    assert len(client.models.calls[1]["contents"]) == 3


def test_gemini_dashboard_recommendations_and_refresh_on_task_change(temp_db: Path) -> None:
    """Verify structured dashboard recommendations, daily plan, and signature refresh on edits."""
    today = date(2026, 12, 12)
    tid = db.add_task("Java Project", "High", today, "Pending", db_path=temp_db)
    tasks_v1 = db.get_all_tasks(db_path=temp_db)
    metrics_v1 = db.get_analytics_metrics(reference_date=today, db_path=temp_db)
    sig_v1 = gemini.compute_context_signature(tasks_v1, reference_date=today)

    client = _StubGenAIClient(
        lambda **kwargs: SimpleNamespace(
            text=json.dumps(
                {
                    "top_task": "Java Project (#1)",
                    "why_recommended": "High priority and due today.",
                    "next_steps": ["Review rubric", "Implement core classes", "Run unit tests"],
                    "daily_study_plan": ["Block 1: Complete Java Project (#1)"],
                }
            )
        )
    )
    rec = gemini.generate_dashboard_recommendations(
        tasks_v1, metrics_v1, reference_date=today, client=client
    )
    assert rec["ok"] is True
    assert rec["top_task"] == "Java Project (#1)"
    assert len(rec["next_steps"]) == 3
    assert len(rec["daily_study_plan"]) == 1

    # Change task status -> signature updates
    db.update_task_status(tid, "Completed", db_path=temp_db)
    tasks_v2 = db.get_all_tasks(db_path=temp_db)
    metrics_v2 = db.get_analytics_metrics(reference_date=today, db_path=temp_db)
    sig_v2 = gemini.compute_context_signature(tasks_v2, reference_date=today)
    assert sig_v1 != sig_v2

    rec_after = gemini.generate_dashboard_recommendations(
        tasks_v2, metrics_v2, reference_date=today, client=client
    )
    assert rec_after["ok"] is True
    assert "completed" in rec_after["top_task"].lower()


def test_gemini_empty_tasks_and_error_fallbacks(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify empty task list handling and missing/invalid/quota/connection error fallbacks."""
    empty_metrics = {
        "total_tasks": 0,
        "pending_tasks": 0,
        "in_progress_tasks": 0,
        "completed_tasks": 0,
        "overdue_tasks": 0,
        "completion_percentage": 0.0,
    }

    # Empty task list dashboard recommendation
    empty_rec = gemini.generate_dashboard_recommendations([], empty_metrics, api_key="")
    assert empty_rec["ok"] is True
    assert "No tasks" in empty_rec["top_task"]

    # Missing API key fallback
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    missing_res = gemini.generate_study_reply("What should I do?", [], empty_metrics, api_key="")
    assert missing_res["ok"] is False
    assert missing_res["error"] == "missing_api_key"

    # Invalid API key error
    invalid_client = _StubGenAIClient(
        lambda **kwargs: (_ for _ in ()).throw(RuntimeError("401 API_KEY_INVALID"))
    )
    invalid_res = gemini.generate_study_reply(
        "Hello", [], empty_metrics, client=invalid_client
    )
    assert invalid_res["ok"] is False
    assert "authentication failed" in invalid_res["reply"].lower()

    # Quota exceeded error
    quota_client = _StubGenAIClient(
        lambda **kwargs: (_ for _ in ()).throw(RuntimeError("429 RESOURCE_EXHAUSTED quota"))
    )
    quota_res = gemini.generate_study_reply(
        "Hello", [], empty_metrics, client=quota_client
    )
    assert quota_res["ok"] is False
    assert "quota" in quota_res["reply"].lower()

    # Connection / service outage error
    conn_client = _StubGenAIClient(
        lambda **kwargs: (_ for _ in ()).throw(ConnectionError("Network timeout 503 unavailable"))
    )
    conn_res = gemini.generate_study_reply(
        "Hello", [], empty_metrics, client=conn_client
    )
    assert conn_res["ok"] is False
    assert "reach the gemini api" in conn_res["reply"].lower()


# ---------------------------------------------------------------------------
# Full Streamlit UI AppTest Integration Suite
# ---------------------------------------------------------------------------
APP_PATH = Path(__file__).resolve().parent.parent / "app.py"


def test_streamlit_ui_all_pages_calendar_and_assistant(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """End-to-end UI verification across Dashboard, Add Task, All Tasks, Calendar, Analytics, and Study Assistant."""
    isolated_db = tmp_path / "ui_tasks.db"
    monkeypatch.setattr(db, "DB_PATH", isolated_db)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    db.init_db(isolated_db)

    at = AppTest.from_file(APP_PATH, default_timeout=20)
    at.run()
    assert not at.exception

    # Navigate to Add Task page
    at.button(key="nav_Add Task").click().run()
    assert not at.exception

    # Submit empty task name -> blocked with error
    at.text_input[0].input("   ")
    at.button(key="FormSubmitter:add_task_form-Add Task").click().run()
    assert not at.exception
    assert len(at.error) == 1
    assert db.get_total_tasks_count(isolated_db) == 0

    # Add High, Medium, Low tasks with descriptions
    for name, desc, prio, status in [
        ("Review Streamlit AppTest", "Run full suite", "High", "Pending"),
        ("Design dark analytics view", "Check circular ring", "Medium", "In Progress"),
        ("Polish README instructions", "Document GEMINI_API_KEY", "Low", "Completed"),
    ]:
        at.text_input[0].input(name)
        at.text_area[0].input(desc)
        at.selectbox[0].select(prio)
        at.selectbox[1].select(status)
        at.button(key="FormSubmitter:add_task_form-Add Task").click().run()
        assert not at.exception
        assert len(at.success) == 1

    assert db.get_total_tasks_count(isolated_db) == 3

    # All Tasks: view details, edit, delete with confirmation
    at.button(key="nav_All Tasks").click().run()
    assert not at.exception

    at.button(key="view_1").click().run()
    assert not at.exception

    at.button(key="edit_1").click().run()
    assert not at.exception
    edit_name_inputs = [ti for ti in at.text_input if ti.value == "Review Streamlit AppTest"]
    assert edit_name_inputs
    edit_name_inputs[0].input("Updated Streamlit AppTest")
    at.button(key="FormSubmitter:edit_form_1-Save Changes").click().run()
    assert not at.exception
    assert db.get_task_by_id(1, isolated_db)["task_name"] == "Updated Streamlit AppTest"

    at.button(key="del_3").click().run()
    assert not at.exception
    at.button(key="confirm_del_3").click().run()
    assert not at.exception
    assert db.get_total_tasks_count(isolated_db) == 2

    # Calendar: navigate prev/next month, jump Today, select today's date, open & edit task
    at.button(key="nav_Calendar").click().run()
    assert not at.exception
    at.button(key="cal_next_month").click().run()
    assert not at.exception
    at.button(key="cal_prev_month").click().run()
    assert not at.exception
    at.button(key="cal_today_btn").click().run()
    assert not at.exception
    today_iso = date.today().isoformat()
    at.button(key=f"cal_day_{today_iso}").click().run()
    assert not at.exception
    at.button(key="cal_edit_1").click().run()
    assert not at.exception
    at.button(key="FormSubmitter:cal_edit_form_1-Save Changes").click().run()
    assert not at.exception

    # Task Analytics: verify dynamic count
    at.button(key="nav_Task Analytics").click().run()
    assert not at.exception
    assert at.metric[0].value == "2"

    # Study Assistant: verify page renders and handles question cleanly
    at.button(key="nav_Study Assistant").click().run()
    assert not at.exception
    at.button(key="suggested_q_0").click().run()
    assert not at.exception
    assert len(at.session_state["assistant_messages"]) == 2

    # Regression check: ensure no rendered HTML block has 4+ leading spaces or blank lines
    for nav_key in [
        "nav_Dashboard",
        "nav_Add Task",
        "nav_All Tasks",
        "nav_Calendar",
        "nav_Task Analytics",
        "nav_Study Assistant",
    ]:
        at.button(key=nav_key).click().run()
        assert not at.exception
        for md in at.markdown:
            for line in md.value.splitlines():
                assert not line.startswith("    "), f"Indented line in {nav_key}: {line!r}"
                assert line.strip() != "", f"Blank line inside HTML block in {nav_key}"

    # Restart simulation
    at_restarted = AppTest.from_file(APP_PATH, default_timeout=20)
    at_restarted.run()
    assert not at_restarted.exception
    assert db.get_total_tasks_count(isolated_db) == 2
