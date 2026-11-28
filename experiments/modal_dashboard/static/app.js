"use strict";
const $ = (id) => document.getElementById(id);
const esc = (v) =>
  String(v ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const fmt = (n, d = 2) =>
  typeof n === "number" && Number.isFinite(n) ? n.toFixed(d) : "—";
const mean = (arr) =>
  arr.length ? arr.reduce((a, b) => a + b, 0) / arr.length : null;
const href = (id) =>
  "https://modal.com/apps/likethemonth/main/" + encodeURIComponent(id);
const official = (id) =>
  "https://www.aiengine.exchange/sessions/045d4495-f69a-4c4a-bd6c-91b3394e84c3/policy/" +
  id;
const metric = (label, value, caption) =>
  '<div class="metric"><span class="smallcap">' +
  esc(label) +
  "</span><b>" +
  esc(value) +
  "</b><small>" +
  esc(caption) +
  "</small></div>";
const line = (name, value) =>
  '<div class="numbers"><span>' +
  esc(name) +
  "</span><b>" +
  esc(value) +
  "</b></div>";
const table = (headers, rows) =>
  '<div class="tablebox"><table><thead><tr>' +
  headers.map((h) => "<th>" + esc(h) + "</th>").join("") +
  "</tr></thead><tbody>" +
  rows
    .map((r) => "<tr>" + r.map((c) => "<td>" + c + "</td>").join("") + "</tr>")
    .join("") +
  "</tbody></table></div>";
let data,
  mode = "score",
  stage = 1,
  point = null,
  runFilter = "",
  statusFilter = "all",
  taskFilter = "all";
const route = () => decodeURIComponent(location.hash.slice(1)) || "fixture";
function title(label, name) {
  $("section").textContent = label;
  $("title").textContent = name;
}
function render() {
  const page = route();
  document.querySelectorAll("nav a").forEach((a) => {
    if (a.hash.slice(1) === page.split("/")[0])
      a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  if (page === "fixture" || page.startsWith("fixture/"))
    fixture(page.split("/")[1]);
  else if (page === "judged") judged();
  else if (page.startsWith("runs/")) detail(page.slice(5));
  else if (page === "runs") runs();
  else training();
}
function fixture(seed) {
  title("Qwen camera policy · pack 60b22aca", "Fixture performance");
  const rows = data.fixture_run.filter(
    (r) => r.task === "bolt_and_nut_to_fixture",
  );
  const replay =
    rows.find((r) => String(r.seed) === seed) ||
    rows.find((r) => r.seed === 903) ||
    rows[0];
  const tray = data.fixture_run.filter((r) => r.task === "bolt_to_tray");
  const points = mean(rows.map((r) => r.score));
  const trayPoints = mean(tray.map((r) => r.score));
  const count = (predicate) =>
    rows.filter(predicate).length + " / " + rows.length;
  const projection = (points + trayPoints) / 8;
  const stops = rows.filter((r) => r.protective_stop);
  const reasons = [...new Set(stops.map((r) => r.protective_stop.limit))];
  $("content").innerHTML =
    '<div class="metrics">' +
    metric("Mean fixture score", fmt(points), "Both placements required") +
    metric(
      "Fixture completions",
      count((r) => r.success),
      "Held-out starts 900–909",
    ) +
    metric(
      "Projected leaderboard",
      fmt(projection),
      "If all four hidden tasks score zero",
    ) +
    '</div><section class="section replay-panel"><div class="rowhead"><h2>Fixture replay</h2><label>Seed <select id="replay-seed">' +
    rows
      .map(
        (r) =>
          '<option value="' +
          esc(r.seed) +
          '" ' +
          (r.seed === replay.seed ? "selected" : "") +
          ">" +
          esc(r.seed) +
          "</option>",
      )
      .join("") +
    '</select></label></div><video id="fixture-video" controls playsinline preload="metadata" src="/fixture-' +
    esc(replay.seed) +
    '.mp4"></video><p class="sub">Saved simulator trajectory · Seed ' +
    esc(replay.seed) +
    " · Nut " +
    (replay.goals.nut.met ? "seated" : "unseated") +
    " · Bolt " +
    (replay.goals.small_bolt.met ? "seated" : "unseated") +
    " · " +
    (replay.protective_stop
      ? "Protective stop (" + esc(replay.protective_stop.limit) + ")"
      : "Step limit") +
    " · " +
    fmt(replay.score) +
    ' points</p></section><div class="layout"><section class="panel"><span class="smallcap">Placement outcomes</span><h2>Bolt insertion is the bottleneck</h2>' +
    line(
      "Nut seated",
      count((r) => r.goals.nut.met),
    ) +
    line(
      "Bolt seated",
      count((r) => r.goals.small_bolt.met),
    ) +
    line("Protective stops", stops.length + " / " + rows.length) +
    '<p class="sub">Protective stops during bolt handling: ' +
    reasons
      .map(
        (k) =>
          esc(k) +
          " (" +
          stops.filter((r) => r.protective_stop.limit === k).length +
          ")",
      )
      .join(", ") +
    ".</p></section>" +
    '<aside class="panel"><span class="smallcap">Same policy · same seeds</span><h2>Leaderboard estimate</h2>' +
    line("Tray mean", fmt(trayPoints)) +
    line("Fixture mean", fmt(points)) +
    line("Four hidden tasks", "Unmeasured") +
    '<p class="sub">Each public task contributes one eighth of its mean. Hidden tasks account for 75% of the official score. Judging uses fresh starts.</p><a href="#judged">View official submissions →</a></aside></div>' +
    '<section class="section"><div class="rowhead"><h2>Fixture starts</h2><a href="https://github.com/tika/realitycheck/pull/22#issuecomment-7242257142">Run report ↗</a></div><div class="card">' +
    table(
      ["Seed", "Nut seated", "Bolt seated", "Engine points", "Protective stop"],
      rows.map((r) => [
        '<a href="#fixture/' + esc(r.seed) + '">Watch ' + esc(r.seed) + "</a>",
        r.goals.nut.met ? "Yes" : "No",
        r.goals.small_bolt.met ? "Yes" : "No",
        fmt(r.score),
        esc(r.protective_stop?.limit || "None"),
      ]),
    ) +
    "</div></section>";
  $("replay-seed").onchange = (e) => {
    location.hash = "fixture/" + e.target.value;
  };
}
function training() {
  title("Performance", "Training progress");
  const w = data.weight,
    l = data.loss,
    delta = w.found_test - w.hand_test,
    loss = mode === "loss",
    sel = l.validation_curve.find((p) => p.epoch === l.selected_epoch);
  const m = loss
    ? [
        metric(
          "Training loss",
          fmt(sel.training_loss, 3),
          "Selected epoch " + sel.epoch,
        ),
        metric(
          "Validation loss",
          fmt(sel.validation_loss, 3),
          "Started at " + fmt(l.validation_curve[0].validation_loss, 3),
        ),
        metric(
          "Validation accuracy",
          fmt(sel.validation_accuracy * 100, 1) + "%",
          l.validation + " validation examples",
        ),
      ]
    : [
        metric(
          "Held-out tray score",
          fmt(w.found_test),
          "Hand-tuned baseline " + fmt(w.hand_test),
        ),
        metric(
          "Score improvement",
          "+" + fmt(delta),
          "Same " + w.test_seeds.length + " test starts",
        ),
        metric(
          "Completed",
          w.found_success + " / " + w.test_seeds.length,
          "Baseline " + w.hand_success + " / " + w.test_seeds.length,
        ),
      ];
  const history = data.history.filter((p) => p.stage === stage);
  const rows = loss
    ? l.validation_curve.map((p) => [
        p.epoch,
        fmt(p.training_loss, 4),
        fmt(p.validation_loss, 4),
        fmt(p.validation_accuracy * 100, 1) + "%",
        p.epoch === l.selected_epoch ? "Selected" : "",
      ])
    : w.per_seed.map((p) => [
        p.seed,
        esc(p.bucket),
        fmt(p.hand),
        fmt(p.found),
        fmt(p.found - p.hand),
      ]);
  const left =
    '<section class="chartcard"><div class="charthead"><span class="smallcap">' +
    (loss ? "Qwen + SAM · local fit" : "Modal CPU · tray policy") +
    '</span><div class="seg"><button id="scoremode" class="' +
    (!loss ? "on" : "") +
    '">Score</button><button id="lossmode" class="' +
    (loss ? "on" : "") +
    '">Loss</button></div></div><div class="charthead"><h2>' +
    (loss ? "Loss by epoch" : "Validation score by generation") +
    "</h2>" +
    (!loss
      ? '<select aria-label="Curriculum stage" id="stage">' +
        [1, 2, 3]
          .map(
            (i) =>
              '<option value="' +
              i +
              '" ' +
              (stage === i ? "selected" : "") +
              ">Stage " +
              i +
              "</option>",
          )
          .join("") +
        "</select>"
      : "") +
    '</div><p class="sub">' +
    (loss
      ? "Target selection · 30 training and 12 validation examples."
      : [
          "Lying bolts and washers",
          "Lying bolts, washers and leaning bolts",
          "All four start poses, including standing bolts",
        ][stage - 1] + ". Validation starts are fixed within this stage.") +
    '</p><div id="graph"></div></section>';
  const right = loss
    ? '<aside class="panel"><span class="smallcap">Paired rollout check</span><h2>Did the robot improve?</h2>' +
      line("Base controller", data.loss_outcome.sam_base.successes + " / 16") +
      line(
        "Edited controller",
        data.loss_outcome.sam_edit.successes + " / 16",
      ) +
      '<p class="sub">The lower selector loss produced no additional completed episodes on these matched starts. This evaluation used simulator-assisted manipulation.</p><video controls preload="none" poster="/qwen-tray-seed0.jpg" src="/qwen-tray-seed0.mp4" class="media"></video><small>Shared replay · tray, seed 0 · 111.44 points</small></aside>'
    : '<aside class="panel"><span class="smallcap">Held-out comparison</span><h2>Tray placement</h2>' +
      line("Hand-tuned controller", fmt(w.hand_test)) +
      line("Optimized controller", fmt(w.found_test)) +
      line("Additional completions", "+" + (w.found_success - w.hand_success)) +
      '<p class="sub">Both controllers ran on the same 24 starts, excluded from the search and from checkpoint selection.</p><div class="links"><a href="#runs/' +
      data.weight_app +
      '">Open training run ↗</a></div></aside>';
  $("content").innerHTML =
    '<div class="metrics">' +
    m.join("") +
    '</div><div class="layout">' +
    left +
    right +
    '</div><section class="section"><div class="rowhead"><h2>' +
    (loss ? "Epoch measurements" : "Held-out starts") +
    '</h2><span class="muted">' +
    rows.length +
    ' records</span></div><div class="card">' +
    table(
      loss
        ? [
            "Epoch",
            "Training loss",
            "Validation loss",
            "Accuracy",
            "Checkpoint",
          ]
        : ["Seed", "Start pose", "Hand-tuned", "Optimized", "Δ points"],
      rows,
    ) +
    "</div></section>";
  $("scoremode").onclick = () => {
    mode = "score";
    point = null;
    training();
  };
  $("lossmode").onclick = () => {
    mode = "loss";
    point = null;
    training();
  };
  if (!loss)
    $("stage").onchange = (e) => {
      stage = Number(e.target.value);
      point = null;
      training();
    };
  const pts = loss
    ? l.validation_curve.map((p) => [
        p.epoch,
        p.training_loss,
        p.validation_loss,
      ])
    : history.map((p) => [p.gen + 1, p.parent_val, p.cand_val]);
  chart(
    pts,
    loss ? ["Training", "Validation"] : ["Retained policy", "Candidate"],
    loss ? "Epoch" : "Generation",
    loss ? sel.epoch : pts.length - 1,
    loss ? 3 : 2,
  );
}
function chart(pts, labels, xlabel, initial, digits) {
  const W = 690,
    H = 220,
    pad = { l: 48, r: 18, t: 18, b: 33 },
    vals = pts.flatMap((p) => p.slice(1));
  let lo = Math.min(...vals),
    hi = Math.max(...vals);
  const gap = Math.max((hi - lo) * 0.12, digits === 3 ? 0.02 : 0.4);
  lo = Math.max(0, lo - gap);
  hi += gap;
  const X = (i) => pad.l + (i * (W - pad.l - pad.r)) / (pts.length - 1 || 1),
    Y = (v) => pad.t + ((hi - v) / (hi - lo)) * (H - pad.t - pad.b);
  const colors = ["#a7f47f", "#ffc18a"];
  const draw = () => {
    const i = point ?? initial;
    let out = "";
    for (let j = 0; j <= 4; j++) {
      let y = pad.t + (j * (H - pad.t - pad.b)) / 4;
      out +=
        '<path d="M' +
        pad.l +
        " " +
        y +
        "H" +
        (W - pad.r) +
        '" stroke="#31574e"/><text x="' +
        (pad.l - 8) +
        '" y="' +
        (y + 4) +
        '" text-anchor="end">' +
        fmt(hi - (j * (hi - lo)) / 4, digits === 3 ? 2 : 1) +
        "</text>";
    }
    for (let k = 0; k < pts.length; k++)
      if (
        k === pts.length - 1 ||
        k % Math.max(1, Math.ceil(pts.length / 6)) === 0
      )
        out +=
          '<text x="' +
          X(k) +
          '" y="' +
          (H - 8) +
          '" text-anchor="middle">' +
          pts[k][0] +
          "</text>";
    [0, 1].forEach((s) => {
      out +=
        '<polyline fill="none" stroke="' +
        colors[s] +
        '" stroke-width="' +
        (s ? 2.3 : 3) +
        '" ' +
        (s ? 'stroke-dasharray="5 4"' : "") +
        ' points="' +
        pts.map((p, k) => X(k) + "," + Y(p[s + 1])).join(" ") +
        '"/>';
    });
    out +=
      '<path d="M' +
      X(i) +
      " " +
      pad.t +
      "V" +
      (H - pad.b) +
      '" stroke="#89a69b" stroke-dasharray="2 4"/>';
    [0, 1].forEach(
      (s) =>
        (out +=
          '<circle cx="' +
          X(i) +
          '" cy="' +
          Y(pts[i][s + 1]) +
          '" r="4" fill="' +
          colors[s] +
          '" stroke="#12392f"/>'),
    );
    $("lines").innerHTML = out;
    $("cursor").textContent = xlabel + " " + pts[i][0];
    $("values").innerHTML = labels
      .map(
        (l, s) =>
          '<span><i class="key" style="background:' +
          colors[s] +
          '"></i>' +
          l +
          " " +
          fmt(pts[i][s + 1], digits) +
          "</span>",
      )
      .join("");
    $("step").value = i;
  };
  $("graph").innerHTML =
    '<svg id="lines" class="plot" viewBox="0 0 ' +
    W +
    " " +
    H +
    '" fill="#bdd0c5" font-size="12" font-family="monospace" role="img" aria-label="' +
    labels.join(" and ") +
    " by " +
    xlabel +
    '"></svg><div class="legend" id="values"></div><label class="slide"><span id="cursor"></span><input type="range" id="step" min="0" max="' +
    (pts.length - 1) +
    '" aria-label="Inspect ' +
    xlabel +
    '"></label>';
  $("step").oninput = (e) => {
    point = Number(e.target.value);
    draw();
  };
  $("lines").onpointermove = (e) => {
    if (e.pointerType === "touch") return;
    const r = e.currentTarget.getBoundingClientRect();
    point = Math.max(
      0,
      Math.min(
        pts.length - 1,
        Math.round(
          ((((e.clientX - r.left) * W) / r.width - pad.l) /
            (W - pad.l - pad.r)) *
            (pts.length - 1),
        ),
      ),
    );
    draw();
  };
  draw();
}
function active(r) {
  return (
    ["ephemeral", "running", "initializing", "deployed"].includes(r.state) &&
    !r.ended
  );
}
function stateLabel(r) {
  if (active(r)) return "Active";
  if (r.ended || r.state === "stopped") return "Stopped";
  return r.state || "Unknown";
}
function runs() {
  title("Compute / likethemonth", "Modal runs");
  const rr = data.runs;
  $("content").innerHTML =
    '<div class="metrics">' +
    metric("Tracked apps", rr.length, "Joon’s workspace") +
    metric("Active apps", rr.filter(active).length, "Latest Modal inventory") +
    metric(
      "Episode records",
      rr.reduce((n, r) => n + r.rows.length, 0),
      "Unique within each app",
    ) +
    '</div><div class="controls"><input id="search" placeholder="Find a run…" aria-label="Find a run"><select id="state" aria-label="Run status"><option value="all">All statuses</option><option value="active">Active</option><option value="stopped">Stopped</option></select></div><div class="card bottom" id="runlist"></div>';
  const draw = () => {
    const rows = rr
      .filter(
        (r) =>
          (r.name + " " + r.app + " " + r.id)
            .toLowerCase()
            .includes(runFilter.toLowerCase()) &&
          (statusFilter === "all" ||
            statusFilter === stateLabel(r).toLowerCase()),
      )
      .map((r) => [
        '<a class="link" href="#runs/' +
          esc(r.id) +
          '">' +
          esc(r.name) +
          "</a>",
        esc(r.kind),
        '<span class="pill ' +
          (active(r) ? "active" : "") +
          '">' +
          esc(stateLabel(r)) +
          "</span>",
        esc(r.hardware),
        r.id === data.weight_app
          ? data.weight.test_seeds.length + " pairs"
          : r.rows.length || "—",
        esc(r.created.slice(0, 16) || "—"),
      ]);
    $("runlist").innerHTML = rows.length
      ? table(
          ["Run", "Type", "Modal state", "Compute", "Episodes", "Start · UTC"],
          rows,
        )
      : '<p class="pad">No matching runs.</p>';
  };
  $("search").value = runFilter;
  $("state").value = statusFilter;
  $("search").oninput = (e) => {
    runFilter = e.target.value;
    draw();
  };
  $("state").onchange = (e) => {
    statusFilter = e.target.value;
    draw();
  };
  draw();
}
function projection(rows) {
  const parts = [
    ["Tray", "bolt_to_tray", 1],
    ["Fixture", "bolt_and_nut_to_fixture", 1],
    ["Stack", "stack_", 1.5],
    ["Ring", "ring_", 1.5],
    ["Stand", "stand_", 1.5],
    ["Pair", "pair_", 1.5],
  ];
  const values = parts.map(([name, key, weight]) => {
    const tasks = new Map();
    rows
      .filter((e) =>
        key.endsWith("_") ? e.task.startsWith(key) : e.task === key,
      )
      .forEach((e) => {
        if (!tasks.has(e.task)) tasks.set(e.task, []);
        tasks.get(e.task).push(e.score);
      });
    return { name, weight, value: mean([...tasks.values()].map(mean)) };
  });
  const measured = values.filter((v) => v.value !== null);
  if (!measured.length) return "";
  const points = measured.reduce((sum, v) => sum + v.weight * v.value, 0) / 8;
  return (
    '<section class="section"><div class="rowhead"><h2>Practice score coverage</h2></div><div class="panel">' +
    line(
      measured.length === 6
        ? "Six-component practice projection"
        : "Measured contribution only",
      fmt(points) + " points",
    ) +
    line("Components observed", measured.length + " / 6") +
    '<p class="sub">Tray and fixture use the public task means. Stack, ring, stand and pair are practice stand-ins for the four hidden tasks. Each variant counts equally within its family. Partial coverage leaves the full score unknown.</p>' +
    values
      .map((v) => line(v.name, v.value === null ? "Unmeasured" : fmt(v.value)))
      .join("") +
    "</div></section>"
  );
}
function detail(id) {
  const r = data.runs.find((x) => x.id === id);
  if (!r) {
    title("Modal", "Unknown run");
    $("content").innerHTML = '<a href="#runs">All runs</a>';
    return;
  }
  title("Modal / " + r.kind, r.name);
  const rows = r.rows,
    tasks = [...new Set(rows.map((e) => e.task))].sort();
  if (!tasks.includes(taskFilter)) taskFilter = "all";
  $("content").innerHTML =
    '<div class="links back"><a href="#runs">← All runs</a> · <a target="_blank" rel="noreferrer" href="' +
    href(r.id) +
    '">Modal logs ↗</a></div><div class="metrics">' +
    metric(
      "Modal state",
      stateLabel(r),
      r.hardware + " · " + (r.pack || "Pack unrecorded"),
    ) +
    (id === data.weight_app
      ? metric(
          "Held-out starts",
          data.weight.test_seeds.length,
          "Both controllers tested",
        ) +
        metric(
          "Optimized completions",
          data.weight.found_success + " / " + data.weight.test_seeds.length,
          "Hand-tuned baseline " + data.weight.hand_success,
        )
      : metric(
          "Recorded episodes",
          rows.length,
          "Scores include partial credit",
        ) +
        metric(
          "Completed",
          rows.length
            ? rows.filter((e) => e.success).length + " / " + rows.length
            : "—",
          "Across recorded starts",
        )) +
    "</div>" +
    (id === data.weight_app
      ? '<div class="panel"><h2>Weight search</h2><p class="note">18 generations across three curricula, followed by paired testing on 24 held-out starts.</p><a href="#training" id="toscore">Open validation curve and seed scores →</a></div>'
      : "") +
    (rows.length ? projection(rows) : "") +
    (rows.length
      ? '<section class="section"><div class="rowhead"><h2>Task scores</h2></div><div class="card">' +
        table(
          ["Task", "Episodes", "Completed", "Mean engine points"],
          tasks.map((t) => {
            const a = rows.filter((e) => e.task === t);
            return [
              esc(t),
              a.length,
              a.filter((e) => e.success).length,
              fmt(mean(a.map((e) => e.score))),
            ];
          }),
        ) +
        '</div><div class="rowhead" style="margin-top:22px"><h2>Episodes</h2><select id="task" aria-label="Filter episodes by task"><option value="all">All tasks</option>' +
        tasks.map((t) => "<option>" + esc(t) + "</option>").join("") +
        '</select></div><div class="card" id="episodes"></div></section>'
      : id === data.weight_app
        ? ""
        : '<p class="note">No scored episode records were found for this app.</p>');
  if ($("toscore"))
    $("toscore").onclick = () => {
      mode = "score";
      point = null;
    };
  if (rows.length) {
    const show = () => {
      $("episodes").innerHTML = table(
        ["Task", "Seed", "Result", "Points", "Steps", "Termination / phase"],
        rows
          .filter((e) => taskFilter === "all" || e.task === taskFilter)
          .map((e) => [
            esc(e.task),
            esc(e.seed),
            e.success ? "Completed" : "No completion",
            fmt(e.score),
            esc(e.steps),
            esc(
              e.protective_stop?.limit ||
                e.end_reason ||
                e.phase ||
                (e.steps === 1200 ? "Step limit" : "—"),
            ),
          ]),
      );
    };
    $("task").value = taskFilter;
    $("task").onchange = (e) => {
      taskFilter = e.target.value;
      show();
    };
    show();
  }
}
function judged() {
  title("Organizer / verified snapshot", "Submitted runs");
  $("content").innerHTML =
    '<div class="metrics">' +
    metric(
      "Best judged score",
      fmt(Math.max(...data.judged.map((j) => j.official))),
      "Run #84",
    ) +
    metric(
      "Verified runs",
      data.judged.length,
      "Official engine-v2 scorecards",
    ) +
    metric("Verified at", "17:25 UTC", "28 November 2026") +
    '</div><div class="card">' +
    table(
      [
        "Run",
        "Commit",
        "Tray",
        "Fixture",
        "Hidden 1–4",
        "Recalculated",
        "Official",
      ],
      data.judged.map((j) => [
        '<a href="' +
          official(j.id) +
          '" target="_blank" rel="noreferrer">#' +
          j.id +
          " ↗</a>",
        esc(j.commit),
        fmt(j.tasks[0]),
        fmt(j.tasks[1]),
        j.tasks
          .slice(2)
          .map((x) => fmt(x))
          .join(" / "),
        fmt(
          (j.tasks[0] +
            j.tasks[1] +
            1.5 * j.tasks.slice(2).reduce((a, b) => a + b, 0)) /
            8,
        ),
        "<b>" + fmt(j.official) + "</b>",
      ]),
    ) +
    '</div><p class="note">Each public task weighs 1 and each hidden task weighs 1.5. The six weighted task means are divided by 8. Each task mean includes partial credit.</p>';
}
async function refresh(force = true) {
  try {
    const r = await fetch("/dashboard.json", { cache: "no-store" });
    if (!r.ok) throw Error("HTTP " + r.status);
    const next = await r.json();
    const changed = !data || data.checked !== next.checked;
    data = next;
    $("stamp").textContent =
      "Synced " +
      new Date(data.checked).toLocaleTimeString("en-GB", {
        timeZone: "UTC",
        hour: "2-digit",
        minute: "2-digit",
      }) +
      " UTC";
    if (
      force ||
      (changed &&
        route().startsWith("runs") &&
        !["INPUT", "SELECT"].includes(document.activeElement.tagName))
    )
      render();
  } catch (e) {
    $("stamp").textContent = "Refresh failed";
    if (!data)
      $("content").textContent =
        "Unable to read the dashboard records. Refresh to retry.";
  }
}
$("refresh").onclick = () => refresh();
window.addEventListener("hashchange", () => {
  taskFilter = "all";
  if (data) render();
});
refresh();
setInterval(() => {
  if (!document.hidden) refresh(false);
}, 60000);
