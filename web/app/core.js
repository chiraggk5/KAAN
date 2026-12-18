/* KAAN web app — core: state, gateway calls, formatting, icons, translations, charts, dialogs, toasts.
   Plain JavaScript, no libraries and no network beyond the gateway, so it runs on the factory's own Wi-Fi. */
"use strict";

/* ------------------------------------------------------------------ state */
const store = {
  get(k, d = "") { try { return localStorage.getItem("kaan." + k) ?? d; } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem("kaan." + k, v); } catch (e) { /* private window */ } },
};
const S = {
  lang: store.get("lang", "en"),
  role: store.get("role", ""),
  who: store.get("who", ""),
  theme: document.documentElement.dataset.theme || "light",
  ov: null,            // the latest /api/overview
  online: false,
  route: { page: "overview", arg: null },
  html: {},            // last HTML written per region, so unchanged regions are not touched
  ui: {},              // per-page view state (filters, tabs, selections)
  open: new Set(),     // fix-steps panels the user opened
  lastAlert: null,
  hover: false,        // pointer over a chart: hold re-renders so the tooltip stays put
};

/* ------------------------------------------------------------------ helpers */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const n0 = (v) => (v == null ? "–" : Math.round(v).toLocaleString("en-IN"));
const rs = (v) => (v == null ? "–" : "₹" + n0(v));
const f1 = (v, d = 1) => (v == null || Number.isNaN(Number(v)) ? "–" : Number(v).toFixed(d));
const pct = (v) => (v == null ? "–" : Math.round(v) + "%");
const hhmm = (t) => { const m = ((t % 1440) + 1440) % 1440; return String(Math.floor(m / 60)).padStart(2, "0") + ":" + String(m % 60).padStart(2, "0"); };
const ago = (m) => (m == null ? "never" : m < 2 ? "just now" : m < 120 ? `${m} min ago` : m < 2880 ? `${Math.round(m / 60)} h ago` : `${Math.round(m / 1440)} days ago`);
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const initials = (s) => (s || "?").trim().split(/\s+/).map((w) => w[0]).slice(0, 2).join("").toUpperCase();
const LANGS = { en: "English", hi: "हिन्दी", ta: "தமிழ்" };

function put(sel, html) {
  if (S.html[sel] === html) return false;
  const el = typeof sel === "string" ? $(sel) : sel;
  if (!el) return false;
  S.html[sel] = html; el.innerHTML = html;
  return true;
}

/* ------------------------------------------------------------------ gateway */
async function get(path) {
  const sep = path.includes("?") ? "&" : "?";
  const r = await fetch(path + (path.startsWith("/api/") ? `${sep}lang=${S.lang}` : ""), { cache: "no-store" });
  if (!r.ok) throw new Error(path + " " + r.status);
  return r.json();
}
async function post(path, body) {
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
  return r.json().catch(() => ({ ok: false, error: "No answer from the gateway" }));
}

/* ------------------------------------------------------------------ icons (24px, stroked) */
const IP = {
  home: '<path d="M3 10.5 12 3l9 7.5"/><path d="M5 9.5V21h14V9.5"/><path d="M10 21v-6h4v6"/>',
  motor: '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M2 12h3M19 12h3M4.9 19.1 7 17M17 7l2.1-2.1"/>',
  bell: '<path d="M6 8a6 6 0 1 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.9 1.9 0 0 0 3.4 0"/>',
  shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z"/><path d="m9 12 2 2 4-4"/>',
  file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z"/><path d="M14 2v6h6M8 13h8M8 17h5"/>',
  trend: '<path d="m3 17 6-6 4 4 8-8"/><path d="M14 7h7v7"/>',
  wrench: '<path d="M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.5 2.5-2.4-.6-.6-2.4Z"/>',
  cpu: '<rect x="5" y="5" width="14" height="14" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M2 15h3M19 9h3M19 15h3"/>',
  msg: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2Z"/>',
  plug: '<path d="M9 2v6M15 2v6M7 8h10v4a5 5 0 0 1-10 0Z"/><path d="M12 17v5"/>',
  flask: '<path d="M9 3h6M10 3v6L4.5 19a1.5 1.5 0 0 0 1.3 2h12.4a1.5 1.5 0 0 0 1.3-2L14 9V3"/><path d="M7 15h10"/>',
  cog: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1Z"/>',
  monitor: '<rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8M12 17v4"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/>',
  menu: '<path d="M3 6h18M3 12h18M3 18h18"/>',
  x: '<path d="M18 6 6 18M6 6l12 12"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  moon: '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8Z"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
  users: '<circle cx="9" cy="8" r="4"/><path d="M2 21a7 7 0 0 1 14 0M16 3.1a4 4 0 0 1 0 7.8M22 21a7 7 0 0 0-4-6.3"/>',
  chev: '<path d="m9 18 6-6-6-6"/>',
  left: '<path d="m15 18-6-6 6-6"/>',
  down: '<path d="M12 3v12M7 10l5 5 5-5M5 21h14"/>',
  print: '<path d="M6 9V2h12v7"/><rect x="2" y="9" width="20" height="9" rx="2"/><path d="M6 14h12v8H6Z"/>',
  share: '<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.6 13.5 6.8 4M15.4 6.5l-6.8 4"/>',
  qr: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><path d="M14 14h3v3h-3zM20 14v.01M14 20h.01M17 20h4v-3"/>',
  check: '<path d="M20 6 9 17l-5-5"/>',
  checkc: '<circle cx="12" cy="12" r="10"/><path d="m8 12 3 3 5-6"/>',
  warn: '<path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z"/><path d="M12 9v4M12 17h.01"/>',
  info: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
  zap: '<path d="M13 2 3 14h9l-1 8 10-12h-9Z"/>',
  leaf: '<path d="M11 20A7 7 0 0 1 4 13c0-6 7-10 16-10 0 9-4 16-10 16"/><path d="M4 21c4-5 7-7 11-9"/>',
  rupee: '<path d="M6 3h12M6 8h12M14 21 6 13h3a5 5 0 0 0 0-10"/>',
  ext: '<path d="M15 3h6v6M10 14 21 3M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>',
  clock: '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
  activity: '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
  grid: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  list: '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>',
  lock: '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
  battery: '<rect x="2" y="7" width="17" height="10" rx="2"/><path d="M22 11v2M6 10v4M10 10v4"/>',
  signal: '<path d="M2 20h.01M7 20v-4M12 20v-8M17 20V8M22 4v16"/>',
  db: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
  globe: '<circle cx="12" cy="12" r="10"/><path d="M2 12h20M12 2a15 15 0 0 1 0 20M12 2a15 15 0 0 0 0 20"/>',
  play: '<path d="m6 4 14 8-14 8Z"/>',
  pause: '<path d="M7 4h3v16H7zM14 4h3v16h-3z"/>',
  ff: '<path d="m4 5 8 7-8 7ZM12 5l8 7-8 7Z"/>',
  swap: '<path d="M7 4 3 8l4 4M3 8h14M17 20l4-4-4-4M21 16H7"/>',
  thermo: '<path d="M14 14.8V4a2 2 0 0 0-4 0v10.8a4 4 0 1 0 4 0Z"/>',
  calendar: '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
  copy: '<rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
  more: '<circle cx="5" cy="12" r="1.5"/><circle cx="12" cy="12" r="1.5"/><circle cx="19" cy="12" r="1.5"/>',
  help: '<circle cx="12" cy="12" r="10"/><path d="M9.1 9a3 3 0 0 1 5.8 1c0 2-3 3-3 3M12 17h.01"/>',
  hash: '<path d="M4 9h16M4 15h16M10 3 8 21M16 3l-2 18"/>',
};
const icon = (n, cls = "i") => `<svg class="${cls}" viewBox="0 0 24 24" aria-hidden="true">${IP[n] || IP.info}</svg>`;

/* ------------------------------------------------------------------ translations
   Navigation and the words people see most are in three languages. Alerts, fix steps and messages come
   from the gateway already translated. Anything not listed here falls back to English. */
const T = {
  en: {
    g_operate: "Operate", g_prove: "Prove", g_setup: "Install & devices", g_system: "System",
    overview: "Overview", motors: "Motors", alerts: "Alerts", floor: "Shop floor", savings: "Savings ledger", reports: "Reports",
    opportunities: "Upgrade leads", install: "Installation", devices: "Devices", notifications: "Text messages",
    integrations: "Integrations", evidence: "Evidence", settings: "Settings", menu: "Menu", savings_s: "Savings",
    done: "Done", doneOff: "Done, switched off", fix: "How to fix it", search: "Search", open: "Open",
    noAlerts: "Nothing needs doing right now", noAlertsSub: "Alerts appear here when a motor runs with nothing to do or starts to fail.",
    payTitle: "Is KAAN paying for itself?", share: "Share this week",
    hello: "Good to see you", running: "running", idle: "idle", off: "off",
  },
  hi: {
    g_operate: "संचालन", g_prove: "प्रमाण", g_setup: "इंस्टॉल और उपकरण", g_system: "सिस्टम",
    overview: "सारांश", motors: "मोटर", alerts: "अलर्ट", floor: "शॉप फ्लोर", savings: "बचत लेजर", reports: "रिपोर्ट",
    opportunities: "अपग्रेड सुझाव", install: "इंस्टॉलेशन", devices: "उपकरण", notifications: "SMS संदेश",
    integrations: "इंटीग्रेशन", evidence: "प्रमाण अध्ययन", settings: "सेटिंग्स", menu: "मेनू", savings_s: "बचत",
    done: "हो गया", doneOff: "हो गया, बंद किया", fix: "कैसे ठीक करें", search: "खोजें", open: "खोलें",
    noAlerts: "अभी कुछ करने की ज़रूरत नहीं", noAlertsSub: "जब कोई मोटर बिना काम चलेगी या खराब होने लगेगी, अलर्ट यहाँ आएगा।",
    payTitle: "क्या KAAN अपनी लागत निकाल रहा है?", share: "इस हफ्ते का सार भेजें",
    hello: "स्वागत है", running: "चालू", idle: "बेकार चालू", off: "बंद",
  },
  ta: {
    g_operate: "இயக்கம்", g_prove: "சான்று", g_setup: "நிறுவல் & கருவிகள்", g_system: "அமைப்பு",
    overview: "மேலோட்டம்", motors: "மோட்டார்கள்", alerts: "அலர்ட்", floor: "தொழிற்கூடம்", savings: "சேமிப்பு லெட்ஜர்", reports: "அறிக்கைகள்",
    opportunities: "மேம்பாட்டு பரிந்துரை", install: "நிறுவல்", devices: "கருவிகள்", notifications: "SMS செய்திகள்",
    integrations: "இணைப்புகள்", evidence: "சான்று ஆய்வு", settings: "அமைப்புகள்", menu: "மெனு", savings_s: "சேமிப்பு",
    done: "முடிந்தது", doneOff: "முடிந்தது, நிறுத்தினேன்", fix: "சரிசெய்வது எப்படி", search: "தேடு", open: "திற",
    noAlerts: "இப்போது செய்ய வேண்டியது எதுவும் இல்லை", noAlertsSub: "மோட்டார் வேலையின்றி ஓடினாலோ பழுதடையத் தொடங்கினாலோ அலர்ட் இங்கே வரும்.",
    payTitle: "KAAN தன் செலவை ஈட்டுகிறதா?", share: "இந்த வாரத்தைப் பகிர்",
    hello: "வணக்கம்", running: "ஓடுகிறது", idle: "வீணாக ஓடுகிறது", off: "நிறுத்தம்",
  },
};
const t = (k) => (T[S.lang] && T[S.lang][k]) ?? T.en[k] ?? k;

/* ------------------------------------------------------------------ who uses it */
const ROLES = {
  owner: { label: "Owner", desc: "Money saved, payback and the weekly summary", home: "overview", ico: "rupee", tone: "green" },
  supervisor: { label: "Shift supervisor", desc: "What needs hands now, and the lock-up check", home: "floor", ico: "monitor", tone: "amber" },
  technician: { label: "Maintenance technician", desc: "Alerts with fix steps, motor health", home: "alerts", ico: "wrench", tone: "red" },
  installer: { label: "Installer / electrician", desc: "Check every CT and node, then sign off", home: "install", ico: "zap", tone: "blue" },
  auditor: { label: "Auditor or lender", desc: "The savings ledger and verification report", home: "savings", ico: "shield", tone: "cyan" },
};

/* ------------------------------------------------------------------ toasts */
let lastToast = { m: "", t: 0 };
function toast(msg, kind = "info") {
  if (msg === lastToast.m && Date.now() - lastToast.t < 15000) return;
  lastToast = { m: msg, t: Date.now() };
  const el = document.createElement("div");
  el.className = "toast";
  el.innerHTML = icon(kind === "ok" ? "checkc" : kind === "bad" ? "warn" : "info") + `<div>${esc(msg)}</div>`;
  $("#toasts").appendChild(el);
  setTimeout(() => el.remove(), 4200);
}

/* ------------------------------------------------------------------ dialogs */
function dialog(html, onClick) {
  return new Promise((resolve) => {
    const d = $("#dlg");
    d.innerHTML = html;
    let done = false;
    const finish = (v) => { if (done) return; done = true; if (d.open) d.close(); resolve(v); };
    d.onclick = (e) => {
      if (e.target === d) return finish(null);
      const b = e.target.closest("[data-close]");
      if (b) return finish(b.dataset.close || null);
      if (onClick) onClick(e, finish);
    };
    d.onclose = () => finish(null);
    d.showModal();
    const f = d.querySelector("[autofocus]"); if (f) f.focus();
  });
}

function askWho() {
  const staff = (S.ov && S.ov.site.staff) || [];
  return dialog(`<div class="dlg-h"><h2>Who is confirming?</h2><p>Your name goes in the savings ledger next to every alert you confirm.</p></div>
    <div class="dlg-b"><div class="picks">${staff.map((p) => `<button type="button" data-pick="${esc(p.name)}" aria-pressed="${p.name === S.who}"><b>${esc(p.name)}</b><span>${esc(p.role || "")}</span></button>`).join("")}</div>
      <div class="field"><label for="who-other">Someone else</label><div class="row"><input class="input" id="who-other" maxlength="40" placeholder="Type a name" style="flex:1"><button class="btn secondary" type="button" data-use>Use</button></div></div></div>
    <div class="dlg-f"><button class="btn ghost" data-close>Cancel</button></div>`,
  (e, finish) => {
    const p = e.target.closest("[data-pick]");
    const v = p ? p.dataset.pick : e.target.closest("[data-use]") ? $("#who-other").value.trim().slice(0, 40) : "";
    if (v) { S.who = v; store.set("who", v); finish(v); }
  });
}

function askRole(first = false) {
  return dialog(`<div class="dlg-h"><h2>${first ? "Welcome to KAAN" : "Switch workspace"}</h2><p>${first ? "Which best describes you? KAAN opens on the page you need most. You can switch at any time." : "KAAN opens on the page this role needs most. Every page stays available from the menu."}</p></div>
    <div class="dlg-b"><div class="roles">${Object.entries(ROLES).map(([k, r]) => `<button type="button" data-role="${k}" aria-pressed="${S.role === k}"><span class="ico ${r.tone}">${icon(r.ico)}</span><span><b>${esc(r.label)}</b><span>${esc(r.desc)}</span></span></button>`).join("")}</div></div>
    <div class="dlg-f"><button class="btn ghost" data-close>${first ? "Skip" : "Cancel"}</button></div>`,
  (e, finish) => { const b = e.target.closest("[data-role]"); if (b) finish(b.dataset.role); });
}

function askNumber(title, sub, value, unit) {
  return dialog(`<div class="dlg-h"><h2>${esc(title)}</h2><p>${esc(sub)}</p></div>
    <div class="dlg-b"><div class="field"><label for="num-in">${esc(unit)}</label><input class="input" id="num-in" type="number" inputmode="decimal" value="${esc(value)}" autofocus></div></div>
    <div class="dlg-f"><button class="btn ghost" data-close>Cancel</button><button class="btn primary" data-ok>Save</button></div>`,
  (e, finish) => { if (e.target.closest("[data-ok]")) finish($("#num-in").value); });
}

async function shareWeek() {
  const r = await get("/api/summary");
  dialog(`<div class="dlg-h"><h2>This week, in a message</h2><p>For a partner, the bank or the family group. Copy it and paste it into WhatsApp or an SMS.</p></div>
    <div class="dlg-b"><textarea class="input" id="share-text" rows="9" readonly>${esc(r.text)}</textarea></div>
    <div class="dlg-f"><button class="btn ghost" data-close>Close</button>${navigator.share ? `<button class="btn secondary" data-send>${icon("share")}Share</button>` : ""}<button class="btn primary" data-copy>${icon("copy")}Copy</button></div>`,
  async (e) => {
    const ta = $("#share-text");
    if (e.target.closest("[data-copy]")) {
      let ok = false;
      try { await navigator.clipboard.writeText(ta.value); ok = true; } catch (x) { ta.select(); try { ok = document.execCommand("copy"); } catch (y) { /* old browser */ } }
      toast(ok ? "Copied. Paste it into WhatsApp or an SMS." : "Select the text and copy it.", ok ? "ok" : "info");
    }
    if (e.target.closest("[data-send]")) navigator.share({ text: ta.value }).catch(() => {});
  });
}

/* ------------------------------------------------------------------ charts
   Small SVG charts with a hover read-out. Colours come from CSS variables, so they follow the theme. */
const CHARTS = new Map();
const chartW = (o) => (window.innerWidth < 768 ? 400 : o.w || 720);
let chartSeq = 0;
function lineChart(series, o = {}) {
  if (!series || series.length < 2) return `<div class="empty" style="padding:28px">${icon("activity")}<div class="mt8">Collecting data</div></div>`;
  const W = chartW(o), H = o.h || (W < 500 ? 200 : 220), ml = 42, mr = 10, mt = 12, mb = 26, pw = W - ml - mr, ph = H - mt - mb;
  const t0 = series[0][0], t1 = series[series.length - 1][0];
  const vals = series.map((p) => p[1]).filter((v) => v != null);
  const max = Math.max(...vals, ...(o.lines || []).map((l) => l.v), 1e-6) * 1.12;
  const x = (tt) => ml + ((tt - t0) / Math.max(t1 - t0, 1)) * pw, y = (v) => mt + ph - (v / max) * ph;
  const color = o.color || "var(--chart-1)", id = "c" + ++chartSeq;
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(o.label || "chart")}">`;
  s += `<defs><linearGradient id="g${id}" x1="0" x2="0" y1="0" y2="1"><stop offset="0" style="stop-color:${color};stop-opacity:.22"/><stop offset="1" style="stop-color:${color};stop-opacity:0"/></linearGradient></defs>`;
  if (o.modes) {
    let i = 0;
    while (i < series.length) {
      const m = o.modes[i]; let j = i;
      while (j + 1 < series.length && o.modes[j + 1] === m) j++;
      if (m) s += `<rect x="${x(series[i][0]).toFixed(1)}" y="${mt}" width="${Math.max(x(series[j][0]) - x(series[i][0]) + pw / series.length, 1).toFixed(1)}" height="${ph}" style="fill:var(${m === 1 ? "--band-break" : "--band-shut"})"/>`;
      i = j + 1;
    }
  }
  for (let k = 0; k <= 3; k++) {
    const v = (max * k) / 3;
    s += `<line class="gridl" x1="${ml}" x2="${W - mr}" y1="${y(v).toFixed(1)}" y2="${y(v).toFixed(1)}"/>`;
    s += `<text class="axis" x="${ml - 8}" y="${(y(v) + 4).toFixed(1)}" text-anchor="end">${v >= 10 ? Math.round(v) : v.toFixed(1)}</text>`;
  }
  for (const l of o.lines || []) {
    s += `<line x1="${ml}" x2="${W - mr}" y1="${y(l.v).toFixed(1)}" y2="${y(l.v).toFixed(1)}" style="stroke:${l.c}" stroke-width="1.5" stroke-dasharray="5 4"/>`;
    s += `<text class="axis" x="${W - mr - 2}" y="${(y(l.v) - 5).toFixed(1)}" text-anchor="end" style="fill:${l.c}">${esc(l.t)}</text>`;
  }
  const every = o.tickEvery || 360, step = Math.max(1, Math.round((t1 - t0) / (W < 500 ? 3 : 5) / every)) * every;
  for (let tt = Math.ceil(t0 / step) * step; tt <= t1; tt += step)
    s += `<text class="axis" x="${x(tt).toFixed(1)}" y="${H - 7}" text-anchor="middle">${o.dayLabels ? "Day " + (Math.floor(tt / 1440) + 1) : hhmm(tt)}</text>`;
  const pts = series.filter((p) => p[1] != null).map((p) => `${x(p[0]).toFixed(1)},${y(p[1]).toFixed(1)}`).join(" ");
  if (o.fill !== false) s += `<polygon points="${ml},${mt + ph} ${pts} ${x(t1).toFixed(1)},${mt + ph}" fill="url(#g${id})"/>`;
  s += `<polyline points="${pts}" fill="none" style="stroke:${color}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>`;
  s += `<line class="cross" x1="0" x2="0" y1="${mt}" y2="${mt + ph}" visibility="hidden"/><circle r="4" style="fill:${color};stroke:var(--surface)" stroke-width="2" visibility="hidden"/></svg>`;
  CHARTS.set(id, { series, W, x, y, unit: o.unit || "", d: o.decimals ?? 1, dayLabels: o.dayLabels });
  return `<div class="chart" data-chart="${id}">${s}<div class="tip" hidden></div></div>`;
}

function barChart(days, o = {}) {
  if (!days || !days.length) return `<div class="empty" style="padding:28px">${icon("activity")}<div class="mt8">Collecting data</div></div>`;
  const W = chartW(o), H = o.h || (W < 500 ? 200 : 220), ml = 42, mr = 10, mt = 12, mb = 26, pw = W - ml - mr, ph = H - mt - mb;
  const max = Math.max(...days.map((d) => Math.max(d.waste, d.saved)), 1) * 1.12, bw = pw / days.length;
  const y = (v) => mt + ph - (v / max) * ph;
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(o.label || "Energy by day")}">`;
  const nb = days.filter((d) => d.baseline).length;
  if (nb) s += `<rect x="${ml}" y="${mt}" width="${(nb * bw).toFixed(1)}" height="${ph}" style="fill:var(--band-shut)"/><text class="axis" x="${ml + 8}" y="${mt + 15}">Baseline: nothing changed</text>`;
  for (let k = 0; k <= 3; k++) { const v = (max * k) / 3;
    s += `<line class="gridl" x1="${ml}" x2="${W - mr}" y1="${y(v).toFixed(1)}" y2="${y(v).toFixed(1)}"/><text class="axis" x="${ml - 8}" y="${(y(v) + 4).toFixed(1)}" text-anchor="end">${Math.round(v)}</text>`; }
  days.forEach((d, i) => {
    const x0 = ml + i * bw, w = Math.max(bw / 2 - 2, 1.5), r = Math.min(3, w / 2);
    s += `<rect x="${(x0 + 2).toFixed(1)}" y="${y(d.waste).toFixed(1)}" width="${w.toFixed(1)}" height="${(mt + ph - y(d.waste)).toFixed(1)}" rx="${r}" style="fill:var(--chart-3)"><title>Day ${d.day}: ${n0(d.waste)} kWh ran with nothing to do</title></rect>`;
    s += `<rect x="${(x0 + 2 + w).toFixed(1)}" y="${y(d.saved).toFixed(1)}" width="${w.toFixed(1)}" height="${(mt + ph - y(d.saved)).toFixed(1)}" rx="${r}" style="fill:var(--chart-2)"><title>Day ${d.day}: ${n0(d.saved)} kWh saved, verified</title></rect>`;
    if (days.length <= 8 || (d.day - 1) % (W < 500 ? 14 : 7) === 0) s += `<text class="axis" x="${(x0 + bw / 2).toFixed(1)}" y="${H - 7}" text-anchor="middle">Day ${d.day}</text>`;
  });
  return `<div class="chart">${s}</svg></div>`;
}

function ring(value, o = {}) {
  const size = o.size || 56, sw = o.sw || 6, r = (size - sw) / 2, c = 2 * Math.PI * r, v = clamp(value ?? 0, 0, 100);
  const col = o.color || (v >= 85 ? "var(--ok)" : v >= 60 ? "var(--warn)" : "var(--bad)");
  return `<svg class="ring" width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" role="img" aria-label="${esc(o.label || v + " of 100")}">
    <circle cx="${size / 2}" cy="${size / 2}" r="${r}" stroke-width="${sw}" style="stroke:var(--surface-3)"/>
    <circle cx="${size / 2}" cy="${size / 2}" r="${r}" stroke-width="${sw}" style="stroke:${col}" stroke-dasharray="${((c * v) / 100).toFixed(1)} ${c.toFixed(1)}" transform="rotate(-90 ${size / 2} ${size / 2})"/>
    <text x="50%" y="50%" text-anchor="middle" dominant-baseline="central">${value == null ? "–" : Math.round(value) + (o.suffix || "")}</text></svg>`;
}

function chartHover(e) {
  const box = e.target.closest(".chart[data-chart]");
  if (!box) { if (S.hover) { S.hover = false; $$(".chart .tip").forEach((x) => (x.hidden = true)); } return; }
  const c = CHARTS.get(box.dataset.chart); if (!c) return;
  S.hover = true;
  const svg = box.querySelector("svg"), rect = svg.getBoundingClientRect(), vx = ((e.clientX - rect.left) / rect.width) * c.W;
  let best = c.series[0], bd = Infinity;
  for (const p of c.series) { const d = Math.abs(c.x(p[0]) - vx); if (d < bd && p[1] != null) { bd = d; best = p; } }
  const px = c.x(best[0]), py = c.y(best[1]);
  const line = svg.querySelector(".cross"), dot = svg.querySelector("circle:last-of-type");
  line.setAttribute("x1", px); line.setAttribute("x2", px); line.setAttribute("visibility", "visible");
  dot.setAttribute("cx", px); dot.setAttribute("cy", py); dot.setAttribute("visibility", "visible");
  const tip = box.querySelector(".tip"); tip.hidden = false;
  tip.innerHTML = `<b>${f1(best[1], c.d)} ${esc(c.unit)}</b> · ${c.dayLabels ? "Day " + (Math.floor(best[0] / 1440) + 1) + " " : ""}${hhmm(best[0])}`;
  tip.style.left = (px / c.W) * rect.width + "px"; tip.style.top = (py / svg.viewBox.baseVal.height) * rect.height + "px";
}
document.addEventListener("pointermove", chartHover);
document.addEventListener("pointerleave", () => (S.hover = false));

/* ------------------------------------------------------------------ shared bits of UI */
const pill = (txt, tone = "", dot = false) => `<span class="pill ${tone}">${dot ? "<i></i>" : ""}${esc(txt)}</span>`;
const healthTone = (h) => (h == null ? "" : h >= 85 ? "ok" : h >= 60 ? "warn" : "bad");
const stateTone = { run: "ok", idle: "warn", off: "" };
const stateWord = (s) => t(s === "run" ? "running" : s);
const emptyState = (title, sub, ico = "checkc") => `<div class="empty"><div class="em-ico">${icon(ico)}</div><b>${esc(title)}</b>${sub ? `<div>${esc(sub)}</div>` : ""}</div>`;
const card = (title, body, o = {}) => `<section class="card ${o.cls || ""}"${o.id ? ` id="${o.id}"` : ""}>
  ${title ? `<div class="card-h"><h2>${o.ico ? icon(o.ico) : ""}${esc(title)}</h2>${o.right || ""}${o.sub ? `<p>${esc(o.sub)}</p>` : ""}</div>` : ""}
  <div class="card-b ${o.flush ? "flush" : ""}">${body}</div>${o.foot ? `<div class="card-f">${o.foot}</div>` : ""}</section>`;
const stat = (lbl, val, sub, o = {}) => `<div class="card stat">${o.ico ? `<span class="ico ${o.tone || "blue"}">${icon(o.ico)}</span>` : ""}
  <span class="lbl">${esc(lbl)}</span><span class="val ${o.vcls || ""}">${val}</span>${sub ? `<span class="sub">${sub}</span>` : ""}</div>`;
const table = (head, rows, o = {}) => `<div class="tbl"><table><thead><tr>${head.map((h) => `<th class="${h.r ? "r" : ""}">${esc(h.t ?? h)}</th>`).join("")}</tr></thead><tbody>${rows.join("") || `<tr><td colspan="${head.length}" class="muted">${esc(o.empty || "Nothing yet.")}</td></tr>`}</tbody></table></div>`;
const CAUSE = { break_idle: "Left on in a break", after_shift: "Left on after the shift", overnight: "Left on overnight",
  leak_repair: "Air leaks repaired", alignment_fix: "Alignment corrected", balance_fix: "Rotor balanced", vibration_fix: "Vibration fixed",
  repair: "Extra draw repaired", peak_shift: "Moved out of the evening peak" };
const IDLE = ["break_idle", "after_shift", "overnight"];
