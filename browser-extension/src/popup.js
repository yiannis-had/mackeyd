const api = globalThis.browser || chrome;
const $ = id => document.getElementById(id);
const LABEL = { always: "Always Back/Forward", off: "Always Home/End" };

// Builds <tag class=cls> from strings and nodes, so no HTML is ever parsed.
function el(tag, cls, ...children) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  e.append(...children);
  return e;
}
const bold = text => el("b", "", text);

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
  if (!hosts.length) { box.append(el("div", "muted", "None. All sites use Auto.")); return; }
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
    $("unavailable").append(local
      ? el("p", "muted", "Local files always use Auto; per-site settings need a website.")
      : el("p", "muted", "Browsers don't let extensions run here. Use ", bold("⌘ ["), " / ", bold("⌘ ]"), " to go back/forward on this page."));
    return;
  }
  $("host").textContent = currentHost;

  const alive = await api.tabs.sendMessage(tab.id, { type: "ping" }, { frameId: 0 }).then(() => true, () => false);
  if (!alive) {
    $("unavailable").hidden = false;
    $("unavailable").append(el("p", "warn", "Not running in this tab. Reload it if it was open before the extension was installed or updated. Some sites (addons.mozilla.org, Chrome Web Store) never allow extensions: use ", bold("⌘ ["), " / ", bold("⌘ ]"), " there."));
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
    box.append(el("span", "muted", "No ⌘+Left/Right seen in this tab yet. If you pressed it and this stays empty, keyd isn't sending it to this browser: check that the keyd GNOME extension is active (", bold("gnome-extensions info keyd"), ", log out and back in after installing) and the browser section of ~/.config/keyd/app.conf."));
    return;
  }
  const ago = Math.round((Date.now() - last.time) / 1000);
  const dl = el("dl", "");
  box.append(el("div", "muted", "Last press in this tab"), dl);
  const rows = [["Key", last.key], ["Result", last.action], ["Focus", last.focus + (last.editable ? " (text field)" : "")],
                ["Where", last.frame], ["When", ago < 60 ? ago + "s ago" : Math.round(ago / 60) + " min ago"]];
  for (const [k, v] of rows) {
    const dt = document.createElement("dt"); dt.textContent = k;
    const dd = document.createElement("dd"); dd.textContent = v;
    dl.append(dt, dd);
  }
})();
