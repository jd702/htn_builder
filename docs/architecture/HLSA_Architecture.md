# HLSA Architecture Document — HTN Builder

## 1) Purpose
This document defines the High-Level System Architecture (HLSA) for the HTN Builder project, including deployment, runtime flow, data model boundaries, and developer operations.

---

## 2) System Summary
HTN Builder is a local web application that lets users:
- Author HTN plans in a browser UI
- Validate and save plans to an HTN text file
- Load plans from parser output
- Download generated HTN text directly
- Export planner-oriented JSON structures (ALMA-style)

Core stack:
- Backend: Python + Flask (`app.py`)
- Parser/KB: `Agent.py`
- Frontend: HTML/CSS/JS (`templates/index.html`, `static/script.js`, `static/style.css`)
- Persistence: Local HTN file (`tasks_test4.txt`)

---

## 3) High-Level Components
1. **Web UI Layer**
   - Renders plan editing interface
   - Collects user form data into JSON payload
   - Calls backend APIs via `fetch`

2. **API Layer (Flask)**
   - Serves UI and REST endpoints
   - Validates payload shape and required fields
   - Serializes payload -> HTN text format
   - Delegates parsing to Agent

3. **HTN Parser / Knowledge Base Layer (`Agent`)**
   - Parses HTN text blocks: mission, tasks, subtasks, correctives
   - Builds indexed knowledge structures:
     - `tasks_by_name`, `subtasks_by_name`
     - `correctives_by_parent`, `subtasks_by_parent`
     - pre/post/action/expectation maps

4. **File Storage Layer**
   - Stores HTN text file
   - Source of truth for saved mission data

---

## 4) Runtime Flow (How It Works)
### A) Load HTN
1. UI calls `GET /api/htn`
2. Flask loads `Agent(path=HTN_PATH)`
3. Agent parses HTN file into internal knowledge structures
4. Flask transforms parser output into UI JSON shape
5. UI hydrates form blocks (tasks/subtasks/correctives)

### B) Save HTN
1. UI collects payload from form
2. UI calls `POST /api/save`
3. Flask validates payload (`validate_payload`)
4. Flask serializes payload into HTN text and writes file
5. Flask reloads with Agent to verify parseability
6. Parsed JSON response returned to UI

### C) Download HTN
1. UI collects payload
2. UI calls `POST /api/download_htn`
3. Flask validates + serializes payload
4. Returns downloadable text response with attachment header

### D) Export ALMA
1. UI/client calls `GET /api/export_alma`
2. Flask returns parser maps for reasoning/planning integrations

---

## 5) API Surface
- `GET /` : Serve main UI
- `GET /api/htn` : Return parsed HTN as UI JSON
- `POST /api/save` : Validate + persist HTN text
- `POST /api/download_htn` : Validate + return HTN file as download
- `GET /api/export_alma` : Export parser structures for external logic systems

---

## 6) Data Contract (UI Payload)
Top-level payload:
- `mission: string`
- `general_actions: string[]`
- `general_act_preconditions: string[]`
- `tasks: Task[]`

Task fields:
- `name`, `params`, `task_pre`, `task_post`, `actions`, `act_pre`, `expectations`
- `correctives: Corrective[]`
- `subtasks: Subtask[]`

Corrective (UI shape):
- `name`, `trigger`, `action`

Corrective (Agent shape):
- `header_raw`, `task_pre`, `task_post`, `actions`

Subtask fields:
- `name`, `params`, `sub_pre`, `sub_post`, `actions`, `expectations`
- `correctives: Corrective[]`

---

## 7) Installation and Run Directions
## Prerequisites
- macOS/Linux shell
- Python 3.10+ (3.11 recommended)

## Setup
```bash
cd htn_builder
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install flask
```

## Run
```bash
python app.py
```

Open in browser:
- `http://127.0.0.1:5001`

## Typical usage
1. Click **Load Search Template** (optional starter)
2. Edit tasks/subtasks/correctives
3. Click **Export HTN (visual)** to preview structure
4. Click **Save HTN** to persist
5. Click **Download HTN** for local file output

---

## 8) Deployment Model
Current deployment is single-process local development:
- Flask app + parser in same runtime
- File-based persistence on local disk
- No external DB, queue, or auth service

Production hardening suggestions:
- Add WSGI server (e.g., gunicorn)
- Add authentication/authorization
- Add schema versioning + migration path for payloads
- Add API tests for save/download/export endpoints

---

## 9) Architecture Notes
- Parser supports top-level comma parsing for expressions containing nested parentheses.
- Correctives are indexed by parent and by expectation type.
- Save and Download share central serializer logic to keep HTN output consistent.
- UI supports collapsible subtask blocks for readability at scale.
