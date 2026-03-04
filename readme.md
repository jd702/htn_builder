
# HTN Builder & Parser (Flask + Agent)

## Overview
This project provides a web-based Hierarchical Task Network (HTN) Builder with a
Python backend that parses HTN specifications into structured data usable by
autonomous reasoning systems (e.g., planners, ALMA / Active Logic).

The system includes:
- A Flask-based UI for creating HTN missions
- A strict text-based HTN format
- A Python Agent parser that builds a knowledge base
- REST APIs to export parsed HTN data

---

## File Structure

HTN_BUILDER/
├── app.py                  # Flask backend + APIs
├── Agent.py                # HTN parser / knowledge base
├── tasks_test3.txt         # HTN input file
│
├── templates/
│   └── index.html          # HTN Builder UI
│
├── static/
│   ├── styles.css          # UI styling
│   └── script.js           # HTN builder logic
│
└── README.md               # This file

---

## HTN Language Summary

Mission:
Mission: Search_for_object(2)

General Actions:
general actions: [move(forward), move(left), move(right), move(backward)]
general_act_preconditions: [not doing(Action), have task(Task), not(waiting)]

Task:
task: reach_the_waypoint_alone (distance = 19, deadline = 25)
task_preconditions: robot_ready, waypoint_known
task_postconditions: [distance < .3, reached(waypoint)]
expectations: Progress, Alignment

Corrective Task:
corrective task: [Progress: Speedup]
parent: reach_the_waypoint_alone
task_preconditions: robot_ready, waypoint_known, Time = Deadline / 2
task_postconditions: [vel < vel_needed]
action: handle_speedup()

Subtask:
subtask: reach_the_waypoint_alone_2 (distance = 19, deadline = 25)
parent: find_the_object
subtask_preconditions: robot_ready, waypoint_known
subtask_postconditions: [distance < .3, reached(waypoint)]
expectations: Progress, Alignment

---

## Flask Backend (app.py)

Endpoints:

GET /
Serves the HTN Builder UI.

GET /api/htn
Returns parsed HTN as JSON.

POST /api/save
Validates and saves HTN to disk.

GET /api/export_alma
Exports all HTN knowledge-base data for use in code.

---

## Agent Parser (Agent.py)

The Agent class parses HTN text and exposes:

- tasks_by_name
- subtasks_by_parent
- correctives_by_parent
- task_pre_by_name
- task_post_by_name
- actions_by_parent
- action_prototypes_by_parent
- expect_by_name

These structures are intended for planning, execution, and reasoning systems.

---

## Running the Project

1) Create + activate the virtual environment (first time only)

cd htn_builder
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install flask

2) Start Flask

Option A (recommended): use a different port if 5000 is busy
Edit the bottom of app.py to:

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=True)

3. Start Flask:
   python app.py

4. Open browser:
   http://127.0.0.1:5001

5. Build or edit HTN using the UI.

6. Export structured data via:
   GET /api/export_alma

---

## Design Philosophy

- Clear separation between UI, parsing, and runtime logic
- Human-readable HTN format
- Corrective tasks modeled explicitly
- Support for function-style actions
- Robust parsing of predicates and parameters

---

## Summary
This project enables structured HTN design, validation, and export for autonomous
agent reasoning pipelines.
