/* KAAN web app — shell: navigation, routing, top bar, search, popovers, the demo panel and the refresh loop. */
"use strict";

/* ------------------------------------------------------------------ navigation */
const NAV = [
  ["g_operate", ["overview", "motors", "alerts", "floor"]],
  ["g_prove", ["savings", "reports", "opportunities"]],
  ["g_setup", ["install", "devices", { href: "/labels", ico: "qr", label: "Motor labels" }, { href: "/floor", ico: "monitor", label: "Wall screen" }]],
  ["g_system", ["notifications", "integrations", "evidence", "settings"]],
];
const GROUP_OF = {};
NAV.forEach(([g, items]) => items.forEach((k) => { if (typeof k === "string") GROUP_OF[k] = g; }));
const openCount = () => (S.ov ? S.ov.kpi.open_alerts : 0);

function renderNav() {
  const cur = S.route.page, n = openCount();
  put("#nav", NAV.map(([g, items]) => `<h6>${esc(t(g))}</h6>` + items.map((k) => {
    if (typeof k !== "string") return `<a href="${k.href}" target="_blank" rel="noopener">${icon(k.ico)}<span>${esc(k.label)}</span>${icon("ext", "i ext")}</a>`;
    const P = PAGES[k];
    return `<a href="#/${k}" ${cur === k ? 'aria-current="page"' : ""}>${icon(P.ico)}<span>${esc(t(k))}</span>${k === "alerts" && n ? `<span class="count">${n}</span>` : ""}</a>`;
  }).join("")).join(""));
  const B = [["overview", "home"], ["motors", "motor"], ["alerts", "bell"], ["savings", "shield", "savings_s"]];
  put("#bottom", B.map(([k, ic, lbl]) => `<a href="#/${k}" ${cur === k ? 'aria-current="page"' : ""}>${icon(ic)}<span>${esc(t(lbl || k))}</span>${k === "alerts" && n ? `<span class="count">${n}</span>` : ""}</a>`).join("") +
    `<button type="button" data-drawer ${!B.some(([k]) => k === cur) ? 'aria-current="page"' : ""}>${icon("menu")}<span>${esc(t("menu"))}</span></button>`);
}
function renderCrumbs() {
  const r = S.route, g = GROUP_OF[r.page];
  put("#crumbs", r.arg
    ? `<span class="path"><a href="#/${r.page}">${esc(t(r.page))}</a></span><span class="path">${icon("chev").replace('class="i"', 'class="i" style="width:14px;height:14px"')}</span><b>${esc(r.arg)}</b>`
    : `<span class="path">${esc(t(g || ""))}</span><span class="path">${icon("chev").replace('class="i"', 'class="i" style="width:14px;height:14px"')}</span><b>${esc(t(r.page))}</b>`);
}
const drawer = (on) => { $("#side").classList.toggle("open", on); $("#scrim").classList.toggle("on", on); $("#burger").setAttribute("aria-expanded", String(on)); };

/* ------------------------------------------------------------------ routing */
function parseHash() {
  const [p, a] = location.hash.replace(/^#\/?/, "").split("/");
  return { page: PAGES[p] ? p : null, arg: a ? decodeURIComponent(a) : null };
}
let tick = 0;
function mount() {
  const r = parseHash();
  if (!r.page) { location.replace("#/" + ((ROLES[S.role] || {}).home || "overview")); return; }
  S.route = r; S.html = {}; CHARTS.clear(); S.ui.mdData = null; S.hover = false;
  const P = PAGES[r.page];
  $("#content").innerHTML = P.mount(r.arg);
  renderNav(); renderCrumbs(); drawer(false); closePop();
  window.scrollTo(0, 0);
  document.title = (openCount() ? `(${openCount()}) ` : "") + (r.arg || t(r.page)) + " · KAAN";
  tick = 0; refresh();
}
let refreshing = false;
async function refresh() {
  if (refreshing) return; refreshing = true;
  const P = PAGES[S.route.page];
  try { if (P && P.update) await P.update(S.route.arg, 0); } catch (e) { console.debug(e); }
  refreshing = false;
}
window.addEventListener("hashchange", mount);

/* ------------------------------------------------------------------ top bar and side */
function chrome() {
  const o = S.ov;
  $("#conn-dot").classList.toggle("off", !S.online);
  $("#conn-txt").textContent = S.online ? (o ? `Live · ${o.time.date.split(" ").slice(0, 3).join(" ")} ${o.time.hhmm}` : "Connected") : "Gateway not reachable. Retrying…";
  if (!o) return;
  put("#site-pick", `<b>${esc(o.site.name)}</b><span>${esc(o.site.cluster)} · ${o.site.n_assets} motors</span>`);
  const tm = o.time, live = tm.phase === "live";
  put("#phase", live ? `<i></i>Week ${tm.week} · day ${tm.day}` : `<i></i>Baseline · day ${Math.min(tm.day, tm.baseline_days)} of ${tm.baseline_days}`);
  $("#phase").className = "phase hide-sm " + (live ? "live" : "base");
  const n = openCount();
  put("#bell", icon("bell") + (n ? `<span class="dotc">${n}</span>` : ""));
  const r = ROLES[S.role];
  put("#me", `<span class="avatar">${esc(initials(S.who || (r ? r.label : "?")))}</span><span>${esc(S.who || "Add your name")}<small>${esc(r ? r.label : "Choose a workspace")}</small></span>`);
  renderNav();
  document.title = (n ? `(${n}) ` : "") + (S.route.arg || t(S.route.page)) + " · KAAN";
  const la = o.latest_alert;                  // tell whoever has the app open that something new came in
  if (la && S.lastAlert != null && la.id > S.lastAlert && S.route.page !== "alerts") {
    toast("New alert: " + la.title, la.severity === "critical" ? "bad" : "info");
    if (navigator.vibrate && navigator.userActivation && navigator.userActivation.hasBeenActive && la.severity !== "info") navigator.vibrate(120);
  }
  S.lastAlert = la ? la.id : 0;
  demoChrome();
}

/* ------------------------------------------------------------------ popovers */
let popEl = null;
function closePop() { if (popEl) { popEl.remove(); popEl = null; } }
function popover(anchor, html) {
  closePop();
  const r = anchor.getBoundingClientRect();
  popEl = document.createElement("div");
  popEl.className = "pop"; popEl.innerHTML = html;
  document.body.appendChild(popEl);
  const w = popEl.offsetWidth;
  popEl.style.top = r.bottom + 8 + "px";
  popEl.style.left = clamp(r.right - w, 12, window.innerWidth - w - 12) + "px";
}
async function bellPop(anchor) {
  popover(anchor, `<h5>Open alerts</h5><div style="padding:10px 14px">${sk(60)}</div>`);
  const d = await get("/api/alerts").catch(() => null); if (!popEl || !d) return;
  popEl.innerHTML = `<h5>Open alerts · ${d.open.length}</h5>${d.open.length ? d.open.slice(0, 6).map((a) => `<a class="mi" href="#/motors/${esc(a.asset_id)}" style="align-items:flex-start"><span class="sev ${esc(a.severity)}">${icon(a.group === "health" ? "activity" : "zap")}</span><span style="min-width:0"><b style="display:block;font-weight:600;line-height:1.3">${esc(a.title)}</b><span class="note">${esc(a.when)}</span></span></a>`).join("")
    : `<div class="mi" style="color:var(--text-3)">${icon("checkc")}Nothing needs doing right now</div>`}<hr><a class="mi" href="#/alerts">${icon("bell")}All alerts<small>${icon("chev")}</small></a>`;
  popEl.style.width = "360px";
}
function mePop(anchor) {
  const r = ROLES[S.role], th = store.get("theme", "system") || "system";
  popover(anchor, `<div style="padding:14px;display:flex;gap:12px;align-items:center"><span class="avatar" style="width:40px;height:40px">${esc(initials(S.who || "?"))}</span><div><b>${esc(S.who || "No name set")}</b><div class="note">${esc(r ? r.label : "No workspace chosen")}</div></div></div><hr>
    <button class="mi" data-who>${icon("user")}${S.who ? "Change name" : "Set your name"}</button>
    <button class="mi" data-role-pick>${icon("users")}Switch workspace<small>${esc(r ? r.label : "")}</small></button><hr>
    <h5>Language</h5><div class="seg">${Object.entries(LANGS).map(([k, l]) => `<button data-lang="${k}" aria-pressed="${S.lang === k}">${l}</button>`).join("")}</div>
    <h5>Theme</h5><div class="seg">${[["light", "sun"], ["dark", "moon"], ["system", "monitor"]].map(([k, ic]) => `<button data-theme-set="${k}" aria-pressed="${th === k}" aria-label="${k}">${icon(ic)}</button>`).join("")}</div><hr>
    <a class="mi" href="#/settings">${icon("cog")}${esc(t("settings"))}</a>`);
}

/* ------------------------------------------------------------------ search (Ctrl+K) */
let cmdSel = 0, cmdItems = [];
function cmdBuild(q) {
  q = q.trim().toLowerCase();
  const pages = Object.values(PAGES).map((P) => ({ g: "Pages", ico: P.ico, label: t(P.key), sub: t(GROUP_OF[P.key] || ""), href: "#/" + P.key }));
  const motors = (S.ov ? S.ov.assets : []).map((m) => ({ g: "Motors", ico: "motor", label: `${m.id} · ${m.name}`, sub: m.location || m.panel, href: "#/motors/" + m.id }));
  const alerts = ((S.ui.aData && S.ui.aData.open) || []).map((a) => ({ g: "Open alerts", ico: "bell", label: a.title, sub: a.asset_id, href: "#/motors/" + a.asset_id }));
  const acts = [
    { g: "Actions", ico: "share", label: "Share this week's summary", act: "share" },
    { g: "Actions", ico: S.theme === "dark" ? "sun" : "moon", label: S.theme === "dark" ? "Switch to light theme" : "Switch to dark theme", act: "theme" },
    { g: "Actions", ico: "users", label: "Switch workspace", act: "role" },
    { g: "Actions", ico: "monitor", label: "Open the wall screen", href: "/floor", ext: 1 },
    { g: "Actions", ico: "qr", label: "Print motor labels", href: "/labels", ext: 1 },
    { g: "Actions", ico: "file", label: "Open the verification report", href: "/report", ext: 1 },
    { g: "Actions", ico: "down", label: "Download the savings ledger (CSV)", href: "/api/ledger.csv", ext: 1 },
  ];
  const all = [...pages, ...motors, ...alerts, ...acts];
  cmdItems = (q ? all.filter((x) => `${x.label} ${x.sub || ""} ${x.g}`.toLowerCase().includes(q)) : [...pages.slice(0, 6), ...motors.slice(0, 5), ...acts.slice(0, 3)]).slice(0, 40);
  cmdSel = clamp(cmdSel, 0, Math.max(cmdItems.length - 1, 0));
  let g = "", h = "";
  cmdItems.forEach((x, i) => {
    if (x.g !== g) { g = x.g; h += `<h5>${esc(g)}</h5>`; }
    h += `<a role="option" data-cmd="${i}" href="${x.href || "#"}" ${x.ext ? 'target="_blank" rel="noopener"' : ""} aria-selected="${i === cmdSel}">${icon(x.ico)}<span>${esc(x.label)}</span>${x.sub ? `<small>${esc(x.sub)}</small>` : ""}</a>`;
  });
  $("#cmdk-list").innerHTML = h || `<div class="empty" style="padding:24px">No results for “${esc(q)}”</div>`;
  const sel = $("#cmdk-list [aria-selected=true]"); if (sel) sel.scrollIntoView({ block: "nearest" });
}
function cmdOpen() { closePop(); const d = $("#cmdk"); $("#cmdk-ico").innerHTML = icon("search"); $("#cmdk-q").value = ""; cmdSel = 0; cmdBuild(""); if (!d.open) d.showModal(); $("#cmdk-q").focus(); }
async function cmdRun(i) {
  const x = cmdItems[i]; if (!x) return;
  $("#cmdk").close();
  if (x.act === "share") return shareWeek();
  if (x.act === "theme") return setTheme(S.theme === "dark" ? "light" : "dark");
  if (x.act === "role") return pickRole();
  if (x.ext) return window.open(x.href, "_blank", "noopener");
  location.hash = x.href;
}
$("#cmdk-q").addEventListener("input", (e) => { cmdSel = 0; cmdBuild(e.target.value); });
$("#cmdk-q").addEventListener("keydown", (e) => {
  if (e.key === "ArrowDown") { cmdSel = Math.min(cmdSel + 1, cmdItems.length - 1); cmdBuild(e.target.value); e.preventDefault(); }
  else if (e.key === "ArrowUp") { cmdSel = Math.max(cmdSel - 1, 0); cmdBuild(e.target.value); e.preventDefault(); }
  else if (e.key === "Enter") { e.preventDefault(); cmdRun(cmdSel); }
});
$("#cmdk").addEventListener("click", (e) => { if (e.target.id === "cmdk") return $("#cmdk").close(); const a = e.target.closest("[data-cmd]"); if (a) { e.preventDefault(); cmdRun(Number(a.dataset.cmd)); } });

/* ------------------------------------------------------------------ preferences */
function setTheme(v) {
  if (v === "system") { store.set("theme", ""); v = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"; } else store.set("theme", v);
  S.theme = v; document.documentElement.dataset.theme = v === "dark" ? "dark" : "";
  if (v !== "dark") delete document.documentElement.dataset.theme;
  S.html = {}; CHARTS.clear(); refresh(); chrome(); if (popEl) closePop();
}
function setLang(v) { S.lang = v; store.set("lang", v); document.documentElement.lang = v; closePop(); mount(); }
async function pickRole(first = false, go = first) {
  const r = await askRole(first);
  if (!r) return;
  S.role = r; store.set("role", r); chrome();
  toast(`Workspace: ${ROLES[r].label}. KAAN will open on ${t(ROLES[r].home)}.`, "ok");
  if (go || S.route.page === "overview") location.hash = "#/" + ROLES[r].home;
  S.html = {}; refresh();
}

/* ------------------------------------------------------------------ demo panel (the simulator, not part of KAAN) */
let demoOpen = false;
function demoChrome() {
  const sim = S.ov && S.ov.sim, root = $("#demo-root");
  if (!sim) { if (root.innerHTML) root.innerHTML = ""; return; }
  if (!$("#demo-fab")) root.innerHTML = `<button class="demo-fab" id="demo-fab" aria-expanded="false" aria-controls="demo-panel"><span class="hz"></span><span>Demo factory</span><b id="demo-clock"></b></button><div class="demo-panel" id="demo-panel" hidden></div>`;
  const tm = S.ov.time;
  $("#demo-clock").textContent = `Day ${tm.day} · ${tm.date.split(" ")[0]} ${tm.hhmm}${sim.jumping ? " · jumping" : ""}`;
  if (!demoOpen) return;
  const sp = sim.paused ? 0 : sim.speed;
  put("#demo-speed", [[0, "Pause"], [1, "1 min/s"], [60, "1 h/s"], [360, "6 h/s"], [720, "12 h/s"]].map(([v, l]) => `<button class="d" data-speed="${v}" aria-pressed="${v === sp}">${l}</button>`).join(""));
  if (document.activeElement !== $("#demo-adopt")) { $("#demo-adopt").value = Math.round(sim.adoption * 100); $("#demo-adopt-v").textContent = Math.round(sim.adoption * 100); }
  if (sim.error && !S.ui.simErr) { S.ui.simErr = 1; toast("Simulator stopped: " + sim.error.split("\n")[0], "bad"); }
}
function demoToggle() {
  demoOpen = !demoOpen;
  const p = $("#demo-panel"); p.hidden = !demoOpen; $("#demo-fab").setAttribute("aria-expanded", String(demoOpen));
  if (!demoOpen) return;
  delete S.html["#demo-speed"];
  p.innerHTML = `<header><b>Demo factory</b><p>A simulator stands in for the motors and the people. It is not part of KAAN, and a real gateway has no such panel.</p></header>
    <section><h6>Speed</h6><div class="db" id="demo-speed"></div></section>
    <section><h6>Jump ahead</h6><div class="db"><button class="d" data-jump="15">Go to day 15</button><button class="d" data-jump="week">+1 week</button></div></section>
    <section><h6>Staff act on <span id="demo-adopt-v">75</span>% of alerts</h6><input type="range" id="demo-adopt" min="0" max="100" step="5" aria-label="Share of alerts the simulated staff act on"></section>
    <section><h6>Seed a motor fault</h6><div class="db"><button class="d" data-inj="bearing" data-a="W1">Bearing wear on W1</button><button class="d" data-inj="drawing_more" data-a="G1">G1 draws 12% more</button></div></section>
    <section><h6>Seed an install mistake</h6><div class="db">
      <button class="d" data-inj="ct_reversed" data-a="C1">C1 CT backwards</button><button class="d" data-inj="ct_wrong_phase" data-a="P1">P1 CT wrong phase</button>
      <button class="d" data-inj="ct_swap" data-a="W1" data-b="W2">W1 and W2 cables swapped</button><button class="d" data-inj="no_voltage" data-a="P2">PN-C fuse missing</button>
      <button class="d" data-inj="node_loose" data-a="W1">W1 node loose</button><button class="d" data-inj="node_far" data-a="C1">C1 node out of range</button>
      <button class="d" data-fix>Electrician fixes them</button></div></section>`;
  demoChrome();
}
async function demoClick(b) {
  if (b.id === "demo-fab" || b.closest("#demo-fab")) { demoToggle(); return true; }
  if (b.dataset.speed != null) { const v = Number(b.dataset.speed); await post("/sim/speed", { speed: v || 60, paused: v === 0 }); return true; }
  if (b.dataset.jump === "15") { await post("/sim/jump", { day: 15, minute: 420 }); toast("Running the two-week baseline. This takes about half a minute."); return true; }
  if (b.dataset.jump === "week") { await post("/sim/jump", { day: S.ov.time.day + 7, minute: S.ov.time.t % 1440 }); toast("Jumping a week ahead."); return true; }
  if (b.dataset.inj) {
    const body = { kind: b.dataset.inj, asset_id: b.dataset.a };
    if (b.dataset.b) body.other = b.dataset.b;
    if (b.dataset.inj === "drawing_more") body.factor = 1.12;
    const r = await post("/sim/inject", body);
    toast(r.ok ? `Seeded: ${b.textContent}. It shows up within a few simulated minutes${b.dataset.inj.startsWith("ct") || b.dataset.inj.startsWith("node") || b.dataset.inj === "no_voltage" ? " on the installation page" : ""}.` : r.error, r.ok ? "ok" : "bad");
    return true;
  }
  if (b.dataset.fix != null) { await post("/sim/fix_install", {}); toast("CTs turned round and moved to the right phase, fuse fitted, nodes re-mounted. Swapped cables stay: fix them with the switch test.", "ok"); return true; }
  return false;
}

/* ------------------------------------------------------------------ events */
document.addEventListener("click", async (e) => {
  if (popEl && !e.target.closest(".pop") && !e.target.closest("#bell, #me")) closePop();
  const row = e.target.closest("tr[data-href]");
  if (row && !e.target.closest("a, button")) { location.hash = row.dataset.href; return; }
  const b = e.target.closest("button, a"); if (!b) return;
  if (b.id === "burger" || b.dataset.drawer != null) return drawer(!$("#side").classList.contains("open"));
  if (b.id === "search-btn") return cmdOpen();
  if (b.id === "bell") return popEl ? closePop() : bellPop(b);
  if (b.id === "me") return popEl ? closePop() : mePop(b);
  if (await demoClick(b)) return;
  if (await installClick(b)) return;
  if (b.dataset.ack) {
    if (!S.who && !(await askWho())) { toast("A name is needed. Every saving in the ledger is confirmed by a named person."); return; }
    b.disabled = true;
    const id = Number(b.dataset.ack), r = S.ov && S.ov.sim ? await post("/sim/act", { alert_id: id, by: S.who }) : await post("/api/ack", { id, by: S.who });
    toast(r.ok === false ? "It had already stopped by itself. Nothing to claim." : "Marked done. The saving is credited once the meter confirms it.", r.ok === false ? "info" : "ok");
    return refresh();
  }
  if (b.dataset.share != null) { closePop(); return shareWeek().catch(() => toast("Could not build the summary.", "bad")); }
  if (b.dataset.rolePick != null) { closePop(); return pickRole(); }
  if (b.dataset.who != null) { closePop(); await askWho(); chrome(); S.html = {}; return refresh(); }
  if (b.dataset.lang) return setLang(b.dataset.lang);
  if (b.dataset.themeSet) return setTheme(b.dataset.themeSet);
  if (b.dataset.reset != null) { ["lang", "role", "who", "theme", "mview"].forEach((k) => store.set(k, "")); location.reload(); return; }
  if (b.dataset.mf) { S.ui.m.f = b.dataset.mf; return motorsList(); }
  if (b.dataset.mv) { S.ui.m.view = b.dataset.mv; store.set("mview", b.dataset.mv); return motorsList(); }
  if (b.dataset.av) { S.ui.a.view = b.dataset.av; return S.ui.aData && renderAlerts(S.ui.aData); }
  if (b.dataset.ag) { S.ui.a.grp = b.dataset.ag; return S.ui.aData && renderAlerts(S.ui.aData); }
  if (b.dataset.mdtab) { S.ui.mdTab = b.dataset.mdtab; CHARTS.clear(); return S.ui.mdData && renderMotorDetail(S.ui.mdData); }
  if (b.dataset.week) { S.ui.week = Number(b.dataset.week); return loadWeek(); }
  if (b.dataset.itab) { S.ui.intTab = b.dataset.itab; return PAGES.integrations.update(); }
  if (b.dataset.lall != null) { S.ui.lall = !S.ui.lall; return S.ui.lData && renderLedger(S.ui.lData); }
});
document.addEventListener("input", (e) => {
  if (e.target.id === "m-q") { S.ui.m.q = e.target.value; motorsList(); }
  else if (e.target.id === "l-q") { S.ui.lq = e.target.value; if (S.ui.lData) renderLedger(S.ui.lData); }
  else if (e.target.id === "demo-adopt") $("#demo-adopt-v").textContent = e.target.value;
});
document.addEventListener("change", (e) => { if (e.target.id === "demo-adopt") post("/sim/adoption", { adoption: Number(e.target.value) / 100 }); });
document.addEventListener("toggle", (e) => { const d = e.target; if (d.dataset && d.dataset.det) (d.open ? S.open.add(Number(d.dataset.det)) : S.open.delete(Number(d.dataset.det))); }, true);
document.addEventListener("keydown", (e) => {
  const typing = e.target.closest && e.target.closest("input, textarea, select, [contenteditable]");
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); cmdOpen(); }
  else if (e.key === "/" && !typing) { e.preventDefault(); cmdOpen(); }
  else if (e.key === "Escape") { closePop(); drawer(false); if (demoOpen) demoToggle(); }
});
$("#scrim").addEventListener("click", () => drawer(false));
window.addEventListener("resize", closePop);
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { if (!store.get("theme")) setTheme("system"); });

/* ------------------------------------------------------------------ loop */
let busy = false;
async function loop() {
  if (busy) return; busy = true;
  try {
    S.ov = await get("/api/overview"); S.online = true;
    chrome();
    const P = PAGES[S.route.page];
    if (P && P.update && !S.hover && tick % P.every === 0) await P.update(S.route.arg, tick);
    tick++;
  } catch (e) { S.online = false; chrome(); console.debug(e); }
  busy = false;
}

/* ------------------------------------------------------------------ start */
(function boot() {
  $("#burger").innerHTML = icon("menu");
  $("#search-btn").innerHTML = `${icon("search")}<span class="lbl">Search motors, alerts, pages</span><kbd>Ctrl K</kbd>`;
  // links from the first dashboard and from printed labels:  /?tab=motors&asset=W1   /?tab=alerts&lang=ta   /?open=fix
  const Q = new URLSearchParams(location.search);
  if (LANGS[Q.get("lang")]) { S.lang = Q.get("lang"); store.set("lang", S.lang); }
  if (Q.get("open") === "fix") S.ui.openAll = true;
  const legacy = { today: "overview", motors: "motors", alerts: "alerts", savings: "savings", more: "devices" }[Q.get("tab")];
  if (legacy) history.replaceState(null, "", "/" + "#/" + legacy + (Q.get("asset") ? "/" + encodeURIComponent(Q.get("asset")) : ""));
  document.documentElement.lang = S.lang;
  const deepLink = !!location.hash.replace(/^#\/?/, "");
  mount();
  loop().then(() => { if (!S.role) pickRole(true, !deepLink); });
  setInterval(loop, 1000);
})();
