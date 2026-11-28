(() => {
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

  function formatDuration(ms) {
    const secs = Math.round((ms || 0) / 1000);
    if (secs < 60) return `${secs}s`;
    const mins = Math.floor(secs / 60);
    return `${mins}m ${secs % 60}s`;
  }

  function formatBytes(bytes) {
    if (!bytes) return "0 B";
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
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

    try {
      const cfg = await (await fetch("/api/config")).json();
      el("adminCompletionCode").textContent = cfg.completion_code;
      const taskSelect = el("filterTask");
      (cfg.tasks || []).forEach((t) => {
        const opt = document.createElement("option");
        opt.value = t.id;
        opt.textContent = t.title;
        taskSelect.appendChild(opt);
      });
    } catch {}

    el("filterPid").addEventListener("input", loadClips);
    el("filterStatus").addEventListener("change", loadClips);
    el("filterTask").addEventListener("change", loadClips);
    el("refreshBtn").addEventListener("click", loadClips);

    await loadClips();
  }

  function renderStats(stats) {
    el("statTotal").textContent = stats.total_clips ?? 0;
    el("statParticipants").textContent = stats.unique_participants ?? 0;
    el("statDuration").textContent = formatDuration(stats.total_duration_ms);
    el("statPending").textContent = stats.pending_clips ?? 0;
    el("statApproved").textContent = stats.approved_clips ?? 0;
    el("statRejected").textContent = stats.rejected_clips ?? 0;
  }

  async function loadClips() {
    const params = new URLSearchParams();
    const pid = el("filterPid").value.trim();
    const status = el("filterStatus").value;
    const task = el("filterTask").value;
    if (pid) params.set("prolific_pid", pid);
    if (status && status !== "all") params.set("status", status);
    if (task && task !== "all") params.set("task_id", task);

    try {
      const resp = await fetch(`/api/clips?${params.toString()}`);
      const data = await resp.json();
      renderStats(data.stats || {});
      renderClips(data.clips || []);
    } catch (err) {
      const alert = el("adminAlert");
      alert.textContent = "Failed to load clips from server.";
      alert.classList.remove("hidden");
    }
  }

  function statusPillClass(status) {
    if (status === "approved") return "pill ok";
    if (status === "rejected") return "pill err";
    return "pill warn";
  }

  function renderClips(clips) {
    const grid = el("clipGrid");
    const empty = el("emptyState");
    grid.innerHTML = "";

    if (!clips.length) {
      empty.classList.remove("hidden");
      return;
    }
    empty.classList.add("hidden");

    clips.forEach((clip) => {
      const card = document.createElement("article");
      card.className = "clip-card";
      const dur = clip.duration_ms ? `${(clip.duration_ms / 1000).toFixed(1)}s` : "—";
      const res = clip.width && clip.height ? `${clip.width}×${clip.height}` : "—";
      const ts = clip.recorded_at ? new Date(clip.recorded_at).toLocaleString() : "";

      card.innerHTML = `
        <video controls preload="metadata" src="${escapeHtml(clip.video_url)}"></video>
        <div class="clip-body">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
            <strong>${escapeHtml(clip.object_label || "Unlabeled object")}</strong>
            <span class="${statusPillClass(clip.review_status)}">${escapeHtml(clip.review_status)}</span>
          </div>
          <div class="clip-meta">
            <span class="pill mono">PID: ${escapeHtml(clip.prolific_pid)}</span>
            <span class="pill">${escapeHtml(clip.task_id)}</span>
            <span class="pill">hand: ${escapeHtml(clip.hand_used)}</span>
            <span class="pill">${dur}</span>
            <span class="pill">${res}</span>
            <span class="pill">${formatBytes(clip.file_size_bytes)}</span>
          </div>
          <div class="small muted">${escapeHtml(ts)}${clip.notes ? ` · Note: ${escapeHtml(clip.notes)}` : ""}</div>
          <div class="btn-row" style="margin-top:auto;padding-top:6px;">
            <button class="sm success" data-action="approve" data-id="${escapeHtml(clip.clip_id)}">Approve</button>
            <button class="sm danger" data-action="reject" data-id="${escapeHtml(clip.clip_id)}">Reject</button>
            <button class="sm ghost" data-action="delete" data-id="${escapeHtml(clip.clip_id)}">Delete</button>
          </div>
        </div>
      `;

      card.querySelector('[data-action="approve"]').addEventListener("click", () => updateStatus(clip.clip_id, "approved"));
      card.querySelector('[data-action="reject"]').addEventListener("click", () => updateStatus(clip.clip_id, "rejected"));
      card.querySelector('[data-action="delete"]').addEventListener("click", () => deleteClip(clip.clip_id));

      grid.appendChild(card);
    });
  }

  async function updateStatus(clipId, reviewStatus) {
    const resp = await fetch(`/api/clips/${encodeURIComponent(clipId)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ review_status: reviewStatus }),
    });
    if (resp.ok) {
      await loadClips();
    }
  }

  async function deleteClip(clipId) {
    if (!confirm(`Delete clip ${clipId} permanently?`)) return;
    const resp = await fetch(`/api/clips/${encodeURIComponent(clipId)}`, { method: "DELETE" });
    if (resp.ok) {
      await loadClips();
    }
  }

  init();
})();
