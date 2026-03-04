#!/usr/bin/env python3
"""
HTN Builder Flask Application
Web UI for creating and editing Hierarchical Task Network (HTN) files.
"""
import os
from flask import Flask, Response, jsonify, render_template, request
from Agent import Agent

# Configuration
APP_ROOT = os.path.dirname(os.path.abspath(__file__))
HTN_PATH = os.path.join(APP_ROOT, "tasks_test4.txt")

app = Flask(__name__)

# ------------------------
# Helpers
# ------------------------

def load_agent(path=HTN_PATH):
    """Load an Agent instance from an HTN file."""
    return Agent(path=path)

def agent_to_ui_json(agent: Agent) -> dict:
    """
    Convert Agent knowledge base → UI JSON format (FULL).
    - Includes full task objects (pre/post/actions/expectations/act_pre)
    - Includes full corrective objects for each task and subtask
    - Includes full subtask objects nested under each parent task
    - Also returns a flat list of all subtasks (subtask_objs) for convenience
    """

    def _safe_list(v):
        if v is None:
            return []
        if isinstance(v, list):
            return v
        if isinstance(v, str):
            return [x.strip() for x in v.split(",") if x.strip()]
        return [v]

    # Build full subtask objects (by name)
    subtask_objs = []
    for sname in agent.subtask_order:
        s = agent.subtasks_by_name.get(sname)
        if not s:
            continue

        subtask_objs.append({
            "name": sname,
            "params": s.get("params", {}),
            "parent": s.get("parent"),
            "sub_pre": _safe_list(s.get("sub_pre", [])),
            "sub_post": _safe_list(s.get("sub_post", [])),
            "actions": _safe_list(s.get("actions", [])),
            "expectations": _safe_list(s.get("expectations", [])),
            # Correctives whose parent is this subtask name
            "correctives": agent.correctives_by_parent.get(sname, []),
        })

    # Index subtask objects by parent so each task can include full subtask dicts
    subtasks_by_parent_full: dict[str, list[dict]] = {}
    for sobj in subtask_objs:
        parent = sobj.get("parent")
        if parent:
            subtasks_by_parent_full.setdefault(parent, []).append(sobj)

    # Build full task objects (by file order)
    tasks = []
    for name in agent.task_order:
        t = agent.tasks_by_name.get(name)
        if not t:
            continue

        tasks.append({
            "name": name,
            "params": t.get("params", {}),
            "task_pre": _safe_list(t.get("task_pre", [])),
            "task_post": _safe_list(t.get("task_post", [])),
            "actions": _safe_list(t.get("actions", [])),
            "act_pre": _safe_list(t.get("act_pre", [])),
            "expectations": _safe_list(t.get("expectations", [])),
            # Correctives whose parent is this task name
            "correctives": agent.correctives_by_parent.get(name, []),
            # Full subtask dicts (not just names)
            "subtasks": subtasks_by_parent_full.get(name, []),
        })

    return {
        "source_path": agent.path,
        "mission": agent.mission,
        "general_actions": agent.general_actions,
        "general_act_preconditions": agent.general_act_preconditions,
        "variables": agent.variables,
        "tasks": tasks,
        # Flat list of all subtasks (optional convenience for UI/debug)
        "subtasks": subtask_objs,
    }


def validate_payload(payload: dict) -> list[str]:
    """Validate HTN payload. Returns list of error messages (empty if valid)."""
    errs: list[str] = []

    # Mission required
    mission = str(payload.get("mission", "")).strip()
    if not mission:
        errs.append("mission is required")

    # Tasks required
    tasks = payload.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        errs.append("tasks must be a non-empty list")
        return errs

    # Helper for type checking lists
    def _require_list(obj, path, key):
        if key in obj and obj[key] is not None and not isinstance(obj[key], list):
            errs.append(f"{path}.{key} must be a list")

    # Duplicate task names + required fields
    seen_tasks = set()
    for i, t in enumerate(tasks):
        path = f"tasks[{i}]"

        if not isinstance(t, dict):
            errs.append(f"{path} must be an object")
            continue

        name = str(t.get("name", "")).strip()
        if not name:
            errs.append(f"{path}.name is required")
        elif name in seen_tasks:
            errs.append(f"duplicate task name: {name}")
        seen_tasks.add(name)

        # Task list-type fields (backend expects lists)
        for key in ["task_pre", "task_post", "actions", "act_pre", "expectations"]:
            _require_list(t, path, key)

        # Correctives validation (UI-shape OR Agent-shape)
        correctives = t.get("correctives", [])
        if correctives is not None and not isinstance(correctives, list):
            errs.append(f"{path}.correctives must be a list")
        else:
            for j, c in enumerate(correctives or []):
                cpath = f"{path}.correctives[{j}]"
                if not isinstance(c, dict):
                    errs.append(f"{cpath} must be an object")
                    continue

                # Accept either UI keys or Agent keys
                name_ok = bool(str(c.get("name", "")).strip() or str(c.get("header_raw", "")).strip())
                trig_ok = bool(str(c.get("trigger", "")).strip() or (isinstance(c.get("task_pre"), list) and c.get("task_pre")))
                act_ok  = bool(str(c.get("action", "")).strip() or (isinstance(c.get("actions"), list) and c.get("actions")))

                if not name_ok:
                    errs.append(f"{cpath}.name is required (or header_raw)")
                if not trig_ok:
                    errs.append(f"{cpath}.trigger is required (or task_pre list)")
                if not act_ok:
                    errs.append(f"{cpath}.action is required (or actions list)")

        # Subtasks validation (full objects from new UI)
        subtasks = t.get("subtasks", [])
        if subtasks is not None and not isinstance(subtasks, list):
            errs.append(f"{path}.subtasks must be a list")
        else:
            seen_subtasks_local = set()
            for k, s in enumerate(subtasks or []):
                spath = f"{path}.subtasks[{k}]"
                if not isinstance(s, dict):
                    errs.append(f"{spath} must be an object")
                    continue

                sname = str(s.get("name", "")).strip()
                if not sname:
                    errs.append(f"{spath}.name is required")
                elif sname in seen_subtasks_local:
                    errs.append(f"{path} has duplicate subtask name: {sname}")
                seen_subtasks_local.add(sname)

                # subtask list-type fields
                for key in ["sub_pre", "sub_post", "actions", "expectations"]:
                    _require_list(s, spath, key)

                # subtask correctives
                scorr = s.get("correctives", [])
                if scorr is not None and not isinstance(scorr, list):
                    errs.append(f"{spath}.correctives must be a list")
                else:
                    for j, c in enumerate(scorr or []):
                        cpath = f"{spath}.correctives[{j}]"
                        if not isinstance(c, dict):
                            errs.append(f"{cpath} must be an object")
                            continue

                        name_ok = bool(str(c.get("name", "")).strip() or str(c.get("header_raw", "")).strip())
                        trig_ok = bool(str(c.get("trigger", "")).strip() or (isinstance(c.get("task_pre"), list) and c.get("task_pre")))
                        act_ok  = bool(str(c.get("action", "")).strip() or (isinstance(c.get("actions"), list) and c.get("actions")))

                        if not name_ok:
                            errs.append(f"{cpath}.name is required (or header_raw)")
                        if not trig_ok:
                            errs.append(f"{cpath}.trigger is required (or task_pre list)")
                        if not act_ok:
                            errs.append(f"{cpath}.action is required (or actions list)")

    return errs

# def agent_to_ui_json(agent: Agent) -> dict:
#     """
#     Convert Agent knowledge base → UI JSON format.
#     Uses task names instead of labels for identification.
#     """
#     tasks = []

#     # Iterate through tasks in order and convert each to UI format
#     for name in agent.task_order:
#         t = agent.tasks_by_name.get(name)
#         if not t:
#             continue

#         # Build task object with all relevant fields
#         tasks.append({
#             "name": name,
#             "params": t.get("params", {}),
#             "task_pre": t.get("task_pre", []),
#             "task_post": t.get("task_post", []),
#             "actions": t.get("actions", []),
#             "act_pre": t.get("act_pre", []),
#             "expectations": t.get("expectations", []),
#             "correctives": agent.correctives_by_parent.get(name, []),
#             "subtasks": agent.subtasks_by_parent.get(name, []),
#         })

#     # Return complete HTN data structure
#     return {
#         "source_path": agent.path,
#         "mission": agent.mission,
#         "general_actions": agent.general_actions,
#         "general_act_preconditions": agent.general_act_preconditions,
#         "variables": agent.variables,
#         "tasks": tasks,
#         "subtasks": subtask_objs,

#     }

# def validate_payload(payload: dict) -> list[str]:
#     """Validate HTN payload. Returns list of error messages (empty if valid)."""
#     errs = []

#     # Mission is required
#     if not payload.get("mission"):
#         errs.append("mission is required")

#     # Validate tasks list exists and is non-empty
#     tasks = payload.get("tasks")
#     if not isinstance(tasks, list) or not tasks:
#         errs.append("tasks must be a non-empty list")
#         return errs

#     # Check for duplicate task names and validate each task
#     seen = set()
#     for i, t in enumerate(tasks):
#         name = str(t.get("name", "")).strip()
#         if not name:
#             errs.append(f"tasks[{i}].name is required")
#         elif name in seen:
#             errs.append(f"duplicate task name: {name}")
#         seen.add(name)

#     return errs

# def split_csv(s: str) -> list[str]:
#     if not s:
#         return []
#     return [x.strip() for x in s.split(",") if x.strip()]

# def normalize_corrective(c: dict) -> dict:
#     """
#     UI sends: {name, trigger, action}
#     Agent expects: {header_raw, task_pre, task_post, actions}
#     """
#     header = (c.get("name") or c.get("header_raw") or "").strip()
#     trigger = (c.get("trigger") or "").strip()
#     action = (c.get("action") or "").strip()

#     out = {"header_raw": header, "task_pre": [], "task_post": [], "actions": []}

#     if trigger:
#         out["task_pre"] = split_csv(trigger)

#     if action:
#         out["actions"] = split_csv(action)

#     # task_post is optional (you can add later)
#     return out

def _as_list(v):
    if v is None:
        return []
    if isinstance(v, list):
        return [str(x).strip() for x in v if str(x).strip()]
    if isinstance(v, str):
        return [x.strip() for x in v.split(",") if x.strip()]
    return [str(v).strip()]

def normalize_corrective(c: dict) -> dict:
    """
    Accept both UI shape and Agent shape.
    UI:   {name, trigger, action}
    Agent: {header_raw, task_pre, task_post, actions}
    """
    if "header_raw" in c:
        return c  # already Agent-shaped

    header = str(c.get("name", "")).strip()
    trigger = str(c.get("trigger", "")).strip()
    action = str(c.get("action", "")).strip()

    return {
        "header_raw": header,
        "task_pre": _as_list(trigger),
        "task_post": _as_list(c.get("task_post")),
        "actions": _as_list(action),
    }

def payload_to_htn_text(payload: dict) -> str:
    """Serialize HTN payload to HTN file text."""
    lines = []

    lines.append(f"Mission: {payload['mission']}")
    lines.append("")

    ga = payload.get("general_actions", [])
    gp = payload.get("general_act_preconditions", [])

    if ga:
        lines.append(f"general actions: [{', '.join(ga)}]")
    if gp:
        lines.append(f"general_act_preconditions: [{', '.join(gp)}]")
    lines.append("")

    for t in payload["tasks"]:
        name = t["name"]
        params = t.get("params", {}) or {}
        inside = ", ".join(f"{k} = {v}" for k, v in params.items())
        lines.append(f"task: {name} ({inside})" if inside else f"task: {name}")

        if t.get("task_pre"):
            lines.append(f"task_preconditions: {', '.join(_as_list(t['task_pre']))}")
        if t.get("task_post"):
            lines.append(f"task_postconditions: [{', '.join(_as_list(t['task_post']))}]")
        if t.get("actions"):
            lines.append(f"action: {', '.join(_as_list(t['actions']))}")
        if t.get("act_pre"):
            lines.append(f"act_preconditions: {', '.join(_as_list(t['act_pre']))}")
        if t.get("expectations"):
            lines.append(f"expectations: {', '.join(_as_list(t['expectations']))}")
        lines.append("")

        for c in t.get("correctives", []):
            c = normalize_corrective(c)
            lines.append(f"corrective task: {c['header_raw']}")
            lines.append(f"parent: {name}")
            if c.get("task_pre"):
                lines.append(f"task_preconditions: {', '.join(_as_list(c['task_pre']))}")
            if c.get("task_post"):
                lines.append(f"task_postconditions: [{', '.join(_as_list(c['task_post']))}]")
            if c.get("actions"):
                lines.append(f"action: {', '.join(_as_list(c['actions']))}")
            lines.append("")

        for s in t.get("subtasks", []):
            sname = s.get("name", "").strip()
            if not sname:
                continue

            sparams = s.get("params", {}) or {}
            sinside = ", ".join(f"{k} = {v}" for k, v in sparams.items())
            lines.append(f"subtask: {sname} ({sinside})" if sinside else f"subtask: {sname}")
            lines.append(f"parent: {name}")

            if s.get("sub_pre"):
                lines.append(f"subtask_preconditions: {', '.join(_as_list(s['sub_pre']))}")
            if s.get("sub_post"):
                lines.append(f"subtask_postconditions: [{', '.join(_as_list(s['sub_post']))}]")
            if s.get("actions"):
                lines.append(f"action: {', '.join(_as_list(s['actions']))}")
            if s.get("expectations"):
                lines.append(f"expectations: {', '.join(_as_list(s['expectations']))}")
            lines.append("")

            for sc in s.get("correctives", []):
                sc = normalize_corrective(sc)
                lines.append(f"corrective task: {sc['header_raw']}")
                lines.append(f"parent: {sname}")
                if sc.get("task_pre"):
                    lines.append(f"task_preconditions: {', '.join(_as_list(sc['task_pre']))}")
                if sc.get("task_post"):
                    lines.append(f"task_postconditions: [{', '.join(_as_list(sc['task_post']))}]")
                if sc.get("actions"):
                    lines.append(f"action: {', '.join(_as_list(sc['actions']))}")
                lines.append("")

    return "\n".join(lines).rstrip() + "\n"

def write_htn(payload: dict, path: str):
    htn_text = payload_to_htn_text(payload)
    with open(path, "w", encoding="utf-8") as f:
        f.write(htn_text)

# def write_htn(payload: dict, path: str):
#     """Serialize HTN data to a file in HTN format."""
#     lines = []

#     # Write mission header
#     lines.append(f"Mission: {payload['mission']}")
#     lines.append("")

#     # Write global action definitions if present
#     if payload.get("general_actions"):
#         lines.append(f"general actions: [{', '.join(payload['general_actions'])}]")

#     # Write global action preconditions if present
#     if payload.get("general_act_preconditions"):
#         lines.append(
#             f"general_act_preconditions: "
#             f"[{', '.join(payload['general_act_preconditions'])}]"
#         )

#     lines.append("")

#     # Write each task and its correctives
#     for t in payload["tasks"]:
#         # Format task parameters
#         params = t.get("params", {})
#         inside = ", ".join(f"{k} = {v}" for k, v in params.items())

#         lines.append(f"task: {t['name']} ({inside})" if inside else f"task: {t['name']}")

#         # Write task-level preconditions
#         if t.get("task_pre"):
#             lines.append(f"task_preconditions: {', '.join(t['task_pre'])}")

#         # Write task-level postconditions
#         if t.get("task_post"):
#             lines.append(f"task_postconditions: [{', '.join(t['task_post'])}]")

#         # Write action definitions
#         if t.get("actions"):
#             lines.append(f"action: {', '.join(t['actions'])}")

#         # Write action preconditions
#         if t.get("act_pre"):
#             lines.append(f"act_preconditions: {', '.join(t['act_pre'])}")

#         # Write expected outcomes
#         if t.get("expectations"):
#             lines.append(f"expectations: {', '.join(t['expectations'])}")

#         lines.append("")

#         # Write corrective tasks (recovery handlers) for this task
#         for c in t.get("correctives", []):
#             lines.append(f"corrective task: {c['header_raw']}")
#             lines.append(f"parent: {t['name']}")

#             if c.get("task_pre"):
#                 lines.append(f"task_preconditions: {', '.join(c['task_pre'])}")

#             if c.get("task_post"):
#                 lines.append(f"task_postconditions: [{', '.join(c['task_post'])}]")

#             if c.get("actions"):
#                 lines.append(f"action: {', '.join(c['actions'])}")

#             lines.append("")

#     # Write all content to file
#     with open(path, "w", encoding="utf-8") as f:
#         f.write("\n".join(lines).rstrip() + "\n")

# ------------------------
# Routes
# ------------------------

@app.get("/")
def index():
    """Serve the main UI page."""
    return render_template("index.html")

@app.get("/api/htn")
def api_get_htn():
    """Fetch the current HTN data as JSON."""
    agent = load_agent()
    return jsonify(agent_to_ui_json(agent))

@app.post("/api/save")
def api_save():
    """Save HTN data, validate it, and return parsed result."""
    payload = request.get_json(force=True)
    
    # Validate payload before saving
    errs = validate_payload(payload)
    if errs:
        return jsonify({"ok": False, "errors": errs}), 400

    # Write to file and reload to verify
    write_htn(payload, HTN_PATH)
    agent = load_agent()
    return jsonify({"ok": True, "parsed": agent_to_ui_json(agent)})

@app.post("/api/download_htn")
def api_download_htn():
    """Return HTN text as a downloadable file from current payload."""
    payload = request.get_json(force=True)

    errs = validate_payload(payload)
    if errs:
        return jsonify({"ok": False, "errors": errs}), 400

    htn_text = payload_to_htn_text(payload)
    return Response(
        htn_text,
        mimetype="text/plain; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={os.path.basename(HTN_PATH)}"},
    )

@app.get("/api/export_alma")
def api_export_alma():
    """Export HTN data in ALMA format."""
    agent = load_agent()
    return jsonify({
        "mission": agent.mission,
        "general_actions": agent.general_actions,
        "general_act_preconditions": agent.general_act_preconditions,
        "task_pre_by_name": agent.task_pre_by_name,
        "task_post_by_name": agent.task_post_by_name,
        "sub_pre_by_name": agent.sub_pre_by_name,
        "sub_post_by_name": agent.sub_post_by_name,
        "subtasks_by_parent": agent.subtasks_by_parent,
        "actions_by_parent": agent.actions_by_parent,
        "action_prototypes_by_parent": agent.action_prototypes_by_parent,
        "expect_by_name": agent.expect_by_name,
    })

if __name__ == "__main__":
    # Start Flask development server
    app.run(host="0.0.0.0", port=5001, debug=True)
