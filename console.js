const el = (id) => document.getElementById(id),
  put = (id, val) => (el(id).textContent = val),
  time = (r) => new Date(r.ts * 1000).toLocaleTimeString("en-GB");
let recent = [],
  selected = [];
function filterEvents() {
  const query = el("query").value.toLowerCase().trim();
  selected = recent.filter((r) =>
    (time(r) + " " + (r.code || "error")).toLowerCase().includes(query),
  );
  el("events").replaceChildren(
    ...selected.map((r) => {
      const item = document.createElement("p");
      item.textContent =
        time(r) +
        " · " +
        (r.code || "error") +
        " · " +
        r.ms +
        " ms · " +
        r.cpu +
        "% CPU · " +
        r.ram +
        " MiB";
      return item;
    }),
  );
  if (!selected.length) put("events", "No matching probes.");
  el("csv").disabled = !selected.length;
}
el("query").oninput = filterEvents;
el("csv").onclick = () => {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(
    new Blob(
      [
        [
          "timestamp_utc,status,ms,cpu_percent,rss_mib",
          ...selected.map((r) =>
            [
              new Date(r.ts * 1000).toISOString(),
              r.code,
              r.ms,
              r.cpu,
              r.ram,
            ].join(","),
          ),
        ].join("\n"),
      ],
      { type: "text/csv" },
    ),
  );
  link.download = "orbit-probes.csv";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
};
function reliability(d) {
  recent = [...d.history].reverse();
  filterEvents();
  const x = d.insight;
  put(
    "slo",
    x
      ? "Target " +
          x.objective +
          "% · " +
          x.failed +
          " failed checks · " +
          (x.remaining === null
            ? "No budget yet"
            : x.remaining < 0
              ? -x.remaining + " over budget"
              : x.remaining + " failures remaining")
      : "No telemetry",
  );
  put(
    "coverage",
    x
      ? "Recorded " +
          x.coverage +
          "% of 5,760 nominal daily checks · Probe success excludes gaps."
      : "",
  );
  put(
    "signals",
    x
      ? x.alerts.join(" ") ||
          (x.baseline < 20
            ? "Learning baseline · " +
              x.baseline +
              "/20 previous successful samples"
            : "No current alerts.")
      : "",
  );
  el("signals").className = x?.alerts.length ? "bad" : "ok";
  let guidance = el("incidentGuidance");
  if (!guidance) {
    guidance = document.createElement("p");
    guidance.id = "incidentGuidance";
    guidance.setAttribute("aria-live", "polite");
    el("signals").after(guidance);
  }
  const lastProbe = d.history.at(-1);
  const steps = [];
  if (!lastProbe || d.stale) steps.push("Check collector availability and deployment logs.");
  else if (lastProbe.code !== 200) steps.push("Inspect health endpoint and recent deployment logs.");
  if (x?.alerts.length) {
    const alerts = x.alerts.join(" ").toLowerCase();
    if (/latency|slow/.test(alerts)) steps.push("Review p95 latency and upstream dependencies.");
    if (/cpu/.test(alerts)) steps.push("Review CPU saturation and worker concurrency.");
    if (/memory|ram/.test(alerts)) steps.push("Review RSS growth and container memory limits.");
    if (!steps.length) steps.push("Inspect the incident timeline and recent probes.");
  }
  guidance.textContent = "Incident triage (rule-based): " + (steps.join(" ") || "No immediate action indicated by current probes.");

  let monitor = el("resourceWarnings");
  if (!monitor) {
    monitor = document.createElement("section");
    monitor.id = "resourceWarnings";
    guidance.after(monitor);
  }
  const heading = document.createElement("strong");
  heading.textContent = "Live resource thresholds";
  monitor.replaceChildren(heading);
  const checks = [
    ["Latency", lastProbe?.ms, 250, "ms"],
    ["CPU", lastProbe?.cpu, 85, "%"],
    ["RSS", lastProbe?.ram, 400, "MiB"],
    ["Probe success", d.count >= 200 ? d.success : null, 99.5, "%"],
  ];
  for (const [label, value, limit, unit] of checks) {
    const row = document.createElement("p");
    const known = !d.stale && Number.isFinite(value);
    const warning = known && (label === "Probe success" ? value < limit : value > limit);
    row.className = known ? (warning ? "bad" : "ok") : "";
    row.textContent = label + ": " + (known ? value + " " + unit + (warning ? " · Threshold exceeded" : " · Within threshold") : "No fresh data / insufficient samples");
    monitor.append(row);
  }
  const note = document.createElement("small");
  note.textContent = "Instantaneous dashboard checks; Prometheus sustained alerts are separate.";
  monitor.append(note);
  let sustained = el("sustainedAlerts");
  if (!sustained) {
    sustained = document.createElement("section");
    sustained.id = "sustainedAlerts";
    sustained.setAttribute("aria-live", "polite");
    monitor.after(sustained);
  }
  const alertHeading = document.createElement("strong");
  alertHeading.textContent = "Sustained alert engine";
  sustained.replaceChildren(alertHeading);
  const alerts = d.sustained_alerts;
  if (!Array.isArray(alerts) || !alerts.length) {
    const row = document.createElement("p");
    row.textContent = Array.isArray(alerts) ? "No pending or firing sustained alerts." : "Alert state unavailable.";
    row.className = Array.isArray(alerts) ? "ok" : "";
    sustained.append(row);
  } else {
    for (const alert of alerts) {
      const row = document.createElement("p");
      row.className = alert.state === "firing" ? "bad" : "";
      row.textContent = alert.id.replaceAll("_", " ") + " · " + alert.severity + " · " + alert.state.toUpperCase() +
        (Number.isFinite(alert.duration_seconds) ? " · " + alert.duration_seconds + "s" : "");
      sustained.append(row);
    }
  }

  let agent = el("incidentAgent");
  if (!agent) {
    agent = document.createElement("section");
    agent.id = "incidentAgent";
    sustained.after(agent);
  }
  const agentTitle = document.createElement("strong");
  agentTitle.textContent = "Incident Agent · read-only rule-based triage";
  agent.replaceChildren(agentTitle);
  const assessment = d.incident_agent;
  const summary = document.createElement("p");
  summary.textContent = assessment ? "Status: " + assessment.status.toUpperCase() + " · No automatic actions" : "Assessment unavailable.";
  agent.append(summary);
  for (const finding of assessment?.findings || []) {
    const row = document.createElement("p");
    row.className = finding.state === "firing" ? "bad" : "";
    row.textContent = finding.hypothesis + " (unverified) · " + finding.state +
      " · Next: " + finding.next_action + " · Verify: " + finding.verification;
    agent.append(row);
  }
  el("explain").hidden = !(d.ai && x?.alerts.length);
  put(
    "trace",
    !x
      ? "Unknown"
      : d.tracing
        ? "OTLP export configured. Check your collector for delivery."
        : "Off · optional OTLP/HTTP export",
  );
}
el("explain").onclick = async () => {
  el("explain").disabled = true;
  put("answer", "Waiting for Ollama…");
  try {
    const res = await fetch("/api/explain", {
      method: "POST",
      headers: { "X-Orbit-Local": "1" },
    });
    if (!res.ok) throw Error();
    put(
      "answer",
      "Model suggestion · " +
        new Date().toLocaleTimeString() +
        " · " +
        (await res.json()).summary,
    );
  } catch {
    put("answer", "Local model unavailable.");
  } finally {
    el("explain").disabled = false;
  }
};
for (const name of ["timeout", "latency", "cpu", "memory"]) {
  const b = document.createElement("button");
  b.textContent = name.toUpperCase();
  b.onclick = async () => {
    try {
      const r = await fetch("/api/scenario/" + name);
      put("result", "Simulation · " + (await r.json()).alerts.join(" "));
    } catch {
      put("result", "Simulation unavailable.");
    }
  };
  el("scenarios").append(b);
}
fetch("/api/configuration")
  .then((r) => r.json())
  .then((d) => {
    put("scale", d.scaling);
    for (const [key, ok] of Object.entries(d.checks)) {
      const line = document.createElement("div");
      line.className = ok ? "ok" : "bad";
      line.textContent = (ok ? "✓ " : "Review · ") + key;
      el("checks").append(line);
    }
  })
  .catch(() => put("scale", "Configuration unavailable."));

const views = {
  overview: "Service overview",
  reliability: "Reliability & incidents",
  infrastructure: "Infrastructure",
  finops: "Cost planning",
};
function navigate() {
  const key = Object.hasOwn(views, location.hash.slice(1))
    ? location.hash.slice(1)
    : "overview";
  for (const id of Object.keys(views)) el(id).hidden = id !== key;
  for (const link of document.querySelectorAll("#tabs a"))
    link.setAttribute(
      "aria-current",
      link.hash === "#" + key ? "page" : "false",
    );
  put("heading", views[key]);
  window.scrollTo(0, 0);
}
window.onhashchange = navigate;
navigate();
function theme(light) {
  document.documentElement.classList.toggle("light", light);
  put("theme", light ? "Dark mode" : "Light mode");
  try {
    localStorage.setItem("orbitTheme", light ? "light" : "dark");
  } catch {}
}
try {
  theme(localStorage.getItem("orbitTheme") === "light");
} catch {}
el("theme").onclick = () =>
  theme(!document.documentElement.classList.contains("light"));
el("print").onclick = () => window.print();
const repo = "https://github.com/Tamas22-cell/orbit-cloud-engineering";
function entry(target, title, detail, cls = "", url) {
  const row = document.createElement("div"),
    label = document.createElement(url ? "a" : "span"),
    value = document.createElement("span");
  row.className = "entry";
  label.textContent = title;
  if (url) label.href = url;
  value.className = cls;
  value.textContent = detail;
  row.append(label, value);
  el(target).append(row);
}
async function actions() {
  try {
    const res = await fetch(
      "https://api.github.com/repos/Tamas22-cell/orbit-cloud-engineering/actions/workflows/ci.yml/runs?branch=main&per_page=3",
      { credentials: "omit", signal: AbortSignal.timeout(10000) },
    );
    if (!res.ok) throw Error();
    const runs = (await res.json()).workflow_runs;
    el("runs").replaceChildren();
    put(
      "ciStatus",
      runs.length
        ? "GitHub Actions · main · checked " + time({ ts: Date.now() / 1000 })
        : "No runs reported on main.",
    );
    for (const r of runs) {
      if (!Number.isSafeInteger(r.id)) continue;
      const result = r.conclusion || r.status;
      entry(
        "runs",
        "#" + r.run_number + " · " + r.head_sha.slice(0, 7),
        result,
        result === "success" ? "ok" : result === "failure" ? "bad" : "",
        repo + "/actions/runs/" + r.id,
      );
    }
  } catch {
    el("runs").replaceChildren();
    put(
      "ciStatus",
      "GitHub data unavailable. Open Actions for the latest results.",
    );
  }
}
async function securityChecks() {
  try {
    const res = await fetch(
      "https://api.github.com/repos/Tamas22-cell/orbit-cloud-engineering/actions/workflows/security.yml/runs?branch=main&per_page=1",
      { credentials: "omit", signal: AbortSignal.timeout(10000) },
    );
    if (!res.ok) throw Error();
    const run = (await res.json()).workflow_runs?.[0];
    el("securityRun").replaceChildren();
    if (!run || !Number.isSafeInteger(run.id)) {
      put("securityStatus", "No security runs reported on main.");
      return;
    }
    const result = run.conclusion || run.status;
    put(
      "securityStatus",
      "Automated dependency and code scan · " +
        new Date(run.updated_at).toLocaleString("en-GB"),
    );
    entry(
      "securityRun",
      "#" + run.run_number + " · " + run.head_sha.slice(0, 7),
      result,
      result === "success" ? "ok" : result === "failure" ? "bad" : "",
      repo + "/actions/runs/" + run.id,
    );
  } catch {
    el("securityRun").replaceChildren();
    put("securityStatus", "GitHub data unavailable. Open Security checks for results.");
  }
}
actions();
securityChecks();
setInterval(() => {
  if (!document.hidden) {
    actions();
    securityChecks();
  }
}, 300000);
const units = { ms: "ms", cpu: "%", ram: "MiB" };
let range = 900,
  key = "ms",
  data = null,
  chosen = null;
function toggle(selector, property, value) {
  for (const b of document.querySelectorAll(selector))
    b.setAttribute(
      "aria-pressed",
      String(b.dataset[property] === String(value)),
    );
}
function clock(ts) {
  return time({ ts });
}
function inspect(i) {
  if (!data) return;
  chosen = i;
  const group = data.operations.series[range][i],
    start = data.asof - range + (i * range) / 60;
  put(
    "detail",
    clock(start) +
      " – " +
      clock(start + range / 60) +
      " · " +
      (group
        ? group.count +
          " checks · " +
          group.errors +
          " failed · Peaks: " +
          group.ms +
          " ms / " +
          group.cpu +
          "% CPU / " +
          group.ram +
          " MiB"
        : "No recorded checks"),
  );
  toggle("#bars button", "index", i);
}
function graph() {
  toggle("#window button", "window", range);
  toggle("#metric button", "key", key);
  const chart = el("chart");
  el("learning").hidden = true;
  chart.replaceChildren();
  el("bars").replaceChildren();
  if (!data) {
    for (const id of ["peak", "latest", "start", "end", "detail"]) put(id, "");
    return;
  }
  const allGroups = data.operations.series[range];
  const first = allGroups.findIndex(Boolean);
  const offset = first < 0 ? 0 : first;
  const groups = allGroups.slice(offset), values = groups.filter(Boolean);
  el("learning").hidden = values.length >= 3;
  put(
    "learning",
    values.length
      ? "Collecting samples · " + range / 60 + "s intervals"
      : "Waiting for the first check",
  );
  const peak = Math.max(0, ...values.map((x) => x[key]));
  put(
    "peak",
    "Interval peak · " + (values.length ? peak + " " + units[key] : "—"),
  );
  put(
    "latest",
    range / 60 + "s intervals · " + values.length + "/60 populated",
  );
  put("start", clock(data.asof - range + offset * range / 60));
  el("bars").style.gridTemplateColumns = `repeat(${groups.length}, minmax(0, 1fr))`;
  put("end", clock(data.asof));
  function shape(tag, attrs) {
    const node = document.createElementNS(chart.namespaceURI, tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    chart.append(node);
  }
  let last = null;
  groups.forEach((g, i) => {
    const b = document.createElement("button");
    b.dataset.index = i + offset;
    b.className = g ? (g.errors ? "fail" : "pass") : "";
    b.title =
      clock(data.asof - range + ((i + offset) * range) / 60) +
      " · " +
      (g ? g[key] + " " + units[key] : "No data");
    b.setAttribute("aria-label", b.title);
    b.onclick = () => inspect(i + offset);
    el("bars").append(b);
    if (!g) {
      last = null;
      return;
    }
    const x = (i + 0.5) * 900 / groups.length,
      y = 160 - (148 * g[key]) / (peak || 1);
    if (last)
      shape("line", {
        x1: last.x,
        y1: last.y,
        x2: x,
        y2: y,
        stroke: "currentColor",
        "stroke-width": 2.5,
      });
    shape("line", {
      x1: x,
      y1: y,
      x2: x,
      y2: 169,
      stroke: "currentColor",
      "stroke-width": 11,
      opacity: 0.13,
    });
    shape("circle", {
      cx: x,
      cy: y,
      r: 3.3,
      fill: g.errors ? "var(--bad)" : "currentColor",
    });
    last = { x, y };
  });
  if (chosen !== null && chosen >= offset) inspect(chosen);
  else
    put(
      "detail",
      "Select a bar to inspect an interval. Chart starts at the first recorded interval; missing samples remain gaps.",
    );
}
for (const b of document.querySelectorAll("#window button"))
  b.onclick = () => {
    range = Number(b.dataset.window);
    chosen = null;
    graph();
  };
for (const b of document.querySelectorAll("#metric button"))
  b.onclick = () => {
    key = b.dataset.key;
    graph();
  };
function render(d) {
  data = d;
  const r = d?.history.at(-1),
    fresh = r && !d.stale,
    good = fresh && r.code === 200;
  put(
    "state",
    !d
      ? "● Disconnected"
      : !r
        ? "Waiting for data"
        : d.stale
          ? "● Stale data"
          : good
            ? "● API online"
            : "● Probe failed",
  );
  el("state").className = good ? "ok" : "bad";
  put(
    "scope",
    !d ? "Connection lost" : d.public ? "Live cloud demo" : "Local instance",
  );
  el("local").hidden = !d || d.public;
  put("stamp", r ? "Last check " + time(r) : "No measurements");
  put("rate", d?.success == null ? "—" : d.success + "%");
  put("count", (d?.count ?? 0) + " checks · 24h");
  put("lat", d?.p95 == null ? "—" : d.p95 + " ms");
  put("cpu", fresh ? r.cpu + "%" : "—");
  put("ram", fresh ? r.ram : "—");
  const ops = d?.operations;
  put(
    "brief",
    ops
      ? ops.incidents + " incidents · " + ops.gaps + " gaps in 24h"
      : "No data",
  );
  for (const [id, max] of [
    ["preview", 2],
    ["timeline", 40],
  ]) {
    el(id).replaceChildren();
    if (!ops?.events.length)
      put(
        id,
        d?.count
          ? "No failures or gaps in recorded samples."
          : "Waiting for samples.",
      );
    for (const e of (ops?.events || []).slice(0, max)) {
      entry(
        id,
        clock(e.start) +
          (e.end ? " – " + clock(e.end) : "") +
          " · " +
          e.kind +
          (e.checks ? " × " + e.checks : ""),
        e.state,
        e.state === "Recovered" ? "ok" : "bad",
      );
    }
  }
  reliability(d || { history: [] });
  let review = el("utilizationReview");
  if (!review) {
    review = document.createElement("section");
    review.id = "utilizationReview";
    el("finops").prepend(review);
  }
  const title = document.createElement("strong");
  title.textContent = "Observed resource utilization · 24h";
  review.replaceChildren(title);
  const u = d?.utilization_review;
  const line = document.createElement("p");
  line.textContent = !u ? "Telemetry unavailable." : u.status === "insufficient_data"
    ? "Collecting representative samples · " + u.samples + " samples · " + u.coverage + "% coverage."
    : "Process CPU p95: " + u.cpu_p95 + "% · RSS p95: " + u.rss_p95_mib + " MiB · Peak RSS: " + u.rss_peak_mib + " MiB · Coverage: " + u.coverage + "%.";
  review.append(line);
  if (u?.guidance) {
    const advice = document.createElement("p");
    advice.textContent = u.guidance + " No automatic resizing or billing changes.";
    review.append(advice);
  }
  graph();
}
let busy = false;
async function refresh() {
  if (busy) return;
  busy = true;
  el("refresh").disabled = true;
  try {
    const res = await fetch("/api/status", {
      cache: "no-store",
      signal: AbortSignal.timeout(12000),
    });
    if (!res.ok) throw Error();
    render(await res.json());
  } catch {
    render(null);
  } finally {
    busy = false;
    el("refresh").disabled = false;
  }
}
el("refresh").onclick = refresh;
refresh();
setInterval(() => {
  if (!document.hidden) refresh();
}, 15000);
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) refresh();
});
const nodes = {
  Browser:
    "Reads the Orbit API. Cost inputs and calculations stay in this browser.",
  FastAPI:
    "Collects internal health checks at 15-second intervals and serves the dashboard.",
  SQLite:
    "Keeps up to 24 hours of probes. A cloud restart can remove local history.",
  Prometheus:
    "Optional Docker Compose service on port 9090. Scrapes /metrics in local mode only.",
  Grafana:
    "Optional local dashboard on port 3000. Queries Prometheus for process metrics.",
};
for (const b of document.querySelectorAll(".map button"))
  b.onclick = () => {
    toggle(".map button", "node", b.dataset.node);
    put("info", nodes[b.dataset.node]);
  };
document.querySelector('[data-node="FastAPI"]').click();
const vendors = ["AWS", "Azure", "Google Cloud"],
  money = (n) =>
    n.toLocaleString("en-GB", { style: "currency", currency: "EUR" });
vendors.forEach((v, i) => {
  const row = document.createElement("div");
  row.className = "quote";
  const name = document.createElement("b");
  name.textContent = v;
  row.append(name);
  for (const [title, field] of [
    ["EUR / hour", "price"],
    ["Fixed EUR", "fixed"],
  ]) {
    const label = document.createElement("label"),
      input = document.createElement("input");
    label.textContent = title;
    input.type = "number";
    input.min = "0";
    input.max = "100000000";
    input.step = "any";
    input.id = field + i;
    input.setAttribute("aria-label", v + " " + title);
    if (field === "fixed") input.value = "0";
    label.append(input);
    row.append(label);
  }
  const output = document.createElement("output");
  output.id = "total" + i;
  row.append(output);
  el("quotes").append(row);
});
function calculate() {
  const h = el("hours").valueAsNumber,
    n = el("units").valueAsNumber,
    idle = el("idle").valueAsNumber;
  const valid =
    [...document.querySelectorAll('#finops input[type="number"]')].every(
      (x) => x.validity.valid && (x.id.startsWith("price") || x.value !== ""),
    ) &&
    idle <= h &&
    n <= 1000000;
  const totals = [];
  vendors.forEach((v, i) => {
    const p = el("price" + i).valueAsNumber,
      cost = h * n * p + el("fixed" + i).valueAsNumber;
    put("total" + i, valid && Number.isFinite(cost) ? money(cost) : "—");
    if (valid && Number.isFinite(cost))
      totals.push({ v, cost, saved: p * idle * n });
  });
  totals.sort((a, b) => a.cost - b.cost);
  put(
    "estimate",
    !valid
      ? "Check the inputs. Idle hours cannot exceed billed hours."
      : totals.length < 2
        ? "Enter at least two hourly rates to compare."
        : totals[0].cost === totals[1].cost
          ? "The lowest estimates are tied."
          : "Lowest estimate: " +
            totals[0].v +
            " · " +
            money(totals[1].cost - totals[0].cost) +
            " below the next quote.",
  );
  put(
    "savings",
    totals.length
      ? "Potential savings from removing idle hours: " +
          totals.map((t) => t.v + " " + money(t.saved)).join(" · ")
      : "",
  );
}
for (const field of document.querySelectorAll('#finops input[type="number"]'))
  field.oninput = calculate;
calculate();


const comparison = document.createElement("section");
comparison.id = "planComparison";
comparison.setAttribute("aria-live", "polite");
el("savings").after(comparison);
let baseline = null;

function compareEstimate() {
  comparison.replaceChildren();
  if (!baseline) return;
  let draft;
  try {
    draft = validatePlan(readPlan()).values;
  } catch {
    return;
  }
  const heading = document.createElement("strong");
  heading.textContent = "Saved vs current estimate";
  comparison.append(heading);
  const amount = (values, i) => values["price" + i] === "" ? null :
    Number((values.hours * values.units * values["price" + i] +
      Number(values["fixed" + i])).toFixed(2));
  vendors.forEach((vendor, i) => {
    const before = amount(baseline, i), after = amount(draft, i);
    if (before === null && after === null) return;
    const row = document.createElement("p");
    const format = (n) => n === null ? "No quote" : money(n);
    const delta = before === null || after === null ? "" :
      before === after ? " · unchanged" :
      " · " + money(Math.abs(after - before)) + (after < before ? " less" : " more");
    row.textContent = vendor + ": " + format(before) + " → " + format(after) + delta;
    comparison.append(row);
  });
  comparison.hidden = comparison.childElementCount === 1;
}

const planKey = "orbitCostPlanV1";
const planFields = [
  "hours", "units", "idle",
  ...vendors.flatMap((_, i) => ["price" + i, "fixed" + i]),
];
function readPlan() {
  return {
    version: 1,
    values: Object.fromEntries(planFields.map((id) => [id, el(id).value])),
  };
}
function validatePlan(plan) {
  if (!plan || plan.version !== 1 || !plan.values || typeof plan.values !== "object")
    throw Error("Unsupported plan format.");
  for (const id of planFields) {
    const value = plan.values[id];
    if (typeof value !== "string" || value.length > 40 ||
        (value === "" && !id.startsWith("price")))
      throw Error("Missing or invalid plan values.");
    const input = el(id).cloneNode();
    input.value = value;
    if (input.value !== value || !input.validity.valid ||
        (value !== "" && !Number.isFinite(input.valueAsNumber)))
      throw Error("Invalid plan values.");
  }
  if (Number(plan.values.idle) > Number(plan.values.hours) ||
      Number(plan.values.units) > 1000000)
    throw Error("Check billed hours, idle hours and instance count.");
  return plan;
}
function applyPlan(plan) {
  validatePlan(plan);
  for (const id of planFields) el(id).value = plan.values[id];
  calculate();
  compareEstimate();
}
el("savePlan").onclick = () => {
  try {
    const plan = validatePlan(readPlan());
    localStorage.setItem(planKey, JSON.stringify(plan));
    baseline = plan.values;
    compareEstimate();
    put("planStatus", "Saved on this device. The plan will return after reload.");
  } catch {
    put("planStatus", "Could not save. Check the inputs and browser storage permissions.");
  }
};
el("exportPlan").onclick = () => {
  try {
    const plan = validatePlan(readPlan());
    const url = URL.createObjectURL(new Blob(
      [JSON.stringify(plan, null, 2)], { type: "application/json" },
    ));
    const link = document.createElement("a");
    link.href = url;
    link.download = "orbit-cost-plan.json";
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    put("planStatus", "Plan exported. Keep the file to restore on another device.");
  } catch {
    put("planStatus", "Check the inputs before exporting.");
  }
};
el("importPlan").onchange = async (event) => {
  const file = event.target.files?.[0];
  if (!file) return;
  try {
    if (file.size > 16384) throw Error("Plan file is too large.");
    const plan = validatePlan(JSON.parse(await file.text()));
    applyPlan(plan);
    put("planStatus", "Plan imported. Choose Save on this device to keep it after reload.");
  } catch {
    put("planStatus", "Could not import this plan. Current values were kept.");
  } finally {
    event.target.value = "";
  }
};
for (const id of planFields) {
  el(id).addEventListener("input", compareEstimate);
  el(id).addEventListener("input", () =>
    put("planStatus", "Changes are not saved yet. Choose Save on this device."),
  );
}
try {
  const saved = localStorage.getItem(planKey);
  if (saved) {
    const restored = validatePlan(JSON.parse(saved));
    baseline = restored.values;
    applyPlan(restored);
    put("planStatus", "Saved plan restored from this device.");
  }
} catch {
  put("planStatus", "Saved plan could not be restored. Default values are shown.");
}


// Planning guidance only; never provisions resources or requests credentials.
const cloudPlans = {
  aws: "EKS · ECR image registry · EBS CSI for zonal persistent storage · EKS Pod Identity · CloudWatch or managed Prometheus.",
  azure: "AKS · Azure Container Registry · Azure Disk CSI · Microsoft Entra Workload ID · Azure Monitor or managed Prometheus.",
  gcp: "GKE · Artifact Registry · Persistent Disk CSI · Workload Identity Federation · Cloud Monitoring or managed Prometheus."
};
function renderCloudPlan() {
  put("cloudPlan", cloudPlans[el("cloudTarget").value] || "Select a provider.");
}
el("cloudTarget").addEventListener("change", renderCloudPlan);
renderCloudPlan();
