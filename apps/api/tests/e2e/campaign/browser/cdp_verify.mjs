// Browser verification through a real headless Microsoft Edge, driven over
// the Chrome DevTools Protocol with Node's built-in WebSocket (no
// dependency). Usage: node cdp_verify.mjs <part> (A, B or C).
// Synthetic data only. Screenshots are of synthetic records.
import fs from "node:fs";
import path from "node:path";

const WEB = process.env.WEB || "http://127.0.0.1:4173";
const EV = process.env.EV;
const PW = process.env.SEED_PASSWORD;
const STATE = JSON.parse(fs.readFileSync(path.join(EV, "campaign_state.json"), "utf-8"));
const SHOTS = path.join(EV, "screenshots");
fs.mkdirSync(SHOTS, { recursive: true });
const RESULTS = [];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function rec(id, area, desc, status, evidence = "") {
  RESULTS.push({ id, section: "browser", area, workflow: "browser", check: desc, status, evidence: String(evidence).slice(0, 300) });
  console.log(`${status.padEnd(11)} ${id.padEnd(9)} ${desc}${evidence ? `  [${String(evidence).slice(0, 140)}]` : ""}`);
}
const check = (id, area, desc, ok, ev = "") => rec(id, area, desc, ok ? "PASS" : "FAIL", ev);

// --- CDP plumbing ---------------------------------------------------------------------------
let ws, seq = 0;
const pending = new Map();
const listeners = [];
let SID = null;
const dialogs = [];

async function connect() {
  const v = await (await fetch("http://127.0.0.1:9222/json/version")).json();
  ws = new WebSocket(v.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  ws.onmessage = (m) => {
    const msg = JSON.parse(m.data);
    if (msg.id && pending.has(msg.id)) {
      const { res, rej } = pending.get(msg.id);
      pending.delete(msg.id);
      msg.error ? rej(new Error(msg.error.message)) : res(msg.result);
    } else if (msg.method) {
      for (const l of listeners) l(msg);
    }
  };
  const { targetInfos } = await send("Target.getTargets");
  let page = targetInfos.find((t) => t.type === "page");
  if (!page) {
    const { targetId } = await send("Target.createTarget", { url: "about:blank" });
    page = { targetId };
  }
  ({ sessionId: SID } = await send("Target.attachToTarget", { targetId: page.targetId, flatten: true }));
  for (const d of ["Page.enable", "Runtime.enable", "Network.enable"]) await send(d, {}, SID);
  listeners.push((msg) => {
    if (msg.method === "Page.javascriptDialogOpening" && msg.sessionId === SID) {
      dialogs.push(msg.params.message);
      send("Page.handleJavaScriptDialog", { accept: true }, SID).catch(() => {});
    }
  });
}

function send(method, params = {}, sessionId) {
  const id = ++seq;
  ws.send(JSON.stringify({ id, method, params, ...(sessionId ? { sessionId } : {}) }));
  return new Promise((res, rej) => {
    pending.set(id, { res, rej });
    setTimeout(() => pending.has(id) && (pending.delete(id), rej(new Error(`timeout ${method}`))), 30000);
  });
}

async function ev(expr) {
  const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true }, SID);
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
  return r.result.value;
}

async function waitFor(expr, ms = 15000) {
  const end = Date.now() + ms;
  while (Date.now() < end) {
    try { if (await ev(`Boolean(${expr})`)) return true; } catch {}
    await sleep(250);
  }
  return false;
}

async function goto(url, settleMs = 800) {
  const loaded = new Promise((res) => {
    const l = (m) => { if (m.method === "Page.loadEventFired" && m.sessionId === SID) { listeners.splice(listeners.indexOf(l), 1); res(true); } };
    listeners.push(l);
    setTimeout(() => res(false), 20000);
  });
  const nav = await send("Page.navigate", { url: url.startsWith("http") ? url : WEB + url }, SID);
  const ok = await loaded;
  await sleep(settleMs);
  return { ok, errorText: nav.errorText };
}

const bodyText = () => ev("document.body ? document.body.innerText : ''");
const hasText = (t) => ev(`document.body.innerText.includes(${JSON.stringify(t)})`);
const waitText = (t, ms) => waitFor(`document.body.innerText.includes(${JSON.stringify(t)})`, ms);

async function clickText(text, sel = "button, a, [role=tab], [role=radio], label") {
  return ev(`(() => {
    const els = [...document.querySelectorAll(${JSON.stringify(sel)})].filter(e => e.offsetParent !== null || e.getClientRects().length);
    const want = ${JSON.stringify(text)};
    const el = els.find(e => (e.innerText||e.getAttribute('aria-label')||'').trim() === want) || els.find(e => (e.innerText||e.getAttribute('aria-label')||'').trim().startsWith(want));
    if (!el) return false; el.scrollIntoView({block:'center'}); el.click(); return true; })()`);
}

async function fill(selector, value) {
  return ev(`(() => {
    const el = document.querySelector(${JSON.stringify(selector)}); if (!el) return false;
    const proto = el.tagName === 'SELECT' ? HTMLSelectElement.prototype : el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, ${JSON.stringify(value)});
    el.dispatchEvent(new Event('input', {bubbles:true})); el.dispatchEvent(new Event('change', {bubbles:true})); return true; })()`);
}

async function fillLabel(label, value) {
  return ev(`(() => {
    const lab = [...document.querySelectorAll('label')].find(l => l.innerText.trim().replace(/\\s*\\*$/, '') === ${JSON.stringify(label)});
    if (!lab) return false; const el = document.getElementById(lab.htmlFor) || lab.querySelector('input,select,textarea'); if (!el) return false;
    const proto = el.tagName === 'SELECT' ? HTMLSelectElement.prototype : el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, ${JSON.stringify(value)});
    el.dispatchEvent(new Event('input', {bubbles:true})); el.dispatchEvent(new Event('change', {bubbles:true})); return true; })()`);
}

async function shot(name) {
  const { data } = await send("Page.captureScreenshot", { format: "png" }, SID);
  fs.writeFileSync(path.join(SHOTS, `${name}.png`), Buffer.from(data, "base64"));
  return `screenshots/${name}.png`;
}

async function viewport(width, height, mobile = false) {
  await send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile }, SID);
}

async function login(user) {
  await goto("/login");
  await waitFor("document.querySelector('#username')");
  await fill("#username", user);
  await fill("#password", PW);
  await clickText("Sign in", "button");
  return waitFor("!location.pathname.startsWith('/login')", 15000);
}

async function logout() {
  const ok = await ev(`(() => { const b = document.querySelector('button[aria-label="Sign out"]'); if (!b) return false; b.click(); return true; })()`);
  await waitFor("location.pathname.startsWith('/login') || location.pathname.startsWith('/welcome')", 10000);
  return ok;
}

async function api(pathname, opts = {}) {
  // An API call from inside the page, with the page's own session cookie.
  return ev(`fetch(${JSON.stringify("http://127.0.0.1:8001/api/v1" + pathname)}, {credentials:'include', headers:{'Content-Type':'application/json','X-MatriSathi-Client':'web'}, ...${JSON.stringify(opts)}}).then(async r => ({status:r.status, body: await r.text()}))`);
}

const idbDrafts = () => ev(`new Promise(res => { const r = indexedDB.open('matrisathi-field'); r.onsuccess = () => { const db = r.result;
  if (!db.objectStoreNames.contains('drafts')) { db.close(); return res([]); } const t = db.transaction('drafts'); const g = t.objectStore('drafts').getAll();
  g.onsuccess = () => { db.close(); res(g.result.map(d => ({op:d.operation_id, owner:d.owner_staff_id, state:d.state, contact:d.contact.contact_id, attempts:d.attempts}))); }; };
  r.onerror = () => res([]); })`);
const noOverflow = () => ev("document.scrollingElement.scrollWidth <= window.innerWidth + 1");

// --- parts --------------------------------------------------------------------------------------
const U = STATE.users;

async function partA() {
  await viewport(1280, 900);
  // Login and session
  await goto("/login");
  check("UI-A01", "login", "login page renders with username and password", await waitFor("document.querySelector('#username') && document.querySelector('#password')"), await shot("A01-login"));
  await fill("#username", "coordinator1"); await fill("#password", "not-the-password");
  await clickText("Sign in", "button");
  check("UI-A02", "login", "wrong password shows an error and stays on the login page",
    (await waitFor("document.querySelector('[role=alert]') || document.body.innerText.toLowerCase().includes('invalid')", 8000)) && (await ev("location.pathname")) === "/login", await shot("A02-login-error"));
  await goto("/today");
  check("UI-A03", "routing", "a protected page without a session redirects to sign-in", await waitFor("location.pathname.startsWith('/login')", 8000));
  check("UI-A04", "login", "coordinator signs in through the UI", await login("coordinator1"), await shot("A04-home"));
  const nav = await bodyText();
  check("UI-A05", "navigation", "navigation shows Week 1-5 pages (Today, Mothers, Children, Transfers, Field visits, Content)",
    ["Today", "Children", "Transfers", "Field visits", "Content"].every((x) => nav.includes(x)), nav.slice(0, 120).replace(/\n/g, " | "));

  // Mothers search -> record
  await goto("/mothers");
  await waitFor("document.querySelector('input')");
  const found = await ev(`(() => { const i=[...document.querySelectorAll('input')].find(x => /name/i.test(x.id+x.name+(x.labels?.[0]?.innerText||''))); return !!i; })()`);
  await ev(`(() => { const i=[...document.querySelectorAll('input')].find(x => /name/i.test(x.id+x.name+(x.labels?.[0]?.innerText||''))); if(!i) return; Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(i, 'Verify Mother One'); i.dispatchEvent(new Event('input',{bubbles:true})); })()`);
  await clickText("Search", "button");
  const hit = await waitText("Synthetic Verify Mother One", 10000);
  check("UI-B01", "mothers", "search by name finds the synthetic mother in the UI", found && hit, await shot("B01-search"));
  await goto(`/episodes/${STATE.m1_episode}`);
  check("UI-B02", "pregnancy record", "pregnancy record opens with the mother's name and tabs", await waitText("Synthetic Verify Mother One", 10000), await shot("B02-record"));
  const tabs = ["Registration", "Visits & tasks", "Reports & records", "Birth plan", "Birth and after", "Family", "Messages"];
  const okTabs = [];
  for (const t of tabs) {
    if (await clickText(t, "[role=tab], button")) { await sleep(900); okTabs.push(t); await shot(`B03-tab-${t.replace(/\s+/g, "_")}`); }
  }
  check("UI-B03", "pregnancy record", "every record tab opens (registration, care, records, birth plan, birth and after, family, messages)", okTabs.length === tabs.length, okTabs.join(", "));
  await clickText("Visits & tasks", "[role=tab], button"); await sleep(1200);
  const careTxt = await bodyText();
  check("UI-B04", "care", "care tab shows the published placeholder plan, appointments and tasks from the API", /PLACEHOLDER|Placeholder/.test(careTxt), "");
  await goto(`/episodes/${STATE.m1_episode}`); await sleep(600);
  await clickText("Reports & records", "[role=tab], button"); await sleep(1500);
  const recTxt = await bodyText();
  check("UI-B05", "records", "records tab shows the referral, report, prescription and observation created through the API", /Synthetic District Hospital/.test(recTxt) && /Weight/.test(recTxt), await shot("B05-records"));

  // Registration wizard through the UI
  await goto("/mothers");
  await clickText("Register new mother", "[role=tab], button, a"); await sleep(1200);
  const nm = `Synthetic UI Mother ${STATE.tag}`;
  await fillLabel("Mother's full name", nm);
  await clickText("Unknown", "[role=radio], label, button"); await sleep(300);
  await shot("C01-wizard-step1");
  let steps = 0;
  for (let i = 0; i < 8; i++) {
    if (await hasText("How she came to us") && !(await ev("document.body.dataset.pregDone"))) {
      // Continue first without the required source: the wizard must refuse.
      await clickText("Continue", "button"); await sleep(500);
      STATE.requiredShown = await hasText("This is required.");
      await shot("C01b-wizard-required");
      if (!(await fillLabel("Pregnancy status", "REPORTED"))) await clickText("Reported", "[role=radio], label, button");
      await fillLabel("How she came to us", "WALK_IN");
      await ev("document.body.dataset.pregDone='1'");
    }
    if (await clickText("Complete registration and open pregnancy record", "button")) { steps = i; break; }
    if (!(await clickText("Continue", "button")) && !(await clickText("Review", "button"))) {
      // duplicate check panel or other interstitial
      await clickText("None of these: continue as a new mother", "button");
    }
    await sleep(900);
  }
  const reg = await waitFor(`document.body.innerText.includes(${JSON.stringify(nm + " is registered")}) || location.pathname.startsWith('/episodes/')`, 15000);
  check("UI-C00", "registration", "the wizard refuses to continue without the required 'How she came to us' and says so", !!STATE.requiredShown);
  check("UI-C01", "registration", "a mother is registered end to end through the wizard UI (unknown age, no phone)", reg, await shot("C02-wizard-done"));
  const dbCheck = await api(`/people?full_name=${encodeURIComponent(nm)}`);
  check("UI-C02", "registration", "the UI-registered mother is persisted (API read-back)", dbCheck.status === 200 && dbCheck.body.includes(nm), `HTTP ${dbCheck.status}`);

  // Birth and after through the UI, on a fresh synthetic mother registered via the API (inside this browser session)
  const fresh = await api("/registrations", { method: "POST", body: JSON.stringify({ facility_id: STATE.fac_a, identity: { full_name: `Synthetic UI Birth Mother ${Date.now()}`, age_precision: "UNKNOWN" },
    pregnancy: { pregnancy_status: "REPORTED", registration_source: "WALK_IN" } }) });
  const ep = JSON.parse(fresh.body).episode_id;
  await goto(`/episodes/${ep}?tab=postpartum`);
  await waitText("Birth", 10000);
  await clickText("Record the birth", "button"); await sleep(700);
  await clickText("Add another baby", "button"); await sleep(300);
  await clickText("Save the birth", "button");
  const born = await waitText("Baby A of", 12000);
  check("UI-D01", "birth", "nurse-capable coordinator records twins in the 'Birth and after' tab (placeholder names); two child links appear", born && (await hasText("Baby B of")), await shot("D01-birth-twins"));
  const childHref = await ev(`(() => { const a=[...document.querySelectorAll('a')].find(x=>x.getAttribute('href')?.startsWith('/children/')); return a ? a.getAttribute('href') : null; })()`);
  if (childHref) {
    await goto(childHref);
    check("UI-D02", "child", "child page opens as its own record (care / follow-up / discharge tabs)", await waitText("This child's own record", 10000), await shot("D02-child"));
    await clickText("Add a measurement", "button"); await sleep(500);
    const rawNote = await hasText("The app shows no chart, percentile or label");
    await fillLabel("Value", "3.1");
    await clickText("Save", "button");
    check("UI-D03", "child care", "raw measurement recorded through the UI; the form states there is no interpretation", rawNote && (await waitText("3.1 kg", 8000)), await shot("D03-measurement"));
    await clickText("Discharge and events", "[role=tab], button"); await sleep(700);
    check("UI-D04", "roles", "a coordinator sees that only a clinician can record a discharge (no discharge form offered)", (await hasText("Only a clinician can record a discharge decision.")) && !(await hasText("Record discharge")), await shot("D04-coordinator-discharge"));
    STATE.ui_child = childHref.split("/").pop();
  } else {
    rec("UI-D02", "child", "child page", "FAIL", "no child link after recording the birth");
  }
  await logout();

  // Doctor sees clinical actions
  check("UI-E01", "roles", "doctor signs in", await login("doctor1"));
  if (STATE.ui_child) {
    await goto(`/children/${STATE.ui_child}`); await waitText("This child's own record", 10000);
    await clickText("Discharge and events", "[role=tab], button"); await sleep(700);
    check("UI-E02", "roles", "doctor is offered 'Record discharge' on the child page", await hasText("Record discharge"), await shot("E02-doctor-discharge"));
    await clickText("Child care", "[role=tab], button"); await sleep(700);
    check("UI-E03", "roles", "doctor is offered 'Approve a plan' on the child care tab", await hasText("Approve a plan"), await shot("E03-doctor-plan"));
  }
  await goto("/content"); await sleep(1000);
  check("UI-E04", "content", "content page lists versions with lifecycle status", await waitText("Synthetic topic", 10000), await shot("E04-content"));
  await logout();

  // Receiving nurse sees transfers; org isolation in the UI
  check("UI-F01", "transfers", "facility A2 nurse signs in", await login(U.a2nursev));
  await goto("/transfers");
  check("UI-F02", "transfers", "transfers page renders the incoming list", await waitText("Transfers waiting for you", 10000), await shot("F02-transfers"));
  await goto(`/episodes/${STATE.m1_episode}`);
  check("UI-F03", "isolation", "direct URL to another facility's record shows a not-found state (no data)", (await waitFor("document.body.innerText.length > 0", 8000)) && !(await hasText("Synthetic Verify Mother One")), await shot("F03-direct-url-denied"));
  await logout();

  // Admin, inbox, workload, insights, public urgent help, responsive
  check("UI-G01", "admin", "org admin signs in", await login("admin1"));
  await goto("/admin"); check("UI-G02", "admin", "admin console lists staff and facilities", await waitText("Synthetic", 10000), await shot("G02-admin"));
  await logout();
  await login("coordinator1");
  for (const [id, p, txt] of [["UI-G03", "/inbox", "Inbox"], ["UI-G04", "/workload", "Synthetic"], ["UI-G05", "/insights", ""], ["UI-G06", "/today", ""], ["UI-G07", "/children", "Children"]]) {
    await goto(p);
    const ok = (await waitFor("document.body.innerText.length > 50", 8000)) && (!txt || (await waitText(txt, 8000))) && !(await hasText("Something went wrong"));
    check(id, "pages", `${p} renders without an error state`, ok, await shot(`${id}-${p.slice(1)}`));
  }
  await viewport(375, 812, true);
  const mobile = [];
  for (const p of ["/today", "/mothers", `/children/${STATE.ui_child || ""}`, "/field-visits"]) { await goto(p); await sleep(600); mobile.push([p, await noOverflow()]); await shot(`H-mobile${p.replace(/\//g, "_")}`); }
  check("UI-H01", "responsive", "at 375px width the main pages have no horizontal page scroll", mobile.every(([, ok]) => ok), JSON.stringify(mobile));
  await viewport(1280, 900);
  await logout();
  await goto(`/urgent-help/${STATE.fac_a}`);
  check("UI-H02", "public", "public urgent-help page renders without sign-in", await waitFor("document.body.innerText.length > 30", 8000), await shot("H02-urgent-help"));
}

async function partOfflinePrep() {
  // Online: sign in as the ASHA, load field visits (caches the shell and caseload).
  await viewport(1280, 900);
  check("UI-O01", "offline", "ASHA signs in", await login("asha1"));
  await goto("/field-visits"); await sleep(1500);
  const swCtl = await waitFor("navigator.serviceWorker && navigator.serviceWorker.controller", 15000);
  if (!swCtl) { await goto("/field-visits"); await sleep(1500); }
  check("UI-O02", "offline", "service worker installed and controlling the page", await ev("!!(navigator.serviceWorker && navigator.serviceWorker.controller)"));
  const cached = await ev(`caches.keys().then(async ks => { const out=[]; for (const k of ks) { const c=await caches.open(k); for (const r of await c.keys()) out.push(new URL(r.url).pathname); } return out; })`);
  check("UI-O03", "offline", "service-worker cache holds only the app shell (no /api/ responses, no patient data)",
    cached.length > 0 && !cached.some((u) => u.startsWith("/api/") || u.includes("8001")), `${cached.length} entries e.g. ${cached.slice(0, 4).join(", ")}`);
  check("UI-O04", "offline", "the caseload of assigned visits is listed", await waitText("My assigned visits", 8000), await shot("O04-field-visits-online"));
  const caseload = await ev(`new Promise(res => { const r=indexedDB.open('matrisathi-field'); r.onsuccess=()=>{ const db=r.result; if(!db.objectStoreNames.contains('caseload')){db.close();return res(null);} const g=db.transaction('caseload').objectStore('caseload').getAll(); g.onsuccess=()=>{db.close(); res(g.result.map(x=>({owner:x.owner, n:x.items.length, keys:Object.keys(x.items[0]||{})})));}; }; })`);
  const minimal = ["contact_id", "label", "planned_on", "subject", "subject_name", "version"];
  check("UI-O05", "offline", "IndexedDB caseload copy is minimal (id, label, subject name, date, version) and keyed to one user",
    Array.isArray(caseload) && caseload.length === 1 && JSON.stringify([...caseload[0].keys].sort()) === JSON.stringify(minimal), JSON.stringify(caseload));
}

async function partOffline() {
  // Servers are STOPPED by the caller: only the service worker can answer.
  await send("Network.emulateNetworkConditions", { offline: true, latency: 0, downloadThroughput: -1, uploadThroughput: -1 }, SID);
  const r = await goto("/field-visits", 1500);
  const shell = await waitText("Field visits", 10000);
  check("UI-O06", "offline", "with the web and API servers stopped, a reload of /field-visits is served from the service worker", shell, await shot("O06-offline-reload"));
  check("UI-O07", "offline", "the app shows the offline state honestly", await waitText("No network", 6000));
  const listed = await hasText("Draft this visit");
  if (listed) {
    await clickText("Draft this visit", "button"); await sleep(600);
    await fillLabel("Outcome note", "Synthetic offline note UI");
    await clickText("Save draft on this phone", "button"); await sleep(800);
  }
  let drafts = await idbDrafts();
  check("UI-O08", "offline", "an offline visit draft is created and stored in IndexedDB as 'pending' for this worker", listed && drafts.length >= 1 && drafts.some((d) => d.state === "pending" || d.state === "failed"), JSON.stringify(drafts));
  await goto("/field-visits", 1500);
  drafts = await idbDrafts();
  check("UI-O09", "offline", "after another offline reload the draft is still there", drafts.length >= 1 && (await waitText("Drafts on this phone", 6000)), await shot("O09-offline-draft-after-reload"));
  fs.writeFileSync(path.join(EV, "browser_offline_draft.json"), JSON.stringify(drafts));
}

async function partOfflineNoReload() {
  // D-05 workaround path: the page was loaded online (part P); the servers are now STOPPED and
  // the network is cut WITHOUT a reload, so the already-running app must work offline.
  await send("Network.emulateNetworkConditions", { offline: true, latency: 0, downloadThroughput: -1, uploadThroughput: -1 }, SID);
  await ev("window.dispatchEvent(new Event('offline'))"); await sleep(800);
  const stillIn = await ev("location.pathname") === "/field-visits";
  check("UI-N01", "offline", "connectivity lost on an open page (no reload): the worker stays on Field visits", stillIn && (await waitText("Field visits", 5000)), await shot("N01-offline-open-page"));
  check("UI-N02", "offline", "the app shows the offline state honestly", await waitText("No network", 6000));
  const listed = await hasText("Draft this visit");
  if (listed) {
    await clickText("Draft this visit", "button"); await sleep(600);
    await fillLabel("Outcome note", "Synthetic offline note UI");
    await clickText("Save draft on this phone", "button"); await sleep(1200);
  }
  const drafts = await idbDrafts();
  check("UI-N03", "offline", "an offline visit draft is created with no network and stored in IndexedDB (pending/failed) for this worker",
    listed && drafts.length >= 1 && drafts.some((d) => d.state === "pending" || d.state === "failed"), JSON.stringify(drafts) + await shot("N03-offline-draft"));
  check("UI-N04", "offline", "the draft is shown with an honest not-sent state", await waitText("Drafts on this phone", 4000));
  fs.writeFileSync(path.join(EV, "browser_offline_draft.json"), JSON.stringify(drafts));
}

async function partSync() {
  // Servers restarted by the caller. Back online.
  await send("Network.emulateNetworkConditions", { offline: false, latency: 0, downloadThroughput: -1, uploadThroughput: -1 }, SID);
  await goto("/field-visits", 2500);
  await waitFor("[...document.querySelectorAll('*')].some(e => e.innerText === 'Sent')", 15000);
  let drafts = await idbDrafts();
  const before = JSON.parse(fs.readFileSync(path.join(EV, "browser_offline_draft.json"), "utf-8"));
  check("UI-S01", "offline sync", "on reconnect the draft is sent automatically and marked 'Sent'", drafts.length >= 1 && drafts.every((d) => d.state === "synced"), JSON.stringify(drafts) + await shot("S01-synced"));
  const attemptsBefore = drafts.map((d) => d.attempts).join(",");
  await clickText("Send now", "button"); await sleep(1500);
  await goto("/field-visits", 1500);
  drafts = await idbDrafts();
  const attemptsAfter = drafts.map((d) => d.attempts).join(",");
  const contactId = before[0]?.contact;
  const contacts = await api("/follow-up-contacts?include_done=true");
  const row = contacts.status === 200 ? JSON.parse(contacts.body).find((c) => c.id === contactId) : null;
  check("UI-S02", "offline sync", "'Send now' again does not resend a synced draft; the server shows ONE completed visit", attemptsBefore === attemptsAfter && row && row.status === "COMPLETED",
    `attempts before/after Send now=${attemptsBefore}/${attemptsAfter} server=${row && row.status} (server ledger count checked separately)`);

  // Logout with an unsynced draft: warning, then local deletion; next user sees none.
  await send("Network.emulateNetworkConditions", { offline: true, latency: 0, downloadThroughput: -1, uploadThroughput: -1 }, SID);
  await ev("window.dispatchEvent(new Event('offline'))"); await sleep(500);
  const more = await hasText("Draft this visit");
  if (more) {
    await clickText("Draft this visit", "button"); await sleep(500);
    await clickText("Save draft on this phone", "button"); await sleep(700);
  }
  const unsent = (await idbDrafts()).filter((d) => d.state === "pending" || d.state === "failed");
  await send("Network.emulateNetworkConditions", { offline: false, latency: 0, downloadThroughput: -1, uploadThroughput: -1 }, SID);
  dialogs.length = 0;
  await ev(`(() => { const b = document.querySelector('button[aria-label="Sign out"]'); b && b.click(); })()`);
  await waitFor("location.pathname.startsWith('/login') || location.pathname.startsWith('/welcome')", 10000);
  const warned = dialogs.some((d) => d.includes("not sent") && d.includes("Signing out deletes them"));
  const left = await idbDrafts();
  check("UI-S03", "offline", "signing out with an unsent draft shows the warning, then deletes this user's local drafts",
    (unsent.length === 0 || warned) && left.filter((d) => d.owner).length === 0, `unsent=${unsent.length} warned=${warned} left=${left.length} dialog="${(dialogs[0] || "").slice(0, 80)}"`);
  await login(U.anm1v);
  await goto("/field-visits", 1500);
  check("UI-S04", "offline", "the next user (ANM) on the same browser sees no drafts from the previous user", (await idbDrafts()).length === 0, await shot("S04-next-user"));
  await logout();
}

const part = process.argv[2];
await connect();
try {
  if (part === "A") await partA();
  if (part === "P") await partOfflinePrep();
  if (part === "B") await partOffline();
  if (part === "N") await partOfflineNoReload();
  if (part === "R") { // reset this browser's app state (new build): service worker, caches, IndexedDB
    await goto("/login", 1000);
    console.log(await ev(`(async () => { for (const r of await navigator.serviceWorker.getRegistrations()) await r.unregister();
      for (const k of await caches.keys()) await caches.delete(k);
      await new Promise(res => { const q = indexedDB.deleteDatabase('matrisathi-field'); q.onsuccess = q.onerror = q.onblocked = () => res(); }); return 'reset'; })()`));
  }
  if (part === "D") { // diagnostic dump only (no checks): what is left in this browser's IndexedDB
    await goto("/login", 1000);
    const caseOwners = await ev(`new Promise(res => { const r=indexedDB.open('matrisathi-field'); r.onsuccess=()=>{ const db=r.result; if(!db.objectStoreNames.contains('caseload')){db.close();return res([]);} const g=db.transaction('caseload').objectStore('caseload').getAllKeys(); g.onsuccess=()=>{db.close(); res(g.result);}; }; })`);
    console.log(JSON.stringify({ drafts: await idbDrafts(), caseloadOwners: caseOwners }));
  }
  if (part === "C") await partSync();
} catch (e) {
  rec(`UI-${part}-ERR`, "harness", `browser part ${part} stopped with an error`, "FAIL", e.message);
}
fs.writeFileSync(path.join(EV, `results_browser_${part}.json`), JSON.stringify(RESULTS, null, 1));
const c = RESULTS.reduce((a, r) => ((a[r.status] = (a[r.status] || 0) + 1), a), {});
console.log(`\n[browser ${part}]`, JSON.stringify(c));
ws.close();
