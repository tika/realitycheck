(() => {
  const PAGE_SIZE = 25;
  const state = {
    adminToken: sessionStorage.getItem("rc_admin_token") || "",
    offset: 0,
    episodes: [],
    hasMore: false,
  };

  const el = (id) => document.getElementById(id);

  function escapeHtml(str) {
    return String(str || "").replace(/[&<>"']/g, (ch) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    }[ch]));
  }

  function adminHeaders() {
    return state.adminToken ? { "X-Admin-Token": state.adminToken } : {};
  }

  function updateExportLinks() {
    el("exportZipAll").href = "/api/export/zip";
    el("exportZipApproved").href = "/api/export/zip?status=approved";
    el("exportJsonl").href = "/api/export/jsonl";
    el("exportCsv").href = "/api/export/csv";
  }

  async function init() {
    const templateUrl = `${window.location.origin}/?PROLIFIC_PID={{%PROLIFIC_PID%}}&STUDY_ID={{%STUDY_ID%}}&SESSION_ID={{%SESSION_ID%}}`;
    el("prolificTemplateInput").value = templateUrl;
    el("copyTemplateBtn").addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(templateUrl);
        el("copyTemplateBtn").textContent = "Copied!";
        setTimeout(() => (el("copyTemplateBtn").textContent = "Copy URL"), 1600);
      } catch {}
    });

    el("saveTokenBtn").addEventListener("click", async () => {
      const token = el("adminTokenInput").value.trim();
      const resp = await fetch("/api/admin/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token }),
      });
      if (!resp.ok) {
        alert("Invalid admin token.");
        return;
      }
      state.adminToken = token;
      sessionStorage.setItem("rc_admin_token", token);
      el("authCard").classList.add("hidden");
      await loadConfigAndEpisodes();
    });

    el("filterPid").addEventListener("input", () => loadEpisodes(true));
    el("filterStatus").addEventListener("change", () => loadEpisodes(true));
    el("filterTask").addEventListener("change", () => loadEpisodes(true));
    el("refreshBtn").addEventListener("click", () => loadEpisodes(true));
    el("loadMoreBtn").addEventListener("click", () => loadEpisodes(false));

    updateExportLinks();
    await loadConfigAndEpisodes();
  }

  async function loadConfigAndEpisodes() {
    const resp = await fetch("/api/admin/config", { headers: adminHeaders() });
    if (resp.status === 401) {
      el("authCard").classList.remove("hidden");
      return;
    }
    const cfg = await resp.json();
    el("adminCompletionCode").textContent = cfg.completion_code || "—";
    el("adminBackendBadge").textContent = `Sim: ${cfg.sim_backend}`;
    const taskSelect = el("filterTask");
    taskSelect.innerHTML = '<option value="all">All tasks</option>';
    (cfg.tasks || []).forEach((t) => {
      const opt = document.createElement("option");
      opt.value = t.id;
      opt.textContent = t.title;
      taskSelect.appendChild(opt);
    });
    await loadEpisodes(true);
  }

  function renderStats(stats) {
    el("statTotal").textContent = stats.total_episodes ?? 0;
    el("statParticipants").textContent = stats.unique_participants ?? 0;
    el("statSteps").textContent = stats.total_steps ?? 0;
    el("statCompleted").textContent = stats.completed_episodes ?? 0;
    el("statApproved").textContent = stats.approved_episodes ?? 0;
    el("statRejected").textContent = stats.rejected_episodes ?? 0;
  }

  async function loadEpisodes(reset = true) {
    if (reset) {
      state.offset = 0;
      state.episodes = [];
    }
    const params = new URLSearchParams();
    params.set("limit", String(PAGE_SIZE));
    params.set("offset", String(state.offset));
    const pid = el("filterPid").value.trim();
    const status = el("filterStatus").value;
    const task = el("filterTask").value;
    if (pid) params.set("prolific_pid", pid);
    if (status && status !== "all") params.set("status", status);
    if (task && task !== "all") params.set("task_id", task);

    const resp = await fetch(`/api/episodes?${params.toString()}`, { headers: adminHeaders() });
    if (resp.status === 401) {
      el("authCard").classList.remove("hidden");
      return;
    }
    const data = await resp.json();
    renderStats(data.stats || {});
    state.episodes = reset ? data.episodes : state.episodes.concat(data.episodes);
    state.offset = state.episodes.length;
    state.hasMore = Boolean(data.has_more);
    renderEpisodes();
  }

  function statusPillClass(status) {
    if (status === "approved") return "pill ok";
    if (status === "rejected") return "pill err";
    return "pill warn";
  }

  function frameUrl(episodeId, view, step) {
    return `/api/episodes/${encodeURIComponent(episodeId)}/frame/${view}?step=${step}`;
  }

  function renderEpisodes() {
    const list = el("episodeList");
    const empty = el("emptyState");
    list.innerHTML = "";
    el("loadMoreWrap").classList.toggle("hidden", !state.hasMore);

    if (!state.episodes.length) {
      empty.classList.remove("hidden");
      return;
    }
    empty.classList.add("hidden");

    state.episodes.forEach((ep) => {
      const card = document.createElement("article");
      card.className = "episode-card";
      const maxStep = Math.max(0, (ep.num_steps || 1) - 1);
      const ts = ep.recorded_at ? new Date(ep.recorded_at).toLocaleString() : "";

      card.innerHTML = `
        <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;margin-bottom:10px;">
          <div class="btn-row">
            <strong class="mono">${escapeHtml(ep.episode_id)}</strong>
            <span class="pill mono">PID: ${escapeHtml(ep.prolific_pid)}</span>
            <span class="pill">${escapeHtml(ep.task_id)}</span>
            <span class="pill">${ep.num_steps} steps</span>
            <span class="pill ${ep.task_complete ? "ok" : "warn"}">${ep.task_complete ? "Task Complete" : "Incomplete"}</span>
            <span class="${statusPillClass(ep.review_status)}">${escapeHtml(ep.review_status)}</span>
          </div>
          <div class="btn-row">
            <button class="sm success" data-action="approve">Approve</button>
            <button class="sm danger" data-action="reject">Reject</button>
            <button class="sm ghost" data-action="delete">Delete</button>
          </div>
        </div>

        <div class="cam-grid">
          <div class="cam-frame"><img data-cam="left" src="${frameUrl(ep.episode_id, "left", 0)}" alt="Left" /><span class="cam-caption">Left</span></div>
          <div class="cam-frame"><img data-cam="wrist" src="${frameUrl(ep.episode_id, "wrist", 0)}" alt="Wrist" /><span class="cam-caption">Wrist</span></div>
          <div class="cam-frame"><img data-cam="right" src="${frameUrl(ep.episode_id, "right", 0)}" alt="Right" /><span class="cam-caption">Right</span></div>
        </div>

        <div class="scrubber-row">
          <span class="small mono" data-step-label>Step 0 / ${maxStep}</span>
          <input type="range" min="0" max="${maxStep}" value="0" data-scrubber />
          <span class="small muted">${escapeHtml(ts)}${ep.notes ? ` · ${escapeHtml(ep.notes)}` : ""}</span>
        </div>
      `;

      const scrubber = card.querySelector("[data-scrubber]");
      const stepLabel = card.querySelector("[data-step-label]");
      scrubber.addEventListener("input", () => {
        const s = scrubber.value;
        stepLabel.textContent = `Step ${s} / ${maxStep}`;
        card.querySelector('[data-cam="left"]').src = frameUrl(ep.episode_id, "left", s);
        card.querySelector('[data-cam="wrist"]').src = frameUrl(ep.episode_id, "wrist", s);
        card.querySelector('[data-cam="right"]').src = frameUrl(ep.episode_id, "right", s);
      });

      card.querySelector('[data-action="approve"]').addEventListener("click", () => updateStatus(ep.episode_id, "approved"));
      card.querySelector('[data-action="reject"]').addEventListener("click", () => updateStatus(ep.episode_id, "rejected"));
      card.querySelector('[data-action="delete"]').addEventListener("click", () => deleteEpisode(ep.episode_id));

      list.appendChild(card);
    });
  }

  async function updateStatus(episodeId, reviewStatus) {
    const resp = await fetch(`/api/episodes/${encodeURIComponent(episodeId)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json", ...adminHeaders() },
      body: JSON.stringify({ review_status: reviewStatus }),
    });
    if (resp.ok) await loadEpisodes(true);
  }

  async function deleteEpisode(episodeId) {
    if (!confirm(`Delete episode ${episodeId} permanently?`)) return;
    const resp = await fetch(`/api/episodes/${encodeURIComponent(episodeId)}`, {
      method: "DELETE",
      headers: adminHeaders(),
    });
    if (resp.ok) await loadEpisodes(true);
  }

  init();
})();
