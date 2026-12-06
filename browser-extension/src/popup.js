const api = globalThis.browser || chrome;
const $ = id => document.getElementById(id);
const LABEL = { always: "Always Back/Forward", off: "Always Home/End" };

function hostOf(url) {
  try { const u = new URL(url); return /^https?:$/.test(u.protocol) ? u.hostname : null; }
  catch { return null; }
}

async function getModes() { return (await api.storage.sync.get("modes")).modes || {}; }
async function setMode(host, mode) {
  const modes = await getModes();
  if (mode === "auto") delete modes[host]; else modes[host] = mode;
  await api.storage.sync.set({ modes });
  renderRules();
}

async function renderRules() {
  const modes = await getModes();
  const box = $("rules"); box.textContent = "";
  const hosts = Object.keys(modes).sort();
  if (!hosts.length) { box.innerHTML = '<div class="muted">None. All sites use Auto.</div>'; return; }
  for (const h of hosts) {
    const row = document.createElement("div");
    const name = document.createElement("span"); name.textContent = `${h}: ${LABEL[modes[h]]}`;
    const rm = document.createElement("button"); rm.className = "link"; rm.textContent = "reset";
    rm.onclick = () => setMode(h, "auto").then(() => { if (h === currentHost) checkRadio("auto"); });
    row.append(name, rm); box.append(row);
  }
}

function checkRadio(mode) { document.querySelector(`input[value="${mode}"]`).checked = true; }

let currentHost = null;

(async () => {
  const [tab] = await api.tabs.query({ active: true, currentWindow: true });
  currentHost = hostOf(tab && tab.url);
  renderRules();

  if (!currentHost) {
    const local = tab && tab.url && tab.url.startsWith("file:");
    $("host").textContent = local ? "Local file" : "Browser page";
    $("unavailable").hidden = false;
    $("unavailable").innerHTML = local
      ? '<p class="muted">Local files always use Auto; per-site settings need a website.</p>'
      : '<p class="muted">Browsers don\'t let extensions run here. Use <b>⌘ [</b> / <b>⌘ ]</b> to go back/forward on this page.</p>';
    return;
  }
  $("host").textContent = currentHost;

  const alive = await api.tabs.sendMessage(tab.id, { type: "ping" }, { frameId: 0 }).then(() => true, () => false);
  if (!alive) {
    $("unavailable").hidden = false;
    $("unavailable").innerHTML = '<p class="warn">Not running in this tab. Reload it if it was open before the extension was installed or updated. Some sites (addons.mozilla.org, Chrome Web Store) never allow extensions: use <b>⌘ [</b> / <b>⌘ ]</b> there.</p>';
    const b = document.createElement("button"); b.textContent = "Reload tab";
    b.onclick = () => { api.tabs.reload(tab.id); window.close(); };
    $("unavailable").append(b);
    return;
  }

  $("controls").hidden = false;
  checkRadio((await getModes())[currentHost] || "auto");
  for (const r of document.querySelectorAll('input[name="mode"]')) {
    r.onchange = () => setMode(currentHost, r.value);
  }

  const last = await api.runtime.sendMessage({ type: "getLast", tabId: tab.id });
  const box = $("last");
  if (!last) {
    box.innerHTML = '<span class="muted">No ⌘+Left/Right seen in this tab yet. If you pressed it and this stays empty, keyd isn\'t sending it to this browser: check that the keyd GNOME extension is active (<b>gnome-extensions info keyd</b>, log out and back in after installing) and the browser section of ~/.config/keyd/app.conf.</span>';
    return;
  }
  const ago = Math.round((Date.now() - last.time) / 1000);
  box.innerHTML = '<div class="muted">Last press in this tab</div><dl></dl>';
  const rows = [["Key", last.key], ["Result", last.action], ["Focus", last.focus + (last.editable ? " (text field)" : "")],
                ["Where", last.frame], ["When", ago < 60 ? ago + "s ago" : Math.round(ago / 60) + " min ago"]];
  for (const [k, v] of rows) {
    const dt = document.createElement("dt"); dt.textContent = k;
    const dd = document.createElement("dd"); dd.textContent = v;
    box.querySelector("dl").append(dt, dd);
  }
})();
