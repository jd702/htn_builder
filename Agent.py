#!/usr/bin/env python3
import os

class Agent:

    # Actions that need to be treated as function prototypes // disabled due to having to hard code prototypes
    # That means every new HTN/mission requires updating code.
    # FUNCTION_PROTOTYPES = {"calculate_velocity_needed", "handle_speedup", "handle_rendezvous"}


    def __init__(self, path='tasks_test4.txt'):
        self.path = path

        # High-level HTN structures (label-based)
        self.mission = None
        self.variables = []

        # New structures for general action preconditions
        self.general_actions = []
        self.general_act_preconditions = []

        # self.tasks_by_label = {}     # label -> task dict
        # self.corrective_by_task = {} # parent label -> list[corrective dict]
        # self.task_order = []         # label order from file

        # self.parent_by_label = {}    # label -> parent label or None
        # self.children_by_label = {}  # parent label -> list[child labels]
        # self.item_type = {}          # label -> "task" | "subtask"

        # New HTN structures (name-based)
        self.tasks_by_name = {}           # task_name -> task dict
        self.subtasks_by_name = {}        # subtask_name -> subtask dict
        self.correctives_by_parent = {}   # parent_name -> list[corrective dict]

        self.correctives_export = {}
        self.correctives_by_expectation = {}  # parent -> expect_type -> list[corrective dict]

        self.task_order = []              # list of task names in file order
        self.subtask_order = []  # REQUIRED: file order matters for early cognitive cycles

        # Existing “runtime exports” still useful
        self.subtasks_by_parent = {}      # parent task name -> list[subtask names]
        self.actions_by_parent = {}       # task/subtask name -> list[action names]
        self.action_prototypes_by_parent = {} # (sub)task name -> list[proto dicts]
        self.task_pre_by_name  = {} # task name -> list[str]
        self.task_post_by_name = {} # task name -> list[str]
        self.sub_pre_by_name   = {}  # subtask name -> list[str]
        self.sub_post_by_name  = {} # subtask name -> list[str]
        self.expect_by_name    = {}  # (sub)task name -> list[str]
        self.refresh()

    def parse_htn(self):
        # ---------------------------
        # Helpers
        # ---------------------------
        def split_top_level_commas(s):
            """Split on commas NOT inside parentheses."""
            parts, cur = [], []
            depth = 0
            for ch in s:
                if ch == '(':
                    depth += 1
                    cur.append(ch)
                elif ch == ')':
                    depth = max(0, depth - 1)
                    cur.append(ch)
                elif ch == ',' and depth == 0:
                    tok = ''.join(cur).strip()
                    if tok:
                        parts.append(tok)
                    cur = []
                else:
                    cur.append(ch)
            tok = ''.join(cur).strip()
            if tok:
                parts.append(tok)
            return parts

        def parse_items(text):
            """
            Parses comma-separated items, but does NOT split commas inside parentheses.
            Preserves bracket intent by stripping only ONE outer [...] wrapper.
            """
            text = (text or "").strip()

            # Only remove a single outer wrapper [ ... ] if it wraps the entire field
            if text.startswith('[') and text.endswith(']'):
                text = text[1:-1].strip()

            parts = split_top_level_commas(text)
            return [p.strip() for p in parts if p.strip()]

        def parse_action_line(text):
            """
            Returns: (action_strings, prototypes)
            prototypes: [{"name":..., "params":[...], "raw":...}]
            Any token shaped like name(...) is treated as a prototype.
            """
            body = (text or "").strip()
            if body.startswith('[') and body.endswith(']'):
                body = body[1:-1].strip()

            tokens = split_top_level_commas(body)
            action_strings = []
            prototypes = []

            for t in tokens:
                t = t.strip()
                if not t:
                    continue

                # detect name(params)
                if '(' in t and t.endswith(')') and t.index('(') > 0:
                    func = t[:t.index('(')].strip()
                    params_str = t[t.index('(') + 1:-1].strip()
                    params = [p.strip() for p in split_top_level_commas(params_str) if p.strip()]
                    prototypes.append({"name": func, "params": params, "raw": t})
                    action_strings.append(t)
                    continue

                action_strings.append(t)

            return action_strings, prototypes

        def parse_name_and_params(desc):
            """
            Parses: "reach the waypoint alone (distance = 19, deadline = 25)"
            Returns: (name, params_dict)
            """
            desc = (desc or "").strip()
            name = desc
            params = {}
            if '(' in desc and ')' in desc:
                name = desc[:desc.index('(')].strip()
                inside = desc[desc.index('(') + 1:desc.rindex(')')].strip()
                if inside:
                    for p in split_top_level_commas(inside):
                        p = p.strip()
                        if not p:
                            continue
                        if '=' in p:
                            k, v = p.split('=', 1)
                            params[k.strip()] = v.strip()
                        else:
                            params[p] = True
            return name, params

        def parse_header_items(header_text):
            hdr = (header_text or "").strip()
            if hdr.startswith('[') and hdr.endswith(']'):
                hdr = hdr[1:-1].strip()
            return [x.strip() for x in split_top_level_commas(hdr) if x.strip()]

        def parse_expectation_tag(tag):
            """
            "Vicinity: Move Left" -> ("Vicinity", "Move Left")
            "Progress: Speedup"   -> ("Progress", "Speedup")
            "Alignment: Rotate"   -> ("Alignment", "Rotate")
            """
            tag = (tag or "").strip()
            if ":" in tag:
                left, right = tag.split(":", 1)
                return left.strip(), right.strip()
            return tag, None

        # ---------------------------
        # Reset state (NAME-BASED)
        # ---------------------------
        self.mission = None
        self.variables = []

        self.general_actions = []
        self.general_act_preconditions = []

        self.tasks_by_name = {}
        self.subtasks_by_name = {}
        self.correctives_by_parent = {}
        self.correctives_export = {}
        self.correctives_by_expectation = {}

        self.task_order = []
        self.subtask_order = []

        self.subtasks_by_parent = {}
        self.actions_by_parent = {}
        self.action_prototypes_by_parent = {}

        self.task_pre_by_name = {}
        self.task_post_by_name = {}
        self.sub_pre_by_name = {}
        self.sub_post_by_name = {}
        self.expect_by_name = {}

        if not os.path.exists(self.path):
            raise FileNotFoundError(f"HTN file not found: {self.path}")

        with open(self.path, 'r', encoding='utf-8') as f:
            lines = [line.rstrip('\n') for line in f]

        current_type = None   # "task" | "subtask" | "corrective"
        current_obj = None

        def flush_current():
            nonlocal current_type, current_obj
            if not current_type or not current_obj:
                current_type, current_obj = None, None
                return

            if current_type == "task":
                self.tasks_by_name[current_obj["name"]] = current_obj

            elif current_type == "subtask":
                if not current_obj.get("parent"):
                    raise ValueError(f"Subtask '{current_obj['name']}' missing parent:")
                self.subtasks_by_name[current_obj["name"]] = current_obj
                self.subtasks_by_parent.setdefault(current_obj["parent"], []).append(current_obj["name"])

            elif current_type == "corrective":
                if not current_obj.get("parent"):
                    raise ValueError(f"Corrective '{current_obj['header_raw']}' missing parent:")

                parent = current_obj["parent"]

                # Existing: group by parent
                self.correctives_by_parent.setdefault(parent, []).append(current_obj)

                # NEW: index by expectation type (Progress, Vicinity, Alignment, etc.)
                etype = current_obj.get("expect_type")
                if etype:
                    self.correctives_by_expectation.setdefault(parent, {}).setdefault(etype, []).append(current_obj)

            current_type, current_obj = None, None

        # ---------------------------
        # Main parse loop
        # ---------------------------
        for raw_line in lines:
            line = raw_line.strip()
            if not line:
                continue

            # Header fields
            if line.lower().startswith("mission:"):
                self.mission = line.split(":", 1)[1].strip()
                continue


            if line.lower().startswith("general actions:"):
                self.general_actions = parse_items(line.split(":", 1)[1])
                continue

            if line.lower().startswith("general_act_preconditions:"):
                self.general_act_preconditions = parse_items(line.split(":", 1)[1])
                continue

            if line.startswith("Variables:"):
                self.variables = parse_items(line.split(":", 1)[1])
                continue

            # Block starts
            if line.lower().startswith("task:"):
                flush_current()
                desc = line.split(":", 1)[1].strip()
                name, params = parse_name_and_params(desc)
                current_type = "task"
                current_obj = {
                    "name": name,
                    "params": params,
                    "task_pre": [],
                    "task_post": [],
                    "actions": [],
                    "action_prototypes": [],
                    "act_pre": [],
                    "expectations": [],
                }
                self.task_order.append(name)
                continue

            if line.lower().startswith("subtask:"):
                flush_current()
                desc = line.split(":", 1)[1].strip()
                name, params = parse_name_and_params(desc)
                current_type = "subtask"
                current_obj = {
                    "name": name,
                    "params": params,
                    "parent": None,
                    "sub_pre": [],
                    "sub_post": [],
                    "actions": [],
                    "action_prototypes": [],
                    "expectations": [],
                }
                self.subtask_order.append(name)
                continue

            # Corrective task block
            if line.lower().startswith("corrective task:"):
                flush_current()
                header_text = line.split(":", 1)[1].strip()

                items = parse_header_items(header_text)
                etype, ename = parse_expectation_tag(items[0]) if items else (None, None)

                current_type = "corrective"
                current_obj = {
                    "header_raw": header_text,
                    "header_items": items,

                    # NEW: expectation type + specific variant name
                    "expect_type": etype,      # e.g., "Vicinity"
                    "expect_name": ename,      # e.g., "Move Left"

                    "parent": None,
                    "task_pre": [],
                    "task_post": [],
                    "actions": [],
                    "action_prototypes": [],
                }
                continue

            # Parent line for corrective/subtask
            if line.lower().startswith("parent:") and current_type in ("corrective", "subtask"):
                current_obj["parent"] = line.split(":", 1)[1].strip()
                continue

            # Body lines by block type
            lower = line.lower()

            if current_type == "task":
                if lower.startswith("task_preconditions:"):
                    current_obj["task_pre"].extend(parse_items(line.split(":", 1)[1]))
                    continue
                if lower.startswith("task_postconditions:"):
                    current_obj["task_post"].extend(parse_items(line.split(":", 1)[1]))
                    continue
                if lower.startswith("action:"):
                    acts, protos = parse_action_line(line.split(":", 1)[1])
                    current_obj["actions"].extend(acts)
                    current_obj["action_prototypes"].extend(protos)
                    continue
                if lower.startswith("act_preconditions:"):
                    current_obj["act_pre"].extend(parse_items(line.split(":", 1)[1]))
                    continue
                if lower.startswith("general_act_preconditions:"):
                    current_obj["act_pre"].extend(parse_items(line.split(":", 1)[1]))
                    continue
                if lower.startswith("expectations:"):
                    current_obj["expectations"].extend(parse_items(line.split(":", 1)[1]))
                    continue

            elif current_type == "subtask":
                if lower.startswith("subtask_preconditions:"):
                    current_obj["sub_pre"].extend(parse_items(line.split(":", 1)[1]))
                    continue
                if lower.startswith("subtask_postconditions:"):
                    current_obj["sub_post"].extend(parse_items(line.split(":", 1)[1]))
                    continue
                if lower.startswith("action:"):
                    acts, protos = parse_action_line(line.split(":", 1)[1])
                    current_obj["actions"].extend(acts)
                    current_obj["action_prototypes"].extend(protos)
                    continue
                if lower.startswith("task_preconditions:"):
                    current_obj["sub_pre"].extend(parse_items(line.split(":", 1)[1]))
                    continue
                if lower.startswith("task_postconditions:"):
                    current_obj["sub_post"].extend(parse_items(line.split(":", 1)[1]))
                    continue
                if lower.startswith("expectations:"):
                    current_obj["expectations"].extend(parse_items(line.split(":", 1)[1]))
                    continue

            elif current_type == "corrective":
                if lower.startswith("task_preconditions:"):
                    current_obj["task_pre"].extend(parse_items(line.split(":", 1)[1]))
                    continue
                if lower.startswith("task_postconditions:"):
                    current_obj["task_post"].extend(parse_items(line.split(":", 1)[1]))
                    continue
                if lower.startswith("action:"):
                    acts, protos = parse_action_line(line.split(":", 1)[1])
                    current_obj["actions"].extend(acts)
                    current_obj["action_prototypes"].extend(protos)
                    continue

        # finalize last block
        flush_current()

        self.correctives_export = self.correctives_by_parent

        # ---------------------------
        # Build runtime exports (by_name dicts)
        # ---------------------------
        for name, t in self.tasks_by_name.items():
            self.task_pre_by_name[name] = list(t["task_pre"])
            self.task_post_by_name[name] = list(t["task_post"])
            self.actions_by_parent[name] = list(t["actions"])
            self.action_prototypes_by_parent[name] = list(t["action_prototypes"])
            self.expect_by_name[name] = list(t["expectations"])

        for name, s in self.subtasks_by_name.items():
            self.sub_pre_by_name[name] = list(s["sub_pre"])
            self.sub_post_by_name[name] = list(s["sub_post"])
            self.actions_by_parent[name] = list(s.get("actions", []))
            self.action_prototypes_by_parent[name] = list(s.get("action_prototypes", []))
            self.expect_by_name[name] = list(s["expectations"])


    def refresh(self):
        # parse_htn now fully resets + fills all data structures
        self.parse_htn()


if __name__ == "__main__":
    a = Agent("tasks_test4.txt")
    print("Mission:", a.mission)
    print("Tasks:", list(a.tasks_by_name.keys()))
    print("Subtasks_by_parent:", a.subtasks_by_parent)
    print("Correctives parents:", list(a.correctives_by_parent.keys()))
    print("Export task_pre_by_name keys:", list(a.task_pre_by_name.keys()))
