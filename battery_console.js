async function refresh() {
  const status = document.getElementById("status");
  const cards = document.getElementById("cards");
  try {
    const response = await fetch("/api/battery", {cache:"no-store"});
    if (!response.ok) throw new Error("Unavailable");
    const data = await response.json();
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
        "Incident: " + (c.stale ? "No recent observation" : c.latest.state === "healthy" ? "None detected" : "Check upstream component")
      ];
      for (const line of lines) {
        const p = document.createElement("p"); p.textContent = line; card.append(p);
      }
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
    status.textContent = "Report: " + new Date(data.asof * 1000).toLocaleString();
  } catch {
    cards.replaceChildren();
    status.textContent = "Monitoring report unavailable";
  } finally { setTimeout(refresh, 15000); }
}
refresh();