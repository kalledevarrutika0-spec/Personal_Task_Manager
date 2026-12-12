# TaskFlow – Personal Task Manager & Gemini AI Study Companion

A dark-themed personal productivity and study suite built with **Python**, **Streamlit**, **SQLite**, and the **Google Gemini API (`google-genai`)**.

---

## 1. Problem Statement

Students and professionals often struggle to organize daily tasks, track approaching deadlines across a month, and prioritize competing assignments. Scattered notes and static checklists lead to missed deadlines, unclear priorities, and reduced productivity.

## 2. Proposed Solution

**TaskFlow** combines a persistent SQLite task manager (`tasks.db`), an interactive Monthly Calendar, live Analytics, and a **Gemini-powered AI Study Companion** inside a Midnight Plum & Deep Violet Streamlit dashboard. All tasks, descriptions, priorities, statuses, and deadlines remain safely stored in SQLite while Gemini provides grounded recommendations, task breakdowns, daily study plans, and conversational Q&A.

---

## 3. Features Implemented

### Core Task Management
- **Add Task:** Task Name, Task Description, Priority (`High`, `Medium`, `Low`), Due Date picker, and Status (`Pending`, `In Progress`, `Completed`) with validation.
- **All Tasks View:** Search by name or description, filter by priority and status, inspect full task details, 1-click completion/reopen, inline editing, and two-step delete confirmation.
- **Safe Schema Migration:** Automatically migrates existing `tasks.db` tables (adding `description` if absent) without deleting or resetting existing records.

### Monthly Calendar
- Interactive monthly grid with **Previous / Next Month** and **Today** navigation.
- Distinct **priority-colored indicators** (`High`, `Medium`, `Low`) on dates containing tasks.
- Highlighted today cell and selected date panel showing task name, description, priority, status, due date, and **Open & Edit** directly from the calendar.

### Dashboard & Analytics
- Live SQLite metrics (`Total Tasks`, `Pending Tasks`, `In Progress`, `Completed Tasks`, `Overdue Tasks`, `Completion Percentage`).
- **Productivity Overview** with circular progress indicator, **Today's Priorities**, **Upcoming Tasks**, and dark-themed Plotly **Status Donut** and **Priority Bar** charts.
- **Task Analytics** page with completion ring, `GROUP BY` status/priority breakdown tables, and overdue/upcoming insights.

### Gemini-Powered AI Study Assistant & Dashboard Briefing
- Uses the official **Google Gen AI Python SDK** (`google-genai`) and `gemini-2.5-flash`.
- **Dashboard AI Study Briefing:** Top recommended task, reasoning, suggested next steps, daily study plan (excluding completed tasks), and quick launch button to the full Study Assistant.
- **Dedicated Study Assistant Page ("Your Study Companion"):** Glowing animated purple orb, chat bubbles, suggested question buttons, follow-up conversation memory, live SQLite context refresh after edits/deletes, loading spinner, clear chat option, and graceful error fallbacks.

---

## 4. Technologies Used

| Component | Technology |
|---|---|
| Programming Language | Python 3.13 |
| Frontend / UI | Streamlit |
| Database | SQLite (`tasks.db`) |
| AI SDK & Model | `google-genai` (`gemini-2.5-flash`) |
| Environment Config | `python-dotenv` (`.env`) |
| Data Visualization | Plotly & Pandas |
| Automated Testing | Pytest & Streamlit AppTest |

---

## 5. Database Design

SQLite database file: `tasks.db` (auto-created and safely migrated on startup).

Table: `tasks`

| Column | Data Type | Constraints | Description |
|---|---|---|---|
| `task_id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Unique auto-incremented task identifier |
| `task_name` | `TEXT` | `NOT NULL` | Title of the task |
| `description` | `TEXT` | `NOT NULL DEFAULT ''` | Detailed notes or assignment description |
| `priority` | `TEXT` | `NOT NULL`, `CHECK (priority IN ('High', 'Medium', 'Low'))` | Priority level |
| `due_date` | `TEXT` | `NOT NULL` | Task deadline (`YYYY-MM-DD`) |
| `status` | `TEXT` | `NOT NULL`, `CHECK (status IN ('Pending', 'In Progress', 'Completed'))` | Workflow status |

All database changes happen strictly through parameterized SQL queries in `database.py`. Gemini never executes SQL directly.

---

## 6. Project Folder Structure

```text
Personal_Task_Manager/
│
├── .streamlit/
│   └── config.toml          # Streamlit dark theme configuration
├── tests/
│   └── test_taskflow.py     # Existing feature, migration, calendar, UI & Gemini tests
├── screenshots/             # Captured UI & DB evidence
│
├── app.py                   # Main Streamlit UI (Dashboard, Tasks, Calendar, Analytics, AI)
├── database.py              # SQLite connection, safe migration, CRUD & calendar queries
├── gemini_assistant.py      # Official Google Gen AI SDK integration & grounded prompts
├── tasks.db                 # SQLite database (auto-created/migrated on startup)
├── requirements.txt         # Python dependencies
├── .env.example             # Template for GEMINI_API_KEY
├── .gitignore               # Ignores venv/, .env, cache files
├── README.md                # Setup, API key configuration & usage instructions
├── PROJECT_REPORT.md        # Academic project report
└── venv/                    # Local virtual environment (not committed)
```

---

## 7. Installation & Gemini API Configuration

### Step 1: Create & Activate Virtual Environment

```bash
python -m venv venv
```

**Windows (PowerShell / Command Prompt):**

```bash
venv\Scripts\activate
```

**macOS / Linux:**

```bash
source venv/bin/activate
```

### Step 2: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 3: Configure Your Gemini API Key (`.env`)

1. Obtain a Gemini API key from Google AI Studio.
2. Copy `.env.example` to `.env` in the project root (`Personal_Task_Manager/.env`).
3. Set your key inside `.env`:

```env
GEMINI_API_KEY=your_actual_gemini_api_key_here
```

- Never commit `.env` or hardcode your API key in source files (`.env` is already listed in `.gitignore`).
- If `GEMINI_API_KEY` is missing, invalid, rate-limited, or offline, TaskFlow displays a friendly fallback message while keeping all task management, calendar, and analytics features fully usable.

### Step 4: Launch TaskFlow

```bash
streamlit run app.py
```

Open `http://localhost:8501` in your browser.

### Step 5: Run Automated Tests

```bash
pytest -v
```

---

## 8. Screenshots

Capture screenshots from the running application and save them into `screenshots/`:
- `screenshots/database_record.png`
- `screenshots/dashboard.png`
- `screenshots/add_task.png`
- `screenshots/view_tasks.png`
- `screenshots/analytics.png`

---

## 9. Future Enhancements

- Recurring study tasks and `.ics` calendar export
- Multi-user authentication and cloud sync
- Pomodoro focus timer integrated with Study Assistant plans
