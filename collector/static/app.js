(() => {
  const state = {
    config: null,
    prolificPid: "",
    studyId: "",
    sessionId: "",
    clipsSubmitted: 0,
    completedTaskIds: [],
    submittedClips: [],
    activeTaskIndex: 0,
    mode: "webcam", // "webcam" | "upload"
    stream: null,
    mediaRecorder: null,
    recordedChunks: [],
    pendingBlob: null,
    pendingMime: "video/webm",
    pendingDurationMs: 0,
    pendingWidth: 0,
    pendingHeight: 0,
    recordStartTs: 0,
    timerInterval: null,
    completionCode: null,
    prolificRedirectUrl: null,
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

  function pickSupportedMimeType() {
    const candidates = [
      "video/webm;codecs=vp9,opus",
      "video/webm;codecs=vp8,opus",
      "video/webm;codecs=vp9",
      "video/webm;codecs=vp8",
      "video/webm",
      "video/mp4",
    ];
    if (typeof MediaRecorder === "undefined") return "";
    for (const mime of candidates) {
      if (MediaRecorder.isTypeSupported(mime)) return mime;
    }
    return "";
  }

  function formatMs(ms) {
    const totalTenths = Math.floor(ms / 100);
    const tenths = totalTenths % 10;
    const secs = Math.floor(totalTenths / 10) % 60;
    const mins = Math.floor(totalTenths / 600);
    return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}.${tenths}`;
  }

  async function init() {
    try {
      const resp = await fetch("/api/config");
      state.config = await resp.json();
      el("studyTitle").textContent = state.config.study_title;
      document.title = state.config.study_title;
    } catch (err) {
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
      el("studyIdInput").value = "hackathon_demo";
      el("sessionIdInput").value = `sess_${rand}`;
      el("consentCheckbox").checked = true;
    });

    el("startSessionBtn").addEventListener("click", startSession);
    el("modeWebcamBtn").addEventListener("click", () => setMode("webcam"));
    el("modeUploadBtn").addEventListener("click", () => setMode("upload"));
    el("enableCameraBtn").addEventListener("click", () => startCamera(el("cameraSelect").value));
    el("cameraSelect").addEventListener("change", (e) => startCamera(e.target.value));
    el("recordBtn").addEventListener("click", handleStartRecording);
    el("stopBtn").addEventListener("click", stopRecording);
    el("fileInput").addEventListener("change", handleFileSelect);
    el("retakeBtn").addEventListener("click", resetClipReview);
    el("submitClipBtn").addEventListener("click", submitClip);
    el("finishEarlyBtn").addEventListener("click", showCompletionScreen);
    el("recordMoreBtn").addEventListener("click", () => {
      el("stepComplete").classList.add("hidden");
      el("stepRecord").classList.remove("hidden");
      if (state.mode === "webcam" && !state.stream) startCamera();
    });
    el("copyCodeBtn").addEventListener("click", async () => {
      const code = el("completionCodeValue").textContent;
      try {
        await navigator.clipboard.writeText(code);
        el("copyCodeBtn").textContent = "Copied!";
        setTimeout(() => (el("copyCodeBtn").textContent = "Copy Code"), 1800);
      } catch {
        showAlert(`Copy code manually: ${code}`, true);
      }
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
        el("startSessionBtn").disabled = false;
        return;
      }

      state.prolificPid = pid;
      state.studyId = studyId;
      state.sessionId = sessionId;
      state.clipsSubmitted = data.clips_submitted || 0;
      state.completedTaskIds = data.completed_task_ids || [];
      state.submittedClips = data.clips || [];
      state.completionCode = data.completion_code || null;
      state.prolificRedirectUrl = data.prolific_redirect_url || null;

      el("pidBadge").textContent = `PID: ${pid}`;
      el("pidBadge").classList.remove("hidden");
      el("stepSetup").classList.add("hidden");
      el("stepRecord").classList.remove("hidden");

      selectNextIncompleteTask();
      renderProgress();
      renderSubmittedList();

      await startCamera();
    } catch (err) {
      showAlert("Network error starting session.");
    } finally {
      el("startSessionBtn").disabled = false;
    }
  }

  function selectNextIncompleteTask() {
    const tasks = state.config.tasks;
    const idx = tasks.findIndex((t) => !state.completedTaskIds.includes(t.id));
    state.activeTaskIndex = idx >= 0 ? idx : 0;
    renderTask();
  }

  function renderProgress() {
    const target = state.config.target_clips;
    const done = state.clipsSubmitted;
    const pct = Math.min(100, Math.round((done / target) * 100));
    el("progressText").textContent = `${done} / ${target} clips submitted`;
    el("progressFill").style.width = `${pct}%`;

    if (done >= target) {
      el("finishEarlyBtn").classList.remove("hidden");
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
        if (state.mediaRecorder && state.mediaRecorder.state === "recording") return;
        state.activeTaskIndex = idx;
        resetClipReview();
        renderTask();
        renderProgress();
      });
      pills.appendChild(btn);
    });
  }

  function renderTask() {
    const task = state.config.tasks[state.activeTaskIndex];
    el("taskStepLabel").textContent = `Task ${state.activeTaskIndex + 1} of ${state.config.tasks.length}`;
    el("taskTitle").textContent = task.title;
    el("taskPrompt").textContent = task.prompt;

    const chips = el("objectChips");
    chips.innerHTML = "";
    (task.suggested_objects || []).forEach((name) => {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "chip";
      chip.textContent = name;
      chip.addEventListener("click", () => {
        el("objectLabelInput").value = name;
      });
      chips.appendChild(chip);
    });
  }

  function renderSubmittedList() {
    const card = el("submittedCard");
    const list = el("submittedList");
    if (!state.submittedClips.length) {
      card.classList.add("hidden");
      return;
    }
    card.classList.remove("hidden");
    list.innerHTML = "";
    state.submittedClips.forEach((c) => {
      const row = document.createElement("div");
      row.className = "submitted-item";
      const dur = c.duration_ms ? `${(c.duration_ms / 1000).toFixed(1)}s` : "—";
      row.innerHTML = `
        <div>
          <strong>${escapeHtml(c.object_label || c.task_id)}</strong>
          <span class="muted small"> · ${escapeHtml(c.task_id)} · ${dur}</span>
        </div>
        <span class="pill ok">Uploaded</span>
      `;
      list.appendChild(row);
    });
  }

  function escapeHtml(str) {
    return String(str || "").replace(/[&<>"']/g, (ch) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    }[ch]));
  }

  function setMode(mode) {
    state.mode = mode;
    resetClipReview();
    const isWebcam = mode === "webcam";
    el("modeWebcamBtn").classList.toggle("primary", isWebcam);
    el("modeUploadBtn").classList.toggle("primary", !isWebcam);
    el("webcamControls").classList.toggle("hidden", !isWebcam);
    el("uploadPane").classList.toggle("hidden", isWebcam);
    el("recordActionRow").classList.toggle("hidden", !isWebcam);
    el("frameGuide").classList.toggle("hidden", !isWebcam);
    if (isWebcam) {
      el("liveVideo").classList.remove("hidden");
      if (!state.stream) startCamera();
    } else {
      el("liveVideo").classList.add("hidden");
    }
  }

  async function startCamera(deviceId) {
    showAlert("");
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      el("resolutionBadge").textContent = "Camera unavailable";
      el("enableCameraBtn").classList.remove("hidden");
      showAlert("Webcam access is unavailable in this browser context. You can switch to 'Upload Video File' instead.");
      return;
    }

    stopCameraTracks();
    const videoConstraints = deviceId
      ? { deviceId: { exact: deviceId }, width: { ideal: 1280 }, height: { ideal: 720 } }
      : { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode: "environment" };

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: videoConstraints,
        audio: false,
      });
      state.stream = stream;
      const live = el("liveVideo");
      live.srcObject = stream;
      await live.play();

      const track = stream.getVideoTracks()[0];
      const settings = track.getSettings();
      el("resolutionBadge").textContent = `${settings.width || "?"}×${settings.height || "?"}`;
      el("resolutionBadge").classList.add("ok");
      el("enableCameraBtn").classList.add("hidden");
      el("recordBtn").disabled = false;

      await populateCameraList(settings.deviceId);
    } catch (err) {
      el("resolutionBadge").textContent = "No camera access";
      el("enableCameraBtn").classList.remove("hidden");
      el("recordBtn").disabled = true;
      showAlert(
        `Could not open camera (${err.name || "error"}). Allow camera permission and click 'Enable Camera', or switch to 'Upload Video File'.`
      );
    }
  }

  async function populateCameraList(activeDeviceId) {
    try {
      const devices = await navigator.mediaDevices.enumerateDevices();
      const cams = devices.filter((d) => d.kind === "videoinput");
      const select = el("cameraSelect");
      select.innerHTML = "";
      cams.forEach((cam, idx) => {
        const opt = document.createElement("option");
        opt.value = cam.deviceId;
        opt.textContent = cam.label || `Camera ${idx + 1}`;
        if (cam.deviceId === activeDeviceId) opt.selected = true;
        select.appendChild(opt);
      });
    } catch {
      // Ignore enumerateDevices errors
    }
  }

  function stopCameraTracks() {
    if (state.stream) {
      state.stream.getTracks().forEach((t) => t.stop());
      state.stream = null;
    }
  }

  async function handleStartRecording() {
    showAlert("");
    if (!state.stream) {
      await startCamera();
      if (!state.stream) return;
    }
    resetClipReview();

    if (el("countdownToggle").checked) {
      el("recordBtn").disabled = true;
      const overlay = el("countdownOverlay");
      overlay.classList.remove("hidden");
      for (const n of [3, 2, 1]) {
        overlay.textContent = String(n);
        await new Promise((r) => setTimeout(r, 700));
      }
      overlay.classList.add("hidden");
    }

    beginMediaRecorder();
  }

  function beginMediaRecorder() {
    state.recordedChunks = [];
    const mimeType = pickSupportedMimeType();
    const options = mimeType ? { mimeType } : {};
    const recorder = new MediaRecorder(state.stream, options);
    state.mediaRecorder = recorder;
    state.pendingMime = recorder.mimeType || mimeType || "video/webm";

    const track = state.stream.getVideoTracks()[0];
    const settings = track ? track.getSettings() : {};
    state.pendingWidth = settings.width || el("liveVideo").videoWidth || 0;
    state.pendingHeight = settings.height || el("liveVideo").videoHeight || 0;

    recorder.ondataavailable = (e) => {
      if (e.data && e.data.size > 0) state.recordedChunks.push(e.data);
    };

    recorder.onstop = () => {
      clearInterval(state.timerInterval);
      el("recBadge").classList.add("hidden");
      el("stopBtn").classList.add("hidden");
      el("recordBtn").classList.remove("hidden");
      el("recordBtn").disabled = false;

      const durationMs = Math.max(0, Date.now() - state.recordStartTs);
      const blob = new Blob(state.recordedChunks, { type: state.pendingMime });
      showClipForReview(blob, state.pendingMime, durationMs);
    };

    state.recordStartTs = Date.now();
    recorder.start(250);

    el("recordBtn").classList.add("hidden");
    el("stopBtn").classList.remove("hidden");
    el("recBadge").classList.remove("hidden");
    el("recTimer").textContent = "00:00.0";
    state.timerInterval = setInterval(() => {
      el("recTimer").textContent = formatMs(Date.now() - state.recordStartTs);
    }, 100);
  }

  function stopRecording() {
    if (state.mediaRecorder && state.mediaRecorder.state === "recording") {
      state.mediaRecorder.stop();
    }
  }

  function handleFileSelect(e) {
    const file = e.target.files && e.target.files[0];
    if (!file) return;
    showAlert("");
    const mime = file.type || "video/webm";
    showClipForReview(file, mime, 0);
  }

  function showClipForReview(blob, mime, durationMs) {
    state.pendingBlob = blob;
    state.pendingMime = mime;
    state.pendingDurationMs = durationMs;

    const playback = el("playbackVideo");
    if (playback.src) URL.revokeObjectURL(playback.src);
    playback.src = URL.createObjectURL(blob);
    playback.onloadedmetadata = () => {
      if (!state.pendingDurationMs && Number.isFinite(playback.duration)) {
        state.pendingDurationMs = Math.round(playback.duration * 1000);
      }
      if (!state.pendingWidth && playback.videoWidth) {
        state.pendingWidth = playback.videoWidth;
        state.pendingHeight = playback.videoHeight;
      }
    };

    el("liveVideo").classList.add("hidden");
    el("frameGuide").classList.add("hidden");
    playback.classList.remove("hidden");
    el("reviewPanel").classList.remove("hidden");
    el("uploadStatus").textContent = `${(blob.size / (1024 * 1024)).toFixed(2)} MB ready to upload`;
  }

  function resetClipReview() {
    state.pendingBlob = null;
    state.pendingDurationMs = 0;
    const playback = el("playbackVideo");
    if (playback.src) {
      URL.revokeObjectURL(playback.src);
      playback.removeAttribute("src");
    }
    playback.classList.add("hidden");
    el("reviewPanel").classList.add("hidden");
    el("objectLabelInput").value = "";
    el("clipNotesInput").value = "";
    el("uploadStatus").textContent = "";
    el("fileInput").value = "";
    if (state.mode === "webcam") {
      el("liveVideo").classList.remove("hidden");
      el("frameGuide").classList.remove("hidden");
    }
  }

  async function submitClip() {
    showAlert("");
    if (!state.pendingBlob) {
      showAlert("Record or select a video clip first.");
      return;
    }
    const objectLabel = el("objectLabelInput").value.trim();
    if (!objectLabel) {
      showAlert("Please enter what object you picked up before submitting.");
      el("objectLabelInput").focus();
      return;
    }

    const task = state.config.tasks[state.activeTaskIndex];
    const formData = new FormData();
    const ext = state.pendingMime.includes("mp4") ? "mp4" : "webm";
    const fileName = state.pendingBlob.name || `${task.id}.${ext}`;

    formData.append("video", state.pendingBlob, fileName);
    formData.append("prolific_pid", state.prolificPid);
    formData.append("study_id", state.studyId);
    formData.append("session_id", state.sessionId);
    formData.append("task_id", task.id);
    formData.append("task_prompt", task.prompt);
    formData.append("object_label", objectLabel);
    formData.append("hand_used", el("handUsedSelect").value);
    formData.append("duration_ms", String(state.pendingDurationMs || 0));
    formData.append("width", String(state.pendingWidth || 0));
    formData.append("height", String(state.pendingHeight || 0));
    formData.append("mime_type", state.pendingMime);
    formData.append("notes", el("clipNotesInput").value.trim());

    el("submitClipBtn").disabled = true;
    el("uploadStatus").textContent = "Uploading...";

    try {
      const resp = await fetch("/api/clips", { method: "POST", body: formData });
      const data = await resp.json();
      if (!resp.ok) {
        showAlert(data.error || "Upload failed.");
        el("uploadStatus").textContent = "Upload failed";
        return;
      }

      state.clipsSubmitted = data.clips_submitted;
      state.completedTaskIds = data.completed_task_ids || [];
      state.submittedClips.push(data.clip);
      if (data.completion_code) {
        state.completionCode = data.completion_code;
        state.prolificRedirectUrl = data.prolific_redirect_url;
      }

      resetClipReview();
      renderSubmittedList();
      selectNextIncompleteTask();
      renderProgress();

      if (state.clipsSubmitted === state.config.target_clips) {
        showCompletionScreen();
      } else {
        showAlert("Clip uploaded! Ready for the next pickup.", true);
      }
    } catch (err) {
      showAlert("Network error while uploading clip.");
    } finally {
      el("submitClipBtn").disabled = false;
    }
  }

  function showCompletionScreen() {
    stopCameraTracks();
    el("stepRecord").classList.add("hidden");
    el("stepComplete").classList.remove("hidden");
    el("completePid").textContent = state.prolificPid;
    const code = state.completionCode || state.config.completion_code;
    const url = state.prolificRedirectUrl || state.config.prolific_redirect_url;
    el("completionCodeValue").textContent = code;
    el("prolificReturnLink").href = url;
  }

  init();
})();
