(() => {
  const state = {
    config: null,
    sessionToken: "",
    prolificPid: "",
    studyId: "",
    sessionId: "",
    episodesSubmitted: 0,
    completedTaskIds: [],
    activeTaskIndex: 0,
    ws: null,
    waitingReply: false,
    queuedStep: null,
    wsConnected: false,
    reconnectDelayMs: 1000,
    reconnectTimer: null,
    episodeDone: false,
    currentStep: 0,
    lastEngineTickAt: 0,
    gripperClosed: false,
    heldKeys: new Set(),
    heldButtonDelta: null,
    loopHandle: null,
    completionCode: null,
    prolificRedirectUrl: null,
    pendingNextTaskReset: false,
  };

  const el = (id) => document.getElementById(id);

  function showAlert(msg, isOk = false) {
    const box = el("globalAlert");
    if (!msg) {
      box.classList.add("hidden");
      return;
    }
    box.textContent = msg;
    box.classList.remove("hidden", "err", "ok");
    box.classList.add(isOk ? "ok" : "err");
  }

  async function init() {
    try {
      const resp = await fetch("/api/config");
      state.config = await resp.json();
      el("studyTitle").textContent = state.config.study_title;
      document.title = state.config.study_title;
      el("backendBadge").textContent = `Sim: ${state.config.sim_backend}`;
      el("backendBadge").title = state.config.sim_backend_label || "";
    } catch {
      showAlert("Failed to load study configuration from server.");
      return;
    }

    const params = new URLSearchParams(window.location.search);
    const pid = params.get("PROLIFIC_PID") || params.get("prolific_pid") || "";
    const studyId = params.get("STUDY_ID") || params.get("study_id") || "";
    const sessionId = params.get("SESSION_ID") || params.get("session_id") || "";
    if (pid) el("prolificPidInput").value = pid;
    if (studyId) el("studyIdInput").value = studyId;
    if (sessionId) el("sessionIdInput").value = sessionId;

    bindEvents();
  }

  function bindEvents() {
    el("demoIdBtn").addEventListener("click", () => {
      const rand = Math.random().toString(36).slice(2, 8);
      el("prolificPidInput").value = `demo_${rand}`;
      el("studyIdInput").value = "hackathon_sim";
      el("sessionIdInput").value = `sess_${rand}`;
      showAlert("");
    });

    el("startSessionBtn").addEventListener("click", startSession);
    el("toggleGoalBtn").addEventListener("click", () => {
      const strip = el("goalStrip");
      const hidden = strip.classList.toggle("hidden");
      el("toggleGoalBtn").textContent = hidden ? "Show Goal Views" : "Hide Goal Views";
    });

    el("gripperBtn").addEventListener("click", toggleGripper);
    el("resetEpisodeBtn").addEventListener("click", resetEpisode);
    el("saveEpisodeBtn").addEventListener("click", saveEpisode);
    el("viewCodeBtn").addEventListener("click", showCompletionScreen);
    el("recordMoreBtn").addEventListener("click", () => {
      el("stepComplete").classList.add("hidden");
      el("stepTeleop").classList.remove("hidden");
      if (!state.ws || state.ws.readyState !== WebSocket.OPEN) {
        state.pendingNextTaskReset = false;
        connectWebSocket();
      } else if (state.pendingNextTaskReset) {
        state.pendingNextTaskReset = false;
        resetEpisode();
      }
    });

    el("copyCodeBtn").addEventListener("click", async () => {
      const code = el("completionCodeValue").textContent;
      try {
        await navigator.clipboard.writeText(code);
        el("copyCodeBtn").textContent = "Copied!";
        setTimeout(() => (el("copyCodeBtn").textContent = "Copy Code"), 1600);
      } catch {
        showAlert(`Copy code manually: ${code}`, true);
      }
    });

    // Holdable on-screen buttons
    document.querySelectorAll("[data-move]").forEach((btn) => {
      const parts = btn.dataset.move.split(",").map(Number);
      const startHold = (e) => {
        e.preventDefault();
        state.heldButtonDelta = parts;
        sendStep(parts[0], parts[1], parts[2], parts[3]);
      };
      const stopHold = () => {
        state.heldButtonDelta = null;
      };
      btn.addEventListener("pointerdown", startHold);
      btn.addEventListener("pointerup", stopHold);
      btn.addEventListener("pointerleave", stopHold);
      btn.addEventListener("pointercancel", stopHold);
    });

    // Keyboard teleop
    window.addEventListener("keydown", (e) => {
      if (el("stepTeleop").classList.contains("hidden")) return;
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      if (document.activeElement && ["INPUT", "TEXTAREA"].includes(document.activeElement.tagName)) return;

      const key = e.key.toLowerCase();
      if (["w", "a", "s", "d", "q", "e", "z", "c", "arrowup", "arrowdown"].includes(key)) {
        e.preventDefault();
        state.heldKeys.add(key);
      } else if (key === " ") {
        e.preventDefault();
        if (!e.repeat) toggleGripper();
      } else if (key === "r" && !e.repeat) {
        e.preventDefault();
        resetEpisode();
      }
    });

    window.addEventListener("beforeunload", (e) => {
      if (!el("stepTeleop").classList.contains("hidden") && state.currentStep > 0) {
        e.preventDefault();
        e.returnValue = "";
      }
    });

    window.addEventListener("keyup", (e) => {
      state.heldKeys.delete(e.key.toLowerCase());
    });

    const clearHeldControls = () => {
      state.heldKeys.clear();
      state.heldButtonDelta = null;
      state.queuedStep = null;
    };
    window.addEventListener("blur", clearHeldControls);
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) clearHeldControls();
    });
  }

  async function startSession() {
    showAlert("");
    const pid = el("prolificPidInput").value.trim();
    const studyId = el("studyIdInput").value.trim();
    const sessionId = el("sessionIdInput").value.trim();

    if (!pid) {
      showAlert("Please enter your Prolific Participant ID (or click 'Fill Demo Participant ID').");
      return;
    }
    if (!el("consentCheckbox").checked) {
      showAlert("Please check the consent box to continue.");
      return;
    }

    el("startSessionBtn").disabled = true;
    try {
      const resp = await fetch("/api/sessions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          prolific_pid: pid,
          study_id: studyId,
          session_id: sessionId,
          consent_given: true,
        }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        showAlert(data.error || "Could not start session.");
        return;
      }

      state.sessionToken = data.session_token;
      state.prolificPid = data.prolific_pid || pid;
      state.studyId = data.study_id || studyId;
      state.sessionId = data.session_id || sessionId;
      state.episodesSubmitted = data.episodes_submitted || 0;
      state.completedTaskIds = data.qualifying_task_ids || data.completed_task_ids || [];
      state.completionCode = data.completion_code || null;
      state.prolificRedirectUrl = data.prolific_redirect_url || null;

      el("pidBadge").textContent = `PID: ${pid}`;
      el("pidBadge").classList.remove("hidden");
      el("stepSetup").classList.add("hidden");
      el("stepTeleop").classList.remove("hidden");

      selectNextTask();
      renderProgress();
      connectWebSocket();
      startControlLoop();
    } catch {
      showAlert("Network error starting session.");
    } finally {
      el("startSessionBtn").disabled = false;
    }
  }

  function selectNextTask() {
    const tasks = state.config.tasks;
    const idx = tasks.findIndex((t) => !state.completedTaskIds.includes(t.id));
    state.activeTaskIndex = idx >= 0 ? idx : 0;
    renderTaskHeader();
  }

  function renderTaskHeader() {
    const task = state.config.tasks[state.activeTaskIndex];
    el("taskTitle").textContent = task.title;
    el("taskInstruction").textContent = task.instruction;
  }

  function renderProgress() {
    const target = state.config.target_episodes;
    const done = state.episodesSubmitted;
    const pct = Math.min(100, Math.round((done / target) * 100));
    const shownDone = Math.min(done, target);
    const extra = done > target ? ` (+${done - target} extra)` : "";
    el("progressText").textContent = `${shownDone} / ${target} episodes submitted${extra}`;
    el("progressFill").style.width = `${pct}%`;

    if (done >= target && state.completionCode) {
      el("viewCodeBtn").classList.remove("hidden");
    }

    const pills = el("taskPills");
    pills.innerHTML = "";
    state.config.tasks.forEach((task, idx) => {
      const btn = document.createElement("button");
      btn.type = "button";
      const isDone = state.completedTaskIds.includes(task.id);
      btn.className = `task-pill${idx === state.activeTaskIndex ? " active" : ""}${isDone ? " done" : ""}`;
      btn.textContent = `${isDone ? "✓ " : ""}${idx + 1}. ${task.title}`;
      btn.addEventListener("click", () => {
        state.activeTaskIndex = idx;
        renderTaskHeader();
        renderProgress();
        resetEpisode();
      });
      pills.appendChild(btn);
    });
  }

  function connectWebSocket() {
    if (state.reconnectTimer) {
      clearTimeout(state.reconnectTimer);
      state.reconnectTimer = null;
    }
    if (state.ws) {
      state.ws.onclose = null;
      state.ws.close();
    }
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const task = state.config.tasks[state.activeTaskIndex];
    // Authenticate via the HttpOnly rc_session_token cookie; bind WS to exact canonical pid/study_id/session_id
    const url = `${proto}//${window.location.host}/ws/teleop?task_id=${encodeURIComponent(task.id)}&pid=${encodeURIComponent(state.prolificPid)}&study_id=${encodeURIComponent(state.studyId)}&session_id=${encodeURIComponent(state.sessionId)}`;
    const ws = new WebSocket(url);
    state.ws = ws;

    ws.onopen = () => {
      state.wsConnected = true;
      state.awaitingReset = false;
      state.reconnectDelayMs = 1000;
      el("saveEpisodeBtn").disabled = false;
      showAlert("");
    };

    ws.onmessage = (evt) => {
      const msg = JSON.parse(evt.data);
      if (msg.type === "saved") {
        state.waitingReply = false;
        handleEpisodeSaved(msg);
        return;
      }
      if (state.awaitingReset) {
        if (msg.type === "state" && msg.status && msg.status.step === 0) {
          state.awaitingReset = false;
          state.waitingReply = false;
          applySimState(msg);
        } else if (msg.type === "error") {
          state.awaitingReset = false;
          state.waitingReply = false;
          showAlert(msg.error || "Simulator error");
        }
        return;
      }
      state.waitingReply = false;
      if (msg.type === "state") {
        applySimState(msg);
      } else if (msg.type === "saved") {
        handleEpisodeSaved(msg);
      } else if (msg.type === "error") {
        showAlert(msg.error || "Simulator error");
      }
      if (state.queuedStep && state.wsConnected && !state.waitingReply) {
        const next = state.queuedStep;
        state.queuedStep = null;
        sendStep(next.dx, next.dy, next.dz, next.dyaw, next.gripper);
      }
    };

    ws.onclose = (evt) => {
      state.waitingReply = false;
      state.wsConnected = false;
      state.queuedStep = null;
      el("saveEpisodeBtn").disabled = true;
      if (evt.code === 4401) {
        showAlert("Session expired. Reload the page to sign in again.");
        return;
      }
      if (evt.code === 4408) {
        showAlert("Session closed after prolonged inactivity. Click Reset Episode to reconnect.");
        return;
      }
      const delaySec = Math.round(state.reconnectDelayMs / 1000);
      showAlert(`Connection lost — reconnecting in ${delaySec}s (your in-progress episode is preserved)...`);
      state.reconnectTimer = setTimeout(() => {
        state.reconnectDelayMs = Math.min(8000, state.reconnectDelayMs * 2);
        connectWebSocket();
      }, state.reconnectDelayMs);
    };
  }

  function applySimState(msg) {
    const obs = msg.observation;
    const st = msg.status;
    if (!obs || !st) return;

    state.episodeDone = Boolean(st.done);
    state.currentStep = st.step || 0;
    if (st.resumed) {
      showAlert(`Reconnected — resumed episode at step ${st.step}.`, true);
    }
    if (obs.instruction) {
      el("taskInstruction").textContent = obs.instruction;
    }

    el("camLeft").src = `data:image/jpeg;base64,${obs.images.left}`;
    el("camWrist").src = `data:image/jpeg;base64,${obs.images.wrist}`;
    el("camRight").src = `data:image/jpeg;base64,${obs.images.right}`;

    if (obs.goal) {
      el("goalLeft").src = `data:image/jpeg;base64,${obs.goal.left}`;
      el("goalWrist").src = `data:image/jpeg;base64,${obs.goal.wrist}`;
      el("goalRight").src = `data:image/jpeg;base64,${obs.goal.right}`;
    }

    const commandedG = msg.action && typeof msg.action.gripper === "number"
      ? msg.action.gripper
      : obs.proprio.gripper;
    state.gripperClosed = commandedG < 0.5;
    el("hudStep").textContent = `${st.step} / ${st.max_steps}`;
    el("hudGripper").textContent = state.gripperClosed
      ? `CLOSED (${obs.proprio.gripper.toFixed(1)})`
      : `OPEN (${obs.proprio.gripper.toFixed(1)})`;
    el("gripperBtn").textContent = state.gripperClosed ? "OPEN" : "CLOSE";
    el("hudHolding").textContent = st.held_part_id || "None";
    const ee = obs.proprio.ee_pos;
    el("hudEe").textContent = `${ee[0].toFixed(2)}, ${ee[1].toFixed(2)}, ${ee[2].toFixed(2)}`;

    const pill = el("taskStatusPill");
    pill.classList.remove("ok", "warn", "err");
    if (st.wrong_part_penalty) {
      pill.classList.add("err");
      pill.textContent = "WRONG PART IN SEAT";
    } else if (st.task_complete) {
      pill.classList.add("ok");
      pill.textContent = "TASK COMPLETE — SAVE!";
    } else {
      pill.classList.add("warn");
      pill.textContent = "IN PROGRESS";
    }
  }

  function sendStep(dx, dy, dz, dyaw, gripperOverride = null) {
    if (!state.ws || state.ws.readyState !== WebSocket.OPEN || state.episodeDone || state.awaitingReset) return;
    if (state.waitingReply) {
      // Preserve any queued gripper command when coalescing subsequent movement ticks
      const prevGripper = state.queuedStep ? state.queuedStep.gripper : null;
      state.queuedStep = {
        dx,
        dy,
        dz,
        dyaw,
        gripper: gripperOverride !== null ? gripperOverride : prevGripper,
      };
      return;
    }
    state.waitingReply = true;
    state.lastEngineTickAt = performance.now();
    const payload = { type: "step", dx, dy, dz, dyaw };
    if (gripperOverride !== null) payload.gripper = gripperOverride;
    state.ws.send(JSON.stringify(payload));
  }

  function toggleGripper() {
    state.gripperClosed = !state.gripperClosed;
    sendStep(0, 0, 0, 0, state.gripperClosed ? 0.0 : 1.0);
  }

  function resetEpisode() {
    state.queuedStep = null;
    if (!state.ws || state.ws.readyState !== WebSocket.OPEN) {
      connectWebSocket();
      return;
    }
    const task = state.config.tasks[state.activeTaskIndex];
    state.gripperClosed = false;
    state.awaitingReset = true;
    state.waitingReply = true;
    state.ws.send(JSON.stringify({ type: "reset", task_id: task.id }));
  }

  function saveEpisode() {
    showAlert("");
    if (!state.ws || state.ws.readyState !== WebSocket.OPEN) return;
    el("saveEpisodeBtn").disabled = true;
    state.ws.send(
      JSON.stringify({
        type: "save",
        notes: el("episodeNotesInput").value.trim(),
      })
    );
    setTimeout(() => (el("saveEpisodeBtn").disabled = false), 600);
  }

  function handleEpisodeSaved(msg) {
    state.episodesSubmitted = msg.episodes_submitted;
    state.completedTaskIds = msg.qualifying_task_ids || msg.completed_task_ids || [];
    if (msg.completion_code) {
      state.completionCode = msg.completion_code;
      state.prolificRedirectUrl = msg.prolific_redirect_url;
    }
    el("episodeNotesInput").value = "";
    selectNextTask();
    renderProgress();

    if (state.episodesSubmitted >= state.config.target_episodes && state.completionCode) {
      state.pendingNextTaskReset = true;
      showCompletionScreen();
    } else {
      state.pendingNextTaskReset = false;
      const suffix =
        state.config.require_task_complete && !msg.episode.task_complete
          ? " (saved, but task must be completed to count toward Prolific quota)"
          : "";
      showAlert(`Episode saved (${msg.episode.num_steps} steps)${suffix}!`, !suffix);
      resetEpisode();
    }
  }

  function startControlLoop() {
    if (state.loopHandle) clearInterval(state.loopHandle);
    state.loopHandle = setInterval(() => {
      if (el("stepTeleop").classList.contains("hidden")) return;
      if (state.heldButtonDelta) {
        const [dx, dy, dz, dyaw] = state.heldButtonDelta;
        sendStep(dx, dy, dz, dyaw);
        return;
      }
      let dx = 0, dy = 0, dz = 0, dyaw = 0;
      const step = 0.014;
      if (state.heldKeys.has("a")) dx -= step;
      if (state.heldKeys.has("d")) dx += step;
      if (state.heldKeys.has("w")) dy += step;
      if (state.heldKeys.has("s")) dy -= step;
      if (state.heldKeys.has("e") || state.heldKeys.has("arrowup")) dz += step;
      if (state.heldKeys.has("q") || state.heldKeys.has("arrowdown")) dz -= step;
      if (state.heldKeys.has("z")) dyaw -= 0.12;
      if (state.heldKeys.has("c")) dyaw += 0.12;
      if (dx || dy || dz || dyaw) {
        sendStep(dx, dy, dz, dyaw);
      } else if (
        state.config &&
        state.config.sim_backend === "rc_engine_http" &&
        state.wsConnected &&
        !state.episodeDone &&
        !state.waitingReply &&
        performance.now() - state.lastEngineTickAt >= 200
      ) {
        sendStep(0, 0, 0, 0);
      }
    }, 65);
  }

  function showCompletionScreen() {
    // Explicitly release the live simulator slot (bypassing resume cache) while viewing the completion code
    if (state.reconnectTimer) {
      clearTimeout(state.reconnectTimer);
      state.reconnectTimer = null;
    }
    if (state.ws) {
      state.ws.onclose = null;
      try {
        if (state.ws.readyState === WebSocket.OPEN) {
          state.ws.send(JSON.stringify({ type: "release" }));
        }
      } catch {
        // ignore send errors on closing socket
      }
      state.ws.close();
      state.ws = null;
      state.wsConnected = false;
    }
    el("stepTeleop").classList.add("hidden");
    el("stepComplete").classList.remove("hidden");
    el("completePid").textContent = state.prolificPid;
    el("completionCodeValue").textContent = state.completionCode || "";
    el("prolificReturnLink").href = state.prolificRedirectUrl || "#";
  }

  init();
})();
