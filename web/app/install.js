/* KAAN web app — the installer's workspace: check every CT and node live, prove which motor is on which input,
   fix crossed cables in software, then sign off. The same checks as /setup, inside the app. */
"use strict";

Object.assign(S.ui, { pick: "", matched: new Set() });
const WORD = { ok: "Good", warn: "Check", fail: "Fix now", waiting: "Waiting", unused: "Not used" };
const findings = (list) => list.map((x) => `<div class="find ${esc(x.status)}"><b>${esc(x.text)}</b><p>${esc(x.fix)}</p></div>`).join("");
const rfBars = (rssi) => {
  const n = rssi == null ? 0 : rssi > -90 ? 4 : rssi > -100 ? 3 : rssi > -110 ? 2 : rssi > -118 ? 1 : 0;
  return `<span class="rf" aria-label="signal ${n} of 4">${[5, 8, 11, 13].map((h, k) => `<i style="height:${h}px" class="${k < n ? "on" : ""}"></i>`).join("")}</span>`;
};
function inputRow(i) {
  const neg = i.w != null && i.w < 0;
  const vals = i.a == null ? "" : `<div class="vals"><span>${f1(i.v, 0)} V</span><span>${f1(i.a, 1)} A</span><span class="${neg ? "neg" : ""}">${f1(i.w != null ? (i.w * 3) / 1000 : null, 1)} kW</span><span>PF ${f1(i.pf, 2)}</span>${i.angle != null ? `<span>${f1(i.angle, 0)}°</span>` : ""}</div>`;
  const name = i.asset_id ? `<a href="#/motors/${esc(i.asset_id)}">${esc(i.asset_id)}</a> <small>${esc(i.name)}${i.location ? " · " + esc(i.location) : ""}</small>` : `<small>Not used</small>`;
  const ct = i.asset_id ? `<div class="ct small" style="text-align:right">CT <b>${f1(i.ct_amps, 0)} A</b> <button class="btn sm ghost" data-ct="${esc(i.asset_id)}" data-cur="${i.ct_amps}">Change</button><div class="note">motor ≈ ${f1(i.fla, 0)} A</div></div>` : "<div></div>";
  return `<div class="irow"><span class="lamp ${esc(i.status)}" title="${WORD[i.status] || ""}"></span><div><h4>Input ${i.ch} · ${name}</h4>${vals}</div>${ct}${findings(i.findings)}</div>`;
}
function nodeRow(n) {
  return `<div class="irow"><span class="lamp ${esc(n.status)}" title="${WORD[n.status] || ""}"></span><div><h4>Node ${n.node_id} · <a href="#/motors/${esc(n.asset_id)}">${esc(n.asset_id)}</a> <small>${esc(n.name)}${n.location ? " · " + esc(n.location) : ""}</small></h4>
    <div class="vals"><span>${rfBars(n.rssi)} ${n.rssi == null ? "no signal yet" : f1(n.rssi, 0) + " dBm · SNR " + f1(n.snr, 0)}</span><span>${n.battery_v == null ? "battery –" : f1(n.battery_v, 2) + " V"}</span><span>${n.packets} captures</span><span>${n.age_min == null ? "never heard" : "heard " + ago(n.age_min)}</span></div></div><div></div>${findings(n.findings)}</div>`;
}

function renderInstall(r) {
  S.ui.comm = r;
  const tl = r.tally, inputs = r.panels.flatMap((p) => p.inputs), iFail = inputs.filter((i) => i.status === "fail").length, iWarn = inputs.filter((i) => i.status === "warn").length;
  const nFail = r.nodes.filter((n) => n.status === "fail").length, nWarn = r.nodes.filter((n) => n.status === "warn").length;
  put("#i-ready", r.ready ? `<div class="callout ok">${icon("checkc")}<div><b>No faults. Ready to sign off.</b> Site time ${esc(r.now)}. Checks run on every reading.</div></div>`
    : `<div class="callout bad">${icon("warn")}<div><b>${tl.fail} fault${tl.fail === 1 ? "" : "s"} to fix before this install can be signed off.</b> Each red row below says what to do with your hands.</div></div>`);
  const step = (n, label, sub, cls, target) => `<button type="button" data-scroll="${target}" class="st ${cls}"><span class="n">${cls === "done" ? icon("check").replace('class="i"', 'class="i" style="width:14px;height:14px"') : n}</span><span>${label}<small>${sub}</small></span></button>`;
  put("#i-steps",
    step(1, "Panel inputs", iFail ? `${iFail} to fix` : iWarn ? `${iWarn} to check` : "All good", iFail ? "todo" : iWarn ? "" : "done", "i-panels") +
    step(2, "Switch test", S.ui.matched.size ? `${S.ui.matched.size} motor${S.ui.matched.size > 1 ? "s" : ""} proven` : "Prove each motor", S.ui.matched.size ? "done" : "", "i-switch") +
    step(3, "Health nodes", nFail ? `${nFail} to fix` : nWarn ? `${nWarn} to check` : "All good", nFail ? "todo" : nWarn ? "" : "done", "i-nodes") +
    step(4, "Sign off", r.signoff ? "Signed" : r.ready ? "Ready" : "Blocked", r.signoff ? "done" : "", "i-sign"));
  put("#i-tally",
    stat("Fix now", `<span style="color:var(--bad)">${tl.fail}</span>`, "Wrong readings until fixed", { ico: "warn", tone: "red" }) +
    stat("Check", `<span style="color:var(--warn)">${tl.warn}</span>`, "Probably fine, worth a look", { ico: "info", tone: "amber" }) +
    stat("Good", `<span style="color:var(--ok)">${tl.ok}</span>`, "Inputs and nodes passing", { ico: "checkc", tone: "green" }) +
    stat("Waiting", tl.waiting, "Motor off or node not heard yet", { ico: "clock", tone: "" }));
  put("#i-panels", r.panels.map((p) => `<section class="card mt16"><div class="card-h"><h2>${icon("zap")}Panel node ${esc(p.panel)}</h2>${pill(p.age_min == null ? "Not heard yet" : p.age_min < 2 ? "Reporting" : "Last report " + ago(p.age_min), p.age_min == null ? "bad" : p.age_min < 2 ? "ok" : "warn", true)}</div><div class="card-b flush">${p.inputs.map(inputRow).join("")}</div></section>`).join(""));
  // switch test
  let sws = r.switches || [], held = false;
  const picked = S.ui.pick;
  // keep the last result up until the installer acts on it: in the demo the six-minute window passes in seconds
  if (sws.length && picked) S.ui.lastSw = { sws, picked };
  else if (S.ui.lastSw && S.ui.lastSw.picked === picked && picked) { sws = S.ui.lastSw.sws; held = true; }
  const line = (s) => `${esc(s.panel)} input ${s.ch} went <u>${esc(s.went)}</u> at ${esc((s.when || "").split(" ").pop())}, ${s.from_a} A → ${s.to_a} A. ${s.asset_id ? `Site file says <b>${esc(s.asset_id)}</b>, ${esc(s.name)}.` : "Site file: no motor on that input."}`;
  if (!document.activeElement || document.activeElement.id !== "pick")
    put("#pick", `<option value="">Which motor will you switch?</option>${r.motors.map((m) => `<option value="${esc(m.id)}" ${m.id === picked ? "selected" : ""}>${esc(m.id)}, ${esc(m.name)} (${esc(m.panel)} input ${m.ch})</option>`).join("")}`);
  $("#i-bump") && ($("#i-bump").hidden = !r.simulated, $("#i-bump").disabled = !picked);
  let verdict = "";
  if (sws.length && picked) {
    const cands = [...new Set(sws.map((s) => s.asset_id).filter((a) => a && a !== picked))];
    if (sws.some((s) => s.asset_id === picked)) {
      S.ui.matched.add(picked);
      verdict = `<div class="callout ok mt12">${icon("checkc")}<div><b>Matches.</b> ${esc(picked)} is on the right input.${sws.length > 1 ? " The other line is another motor switching by itself." : ""}</div></div>`;
    } else verdict = `<div class="callout bad mt12">${icon("swap")}<div><b>You switched ${esc(picked)}, but no input labelled ${esc(picked)} moved.</b> If one of the inputs above is the motor you switched, their cables are on each other's inputs.
      <div class="row mt8">${cands.map((c) => `<button class="btn sm danger" data-swap="${esc(picked)}" data-with="${esc(c)}">${icon("swap")}Swap ${esc(picked)} and ${esc(c)}</button>`).join("")}</div><div class="note mt8" style="color:inherit">Changes the gateway's site file. Nothing in the panel needs to move.</div></div></div>`;
  }
  put("#i-seen", (sws.length ? `<div class="seen">${held ? `<div class="small" style="font-weight:400;margin-bottom:4px">Last switch seen:</div>` : ""}${sws.map(line).join("<br>")}</div>` : `<div class="seen none">No switch seen in the last 6 minutes.</div>`) + verdict);
  put("#i-nodes", `<section class="card mt16"><div class="card-h"><h2>${icon("activity")}Health nodes</h2><p>One per critical motor, LoRa to the gateway. Mount on the bearing housing with an epoxy pad or stud, never a cable tie.</p></div><div class="card-b flush">${r.nodes.map(nodeRow).join("")}</div></section>`);
  // sign-off
  const s = r.signoff;
  put("#i-sign-state", (s ? `<div class="callout ok">${icon("checkc")}<div><b>Signed off by ${esc(s.signed_by)}${s.company ? ", " + esc(s.company) : ""}</b>, ${esc(s.when)}. <a href="/commission" target="_blank" rel="noopener">Open the certificate</a></div></div>` : "") +
    (r.notes.length ? `<div><b class="small">Changed on the day</b><ul class="note" style="margin:4px 0 0 18px">${r.notes.map((n) => `<li>${esc(n.when)}, ${esc(n.by)}: ${esc(n.what)}</li>`).join("")}</ul></div>` : ""));
  const b = $("#i-signbtn");
  if (b) { b.disabled = !r.ready; b.innerHTML = icon(r.ready ? "check" : "lock") + (r.ready ? "Sign off this install" : "Fix the red items first"); }
  put("#i-sign-note", (tl.waiting ? `${tl.waiting} item(s) still waiting (motor off, node not heard). You can sign; they are listed as not tested. ` : "") + (!r.site_saved ? "Demo site: changes made here last until the gateway restarts." : "Swaps, CT sizes and the sign-off are saved to the site file."));
}

page("install", {
  group: "setup", ico: "zap", every: 2,
  mount() {
    return pageHead(esc(t("install")), "For the electrician on install day. Every CT and node is checked on every reading. Red rows say what to do with your hands. Sign-off is refused while anything is red.",
      `${extBtn("/labels", "Print labels", "qr")}${extBtn("/commission", "Certificate", "file")}`) +
      `<div id="i-ready">${sk(52)}</div>
       <section class="card mt16" style="overflow:hidden"><div class="steps" id="i-steps"></div></section>
       <div class="grid g4 mt16" id="i-tally"></div>
       <div id="i-panels"></div>
       <section class="card mt16" id="i-switch"><div class="card-h"><h2>${icon("swap")}Switch test: is each CT on the right motor?</h2><p>Right numbers on the wrong motor look normal everywhere else. This is the only way to catch crossed cables.</p></div>
         <div class="card-b"><ol style="margin:0 0 12px 18px;color:var(--text-2)"><li>Pick the motor you are about to switch.</li><li>Stop it (or start it) at its starter. Wait for the next reading, about a minute.</li><li>KAAN shows which input moved. They should match.</li></ol>
         <div class="row"><select class="input" id="pick" style="flex:1 1 280px;max-width:520px" aria-label="Motor to switch"><option value="">Which motor will you switch?</option></select>           <button class="btn secondary" id="i-bump" hidden disabled>${icon("pause")}Demo: stop it for 3 minutes</button></div>
         <div class="mt12" id="i-seen"></div></div></section>
       <div id="i-nodes"></div>
       <section class="card mt16" id="i-sign"><div class="card-h"><h2>${icon("file")}Sign off</h2><p>The certificate lists every input and node as it stood, with a fingerprint of the wiring.</p></div>
         <div class="card-b stack"><div id="i-sign-state"></div>
           <div class="grid g2"><div class="field"><label for="i-by">Your name</label><input class="input" id="i-by" value="${esc(S.who)}" autocomplete="name"></div><div class="field"><label for="i-co">Company / EcoXpert partner</label><input class="input" id="i-co" autocomplete="organization"></div></div>
           <div><button class="btn primary lg" id="i-signbtn" disabled>${icon("lock")}Fix the red items first</button><p class="note mt8" id="i-sign-note"></p></div></div></section>`;
  },
  async update() {
    renderInstall(await get("/api/commission"));
  },
});

/* the installer's buttons */
async function installClick(b) {
  if (b.dataset.scroll) { const el = $("#" + b.dataset.scroll); if (el) el.scrollIntoView({ behavior: "smooth", block: "start" }); return true; }
  if (b.id === "i-bump") { await post("/sim/bump", { asset_id: S.ui.pick, minutes: 3 }); toast(`${S.ui.pick} stopped for 3 minutes. Watch which input moves.`); return true; }
  if (b.dataset.swap) {
    const r = await post("/api/commission/swap", { a: b.dataset.swap, b: b.dataset.with, by: S.who || "installer" });
    toast(r.ok ? "Re-assigned. Run the switch test again to confirm." : r.error, r.ok ? "ok" : "bad");
    S.ui.pick = ""; S.ui.lastSw = null; S.html["#pick"] = null; refresh(); return true;
  }
  if (b.dataset.ct) {
    const v = Number(await askNumber(`CT fitted on ${b.dataset.ct}`, "Primary rating in amps, printed on the CT (for example 30, 60 or 100).", b.dataset.cur, "Amps"));
    if (v) { const r = await post("/api/commission/ct", { asset_id: b.dataset.ct, amps: v, by: S.who || "installer" }); toast(r.ok ? "CT size saved." : r.error, r.ok ? "ok" : "bad"); refresh(); }
    return true;
  }
  if (b.id === "i-signbtn") {
    const by = $("#i-by").value.trim(), co = $("#i-co").value.trim();
    if (!by) { toast("Your name goes on the certificate."); $("#i-by").focus(); return true; }
    S.who = by; store.set("who", by);
    const r = await post("/api/commission/signoff", { by, company: co });
    if (r.ok) { toast("Signed. Opening the certificate.", "ok"); window.open("/commission", "_blank"); } else toast(r.error, "bad");
    refresh(); return true;
  }
  return false;
}
document.addEventListener("change", (e) => { if (e.target.id === "pick") { S.ui.pick = e.target.value; S.ui.lastSw = null; e.target.blur(); refresh(); } });
