/* KAAN gateway dashboard. Plain JavaScript, no libraries, no network beyond the gateway itself. */
"use strict";

const S = { lang: "en", tab: "today", ov: null, week: null, html: {}, open: new Set(), sheet: null, sims: null, who: "", lastAlert: null, lastToast: 0 };
try { S.who = localStorage.getItem("kaan.who") || ""; } catch (e) { /* private window: the name lasts for this visit only */ }
// Tap your name, don't type it: the person confirming is often wearing gloves, and the list keeps
// the ledger's names consistent ("Murugan", not "murgan", "Murugan M" and "MM").
function askWho() {
  return new Promise((resolve) => {
    const d = document.getElementById("whodlg"), staff = (S.ov && S.ov.site.staff) || [];
    document.getElementById("who-list").innerHTML = staff.map((p) => `<button type="button" data-pick="${esc(p.name)}"><b>${esc(p.name)}</b><span>${esc(p.role || "")}</span></button>`).join("");
    document.getElementById("who-other").value = "";
    let settled = false;
    const finish = (v) => {
      if (settled) return; settled = true;
      v = (v || "").trim().slice(0, 40);
      if (v) { S.who = v; try { localStorage.setItem("kaan.who", v); } catch (e) { /* see above */ } }
      if (d.open) d.close();
      resolve(!!v);
    };
    d.onclick = (e) => {
      const b = e.target.closest("[data-pick]");
      if (b) finish(b.dataset.pick);
      else if (e.target.id === "who-ok") finish(document.getElementById("who-other").value);
      else if (e.target.id === "who-cancel" || e.target === d) finish("");
    };
    d.onclose = () => finish("");
    d.showModal();
  });
}
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const n0 = (v) => Math.round(v ?? 0).toLocaleString("en-IN");
const rs = (v) => "₹" + n0(v);
const f1 = (v, d = 1) => (v == null ? "–" : Number(v).toFixed(d));
const hhmm = (t) => { const m = ((t % 1440) + 1440) % 1440; return String(Math.floor(m / 60)).padStart(2, "0") + ":" + String(m % 60).padStart(2, "0"); };

const L = {
  en: { today: "Today", motors: "Motors", alerts: "Alerts", savings: "Savings", more: "More",
    leaked: "Where the money leaked", actions: "Today's actions", done: "Done", doneOff: "Done, switched off", fix: "How to fix it",
    listening: (d, n) => `Day ${d} of ${n}. KAAN is listening.`,
    listeningSub: (w) => `Nothing changes for two weeks, so every later saving is measured against your own plant. So far, motors running with nothing to do cost about ${w} a week.`,
    saved: (v, d) => `${v} saved and proven since day ${d}.`,
    savedSub: (i, u) => `Energy per ${u} stands at ${i} against a baseline of 100. Every rupee traces to a ledger row: an alert, a person who acted, and a meter that saw it.`,
    noSave: "Baseline set. The first savings appear when someone acts on an alert.",
    sec: "Energy per unit, verified", waste: "Waste in a baseline week", wasteSoFar: "Waste per week, so far", savedM: "Saved, verified",
    noAlerts: "Nothing needs doing right now. Alerts appear here when a motor runs with nothing to do or starts to fail.",
    payTitle: "Is KAAN paying for itself?", share: "Share this week's summary" },
  hi: { today: "आज", motors: "मोटर", alerts: "अलर्ट", savings: "बचत", more: "और",
    leaked: "पैसा कहाँ बहा", actions: "आज के काम", done: "हो गया", doneOff: "हो गया, बंद किया", fix: "कैसे ठीक करें",
    listening: (d, n) => `${n} में से दिन ${d}। KAAN सुन रहा है।`,
    listeningSub: (w) => `दो हफ्ते कुछ नहीं बदलता, ताकि बाद की हर बचत आपके अपने प्लांट से नापी जाए। अब तक बिना काम चलती मोटरों का खर्च हफ्ते में करीब ${w} है।`,
    saved: (v, d) => `दिन ${d} से ${v} की बचत, प्रमाण सहित।`,
    savedSub: (i, u) => `प्रति यूनिट ऊर्जा ${i} पर है (बेसलाइन 100)। हर रुपया एक लेजर पंक्ति से जुड़ा है: एक अलर्ट, काम करने वाला व्यक्ति, और मीटर की पुष्टि।`,
    noSave: "बेसलाइन तैयार है। जब कोई अलर्ट पर काम करेगा, बचत यहाँ दिखेगी।",
    sec: "प्रति यूनिट ऊर्जा, सत्यापित", waste: "बेसलाइन हफ्ते में बर्बादी", wasteSoFar: "अब तक प्रति हफ्ता बर्बादी", savedM: "बचत, सत्यापित",
    noAlerts: "अभी कुछ करने की ज़रूरत नहीं। जब कोई मोटर बिना काम चलेगी या खराब होने लगेगी, अलर्ट यहाँ आएगा।",
    payTitle: "क्या KAAN अपनी लागत निकाल रहा है?", share: "इस हफ्ते का सार भेजें" },
  ta: { today: "இன்று", motors: "மோட்டார்", alerts: "அலர்ட்", savings: "சேமிப்பு", more: "மேலும்",
    leaked: "பணம் எங்கே கசிந்தது", actions: "இன்றைய பணிகள்", done: "முடிந்தது", doneOff: "முடிந்தது, நிறுத்தினேன்", fix: "சரிசெய்வது எப்படி",
    listening: (d, n) => `${n}-ல் நாள் ${d}. KAAN கேட்டுக்கொண்டிருக்கிறது.`,
    listeningSub: (w) => `இரண்டு வாரங்கள் எதுவும் மாறாது; அதனால் பின்வரும் ஒவ்வொரு சேமிப்பும் உங்கள் ஆலையின் சொந்த அளவோடு ஒப்பிடப்படும். இதுவரை, வேலையின்றி ஓடும் மோட்டார்களின் செலவு வாரத்திற்கு சுமார் ${w}.`,
    saved: (v, d) => `நாள் ${d} முதல் ${v} சேமிப்பு, சான்றுடன்.`,
    savedSub: (i, u) => `ஒரு யூனிட்டுக்கான ஆற்றல் ${i} (அடிப்படை 100). ஒவ்வொரு ரூபாயும் ஒரு லெட்ஜர் வரியுடன் இணைந்துள்ளது: ஒரு எச்சரிக்கை, செயல்பட்ட நபர், மீட்டரின் உறுதி.`,
    noSave: "அடிப்படை தயார். யாராவது எச்சரிக்கையின்படி செயல்பட்டால் சேமிப்பு இங்கே தெரியும்.",
    sec: "ஒரு யூனிட்டுக்கான ஆற்றல், சரிபார்க்கப்பட்டது", waste: "அடிப்படை வாரத்தில் வீண்", wasteSoFar: "இதுவரை வாரத்திற்கு வீண்", savedM: "சேமிப்பு, சரிபார்க்கப்பட்டது",
    noAlerts: "இப்போது செய்ய வேண்டியது எதுவும் இல்லை. மோட்டார் வேலையின்றி ஓடினாலோ பழுதடையத் தொடங்கினாலோ எச்சரிக்கை இங்கே வரும்.",
    payTitle: "KAAN தன் செலவை ஈட்டுகிறதா?", share: "இந்த வாரச் சுருக்கத்தைப் பகிர்" },
};
const tr = (k, ...a) => { const v = (L[S.lang] && L[S.lang][k]) ?? L.en[k]; return typeof v === "function" ? v(...a) : v; };

const CAUSE = { break_idle: "Left on in a break", after_shift: "Left on after the shift", overnight: "Left on overnight",
  leak_repair: "Air leaks repaired", alignment_fix: "Alignment corrected", balance_fix: "Rotor balanced", vibration_fix: "Vibration fixed",
  repair: "Extra draw repaired", peak_shift: "Moved out of the evening peak" };
const IDLE = ["break_idle", "after_shift", "overnight"];

async function get(path) { const r = await fetch(path, { cache: "no-store" }); if (!r.ok) throw new Error(path + " " + r.status); return r.json(); }
async function post(path, body) {
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
  return r.json();
}
function put(id, html) { if (S.html[id] === html) return false; S.html[id] = html; $(id).innerHTML = html; return true; }
let toastTimer;
function toast(msg) { const t = $("#toast"); t.textContent = msg; t.hidden = false; clearTimeout(toastTimer); toastTimer = setTimeout(() => (t.hidden = true), 3200); }

/* ------------------------------------------------------------------ charts */
function areaChart(series, opt = {}) {
  const W = 640, H = opt.h || 190, ml = 40, mr = 8, mt = 10, mb = 24;
  if (!series || series.length < 2) return `<p class="note">Collecting data.</p>`;
  const pw = W - ml - mr, ph = H - mt - mb, t0 = series[0][0], t1 = series[series.length - 1][0];
  let max = Math.max(...series.map((p) => p[1]), ...(opt.lines || []).map((l) => l.v), 1e-6) * 1.12;
  const x = (t) => ml + ((t - t0) / Math.max(t1 - t0, 1)) * pw, y = (v) => mt + ph - (v / max) * ph;
  let o = `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(opt.label || "chart")}">`;
  if (opt.modes) {                       // shade breaks and plant-shut hours
    let i = 0;
    while (i < series.length) {
      const m = opt.modes[i]; let j = i;
      while (j + 1 < series.length && opt.modes[j + 1] === m) j++;
      if (m !== 0) o += `<rect x="${x(series[i][0]).toFixed(1)}" y="${mt}" width="${Math.max(x(series[j][0]) - x(series[i][0]) + pw / series.length, 1).toFixed(1)}" height="${ph}" fill="${m === 1 ? "#f6e7b4" : "#dfe1da"}"/>`;
      i = j + 1;
    }
  }
  for (let k = 0; k <= 2; k++) { const v = (max * k) / 2;
    o += `<line x1="${ml}" x2="${W - mr}" y1="${y(v).toFixed(1)}" y2="${y(v).toFixed(1)}" stroke="#c3c7bd" stroke-width="1"/>`;
    o += `<text x="${ml - 6}" y="${(y(v) + 4).toFixed(1)}" font-size="11.5" text-anchor="end" fill="#5d6a72">${v >= 10 ? Math.round(v) : v.toFixed(1)}</text>`; }
  for (const l of opt.lines || []) {
    o += `<line x1="${ml}" x2="${W - mr}" y1="${y(l.v).toFixed(1)}" y2="${y(l.v).toFixed(1)}" stroke="${l.c}" stroke-width="1.5" stroke-dasharray="5 4"/>`;
    o += `<text x="${W - mr - 2}" y="${(y(l.v) - 4).toFixed(1)}" font-size="11" text-anchor="end" fill="${l.c}">${esc(l.t)}</text>`; }
  const step = Math.max(1, Math.round((t1 - t0) / 4 / (opt.tickEvery || 360))) * (opt.tickEvery || 360);
  for (let t = Math.ceil(t0 / step) * step; t <= t1; t += step)
    o += `<text x="${x(t).toFixed(1)}" y="${H - 6}" font-size="11.5" text-anchor="middle" fill="#5d6a72">${opt.dayLabels ? "D" + (Math.floor(t / 1440) + 1) : hhmm(t)}</text>`;
  const pts = series.map((p) => `${x(p[0]).toFixed(1)},${y(p[1]).toFixed(1)}`).join(" ");
  if (opt.fill !== false) o += `<polygon points="${ml},${mt + ph} ${pts} ${x(t1).toFixed(1)},${mt + ph}" fill="${opt.color || "#22303a"}" opacity=".14"/>`;
  o += `<polyline points="${pts}" fill="none" stroke="${opt.color || "#22303a"}" stroke-width="2" stroke-linejoin="round"/></svg>`;
  return o;
}

function dayBars(days) {
  if (!days || !days.length) return `<p class="note">Collecting data.</p>`;
  const W = 640, H = 200, ml = 40, mr = 8, mt = 10, mb = 24, pw = W - ml - mr, ph = H - mt - mb;
  const max = Math.max(...days.map((d) => Math.max(d.waste, d.saved)), 1) * 1.12, bw = pw / days.length;
  const y = (v) => mt + ph - (v / max) * ph;
  let o = `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Wasted and saved energy by day">`;
  const nb = days.filter((d) => d.baseline).length;
  if (nb) o += `<rect x="${ml}" y="${mt}" width="${(nb * bw).toFixed(1)}" height="${ph}" fill="#dfe1da"/><text x="${ml + 6}" y="${mt + 14}" font-size="11.5" fill="#5d6a72">baseline</text>`;
  for (let k = 0; k <= 2; k++) { const v = (max * k) / 2;
    o += `<line x1="${ml}" x2="${W - mr}" y1="${y(v).toFixed(1)}" y2="${y(v).toFixed(1)}" stroke="#c3c7bd"/><text x="${ml - 6}" y="${(y(v) + 4).toFixed(1)}" font-size="11.5" text-anchor="end" fill="#5d6a72">${Math.round(v)}</text>`; }
  days.forEach((d, i) => {
    const x0 = ml + i * bw, w = Math.max(bw / 2 - 1.5, 1.5);
    o += `<rect x="${(x0 + 1).toFixed(1)}" y="${y(d.waste).toFixed(1)}" width="${w.toFixed(1)}" height="${(mt + ph - y(d.waste)).toFixed(1)}" fill="#c62828"/>`;
    o += `<rect x="${(x0 + 1 + w).toFixed(1)}" y="${y(d.saved).toFixed(1)}" width="${w.toFixed(1)}" height="${(mt + ph - y(d.saved)).toFixed(1)}" fill="#1e8e4e"/>`;
    if ((d.day - 1) % 7 === 0) o += `<text x="${(x0 + bw / 2).toFixed(1)}" y="${H - 6}" font-size="11.5" text-anchor="middle" fill="#5d6a72">day ${d.day}</text>`;
  });
  return o + "</svg>";
}

/* -------------------------------------------------------------------- today */
function renderToday(o) {
  const k = o.kpi, tm = o.time, live = tm.phase === "live", bd = tm.baseline_days;
  let lede, sub;
  if (!live) { lede = tr("listening", Math.min(tm.day, bd), bd); sub = tr("listeningSub", rs(k.waste_week_rs)); }
  else if (!k.saved_rs) { lede = tr("noSave"); sub = ""; }
  else { lede = tr("saved", rs(k.saved_rs), bd + 1); sub = tr("savedSub", f1(k.sec_index), o.site.unit.replace(/s$/, "")); }
  const idx = k.sec_index, pct = idx == null ? null : 100 - idx;
  const m1 = live
    ? `<div class="val num">${f1(idx)}<small>baseline 100</small></div>
       <div class="scale" aria-hidden="true"><i style="width:${Math.max(0, Math.min(100, (idx - 90) * 10))}%"></i><b style="left:100%"></b></div>
       <p>${pct > 0 ? f1(pct) + "% less energy for the same output, from the ledger" : "No verified saving yet"}</p>`
    : `<div class="val num">100<small>being measured</small></div><p>${k.sec ? f1(k.sec, 2) + " kWh per " + esc(o.site.unit.replace(/s$/, "")) + " so far" : "Waiting for production counts"}</p>`;
  const leaks = k.leaks || [], top = Math.max(...leaks.map((l) => l.rupees), 1);
  const bill = leaks.length
    ? `<ol>${leaks.map((l) => `<li><span>${esc(l.name)}</span><span class="lead"></span><span class="amt">${rs(l.rupees)}</span>
         <span class="bar"><i style="width:${((l.rupees / top) * 100).toFixed(0)}%"></i></span></li>`).join("")}
         ${k.leaks_other.n ? `<li class="rest"><span>${k.leaks_other.n} other motors</span><span class="lead"></span><span class="amt">${rs(k.leaks_other.rupees)}</span></li>` : ""}</ol>
       <footer><span>Total a week, ${k.leaks_total.n} motors</span><span class="amt">${rs(k.leaks_total.rupees)}</span></footer>`
    : `<p class="note" style="padding:0 18px 18px">No motor has run with nothing to do yet.</p>`;
  const acts = (o.actions || []).length
    ? `<ul class="todo">${o.actions.map((a) => `<li><div><strong>${esc(a.title)}</strong><span>${esc(a.sub)}</span></div>${a.alert_id ? `<button class="link" data-goto="alerts">Open</button>` : ""}</li>`).join("")}</ul>`
    : `<p class="note" style="margin-top:10px">Nothing yet. KAAN ranks actions once it has seen a few days of running.</p>`;
  put("#tab-today", `
    <div><p class="lede">${esc(lede)}</p>${sub ? `<p>${esc(sub)}</p>` : ""}</div>
    <div class="meters">
      <div class="meter good"><h3>${esc(tr("sec"))}</h3>${m1}</div>
      <div class="meter bad"><h3>${esc(live ? tr("waste") : tr("wasteSoFar"))}</h3><div class="val num">${rs(k.waste_week_rs)}</div><p>${n0(k.waste_week_kwh)} kWh a week running with nothing to do</p></div>
      <div class="meter good"><h3>${esc(tr("savedM"))}</h3><div class="val num">${rs(k.saved_rs)}</div><p>${live ? `${n0(k.saved_kwh)} kWh and ${f1(k.saved_tco2, 2)} tCO2 over ${n0(k.ledger_rows)} ledger rows` : `Starts on day ${bd + 1}, after the baseline`}</p></div>
    </div>
    ${payCard(o)}
    <div class="grid2">
      <div class="plate bill"><header><h2>${esc(tr("leaked"))}</h2><p>${live ? "A baseline week" : "Per week so far"}. The monthly bill shows one total. This is the line by line.</p></header>${bill}</div>
      <div class="plate"><h2>${esc(tr("actions"))}</h2>${acts}</div>
    </div>
    <div class="grid2">
      <div class="plate"><div class="head"><h2>Plant power, last 24 hours</h2><span class="num" style="font-size:22px;font-weight:600">${f1(k.total_kw)} kW</span></div>
        ${areaChart(o.series.kw, { modes: o.series.mode, label: "Plant power over the last 24 hours" })}
        <div class="legend"><span><i style="background:#f6e7b4"></i>Break</span><span><i style="background:#dfe1da"></i>Plant shut</span><span>${n0(k.today_kwh)} kWh today, ${rs(k.today_rs)}</span></div></div>
      <div class="plate"><div class="head"><h2>Day by day</h2><span class="note">kWh</span></div>${dayBars(o.daily)}
        <div class="legend"><span><i style="background:#c62828"></i>Ran with nothing to do</span><span><i style="background:#1e8e4e"></i>Saved, verified</span></div></div>
    </div>`);
}

function payCard(o) {
  const p = o.payback; if (!p) return "";
  const pct = Math.max(0, Math.min(100, p.pct || 0));
  const pace = p.per_month_rs == null ? "Counting starts after the two-week baseline: until then nothing has been changed, so nothing has been saved."
    : `At this month's pace KAAN saves ${rs(p.per_month_rs)} a month, ${rs(p.net_month_rs)} after the subscription. ` +
      (p.paid_back ? "The kit has paid for itself." : p.paid_off_by ? `At that pace the kit is paid off by ${esc(p.paid_off_by)}.` : "At that pace it does not pay off yet: the savings come from acting on alerts.");
  return `<div class="plate pay"><div class="head"><h2>${esc(tr("payTitle"))}</h2><span class="chip ${p.paid_back ? "green" : pct >= 50 ? "amber" : ""}">${p.paid_back ? "Paid off" : n0(pct) + "% paid back"}</span></div>
    <div class="paybar" role="img" aria-label="${n0(pct)} percent paid back"><i style="width:${pct}%"></i></div>
    <p><b>${rs(p.saved_rs)}</b> saved and proven, against <b>${rs(p.spent_rs)}</b> spent so far: the kit at ${rs(p.kit_rs)} and ${rs(p.sub_to_date_rs)} of subscription (${rs(p.sub_month_rs)} a month).</p>
    <p>${pace}</p>
    <div class="row2"><button class="btn quiet" data-share>${esc(tr("share"))}</button></div></div>`;
}
async function shareWeek() {
  const r = await get(`/api/summary?lang=${S.lang}`), d = document.getElementById("sharedlg"), ta = document.getElementById("share-text");
  ta.value = r.text;
  document.getElementById("share-send").hidden = !navigator.share;
  d.showModal(); ta.focus(); ta.select();
}

/* ------------------------------------------------------------------- motors */
function renderMotors(o) {
  const a = o.assets, run = a.filter((x) => x.state !== "off").length, idle = a.filter((x) => x.state === "idle").length;
  const row = (m) => {
    const chips = [];
    if (m.state === "idle") chips.push(`<span class="chip amber">Running with nothing to do</span>`);
    if (m.health != null) chips.push(`<span class="chip ${m.health >= 85 ? "green" : m.health >= 60 ? "amber" : "red"}">Health ${n0(m.health)}${m.zone ? ", zone " + m.zone : ""}</span>`);
    if (m.anomaly >= 50) chips.push(`<span class="chip amber">Unusual, score ${n0(m.anomaly)}</span>`);
    if (m.open_alerts) chips.push(`<span class="chip red">${m.open_alerts} open alert${m.open_alerts > 1 ? "s" : ""}</span>`);
    return `<li><button class="motor" data-asset="${esc(m.id)}">
      <span class="tag ${m.state}">${esc(m.id)}</span>
      <span><span class="nm">${esc(m.name)}</span><br><span class="sub">${f1(m.rated_kw)} kW rated, panel node ${esc(m.panel)}${m.critical ? ", health node" : ""}</span></span>
      <span class="kw"><b>${m.state === "off" ? "off" : f1(m.kw)}</b>${m.state === "off" ? "" : " <small>kW</small>"}<div class="load ${m.state}"><i style="width:${Math.min(m.load_pct || 0, 100)}%"></i></div></span>
      ${chips.length ? `<span class="chips">${chips.join("")}</span>` : ""}</button></li>`;
  };
  put("#tab-motors", `
    <div class="head"><h2>${a.length} motors, ${f1(o.site.connected_kw)} kW connected</h2>
      <p>${run} running${idle ? `, ${idle} of them with nothing to do` : ""}. Energy is metered on every motor; the ${a.filter((x) => x.critical).length} critical ones also carry a health node.</p></div>
    <ul class="motors">${a.map(row).join("")}</ul>`);
}

async function openSheet(id) {
  S.sheet = id;
  await refreshSheet();
  const d = $("#sheet"); if (!d.open) d.showModal();
}
async function refreshSheet() {
  if (!S.sheet) return;
  const m = await get(`/api/asset?id=${encodeURIComponent(S.sheet)}&lang=${S.lang}`);
  const h = m.health;
  let health = `<div class="plate"><h2>Health</h2><p>No health node on this motor. KAAN meters its energy only; vibration sensing is kept for the motors whose failure stops production.</p></div>`;
  if (h) {
    const vel = (h.hist || []).map((r) => [r[0], r[1]]), env = (h.hist || []).map((r) => [r[0], r[2]]), tmp = (h.hist || []).map((r) => [r[0], r[3]]);
    const days = vel.length > 1 && vel[vel.length - 1][0] - vel[0][0] > 2880;
    health = `<div class="plate"><div class="head"><h2>Health</h2><span>${h.index == null ? "" : `<span class="chip ${h.index >= 85 ? "green" : h.index >= 60 ? "amber" : "red"}">Index ${n0(h.index)}</span>`} ${h.zone ? `<span class="chip">Zone ${h.zone}</span>` : ""} <span class="chip">${h.baseline_ready ? "Own baseline learned" : "Learning its own normal"}</span></span></div>
      <p>Vibration velocity, mm/s RMS. Dashed lines are the zone limits from the standard.</p>
      ${areaChart(vel, { color: "#1f5fa8", fill: false, dayLabels: days, tickEvery: days ? 1440 : 360, label: "Vibration velocity", lines: [{ v: h.limits[1], c: "#8a5f00", t: "plan maintenance above " + h.limits[1] }, { v: h.limits[2], c: "#c62828", t: "damaging above " + h.limits[2] }] })}
      <p style="margin-top:14px">Bearing knock: envelope peak at the bearing's defect frequencies, against the background.</p>
      ${areaChart(env, { color: "#22303a", fill: false, dayLabels: days, tickEvery: days ? 1440 : 360, label: "Bearing envelope ratio", lines: [{ v: 3.2, c: "#c62828", t: "alert at 3.2, three captures in a row" }] })}
      <p style="margin-top:14px">Bearing housing temperature, °C.</p>
      ${areaChart(tmp, { color: "#8a5f00", fill: false, dayLabels: days, tickEvery: days ? 1440 : 360, label: "Temperature" })}
      <p class="note" style="margin-top:10px">Last heard ${esc(h.last_seen || "never")}. Node battery ${h.battery_mv ? (h.battery_mv / 1000).toFixed(2) + " V" : "unknown"}. Each capture is 2 seconds; only 45 bytes of features travel over LoRa.</p></div>`;
  }
  const openA = (m.alerts || []).filter((a) => a.status === "open"), closed = (m.alerts || []).filter((a) => a.status !== "open");
  const al = closed.length ? `<ul class="hist">${closed.map(histRow).join("")}</ul>` : `<p class="note" style="margin-top:8px">No closed alerts on this motor yet.</p>`;
  // someone who scanned this motor's label is standing next to it: put what to do first
  const now = openA.length ? `<div class="stack">${openA.map((a) => { S.open.add(a.id); return alertCard(a); }).join("")}</div>` : "";
  put("#sheet-body", `
    <div><h2 style="font-family:var(--display);font-size:26px;font-weight:600">${esc(m.name)}</h2></div>
    ${now}
    <dl class="np">
      <div><span>Rated power</span><b>${f1(m.rated_kw)} kW</b></div><div><span>Now</span><b>${f1(m.kw)} kW</b></div>
      <div><span>Power factor</span><b>${f1(m.pf, 2)}</b></div><div><span>Speed</span><b>${n0(m.rpm)} rpm</b></div>
      <div><span>Where</span><b>${esc(m.location || "–")}</b></div><div><span>Panel node</span><b>${esc(m.panel)}</b></div>
      <div><span>Bearing</span><b>${esc(m.bearing)}</b></div><div><span>CT fitted</span><b>${m.ct_amps ? n0(m.ct_amps) + " A" : "–"}</b></div>
      <div><span>Last 7 days</span><b>${n0(m.week_kwh)} kWh</b></div><div><span>Of which wasted</span><b>${rs(m.week_waste_rs)}</b></div>
    </dl>
    <div class="plate"><h2>Power, last 24 hours</h2>${areaChart(m.series, { label: "Motor power over the last 24 hours" })}
      <p class="note" style="margin-top:8px">${m.saved_kwh ? n0(m.saved_kwh) + " kWh of verified savings so far on this motor." : "No verified savings on this motor yet."}
      ${m.energy_model ? " KAAN has learned its normal draw for a given output." : ""}</p></div>
    ${health}
    <div class="plate"><h2>Alerts on this motor</h2>${al}</div>`);
}

/* ------------------------------------------------------------------- alerts */
function histRow(a) {
  const chip = { acted: `<span class="chip green">Saved ${rs(a.saved_rupees)}</span>`, missed: `<span class="chip red">Missed, ${f1(a.wasted_kwh)} kWh wasted</span>`,
    unconfirmed: `<span class="chip amber">Stopped, nobody confirmed</span>`, done: `<span class="chip blue">Done</span>`,
    resolved: `<span class="chip">Cleared by itself</span>`, open: `<span class="chip amber">Open</span>` }[a.status] || "";
  return `<li><div>${esc(a.title)}<br><span>${esc(a.when)}${a.ack_by ? ", confirmed by " + esc(a.ack_by) : ""}</span></div><div>${chip}</div></li>`;
}
function alertCard(a) {
  const idle = IDLE.includes(a.kind);
  const cost = a.cost ? `<span class="chip ${idle ? "red" : "amber"}">${rs(a.cost)} ${a.cost_unit === "week" ? "a week" : a.cost_unit === "month" ? "a month to save" : "if left on"}</span>` : "";
  return `<article class="alert ${esc(a.severity)}">
    <p class="when">${esc(a.when)}${a.ack_by ? ", confirmed by " + esc(a.ack_by) + ", waiting for the meter" : ""}</p>
    <h3>${esc(a.title)}</h3><p class="body">${esc(a.body)}</p><p class="do">${esc(a.action)}</p>
    <div class="row"><button class="btn" data-ack="${a.id}" ${a.ack_by ? "disabled" : ""}>${esc(idle ? tr("doneOff") : tr("done"))}</button>${cost}</div>
    <details data-det="${a.id}" ${S.open.has(a.id) || S.openAll ? "open" : ""}><summary>${esc(tr("fix"))}</summary><ol>${a.steps.map((s) => `<li>${esc(s)}</li>`).join("")}</ol></details>
  </article>`;
}
async function renderAlerts() {
  const d = await get(`/api/alerts?lang=${S.lang}`), c = d.counts || {};
  const open = d.open.length ? `<div class="stack">${d.open.map(alertCard).join("")}</div>` : `<div class="empty">${esc(tr("noAlerts"))}</div>`;
  put("#tab-alerts", `
    <div class="head"><h2>${d.open.length} open</h2><p>${n0(d.total)} raised so far: ${n0(c.acted || 0)} acted on and credited, ${n0(c.missed || 0)} missed, ${n0(c.unconfirmed || 0)} stopped without confirmation. An alert needs three readings in a row.</p></div>
    ${open}
    <div class="plate"><h2>Recently closed</h2>${d.history.length ? `<ul class="hist">${d.history.slice(0, 40).map(histRow).join("")}</ul>` : `<p class="note" style="margin-top:8px">Nothing closed yet.</p>`}</div>`);
}

/* ------------------------------------------------------------------ savings */
async function renderSavings() {
  const o = S.ov, cw = o.time.week;
  if (S.week == null || S.week > cw) S.week = cw;
  const [d, w] = await Promise.all([get("/api/ledger"), get(`/api/weekly?week=${S.week}&lang=${S.lang}`)]);
  const v = d.verify;
  const causes = Object.entries(d.by_cause).filter(([, x]) => x > 0);
  const rows = d.rows.slice(0, 60).map((r) => `<tr><td>${r.id}</td><td>${esc(r.asset_id)}</td><td>${esc(CAUSE[r.cause] || r.cause)}</td><td>${esc(r.start)}</td>
    <td class="r">${f1(r.kw_metered, 2)}</td><td class="r">${n0(r.minutes)}</td><td class="r">${f1(r.kwh_saved, 2)}</td><td class="r">${rs(r.rupees_saved)}</td>
    <td>${esc(r.evidence.ack_by || "")}</td><td><span class="mono">${esc(r.hash)}</span></td></tr>`).join("");
  const weeks = Array.from({ length: cw }, (_, i) => i + 1);
  const sc = Object.entries(w.saved_by_cause || {});
  put("#tab-savings", `
    <div class="plate"><div class="head"><h2>Savings ledger</h2><span class="chip ${v.ok ? "green" : "red"}">${v.ok ? `Chain intact, ${n0(v.rows)} rows` : `Chain broken at row ${v.first_bad}`}</span></div>
      <p>One row per saving that a person acted on and a meter confirmed. Each row is hashed with the one before it, so none can be changed or removed later.</p>
      <dl class="kv"><dt>Energy saved</dt><dd>${n0(d.kwh)} kWh</dd><dt>Money saved</dt><dd>${rs(d.rupees)}</dd><dt>CO2 avoided</dt><dd>${f1(d.t_co2, 2)} t</dd></dl>
      ${causes.length ? `<div class="tbl-wrap"><table><thead><tr><th>Where it came from</th><th class="r">kWh</th></tr></thead><tbody>${causes.map(([k, x]) => `<tr><td>${esc(CAUSE[k] || k)}</td><td class="r">${n0(x)}</td></tr>`).join("")}</tbody></table></div>` : ""}
      <p style="margin-top:12px"><a class="link" href="/report" target="_blank" rel="noopener">Open the verification report for an auditor or lender</a><br>
        <a class="link" href="/api/ledger.csv">Download the full ledger as CSV</a></p></div>
    <div class="plate"><h2>How a saving gets credited</h2>
      <div class="keys"><div><strong>A person says it is done.</strong>The technician taps Done on the alert. No tap, no credit, even if the motor stops.</div>
      <div><strong>The meter agrees.</strong>The panel node must see the motor stop within 15 minutes. The credit is the metered draw times the minutes it would otherwise have run: to the end of the break, to the next morning, or for as long as after-shift overruns lasted in this plant's own baseline.</div>
      <div><strong>Fixes are measured before and after.</strong>Leak repairs and alignment fixes are credited from the drop in metered power for the same duty, day by day.</div></div></div>
    ${d.measures.length ? `<div class="plate"><h2>Fixes being measured</h2><div class="tbl-wrap"><table><thead><tr><th>Fix</th><th>Motor</th><th>Since</th><th class="r">kW before</th><th class="r">kW drop</th><th class="r">kWh</th><th class="r">₹</th></tr></thead>
      <tbody>${d.measures.map((m) => `<tr><td>${esc(CAUSE[m.cause] || m.cause)}</td><td>${esc(m.asset_id)}</td><td>${esc(m.since)}</td><td class="r">${f1(m.before, 2)}</td><td class="r">${f1(m.delta, 2)}</td><td class="r">${n0(m.kwh)}</td><td class="r">${n0(m.rupees)}</td></tr>`).join("")}</tbody></table></div></div>` : ""}
    <div class="plate"><h2>Latest rows</h2>${rows ? `<div class="tbl-wrap"><table><thead><tr><th>Row</th><th>Motor</th><th>Cause</th><th>From</th><th class="r">kW</th><th class="r">Minutes</th><th class="r">kWh</th><th class="r">₹</th><th>Confirmed by</th><th>Hash</th></tr></thead><tbody>${rows}</tbody></table></div>` : `<p class="note" style="margin-top:8px">No rows yet. The ledger starts after the two-week baseline, when someone first acts on an alert.</p>`}</div>
    <div class="plate"><div class="head"><h2>Weekly report</h2><button class="btn quiet no-print" onclick="window.print()">Print</button></div>
      <div class="weekpick">${weeks.map((n) => `<button data-week="${n}" aria-pressed="${n === S.week}">Week ${n}</button>`).join("")}</div>
      <p style="margin-top:12px">${esc(w.from)} to ${esc(w.to)}${w.complete ? "" : ", still running"}${w.is_baseline ? ". Baseline week: nothing was changed." : ""}</p>
      <dl class="kv"><dt>Energy used</dt><dd>${n0(w.kwh)} kWh</dd><dt>Electricity cost</dt><dd>${rs(w.rupees)}</dd><dt>Output</dt><dd>${n0(w.units)} ${esc(o.site.unit)}</dd>
        <dt>Energy per unit</dt><dd>${f1(w.sec, 3)} kWh</dd>
        ${w.sec_verified_index != null && !w.is_baseline ? `<dt>Energy per unit, verified index</dt><dd>${f1(w.sec_verified_index)}</dd><dt>Same thing from a raw before and after</dt><dd>${f1(w.sec_raw_index)}</dd>` : ""}
        <dt>Ran with nothing to do</dt><dd>${n0(w.waste_kwh)} kWh, ${rs(w.waste_rs)}</dd><dt>Saved, verified</dt><dd>${n0(w.saved_kwh)} kWh, ${rs(w.saved_rs)}</dd>
        <dt>CO2 from this week's energy</dt><dd>${f1(w.t_co2, 2)} t</dd><dt>CO2 avoided</dt><dd>${f1(w.saved_tco2, 3)} t</dd>
        <dt>Energy used in solar hours</dt><dd>${w.solar_pct ?? "–"}%</dd><dt>Energy used in the evening peak</dt><dd>${w.peak_pct ?? "–"}%</dd>
        <dt>Alerts raised</dt><dd>${n0(w.alerts.raised)}</dd><dt>Acted on and credited</dt><dd>${n0(w.alerts.acted || 0)}</dd></dl>
      ${w.sec_raw_index != null && !w.is_baseline ? `<p class="note" style="margin-top:10px">The raw before and after moves with the order book and the weather, so it can show a gain or a loss that is not real. The verified index counts only ledger rows.</p>` : ""}
      ${(w.waste_top || []).length ? `<div class="tbl-wrap"><table><thead><tr><th>Biggest leaks this week</th><th class="r">kWh</th><th class="r">₹</th></tr></thead><tbody>${w.waste_top.map((x) => `<tr><td>${esc(x.name)}</td><td class="r">${n0(x.kwh)}</td><td class="r">${n0(x.rupees)}</td></tr>`).join("")}</tbody></table></div>` : ""}
      ${sc.length ? `<div class="tbl-wrap"><table><thead><tr><th>Savings this week</th><th class="r">Rows</th><th class="r">kWh</th><th class="r">₹</th></tr></thead><tbody>${sc.map(([k, x]) => `<tr><td>${esc(CAUSE[k] || k)}</td><td class="r">${x.rows}</td><td class="r">${n0(x.kwh)}</td><td class="r">${n0(x.rupees)}</td></tr>`).join("")}</tbody></table></div>` : ""}
    </div>`);
}

/* --------------------------------------------------------------------- more */
async function renderMore() {
  const o = S.ov, g = await get("/api/integration");
  if (!S.sims) S.sims = await get("/api/sims").catch(() => ({}));
  const site = g.modbus.registers.filter((r) => r.block === "site"), mot = g.modbus.registers.filter((r) => r.block !== "site");
  const z = ["–", "A", "B", "C", "D"], st = ["off", "idle", "running"], u32 = (v, i) => v[i] * 65536 + v[i + 1], na = (x, d) => (x === 65535 ? "–" : (x / d).toFixed(d === 1 ? 0 : d === 10 ? 1 : 2));
  const a = S.sims.sim_a, b = S.sims.sim_b;
  const simA = a ? `<p>${n0(a.n_recordings)} synthetic recordings of a ${esc(a.bearing)} bearing at ${n0(a.rpm)} rpm. The same detection rule ran on both sensors. KAAN's IIS3DWB caught every fault from ${a.full_detection_from_g.IIS3DWB} g, about the strength of normal background vibration (${f1(a.healthy_rms_g, 3)} g). The hobby-grade MPU6050 needed ${a.full_detection_from_g.MPU6050} g. Overall vibration velocity moved by only ${f1(a.vel_rms_change_at_max_fault_pct)}% at the largest fault, which is why the classic severity number misses early bearing wear.</p><img class="fig" src="/results/sim_a.svg" alt="Detection rate against fault size for both sensors">` : `<p class="note">Run <code>python -m sims.sim_a_bearing</code> to produce this result.</p>`;
  let simB = `<p class="note">Run <code>python -m sims.sim_b_factories</code> to produce this result.</p>`;
  if (b && b.cases) { const c = b.cases.conservative, m = b.cases.moderate;
    simB = `<p>${b.n_factories} simulated factories ran through this same gateway software: ${b.baseline_days} baseline days, then ${b.kaan_days} days with KAAN. Truth is the same factory with the same random draws and no KAAN.</p>
      <div class="tbl-wrap"><table><thead><tr><th></th><th class="r">Conservative, 40% acted on</th><th class="r">Moderate, 75% acted on</th></tr></thead><tbody>
      <tr><td>Energy per unit fell (median)</td><td class="r">${f1(c.energy_per_unit_fall_pct.median)}%</td><td class="r">${f1(m.energy_per_unit_fall_pct.median)}%</td></tr>
      <tr><td>Ledger: how far off, 9 in 10 factories within</td><td class="r">${f1(c.ledger_error_pct.p90)}%</td><td class="r">${f1(m.ledger_error_pct.p90)}%</td></tr>
      <tr><td>Ledger: typical lean</td><td class="r">${f1(c.ledger_error_pct.signed_median)}%</td><td class="r">${f1(m.ledger_error_pct.signed_median)}%</td></tr>
      <tr><td>Before and after on the bill: 9 in 10 within</td><td class="r">${f1(c.before_after_sec_error_pct.p90, 0)}%</td><td class="r">${f1(m.before_after_sec_error_pct.p90, 0)}%</td></tr></tbody></table></div>
      <p class="note" style="margin-top:8px">The ledger typically reads a few percent low, because it credits only what it can isolate. With nobody acting, it credited ${f1(b.cases.control.ledger_kwh_max)} kWh.</p>
      <img class="fig" src="/results/sim_b.svg" alt="Error of each measurement method">`; }
  const k = g.kit || { panels: [], health_nodes: [] };
  const age = (m) => (m == null ? "never" : m < 2 ? "just now" : m < 120 ? m + " min ago" : Math.round(m / 60) + " h ago");
  const ck = k.clock || {};
  const late = k.late_booked || k.stale_minutes ? `<p class="note" style="margin-top:8px">${k.late_booked ? `${n0(k.late_booked)} late minute(s) from meters that dropped off Wi-Fi were booked when their buffer arrived. ` : ""}${k.stale_minutes ? `${n0(k.stale_minutes)} reading(s) arrived for minutes already closed and were set aside.` : ""}</p>` : "";
  const clock = `<p style="margin-top:10px"><span class="chip ${ck.ok ? "green" : "red"}">Gateway clock</span> ${esc(ck.message || "")}</p>`;
  const tools = `<div class="plate"><h2>Install and shop floor</h2><p>Pages for the people who are not looking at this dashboard.</p><div class="tools">
      <a href="/setup"><b>Install check</b><span>For the electrician: every CT and node, what is wrong, how to fix it, then sign off.</span></a>
      <a href="/labels" target="_blank" rel="noopener"><b>Print motor labels</b><span>A QR on each motor opens its page. The first card puts phones on the gateway's Wi-Fi.</span></a>
      <a href="/floor" target="_blank" rel="noopener"><b>Floor screen</b><span>For a TV on the wall: what needs hands now, a chime for new alerts, the lock-up list.</span></a>
      <a href="/commission" target="_blank" rel="noopener"><b>Commissioning certificate</b><span>What the installer checked and signed, with a fingerprint.</span></a></div></div>`;
  const sm = g.sms;
  const sms = sm ? `<div class="plate"><h2>Text messages</h2><p>For alerts that cannot wait until someone opens this page. Sent through ${esc(sm.modem)}. At most ${sm.limits.per_hour} an hour and ${sm.limits.per_day} a day per person; the same alert on the same motor at most once in ${sm.limits.repeat_hours} hours.</p>
      <div class="tbl-wrap"><table><thead><tr><th>Who</th><th>Phone</th><th>Language</th><th>Gets</th></tr></thead><tbody>${sm.recipients.map((r) => `<tr><td>${esc(r.name)}</td><td class="num">${esc(r.phone)}</td><td>${esc({ en: "English", hi: "Hindi", ta: "Tamil" }[r.lang] || r.lang)}</td><td>${esc((r.send || []).join(", "))}</td></tr>`).join("")}</tbody></table></div>
      ${sm.outbox.length ? `<div class="tbl-wrap"><table><thead><tr><th>When</th><th>To</th><th>Message</th><th>Status</th></tr></thead><tbody>${sm.outbox.slice(0, 15).map((m) => `<tr><td>${esc(m.when)}</td><td>${esc(m.to)}</td><td>${esc(m.text)}</td><td><span class="chip ${m.status === "sent" ? "green" : m.status === "held" ? "amber" : "red"}">${esc(m.status)}</span>${m.status === "held" ? `<br><span class="note">${esc(m.note)}</span>` : ""}</td></tr>`).join("")}</tbody></table></div>` : `<p class="note" style="margin-top:8px">Nothing sent yet.</p>`}</div>` : "";
  const kitHtml = `<div class="plate"><h2>Kit status</h2><p>Is every node reporting? Use this on install day and whenever a number looks wrong. A meter that goes silent is never read as a motor switching off.</p>
      <div class="tbl-wrap"><table><thead><tr><th>Panel energy node</th><th>Motors metered</th><th>Last reading</th><th>Status</th></tr></thead><tbody>${k.panels.map((p) => `<tr><td class="num">${esc(p.panel)}</td><td>${esc(p.motors.join(", "))}</td><td>${age(p.age_min)}</td><td>${p.silent.length ? `<span class="chip red">Silent: ${esc(p.silent.join(", "))}</span>` : `<span class="chip green">Reporting</span>`}</td></tr>`).join("")}</tbody></table></div>
      <div class="tbl-wrap"><table><thead><tr><th>Health node</th><th>On motor</th><th>Last heard</th><th class="r">Captures</th><th class="r">Battery</th><th>Status</th></tr></thead><tbody>${k.health_nodes.map((n) => `<tr><td class="num">${n.node_id}</td><td>${esc(n.name)}</td><td>${age(n.age_min)}</td><td class="r">${n0(n.captures)}</td><td class="r">${n.battery_v == null ? "–" : n.battery_v.toFixed(2) + " V"}</td><td><span class="chip ${n.status === "reporting" ? (n.low_battery ? "amber" : "green") : "red"}">${n.status === "reporting" ? (n.low_battery ? "Low battery" : "Reporting") : n.status === "silent" ? "Silent" : "Never heard"}</span></td></tr>`).join("")}</tbody></table></div>${clock}${late}</div>`;
  put("#tab-more", `
    ${tools}
    ${kitHtml}
    ${sms}
    <div class="plate"><h2>Connect to EcoStruxure</h2><p>Read-only Modbus TCP on port ${g.modbus.port}. Any Modbus client, including Power Monitoring Expert, can poll these registers. KAAN refuses every write. OPC UA: ${g.opcua.enabled ? "serving at " + esc(g.opcua.endpoint) : "not started on this gateway"}.</p>
      <div class="tbl-wrap"><table><thead><tr><th>Register</th><th>Site value</th><th class="r">Now</th></tr></thead><tbody>${site.map((r) => `<tr><td class="num">${esc(r.addr)}</td><td>${esc(r.name)}</td><td class="r">${esc(r.value)}</td></tr>`).join("")}</tbody></table></div>
      <div class="tbl-wrap"><table><thead><tr><th>Registers</th><th>Motor</th><th>State</th><th class="r">kW</th><th class="r">PF</th><th class="r">kWh</th><th class="r">Wasted kWh</th><th class="r">Saved kWh</th><th class="r">Health</th><th class="r">Anomaly</th><th class="r">mm/s</th><th>Zone</th></tr></thead>
      <tbody>${mot.map((r) => { const v = r.value; return `<tr><td class="num">${esc(r.addr)}</td><td>${esc(r.name)}</td><td>${st[v[0]]}</td><td class="r">${(v[1] / 100).toFixed(2)}</td><td class="r">${(v[2] / 1000).toFixed(2)}</td><td class="r">${n0(u32(v, 3) / 10)}</td><td class="r">${n0(u32(v, 5) / 10)}</td><td class="r">${n0(u32(v, 7) / 10)}</td><td class="r">${na(v[9], 1)}</td><td class="r">${v[10]}</td><td class="r">${na(v[11], 100)}</td><td>${z[v[12]]}</td></tr>`; }).join("")}</tbody></table></div></div>
    <div class="plate"><h2>Upgrade leads</h2><p>Motors KAAN flags for a drive or a better motor. These need capital, so they are passed to a Schneider partner and are not counted in the savings above.</p>
      ${(o.leads || []).length ? `<div class="tbl-wrap"><table><thead><tr><th>Motor</th><th>Suggested</th><th>Why</th><th class="r">kWh a year</th><th class="r">₹ a year</th></tr></thead><tbody>${o.leads.map((l) => `<tr><td>${esc(l.name)}</td><td>${esc(l.product)}</td><td>${esc(l.why)}<br><span class="note">${esc(l.basis)}</span></td><td class="r">${n0(l.kwh_year)}</td><td class="r">${n0(l.rupees_year)}</td></tr>`).join("")}</tbody></table></div>` : `<p class="note" style="margin-top:8px">Leads are worked out when the two-week baseline ends.</p>`}</div>
    <div class="plate"><h2>Simulation A: can a low-cost sensor hear early bearing wear?</h2>${simA}</div>
    <div class="plate"><h2>Simulation B: can the ledger prove a saving that a bill cannot?</h2>${simB}</div>
    <div class="plate"><h2>What this gateway assumes</h2><dl class="kv"><dt>Electricity price, all in</dt><dd>₹${f1(o.site.tariff, 2)} per kWh</dd><dt>Evening peak, 18:00 to 22:00</dt><dd>₹1.875 more per kWh</dd><dt>Grid emission factor (CEA v21)</dt><dd>${f1(o.site.co2, 3)} tCO2 per MWh</dd><dt>Baseline</dt><dd>${o.time.baseline_days} days</dd></dl>
      <p class="note" style="margin-top:10px">Everything on this screen comes from a simulated factory until the bench rig and the field week replace it.</p></div>`);
}

/* --------------------------------------------------------------------- loop */
function renderChrome(o) {
  $("#site-name").textContent = `${o.site.name}, ${o.site.cluster}`;
  const tm = o.time;
  $("#phase").textContent = tm.phase === "baseline" ? `Baseline, day ${Math.min(tm.day, tm.baseline_days)} of ${tm.baseline_days}` : `Week ${tm.week}, day ${tm.day}`;
  const b = $("#alert-badge"); b.hidden = !o.kpi.open_alerts; b.textContent = o.kpi.open_alerts;
  document.title = (o.kpi.open_alerts ? `(${o.kpi.open_alerts}) ` : "") + "KAAN gateway";
  $("#who").textContent = S.who ? S.who : "Add your name";
  const la = o.latest_alert;                          // tell whoever has the app open that something new came in
  if (la && S.lastAlert != null && la.id > S.lastAlert && Date.now() - S.lastToast > 4000 && S.tab !== "alerts") {
    toast("New alert: " + la.title); S.lastToast = Date.now();
    // browsers only allow a buzz once the person has touched the page
    if (navigator.vibrate && navigator.userActivation && navigator.userActivation.hasBeenActive && la.severity !== "info") navigator.vibrate(120);
  }
  if (la) S.lastAlert = la.id; else S.lastAlert = 0;
  $$("[data-i]").forEach((e) => (e.textContent = tr(e.dataset.i)));
  const sim = o.sim, strip = $("#sim");
  strip.hidden = !sim;
  if (sim) {
    $("#sim-day").textContent = "Day " + tm.day;
    $("#sim-time").textContent = `${tm.date.split(" ")[0]} ${tm.hhmm}` + (sim.jumping ? ", jumping" : "");
    const sp = sim.paused ? 0 : sim.speed;
    $$("[data-speed]").forEach((x) => x.setAttribute("aria-pressed", String(Number(x.dataset.speed) === sp)));
    if (document.activeElement !== $("#adopt")) { $("#adopt").value = Math.round(sim.adoption * 100); $("#adopt-val").textContent = Math.round(sim.adoption * 100); }
    if (sim.error) toast("Simulator stopped: " + sim.error.split("\n")[0]);
  }
}
let busy = false, tick = 0;
async function loop() {
  if (busy) return; busy = true;
  try {
    const o = (S.ov = await get(`/api/overview?lang=${S.lang}`));
    renderChrome(o);
    if (S.tab === "today") renderToday(o);
    else if (S.tab === "motors") renderMotors(o);
    else if (S.tab === "alerts") await renderAlerts();
    else if (S.tab === "savings" && tick % 3 === 0) await renderSavings();
    else if (S.tab === "more" && tick % 3 === 0) await renderMore();
    if ($("#sheet").open && tick % 2 === 0) await refreshSheet();
    tick++;
  } catch (e) { /* the gateway may be restarting; try again on the next tick */ }
  busy = false;
}
function show(tab) {
  S.tab = tab; tick = 0;
  $$(".tab").forEach((t) => (t.hidden = t.id !== "tab-" + tab));
  $$(".tabs button").forEach((b) => (b.dataset.tab === tab ? b.setAttribute("aria-current", "page") : b.removeAttribute("aria-current")));
  window.scrollTo(0, 0); loop();
}

document.addEventListener("click", async (ev) => {
  const t = ev.target.closest("button, a"); if (!t) return;
  if (t.dataset.tab) return show(t.dataset.tab);
  if (t.dataset.goto) return show(t.dataset.goto);
  if (t.dataset.lang) { S.lang = t.dataset.lang; document.documentElement.lang = S.lang; $$("[data-lang]").forEach((b) => b.setAttribute("aria-pressed", String(b === t))); S.html = {}; return loop(); }
  if (t.dataset.asset) return openSheet(t.dataset.asset);
  if (t.dataset.week) { S.week = Number(t.dataset.week); tick = 0; return loop(); }
  if (t.id === "who") { await askWho(); $("#who").textContent = S.who || "Add your name"; return; }
  if (t.dataset.share != null) { shareWeek().catch(() => toast("Could not build the summary.")); return; }
  if (t.id === "share-close") { $("#sharedlg").close(); return; }
  if (t.id === "share-copy") { const ta = $("#share-text"); ta.select(); let ok = false; try { ok = document.execCommand("copy"); } catch (e) { /* old browser */ } toast(ok ? "Copied. Paste it into WhatsApp or an SMS." : "Press and hold the text to copy it."); return; }
  if (t.id === "share-send") { navigator.share({ text: $("#share-text").value }).catch(() => {}); return; }
  if (t.dataset.ack) {
    if (!S.who && !(await askWho())) { toast("A name is needed. Every saving in the ledger is confirmed by a named person."); return; }
    t.disabled = true;
    const id = Number(t.dataset.ack), r = S.ov.sim ? await post("/sim/act", { alert_id: id, by: S.who }) : await post("/api/ack", { id, by: S.who });
    toast(r.ok === false ? "It had already stopped by itself. Nothing to claim." : "Marked done. The saving is credited once the meter confirms it.");
    return loop();
  }
  if (t.dataset.speed != null) { const sp = Number(t.dataset.speed); await post("/sim/speed", { speed: sp || 60, paused: sp === 0 }); return loop(); }
  if (t.id === "jump-15") { await post("/sim/jump", { day: 15, minute: 420 }); toast("Running the two-week baseline. This takes about half a minute."); return; }
  if (t.id === "jump-week") { await post("/sim/jump", { day: S.ov.time.day + 7, minute: S.ov.time.t % 1440 }); return; }
  if (t.id === "inj-bearing") { const r = await post("/sim/inject", { kind: "bearing", asset_id: "W1" }); toast(r.ok ? "A small outer-race fault is now growing on cooling pump W1. Watch its health node." : r.error); return; }
  if (t.id === "inj-draw") { const r = await post("/sim/inject", { kind: "drawing_more", asset_id: "G1", factor: 1.12 }); toast(r.ok ? "Shot blast G1 now draws 12% more for the same work." : r.error); return; }
});
document.addEventListener("toggle", (ev) => { const d = ev.target; if (d.dataset && d.dataset.det) (d.open ? S.open.add(Number(d.dataset.det)) : S.open.delete(Number(d.dataset.det))); }, true);
$("#adopt").addEventListener("input", (e) => ($("#adopt-val").textContent = e.target.value));
$("#adopt").addEventListener("change", (e) => post("/sim/adoption", { adoption: Number(e.target.value) / 100 }));
$("#sheet").addEventListener("close", () => { S.sheet = null; delete S.html["#sheet-body"]; });
$("#sim-toggle").addEventListener("click", (e) => { const c = $("#sim").classList.toggle("collapsed"); e.target.textContent = c ? "Controls" : "Hide"; e.target.setAttribute("aria-expanded", String(!c)); });

// Deep links, for bookmarks and for taking screenshots:  /?tab=alerts&lang=ta   /?tab=motors&asset=W1   /?strip=min
const Q = new URLSearchParams(location.search);
if (L[Q.get("lang")]) { S.lang = Q.get("lang"); document.documentElement.lang = S.lang; $$("[data-lang]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.lang === S.lang))); }
if (Q.get("strip") === "min") document.body.classList.add("strip-min");
if (Q.get("open") === "fix") S.openAll = true;
if (["today", "motors", "alerts", "savings", "more"].includes(Q.get("tab"))) show(Q.get("tab")); else loop();
if (Q.get("asset")) setTimeout(() => openSheet(Q.get("asset")).catch(() => {}), 700);
setInterval(loop, 1000);
