# Academic Project Report: TaskFlow – Personal Task Manager & Gemini AI Study Companion

---

## 1. Title Page Information

- **Project Title:** TaskFlow – Personal Task Manager & AI Study Companion
- **Category:** Full-Stack Productivity Web Application (Python + Streamlit + SQLite + Google Gemini API)
- **Technology Stack:** Python 3.13, Streamlit, SQLite, Google Gen AI SDK (`google-genai`), Plotly, Pandas
- **Database File:** `tasks.db`
- **Date:** December 2026

---

## 2. Problem Statement

Students frequently struggle to organize daily academic tasks, visualize deadlines across the month, and decide which assignment to tackle first. Managing tasks manually or in static lists leads to missed deadlines, unclear prioritization, and reduced productivity.

---

## 3. Objectives

1. Maintain a persistent SQLite database (`tasks.db`) with safe, non-destructive schema migrations.
2. Provide full task management (`task_name`, `description`, `priority`, `due_date`, `status`) with search, filtering, editing, detail inspection, and confirmed deletion.
3. Deliver an interactive Monthly Calendar with priority-colored task indicators and inline editing.
4. Compute live Dashboard and Analytics metrics directly from SQLite (`COUNT(*)`, `GROUP BY`, completion rings, overdue counts).
5. Integrate the official Google Gen AI SDK (`google-genai`) for a grounded **Study Companion** and **Dashboard AI Study Briefing** that analyze real SQLite tasks without inventing data or executing SQL directly.

---

## 4. Proposed System

**TaskFlow** uses a modular three-module Python architecture:
- **Database Layer (`database.py`):** SQLite connection management, automatic initialization and safe column migration (`description`), input validation, parameterized CRUD, calendar queries, and SQL aggregations.
- **AI Integration Layer (`gemini_assistant.py`):** Official `google-genai` client (`gemini-2.5-flash`), `.env` configuration via `python-dotenv`, live SQLite task context serialization, structured JSON dashboard recommendations, conversational follow-up handling, and resilient error fallbacks.
- **Presentation Layer (`app.py`):** Midnight Plum & Deep Violet Streamlit interface with 6 views: `Dashboard`, `Add Task`, `All Tasks`, `Calendar`, `Task Analytics`, and `Study Assistant`.

---

## 5. Features Implemented

### Preserved Core & Calendar Features
1. **Task Management:** Add, view, inspect details, edit, delete (with confirmation), search by name/description, filter by priority/status, and 1-click completion.
2. **Monthly Calendar:** Interactive month navigation (`Prev`, `Today`, `Next`), today highlight, priority-coded indicators (`High`, `Medium`, `Low`), date selection panel, and inline **Open & Edit** connected to SQLite.
3. **Dashboard:** Total/Pending/In Progress/Completed KPI cards, Productivity Overview with circular progress ring, Today's Priorities, Plotly Status Donut & Priority Bar charts, Upcoming Tasks, and Gemini AI Study Briefing.
4. **Task Analytics:** Total tasks, completion percentage, overdue count, due-within-7-days count, circular progress ring, `GROUP BY` status/priority tables, and deadline insights.

### Gemini AI Study Assistant Features
- **Smart Task Prioritisation:** Recommends the top task to complete first based on priority, due date, and overdue status.
- **Task Breakdown:** Divides assignments into practical, actionable steps.
- **Daily Study Plan:** Builds an ordered study plan excluding Completed tasks.
- **Conversational Chat ("Your Study Companion"):** Glowing animated purple orb, chat bubbles, suggested question buttons, session follow-up memory, automatic SQLite context refresh, loading spinner, and friendly error handling.

---

## 6. Software and Hardware Requirements

- **OS:** Windows 10/11, macOS, or Linux
- **Python:** 3.10+ (tested on Python 3.13.12)
- **Packages:** `streamlit`, `plotly`, `pandas`, `google-genai`, `python-dotenv`, `pytest`
- **Database:** Built-in Python `sqlite3`
- **Hardware:** Dual-core CPU, 4 GB+ RAM, 350 MB free disk space

---

## 7. Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| Language | Python | Core backend, AI prompting, and UI logic |
| UI Framework | Streamlit | Multi-page dark SaaS web dashboard |
| Database | SQLite (`tasks.db`) | Persistent local relational storage |
| Generative AI | `google-genai` (`gemini-2.5-flash`) | Grounded prioritisation, breakdowns, study plans & Q&A |
| Charts & Tables | Plotly & Pandas | Interactive dark charts and tabular views |
| Testing | Pytest & Streamlit AppTest | Automated backend, Gemini, and UI testing |

---

## 8. System Architecture

```text
+-------------------------------------------------------------------+
|                    User Browser (localhost:8501)                  |
+-------------------------------------------------------------------+
                                 |
                                 v
+-------------------------------------------------------------------+
|               Streamlit Presentation Layer (app.py)               |
|  Dashboard | Add Task | All Tasks | Calendar | Analytics | AI Chat |
+-------------------------------------------------------------------+
             |                                      |
             v                                      v
+-------------------------------+    +------------------------------+
|  Database Layer (database.py) |    | Gemini Layer                 |
|  - Safe schema migration      |    | (gemini_assistant.py)        |
|  - Parameterized SQL CRUD     |    | - Loads GEMINI_API_KEY (.env)|
|  - Calendar & SQL summaries   |    | - Builds grounded context    |
+-------------------------------+    | - Calls google-genai SDK     |
             |                       +------------------------------+
             v                                      |
+-------------------------------+                   v
|   SQLite Storage (tasks.db)   |    +------------------------------+
+-------------------------------+    |   Google Gemini API Cloud    |
                                     +------------------------------+
```

---

## 9. Database Design and Table Structure

Database file: `tasks.db` (existing records preserved via non-destructive `ALTER TABLE` migration).

Table: `tasks`

| Column Name | Data Type | Constraints | Purpose |
|---|---|---|---|
| `task_id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Unique task identifier |
| `task_name` | `TEXT` | `NOT NULL` | Name/title of the task |
| `description` | `TEXT` | `NOT NULL DEFAULT ''` | Detailed task notes/description |
| `priority` | `TEXT` | `NOT NULL`, `CHECK (priority IN ('High', 'Medium', 'Low'))` | Priority classification |
| `due_date` | `TEXT` | `NOT NULL` | Deadline formatted as `YYYY-MM-DD` |
| `status` | `TEXT` | `NOT NULL`, `CHECK (status IN ('Pending', 'In Progress', 'Completed'))` | Completion status |

---

## 10. Explanation of the Application Workflow

1. **Startup & Safe Migration:** `app.py` invokes `database.init_db()`, creating `tasks.db` if missing and safely adding `description` to any legacy table without affecting stored rows.
2. **Task & Calendar Operations:** Users add tasks with descriptions, inspect/edit/complete/delete them from **All Tasks** or **Calendar**, and view live SQL-computed KPIs and charts.
3. **AI Briefing & Study Companion:** `gemini_assistant.py` serializes live SQLite tasks and summary counts into grounded system instructions for `gemini-2.5-flash`, powering both the Dashboard **Gemini AI Study Briefing** and the conversational **Study Assistant** page. Whenever SQLite tasks change, the context signature invalidates cached AI briefings so recommendations stay synchronized.

---

## 11. Screenshots (Placeholders for Captured Evidence)

1. `screenshots/database_record.png` — `[PLACEHOLDER: Capture tasks.db schema (with description) and preserved task rows]`
2. `screenshots/dashboard.png` — `[PLACEHOLDER: Capture Dashboard with KPIs, Circular Progress, Today's Priorities, Gemini AI Study Briefing, Charts, and Upcoming Tasks]`
3. `screenshots/add_task.png` — `[PLACEHOLDER: Capture Add Task form with Task Description field]`
4. `screenshots/view_tasks.png` — `[PLACEHOLDER: Capture All Tasks and Monthly Calendar views]`
5. `screenshots/analytics.png` — `[PLACEHOLDER: Capture Task Analytics and Study Assistant ("Your Study Companion") views]`

---

## 12. Prompts Used During AI-Assisted Development

Structured prompts guided:
1. Safe non-destructive `ALTER TABLE` migration in `database.py` to add `description` while preserving existing records.
2. Interactive Monthly Calendar implementation with priority indicators, date selection, and inline editing.
3. Official `google-genai` SDK integration (`gemini_assistant.py`) with `.env` key handling, SQLite grounding, and error fallbacks.

---

## 13. Testing and Results

Executed via `.\venv\Scripts\python.exe -m pytest -v`:

| Test Case | Scope Covered | Observed Result |
|---|---|---|
| `test_01_empty_database_initialization_and_schema` | Empty DB init and 6-column schema | Passed |
| `test_01b_safe_migration_preserves_existing_records` | Legacy 5-column DB migration without data loss | Passed |
| `test_02_to_08_add_description_view_counts_and_group_by_summary` | Tasks with descriptions, `COUNT(*)`, `GROUP BY` | Passed |
| `test_09_to_11_edit_delete_and_dynamic_metric_updates` | Edit with description, quick complete, delete, metrics | Passed |
| `test_12_persistence_and_calendar_queries` | Restart persistence, month map, date lookup, today's priorities | Passed |
| `test_validation_and_search_filters` | Validation errors, name/description search, filters | Passed |
| `test_gemini_context_and_conversational_followup` | Live SQLite context, Q&A, breakdown, follow-up history | Passed |
| `test_gemini_dashboard_recommendations_and_refresh_on_task_change` | Dashboard JSON recommendations, daily plan, signature refresh | Passed |
| `test_gemini_empty_tasks_and_error_fallbacks` | Empty task list, missing key, 401/403, 429 quota, 503/network errors | Passed |
| `test_streamlit_ui_all_pages_calendar_and_assistant` | End-to-end Streamlit `AppTest` across all 6 pages + restart | Passed |

All **10/10** automated tests passed (`10 passed in 15.25s`), and live `streamlit run app.py` HTTP health and root checks returned `200`.

---

## 14. Learning Outcomes

- Non-destructive SQLite schema migrations (`PRAGMA table_info` + `ALTER TABLE`).
- Grounding Google Gemini (`google-genai`) responses in real relational database state while enforcing strict read-only AI boundaries.
- Combining interactive calendars, circular SVG progress rings, and dark SaaS aesthetics in Streamlit.

---

## 15. Conclusion

**TaskFlow** successfully preserves all existing task management, analytics, and Midnight Plum visual features while adding a full interactive Monthly Calendar, task descriptions, and a genuinely Gemini-powered **Study Companion** grounded in live SQLite records.

---

## 16. Future Scope

- Multi-user accounts and cloud backup
- Recurring study tasks and calendar `.ics` export
- Pomodoro focus session tracking linked to AI daily study plans
