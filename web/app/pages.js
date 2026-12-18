/* KAAN web app — pages.
   Each page has mount(arg), which returns its frame once, and update(arg, tick), which fills the live regions.
   Regions are written through put(), so a region that has not changed is never touched (no flicker, no lost focus). */
"use strict";

const PAGES = {};
const page = (key, def) => (PAGES[key] = Object.assign({ key, every: 1 }, def));
const pageHead = (title, sub, actions = "", back = "") =>
  `<div class="page-h"><div>${back}<h1>${title}</h1>${sub ? `<p>${sub}</p>` : ""}</div>${actions ? `<div class="actions">${actions}</div>` : ""}</div>`;
const extBtn = (href, label, ico, cls = "secondary") => `<a class="btn ${cls}" href="${href}" target="_blank" rel="noopener">${icon(ico)}${esc(label)}</a>`;
const back = (href, label) => `<a class="backlink" href="${href}">${icon("left")}${esc(label)}</a>`;
const sk = (h = 120) => `<div class="sk" style="height:${h}px"></div>`;

Object.assign(S.ui, {
  m: { q: "", f: "all", view: store.get("mview", "grid") },
  a: { view: "open", grp: "all" },
  lq: "", lall: false, week: null, mdTab: "power", mdOpened: new Set(), intTab: "site",
});

/* ================================================================== shared: alert cards */
function alertCard(a, o = {}) {
  const idle = IDLE.includes(a.kind);
  const cost = a.cost ? pill(`${rs(a.cost)} ${a.cost_unit === "week" ? "a week" : a.cost_unit === "month" ? "a month to save" : "if left on"}`, idle ? "bad" : "warn") : "";
  const opened = S.open.has(a.id) || S.ui.openAll;
  return `<article class="card alert-card ${esc(a.severity)}">
    <div class="meta"><span class="sev ${esc(a.severity)}">${icon(a.group === "health" ? "activity" : "zap")}</span>
      ${o.noMotor ? "" : `<a href="#/motors/${esc(a.asset_id)}"><b>${esc(a.asset_id)}</b> · ${esc(a.name)}</a><span>·</span>`}
      <span>${esc(a.when)}</span>${cost}${a.ack_by ? pill("Confirmed by " + a.ack_by + ", waiting for the meter", "blue") : ""}</div>
    <h3>${esc(a.title)}</h3>
    <p class="body">${esc(a.body)}</p>
    <p class="do">${icon("chev")}<span>${esc(a.action)}</span></p>
    <div class="row"><button class="btn primary" data-ack="${a.id}" ${a.ack_by ? "disabled" : ""}>${icon("check")}${esc(idle ? t("doneOff") : t("done"))}</button></div>
    ${a.steps && a.steps.length ? `<details data-det="${a.id}" ${opened ? "open" : ""}><summary>${icon("chev")}${esc(t("fix"))}</summary><ol>${a.steps.map((s) => `<li>${esc(s)}</li>`).join("")}</ol></details>` : ""}
  </article>`;
}
function histItem(a) {
  const st = { acted: ["Saved " + rs(a.saved_rupees), "ok"], missed: [`Missed, ${f1(a.wasted_kwh)} kWh wasted`, "bad"],
    unconfirmed: ["Stopped, nobody confirmed", "warn"], done: ["Done", "blue"], resolved: ["Cleared by itself", ""], open: ["Open", "warn"] }[a.status] || [a.status, ""];
  return `<li><span class="sev ${esc(a.severity)}">${icon(a.group === "health" ? "activity" : "zap")}</span>
    <div class="grow"><div class="t">${esc(a.title)}</div><div class="s">${esc(a.when)}${a.ack_by ? ", confirmed by " + esc(a.ack_by) : ""}</div></div>${pill(st[0], st[1])}</li>`;
}

/* ================================================================== overview */
const ROLE_TILES = {
  owner: [["#/reports", "file", "blue", "Weekly report", "Energy, output, waste and savings, week by week"], ["#/savings", "shield", "green", "Savings ledger", "Every rupee, with who acted and what the meter saw"], ["share", "share", "amber", "Share this week", "A message for a partner or the bank"], ["#/opportunities", "trend", "cyan", "Upgrade leads", "Motors worth a drive or a better motor"]],
  supervisor: [["/floor", "monitor", "amber", "Open the wall screen", "Large type for a TV on the shop floor"], ["#/floor", "lock", "blue", "Lock-up check", "What is still running at closing time"], ["#/alerts", "bell", "red", "Alerts", "What needs hands now"], ["#/notifications", "msg", "cyan", "Text messages", "Who gets which alerts by SMS"]],
  technician: [["#/alerts", "bell", "red", "Open alerts", "With fix steps for each one"], ["#/motors", "motor", "blue", "Motors", "Health, vibration and power per motor"], ["/labels", "qr", "amber", "Print motor labels", "Scan a label to open that motor"], ["#/devices", "cpu", "cyan", "Devices", "Which nodes report, battery levels"]],
  installer: [["#/install", "zap", "blue", "Installation check", "Every CT and node, what is wrong, how to fix it"], ["/labels", "qr", "amber", "Print motor labels", "With the Wi-Fi card for phones"], ["/commission", "file", "green", "Certificate", "What was checked and signed"], ["#/devices", "cpu", "cyan", "Devices", "Node signal and battery"]],
  auditor: [["#/savings", "shield", "green", "Savings ledger", "Hash-chained, row by row"], ["/report", "file", "blue", "Verification report", "Printable, for an auditor or lender"], ["/api/ledger.csv", "down", "cyan", "Download the ledger", "CSV, to check with your own tools"], ["#/reports", "calendar", "amber", "Weekly reports", "Baseline weeks and every week since"]],
};
function tiles(role) {
  const list = ROLE_TILES[role] || ROLE_TILES.owner;
  return `<div class="tiles">${list.map(([href, ico, tone, b, s]) => {
    const inner = `<span class="ico ${tone}">${icon(ico)}</span><span><b>${esc(b)}</b><span>${esc(s)}</span></span>`;
    if (href === "share") return `<button class="tile" data-share>${inner}</button>`;
    const ext = href.startsWith("/") ? ` target="_blank" rel="noopener"` : "";
    return `<a class="tile" href="${href}"${ext}>${inner}</a>`;
  }).join("")}</div>`;
}
function payCard(p) {
  if (!p) return "";
  const v = clamp(p.pct || 0, 0, 100);
  const pace = p.per_month_rs == null ? "Counting starts after the two-week baseline: until then nothing has been changed, so nothing has been saved."
    : `At this month's pace KAAN saves ${rs(p.per_month_rs)} a month, ${rs(p.net_month_rs)} after the subscription. ` +
      (p.paid_back ? "The kit has paid for itself." : p.paid_off_by ? `At that pace the kit is paid off by <b>${esc(p.paid_off_by)}</b>.` : "At that pace it does not pay off yet: the savings come from acting on alerts.");
  return card(t("payTitle"), `
    <div class="between"><div><div class="val num" style="font:700 30px var(--font-display);color:var(--ok)">${rs(p.saved_rs)}</div>
      <div class="note">saved and proven, against ${rs(p.spent_rs)} spent so far</div></div>
      ${ring(v, { size: 72, sw: 8, suffix: "%", color: p.paid_back ? "var(--ok)" : "var(--accent)", label: n0(v) + " percent paid back" })}</div>
    <div class="bar mt12 ${p.paid_back ? "ok" : ""}"><i style="width:${v}%"></i></div>
    <dl class="kv mt12"><dt>Kit</dt><dd>${rs(p.kit_rs)}</dd><dt>Subscription so far <span class="muted small">(${rs(p.sub_month_rs)} a month)</span></dt><dd>${rs(p.sub_to_date_rs)}</dd></dl>
    <p class="note mt8">${pace}</p>`,
  { ico: "rupee", right: pill(p.paid_back ? "Paid off" : n0(v) + "% paid back", p.paid_back ? "ok" : v >= 50 ? "warn" : "blue"),
    foot: `<span>From the ledger and the kit price in the site file</span><a class="btn sm ghost" href="#/savings">See the ledger ${icon("chev")}</a>` });
}

page("overview", {
  group: "operate", ico: "home",
  mount() {
    return pageHead(`<span id="ov-title">${esc(t("overview"))}</span>`, `<span id="ov-sub"></span>`,
      `<button class="btn secondary" data-share>${icon("share")}${esc(t("share"))}</button>${extBtn("/floor", "Floor screen", "monitor", "primary")}`) +
      `<div id="ov-phase" style="margin-bottom:16px"></div>
       <div class="grid g4" id="ov-kpi">${sk(108).repeat(4)}</div>
       <div class="grid g-main mt16"><div id="ov-power">${sk(300)}</div><div id="ov-pay">${sk(300)}</div></div>
       <div class="grid g2 mt16"><div id="ov-leaks"></div><div id="ov-actions"></div></div>
       <div class="grid g-main mt16"><div id="ov-daily"></div><div id="ov-fleet"></div></div>
       <section class="mt24"><div class="between" style="margin-bottom:10px"><h2 style="font-size:15px" id="ov-tiles-h"></h2><button class="btn sm ghost" data-role-pick>Switch workspace</button></div><div id="ov-tiles"></div></section>`;
  },
  update() {
    const o = S.ov; if (!o) return;
    const k = o.kpi, tm = o.time, live = tm.phase === "live", bd = tm.baseline_days, unit = o.site.unit.replace(/s$/, "");
    put("#ov-title", esc(t("hello")) + (S.who ? ", " + esc(S.who) : ""));
    put("#ov-sub", `${esc(o.site.name)} · ${esc(tm.date)}, ${esc(tm.hhmm)} · ${tm.mode === "production" ? "in production" : tm.mode === "break" ? "on a break" : "plant shut"}`);
    let ph;
    if (!live) ph = `<div class="callout">${icon("info")}<div><b>Baseline: day ${Math.min(tm.day, bd)} of ${bd}. KAAN is listening.</b> Nothing changes for two weeks, so every later saving is measured against this plant's own normal. So far, motors running with nothing to do cost about ${rs(k.waste_week_rs)} a week.</div></div>`;
    else if (!k.saved_rs) ph = `<div class="callout">${icon("info")}<div><b>Baseline set.</b> The first savings appear when someone acts on an alert and the meter confirms it.</div></div>`;
    else ph = `<div class="callout ok">${icon("checkc")}<div><b>${rs(k.saved_rs)} saved and proven since day ${bd + 1}.</b> Energy per ${esc(unit)} stands at ${f1(k.sec_index)} against a baseline of 100. Every rupee traces to a ledger row: an alert, a person who acted, and a meter that saw it.</div></div>`;
    put("#ov-phase", ph);
    const idx = k.sec_index;
    put("#ov-kpi",
      stat("Plant power now", `${f1(k.total_kw)}<small>kW</small>`, `${n0(k.today_kwh)} kWh today · ${rs(k.today_rs)}`, { ico: "zap", tone: "blue" }) +
      stat(`Energy per ${unit}, verified`, live ? `${f1(idx)}<small>baseline 100</small>` : `100<small>measuring</small>`,
        live ? (idx != null && idx < 100 ? `${f1(100 - idx)}% less energy for the same output` : "No verified saving yet") : (k.sec ? `${f1(k.sec, 2)} kWh per ${esc(unit)} so far` : "Waiting for production counts"), { ico: "activity", tone: "cyan" }) +
      stat(live ? "Waste in a baseline week" : "Waste per week, so far", rs(k.waste_week_rs), `${n0(k.waste_week_kwh)} kWh running with nothing to do`, { ico: "warn", tone: "red", vcls: "bad" }) +
      stat("Saved, verified", rs(k.saved_rs), live ? `${n0(k.saved_kwh)} kWh · ${f1(k.saved_tco2, 2)} t CO₂ · ${n0(k.ledger_rows)} ledger rows` : `Starts on day ${bd + 1}, after the baseline`, { ico: "shield", tone: "green", vcls: "good" }));
    put("#ov-power", card("Plant power, last 24 hours",
      lineChart(o.series.kw, { modes: o.series.mode, unit: "kW", label: "Plant power over the last 24 hours" }) +
      `<div class="legend"><span><i style="background:var(--band-break);outline:1px solid var(--warn)"></i>Break</span><span><i style="background:var(--band-shut);outline:1px solid var(--border-strong)"></i>Plant shut</span><span><i style="background:var(--chart-1)"></i>Total kW</span></div>`,
      { ico: "zap", right: `<span class="num" style="font:700 20px var(--font-display)">${f1(k.total_kw)} kW</span>` }));
    put("#ov-pay", payCard(o.payback));
    const leaks = k.leaks || [], top = Math.max(...leaks.map((l) => l.rupees), 1);
    const leakHtml = leaks.length ? `<ul class="list">${leaks.map((l) => `<li><a class="li leak" style="display:grid" href="#/motors/${esc(l.asset_id)}"><span class="t">${esc(l.name)}</span><b>${rs(l.rupees)}</b><span class="bar thin bad"><i style="width:${((l.rupees / top) * 100).toFixed(0)}%"></i></span></a></li>`).join("")}
      ${k.leaks_other.n ? `<li><span class="grow muted">${k.leaks_other.n} other motors</span><b class="num">${rs(k.leaks_other.rupees)}</b></li>` : ""}</ul>`
      : emptyState("No waste found yet", "No motor has run with nothing to do so far.");
    put("#ov-leaks", card("Where the money leaked", leakHtml, { ico: "rupee", flush: true,
      sub: live ? "A baseline week, line by line. The monthly bill shows one total." : "Per week so far, line by line.",
      foot: leaks.length ? `<span>Total a week, ${k.leaks_total.n} motors</span><b class="num" style="color:var(--text)">${rs(k.leaks_total.rupees)}</b>` : "" }));
    const acts = (o.actions || []).length ? `<ul class="list">${o.actions.map((a) => `<li><span class="sev ${a.alert_id ? "warn" : "info"}">${icon(a.alert_id ? "wrench" : "clock")}</span><div class="grow"><div class="t">${esc(a.title)}</div><div class="s">${esc(a.sub)}</div></div>${a.alert_id ? `<a class="btn sm ghost" href="#/alerts">${esc(t("open"))}</a>` : ""}</li>`).join("")}</ul>`
      : emptyState("Nothing to do yet", "KAAN ranks actions once it has seen a few days of running.", "clock");
    put("#ov-actions", card("Today's actions", acts, { ico: "checkc", flush: true, sub: "Habits worth changing, then the open alerts that matter most." }));
    put("#ov-daily", card("Day by day", barChart(o.daily, { label: "Wasted and saved energy by day" }) +
      `<div class="legend"><span><i style="background:var(--chart-3)"></i>Ran with nothing to do (kWh)</span><span><i style="background:var(--chart-2)"></i>Saved, verified (kWh)</span></div>`, { ico: "calendar" }));
    const A = o.assets, cnt = { run: 0, idle: 0, off: 0 };
    A.forEach((a) => cnt[a.state]++);
    const need = A.filter((a) => a.open_alerts || (a.health != null && a.health < 85) || a.anomaly >= 50 || a.state === "idle").slice(0, 6);
    const w = (n) => ((n / Math.max(A.length, 1)) * 100).toFixed(1);
    put("#ov-fleet", card("Motor fleet", `
      <div class="between"><div><span class="num" style="font:700 26px var(--font-display)">${A.length}</span> <span class="muted">motors, ${f1(o.site.connected_kw)} kW connected</span></div></div>
      <div class="bar mt12" style="display:flex;gap:2px;background:transparent"><i style="width:${w(cnt.run)}%;background:var(--ok)"></i><i style="width:${w(cnt.idle)}%;background:var(--warn)"></i><i style="width:${w(cnt.off)}%;background:var(--surface-3)"></i></div>
      <div class="legend"><span><i style="background:var(--ok)"></i>${cnt.run} running</span><span><i style="background:var(--warn)"></i>${cnt.idle} with nothing to do</span><span><i style="background:var(--surface-3)"></i>${cnt.off} off</span></div>
      <h3 class="mt16" style="font-size:13px;color:var(--text-3);font-weight:600">Needs a look</h3>
      ${need.length ? `<ul class="list" style="margin:4px -18px 0">${need.map((a) => `<li><a class="li" href="#/motors/${esc(a.id)}"><span class="tag ${a.state}"><span class="live"></span>${esc(a.id)}</span><span class="grow"><span class="t">${esc(a.name)}</span><br><span class="s">${[a.open_alerts ? a.open_alerts + " open alert" + (a.open_alerts > 1 ? "s" : "") : "", a.state === "idle" ? "running with nothing to do" : "", a.health != null && a.health < 85 ? "health " + n0(a.health) : "", a.anomaly >= 50 ? "unusual draw" : ""].filter(Boolean).join(" · ")}</span></span>${icon("chev")}</a></li>`).join("")}</ul>`
        : `<p class="note mt8">All motors look normal.</p>`}`,
    { ico: "motor", foot: `<span></span><a class="btn sm ghost" href="#/motors">All motors ${icon("chev")}</a>` }));
    put("#ov-tiles-h", S.role ? `Shortcuts for the ${esc(ROLES[S.role].label.toLowerCase())}` : "Shortcuts");
    put("#ov-tiles", tiles(S.role));
  },
});

/* ================================================================== motors */
const MF = { all: ["All", () => true], run: ["Running", (a) => a.state === "run"], idle: ["Idle", (a) => a.state === "idle"], off: ["Off", (a) => a.state === "off"],
  alerts: ["With alerts", (a) => a.open_alerts > 0], health: ["Health-monitored", (a) => a.critical] };
function motorChips(m) {
  const c = [];
  if (m.state === "idle") c.push(pill("Running with nothing to do", "warn", true));
  if (m.health != null) c.push(pill(`Health ${n0(m.health)}${m.zone ? " · zone " + m.zone : ""}`, healthTone(m.health)));
  if (m.anomaly >= 50) c.push(pill("Unusual draw, score " + n0(m.anomaly), "warn"));
  if (m.open_alerts) c.push(pill(m.open_alerts + " open alert" + (m.open_alerts > 1 ? "s" : ""), "bad"));
  return c.join("");
}
function motorsList() {
  const o = S.ov; if (!o) return;
  const u = S.ui.m, q = u.q.trim().toLowerCase(), A = o.assets;
  put("#m-sub", `${A.length} motors · ${f1(o.site.connected_kw)} kW connected · ${A.filter((a) => a.state !== "off").length} running now. Energy is metered on every motor; the ${A.filter((a) => a.critical).length} critical ones also carry a health node.`);
  put("#m-filters", Object.entries(MF).map(([k, [l, f]]) => `<button data-mf="${k}" aria-pressed="${u.f === k}">${l} <span class="c">${A.filter(f).length}</span></button>`).join(""));
  put("#m-view", `<button data-mv="grid" aria-pressed="${u.view === "grid"}" aria-label="Cards">${icon("grid")}</button><button data-mv="table" aria-pressed="${u.view === "table"}" aria-label="Table">${icon("list")}</button>`);
  const list = A.filter(MF[u.f][1]).filter((a) => !q || `${a.id} ${a.name} ${a.location || ""} ${a.panel} ${a.kind}`.toLowerCase().includes(q));
  if (!list.length) return put("#m-list", `<div class="card">${emptyState("No motors match", "Try another filter or search.", "search")}</div>`);
  if (u.view === "table") {
    return put("#m-list", `<div class="card">${table(["Motor", "Where", "State", { t: "kW", r: 1 }, { t: "Load", r: 1 }, { t: "PF", r: 1 }, { t: "Today kWh", r: 1 }, "Health", "Alerts"],
      list.map((m) => `<tr class="click" data-href="#/motors/${esc(m.id)}"><td><a href="#/motors/${esc(m.id)}"><b>${esc(m.id)}</b></a> ${esc(m.name)}</td><td class="muted">${esc(m.location || "–")}</td>
        <td>${pill(stateWord(m.state), stateTone[m.state], true)}</td><td class="r">${m.state === "off" ? "–" : f1(m.kw)}</td><td class="r">${m.state === "off" ? "–" : pct(m.load_pct)}</td><td class="r">${m.state === "off" ? "–" : f1(m.pf, 2)}</td>
        <td class="r">${f1(m.today_kwh)}</td><td>${m.health == null ? '<span class="muted">–</span>' : pill(n0(m.health) + (m.zone ? " · " + m.zone : ""), healthTone(m.health))}</td><td>${m.open_alerts ? pill(String(m.open_alerts), "bad") : '<span class="muted">0</span>'}</td></tr>`))}</div>`);
  }
  put("#m-list", `<div class="mgrid">${list.map((m) => `<a class="card mcard" href="#/motors/${esc(m.id)}">
    <div class="top1"><span class="tag ${m.state}"><span class="live"></span>${esc(m.id)}</span>
      <div style="flex:1;min-width:0"><div class="nm">${esc(m.name)}</div><div class="loc">${esc(m.location || "")}${m.location ? " · " : ""}${esc(m.panel)}${m.critical ? " · health node" : ""}</div></div>
      ${m.health != null ? ring(m.health, { size: 40, sw: 4, label: "Health " + n0(m.health) }) : ""}</div>
    <div class="kwrow"><span class="kw">${m.state === "off" ? `<span class="muted">${esc(t("off"))}</span>` : `${f1(m.kw)}<small>kW</small>`}</span><span class="muted small">${f1(m.rated_kw)} kW rated</span></div>
    <div class="bar thin ${m.state === "idle" ? "warn" : "ok"}"><i style="width:${Math.min(m.load_pct || 0, 100)}%"></i></div>
    ${motorChips(m) ? `<div class="chips">${motorChips(m)}</div>` : ""}</a>`).join("")}</div>`);
}

function renderMotorDetail(m) {
  const st = (S.ov && S.ov.assets.find((a) => a.id === m.id)) || {};
  const state = st.state || (m.kw > 0 ? "run" : "off"), h = m.health, tab = S.ui.mdTab;
  const openA = m.alerts.filter((a) => a.status === "open"), closed = m.alerts.filter((a) => a.status !== "open");
  openA.forEach((a) => { if (!S.ui.mdOpened.has(a.id)) { S.ui.mdOpened.add(a.id); S.open.add(a.id); } });   // someone who scanned the label is at the motor: steps first
  put("#md-head", pageHead(`<span class="tag ${state}" style="vertical-align:4px;margin-right:10px" aria-hidden="true"><span class="live"></span>${esc(m.id)}</span>${esc(m.name)}`,
    `${esc(m.location || "Location not set")} · panel node ${esc(m.panel)}${m.ct_amps ? " · CT " + n0(m.ct_amps) + " A" : ""}${m.critical ? " · health node fitted" : ""}`,
    `${pill(stateWord(state), stateTone[state], true).replace("pill", "pill lg")}${extBtn("/labels", "Print label", "qr")}`));
  put("#md-open", openA.length ? `<h2 style="font-size:15px;margin:0 0 10px;display:flex;gap:8px;align-items:center">${icon("bell")}Needs attention now</h2><div class="stack" style="margin-bottom:16px">${openA.map((a) => alertCard(a, { noMotor: true })).join("")}</div>` : "");
  put("#md-stats",
    stat("Power now", state === "off" ? `<span class="muted">${esc(t("off"))}</span>` : `${f1(m.kw)}<small>kW</small>`, `${f1(m.rated_kw)} kW rated`, { ico: "zap", tone: "blue" }) +
    stat("Power factor", state === "off" ? "–" : f1(m.pf, 2), state === "off" ? "Motor is off" : m.pf && m.pf < 0.8 ? "Low: worth a look at capacitors" : "Of the supply to this motor", { ico: "activity", tone: "cyan" }) +
    stat("Last 7 days", `${n0(m.week_kwh)}<small>kWh</small>`, `${n0(m.kwh_total)} kWh since KAAN was fitted`, { ico: "calendar", tone: "amber" }) +
    stat("Of which wasted", rs(m.week_waste_rs), `${n0(m.week_waste_kwh)} kWh with nothing to do · ${n0(m.saved_kwh)} kWh saved so far`, { ico: "warn", tone: "red", vcls: m.week_waste_rs ? "bad" : "" }));
  const tabs = [["power", "Power"], ["health", "Health"], ["history", `Alert history (${closed.length})`], ["details", "Details"]];
  put("#md-tabs", tabs.map(([k, l]) => `<button role="tab" data-mdtab="${k}" aria-selected="${tab === k}">${esc(l)}</button>`).join(""));
  let body = "";
  if (tab === "power") {
    body = card("Power, last 24 hours", lineChart(m.series, { unit: "kW", label: "Motor power over the last 24 hours" }) +
      `<p class="note mt12">${m.saved_kwh ? n0(m.saved_kwh) + " kWh of verified savings so far on this motor." : "No verified savings on this motor yet."}${m.energy_model ? " KAAN has learned this motor's normal draw for a given output, and flags it if it starts drawing more." : ""}</p>`, { ico: "zap" });
  } else if (tab === "health") {
    if (!h) body = `<div class="callout">${icon("info")}<div><b>No health node on this motor.</b> KAAN meters its energy only. Vibration sensing is kept for the motors whose failure stops production.</div></div>`;
    else {
      const days = (h.hist || []).length > 1 && h.hist[h.hist.length - 1][0] - h.hist[0][0] > 2880, ser = (i) => (h.hist || []).map((r) => [r[0], r[i]]);
      const opt = { dayLabels: days, tickEvery: days ? 1440 : 360, fill: false, w: 460 };
      body = `<div class="row" style="margin-bottom:14px">${h.index == null ? "" : pill("Health index " + n0(h.index), healthTone(h.index)).replace("pill", "pill lg")} ${h.zone ? pill("ISO zone " + h.zone, "").replace("pill", "pill lg") : ""} ${pill(h.baseline_ready ? "Own baseline learned" : "Learning its own normal", h.baseline_ready ? "ok" : "info").replace("pill", "pill lg")}</div>
        <div class="grid g2">
          ${card("Vibration velocity", lineChart(ser(1), { ...opt, unit: "mm/s", decimals: 2, color: "var(--chart-1)", label: "Vibration velocity", lines: [{ v: h.limits[1], c: "var(--warn)", t: "plan maintenance above " + h.limits[1] }, { v: h.limits[2], c: "var(--bad)", t: "damaging above " + h.limits[2] }] }), { ico: "activity", sub: "mm/s RMS. Dashed lines are the zone limits from ISO 20816-3." })}
          ${card("Bearing knock", lineChart(ser(2), { ...opt, unit: "×", decimals: 2, color: "var(--chart-4)", label: "Bearing envelope ratio", lines: [{ v: 3.2, c: "var(--bad)", t: "alert at 3.2, three in a row" }] }), { ico: "hash", sub: "Envelope peak at the bearing's defect frequencies, against the background." })}
          ${card("Bearing temperature", lineChart(ser(3), { ...opt, unit: "°C", color: "var(--chart-3)", label: "Temperature" }), { ico: "thermo", sub: "°C. On the prototype this is the sensor's own temperature; a bearing probe is planned." })}
          ${card("Health node", `<dl class="kv"><dt>Last heard</dt><dd>${esc(h.last_seen || "never")}</dd><dt>Battery</dt><dd>${h.battery_mv ? (h.battery_mv / 1000).toFixed(2) + " V" : "unknown"}</dd><dt>Bearing</dt><dd>${esc(m.bearing)}</dd><dt>Running speed</dt><dd>${n0(m.rpm)} rpm</dd><dt>Capture</dt><dd>2 s, 45 bytes over LoRa</dd></dl>`, { ico: "cpu" })}
        </div>`;
    }
  } else if (tab === "history") {
    body = card("", closed.length ? `<ul class="list">${closed.map(histItem).join("")}</ul>` : emptyState("No closed alerts on this motor yet", "", "clock"), { flush: true });
  } else {
    body = card("Nameplate and wiring", `<div class="spec">
      <div><span>Rated power</span><b>${f1(m.rated_kw)} kW</b></div><div><span>Speed</span><b>${n0(m.rpm)} rpm</b></div><div><span>Bearing</span><b>${esc(m.bearing)}</b></div>
      <div><span>Location</span><b>${esc(m.location || "–")}</b></div><div><span>Panel node</span><b>${esc(m.panel)}</b></div><div><span>CT fitted</span><b>${m.ct_amps ? n0(m.ct_amps) + " A" : "–"}</b></div>
      <div><span>Type</span><b>${esc(m.kind || "–")}</b></div><div><span>Critical</span><b>${m.critical ? "Yes, health node" : "No, energy only"}</b></div><div><span>Energy since fitted</span><b>${n0(m.kwh_total)} kWh</b></div></div>
      <p class="note mt12">To change the panel input or CT size, use the <a href="#/install">installation check</a>. Changes are recorded with who made them.</p>`, { ico: "file" });
  }
  put("#md-body", body);
}

page("motors", {
  group: "operate", ico: "motor",
  title: (arg) => (arg ? arg : t("motors")),
  mount(arg) {
    if (arg) return back("#/motors", "All motors") + `<div id="md-head">${sk(64)}</div><div id="md-open"></div><div class="grid g4" id="md-stats"></div><div class="tabs mt24" id="md-tabs" role="tablist"></div><div id="md-body">${sk(260)}</div>`;
    return pageHead(esc(t("motors")), `<span id="m-sub"></span>`, extBtn("/labels", "Print labels", "qr")) +
      `<div class="toolbar"><div class="searchbox">${icon("search")}<input class="input" id="m-q" type="search" placeholder="Search by ID, name or location" value="${esc(S.ui.m.q)}" aria-label="Search motors"></div>
       <div class="seg" id="m-filters" role="group" aria-label="Filter"></div><span class="spacer"></span><div class="seg" id="m-view" role="group" aria-label="View"></div></div><div id="m-list"></div>`;
  },
  async update(arg, tick) {
    if (!arg) return motorsList();
    if (tick % 2 && S.ui.mdData && S.ui.mdData.id === arg) return;
    const m = await get(`/api/asset?id=${encodeURIComponent(arg)}`).catch(() => null);
    if (!m || m.error) return put("#md-head", `<div class="card">${emptyState("Motor not found", "There is no motor with the ID " + arg + " on this site.", "search")}</div>`);
    S.ui.mdData = m; renderMotorDetail(m);
  },
});

/* ================================================================== alerts */
function renderAlerts(d) {
  const u = S.ui.a, c = d.counts || {}, g = (a) => u.grp === "all" || a.group === u.grp;
  put("#a-stats",
    stat("Open now", n0(d.open.length), "An alert needs three readings in a row", { ico: "bell", tone: d.open.length ? "red" : "green" }) +
    stat("Acted on and credited", n0(c.acted || 0), "A person tapped Done and the meter agreed", { ico: "checkc", tone: "green" }) +
    stat("Missed", n0(c.missed || 0), `${n0(c.unconfirmed || 0)} more stopped without anyone confirming`, { ico: "warn", tone: "amber" }) +
    stat("Raised so far", n0(d.total), "Energy and health alerts together", { ico: "activity", tone: "blue" }));
  put("#a-view", `<button data-av="open" aria-pressed="${u.view === "open"}">Open <span class="c">${d.open.filter(g).length}</span></button><button data-av="history" aria-pressed="${u.view === "history"}">History <span class="c">${d.history.filter(g).length}</span></button>`);
  put("#a-grp", [["all", "All"], ["energy", "Energy"], ["health", "Health"]].map(([k, l]) => `<button data-ag="${k}" aria-pressed="${u.grp === k}">${l}</button>`).join(""));
  if (u.view === "open") {
    const L = d.open.filter(g);
    put("#a-list", L.length ? `<div class="stack">${L.map((a) => alertCard(a)).join("")}</div>` : `<div class="card">${emptyState(t("noAlerts"), t("noAlertsSub"))}</div>`);
  } else {
    const L = d.history.filter(g);
    put("#a-list", card("", L.length ? `<ul class="list">${L.map(histItem).join("")}</ul>` : emptyState("Nothing closed yet", "", "clock"), { flush: true }));
  }
}
page("alerts", {
  group: "operate", ico: "bell", every: 2,
  mount() {
    return pageHead(esc(t("alerts")), "Every alert says what is wrong, what it costs, and what to do with your hands. Tap Done when it is done: the saving is credited once the meter agrees.") +
      `<div class="grid g4" id="a-stats">${sk(108).repeat(4)}</div>
       <div class="toolbar mt24"><div class="seg" id="a-view" role="group" aria-label="Open or history"></div><div class="seg" id="a-grp" role="group" aria-label="Kind"></div></div>
       <div id="a-list">${sk(200)}</div>`;
  },
  async update() { const d = await get("/api/alerts"); S.ui.aData = d; renderAlerts(d); },
});

/* ================================================================== shop floor */
page("floor", {
  group: "operate", ico: "monitor", every: 2,
  mount() {
    return pageHead(esc(t("floor")), "What needs hands right now, and what is still running at closing time. The wall screen shows the same in large type for a TV on the shop floor.",
      `<div class="seg" role="group" aria-label="Open the wall screen">${Object.entries({ en: "EN", hi: "हिं", ta: "த" }).map(([k, l]) => `<a class="btn sm ghost" href="/floor?lang=${k}" target="_blank" rel="noopener" style="height:28px">${l}</a>`).join("")}</div>${extBtn("/floor?lang=" + S.lang, "Open wall screen", "monitor", "primary")}`) +
      `<div class="grid g4" id="f-kpi">${sk(108).repeat(4)}</div><div class="grid g-main mt16"><div id="f-todo">${sk(240)}</div><div class="stack"><div id="f-lock"></div><div id="f-idle"></div></div></div>`;
  },
  async update() {
    const f = await get("/api/floor");
    put("#f-kpi",
      stat("Plant power now", `${n0(f.kw)}<small>kW</small>`, `${esc(f.time.hhmm)} · ${f.time.mode === "production" ? "in production" : f.time.mode === "break" ? "on a break" : "plant shut"}`, { ico: "zap", tone: "blue" }) +
      stat("Running with nothing to do", n0(f.idle.length), f.idle.length ? `${f1(f.idle.reduce((s, x) => s + x.kw, 0))} kW going nowhere` : "None right now", { ico: "warn", tone: f.idle.length ? "amber" : "green" }) +
      stat("Wasted today", rs(f.today.waste_rs), `${n0(f.today.waste_kwh)} kWh with nothing to do`, { ico: "rupee", tone: "red", vcls: f.today.waste_rs ? "bad" : "" }) +
      stat("Saved today, verified", rs(f.today.saved_rs), "From ledger rows dated today", { ico: "shield", tone: "green", vcls: "good" }));
    put("#f-todo", card("What to do now", f.alerts.length ? `<ul class="list">${f.alerts.map((a) => `<li><span class="sev ${esc(a.severity)}">${icon("bell")}</span><div class="grow"><div class="t">${esc(a.title)}</div><div class="s">${esc(a.action)}</div>
        <div class="s mt8">${icon("motor").replace('class="i"', 'class="i" style="width:13px;height:13px;vertical-align:-2px"')} <a href="#/motors/${esc(a.asset_id)}">${esc(a.asset_id)}</a>${a.location ? " · " + esc(a.location) : ""} · open ${a.open_min < 60 ? a.open_min + " min" : Math.floor(a.open_min / 60) + " h " + (a.open_min % 60) + " min"}${a.ack_by ? " · confirmed by " + esc(a.ack_by) : ""}</div></div>
        <button class="btn sm primary" data-ack="${a.id}" ${a.ack_by ? "disabled" : ""}>${esc(t("done"))}</button></li>`).join("")}</ul>` : emptyState(t("noAlerts"), t("noAlertsSub")), { ico: "bell", flush: true }));
    const L = f.lockup;
    let lock;
    if (!L.show) lock = `<p class="note">The lock-up check appears 30 minutes before closing${L.closes ? ` (last close: ${esc(L.closes)})` : ""} and stays up for eight hours after.</p>`;
    else if (L.after_close) lock = L.still_on.length ? `<div class="callout bad">${icon("warn")}<div><b>${L.still_on.length} motor${L.still_on.length > 1 ? "s" : ""} still on after closing.</b> Switch off before locking up.</div></div><ul class="list mt8" style="margin:8px -18px 0">${L.still_on.map((x) => `<li><span class="tag idle"><span class="live"></span>${esc(x.id)}</span><div class="grow"><div class="t">${esc(x.name)}</div><div class="s">${esc(x.location || "")}</div></div><b class="num">${f1(x.kw)} kW</b></li>`).join("")}</ul>`
      : `<div class="callout ok">${icon("checkc")}<div><b>Safe to lock up.</b> Every motor is off.</div></div>`;
    else lock = `<div class="callout warn">${icon("clock")}<div><b>Closing at ${esc((L.closes || "").split(" ").pop())}.</b> ${L.still_on.length} motor${L.still_on.length === 1 ? " is" : "s are"} still on. KAAN lists what is left once the shift ends.</div></div>`;
    put("#f-lock", card("Lock-up check", lock, { ico: "lock" }));
    put("#f-idle", card("Running with nothing to do", f.idle.length ? `<ul class="list">${f.idle.map((x) => `<li><a class="li" href="#/motors/${esc(x.id)}"><span class="tag idle"><span class="live"></span>${esc(x.id)}</span><span class="grow"><span class="t">${esc(x.name)}</span><br><span class="s">${esc(x.location || "")}</span></span><b class="num">${f1(x.kw)} kW</b></a></li>`).join("")}</ul>` : `<div class="card-b"><p class="note">Nothing is running idle right now.</p></div>`, { ico: "warn", flush: true }));
  },
});

/* ================================================================== savings ledger */
function renderLedger(d) {
  const v = d.verify, q = S.ui.lq.trim().toLowerCase();
  put("#l-stats",
    stat("Energy saved", `${n0(d.kwh)}<small>kWh</small>`, "Credited only when a person acted and a meter confirmed", { ico: "zap", tone: "blue" }) +
    stat("Money saved", rs(d.rupees), "At the site's own tariff, including the evening peak", { ico: "rupee", tone: "green", vcls: "good" }) +
    stat("CO₂ avoided", `${f1(d.t_co2, 2)}<small>t</small>`, "CEA grid emission factor", { ico: "leaf", tone: "cyan" }) +
    stat("Chain check", v.ok ? `<span style="color:var(--ok)">Intact</span>` : `<span style="color:var(--bad)">Broken</span>`, v.ok ? `${n0(v.rows)} rows, every hash matches` : `First bad row: ${v.first_bad}`, { ico: "shield", tone: v.ok ? "green" : "red" }));
  const causes = Object.entries(d.by_cause).filter(([, x]) => x > 0).sort((a, b) => b[1] - a[1]), top = Math.max(...causes.map((c) => c[1]), 1);
  put("#l-cause", card("Where the savings came from", causes.length ? `<ul class="list">${causes.map(([k, x]) => `<li style="display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 12px"><span class="t">${esc(CAUSE[k] || k)}</span><b class="num">${n0(x)} kWh</b><span class="bar thin ok" style="grid-column:1/-1"><i style="width:${((x / top) * 100).toFixed(0)}%"></i></span></li>`).join("")}</ul>` : emptyState("No savings yet", "The ledger starts after the two-week baseline, when someone first acts on an alert.", "clock"), { ico: "trend", flush: true }));
  put("#l-measure", card("Fixes being measured before and after", d.measures.length ? table(["Fix", "Motor", "Since", { t: "kW before", r: 1 }, { t: "kW drop", r: 1 }, { t: "kWh", r: 1 }, { t: "₹", r: 1 }],
    d.measures.map((m) => `<tr><td>${esc(CAUSE[m.cause] || m.cause)}</td><td><a href="#/motors/${esc(m.asset_id)}">${esc(m.asset_id)}</a></td><td class="nowrap">${esc(m.since)}</td><td class="r">${f1(m.before, 2)}</td><td class="r">${f1(m.delta, 2)}</td><td class="r">${n0(m.kwh)}</td><td class="r">${n0(m.rupees)}</td></tr>`))
    : `<div class="card-b"><p class="note">Leak repairs and alignment fixes appear here, credited from the drop in metered power for the same duty.</p></div>`, { ico: "activity", flush: true }));
  const rows = d.rows.filter((r) => !q || `${r.id} ${r.asset_id} ${CAUSE[r.cause] || r.cause} ${r.start} ${r.evidence.ack_by || ""} ${r.hash}`.toLowerCase().includes(q));
  const shown = S.ui.lall ? rows : rows.slice(0, 25);
  put("#l-rows", table(["Row", "Motor", "Cause", "From", { t: "kW", r: 1 }, { t: "Minutes", r: 1 }, { t: "kWh", r: 1 }, { t: "₹", r: 1 }, "Confirmed by", "Hash"],
    shown.map((r) => `<tr><td class="num">${r.id}</td><td><a href="#/motors/${esc(r.asset_id)}">${esc(r.asset_id)}</a></td><td>${esc(CAUSE[r.cause] || r.cause)}</td><td class="nowrap">${esc(r.start)}</td>
      <td class="r">${f1(r.kw_metered, 2)}</td><td class="r">${n0(r.minutes)}</td><td class="r">${f1(r.kwh_saved, 2)}</td><td class="r">${rs(r.rupees_saved)}</td><td>${esc(r.evidence.ack_by || "–")}</td><td><span class="mono">${esc(r.hash)}</span></td></tr>`),
    { empty: q ? "No rows match." : "No rows yet. The ledger starts after the two-week baseline." }));
  put("#l-more", rows.length > 25 ? `<span>Showing ${shown.length} of ${rows.length} rows${d.total_rows > d.rows.length ? ` (latest ${d.rows.length} of ${d.total_rows}; the CSV has all)` : ""}</span><button class="btn sm secondary" data-lall>${S.ui.lall ? "Show fewer" : "Show all"}</button>` : `<span>${rows.length} row${rows.length === 1 ? "" : "s"}</span>`);
}
page("savings", {
  group: "prove", ico: "shield", every: 3,
  mount() {
    return pageHead(esc(t("savings")), "One row per saving that a person acted on and a meter confirmed. Each row is hashed with the one before it, so no row can be changed or removed later without the check failing.",
      `${extBtn("/report", "Verification report", "file", "secondary")}<a class="btn primary" href="/api/ledger.csv">${icon("down")}Download CSV</a>`) +
      `<div class="grid g4" id="l-stats">${sk(108).repeat(4)}</div>
       ${card("How a saving gets credited", `<div class="keys">
         <div><span class="n">1</span><b>A person says it is done.</b><p>The technician taps Done on the alert. No tap, no credit, even if the motor stops.</p></div>
         <div><span class="n">2</span><b>The meter agrees.</b><p>The panel node must see the motor stop within 15 minutes. The credit is the metered draw times the minutes it would otherwise have run, from this plant's own baseline.</p></div>
         <div><span class="n">3</span><b>Fixes are measured.</b><p>Leak repairs and alignment fixes are credited from the drop in metered power for the same duty, day by day.</p></div></div>`, { ico: "info", cls: "mt16" })}
       <div class="grid g2 mt16"><div id="l-cause"></div><div id="l-measure"></div></div>
       <section class="card mt16"><div class="card-h"><h2>${icon("db")}Ledger rows</h2><div class="searchbox" style="width:min(320px,100%)">${icon("search")}<input class="input" id="l-q" type="search" placeholder="Filter by motor, cause, person or hash" value="${esc(S.ui.lq)}" aria-label="Filter ledger rows"></div></div>
         <div class="card-b flush" id="l-rows">${sk(200)}</div><div class="card-f" id="l-more"></div></section>`;
  },
  async update() { const d = await get("/api/ledger"); S.ui.lData = d; renderLedger(d); },
});

/* ================================================================== reports */
async function loadWeek() {
  const o = S.ov; if (!o) return;
  const cw = o.time.week;
  if (S.ui.week == null || S.ui.week > cw) S.ui.week = cw;
  const w = await get(`/api/weekly?week=${S.ui.week}`);
  const bw = Math.ceil(o.time.baseline_days / 7);
  put("#r-weeks", Array.from({ length: cw }, (_, i) => i + 1).map((n) => `<button data-week="${n}" aria-pressed="${n === S.ui.week}" class="${n <= bw ? "base" : ""}">Week ${n}</button>`).join(""));
  put("#r-title", `Week ${w.week} · ${esc(w.from)} to ${esc(w.to)} ${w.is_baseline ? pill("Baseline week: nothing was changed", "info") : w.complete ? pill("Complete", "ok") : pill("Still running", "warn", true)}`);
  const unit = o.site.unit;
  put("#r-stats",
    stat("Energy used", `${n0(w.kwh)}<small>kWh</small>`, `${rs(w.rupees)} electricity cost`, { ico: "zap", tone: "blue" }) +
    stat("Output", `${n0(w.units)}<small>${esc(unit)}</small>`, `${f1(w.sec, 3)} kWh per ${esc(unit.replace(/s$/, ""))}`, { ico: "activity", tone: "cyan" }) +
    stat("Ran with nothing to do", rs(w.waste_rs), `${n0(w.waste_kwh)} kWh`, { ico: "warn", tone: "red", vcls: "bad" }) +
    stat("Saved, verified", rs(w.saved_rs), `${n0(w.saved_kwh)} kWh · ${f1(w.saved_tco2, 3)} t CO₂`, { ico: "shield", tone: "green", vcls: "good" }));
  put("#r-days", card("This week, day by day", barChart(w.days, { label: "This week's wasted and saved energy" }) + `<div class="legend"><span><i style="background:var(--chart-3)"></i>Ran with nothing to do (kWh)</span><span><i style="background:var(--chart-2)"></i>Saved, verified (kWh)</span></div>`, { ico: "calendar" }));
  put("#r-kv", card("Figures", `<dl class="kv">
    <dt>Energy per unit</dt><dd>${f1(w.sec, 3)} kWh</dd>
    ${w.sec_verified_index != null && !w.is_baseline ? `<dt>Energy per unit, verified index</dt><dd>${f1(w.sec_verified_index)}</dd><dt>Same, from a raw before and after</dt><dd>${f1(w.sec_raw_index)}</dd>` : ""}
    <dt>CO₂ from this week's energy</dt><dd>${f1(w.t_co2, 2)} t</dd><dt>Energy in solar hours</dt><dd>${w.solar_pct ?? "–"}%</dd><dt>Energy in the evening peak</dt><dd>${w.peak_pct ?? "–"}%</dd>
    <dt>Alerts raised</dt><dd>${n0(w.alerts.raised)}</dd><dt>Acted on and credited</dt><dd>${n0(w.alerts.acted || 0)}</dd></dl>
    ${w.sec_raw_index != null && !w.is_baseline ? `<p class="note mt12">The raw before and after moves with the order book and the weather, so it can show a gain or loss that is not real. The verified index counts only ledger rows.</p>` : ""}`, { ico: "list" }));
  const sc = Object.entries(w.saved_by_cause || {});
  put("#r-leaks", card("Biggest leaks this week", table(["Motor", { t: "kWh", r: 1 }, { t: "₹", r: 1 }], (w.waste_top || []).map((x) => `<tr><td><a href="#/motors/${esc(x.asset_id)}">${esc(x.name)}</a></td><td class="r">${n0(x.kwh)}</td><td class="r">${rs(x.rupees)}</td></tr>`), { empty: "No waste this week." }), { ico: "warn", flush: true }));
  put("#r-saved", card("Savings this week", table(["Where it came from", { t: "Rows", r: 1 }, { t: "kWh", r: 1 }, { t: "₹", r: 1 }], sc.map(([k, x]) => `<tr><td>${esc(CAUSE[k] || k)}</td><td class="r">${x.rows}</td><td class="r">${n0(x.kwh)}</td><td class="r">${rs(x.rupees)}</td></tr>`), { empty: w.is_baseline ? "Baseline week: nothing is credited." : "No savings credited this week." }), { ico: "shield", flush: true }));
}
page("reports", {
  group: "prove", ico: "file", every: 3,
  mount() {
    return pageHead(esc(t("reports")), "The weekly report a plant head reads on Monday morning, and the verification report an auditor or lender signs off.",
      `<button class="btn secondary no-print" onclick="window.print()">${icon("print")}Print</button><button class="btn secondary no-print" data-share>${icon("share")}${esc(t("share"))}</button>${extBtn("/report", "Verification report", "shield", "primary")}`) +
      `<div class="weeks no-print" id="r-weeks"></div>
       <h2 class="mt16" style="font-size:17px;display:flex;gap:10px;align-items:center;flex-wrap:wrap" id="r-title"></h2>
       <div class="grid g4 mt16" id="r-stats">${sk(108).repeat(4)}</div>
       <div class="grid g-main mt16"><div id="r-days"></div><div id="r-kv"></div></div>
       <div class="grid g2 mt16"><div id="r-leaks"></div><div id="r-saved"></div></div>`;
  },
  update: loadWeek,
});

/* ================================================================== upgrade leads */
page("opportunities", {
  group: "prove", ico: "trend", every: 5,
  mount() {
    return pageHead(esc(t("opportunities")), "Motors KAAN flags for a drive or a more efficient motor. These need capital, so they go to a Schneider Electric partner for a quote, and are never counted in the savings.") + `<div id="op-body">${sk(200)}</div>`;
  },
  update() {
    const o = S.ov; if (!o) return;
    const L = o.leads || [];
    if (!L.length) return put("#op-body", `<div class="card">${emptyState("No leads yet", "Leads are worked out when the two-week baseline ends.", "clock")}</div>`);
    const tot = L.reduce((s, l) => s + (l.rupees_year || 0), 0), kwh = L.reduce((s, l) => s + (l.kwh_year || 0), 0);
    put("#op-body", `<div class="grid g3">${stat("Leads", n0(L.length), "Motors worth a closer look", { ico: "trend", tone: "blue" })}${stat("Possible saving a year", rs(tot), "Before the cost of the equipment", { ico: "rupee", tone: "green" })}${stat("Energy a year", `${n0(kwh)}<small>kWh</small>`, "Estimate; confirm with a flow survey", { ico: "zap", tone: "amber" })}</div>
      <div class="grid g2 mt16">${L.map((l) => `<section class="card pad"><div class="between"><b style="font-size:15px">${esc(l.name)}</b>${pill(l.product, "blue")}</div>
        <p class="mt8">${esc(l.why)}</p><p class="note mt8">${esc(l.basis)}</p>
        <div class="spec mt12"><div><span>Energy a year</span><b>${n0(l.kwh_year)} kWh</b></div><div><span>Money a year</span><b>${rs(l.rupees_year)}</b></div></div></section>`).join("")}</div>
      <div class="callout mt16">${icon("info")}<div>Upgrade leads use a flat 30% saving for a drive on a throttled load. That is an assumption to confirm with a flow survey.</div></div>`);
  },
});

/* ================================================================== devices */
async function integration() { const g = await get("/api/integration"); S.ui.gData = g; return g; }
page("devices", {
  group: "setup", ico: "cpu", every: 3,
  mount() {
    return pageHead(esc(t("devices")), "Is every node reporting? Use this on install day and whenever a number looks wrong. A meter that goes silent is never read as a motor switching off.",
      `<a class="btn secondary" href="#/install">${icon("zap")}Installation check</a>${extBtn("/labels", "Print labels", "qr", "primary")}`) +
      `<div class="grid g4" id="d-stats">${sk(108).repeat(4)}</div><div id="d-clock" class="mt16"></div><div class="grid g2 mt16"><div id="d-panels"></div><div id="d-nodes"></div></div>`;
  },
  async update() {
    const g = await integration(), k = g.kit || { panels: [], health_nodes: [] }, ck = k.clock || {};
    const pOk = k.panels.filter((p) => !p.silent.length).length, nOk = k.health_nodes.filter((n) => n.status === "reporting").length, low = k.health_nodes.filter((n) => n.low_battery).length;
    put("#d-stats",
      stat("Panel energy nodes", `${pOk}<small>of ${k.panels.length} reporting</small>`, "Wi-Fi to the gateway, every 10 s", { ico: "zap", tone: pOk === k.panels.length ? "green" : "red" }) +
      stat("Health nodes", `${nOk}<small>of ${k.health_nodes.length} reporting</small>`, low ? `${low} with a low battery` : "LoRa, one capture per interval", { ico: "activity", tone: nOk === k.health_nodes.length ? "green" : "amber" }) +
      stat("Gateway clock", ck.ok ? `<span style="color:var(--ok)">OK</span>` : `<span style="color:var(--bad)">Check</span>`, esc(ck.simulated ? "Simulated clock (demo)" : ck.message || ""), { ico: "clock", tone: ck.ok ? "green" : "red" }) +
      stat("Late data booked", n0(k.late_booked || 0), `${n0(k.stale_minutes || 0)} reading(s) set aside as too late`, { ico: "db", tone: "blue" }));
    put("#d-clock", ck.ok ? "" : `<div class="callout bad">${icon("warn")}<div><b>Gateway clock.</b> ${esc(ck.message || "")}</div></div>`);
    put("#d-panels", card("Panel energy nodes", table(["Node", "Motors metered", "Last reading", "Status"], k.panels.map((p) => `<tr><td class="num"><b>${esc(p.panel)}</b></td><td>${p.motors.map((m) => `<a href="#/motors/${esc(m)}">${esc(m)}</a>`).join(", ")}</td><td class="nowrap">${ago(p.age_min)}</td><td>${p.silent.length ? pill("Silent: " + p.silent.join(", "), "bad") : pill("Reporting", "ok", true)}</td></tr>`)), { ico: "zap", flush: true }));
    put("#d-nodes", card("Health nodes", table(["Node", "On motor", "Last heard", { t: "Captures", r: 1 }, "Battery", "Status"], k.health_nodes.map((n) => {
      const v = n.battery_v, p = v == null ? 0 : clamp(((v - 3.0) / (3.6 - 3.0)) * 100, 0, 100);
      return `<tr><td class="num"><b>${n.node_id}</b></td><td>${esc(n.name)}</td><td class="nowrap">${ago(n.age_min)}</td><td class="r">${n0(n.captures)}</td>
        <td style="min-width:110px">${v == null ? '<span class="muted">–</span>' : `<div class="small num">${v.toFixed(2)} V</div><div class="bar thin ${n.low_battery ? "bad" : "ok"}"><i style="width:${p}%"></i></div>`}</td>
        <td>${pill(n.status === "reporting" ? (n.low_battery ? "Low battery" : "Reporting") : n.status === "silent" ? "Silent" : "Never heard", n.status === "reporting" ? (n.low_battery ? "warn" : "ok") : "bad", true)}</td></tr>`;
    })), { ico: "activity", flush: true }));
  },
});

/* ================================================================== text messages */
page("notifications", {
  group: "system", ico: "msg", every: 3,
  mount() { return pageHead(esc(t("notifications")), "For alerts that cannot wait until someone opens this app. Each person gets their own language and only the alerts they asked for.") + `<div id="n-body">${sk(200)}</div>`; },
  async update() {
    const g = await integration(), sm = g.sms;
    if (!sm) return put("#n-body", `<div class="card">${emptyState("Text messages are not set up on this gateway", "Fit a GSM or 4G modem and start the gateway with --modem, for example: python run_gateway.py --site site.json --modem COM5", "msg")}</div>`);
    const sent = sm.outbox.filter((m) => m.status === "sent").length, held = sm.outbox.filter((m) => m.status === "held").length;
    put("#n-body", `<div class="grid g4">
      ${stat("People", n0(sm.recipients.length), "Who get texts from this gateway", { ico: "users", tone: "blue" })}
      ${stat("Sent", n0(sent), "In the recent outbox", { ico: "checkc", tone: "green" })}
      ${stat("Held back", n0(held), "By the limits below, so texts are not ignored", { ico: "clock", tone: held ? "amber" : "green" })}
      ${stat("Sent through", `<span style="font-size:16px">${esc(sm.modem)}</span>`, "", { ico: "signal", tone: "cyan" })}</div>
      <div class="callout mt16">${icon("info")}<div>At most <b>${sm.limits.per_hour} an hour</b> and <b>${sm.limits.per_day} a day</b> per person. The same alert on the same motor at most once in <b>${sm.limits.repeat_hours} hours</b>. Alerts of the same kind at the same moment go out as one message. A daily summary goes after the shift.</div></div>
      ${card("Who gets what", table(["Name", "Phone", "Language", "Gets"], sm.recipients.map((r) => `<tr><td><b>${esc(r.name)}</b></td><td class="num">${esc(r.phone)}</td><td>${esc(LANGS[r.lang] || r.lang)}</td><td>${(r.send || []).map((s) => pill(s, "")).join(" ")}</td></tr>`)), { ico: "users", flush: true, cls: "mt16", sub: "Set in the site file." })}
      ${card("Outbox", table(["When", "To", "Message", "Status"], sm.outbox.slice(0, 30).map((m) => `<tr><td class="nowrap">${esc(m.when)}</td><td class="nowrap">${esc(m.to)}</td><td>${esc(m.text)}</td><td>${pill(m.status, m.status === "sent" ? "ok" : m.status === "held" ? "warn" : "bad")}${m.status === "held" ? `<div class="note">${esc(m.note)}</div>` : ""}</td></tr>`), { empty: "Nothing sent yet." }), { ico: "msg", flush: true, cls: "mt16" })}`);
  },
});

/* ================================================================== integrations */
const API_REF = [
  ["POST", "/ingest/energy", "Panel energy node: raw readings per input, every 10 s"],
  ["POST", "/ingest/health", "LoRa receiver: the 45-byte health packet, with RSSI and SNR"],
  ["POST", "/ingest/production", "ERP export or a counter: units made, hourly"],
  ["GET", "/api/overview", "Site, KPIs, motors, actions, payback"],
  ["GET", "/api/alerts", "Open alerts and history, in en, hi or ta"],
  ["GET", "/api/ledger.csv", "The full savings ledger"],
  ["GET", "/api/mv_report", "Verification report data"],
  ["GET", "/api/weekly?week=N", "Weekly report"],
  ["POST", "/api/ack", "Mark an alert done, with the person's name"],
];
page("integrations", {
  group: "system", ico: "plug", every: 3,
  mount() {
    return pageHead(esc(t("integrations")), "Connect KAAN to EcoStruxure, SCADA or your ERP. Everything is read-only from outside: nothing on the network can make KAAN act on a motor.") +
      `<div class="grid g3" id="i-stats">${sk(108).repeat(3)}</div><section class="card mt16"><div class="card-h"><h2>${icon("db")}Modbus TCP registers</h2></div><div class="card-b" style="padding-bottom:0"><div class="tabs" id="i-tabs" style="margin-bottom:0"></div></div><div id="i-regs">${sk(200)}</div></section>
       ${card("HTTP interface", table(["Method", "Path", "What it is for"], API_REF.map(([m, p, d]) => `<tr><td>${pill(m, m === "GET" ? "info" : "blue")}</td><td class="mono">${esc(p)}</td><td>${esc(d)}</td></tr>`)), { ico: "globe", flush: true, cls: "mt16", sub: "JSON over the gateway's own Wi-Fi. Full details in the README." })}`;
  },
  async update() {
    const g = await integration();
    put("#i-stats",
      stat("Modbus TCP", `Port ${g.modbus.port}`, "Function codes 3 and 4. Every write is refused.", { ico: "db", tone: "blue" }) +
      stat("OPC UA", g.opcua.enabled ? `<span style="color:var(--ok)">On</span>` : `<span class="muted">Off</span>`, g.opcua.enabled ? esc(g.opcua.endpoint) : "Start the gateway with --opcua", { ico: "plug", tone: g.opcua.enabled ? "green" : "" }) +
      stat("Registers", n0(g.modbus.registers.length), "Site totals plus 20 registers per motor", { ico: "hash", tone: "cyan" }));
    const tab = S.ui.intTab;
    put("#i-tabs", `<button data-itab="site" aria-selected="${tab === "site"}">Site</button><button data-itab="motors" aria-selected="${tab === "motors"}">Motors</button>`);
    const site = g.modbus.registers.filter((r) => r.block === "site"), mot = g.modbus.registers.filter((r) => r.block !== "site");
    const z = ["–", "A", "B", "C", "D"], st = ["off", "idle", "running"], u32 = (v, i) => v[i] * 65536 + v[i + 1], na = (x, d) => (x === 65535 ? "–" : (x / d).toFixed(d === 1 ? 0 : d === 10 ? 1 : 2));
    put("#i-regs", tab === "site"
      ? table(["Register", "Value", { t: "Now", r: 1 }], site.map((r) => `<tr><td class="mono">${esc(r.addr)}</td><td>${esc(r.name)}</td><td class="r">${esc(r.value)}</td></tr>`))
      : table(["Registers", "Motor", "State", { t: "kW", r: 1 }, { t: "PF", r: 1 }, { t: "kWh", r: 1 }, { t: "Wasted kWh", r: 1 }, { t: "Saved kWh", r: 1 }, { t: "Health", r: 1 }, { t: "Anomaly", r: 1 }, { t: "mm/s", r: 1 }, "Zone"],
        mot.map((r) => { const v = r.value; return `<tr><td class="mono">${esc(r.addr)}</td><td>${esc(r.name)}</td><td>${st[v[0]]}</td><td class="r">${(v[1] / 100).toFixed(2)}</td><td class="r">${(v[2] / 1000).toFixed(2)}</td><td class="r">${n0(u32(v, 3) / 10)}</td><td class="r">${n0(u32(v, 5) / 10)}</td><td class="r">${n0(u32(v, 7) / 10)}</td><td class="r">${na(v[9], 1)}</td><td class="r">${v[10]}</td><td class="r">${na(v[11], 100)}</td><td>${z[v[12]]}</td></tr>`; })));
  },
});

/* ================================================================== evidence */
page("evidence", {
  group: "system", ico: "flask", every: 30,
  mount() { return pageHead(esc(t("evidence")), "The two simulations behind KAAN's claims, and the assumptions this gateway uses. Everything here comes from simulation until the bench rig and the field week replace it.") + `<div id="e-body">${sk(300)}</div>`; },
  async update() {
    if (!S.ui.sims) S.ui.sims = await get("/api/sims").catch(() => ({}));
    const a = S.ui.sims.sim_a, b = S.ui.sims.sim_b, o = S.ov;
    const simA = a ? `<p>${n0(a.n_recordings)} synthetic recordings of a ${esc(a.bearing)} bearing at ${n0(a.rpm)} rpm. The same detection rule ran on both sensors. KAAN's IIS3DWB caught every fault from <b>${a.full_detection_from_g.IIS3DWB} g</b>, about the strength of normal background vibration (${f1(a.healthy_rms_g, 3)} g). The hobby-grade MPU6050 needed ${a.full_detection_from_g.MPU6050} g. Overall vibration velocity moved by only ${f1(a.vel_rms_change_at_max_fault_pct)}% at the largest fault, which is why the classic severity number misses early bearing wear.</p><img class="fig" src="/results/sim_a.svg" alt="Detection rate against fault size for both sensors">`
      : `<p class="note">Run <span class="mono">python -m sims.sim_a_bearing</span> to produce this result.</p>`;
    let simB = `<p class="note">Run <span class="mono">python -m sims.sim_b_factories</span> to produce this result.</p>`;
    if (b && b.cases) {
      const c = b.cases.conservative, m = b.cases.moderate;
      simB = `<p>${b.n_factories} simulated factories ran through this same gateway software: ${b.baseline_days} baseline days, then ${b.kaan_days} days with KAAN. The truth is the same factory with the same random draws and no KAAN.</p>
        <div class="card mt12" style="box-shadow:none">${table(["", { t: "Conservative, 40% acted on", r: 1 }, { t: "Moderate, 75% acted on", r: 1 }], [
          `<tr><td>Energy per unit fell (median)</td><td class="r">${f1(c.energy_per_unit_fall_pct.median)}%</td><td class="r">${f1(m.energy_per_unit_fall_pct.median)}%</td></tr>`,
          `<tr><td>Ledger: 9 in 10 factories within</td><td class="r">${f1(c.ledger_error_pct.p90)}%</td><td class="r">${f1(m.ledger_error_pct.p90)}%</td></tr>`,
          `<tr><td>Ledger: typical lean</td><td class="r">${f1(c.ledger_error_pct.signed_median)}%</td><td class="r">${f1(m.ledger_error_pct.signed_median)}%</td></tr>`,
          `<tr><td>Before and after on the bill: 9 in 10 within</td><td class="r">${f1(c.before_after_sec_error_pct.p90, 0)}%</td><td class="r">${f1(m.before_after_sec_error_pct.p90, 0)}%</td></tr>`])}</div>
        <p class="note mt8">The ledger typically reads a few percent low, because it credits only what it can isolate. With nobody acting, it credited ${f1(b.cases.control.ledger_kwh_max)} kWh.</p><img class="fig" src="/results/sim_b.svg" alt="Error of each measurement method">`;
    }
    put("#e-body", `<div class="grid g2">${card("Simulation A: can a low-cost sensor hear early bearing wear?", simA, { ico: "activity" })}${card("Simulation B: can the ledger prove a saving that a bill cannot?", simB, { ico: "shield" })}</div>
      ${o ? card("What this gateway assumes", `<dl class="kv"><dt>Electricity price, all in</dt><dd>₹${f1(o.site.tariff, 2)} per kWh</dd><dt>Evening peak, 18:00 to 22:00</dt><dd>₹1.875 more per kWh</dd><dt>Grid emission factor (CEA v21)</dt><dd>${f1(o.site.co2, 3)} t CO₂ per MWh</dd><dt>Baseline</dt><dd>${o.time.baseline_days} days</dd><dt>Alert</dt><dd>Three readings in a row</dd></dl>`, { ico: "info", cls: "mt16" }) : ""}`);
  },
});

/* ================================================================== settings */
page("settings", {
  group: "system", ico: "cog", every: 5,
  mount() {
    return pageHead(esc(t("settings")), "Your profile and preferences are kept on this device. Site settings come from the gateway's site file.") +
      `<div class="grid g2"><div class="stack"><div id="s-prof"></div><div id="s-pref"></div></div><div class="stack"><div id="s-site"></div><div id="s-about"></div></div></div><div id="s-staff" class="mt16"></div>`;
  },
  update() {
    const o = S.ov, r = ROLES[S.role];
    put("#s-prof", card("Profile", `<div class="row" style="gap:14px"><span class="avatar" style="width:48px;height:48px;font-size:17px">${esc(initials(S.who || "?"))}</span><div class="grow"><b style="font-size:15px">${esc(S.who || "No name set")}</b><div class="note">${esc(r ? r.label : "No workspace chosen")}</div></div></div>
      <dl class="kv mt12"><dt>Name in the ledger</dt><dd><button class="btn sm secondary" data-who>${S.who ? "Change" : "Set name"}</button></dd><dt>Workspace</dt><dd><button class="btn sm secondary" data-role-pick>${r ? "Switch" : "Choose"}</button></dd></dl>
      <p class="note mt8">There are no logins yet: the name is chosen from the site's staff list, recorded in the ledger, and not checked. The gateway is meant for its own Wi-Fi.</p>`, { ico: "user" }));
    put("#s-pref", card("Preferences", `<div class="field"><label>Language</label><div class="seg">${Object.entries(LANGS).map(([k, l]) => `<button data-lang="${k}" aria-pressed="${S.lang === k}">${l}</button>`).join("")}</div><span class="hint">Alerts, fix steps and text messages follow this. Some screens are still in English only.</span></div>
      <div class="field mt16"><label>Theme</label><div class="seg">${[["light", "sun", "Light"], ["dark", "moon", "Dark"], ["system", "monitor", "System"]].map(([k, ic, l]) => `<button data-theme-set="${k}" aria-pressed="${(store.get("theme", "system") || "system") === k}">${icon(ic)}${l}</button>`).join("")}</div></div>
      <div class="mt16"><button class="btn sm ghost" data-reset>Reset this device's preferences</button></div>`, { ico: "cog" }));
    if (o) {
      put("#s-site", card("Site", `<dl class="kv"><dt>Name</dt><dd>${esc(o.site.name)}</dd><dt>Cluster</dt><dd>${esc(o.site.cluster)}</dd><dt>Motors</dt><dd>${o.site.n_assets}, ${f1(o.site.connected_kw)} kW</dd><dt>Output counted in</dt><dd>${esc(o.site.unit)}</dd>
        <dt>Electricity price</dt><dd>₹${f1(o.site.tariff, 2)} per kWh</dd><dt>Grid emission factor</dt><dd>${f1(o.site.co2, 3)} t CO₂/MWh</dd><dt>Baseline</dt><dd>${o.time.baseline_days} days</dd><dt>Site ID</dt><dd class="mono">${esc(o.site.id)}</dd></dl>`, { ico: "home", sub: "Read from the site file. Edit the file and restart with --fresh to change it." }));
      put("#s-staff", card("Staff", table(["Name", "Role"], (o.site.staff || []).map((p) => `<tr><td><b>${esc(p.name)}</b></td><td>${esc(p.role || "")}</td></tr>`), { empty: "No staff listed in the site file." }), { ico: "users", flush: true, sub: "People who can confirm alerts. Set in the site file." }));
    }
    put("#s-about", card("About this gateway", `<dl class="kv"><dt>Software</dt><dd>KAAN site gateway, prototype</dd><dt>Connection</dt><dd>${S.online ? pill("Connected", "ok", true) : pill("Not connected", "bad", true)}</dd><dt>Internet needed</dt><dd>No</dd><dt>Data stays</dt><dd>On the gateway</dd></dl>
      <div class="row mt12">${extBtn("/classic", "Classic dashboard", "ext", "ghost")}${extBtn("/report", "Verification report", "file", "ghost")}</div>`, { ico: "info" }));
  },
});
