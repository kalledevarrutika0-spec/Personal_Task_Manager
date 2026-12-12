"""
database.py - SQLite database layer for TaskFlow Personal Task Manager.

Handles automatic schema initialization, safe non-destructive migrations,
input validation, parameterized CRUD operations, calendar date queries,
and dynamic SQL aggregations for metrics and analytics.
"""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).resolve().parent / "tasks.db"

PRIORITIES: tuple[str, ...] = ("High", "Medium", "Low")
STATUSES: tuple[str, ...] = ("Pending", "In Progress", "Completed")


def get_connection(db_path: Path | str | None = None) -> sqlite3.Connection:
    """Create and return an SQLite connection with Row factory enabled."""
    target = Path(db_path) if db_path is not None else Path(DB_PATH)
    conn = sqlite3.connect(str(target), timeout=10.0)
    conn.row_factory = sqlite3.Row
    return conn


def _migrate_schema(conn: sqlite3.Connection) -> None:
    """Safely migrate existing tasks table without deleting or resetting data."""
    columns = {
        row["name"] for row in conn.execute("PRAGMA table_info(tasks);").fetchall()
    }
    if "description" not in columns:
        conn.execute(
            "ALTER TABLE tasks ADD COLUMN description TEXT NOT NULL DEFAULT '';"
        )


def init_db(db_path: Path | str | None = None) -> None:
    """Initialize tasks.db, create tasks table if missing, and run safe migrations."""
    db_file = Path(db_path) if db_path is not None else Path(DB_PATH)
    db_file.parent.mkdir(parents=True, exist_ok=True)
    with get_connection(db_file) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                task_id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                priority TEXT NOT NULL CHECK (priority IN ('High', 'Medium', 'Low')),
                due_date TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN ('Pending', 'In Progress', 'Completed'))
            );
            """
        )
        _migrate_schema(conn)
        conn.commit()


def validate_description(description: str | None = "") -> str:
    """Validate and normalize optional task description text."""
    cleaned = (description or "").strip()
    if len(cleaned) > 1000:
        raise ValueError("Task description must be 1000 characters or fewer.")
    return cleaned


def validate_task_input(
    task_name: str,
    priority: str,
    due_date: date | datetime | str,
    status: str,
) -> tuple[str, str, str, str]:
    """Validate and normalize task fields before writing to SQLite."""
    cleaned_name = (task_name or "").strip()
    if not cleaned_name:
        raise ValueError("Task name cannot be empty.")
    if len(cleaned_name) > 200:
        raise ValueError("Task name must be 200 characters or fewer.")

    if priority not in PRIORITIES:
        raise ValueError(f"Priority must be one of: {', '.join(PRIORITIES)}.")

    if status not in STATUSES:
        raise ValueError(f"Status must be one of: {', '.join(STATUSES)}.")

    if isinstance(due_date, datetime):
        due_date_str = due_date.date().isoformat()
    elif isinstance(due_date, date):
        due_date_str = due_date.isoformat()
    elif isinstance(due_date, str):
        stripped_date = due_date.strip()
        try:
            parsed = date.fromisoformat(stripped_date)
        except ValueError as exc:
            raise ValueError("Due date must be a valid YYYY-MM-DD date.") from exc
        due_date_str = parsed.isoformat()
    else:
        raise ValueError("Invalid due date value.")

    return cleaned_name, priority, due_date_str, status


def add_task(
    task_name: str,
    priority: str,
    due_date: date | datetime | str,
    status: str = "Pending",
    db_path: Path | str | None = None,
    description: str = "",
) -> int:
    """Insert a new task into SQLite and return its generated task_id."""
    init_db(db_path)
    cleaned_name, valid_priority, due_date_str, valid_status = validate_task_input(
        task_name, priority, due_date, status
    )
    cleaned_desc = validate_description(description)
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO tasks (task_name, description, priority, due_date, status)
            VALUES (?, ?, ?, ?, ?);
            """,
            (cleaned_name, cleaned_desc, valid_priority, due_date_str, valid_status),
        )
        conn.commit()
        return int(cursor.lastrowid)


def get_all_tasks(
    search_query: str = "",
    priority_filter: str = "All",
    status_filter: str = "All",
    db_path: Path | str | None = None,
) -> list[dict[str, Any]]:
    """Fetch tasks from SQLite with optional search, priority, and status filters."""
    init_db(db_path)
    query = (
        "SELECT task_id, task_name, description, priority, due_date, status FROM tasks"
    )
    conditions: list[str] = []
    params: list[Any] = []

    cleaned_search = (search_query or "").strip()
    if cleaned_search:
        like_term = f"%{cleaned_search.lower()}%"
        conditions.append("(LOWER(task_name) LIKE ? OR LOWER(description) LIKE ?)")
        params.extend([like_term, like_term])

    if priority_filter and priority_filter != "All":
        conditions.append("priority = ?")
        params.append(priority_filter)

    if status_filter and status_filter != "All":
        conditions.append("status = ?")
        params.append(status_filter)

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    query += """
        ORDER BY
            CASE status WHEN 'Completed' THEN 1 ELSE 0 END ASC,
            due_date ASC,
            CASE priority WHEN 'High' THEN 0 WHEN 'Medium' THEN 1 ELSE 2 END ASC,
            task_id DESC;
    """

    with get_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(row) for row in rows]


def get_task_by_id(
    task_id: int, db_path: Path | str | None = None
) -> dict[str, Any] | None:
    """Retrieve a single task record by task_id, or None if not found."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT task_id, task_name, description, priority, due_date, status
            FROM tasks
            WHERE task_id = ?;
            """,
            (int(task_id),),
        ).fetchone()
    return dict(row) if row is not None else None


def update_task(
    task_id: int,
    task_name: str,
    priority: str,
    due_date: date | datetime | str,
    status: str,
    db_path: Path | str | None = None,
    description: str | None = None,
) -> bool:
    """Update an existing task's details in SQLite. Returns True if a row changed."""
    init_db(db_path)
    cleaned_name, valid_priority, due_date_str, valid_status = validate_task_input(
        task_name, priority, due_date, status
    )
    with get_connection(db_path) as conn:
        if description is None:
            cursor = conn.execute(
                """
                UPDATE tasks
                SET task_name = ?, priority = ?, due_date = ?, status = ?
                WHERE task_id = ?;
                """,
                (cleaned_name, valid_priority, due_date_str, valid_status, int(task_id)),
            )
        else:
            cleaned_desc = validate_description(description)
            cursor = conn.execute(
                """
                UPDATE tasks
                SET task_name = ?, description = ?, priority = ?, due_date = ?, status = ?
                WHERE task_id = ?;
                """,
                (
                    cleaned_name,
                    cleaned_desc,
                    valid_priority,
                    due_date_str,
                    valid_status,
                    int(task_id),
                ),
            )
        conn.commit()
        return cursor.rowcount > 0


def update_task_status(
    task_id: int,
    status: str,
    db_path: Path | str | None = None,
) -> bool:
    """Update only the status column of a task (e.g., quick Mark Completed)."""
    init_db(db_path)
    if status not in STATUSES:
        raise ValueError(f"Status must be one of: {', '.join(STATUSES)}.")
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            "UPDATE tasks SET status = ? WHERE task_id = ?;",
            (status, int(task_id)),
        )
        conn.commit()
        return cursor.rowcount > 0


def delete_task(task_id: int, db_path: Path | str | None = None) -> bool:
    """Delete a task from SQLite by task_id. Returns True if a row was deleted."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        cursor = conn.execute("DELETE FROM tasks WHERE task_id = ?;", (int(task_id),))
        conn.commit()
        return cursor.rowcount > 0


def get_tasks_for_month(
    year: int,
    month: int,
    db_path: Path | str | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Return tasks due in the given (year, month) grouped by ISO date string."""
    init_db(db_path)
    month_prefix = f"{year:04d}-{month:02d}-%"
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT task_id, task_name, description, priority, due_date, status
            FROM tasks
            WHERE due_date LIKE ?
            ORDER BY
                CASE priority WHEN 'High' THEN 0 WHEN 'Medium' THEN 1 ELSE 2 END ASC,
                CASE status WHEN 'Completed' THEN 1 ELSE 0 END ASC,
                task_id ASC;
            """,
            (month_prefix,),
        ).fetchall()

    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        item = dict(row)
        grouped.setdefault(item["due_date"], []).append(item)
    return grouped


def get_tasks_by_date(
    target_date: date | str,
    db_path: Path | str | None = None,
) -> list[dict[str, Any]]:
    """Fetch all tasks scheduled for a specific YYYY-MM-DD date."""
    init_db(db_path)
    date_str = (
        target_date.isoformat()
        if isinstance(target_date, date)
        else date.fromisoformat(str(target_date).strip()).isoformat()
    )
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT task_id, task_name, description, priority, due_date, status
            FROM tasks
            WHERE due_date = ?
            ORDER BY
                CASE status WHEN 'Completed' THEN 1 ELSE 0 END ASC,
                CASE priority WHEN 'High' THEN 0 WHEN 'Medium' THEN 1 ELSE 2 END ASC,
                task_id ASC;
            """,
            (date_str,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_todays_priorities(
    reference_date: date | None = None,
    db_path: Path | str | None = None,
) -> list[dict[str, Any]]:
    """Fetch active tasks due today or overdue, ordered by urgency and priority."""
    init_db(db_path)
    today_str = (reference_date or date.today()).isoformat()
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT task_id, task_name, description, priority, due_date, status
            FROM tasks
            WHERE status != 'Completed' AND due_date <= ?
            ORDER BY
                CASE priority WHEN 'High' THEN 0 WHEN 'Medium' THEN 1 ELSE 2 END ASC,
                due_date ASC,
                task_id ASC;
            """,
            (today_str,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_total_tasks_count(db_path: Path | str | None = None) -> int:
    """Return total number of tasks using SELECT COUNT(*) FROM tasks."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT COUNT(*) AS total FROM tasks;").fetchone()
    return int(row["total"]) if row else 0


def get_pending_tasks_count(db_path: Path | str | None = None) -> int:
    """Return count of tasks whose status is Pending."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS pending_count FROM tasks WHERE status = ?;",
            ("Pending",),
        ).fetchone()
    return int(row["pending_count"]) if row else 0


def get_status_summary(db_path: Path | str | None = None) -> dict[str, int]:
    """Return counts grouped by status using SQL GROUP BY."""
    init_db(db_path)
    summary = {status: 0 for status in STATUSES}
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT status, COUNT(*) AS count FROM tasks GROUP BY status;"
        ).fetchall()
    for row in rows:
        if row["status"] in summary:
            summary[row["status"]] = int(row["count"])
    return summary


def get_priority_summary(db_path: Path | str | None = None) -> dict[str, int]:
    """Return counts grouped by priority using SQL GROUP BY."""
    init_db(db_path)
    summary = {priority: 0 for priority in PRIORITIES}
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT priority, COUNT(*) AS count FROM tasks GROUP BY priority;"
        ).fetchall()
    for row in rows:
        if row["priority"] in summary:
            summary[row["priority"]] = int(row["count"])
    return summary


def get_overdue_tasks_count(
    reference_date: date | None = None,
    db_path: Path | str | None = None,
) -> int:
    """Count non-completed tasks whose due_date is strictly before today."""
    init_db(db_path)
    today_str = (reference_date or date.today()).isoformat()
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT COUNT(*) AS overdue_count
            FROM tasks
            WHERE status != 'Completed' AND due_date < ?;
            """,
            (today_str,),
        ).fetchone()
    return int(row["overdue_count"]) if row else 0


def get_upcoming_tasks(
    days_ahead: int = 7,
    reference_date: date | None = None,
    db_path: Path | str | None = None,
) -> list[dict[str, Any]]:
    """
    Fetch active (non-completed) tasks ordered by due_date and annotate deadline urgency.

    Urgency states: 'Overdue', 'Due Today', 'Due Soon', or 'Upcoming'.
    """
    init_db(db_path)
    today = reference_date or date.today()
    soon_cutoff = today + timedelta(days=days_ahead)

    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT task_id, task_name, description, priority, due_date, status
            FROM tasks
            WHERE status != 'Completed'
            ORDER BY due_date ASC,
                     CASE priority WHEN 'High' THEN 0 WHEN 'Medium' THEN 1 ELSE 2 END ASC,
                     task_id ASC;
            """
        ).fetchall()

    results: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        due = date.fromisoformat(item["due_date"])
        delta_days = (due - today).days
        if due < today:
            urgency = "Overdue"
        elif due == today:
            urgency = "Due Today"
        elif due <= soon_cutoff:
            urgency = "Due Soon"
        else:
            urgency = "Upcoming"
        item["urgency"] = urgency
        item["days_remaining"] = delta_days
        results.append(item)
    return results


def get_analytics_metrics(
    reference_date: date | None = None,
    db_path: Path | str | None = None,
) -> dict[str, Any]:
    """Compute full live analytics summary directly from SQLite."""
    total = get_total_tasks_count(db_path)
    pending = get_pending_tasks_count(db_path)
    status_summary = get_status_summary(db_path)
    priority_summary = get_priority_summary(db_path)
    overdue_count = get_overdue_tasks_count(reference_date=reference_date, db_path=db_path)
    upcoming = get_upcoming_tasks(days_ahead=7, reference_date=reference_date, db_path=db_path)

    completed_count = status_summary.get("Completed", 0)
    in_progress_count = status_summary.get("In Progress", 0)
    completion_pct = round((completed_count / total) * 100, 1) if total > 0 else 0.0

    due_soon_count = sum(
        1 for item in upcoming if item["urgency"] in ("Due Today", "Due Soon")
    )

    return {
        "total_tasks": total,
        "pending_tasks": pending,
        "in_progress_tasks": in_progress_count,
        "completed_tasks": completed_count,
        "status_summary": status_summary,
        "priority_summary": priority_summary,
        "completion_percentage": completion_pct,
        "overdue_tasks": overdue_count,
        "due_soon_tasks": due_soon_count,
        "upcoming_list": upcoming,
    }
