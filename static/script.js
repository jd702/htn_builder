// ===============================
// HTN Builder script.js 
// - Adds Save/Load against Flask API
// - Payload matches Agent/app.py writer
// - Supports: Task correctives, Subtask correctives
// ===============================

window.taskCount = window.taskCount ?? 0;
window.subtaskCount = window.subtaskCount ?? 0;
window.correctiveCount = window.correctiveCount ?? 0;

window.removeBlock = function (button) {
  const block =
    button.closest(".subtask-corrective") ||
    button.closest(".subtask") ||
    button.closest(".corrective") ||
    button.closest(".task");
  if (block) block.remove();
};

// ---------- helpers ----------
function splitTopLevelCSV(str) {
  const text = (str || "").trim();
  if (!text) return [];

  const out = [];
  let current = "";
  let depth = 0;

  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (ch === "(" || ch === "[" || ch === "{") depth += 1;
    if (ch === ")" || ch === "]" || ch === "}") depth = Math.max(0, depth - 1);

    if (ch === "," && depth === 0) {
      const token = current.trim();
      if (token) out.push(token);
      current = "";
      continue;
    }

    current += ch;
  }

  const tail = current.trim();
  if (tail) out.push(tail);
  return out;
}

function splitCSV(str) {
  return splitTopLevelCSV(str);
}

function parseParams(str) {
  // "distance = 19, deadline = 25" -> {distance:"19", deadline:"25"}
  const out = {};
  splitCSV(str).forEach(pair => {
    if (pair.includes("=")) {
      const [k, v] = pair.split("=");
      out[k.trim()] = (v ?? "").trim();
    } else {
      out[pair] = "true";
    }
  });
  return out;
}

function updateTaskHeader(taskEl) {
  const taskName = (taskEl.querySelector(".task-name")?.value || "").trim();
  const label = taskEl.querySelector(".task-title-text");
  if (label) label.textContent = taskName ? `Task: ${taskName}` : "Task";
}

function updateSubtaskSummary(subtaskEl) {
  const subName = (subtaskEl.querySelector(".sub-name")?.value || "").trim();
  const summaryLabel = subtaskEl.querySelector(".subtask-summary-label");
  if (summaryLabel) summaryLabel.textContent = subName ? `Subtask: ${subName}` : "Subtask";
}

function setStatus(message) {
  const status = document.getElementById("status");
  if (status) status.textContent = message || "";
}

function resetBuilder() {
  const tasksRoot = document.getElementById("tasks");
  if (tasksRoot) tasksRoot.innerHTML = "";
  window.taskCount = 0;
  window.subtaskCount = 0;
  window.correctiveCount = 0;
}

function hydrateFormFromData(data) {
  const missionEl = document.getElementById("mission");
  const gaEl = document.getElementById("generalActions");
  const gapEl = document.getElementById("generalActPre");

  if (missionEl) missionEl.value = data.mission || "";
  if (gaEl) gaEl.value = (data.general_actions || []).join(", ");
  if (gapEl) gapEl.value = (data.general_act_preconditions || []).join(", ");

  resetBuilder();
  const tasksRoot = document.getElementById("tasks");
  if (!tasksRoot) return;

  (data.tasks || []).forEach(t => {
    window.addTask();
    const taskEl = tasksRoot.lastElementChild;

    taskEl.querySelector(".task-name").value = t.name || "";
    taskEl.querySelector(".task-params").value = Object.entries(t.params || {}).map(([k, v]) => `${k} = ${v}`).join(", ");
    taskEl.querySelector(".task-pre").value = (t.task_pre || []).join(", ");
    taskEl.querySelector(".task-post").value = (t.task_post || []).join(", ");
    taskEl.querySelector(".task-actions").value = (t.actions || []).join(", ");
    taskEl.querySelector(".task-actpre").value = (t.act_pre || []).join(", ");
    taskEl.querySelector(".task-expectations").value = (t.expectations || []).join(", ");

    (t.correctives || []).forEach(c => {
      window.addCorrective(taskEl.querySelector('button[onclick="addCorrective(this)"]'));
      const cEl = taskEl.querySelector(".correctives").lastElementChild;
      cEl.querySelector(".corr-name").value = c.header_raw || c.name || "";
      cEl.querySelector(".corr-trigger").value = Array.isArray(c.task_pre)
        ? c.task_pre.join(", ")
        : (c.trigger || "");
      cEl.querySelector(".corr-action").value = Array.isArray(c.actions)
        ? c.actions.join(", ")
        : (c.action || "");
    });

    (t.subtasks || []).forEach(s => {
      window.addSubtask(taskEl.querySelector('button[onclick="addSubtask(this)"]'));
      const sEl = taskEl.querySelector(".subtasks").lastElementChild;

      sEl.querySelector(".sub-name").value = s.name || "";
      sEl.querySelector(".sub-params").value = Object.entries(s.params || {}).map(([k, v]) => `${k} = ${v}`).join(", ");
      sEl.querySelector(".sub-pre").value = (s.sub_pre || []).join(", ");
      sEl.querySelector(".sub-post").value = (s.sub_post || []).join(", ");
      sEl.querySelector(".sub-actions").value = (s.actions || []).join(", ");
      sEl.querySelector(".sub-expectations").value = (s.expectations || []).join(", ");
      updateSubtaskSummary(sEl);

      (s.correctives || []).forEach(c => {
        window.addSubtaskCorrective(sEl.querySelector('button[onclick="addSubtaskCorrective(this)"]'));
        const scEl = sEl.querySelector(".subtask-correctives").lastElementChild;
        scEl.querySelector(".corr-name").value = c.header_raw || c.name || "";
        scEl.querySelector(".corr-trigger").value = Array.isArray(c.task_pre)
          ? c.task_pre.join(", ")
          : (c.trigger || "");
        scEl.querySelector(".corr-action").value = Array.isArray(c.actions)
          ? c.actions.join(", ")
          : (c.action || "");
      });
    });

    updateTaskHeader(taskEl);
  });
}

window.loadSearchTemplate = function () {
  const template = {
    mission: "Search_for_object(2)",
    general_actions: ["move(forward)", "move(left)", "move(right)", "move (backward)"],
    general_act_preconditions: ["not doing(Action)", "have task(Task)", "not(waiting)"],
    tasks: [
      {
        name: "reach_the_waypoint_alone",
        params: { distance: "19", deadline: "25" },
        task_pre: ["robot_ready", "waypoint_known"],
        task_post: ["distance < .3", "reached(waypoint)"],
        actions: [],
        act_pre: [],
        expectations: ["Progress", "Alignment"],
        correctives: [
          {
            name: "[Progress: Speedup]",
            trigger: "robot_ready, waypoint_known, Time = Deadline / 2",
            action: "handle_speedup()",
            task_post: ["vel < vel_needed"],
          },
          {
            name: "[Alignment: Rotate]",
            trigger: "robot_ready, waypoint_known, alignment < 40",
            action: "rotate",
            task_post: ["alignment >= 40"],
          },
        ],
        subtasks: [],
      },
      {
        name: "reach_the_waypoint_together",
        params: { relative: "3.0", distance: "19", deadline: "25" },
        task_pre: ["robot_ready", "waypoint_known", "Partner_location_known"],
        task_post: ["distance < .3", "reached(waypoint)", "partner(reached)"],
        actions: [],
        act_pre: [],
        expectations: ["Progress", "Alignment", "Vicinity", "Reporting"],
        correctives: [
          {
            name: "[Progress: Speedup]",
            trigger: "robot_ready, waypoint_known, Time = Deadline / 2",
            action: "handle_speedup()",
            task_post: ["vel < vel_needed"],
          },
          {
            name: "[Alignment: Rotate]",
            trigger: "robot_ready, waypoint_known, alignment < 40",
            action: "rotate",
            task_post: ["alignment >= 40"],
          },
          {
            name: "[Vicinity: Move Left]",
            trigger: "robot_ready, waypoint_known, Partner_location_known, distance < Relative",
            action: "move_left",
            task_post: ["distance = Relative"],
          },
          {
            name: "[Vicinity: Move Right]",
            trigger: "robot_ready, waypoint_known, Partner_location_known, distance > Relative",
            action: "move_right",
            task_post: ["distance = Relative"],
          },
          {
            name: "[Report: Rendezvous]",
            trigger: "robot_ready, waypoint_known, Task_not_completed, reached(waypoint)",
            action: "handle_rendezvous()",
            task_post: ["distance = Relative"],
          },
        ],
        subtasks: [],
      },
      {
        name: "find_the_object",
        params: { object: "chair", deadline: "40" },
        task_pre: ["robot_ready"],
        task_post: ["found(object)"],
        actions: ["pick_up_object", "put_down"],
        act_pre: ["not(holding(x), holding(X)"],
        expectations: ["Progress", "Alignment", "Identification"],
        correctives: [
          {
            name: "[Identification: Put_down]",
            trigger: "robot_ready, object_known",
            action: "put_down",
            task_post: ["put_down(X)"],
          },
          {
            name: "[Progress: Speedup]",
            trigger: "robot_ready, waypoint_known, Time = Deadline / 2",
            action: "handle_speedup()",
            task_post: ["vel < vel_needed"],
          },
          {
            name: "[Alignment: Rotate]",
            trigger: "robot_ready, waypoint_known, alignment < 40",
            action: "rotate",
            task_post: ["alignment >= 40"],
          },
        ],
        subtasks: [
          {
            name: "reach_the_waypoint_alone_2",
            params: { distance: "19", deadline: "25" },
            sub_pre: ["robot_ready", "waypoint_known"],
            sub_post: ["distance < .3", "reached(waypoint)"],
            actions: [],
            expectations: ["Progress", "Alignment"],
            correctives: [
              {
                name: "[Progress: Speedup]",
                trigger: "robot_ready, waypoint_known, Time = Deadline / 2",
                action: "handle_speedup()",
                task_post: ["vel < vel_needed"],
              },
              {
                name: "[Alignment: Rotate]",
                trigger: "robot_ready, waypoint_known, alignment < 40",
                action: "rotate",
                task_post: ["alignment >= 40"],
              },
            ],
          },
        ],
      },
    ],
  };

  hydrateFormFromData(template);
  setStatus("Loaded template: Mission Search_for_object(2)");
};

// ---------- add task ----------
window.addTask = function () {
  const id = `task_${window.taskCount++}`;
  const div = document.createElement("div");
  div.className = "task";
  div.dataset.id = id;

  div.innerHTML = `
    <div class="task-header">
      <h3 class="task-title-text">Task</h3>
      <button type="button" class="btn-danger" onclick="removeBlock(this)">🗑 Remove Task</button>
    </div>

    <div class="task-sections">
      <div class="block-section">
        <h4>Task Details</h4>
        <input class="task-name" placeholder="task name (snake_case)">
        <input class="task-params" placeholder="params: distance = 19, deadline = 25">
      </div>

      <div class="block-section">
        <h4>Task Conditions</h4>
        <textarea class="task-pre" placeholder="task_preconditions"></textarea>
        <textarea class="task-post" placeholder="task_postconditions"></textarea>
      </div>

      <div class="block-section">
        <h4>Execution</h4>
        <textarea class="task-actions" placeholder="actions (comma separated)"></textarea>
        <textarea class="task-actpre" placeholder="act_preconditions (comma separated)"></textarea>
        <textarea class="task-expectations" placeholder="expectations (comma separated)"></textarea>
      </div>

      <div class="block-section">
        <h4>Corrective Tasks</h4>
        <div class="correctives"></div>
        <button type="button" onclick="addCorrective(this)">➕ Corrective</button>
      </div>

      <div class="block-section">
        <h4>Subtasks</h4>
        <div class="subtasks"></div>
        <button type="button" onclick="addSubtask(this)">➕ Subtask</button>
      </div>
    </div>
  `;

  const tasksRoot = document.getElementById("tasks");
  if (!tasksRoot) {
    console.error('Missing <div id="tasks"></div> in index.html');
    return;
  }
  tasksRoot.appendChild(div);

  const taskNameInput = div.querySelector(".task-name");
  if (taskNameInput) {
    taskNameInput.addEventListener("input", () => updateTaskHeader(div));
  }
};

// ---------- add task corrective ----------
window.addCorrective = function (button) {
  const taskDiv = button.closest(".task");
  if (!taskDiv) return;
  const container = taskDiv.querySelector(".correctives");
  if (!container) return;

  const div = document.createElement("div");
  div.className = "corrective";
  div.dataset.id = `corrective_${window.correctiveCount++}`;

  div.innerHTML = `
    <h5>Corrective</h5>
    <input class="corr-name" placeholder="Corrective name (e.g., Progress: Speedup)">
    <textarea class="corr-trigger" placeholder="trigger condition (comma separated)"></textarea>
    <textarea class="corr-action" placeholder="action (comma separated)"></textarea>
    <button type="button" class="btn-danger" onclick="removeBlock(this)">❌ Remove</button>
  `;

  container.appendChild(div);
};

// ---------- add subtask ----------
window.addSubtask = function (button) {
  const taskDiv = button.closest(".task");
  if (!taskDiv) return;
  const container = taskDiv.querySelector(".subtasks");
  if (!container) return;

  const div = document.createElement("details");
  div.className = "subtask";
  div.dataset.id = `subtask_${window.subtaskCount++}`;

  div.innerHTML = `
    <summary><span class="subtask-summary-label">Subtask</span></summary>
    <div class="subtask-content">
      <div class="subtask-header">
        <h5>Subtask Details</h5>
        <button type="button" class="btn-danger" onclick="removeBlock(this)">❌ Remove Subtask</button>
      </div>
      <input class="sub-name" placeholder="subtask name">
      <input class="sub-params" placeholder="params (optional): distance = 19, deadline = 25">
      <textarea class="sub-pre" placeholder="subtask_preconditions"></textarea>
      <textarea class="sub-post" placeholder="subtask_postconditions"></textarea>
      <textarea class="sub-actions" placeholder="actions (comma separated)"></textarea>
      <textarea class="sub-expectations" placeholder="expectations (comma separated)"></textarea>

      <h6>Subtask Correctives</h6>
      <div class="subtask-correctives"></div>
      <button type="button" onclick="addSubtaskCorrective(this)">➕ Subtask Corrective</button>
    </div>
  `;

  div.open = false;

  container.appendChild(div);

  const subNameInput = div.querySelector(".sub-name");
  if (subNameInput) {
    subNameInput.addEventListener("input", () => updateSubtaskSummary(div));
  }
};

// ---------- add subtask corrective ----------
window.addSubtaskCorrective = function (button) {
  const subtaskDiv = button.closest(".subtask");
  if (!subtaskDiv) return;
  const container = subtaskDiv.querySelector(".subtask-correctives");
  if (!container) return;

  const div = document.createElement("div");
  div.className = "subtask-corrective";
  div.dataset.id = `corrective_${window.correctiveCount++}`;

  div.innerHTML = `
    <strong>Subtask Corrective</strong>
    <input class="corr-name" placeholder="Corrective name (e.g., Alignment: Rotate)">
    <textarea class="corr-trigger" placeholder="trigger condition (comma separated)"></textarea>
    <textarea class="corr-action" placeholder="action (comma separated)"></textarea>
    <button type="button" class="btn-danger" onclick="removeBlock(this)">❌ Remove</button>
  `;

  container.appendChild(div);
};

// ---------- Collect payload in backend-compatible format ----------
window.collectPayload = function () {
  const mission = (document.getElementById("mission")?.value || "").trim();

  // UI inputs are plain text; backend expects arrays
  const general_actions = splitCSV(document.getElementById("generalActions")?.value || "");
  const general_act_preconditions = splitCSV(document.getElementById("generalActPre")?.value || "");

  const tasks = Array.from(document.querySelectorAll("#tasks .task")).map((taskEl) => {
    const name = (taskEl.querySelector(".task-name")?.value || "").trim();
    const params = parseParams(taskEl.querySelector(".task-params")?.value || "");
    const task_pre = splitCSV(taskEl.querySelector(".task-pre")?.value || "");
    const task_post = splitCSV(taskEl.querySelector(".task-post")?.value || "");
    const actions = splitCSV(taskEl.querySelector(".task-actions")?.value || "");
    const act_pre = splitCSV(taskEl.querySelector(".task-actpre")?.value || "");
    const expectations = splitCSV(taskEl.querySelector(".task-expectations")?.value || "");

    const correctives = Array.from(taskEl.querySelectorAll(".correctives .corrective")).map(cEl => ({
      // UI shape; backend will normalize
      name: (cEl.querySelector(".corr-name")?.value || "").trim(),
      trigger: (cEl.querySelector(".corr-trigger")?.value || "").trim(),
      action: (cEl.querySelector(".corr-action")?.value || "").trim(),
    }));

    const subtasks = Array.from(taskEl.querySelectorAll(".subtasks .subtask")).map(sEl => {
      const s = {
        name: (sEl.querySelector(".sub-name")?.value || "").trim(),
        params: parseParams(sEl.querySelector(".sub-params")?.value || ""),
        sub_pre: splitCSV(sEl.querySelector(".sub-pre")?.value || ""),
        sub_post: splitCSV(sEl.querySelector(".sub-post")?.value || ""),
        actions: splitCSV(sEl.querySelector(".sub-actions")?.value || ""),
        expectations: splitCSV(sEl.querySelector(".sub-expectations")?.value || ""),
        correctives: Array.from(sEl.querySelectorAll(".subtask-correctives .subtask-corrective")).map(cEl => ({
          name: (cEl.querySelector(".corr-name")?.value || "").trim(),
          trigger: (cEl.querySelector(".corr-trigger")?.value || "").trim(),
          action: (cEl.querySelector(".corr-action")?.value || "").trim(),
        })),
      };
      return s;
    });

    return { name, params, task_pre, task_post, actions, act_pre, expectations, correctives, subtasks };
  });

  return { mission, general_actions, general_act_preconditions, tasks };
};

// ---------- Save to Flask (/api/save) ----------
window.saveHTN = async function () {
  const payload = window.collectPayload();
  const out = document.getElementById("output");

  try {
    const res = await fetch("/api/save", {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify(payload),
    });

    const data = await res.json();
    if (!res.ok) {
      setStatus("Save failed");
      if (out) out.textContent = "SAVE ERROR:\n" + (data.errors || []).join("\n");
      return;
    }
    setStatus("Saved HTN successfully");
    if (out) out.textContent = "Saved OK. Parsed back:\n" + JSON.stringify(data.parsed, null, 2);
  } catch (e) {
    setStatus("Save failed");
    if (out) out.textContent = "SAVE FAILED:\n" + e.message;
  }
};

window.downloadHTN = async function () {
  const payload = window.collectPayload();
  const out = document.getElementById("output");

  try {
    const res = await fetch("/api/download_htn", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(payload),
    });

    if (!res.ok) {
      const err = await res.json();
      setStatus("Download failed");
      if (out) out.textContent = "DOWNLOAD ERROR:\n" + (err.errors || []).join("\n");
      return;
    }

    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "tasks_test4.txt";
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);

    setStatus("Downloaded HTN file");
  } catch (e) {
    setStatus("Download failed");
    if (out) out.textContent = "DOWNLOAD FAILED:\n" + e.message;
  }
};

// ---------- Load from Flask (/api/htn) ----------
window.loadHTN = async function () {
  const out = document.getElementById("output");
  try {
    const res = await fetch("/api/htn");
    const data = await res.json();
    hydrateFormFromData(data);

    setStatus("Loaded HTN from file");
    if (out) out.textContent = "Loaded OK.";
  } catch (e) {
    setStatus("Load failed");
    if (out) out.textContent = "LOAD FAILED:\n" + e.message;
  }
};

// ---------- Preview exporter (YAML-ish) ----------
window.exportHTN = function () {
  const payload = window.collectPayload();
  const lines = [];
  lines.push(`# HTN Export (preview)`);
  lines.push(`mission: ${payload.mission}`);
  lines.push(`general_actions: ${payload.general_actions.join(", ")}`);
  lines.push(`general_act_preconditions: ${payload.general_act_preconditions.join(", ")}`);
  lines.push("");

  payload.tasks.forEach((t, idx) => {
    lines.push(`task_${idx + 1}:`);
    lines.push(`  name: ${t.name || "(missing)"}`);
    if (Object.keys(t.params || {}).length) {
      lines.push(`  params: ${Object.entries(t.params).map(([k,v])=>`${k} = ${v}`).join(", ")}`);
    }
    if (t.task_pre.length) lines.push(`  preconditions: ${t.task_pre.join(", ")}`);
    if (t.task_post.length) lines.push(`  postconditions: ${t.task_post.join(", ")}`);
    if (t.actions.length) lines.push(`  actions: ${t.actions.join(", ")}`);
    if (t.expectations.length) lines.push(`  expectations: ${t.expectations.join(", ")}`);

    if (t.correctives.length) {
      lines.push(`  correctives:`);
      t.correctives.forEach((c, ci) => {
        lines.push(`    - corrective_${ci + 1}:`);
        lines.push(`        name: ${c.name}`);
        lines.push(`        trigger: ${c.trigger}`);
        lines.push(`        action: ${c.action}`);
      });
    }

    if (t.subtasks.length) {
      lines.push(`  subtasks:`);
      t.subtasks.forEach((s, si) => {
        lines.push(`    - subtask_${si + 1}:`);
        lines.push(`        name: ${s.name}`);
        if (s.sub_pre.length) lines.push(`        preconditions: ${s.sub_pre.join(", ")}`);
        if (s.sub_post.length) lines.push(`        postconditions: ${s.sub_post.join(", ")}`);
        if (s.actions.length) lines.push(`        actions: ${s.actions.join(", ")}`);

        if (s.correctives.length) {
          lines.push(`        correctives:`);
          s.correctives.forEach((c, ci) => {
            lines.push(`          - corrective_${ci + 1}:`);
            lines.push(`              name: ${c.name}`);
            lines.push(`              trigger: ${c.trigger}`);
            lines.push(`              action: ${c.action}`);
          });
        }
      });
    }

    lines.push("");
  });

  const out = document.getElementById("output");
  if (out) out.textContent = lines.join("\n");
  return payload;
};
