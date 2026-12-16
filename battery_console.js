let hours = 1;
let lastReport = null;
function plot(card, c, now) {
  const span = hours * 3600;
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns,"svg");
  svg.setAttribute("viewBox","0 0 320 150");
  svg.setAttribute("width","100%");
  svg.setAttribute("role","img");
  svg.setAttribute("aria-label","Selected time range response latency; failed checks in red");
  const add = (tag, attrs, value) => {
    const e = document.createElementNS(ns,tag);
    for (const [k,v] of Object.entries(attrs)) e.setAttribute(k,v);
    if(value !== undefined) e.textContent=value;
    svg.append(e); return e;
  };
  const rows = (c.history || []).filter(r=>Number.isFinite(r.latency_ms)&&Number.isFinite(r.checked_at)&&r.checked_at>=now-span&&r.checked_at<=now);
  const max = Math.max(100, ...rows.map(r=>r.latency_ms));
  const x = r=>42+268*Math.max(0,Math.min(1,(r.checked_at-now+span)/span));
  const y = r=>116-100*r.latency_ms/max;
  for(const fraction of [0,.5,1]){
    const yy=116-100*fraction;
    add("line",{x1:42,y1:yy,x2:310,y2:yy,stroke:"#435365"});
    add("text",{x:38,y:yy+4,fill:"#aab8c6","font-size":10,"text-anchor":"end"},Math.round(max*fraction));
  }
  add("text",{x:42,y:138,fill:"#aab8c6","font-size":11},"-"+hours+"h");
  add("text",{x:310,y:138,fill:"#aab8c6","font-size":11,"text-anchor":"end"},"Now");
  let previous=null;
  for(const r of rows){
    if(previous && r.state==="healthy" && previous.state==="healthy" && r.checked_at-previous.checked_at<=420)
      add("line",{x1:x(previous),y1:y(previous),x2:x(r),y2:y(r),stroke:"#38bdf8","stroke-width":1.5});
    add("circle",{cx:x(r),cy:y(r),r:2.5,fill:r.state==="healthy"?"#38bdf8":"#fb7185"});
    previous=r;
  }
  if(!rows.length) add("text",{x:175,y:70,fill:"#aab8c6","text-anchor":"middle","font-size":12},"Waiting for samples");
  const label=document.createElement("p");label.textContent=hours+"h latency (ms) · red = failed check";card.append(label,svg);
}
async function refresh() {
  const status = document.getElementById("status");
  const cards = document.getElementById("cards");
  try {
    const response = await fetch("api/battery", {cache:"no-store"});
    if (!response.ok) throw new Error("Unavailable");
    const data = await response.json();
    lastReport = data;
    render(data);
  } catch {
    lastReport = null;
    cards.replaceChildren();
    status.textContent = "Monitoring report unavailable";
  } finally { setTimeout(refresh, 15000); }
}
function render(data) {
    const cards = document.getElementById("cards");
    const status = document.getElementById("status");
    const items = data.components.map(c => {
      const card = document.createElement("article");
      const heading = document.createElement("h2");
      heading.textContent = c.component;
      card.append(heading);
      const lines = [
        c.stale ? "STALE / WAITING" : c.latest.state.toUpperCase(),
        "Latency: " + (c.latest ? c.latest.latency_ms + " ms" : "—"),
        "Observed success: " + (c.success_percent === null ? "—" : c.success_percent + "%"),
        "Samples: " + c.samples,
        "Incident: " + ((data.incidents || []).filter(i => i.component === c.component).map(i => i.severity.toUpperCase() + ": " + i.reason).join("; ") || "None detected")
      ];
      for (const line of lines) {
        const p = document.createElement("p"); p.textContent = line; card.append(p);
      }
      card.firstElementChild.style.color = c.stale ? '#fbbf24' : c.latest.state === 'healthy' ? '#4ade80' : '#fb7185';
      plot(card,c,data.asof);
      return card;
    });
    cards.replaceChildren(...items);
    const alerts = document.createElement("article");
    const title = document.createElement("h2");
    title.textContent = "Active incidents";
    alerts.append(title);
    for (const incident of data.incidents) {
      const p = document.createElement("p");
      p.textContent = incident.severity.toUpperCase() + " | " + incident.component + " | " + incident.reason;
      alerts.append(p);
    }
    if (!data.incidents.length) {
      const p = document.createElement("p");
      p.textContent = "No active incidents detected";
      alerts.append(p);
    }
    cards.append(alerts);
    const analysis = document.createElement("article");
    const analysisTitle = document.createElement("h2");
    analysisTitle.textContent = "Incident analysis · rule-based";
    analysis.append(analysisTitle);
    for (const item of data.analysis || []) {
      const p = document.createElement("p");
      p.textContent = item.component + " | " + item.hypothesis + " | " + item.evidence + " | Next: " + item.next_action;
      analysis.append(p);
    }
    if (!(data.analysis || []).length) {
      const p = document.createElement("p"); p.textContent = "No active incidents to analyze."; analysis.append(p);
    }
    cards.append(analysis);
    const notifications = document.createElement("article");
    const heading = document.createElement("h2");
    heading.textContent = "Automatic dashboard alerts";
    notifications.append(heading);
    for (const alert of data.alerts || []) {
      const p = document.createElement("p");
      p.textContent = alert.severity.toUpperCase() + " | " + alert.component + " | " + alert.reason + " | Consecutive failures: " + alert.consecutive_failures;
      notifications.append(p);
    }
    if (!(data.alerts || []).length) {
      const p = document.createElement("p"); p.textContent = "No active alerts"; notifications.append(p);
    }
    cards.append(notifications);
    status.textContent = "Report: " + new Date(data.asof * 1000).toLocaleString();
}
document.getElementById("range").addEventListener("change", e => {
  hours = [1,6,24].includes(Number(e.target.value)) ? Number(e.target.value) : 1;
  if(lastReport) render(lastReport);
});
refresh();